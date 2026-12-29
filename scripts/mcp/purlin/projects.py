"""Where a project sits in its git checkout, and the projects nested in it.

A project is a folder holding `.purlin/config.json`. It need not be the top
folder of its git checkout: it may sit in a subfolder of a bigger repository,
and other projects may sit below it. Git answers many questions in paths
relative to its top folder, so every git call that reads a path goes
through the helpers here, which give the path from the project folder
instead:

- `git_prefix(root)`: the project folder's path from the git top folder,
  ending `/`, or `''` at the top (`git rev-parse --show-prefix`).
- `show_spec(rev, path)`: the object name `<rev>:./<path>`, which git
  resolves in the folder it runs in, so `git show` and `git cat-file` find a file
  of the project wherever the project sits.
- `to_project_paths(root, paths)`: paths from the git top folder, such as
  `git status --porcelain` prints, as paths from the project folder, those
  outside it dropped.
- `is_record(path)`: whether a path is one of Purlin's records,
  `.purlin/evidence/` or `.purlin/runtime/`, at any depth.

The tree of projects:

- `descendants(root)`: every project folder below `root`, at any depth,
  found by its `.purlin/config.json` tracked or untracked and not ignored.
- `children(root)`: the descendants with no other project between them and
  `root`.
- `parent(root)`: the nearest folder above `root`, inside the same git top
  folder, holding `.purlin/config.json`.
- `owner(path)`: the nearest project folder at or above a path.
- `is_child(root)`: whether a project has a parent or a `name`, and
  `subject(root, text)`, a commit subject opening `<name>: ` in a child.
- `missing_parent(root)`: where a project has no parent in the folders
  on disk, the nearest folder above it whose `.purlin/config.json` git
  tracks and this checkout leaves out, as a sparse checkout does.
- `project_label(root)`: the config's `name`, else a manifest's name, else
  the path from the git top folder.
- `prune_dirs(root)`: each descendant's folder relative to `root`, which a
  walk of `root`'s files skips; `pruned(path, folders)` and
  `keep_own(paths, folders)` apply it.
- `name_warnings(root)`: a line per name two descendants carry.
- `no_project_here(folder)`: the line for a folder that is no project, with
  projects below it.

Scope across projects: `scope_reach(root, entry)` names the project another
than `root` a `> Scope:` entry reaches into, and `shared_files` keeps, of
what an entry written from the git top folder (`/libs/**`) reaches, the
files no other project owns.

A project's commands as a session in the project above runs them:
`with_project(text, name)` ends each command its lines name with
` --project <name>`, and `commands_for(name)` does so to everything printed
while it holds; `--project`, `--all-projects` and the walk of a sign-off
above print a project below through them.

Routing: `route(root, spec)` gives the project a spec name names, from
`<name>:<spec>`, `<path>:<spec>`, or the one descendant holding
`specs/**/<spec>.md`; a name two descendants hold raises RouteError.
"""

import functools
import json
import os
import posixpath
import re
import subprocess

CONFIG = '.purlin/config.json'
# Purlin's own records, which no fingerprint and no dirtiness reads, at any
# depth of a project's folder.
RECORD_DIRS = ('.purlin/evidence/', '.purlin/runtime/')


# What a call `held` wraps has asked git already, by question and folder.
# Empty, and not read, outside such a call.
_HELD = {'depth': 0, 'answers': {}}


def held(function):
    """`function`, with each question these helpers ask git answered once
    while it runs: where a project sits and which projects lie below it do
    not change while one status is built or one run is made, and a status
    asks them once for each walk of the files. Calls nest; the answers are
    let go when the outermost returns."""
    @functools.wraps(function)
    def holding(*args, **kwargs):
        _HELD['depth'] += 1
        try:
            return function(*args, **kwargs)
        finally:
            _HELD['depth'] -= 1
            if not _HELD['depth']:
                _HELD['answers'].clear()
    return holding


# What one status reads, kept while a `snapshot` call runs: nothing a
# status reads changes while it is built, though a run, which `held`
# covers whole, commits and writes between its statuses.
_SNAPSHOT = {'depth': 0, 'answers': {}}


