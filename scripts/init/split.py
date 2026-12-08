#!/usr/bin/env python3
"""purlin:init --split <folder>: make a folder of a project into a child.

    scaffold.py --split FOLDER [--apply] [--include SPEC ...]
        [--move-tests GLOB ...] [--name NAME] [--project-root DIR]

`references/projects.md`, "Splitting a project", is the one home of what a
split does. In short, and in the order the plan prints it:

- the child is set up as `purlin:init` sets a project up, its config naming
  it after the folder, or `--name`;
- each spec whose `> Scope:` lies wholly inside the folder moves to
  `<folder>/specs/<category>/`, its scope rewritten from the child's folder;
- a spec straddling the folder's edge is listed and moves only with
  `--include`, its entries outside written as `/<path from the git top>`;
- a spec reaching into another project is refused;
- marked tests inside the folder stay where they are, which moves them with
  it; those outside that cite a moved spec are listed, and `--move-tests`
  moves the ones it matches into `<folder>/tests/`;
- the child's `tests` setting is built from the parent's.

Nothing is written without `--apply`. With it the split is one commit,
`chore(init): split <folder> into project <name>`. No evidence moves.

Exit codes: 0 the plan was printed or applied, 1 the split was refused and
nothing changed, 2 the invocation was wrong.
"""

import json
import os
import posixpath
import re
import shutil
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_ROOT = os.path.dirname(os.path.dirname(_HERE))
_MCP = os.path.join(PLUGIN_ROOT, 'scripts', 'mcp')
for _path in (_HERE, _MCP):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import scaffold                                               # noqa: E402
from purlin import markers as markers_module                  # noqa: E402
from purlin import projects as projects_module                # noqa: E402
from purlin import specs as specs_module                      # noqa: E402

EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_BAD_INVOCATION = 2

COMMIT_SUBJECT = 'chore(init): split %s into project %s'
CONFIG = '.purlin/config.json'
GLOB_CHARS = ('*', '?', '[')

# The refusals, each naming what is wrong and what fixes it.
NO_FOLDER = '%s: no such folder. Name a folder inside the project.'
OUTSIDE = ('%s: not inside the project at %s. Name a folder inside it.')
HOLDS_ROOT = ('%s: holds the project itself. Name a folder inside the '
              'project.')
ALREADY = '%s: already a project. Nothing to split.'
IN_PROJECT = ('%s: in the project at %s. Run purlin:init --split there, '
              'with --project-root %s.')
DIRTY = ('%s: uncommitted changes. Commit or stash them, then split; '
         'nothing was changed.')
NOT_APPLIED = 'The split was not made; nothing was changed.'
BAD_NAME = ('--name %s: not a project name. Use letters, digits, ".", "_" '
            'and "-", opening on a letter or a digit; nothing was changed.')

LIST_TESTS = '  move these into %s, or keep them as root integration tests'
TAIL = 'Run purlin:test --all --project %s.'

# A test configuration at the parent's folder that runs every test from
# there, so the child's suite runs there too.
_WORKSPACE_FILES = ('pytest.ini', 'settings.gradle', 'settings.gradle.kts',
                    'pnpm-workspace.yaml')


# --- Paths -----------------------------------------------------------------

def _posix(path):
    return path.replace(os.sep, '/')


def _inside(path, folder):
    """True where the `/` path lies in `folder` or is it."""
    return path == folder or path.startswith(folder + '/')


def _literal_base(entry):
    """The segments of a scope entry before its first glob segment."""
    base = []
    for part in entry.split('/'):
        if any(char in part for char in GLOB_CHARS):
            break
        base.append(part)
    return '/'.join(part for part in base if part)


def _is_glob(entry):
    return any(char in entry for char in GLOB_CHARS)


def _git(root, *args):
    try:
        return subprocess.run(['git'] + list(args), cwd=root,
                              capture_output=True, text=True,
                              encoding='utf-8', errors='replace')
    except (OSError, subprocess.SubprocessError) as error:
        return subprocess.CompletedProcess(args, 1, '', str(error))


def _ls_files(root, entry):
    """The tracked files a scope entry reaches, from the project folder."""
    pathspec = (':(glob)' if _is_glob(entry) else ':(literal)') + \
        entry.rstrip('/')
    done = _git(root, '-c', 'core.quotepath=false', 'ls-files', '-z', '--',
                pathspec)
    return [path for path in done.stdout.split('\0') if path]


