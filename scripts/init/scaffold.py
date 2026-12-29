#!/usr/bin/env python3
"""purlin:init: one question, then every file a project needs.

    scaffold.py [--project-root DIR] [--project NAME|PATH] [--yes]
        [--test-tool TOOL ...]
    scaffold.py --update [--yes | --apply ID[,ID...]]
        [--test-command TOOL=COMMAND ...] [--project-root DIR]
        [--project NAME|PATH] [--all-projects]
    scaffold.py --split FOLDER [--apply] [--include SPEC ...]
        [--move-tests GLOB ...] [--name NAME] [--project-root DIR]

`--project` sets up one folder of the checkout from a session above it,
as `--project-root <that folder>` would: a project's name below the
project root first, else a folder's path from it. Where no folder is at a
relative path, setup creates it first and says `wrote <path>/`, as long as
the path stays inside the project root's folder of the checkout
(`folder_to_create`). One folder per run.
`--split` makes a folder of the project into a project of its own; it
belongs to scripts/init/split.py, and references/projects.md, "Splitting a
project", says what it does.

Init asks one question, and nothing about how the tests run:

    Commit the files setup wrote? [y/N], asked while one of its files is
      on disk and not committed

It writes, in this order and naming every one in the summary: `.purlin/` and
`specs/`, the settings file, the `.gitignore` block, `.purlin/evidence/` with
its README, the dashboard, and `.claude/rules/purlin.md`, the words an agent
working in the project reads (`purlin.agent_rules`). The settings file holds `version`, the
plugin's `VERSION` file, and `tests`: what the project carried, else the entry
of each test tool `--test-tool` names, else of the one it detects
(`frameworks.suggest`), one line saying so, else an empty list, which the
first test run sets. In a folder below another
project it also holds `name`, and setup says the project is nested (see
`child_name`). Nothing is written into the
project's test suite or its test runner's configuration, and no git hook is
installed. On `y`, `yes` or `--yes` it commits exactly its own files that are
not committed as they stand, whichever run wrote them, in one commit. It ends on the lines `purlin:status` ends on for the project as
it now is.

Both ways of loading Purlin work, and neither is written into a project: this
checkout under `--plugin-dir`, and the marketplace copy under the plugin cache.

Exit codes: 0 the project is set up, 1 the settings file cannot be read, 2
the invocation was wrong, the directory is not a git repository, the
project root does not exist, or `--project` names no folder of the checkout
and no folder setup may create.
"""

import argparse
import json
import os
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_ROOT = os.path.dirname(os.path.dirname(_HERE))
_MCP = os.path.join(PLUGIN_ROOT, 'scripts', 'mcp')
if _MCP not in sys.path:
    sys.path.insert(0, _MCP)

import config_engine                                          # noqa: E402
from purlin import (agent_rules,                              # noqa: E402
                    console as console_module,
                    frameworks,
                    projects as projects_module,
                    status as status_module)

EXIT_OK = 0
EXIT_UNREADABLE_SETTINGS = 1
EXIT_BAD_INVOCATION = 2

NOT_A_REPOSITORY = ('This is not a git repository. Run git init, then '
                    'purlin:init.')
# A `--project` that names no project, no folder of this checkout inside
# this project and no folder setup may create.
NO_FOLDER = ('%s: no folder to set up. No project below this one has that '
             'name, and setup creates a folder only at a relative path inside '
             'this project, with no .., ., .purlin or .git part. Run purlin:init '
             '--project with a path below this project.')
# The parts of a path setup never creates a folder through.
NOT_CREATED = ('', '.', '..', '.purlin', '.git')

# Setup asks whether it may commit its own files, and commits only those.
COMMIT_QUESTION = 'Commit the files setup wrote?'
COMMIT_SUBJECT = 'chore(init): set up Purlin'
COMMITTED = 'Committed %s, the files setup wrote:'
NOT_COMMITTED = ('The files setup wrote are staged and not committed: %s.')

EVIDENCE_DIR = '.purlin/evidence'
EVIDENCE_README = os.path.join('templates', 'evidence-readme.md')