def snapshot(function):
    """`function`, with each answer `kept_now` gives kept while it runs: the
    index, each scope entry's files, the markers, the sign-offs and the pin
    check, each read once for one status. It holds `held` too. Calls nest;
    the answers are let go when the outermost returns."""
    @functools.wraps(function)
    def keeping(*args, **kwargs):
        _SNAPSHOT['depth'] += 1
        try:
            return held(function)(*args, **kwargs)
        finally:
            _SNAPSHOT['depth'] -= 1
            if not _SNAPSHOT['depth']:
                _SNAPSHOT['answers'].clear()
    return keeping


def in_snapshot():
    """True while a `snapshot` call runs."""
    return bool(_SNAPSHOT['depth'])


def kept_now(question, root, ask):
    """`ask()`, kept for `question` in `root` while a `snapshot` call
    runs, and asked each time outside one."""
    if not _SNAPSHOT['depth']:
        return ask()
    key = (question, os.path.abspath(root))
    if key not in _SNAPSHOT['answers']:
        _SNAPSHOT['answers'][key] = ask()
    return _SNAPSHOT['answers'][key]


def _kept(question, root, ask):
    """`ask()`, kept for `question` in `root` while a `held` call runs."""
    if not _HELD['depth']:
        return ask()
    key = (question, os.path.abspath(root))
    if key not in _HELD['answers']:
        _HELD['answers'][key] = ask()
    return _HELD['answers'][key]


def _git(root, *args):
    """What git prints in `root`, or None where it fails."""
    try:
        done = subprocess.run(['git'] + list(args), capture_output=True,
                              text=True, encoding='utf-8', errors='replace',
                              cwd=root, timeout=30)
    except (subprocess.SubprocessError, OSError):
        return None
    return done.stdout if done.returncode == 0 else None


def git_prefix(root):
    """`root`'s path from the git top folder, ending `/`; `''` at the top
    folder or outside a checkout."""
    found = _kept('prefix', root,
                  lambda: _git(root, 'rev-parse', '--show-prefix'))
    return (found or '').strip()


def toplevel(root):
    """The git top folder of `root`'s checkout, or None outside one."""
    found = _kept('top', root,
                  lambda: _git(root, 'rev-parse', '--show-toplevel'))
    return os.path.normpath(found.strip()) if found and found.strip() else None


def show_spec(rev, path):
    """`<rev>:./<path>`: `path`, from the folder git runs in, at `rev`."""
    return '%s:./%s' % (rev, path.replace('\\', '/').lstrip('/'))


def strip_prefix(prefix, path):
    """`path` from the git top folder as a path from the folder `prefix`
    names, or None where it lies outside that folder."""
    if not prefix:
        return path
    return path[len(prefix):] if path.startswith(prefix) else None


def to_project_paths(root, toplevel_paths, prefix=None):
    """Paths from the git top folder as paths from `root`, in their order,
    each outside `root` dropped. `prefix` saves the call to git where the
    caller has it."""
    prefix = git_prefix(root) if prefix is None else prefix
    found = []
    for path in toplevel_paths:
        inside = strip_prefix(prefix, path)
        if inside:
            found.append(inside)
    return found


def status_entries(root, *options, **kwargs):
    """`[(code, path)]` for each path `git status --porcelain -z` lists in
    `root`'s folder, the folders below it included, `path` from `root`.
    `options` go before the `--` that scopes it to `paths`, paths from
    `root`, `.` where none is named. None where git fails."""
    paths = list(kwargs.get('paths') or ('.',))
    try:
        done = subprocess.run(
            ['git', 'status', '--porcelain', '-z'] + list(options)
            + ['--'] + paths, capture_output=True, text=True, encoding='utf-8',
            errors='replace', cwd=root, timeout=30)
    except (subprocess.SubprocessError, OSError):
        return None
    if done.returncode != 0:
        return None
    prefix = git_prefix(root)
    fields = done.stdout.split('\0')
    found = []
    while fields:
        field = fields.pop(0)
        if len(field) < 4:
            continue
        if field[0] in 'RC' and fields:
            fields.pop(0)
        path = strip_prefix(prefix, field[3:])
        if path:
            found.append((field[:2], path))
    return found