# --- The plan --------------------------------------------------------------

class Entry(object):
    """One `> Scope:` entry and where it lies against the folder.

    `where` is `inside`, `outside`, `straddles` or `other`; `owner` the path
    from the git top folder of the project it reaches into, for `other`;
    `child` the entry as the child writes it, None where it has none.
    """

    def __init__(self, text, where, child=None, owner=None):
        self.text = text
        self.where = where
        self.child = child
        self.owner = owner


class Spec(object):
    """One spec of the parent and what the split does with it."""

    def __init__(self, info, entries):
        self.info = info
        self.name = info['name']
        self.path = info['spec_path']
        self.entries = entries
        self.include = False

    def wheres(self):
        return {entry.where for entry in self.entries}

    @property
    def refused(self):
        return 'other' in self.wheres()

    @property
    def inside(self):
        return self.wheres() == {'inside'}

    @property
    def straddles(self):
        wheres = self.wheres()
        return ('inside' in wheres or 'straddles' in wheres) and \
            not self.inside and not self.refused

    @property
    def moves(self):
        return not self.refused and (
            self.inside or (self.straddles and self.include
                            and 'straddles' not in self.wheres()))


class Split(object):
    """Everything a split of `folder` in the project `root` would do."""

    def __init__(self, root, folder, include=(), move_tests=(), name=None):
        root = os.path.realpath(root)
        self.root = root
        self.folder = folder                          # from root, `/` parted
        self.abs = os.path.join(root, *folder.split('/'))
        self.name = name or os.path.basename(folder)
        self.prefix = projects_module.git_prefix(root)      # root from top
        self.top = os.path.realpath(projects_module.toplevel(root) or root)
        self.include = list(include)
        self.move_globs = list(move_tests)
        # The projects already below this one, from its folder: their files
        # are theirs, and no walk of the split reads them.
        self.others = sorted(projects_module.prune_dirs(root))
        self.spec_moves = []
        self.staying = set()
        self.specs = []
        self.inside_tests = {}       # path: features, inside the folder
        self.outside_tests = {}      # path: moved features it cites
        self.outside_staying = {}    # path: the other features it cites
        self.moved_tests = []        # (from, to)
        self.problems = []           # lines that stop --apply
        self.unknown_include = []

    # -- Scope ---------------------------------------------------------------

    def _owner(self, top_path):
        """The path from the git top folder of the project, other than this
        one, that holds `top_path`, or None."""
        here = os.path.join(self.top, *[p for p in top_path.split('/') if p])
        top = os.path.normcase(os.path.realpath(self.top))
        mine = os.path.normcase(os.path.realpath(self.root))
        here = os.path.realpath(here)
        while True:
            if os.path.isfile(os.path.join(here, *CONFIG.split('/'))):
                if os.path.normcase(here) == mine:
                    return None
                return _posix(os.path.relpath(here, self.top))
            if os.path.normcase(here) == top:
                return None
            above = os.path.dirname(here)
            if above == here:
                return None
            here = above

    def entry(self, text):
        """Where one scope entry lies, and what the child writes for it."""
        raw = text.strip()
        if raw.startswith('/'):
            top_path = raw.lstrip('/')
        else:
            top_path = self.prefix + raw
        top_path = posixpath.normpath(top_path)
        top_path = '' if top_path == '.' else top_path
        folder_top = self.prefix + self.folder
        base = _literal_base(top_path)
        # A path in the folder: the child writes it from its own folder,
        # unless a project nested in the folder owns it.
        if _inside(base, folder_top):
            owner = self._owner(base)
            if owner is not None:
                return Entry(raw, 'other', owner=owner)
            rest = top_path[len(folder_top):].lstrip('/')
            return Entry(raw, 'inside', child=rest or '**')
        # A folder or a glob above the folder, which may reach into it.
        if not base or _inside(folder_top, base):
            local = projects_module.strip_prefix(self.prefix, top_path)
            if local and any(
                    _inside(path, self.folder)
                    for path in _ls_files(self.root, local)):
                return Entry(raw, 'straddles')
        owner = self._owner(base)
        if owner is not None:
            return Entry(raw, 'other', owner=owner)
        return Entry(raw, 'outside', child='/' + top_path)

    # -- Reading -------------------------------------------------------------

    def read_specs(self):
        features = specs_module.scan_specs(self.root)
        for name in self.include:
            known = [info for info in features.values()
                     if name in (info['name'], info['spec_path'])]
            if not known:
                self.unknown_include.append(name)
        for info in sorted(features.values(),
                           key=lambda info: info['spec_path']):
            if info.get('is_anchor') or not info.get('scope'):
                continue
            entries = [self.entry(text) for text in info['scope']
                       if text.strip()]
            spec = Spec(info, entries)
            spec.include = any(name in (spec.name, spec.path)
                               for name in self.include)
            if 'inside' in spec.wheres() or 'straddles' in spec.wheres():
                self.specs.append(spec)
        moving = {spec.name for spec in self.moving()}
        staying = set(features) - moving
        return moving, staying

    def moving(self):
        return [spec for spec in self.specs if spec.moves]

    def read_tests(self, moving, staying):
        """The marked test files, those inside the folder and those outside
        that cite a moved spec."""
        found = dict(markers_module.scan(self.root))
        # A test inside the folder that the parent's suites do not match is
        # still a test of the child: read every tracked file of a language
        # a test reader reads, in the folder alone.
        for path, marks in markers_module.scan(self.root, suites=[]).items():
            if _inside(path, self.folder) and path not in found:
                found[path] = marks
        for path in sorted(found):
            if any(_inside(path, other) for other in self.others):
                continue
            features = found[path].features()
            if _inside(path, self.folder):
                self.inside_tests[path] = sorted(features)
            elif features & moving:
                self.outside_tests[path] = sorted(features & moving)
                self.outside_staying[path] = sorted(features - moving)
        self.staying = staying

    def plan_moves(self):
        """The spec and test moves, and each collision that stops them."""
        targets = {}
        self.spec_moves = []
        for spec in self.moving():
            under = spec.path[len('specs/'):]
            to = '%s/specs/%s' % (self.folder, under)
            self.spec_moves.append((spec, to))
            targets.setdefault(to, []).append(spec.path)
        for path in sorted(self.outside_tests):
            if any(markers_module.glob_match(path, glob)
                   for glob in self.move_globs):
                to = '%s/tests/%s' % (self.folder, path.rsplit('/', 1)[-1])
                self.moved_tests.append((path, to))
                targets.setdefault(to, []).append(path)
        for to, sources in sorted(targets.items()):
            if len(sources) > 1:
                self.problems.append('%s: wanted by %s. Move them one by one.'
                                     % (to, ', '.join(sources)))
            elif os.path.lexists(os.path.join(self.root, *to.split('/'))):
                self.problems.append('%s: already there. Move it aside '
                                     'first.' % to)
        page = '%s/purlin-report.html' % self.folder
        if page in set(_ls_files(self.root, page)):
            self.problems.append(
                '%s: tracked, and the child\'s dashboard page is written '
                'there. Move it first.' % page)

    # -- The child's tests setting --------------------------------------------

    def tests_setting(self):
        """The child's `tests`, built from the parent's entries."""
        try:
            with open(os.path.join(self.root, *CONFIG.split('/')),
                      encoding='utf-8') as handle:
                config = json.load(handle)
        except (IOError, OSError, ValueError):
            config = {}
        entries = config.get('tests') if isinstance(config, dict) else None
        child_tests = [path[len(self.folder) + 1:]
                       for path in self.inside_tests]
        child_tests += [to[len(self.folder) + 1:]
                        for _from, to in self.moved_tests]
        cwd = self.workspace_cwd()
        out = []
        for entry in entries if isinstance(entries, list) else ():
            if not isinstance(entry, dict):
                continue
            files = []
            for glob in entry.get('files') or ():
                for found in self._child_globs(glob, child_tests):
                    if found not in files:
                        files.append(found)
            if not files:
                continue
            made = dict(entry)
            made['files'] = files
            if cwd is not None:
                made['cwd'] = cwd
            out.append(made)
        return out

    def _child_globs(self, glob, child_tests):
        glob = glob.strip()
        glob = glob[2:] if glob.startswith('./') else glob
        if _inside(_literal_base(glob), self.folder) and \
                glob.startswith(self.folder + '/'):
            rewritten = glob[len(self.folder) + 1:]
            if any(markers_module.glob_match(path, rewritten)
                   for path in child_tests):
                return [rewritten]
            return []
        if glob.startswith('**/') or '/' not in glob:
            return [glob] if any(markers_module.glob_match(path, glob)
                                 for path in child_tests) else []
        # A glob of the parent's own folders: its last segment, in each
        # folder of the child that holds a test it matches.
        last = glob.rsplit('/', 1)[-1]
        found = []
        for path in child_tests:
            if markers_module.glob_match(path.rsplit('/', 1)[-1], last):
                folder = path.rsplit('/', 1)[0] if '/' in path else ''
                made = '%s/%s' % (folder, last) if folder else last
                if made not in found:
                    found.append(made)
        return found

    def workspace_cwd(self):
        """The parent's path from the git top folder where its folder holds
        a test configuration that runs every test from there, else None."""
        def has(name):
            return os.path.isfile(os.path.join(self.root, name))

        def holds(name, pattern):
            try:
                with open(os.path.join(self.root, name),
                          encoding='utf-8') as handle:
                    return re.search(pattern, handle.read(), re.M)
            except (IOError, OSError, UnicodeDecodeError):
                return None
        found = (any(has(name) for name in _WORKSPACE_FILES)
                 or holds('pyproject.toml', r'^\[tool\.pytest')
                 or holds('Cargo.toml', r'^\[workspace\]')
                 or holds('package.json', r'"workspaces"\s*:')
                 or any(name.endswith('.sln')
                        for name in os.listdir(self.root)))
        if not found:
            return None
        return self.prefix.rstrip('/') or '.'

    # -- The child's own files -------------------------------------------------

    def child_config(self, tests):
        return {'name': self.name,
                'version': scaffold._read(PLUGIN_ROOT, 'VERSION').strip(),
                'tests': tests}