# --- Reading the tree ------------------------------------------------------

def _read(*parts):
    try:
        with open(os.path.join(*parts), 'r', encoding='utf-8') as handle:
            return handle.read()
    except (IOError, OSError, UnicodeDecodeError):
        return ''


def _read_bytes(*parts):
    """The file as it is on disk, with nothing translated on the way in."""
    try:
        with open(os.path.join(*parts), 'rb') as handle:
            return handle.read()
    except (IOError, OSError):
        return b''


def _git(root, *args):
    """`(ok, stripped stdout)` for one git command run in `root`."""
    try:
        done = subprocess.run(['git'] + list(args), cwd=root,
                              capture_output=True, text=True,
                              encoding='utf-8', errors='replace')
    except (OSError, subprocess.SubprocessError):
        return False, ''
    return done.returncode == 0, done.stdout.strip()


def is_repository(root):
    """True when `root` is inside a git checkout.

    Everything init writes lands in the tree, so this is the one thing git
    has to answer before it writes any of it.
    """
    ok, top = _git(root, 'rev-parse', '--show-toplevel')
    return bool(ok and top)


# --- Asking, and writing ---------------------------------------------------

def yes_or_no(question):
    """The answer to a question whose default is no, lower-cased.

    The question and `[y/N] ` are one line, and the answer is read on it.
    Reading stdin rather than testing for a terminal lets a script pipe its
    answer in, and end of input is the default, so a run with nothing on
    stdin answers no rather than hanging.
    """
    try:
        return input('%s [y/N] ' % question).strip().lower()
    except EOFError:
        return ''


class Plan(object):
    """Every write, as one line, in the order the summary prints it.

    Each path is named once, and `files` holds every file setup named,
    written or kept, in the order it was first named.
    """

    def __init__(self, root):
        self.root = root
        self.lines = []
        self.named = {}
        self.files = []

    def skip(self, what, why):
        self.lines.append('skipped %s (%s)' % (what, why))

    def name(self, word, rel, line=None):
        """The line naming `rel`, once, however often it is written."""
        line = line or '%s %s' % (word, rel)
        if rel in self.named:
            at = self.named[rel]
            if word != 'kept':
                self.lines[at] = line
        else:
            self.named[rel] = len(self.lines)
            self.lines.append(line)
        if not rel.endswith('/') and rel not in self.files:
            self.files.append(rel)

    def directory(self, rel):
        path = os.path.join(self.root, rel)
        if os.path.isdir(path):
            return self.name('kept', rel + '/')
        os.makedirs(path, exist_ok=True)
        self.name('wrote', rel + '/')

    def write(self, rel, text, own=False, source=None, exact=False):
        """One file. `own` means Purlin owns the bytes and refreshes a stale one.

        `exact` hands over bytes rather than text and writes them as they
        came. Text mode on Windows turns every line ending into two bytes on
        the way out, so a file copied through it would stop being the file it
        was copied from.
        """
        path = os.path.join(self.root, rel)
        if os.path.lexists(path):
            current = _read_bytes(path) if exact else _read(path)
            if not own or current == text:
                return self.name('kept', rel)
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        if exact:
            with open(path, 'wb') as handle:
                handle.write(text)
        else:
            with open(path, 'w', encoding='utf-8') as handle:
                handle.write(text)
        if source:
            self.name('copied', rel, 'copied %s to %s' % (source, rel))
        else:
            self.name('wrote', rel)

    def copy(self, source, rel):
        """A file the plugin ships, copied into the project unchanged."""
        if not os.path.isfile(source):
            return self.skip(rel, 'the plugin carries no %s'
                             % os.path.basename(source))
        self.write(rel, _read_bytes(source), exact=True,
                   source=os.path.relpath(
                       source, PLUGIN_ROOT).replace(os.sep, '/'))

    def append(self, rel, block, marker):
        """A block into a file the project also owns, once and never twice."""
        current = _read(self.root, rel)
        if marker in current:
            return self.name('kept', rel)
        if current:
            current = current.rstrip('\n') + '\n\n'
        self.write(rel, current + block, own=True)