def is_record(path, folders=RECORD_DIRS):
    """True where `path`, from any project folder, lies under
    `.purlin/evidence/` or `.purlin/runtime/` at any depth, or under the
    one of `folders` named."""
    path = '/' + path.replace('\\', '/')
    return any('/' + folder in path for folder in folders)


def untracked(root):
    """Every file in `root`'s checkout that git does not track and does not
    ignore, from the git top folder, less Purlin's records, what Python
    compiled and any other repository inside it: a frozenset, empty outside
    git. Such a file is on the disk with the rest, so a run reads it."""
    top = toplevel(root)
    if not top:
        return frozenset()
    return kept_now('untracked', top, lambda: frozenset(
        path for path in (_git(top, 'ls-files', '-z', '--others',
                               '--exclude-standard') or '').split('\0')
        if path and not path.endswith(('/', '.pyc')) and not is_record(path)))


_NOT_CODE_FOLDERS = ('specs/', '.purlin/', '.github/', 'docs/')
_CODE_EXTENSIONS = frozenset(
    '.py .pyi .js .jsx .mjs .cjs .ts .tsx .cs .fs .vb .go .java .kt .rb .php '
    '.rs .swift .c .h .cc .cpp .hpp .m .scala .sql .sh .ps1'.split())


def is_code(path):
    """True where `path`, from the project's folder, names a file of code."""
    return os.path.splitext(path)[1] in _CODE_EXTENSIONS \
        and not path.startswith(_NOT_CODE_FOLDERS) and not is_record(path)


# The one file outside `.purlin/` Purlin writes whole and keeps to its own
# version (`agent_rules`).
WRITTEN = '.claude/rules/purlin.md'


def is_written(path):
    """True for the file Purlin writes for a project's agent, `path` from
    any folder: it is no part of the project's code."""
    return ('/' + path).endswith('/' + WRITTEN)


def is_settings(path):
    """True for the settings file of a project, `path` being from any
    folder."""
    return ('/' + path).endswith('/' + CONFIG)


def _configs(root):
    """Every `.purlin/config.json` below `root`, tracked or untracked and
    not ignored, as paths from `root`, `root`'s own left out, and those
    inside Purlin's records, where a run keeps copies of other projects,
    left out too."""
    return list(_kept('configs', root, lambda: _find_configs(root)))


def _find_configs(root):
    listed = _git(root, '-c', 'core.quotepath=false', 'ls-files', '-z',
                  '--cached', '--others', '--exclude-standard', '--',
                  ':(glob)**/' + CONFIG)
    found = set()
    for path in (listed or '').split('\0'):
        if path.endswith('/' + CONFIG) and not is_record(path) \
                and os.path.isfile(os.path.join(root, *path.split('/'))):
            found.add(path[:-len('/' + CONFIG)])
    return sorted(found)


def pruned(path, folders):
    """True where `path`, `/` separated from a project folder, is one of
    `folders` (`prune_dirs`' answer) or lies under one."""
    if not folders:
        return False
    parts = path.replace('\\', '/').strip('/').split('/')
    return any('/'.join(parts[:depth]) in folders
               for depth in range(1, len(parts) + 1))


def keep_own(paths, folders):
    """`paths`, in their order, less each lying in one of `folders`."""
    if not folders:
        return list(paths)
    return [path for path in paths if not pruned(path, folders)]


def prune_dirs(root):
    """Each project folder below `root`, at any depth, relative to `root`
    and `/` separated."""
    return set(_configs(root))


def descendants(root):
    """Every project folder below `root`, at any depth, as absolute paths,
    sorted."""
    return [os.path.join(os.path.abspath(root), *rel.split('/'))
            for rel in _configs(root)]