# --- Printing --------------------------------------------------------------

class _DryPlan(scaffold.Plan):
    """`scaffold.Plan` naming what it would write, writing nothing."""

    def directory(self, rel):
        word = 'keeps' if os.path.isdir(os.path.join(self.root, rel)) \
            else 'writes'
        self.name(word, rel + '/')

    def write(self, rel, text, own=False, source=None, exact=False):
        path = os.path.join(self.root, rel)
        if os.path.lexists(path):
            current = scaffold._read_bytes(path) if exact else \
                scaffold._read(path)
            if not own or current == text:
                return self.name('keeps', rel)
        self.name('copies' if source else 'writes', rel)


def set_up(plan, config):
    """The child's files, in the order `purlin:init` writes them."""
    for name in ('.purlin', 'specs'):
        plan.directory(name)
    plan.write(CONFIG, json.dumps(config, indent=2) + '\n', own=True)
    scaffold.write_gitignore(plan)
    scaffold.write_evidence(plan)
    plan.copy(os.path.join(PLUGIN_ROOT, 'scripts', 'report', 'dist',
                           'purlin-report.html'), 'purlin-report.html')


def rewrite_scope(text, child_scope):
    """The spec's text with its `> Scope:` line holding `child_scope`."""
    return re.sub(r'^(>[ \t]*Scope:[ \t]*)[^\r\n]*',
                  lambda found: found.group(1) + ', '.join(child_scope),
                  text, count=1, flags=re.M)