# --- The steps -------------------------------------------------------------

def write_config(plan, existing, name=None, tools=()):
    """`.purlin/config.json`, holding exactly `version` and `tests`, and
    `name` between them in a nested project.

    `version` is the plugin's `VERSION` file. `tests` is the setting the
    project already carries, kept as it is, or the entry of each of `tools`,
    or of the one test tool detected, or the template's empty list. Returns
    the lines that say which entries it wrote.
    `name` is the one `child_name` chose, None at a project with no parent.
    """
    template = json.loads(_read(PLUGIN_ROOT, 'templates', 'config.json'))
    written = (existing or {}).get('tests')
    config = {'version': _read(PLUGIN_ROOT, 'VERSION').strip()}
    if name:
        config['name'] = name
    entries = [] if written and isinstance(written, list) \
        else frameworks.suggest(plan.root, named=tools)
    if len(entries) > 1 and not tools:
        entries = []
    config['tests'] = entries or (written if isinstance(written, list)
                                  else template['tests'])
    plan.write('.purlin/config.json', json.dumps(config, indent=2) + '\n',
               own=True)
    return frameworks.written_lines(plan.root, entries)


# A project set up below another (`references/projects.md`).
NESTED = ('Nested project under %s. Its status lists this project from its '
          'next run.')
NESTED_RENAMED = ' Named %s: %s is already the name of the project at %s.'


def child_name(root, existing):
    """`(name, line)` for a project set up below another, `(None, None)` at
    one with no parent.

    The name is the one the settings already carry, or the folder's own
    name, or, where another project below the same root already goes by
    that, the folder path's last two parts joined by `-`. The line is
    `NESTED`, naming the parent, with `NESTED_RENAMED` where the folder's
    own name was taken.
    """
    above = projects_module.parent(root)
    if above is None:
        return None, None
    where = ('the root' if projects_module.parent(above) is None
             else projects_module.project_label(above))
    line = NESTED % where
    carried = (existing or {}).get('name')
    if projects_module.name_ok(carried):
        return carried, line
    top = (projects_module.ancestors(root) or [above])[-1]
    here = os.path.normcase(os.path.realpath(root))
    taken = {}
    for folder in projects_module.descendants(top):
        if os.path.normcase(os.path.realpath(folder)) != here:
            taken.setdefault(projects_module.project_label(folder),
                             projects_module.place(folder))
    name = os.path.basename(os.path.realpath(root))
    if name in taken:
        parts = (projects_module.git_prefix(root).strip('/')
                 or name).split('/')
        line += NESTED_RENAMED % ('-'.join(parts[-2:]), name, taken[name])
        name = '-'.join(parts[-2:])
    if not projects_module.name_ok(name):
        return None, line
    return name, line


def write_gitignore(plan):
    """templates/gitignore.purlin, appended once and guarded by its first entry."""
    plan.append('.gitignore',
                _read(PLUGIN_ROOT, 'templates', 'gitignore.purlin'),
                '.purlin/runtime/')


def write_evidence(plan):
    """`.purlin/evidence/` and the README that says what the folder holds.

    The README is handed over as bytes, so it is the file the plugin ships
    on every system: text mode on Windows would end each line in two bytes.
    """
    plan.directory(EVIDENCE_DIR)
    plan.write(EVIDENCE_DIR + '/README.md',
               _read_bytes(PLUGIN_ROOT, EVIDENCE_README), exact=True)


def write_agent_rules(plan):
    """The words an agent working here reads: the lines saying so where this
    run wrote them, else []. What stood there and was not Purlin's is kept
    beside it. A child's are those of the project above it."""
    state = agent_rules.state(plan.root)
    if state == agent_rules.NOT_OURS:
        return []
    if state == agent_rules.CURRENT:
        plan.name('kept', agent_rules.FILE)
        return []
    lines, paths = agent_rules.write(plan.root)
    for path in paths:
        plan.name('wrote' if path == agent_rules.FILE else 'kept', path)
    return lines