def children(root):
    """The project folders below `root` with no project between, as
    absolute paths, sorted."""
    rels = _configs(root)
    held = set(rels)
    direct = []
    for rel in rels:
        parts = rel.split('/')
        if not any('/'.join(parts[:depth]) in held
                   for depth in range(1, len(parts))):
            direct.append(rel)
    return [os.path.join(os.path.abspath(root), *rel.split('/'))
            for rel in direct]


def _holds_config(folder):
    return os.path.isfile(os.path.join(folder, *CONFIG.split('/')))


def parent(root):
    """The nearest folder above `root`, inside its git top folder, holding
    `.purlin/config.json`, or None."""
    top = toplevel(root)
    if not top:
        return None
    top = os.path.normcase(os.path.realpath(top))
    here = os.path.realpath(root)
    while os.path.normcase(here) != top:
        above = os.path.dirname(here)
        if above == here:
            return None
        here = above
        if _holds_config(here):
            return here
    return None


def is_child(root):
    """True where `root` has a parent project or its config carries `name`."""
    return parent(root) is not None or name_ok(_config_value(root, 'name'))


def _config_value(root, key):
    """`key` of `root`'s `.purlin/config.json`, or None."""
    try:
        path = os.path.join(root, *CONFIG.split('/'))
        with open(path, encoding='utf-8') as handle:
            config = json.load(handle)
    except (IOError, OSError, ValueError):
        return None
    return config.get(key) if isinstance(config, dict) else None


def subject(root, text):
    """A commit subject Purlin writes in `root`: `text`, opening on
    `<name>: ` in a child (`is_child`), as at the root elsewhere."""
    return ('%s: %s' % (project_label(root), text) if is_child(root)
            else text)


def missing_parent(root):
    """The nearest folder above `root`, inside its git top folder, whose
    `.purlin/config.json` git tracks and is not on disk, as in a sparse
    checkout that leaves the parent out; None where `root` has a parent on
    disk or no such folder."""
    if parent(root) is not None:
        return None
    top = toplevel(root)
    prefix = git_prefix(root).rstrip('/')
    if not top or not prefix:
        return None
    listed = _git(top, '-c', 'core.quotepath=false', 'ls-files', '-z',
                  '--cached', '--', ':(glob)**/' + CONFIG, CONFIG)
    held = set()
    for path in (listed or '').split('\0'):
        if path == CONFIG:
            held.add('')
        elif path.endswith('/' + CONFIG) and not is_record(path):
            held.add(path[:-len('/' + CONFIG)])
    parts = prefix.split('/')
    for depth in range(len(parts) - 1, -1, -1):
        head = '/'.join(parts[:depth])
        if head in held:
            folder = os.path.join(top, *head.split('/')) if head else top
            if not _holds_config(folder):
                return folder
    return None


def owner(path):
    """The nearest project folder at or above `path`, inside its git top
    folder, or None."""
    here = os.path.realpath(path)
    if not os.path.isdir(here):
        here = os.path.dirname(here)
    if _holds_config(here):
        return here
    return parent(here) if os.path.isdir(here) else None


def project_label(root):
    """The name a project goes by: its config's `name`, else the name its
    manifest gives, else its path from the git top folder, else, at the top
    folder, the folder's own name."""
    try:
        path = os.path.join(root, *CONFIG.split('/'))
        with open(path, encoding='utf-8') as handle:
            config = json.load(handle)
    except (IOError, OSError, ValueError):
        config = None
    name = config.get('name') if isinstance(config, dict) else None
    if name_ok(name):
        return name
    from purlin import project as project_module
    names = project_module._pyproject_names(root)
    for found in (names.get('project'), names.get('tool.poetry'),
                  project_module._package_json_name(root),
                  project_module._csproj_name(root)):
        if found:
            return found
    prefix = git_prefix(root).rstrip('/')
    return prefix or os.path.basename(os.path.abspath(root))


# ---------------------------------------------------------------------------
# Names, places and the lines about them
# ---------------------------------------------------------------------------

def name_ok(value):
    """True where `value` is a name a project's `name` may hold
    (`config_engine.name`)."""
    from config_engine import name
    return name({'name': value}) is not None


def place(folder):
    """How a line names a project folder: its path from the git top folder,
    and `the root` for the git top folder itself."""
    return git_prefix(folder).rstrip('/') or 'the root'