def report(split, tests, plan_lines):
    """The plan, one line per move."""
    out = ['Project %s at %s.' % (split.name, split.folder),
           'Setup in %s:' % split.folder]
    out += ['  ' + line for line in plan_lines]
    moves = split.spec_moves
    out.append('Specs to move: %d' % len(moves))
    for spec, to in moves:
        out.append('  %s → %s' % (spec.path, to))
        out.append('    Scope: %s' % ', '.join(
            entry.child for entry in spec.entries))
    straddling = [spec for spec in split.specs
                  if spec.straddles and not spec.moves]
    if straddling:
        out.append('Specs across the edge of %s, not moved: %d'
                   % (split.folder, len(straddling)))
        for spec in straddling:
            across = [entry.text for entry in spec.entries
                      if entry.where == 'straddles']
            if across:
                out.append('  %s: %s reaches both sides. Split the entry '
                           'with purlin:spec %s first.'
                           % (spec.path, ', '.join(across), spec.name))
                continue
            outside = [entry.text for entry in spec.entries
                       if entry.where == 'outside']
            out.append('  %s: %s outside. Pass --include %s to move it, '
                       'those as shared paths.'
                       % (spec.path, ', '.join(outside), spec.name))
    refused = [spec for spec in split.specs if spec.refused]
    if refused:
        out.append('Specs refused: %d' % len(refused))
        for spec in refused:
            for entry in spec.entries:
                if entry.where == 'other':
                    out.append('  %s: scope reaches into the project at %s. '
                               'Its files are that project\'s. Run '
                               'purlin:spec %s.'
                               % (spec.name, entry.owner, spec.name))
    count = len(split.inside_tests)
    out.append('Tests that move with the folder: %d %s.'
               % (count, 'file' if count == 1 else 'files'))
    behind = []
    for path, features in sorted(split.inside_tests.items()):
        stays = [name for name in features if name in split.staying]
        out.append('  %s' % path)
        if stays:
            behind.append((path, stays))
    for path, stays in behind:
        out.append('  %s cites %s, which does not move. Move the spec '
                   'with --include, or move the test out.'
                   % (path, ', '.join(stays)))
    outside = [(path, features) for path, features
               in sorted(split.outside_tests.items())
               if path not in {source for source, _ in split.moved_tests}]
    if split.moved_tests:
        out.append('Tests to move into %s/tests/: %d'
                   % (split.folder, len(split.moved_tests)))
        for source, to in split.moved_tests:
            out.append('  %s → %s' % (source, to))
            stays = split.outside_staying.get(source)
            if stays:
                out.append('    it also cites %s, which does not move.'
                           % ', '.join(stays))
    if outside:
        out.append('Tests outside %s that cite these specs:' % split.folder)
        for path, features in outside:
            out.append('  %s: %s' % (path, ', '.join(features)))
        out.append(LIST_TESTS % split.folder)
        out.append('  --move-tests <glob> moves the ones it matches into '
                   '%s/tests/.' % split.folder)
    if tests:
        out.append('Tests setting for %s:' % split.name)
        for entry in tests:
            line = '  %s: files %s' % (entry.get('name'),
                                       ', '.join(entry['files']))
            if 'cwd' in entry:
                line += ', cwd "%s"' % entry['cwd']
            out.append(line)
    else:
        out.append('Tests setting for %s: none; its first purlin:test '
                   'suggests one.' % split.name)
    out.append('Evidence stays where it is and is not carried.')
    return out