def git_message(done):
    """Git's own words for a command that failed.

    The first line starting `fatal:` or `error:`, with that word cut;
    otherwise the first line printed; the closing stop cut, since the line
    that carries it adds its own.
    """
    lines = [line.strip() for text in (done.stderr, done.stdout)
             for line in str(text or '').splitlines() if line.strip()]
    for line in lines:
        if line.startswith(('fatal: ', 'error: ')):
            return line.split(': ', 1)[1].rstrip('.')
    if lines:
        return lines[0].rstrip('.')
    return 'git exited with %d' % done.returncode


def _git_run(root, *args):
    try:
        return subprocess.run(['git'] + list(args), cwd=root,
                              capture_output=True, text=True,
                              encoding='utf-8', errors='replace')
    except (OSError, subprocess.SubprocessError) as error:
        return subprocess.CompletedProcess(args, 1, '', str(error))


def to_commit(root, named):
    """Setup's own files that git does not ignore and does not hold as they
    stand, in the order setup named them: the ones git lists as new or
    changed. `named` is every file the plan named, kept or written, so a
    file an earlier run wrote and nobody committed is among them."""
    if not named:
        return []
    ignored = _git_run(root, 'check-ignore', '--no-index', '--', *named)
    skip = set(ignored.stdout.splitlines())
    status = subprocess.run(
        ['git', 'status', '--porcelain', '-z', '--untracked-files=all',
         '--'] + [rel for rel in named if rel not in skip],
        cwd=root, capture_output=True)
    seen = set(projects_module.to_project_paths(
        root, [entry[3:].decode('utf-8', 'replace')
               for entry in status.stdout.split(b'\0') if len(entry) > 3]))
    return [rel for rel in named if rel not in skip and rel in seen]


def commit(root, paths):
    """One commit of exactly `paths`; another file staged stays staged.

    Its subject is `COMMIT_SUBJECT`, opening on `<name>: ` in a child
    project (`projects.subject`), as every subject Purlin writes there."""
    done = _git_run(root, 'add', '--', *paths)
    if done.returncode == 0:
        done = _git_run(root, 'commit', '-q', '-m',
                        projects_module.subject(root, COMMIT_SUBJECT),
                        '--', *paths)
    if done.returncode != 0:
        print(NOT_COMMITTED % git_message(done))
        return
    ok, sha = _git(root, 'rev-parse', 'HEAD')
    print(COMMITTED % sha[:7])
    for rel in paths:
        print('  %s' % rel)


def next_step(root):
    """How the project stands now: the lines `purlin:status` ends on.

    That is the summary and `Left to do`, whose first line is the next step.
    A project with no spec yet has neither, and ends on the two lines every
    surface prints for it.
    """
    try:
        report = status_module.sync_status(root)
    except Exception:                                          # noqa: BLE001
        return status_module.no_spec_lines(root)
    no_spec = status_module.no_spec_lines(root)
    if report == '\n'.join(no_spec):
        return no_spec
    # The report ends on its last block, after the one blank line before it.
    return report.rsplit('\n\n', 1)[-1].splitlines()


# --- Invocation ------------------------------------------------------------