def ancestors(root):
    """`root`'s parent, its parent's parent and so on, nearest first."""
    found = []
    here = parent(root)
    while here and here not in found:
        found.append(here)
        here = parent(here)
    return found


def _joined(items):
    items = list(items)
    if len(items) < 2:
        return ''.join(items)
    return '%s and %s' % (', '.join(items[:-1]), items[-1])


def _count(number, word):
    return '%d %s' % (number, word if number == 1 else word + 's')


# A project's descendants that carry one name between them.
NAME_TWICE = '%s both carry it.'
NAME_MANY = '%s each carry it.'
NAME_TWICE_DO = 'Change "name" in one .purlin/config.json.'


def name_warnings(root):
    """One line per name two or more of `root`'s descendants carry, by name:
    `<name>: project name used twice. <path> and <path> both carry it.
    Change "name" in one .purlin/config.json.` `[]` where no name is
    carried twice."""
    from purlin import notices
    by_name = {}
    for folder in descendants(root):
        by_name.setdefault(project_label(folder), []).append(place(folder))
    lines = []
    for name in sorted(by_name):
        paths = sorted(by_name[name])
        if len(paths) < 2:
            continue
        lines.append(notices.line(
            'name_twice', name,
            (NAME_TWICE if len(paths) == 2 else NAME_MANY) % _joined(paths),
            NAME_TWICE_DO))
    return lines


# A folder that is no project, with projects below it.
NO_PROJECT_BELOW = ('No Purlin project here. %s below: %s. Run purlin:init '
                    'here to see them together.')


def no_project_here(folder):
    """The line for a folder holding no `.purlin/config.json` with projects
    below it, naming the nearest of them by their paths from the git top
    folder; None where it is a project or holds none below."""
    if _holds_config(folder):
        return None
    found = children(folder)
    if not found:
        return None
    return NO_PROJECT_BELOW % (_count(len(found), 'project'),
                               ', '.join(place(child) for child in found))


# ---------------------------------------------------------------------------
# Scope across projects
# ---------------------------------------------------------------------------

_GLOB_CHARS = ('*', '?', '[')


def literal_head(entry):
    """The folder or file a `> Scope:` entry names before its first glob
    character, `/` separated, with no leading or trailing `/`."""
    entry = entry.strip().replace('\\', '/').lstrip('/').rstrip('/')
    cuts = [entry.index(char) for char in _GLOB_CHARS if char in entry]
    if not cuts:
        return entry
    head = entry[:min(cuts)]
    return head.rsplit('/', 1)[0] if '/' in head else ''


def is_shared(entry):
    """True where a `> Scope:` entry is written from the git top folder,
    with a leading `/`."""
    return entry.strip().startswith('/')


def _nearest(rel, folders):
    """The deepest of `folders`, `/` separated paths, at or above the path
    `rel`; None where none is. `''` in `folders` stands for the top."""
    parts = rel.split('/') if rel else []
    for depth in range(len(parts), -1, -1):
        head = '/'.join(parts[:depth])
        if head in folders:
            return head
    return None


def _top_projects(top):
    """Every project folder in the checkout at `top`, as paths from it,
    `''` for `top` itself where it is one."""
    found = set(_configs(top))
    if _holds_config(top):
        found.add('')
    return found


def _own_and_above(root):
    """`root` and its ancestors, as paths from the git top folder."""
    return {git_prefix(folder).rstrip('/')
            for folder in [root] + ancestors(root)}