# --- Applying --------------------------------------------------------------

def apply(split, tests):
    """Every write and move, then the one commit. Lines printed."""
    plan = scaffold.Plan(split.abs)
    set_up(plan, split.child_config(tests))
    paths = [split.folder + '/' + rel for rel in
             scaffold.to_commit(split.abs, plan.files)]
    for spec, to in split.spec_moves:
        full = os.path.join(split.root, *to.split('/'))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        _check(_git(split.root, 'mv', '--', spec.path, to))
        with open(full, encoding='utf-8', newline='') as handle:
            text = handle.read()
        with open(full, 'w', encoding='utf-8', newline='') as handle:
            handle.write(rewrite_scope(
                text, [entry.child for entry in spec.entries]))
        paths.append(to)
    for source, to in split.moved_tests:
        full = os.path.join(split.root, *to.split('/'))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        _check(_git(split.root, 'mv', '--', source, to))
        paths.append(to)
    _check(_git(split.root, 'add', '-A', '--', *paths))
    _check(_git(split.root, 'commit', '-q', '-m',
                COMMIT_SUBJECT % (split.folder, split.name)))
    sha = _git(split.root, 'rev-parse', '--short=7', 'HEAD').stdout.strip()
    return plan.lines, sha


class _GitFailed(Exception):
    pass


def _check(done):
    if done.returncode != 0:
        raise _GitFailed(scaffold.git_message(done))


# --- Invocation ------------------------------------------------------------