def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog='scaffold.py', description='Set a project up for Purlin')
    parser.add_argument('--project-root', default='.')
    for flag in ('--update', '--yes'):
        parser.add_argument(flag, action='store_true')
    # The two flags `--update` alone takes; scripts/init/update.py reads them.
    # `--split` takes `--apply` with no value, to make the split.
    parser.add_argument('--apply', metavar='ID[,ID...]', nargs='?',
                        const=_SPLIT_APPLY)
    parser.add_argument('--test-command', action='append', default=[],
                        metavar='TOOL=COMMAND')
    # The project below that setup or `--update` reaches, and the ones
    # `--update` alone reaches (`references/projects.md`).
    parser.add_argument('--project', metavar='NAME|PATH')
    parser.add_argument('--all-projects', action='store_true')
    # The test tool the person named, for a project with no test yet.
    parser.add_argument('--test-tool', action='append', default=[],
                        choices=sorted(frameworks.ENTRIES))
    # The flags `--split` takes; scripts/init/split.py reads them.
    parser.add_argument('--split', metavar='FOLDER')
    parser.add_argument('--include', action='append', default=[],
                        metavar='SPEC')
    parser.add_argument('--move-tests', action='append', default=[],
                        metavar='GLOB')
    parser.add_argument('--name', metavar='NAME')
    args = parser.parse_args(argv)
    if args.apply == _SPLIT_APPLY and not args.split:
        parser.error('argument --apply: expected one argument')
    if (args.include or args.move_tests or args.name is not None) \
            and not args.split:
        parser.error('--include, --move-tests and --name are taken with '
                     '--split')
    if args.split and args.update:
        parser.error('--split and --update are not taken together')
    if args.test_tool and (args.split or args.update):
        parser.error('--test-tool is taken by setup alone')
    if args.all_projects and not args.update:
        parser.error('--all-projects is taken with --update')
    if args.project and args.split:
        parser.error('--project and --split are not taken together')
    return args


# `--apply` given with no value, which only `--split` takes.
_SPLIT_APPLY = object()


def delegate_split(args):
    """`--split` belongs to scripts/init/split.py, which owns the split."""
    if _HERE not in sys.path:
        sys.path.insert(0, _HERE)
    import split                                               # noqa: PLC0415
    if args.apply not in (None, _SPLIT_APPLY):
        print('scaffold.py: error: --split takes --apply with no value',
              file=sys.stderr)
        return EXIT_BAD_INVOCATION
    root = os.path.abspath(args.project_root)
    if not os.path.isdir(root) or not is_repository(root):
        print(NOT_A_REPOSITORY, file=sys.stderr)
        return EXIT_BAD_INVOCATION
    return split.run(root, args.split, apply_it=args.apply is _SPLIT_APPLY,
                     include=args.include, move_tests=args.move_tests,
                     name=args.name)


def delegate_update(args):
    """`--update` belongs to scripts/init/update.py, which owns the upgrade."""
    if _HERE not in sys.path:
        sys.path.insert(0, _HERE)
    import update                                              # noqa: PLC0415
    handed = ['--project-root', args.project_root]
    if args.yes:
        handed.append('--yes')
    if args.apply is not None:
        handed += ['--apply', args.apply]
    for command in args.test_command:
        handed += ['--test-command', command]
    if args.project:
        handed += ['--project', args.project]
    if args.all_projects:
        handed.append('--all-projects')
    return update.main(handed)


def _existing_config(root):
    """The project's own `.purlin/config.json`, or None when it has none.

    Called once `config_engine.config_problem` has answered None, so a file
    that is there reads as a JSON object.
    """
    path = os.path.join(root, '.purlin', 'config.json')
    if not os.path.lexists(path):
        return None
    with open(path, 'r', encoding='utf-8') as handle:
        return json.load(handle)


def project_folder(root, wanted):
    """`(folder, created)` for the folder `--project` names from `root`: a
    project below `root` by its name or path (`projects.named_project`),
    else the folder at that path from `root` when it is in the same git
    checkout and the path is one `folder_to_create` would take, a relative
    path of plain names inside `root` once links are followed, else the
    folder `folder_to_create` allows, `created` True;
    `(None, False)` otherwise."""
    try:
        return projects_module.named_project(root, wanted), False
    except projects_module.RouteError:
        pass
    folder = os.path.normpath(os.path.join(root, wanted))
    if not os.path.lexists(folder):
        return folder_to_create(root, wanted), True
    if _plain_path(wanted) is None or not _inside(root, folder):
        return None, False
    if not os.path.isdir(folder) or not is_repository(folder):
        return None, False
    if not _same_checkout(root, folder):
        return None, False
    return folder, False