def scope_reach(root, entry, prunes=None):
    """The folder of the project, another than `root`, that a `> Scope:`
    entry reaches into, or None where the entry stays in `root`'s own files
    or in files no other project owns.

    An entry from `root`'s folder reaches into a descendant where the path
    it names before its first glob character lies in one: an entry wider
    than that, such as `**/*.py`, reaches none, and the files it matches in
    a descendant are simply not `root`'s. A shared entry, written
    `/<path>` from the git top folder, reaches into the nearest project at
    or above that path, unless that project is `root` or one of its
    ancestors, whose own files a shared entry may name. `prunes` is
    `prune_dirs(root)` where the caller has it."""
    head = literal_head(entry)
    if not is_shared(entry):
        prunes = prune_dirs(root) if prunes is None else prunes
        found = _nearest(head, prunes) if head else None
        return (os.path.join(os.path.abspath(root), *found.split('/'))
                if found else None)
    top = toplevel(root)
    if not top:
        return None
    found = _nearest(head, _top_projects(top))
    if found is None or found in _own_and_above(root):
        return None
    return os.path.join(top, *found.split('/')) if found else top


def shared_pathspecs(root, entries):
    """The git pathspecs that reach `root`'s code where its specs name
    shared paths: `.`, each shared entry of `entries` written from the git
    top folder, and an exclusion of each project folder other than
    `root`, its ancestors and its descendants, whose files a shared entry
    does not reach (`shared_files`). None where `entries` holds no shared
    entry that stays out of another project (`scope_reach`), or where
    `root` is the git top folder, whose `.` already reaches every path."""
    prefix = git_prefix(root).rstrip('/')
    top = toplevel(root)
    if not prefix or not top:
        return None
    prunes = prune_dirs(root)
    shared = sorted({entry.strip() for entry in entries or ()
                     if entry.strip() and is_shared(entry)
                     and not scope_reach(root, entry, prunes)})
    if not shared:
        return None
    from purlin import fingerprint
    allowed = _own_and_above(root)
    others = sorted(folder for folder in _top_projects(top)
                    if folder and folder not in allowed
                    and not folder.startswith(prefix + '/'))
    return (['.'] + [fingerprint.pathspec(entry, top=True) for entry in shared]
            + [':(top,exclude,literal)' + folder for folder in others])


def shared_files(root, paths):
    """`paths`, those a shared entry reached, each from `root`'s folder as
    git names it there, less each that a project other than `root` and its
    ancestors owns."""
    paths = list(paths)
    top = toplevel(root)
    if not top or not paths:
        return paths
    prefix = git_prefix(root)
    folders = _top_projects(top)
    allowed = _own_and_above(root) | {None}
    return [path for path in paths
            if _nearest(posixpath.normpath(prefix + path), folders)
            in allowed]


# ---------------------------------------------------------------------------
# Routing a spec name
# ---------------------------------------------------------------------------

class RouteError(ValueError):
    """A spec name no one project answers for; the message is the line."""


ROUTED = '%s is in the project %s.'
SPEC_TWICE = '%s each have one.'
SPEC_TWICE_DO = 'Name it as %s.'
NO_SUCH_PROJECT = ('%s: no project below this one has that name or path. '
                   'Run purlin:status to see the projects.')


def _spec_owners(root, spec):
    """The project folders among `root` and its descendants holding
    `specs/**/<spec>.md`, `root` first where it is one, found by file name
    through git alone: no spec is read."""
    listed = _git(root, '-c', 'core.quotepath=false', 'ls-files', '-z',
                  '--cached', '--others', '--exclude-standard', '--',
                  ':(glob)**/specs/**/%s.md' % spec)
    prunes = prune_dirs(root)
    owners = set()
    for path in (listed or '').split('\0'):
        if not path or is_record(path):
            continue
        owner = _nearest(path.rsplit('/', 1)[0], prunes) or ''
        rest = path[len(owner) + 1:] if owner else path
        if rest.startswith('specs/'):
            owners.add(owner)
    base = os.path.abspath(root)
    return ([base] if '' in owners else []) + [
        os.path.join(base, *rel.split('/')) for rel in sorted(owners) if rel]


def named_project(root, qualifier):
    """The descendant of `root` whose name, path from `root` or path from
    the git top folder is `qualifier`. Raises RouteError where none is, or
    where two carry that name."""
    wanted = qualifier.strip().replace('\\', '/').strip('/')
    base = os.path.abspath(root)
    matches = []
    for folder in descendants(root):
        rel = os.path.relpath(folder, base).replace(os.sep, '/')
        if wanted in (project_label(folder), rel,
                      git_prefix(folder).rstrip('/')):
            matches.append(folder)
    if len(matches) == 1:
        return matches[0]
    twice = [line for line in name_warnings(root)
             if getattr(line, 'about', None) == wanted]
    raise RouteError(twice[0] if matches and twice
                     else NO_SUCH_PROJECT % qualifier)


