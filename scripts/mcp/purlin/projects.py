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
- `project_label(root)`: the config's `name`, else a manifest's name, else
  the path from the git top folder.
- `prune_dirs(root)`: each descendant's folder relative to `root`, which a
  walk of `root`'s files skips.
"""

import json
import os
import subprocess

CONFIG = '.purlin/config.json'
# Purlin's own records, which no fingerprint and no dirtiness reads, at any
# depth of a project's folder.
RECORD_DIRS = ('.purlin/evidence/', '.purlin/runtime/')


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
    found = _git(root, 'rev-parse', '--show-prefix')
    return (found or '').strip()


def toplevel(root):
    """The git top folder of `root`'s checkout, or None outside one."""
    found = _git(root, 'rev-parse', '--show-toplevel')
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


def _configs(root):
    """Every `.purlin/config.json` below `root`, tracked or untracked and
    not ignored, as paths from `root`, `root`'s own left out."""
    listed = _git(root, '-c', 'core.quotepath=false', 'ls-files', '-z',
                  '--cached', '--others', '--exclude-standard', '--',
                  ':(glob)**/' + CONFIG)
    found = set()
    for path in (listed or '').split('\0'):
        if path.endswith('/' + CONFIG) and os.path.isfile(
                os.path.join(root, *path.split('/'))):
            found.add(path[:-len('/' + CONFIG)])
    return sorted(found)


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
    if isinstance(name, str) and name.strip():
        return name.strip()
    from purlin import project as project_module
    names = project_module._pyproject_names(root)
    for found in (names.get('project'), names.get('tool.poetry'),
                  project_module._package_json_name(root),
                  project_module._csproj_name(root)):
        if found:
            return found
    prefix = git_prefix(root).rstrip('/')
    return prefix or os.path.basename(os.path.abspath(root))