def _plain_path(wanted):
    """`wanted`, `/` separated, where it is a relative path whose every part
    is a plain name, none of `NOT_CREATED`; else None."""
    path = wanted.replace('\\', '/').rstrip('/')
    if not path or os.path.isabs(wanted) or os.path.splitdrive(wanted)[0]:
        return None
    if any(part in NOT_CREATED or ':' in part for part in path.split('/')):
        return None
    return path


def _inside(root, folder):
    """True where `folder` lies inside `root`'s folder once links are
    followed."""
    inside = os.path.normcase(os.path.realpath(folder))
    base = os.path.normcase(os.path.realpath(root))
    return os.path.commonpath([inside, base]) == base


def _same_checkout(root, folder):
    top = projects_module.toplevel(root)
    return top is not None and (os.path.normcase(os.path.realpath(
        projects_module.toplevel(folder) or '')) ==
        os.path.normcase(os.path.realpath(top)))


def folder_to_create(root, wanted):
    """The folder setup may create for a `--project` that names nothing yet,
    else None.

    Only a relative path whose every part is a plain name, no `..`, no `.`,
    no `.purlin` and no `.git`, so a bare name that matches no project is a
    folder of that name below `root`. Its nearest folder that exists must be
    inside `root` once links are followed, and in the same git checkout, so
    the new project's nearest project above is `root` or one below it.
    """
    path = _plain_path(wanted)
    if path is None:
        return None
    folder = os.path.join(root, *path.split('/'))
    above = os.path.dirname(folder)
    while not os.path.lexists(above):
        above = os.path.dirname(above)
    if not os.path.isdir(above) or not is_repository(above):
        return None
    if not _inside(root, above):
        return None
    if not _same_checkout(root, above):
        return None
    return folder


def main(argv=None):
    console_module.force_utf8_stdio()
    args = parse_args(list(sys.argv[1:] if argv is None else argv))
    if args.update:
        return delegate_update(args)
    if args.split:
        return delegate_split(args)

    root = os.path.abspath(args.project_root)
    if not os.path.isdir(root):
        print('no such project root: %s' % root, file=sys.stderr)
        return EXIT_BAD_INVOCATION

    if not is_repository(root):
        print(NOT_A_REPOSITORY, file=sys.stderr)
        return EXIT_BAD_INVOCATION

    created = None
    if args.project:
        folder, create = project_folder(root, args.project)
        if folder is None:
            print(NO_FOLDER % args.project, file=sys.stderr)
            return EXIT_BAD_INVOCATION
        if create:
            os.makedirs(folder)
            created = 'wrote %s/' % os.path.relpath(
                folder, root).replace(os.sep, '/')
        root = folder

    # A settings file that cannot be read stops setup before anything is
    # asked or written: rewriting it would lose every setting it holds.
    problem = config_engine.config_problem(root)
    if problem:
        print(problem, file=sys.stderr)
        return EXIT_UNREADABLE_SETTINGS

    plan = Plan(root)
    for name in ('.purlin', 'specs'):
        plan.directory(name)
    existing = _existing_config(root)
    name, nested = child_name(root, existing)
    commands = write_config(plan, existing, name, args.test_tool)
    write_gitignore(plan)
    write_evidence(plan)
    plan.copy(os.path.join(PLUGIN_ROOT, 'scripts', 'report', 'dist',
                           'purlin-report.html'), 'purlin-report.html')
    told = write_agent_rules(plan)
    if created:
        print(created)
    for line in plan.lines:
        print(line)
    if nested:
        print(nested)
    for line in told + commands:
        print(line)

    # The one question: whether setup may commit its files, asked while one
    # of them is on disk and not committed. `--yes` answers yes without asking.
    paths = to_commit(root, plan.files)
    if paths and (args.yes or yes_or_no(COMMIT_QUESTION) in ('y', 'yes')):
        commit(root, paths)

    print('')
    # Set up through `--project`, the next step names each command as this
    # session runs it, with ` --project <name>`.
    name = projects_module.project_label(root) if args.project else None
    for line in next_step(root):
        print(projects_module.project_command_line(line, name) if name
              else line)
    return EXIT_OK


if __name__ == '__main__':
    sys.exit(main())