def route(root, spec):
    """`(project folder, spec name)` for a spec name given at `root`.

    `<name>:<spec>` and `<path>:<spec>` name a descendant outright, by its
    `name` or its path from `root` or from the git top folder. A bare name
    `root` has, or one no descendant has, stays at `root`. A bare name one
    descendant has goes there. One that two or more descendants have
    raises RouteError naming each, with the qualified form to give."""
    if ':' in spec:
        qualifier, _, name = spec.rpartition(':')
        return named_project(root, qualifier), name
    owners = _spec_owners(root, spec)
    base = os.path.abspath(root)
    if not owners or owners[0] == base:
        return base, spec
    if len(owners) == 1:
        return owners[0], spec
    from purlin import notices
    raise RouteError(notices.line(
        'spec_twice', spec,
        SPEC_TWICE % _joined([place(folder) for folder in owners]),
        SPEC_TWICE_DO % ' or '.join('%s:%s' % (project_label(folder), spec)
                                    for folder in owners)))


def routed_line(root, folder, spec):
    """`<spec> is in the project <path>.` where `folder` is not `root`,
    else None."""
    if os.path.abspath(folder) == os.path.abspath(root):
        return None
    return ROUTED % (spec, place(folder))



# ---------------------------------------------------------------------------
# A project's commands as a session in another project runs them
# ---------------------------------------------------------------------------

# A command a line names, `purlin:<command>` and its words: each runs until
# a word of the sentence around it (`_PROSE`), or a word that ends the
# sentence or the bracket it stands in.
_COMMAND_RE = re.compile(r'purlin:[a-z][a-z-]*(?: [^ ]+)*')
_PROSE = frozenset((
    'above', 'again', 'and', 'answers', 'first', 'for', 'from', 'if', 'in',
    'names', 'on', 'opens', 'or', 'runs', 'skill', 'still', 'then', 'to',
    'with'))
_ENDS = '.,;:)`'
# The lines a test tool printed, which a run quotes between these.
_QUOTED_FROM = re.compile(r'^--- .* output .*---$')
_QUOTED_TO = re.compile(r'^--- end of .* output ---$')


def _with_project_command(found, name):
    """One command found by `_COMMAND_RE`, ending ` --project <name>`, and
    each command in the rest of the line the same way."""
    words = found.group(0).split(' ')
    kept = [words[0]]
    for word in words[1:]:
        if word in _PROSE:
            break
        kept.append(word)
        if word[-1] in _ENDS:
            break
    rest = ' '.join(words[len(kept):])
    if rest:
        rest = ' ' + _COMMAND_RE.sub(
            lambda more: _with_project_command(more, name), rest)
    # A command that names a project already, or is followed by
    # `in <project>`, is left as it is.
    if '--project' in kept or rest.startswith(' in '):
        return ' '.join(kept) + rest
    last = kept[-1]
    tail = ''
    while last and last[-1] in _ENDS:
        tail, last = last[-1] + tail, last[:-1]
    command = ' '.join(kept[:-1] + ([last] if last else []))
    return '%s --project %s%s%s' % (command, name, tail, rest)


def project_command_line(line, name):
    """One line with each command it names ending ` --project <name>`,
    unless it names a project already."""
    return _COMMAND_RE.sub(lambda found: _with_project_command(found, name),
                           line)


def with_project(text, name):
    """A project's output as a session in another project reads it: each
    command its lines name carries ` --project <name>`, as a parent's
    `Next` column does, unless it names a project already. The lines a
    test tool printed are left as they are."""
    out, quoted = [], False
    for line in (text or '').split('\n'):
        if quoted or _QUOTED_FROM.match(line):
            quoted = not _QUOTED_TO.match(line)
            out.append(line)
            continue
        out.append(project_command_line(line, name))
    return '\n'.join(out)