def refusal(root, folder_arg):
    """`(folder from root, None)` or `(None, the line refusing it)`."""
    shown = folder_arg
    path = folder_arg if os.path.isabs(folder_arg) \
        else os.path.join(root, folder_arg)
    path = os.path.realpath(path)
    real_root = os.path.realpath(root)
    if not os.path.isdir(path):
        return None, NO_FOLDER % shown
    rel = os.path.relpath(path, real_root)
    if rel == os.curdir or real_root.startswith(path.rstrip(os.sep) + os.sep):
        return None, HOLDS_ROOT % shown
    if rel == os.pardir or rel.startswith(os.pardir + os.sep):
        return None, OUTSIDE % (shown, root_label(root))
    rel = _posix(rel)
    if os.path.isfile(os.path.join(path, *CONFIG.split('/'))):
        return None, ALREADY % rel
    for other in sorted(projects_module.prune_dirs(real_root)):
        if _inside(rel, other):
            return None, IN_PROJECT % (rel, other, other)
    return rel, None


def root_label(root):
    prefix = projects_module.git_prefix(root).rstrip('/')
    return prefix or '.'


def dirty(root):
    entries = projects_module.status_entries(root, '--untracked-files=all')
    return bool(entries)


def run(root, folder_arg, apply_it=False, include=(), move_tests=(),
        name=None):
    """The split, printed. Returns its exit code."""
    if name is not None and not projects_module.name_ok(name):
        print(BAD_NAME % name, file=sys.stderr)
        return EXIT_BAD_INVOCATION
    folder, refused = refusal(root, folder_arg)
    if refused:
        print(refused, file=sys.stderr)
        return EXIT_REFUSED
    if dirty(root):
        print(DIRTY % root_label(root), file=sys.stderr)
        return EXIT_REFUSED
    split = Split(root, folder, include, move_tests, name)
    moving, staying = split.read_specs()
    if split.unknown_include:
        print('--include %s: no spec of that name. Nothing was changed.'
              % ', '.join(split.unknown_include), file=sys.stderr)
        return EXIT_BAD_INVOCATION
    split.read_tests(moving, staying)
    split.plan_moves()
    tests = split.tests_setting()
    if not apply_it:
        plan = _DryPlan(split.abs)
        set_up(plan, split.child_config(tests))
        for line in report(split, tests, plan.lines):
            print(line)
        if split.problems:
            print('These stop --apply:')
            for problem in split.problems:
                print('  ' + problem)
        flags = ''.join(' --include %s' % name for name in include)
        flags += ''.join(" --move-tests '%s'" % glob for glob in move_tests)
        flags += ' --name %s' % name if name else ''
        print('Dry run: nothing was changed. Run purlin:init --split %s%s '
              '--apply to split.' % (folder, flags))
        return EXIT_OK
    if split.problems:
        for problem in split.problems:
            print(problem, file=sys.stderr)
        print(NOT_APPLIED, file=sys.stderr)
        return EXIT_REFUSED
    head = _git(root, 'rev-parse', '-q', '--verify', 'HEAD').stdout.strip()
    had = {rel for rel in _CHILD_PATHS
           if os.path.lexists(os.path.join(split.abs, rel))}
    try:
        lines, sha = apply(split, tests)
    except _GitFailed as error:
        _undo(root, split, head, had)
        print('The split was not made: %s. Nothing was changed.' % error,
              file=sys.stderr)
        return EXIT_REFUSED
    for line in report(split, tests, lines):
        print(line)
    print('Committed %s, %s.' % (sha, COMMIT_SUBJECT % (folder, split.name)))
    print('')
    print(TAIL % split.name)
    return EXIT_OK


_CHILD_PATHS = ('.purlin', 'specs', 'tests', '.gitignore',
                'purlin-report.html')


def _undo(root, split, head, had):
    """Put the tree back as it was where a git step failed midway: HEAD and
    the index as before, and each of the child's paths the split made
    gone. `had` holds those that were there before it."""
    if head:
        _git(root, 'reset', '-q', '--hard', head)
    for rel in _CHILD_PATHS:
        if rel in had:
            continue
        path = os.path.join(split.abs, rel)
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.lexists(path):
            os.remove(path)
    _git(root, 'clean', '-fdq', '--', split.folder)