class ProjectOutput(object):
    """A stream that writes what it is given to `stream` as `with_project`
    gives it, a line at a time. A part of a line is written as it stands
    when the stream is flushed, so a question asked with `input()` shows
    before the answer is read."""

    def __init__(self, stream, name):
        self._stream = stream
        self._name = name
        self._held = ''
        self._quoted = False

    def _line(self, line):
        if self._quoted or _QUOTED_FROM.match(line):
            self._quoted = not _QUOTED_TO.match(line)
            return line
        return project_command_line(line, self._name)

    def write(self, text):
        self._held += text
        while '\n' in self._held:
            line, self._held = self._held.split('\n', 1)
            self._stream.write(self._line(line) + '\n')
        return len(text)

    def flush(self):
        if self._held:
            self._stream.write(self._line(self._held))
            self._held = ''
        self._stream.flush()

    def __getattr__(self, name):
        return getattr(self._stream, name)


class commands_for(object):
    """`with commands_for(name):` every line printed to stdout and stderr
    inside names each command with ` --project <name>`, as a session in the
    project above runs it. `name` None changes nothing."""

    def __init__(self, name):
        self._name = name
        self._kept = None

    def __enter__(self):
        import sys
        if self._name:
            self._kept = (sys.stdout, sys.stderr)
            sys.stdout = ProjectOutput(sys.stdout, self._name)
            sys.stderr = ProjectOutput(sys.stderr, self._name)
        return self

    def __exit__(self, *_exc):
        import sys
        if self._kept:
            for stream in (sys.stdout, sys.stderr):
                try:
                    stream.flush()
                except (IOError, OSError, ValueError):
                    pass
            sys.stdout, sys.stderr = self._kept
        return False


# ---------------------------------------------------------------------------
# The command line, for an agent applying the boundary
# ---------------------------------------------------------------------------

USAGE = 'Usage: projects.py --owner <path> | --tree [--project-root DIR]'
NO_OWNER = '%s: no Purlin project holds it.'


def _from_top(folder):
    """A project folder's path from the git top folder, `.` for the top."""
    return git_prefix(folder).rstrip('/') or '.'


def tree_lines(start):
    """One line per project from `start` down: `start` first, then each
    project below it, a child after its parent and children by path, each
    `<label>\\t<path from the git top folder>`, indented two spaces for
    each level below `start`."""
    lines = []

    def visit(folder, depth):
        lines.append('%s%s\t%s' % ('  ' * depth, project_label(folder),
                                   _from_top(folder)))
        for child in children(folder):
            visit(child, depth + 1)
    visit(start, 0)
    return lines


def main(argv=None):
    """`--owner <path>` prints the path from the git top folder of the
    project owning `path`, `.` for the top, a tab and its label, or
    NO_OWNER and exits 1. `--tree` prints `tree_lines` from the project of
    `--project-root`, the working folder by default. A wrong command line
    prints one `purlin:` line and the usage to stderr and exits 2."""
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (['--help'], ['-h']):
        print(USAGE)
        return 0
    if len(args) == 2 and args[0] == '--owner':
        found = owner(os.path.abspath(args[1]))
        if not found:
            print(NO_OWNER % args[1])
            return 1
        print('%s\t%s' % (_from_top(found), project_label(found)))
        return 0
    if args[:1] == ['--tree'] and (len(args) == 1 or (
            len(args) == 3 and args[1] == '--project-root')):
        here = os.path.abspath(args[2] if len(args) == 3 else '.')
        print('\n'.join(tree_lines(owner(here) or here)))
        return 0
    wrong = ('unknown argument %s' % args[0]
             if args and args[0] not in ('--owner', '--tree')
             else 'name --owner <path> or --tree')
    print('purlin: %s.' % wrong, file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == '__main__':
    import sys as _sys
    # Run as a script, the folder this file sits in comes first on the path;
    # the folder above it takes its place, so `purlin.*` is found.
    _sys.path[0] = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    from purlin import projects as _projects
    _sys.exit(_projects.main())
