"""The fingerprint of a feature: what its evidence was taken over.

A fingerprint has three parts, each a sha256 hex string:

    spec   the spec's own rule and proof lines
    code   the files its `> Scope:` names, less those of the projects below
           it; for an anchor, the project: every tracked file but `RECORDS`,
           Purlin's records and the settings file, the projects below it
           included less their own of both. In a project with children an
           anchor's code is split in parts, one per child's folder and one
           for the project's own files (`anchor_parts`), which its
           fingerprint holds as `parts`
    tests  the test files that carry a marker for it

A fingerprint taken now also holds `version`, `VERSION`. One stored with no
`version` was written by Purlin 0.10.4 or earlier, whose `tests` part also
covered the `tests` setting of `.purlin/config.json`: it is compared with
that part as 0.10.4 took it (`legacy_tests`), and its `parts` as 0.10.4
took them, each child's settings file covered (`OlderParts`), so the upgrade
outdates nothing. A settings edit changes no part of a fingerprint taken now. How the
feature's tests are run is kept beside the fingerprint, as the section's
`command` (`command_hash`): `carry_plan` and a sign-off read it, and no cell
does.

Every file is read from the working tree through `git hash-object`, so an edit
counts before it is committed. A file git does not track and does not ignore
(`loose_files`) counts too, since the tests run on it: any such file under a
`> Scope:`, and in an anchor one of code (`projects.is_code`), so a note beside
the code ends no anchor's result. `git add` and a commit then change nothing. One
beside the tests that no part covers is named instead (`beside_tests`).

`> Description:` and every other metadata field are outside the `spec` part,
so rewording a description leaves every fingerprint as it was.

`references/formats/evidence_format.md` documents where a fingerprint is
stored and how a stored one is compared with one taken now. `selection` is
that compare, made for every feature at once: it is what a run with no
feature named runs.
"""

import bisect
import hashlib
import json
import os
import posixpath
import subprocess
import sys

_MCP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _MCP_DIR not in sys.path:
    sys.path.insert(0, _MCP_DIR)

from purlin import markers as markers_module                  # noqa: E402
from purlin import projects as projects_module                # noqa: E402
from purlin import specs as specs_module                      # noqa: E402

# The three parts, in the order a message names them.
PARTS = ('spec', 'code', 'tests')

# The `version` of a fingerprint taken now: its `tests` part covers the
# marked test files alone and its `parts` no settings file. A stored
# fingerprint with no `version` is 0.10.4's.
VERSION = 2


class Fingerprint(dict):
    """A fingerprint taken now: a dict, and three values `dict(found)` drops.
    `legacy_tests` is the `tests` part as Purlin 0.10.4 took it, which a
    stored fingerprint with no `version` is compared with; it is never
    written; `older_parts` says the same of its `parts` (`OlderParts`), None
    where it holds none. `command` is `command_hash`'s answer, which a run writes in the
    section beside the fingerprint. `outside(section, path)` says why code no
    spec covers ends the results of a section of the evidence file `path`,
    else None (`uncovered`)."""
    legacy_tests = None
    older_parts = None
    command = None
    outside = staticmethod(lambda section, path: None)


_GLOB_CHARS = ('*', '?', '[')

# What no anchor's code part reads: the records Purlin itself writes, the
# results of every run, the evidence package and its sign-offs; and the
# settings file, so a settings edit alone ends no result. Nor the file Purlin
# writes for the project's agent (`projects.is_written`), at any depth, so an
# update that writes it ends none either.
RECORDS = (':(exclude).purlin/evidence', ':(exclude).purlin/config.json')


# ---------------------------------------------------------------------------
# git
# ---------------------------------------------------------------------------

def _git_lines(project_root, args, stdin=None):
    """NUL-separated output of one git command, or `None` when git failed."""
    text = _git_text(project_root, args, stdin)
    return None if text is None else [
        part for part in text.split('\0') if part]


def _git_text(project_root, args, stdin=None):
    """What one git command prints, or `None` when git failed."""
    try:
        result = subprocess.run(
            ['git'] + list(args), capture_output=True, cwd=project_root,
            input=stdin.encode('utf-8') if stdin is not None else None,
            timeout=60)
    except (subprocess.SubprocessError, OSError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.decode('utf-8', 'replace')


def blob_ids(project_root, paths):
    """`{path: blob id}` for each path, read from the working tree.

    A path that is not a file on the disk, or that git cannot hash, maps to
    `''`, so a deleted file changes a hash rather than raising.
    """
    ids = {path: '' for path in paths}
    # `--stdin-paths` reads each path from the git top folder wherever it
    # runs, so each is given from there.
    prefix = projects_module.git_prefix(project_root)
    asked = [(path, posixpath.normpath(prefix + path) if prefix else path)
             for path in paths if '\n' not in path]
    held = _index_ids(project_root, [name for _path, name in asked])
    present, named = [], []
    for path, name in asked:
        if held.get(name):
            # The index holds what `hash-object` would answer for it.
            ids[path] = held[name]
        elif os.path.isfile(os.path.join(project_root, path)):
            present.append(path)
            named.append(name)
    if not present:
        return ids
    try:
        result = subprocess.run(
            ['git', 'hash-object', '--stdin-paths'], capture_output=True,
            cwd=project_root, input='\n'.join(named).encode('utf-8'),
            timeout=120)
    except (subprocess.SubprocessError, OSError):
        return ids
    lines = result.stdout.decode('utf-8', 'replace').split()
    if result.returncode != 0 or len(lines) != len(present):
        # One unreadable path fails the whole batch; hash one at a time so
        # every other path still answers.
        for path in present:
            ids[path] = _one_blob_id(project_root, path)
        return ids
    ids.update(zip(present, lines))
    return ids


def _index(project_root):
    """`(entries, changed)` for the checkout `project_root` is in, read once
    per checkout while a `projects.snapshot` call runs, or None outside one or
    where git fails, so a caller that changes files between two reads is
    never answered from an old index. `entries` is `[(path, tag, mode, blob
    id, stage)]`, each path from the git top folder, as `git ls-files -s -v`
    gives them; `changed` is the set of paths `git ls-files -m` names."""
    if not projects_module.in_snapshot():
        return None
    top = projects_module.toplevel(project_root)
    if not top:
        return None
    return projects_module.kept_now('index', top, lambda: _read_index(top))


def _read_index(top):
    staged, changed = side_by_side(
        lambda: _git_lines(top, ['ls-files', '-s', '-v', '-z']),
        lambda: _git_lines(top, ['ls-files', '-m', '-z']))
    if staged is None or changed is None:
        return None
    entries = []
    for entry in staged:
        head, _, path = entry.partition('\t')
        fields = head.split()
        if len(fields) == 4:
            entries.append((path, fields[0], fields[1], fields[2], fields[3]))
    return entries, set(changed)


def side_by_side(*calls):
    """What each of `calls` returns, in their order, run at the same time."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return [found.result() for found in
                [pool.submit(call) for call in calls]]


def _clean_index(project_root):
    """`{path from the git top folder: blob id}` for each regular file the
    index holds at stage 0, marked neither assume-unchanged nor
    skip-worktree, that `git ls-files -m` does not name: the files git reads
    as unchanged. `{}` outside a `projects.snapshot` call, and where
    `core.trustctime` is false or `core.checkStat` is `minimal`: git then
    reads an edit that keeps a file's size and time as no change."""
    read = _index(project_root)
    if read is None:
        return {}
    top = projects_module.toplevel(project_root)

    def clean():
        settings = _git_settings(top)
        if _is_off(settings.get('core.trustctime')) or (settings.get(
                'core.checkstat') or '').lower() == 'minimal':
            return {}
        entries, changed = read
        return {path: blob for path, tag, mode, blob, stage in entries
                if tag == 'H' and mode in ('100644', '100755')
                and stage == '0' and path not in changed}
    return projects_module.kept_now('clean_index', top, clean)


def _git_settings(top):
    """The git settings that decide whether git sees an edit and what it
    writes for a file, `{name in lower case: value}`, the last value of
    each, read once while a `projects.snapshot` call runs."""
    def read():
        found = {}
        for line in _git_lines(top, [
                'config', '-z', '--get-regexp',
                r'^(core\.(trustctime|checkstat|autocrlf)'
                r'|filter\..*\.(clean|process))$']) or ():
            name, _, value = line.partition('\n')
            found[name] = value
        return found
    return projects_module.kept_now('git_settings', top, read)


def _is_off(value):
    """True for a git setting that is given and reads false."""
    return value is not None and value.lower() in ('false', 'no', 'off', '0')


# The attributes under which git writes a file otherwise than it holds it.
_CONVERTING = ('text', 'eol', 'crlf', 'filter', 'ident',
               'working-tree-encoding')
_NOT_SET = ('unspecified', 'unset')


def loose_files(project_root):
    """The files git does not track that count as the project's own
    (`projects.untracked`), from the git top folder, less the report files the
    `tests` settings of it and of the projects below it name: each run writes
    those again."""
    def read():
        found = projects_module.untracked(project_root)
        if not found:
            return found
        reports = set()
        for folder in [project_root] + projects_module.descendants(
                project_root):
            prefix = projects_module.git_prefix(folder)
            for suite in markers_module.read_suites(folder)[0]:
                path = suite.report_path()
                if path and path != '-':
                    reports.add(posixpath.normpath(
                        prefix + path.replace(os.sep, '/')))
        return found - reports
    return projects_module.kept_now('loose', project_root, read)


def _own_loose(project_root):
    """`loose_files` inside the project's folder, as paths from it."""
    return projects_module.to_project_paths(project_root, sorted(
        loose_files(project_root)))


def _loose_code(project_root):
    """The files of code among `_own_loose`, those of the projects below
    included: what an anchor covers of the files git does not track."""
    return [path for path in _own_loose(project_root)
            if projects_module.is_code(path)]


def _listed(project_root, spec):
    """The files `git ls-files` lists for the pathspec `spec` and those of
    `loose_files` it reaches, or None where git fails."""
    tracked = _git_lines(project_root, ['ls-files', '-z', '--', spec])
    known = loose_files(project_root)
    if tracked is None or not known:
        return tracked
    prefix = projects_module.git_prefix(project_root)
    return tracked + [
        path for path in _git_lines(project_root, [
            'ls-files', '-z', '--others', '--exclude-standard', '--', spec])
        or () if posixpath.normpath(prefix + path) in known]


def look_ahead(project_root, features, index):
    """Ask git once for what `blob_ids` needs to know of every file the
    fingerprints of `features` read, `{name: its spec}`, `index` being
    `marker_index`'s answer: a status then asks nothing of the other files
    of a large tree, and nothing again per feature. Nothing outside a
    `projects.snapshot` call."""
    if not projects_module.in_snapshot():
        return
    if not features:
        return
    paths = set()
    for name, info in features.items():
        paths.update(marker_files(project_root, name, index))
        if not info.get('is_anchor'):
            paths.update(expand_scope(project_root,
                                      info.get('scope') or [])[0])
    prefix = projects_module.git_prefix(project_root)
    _index_ids(project_root, [posixpath.normpath(prefix + path)
                              if prefix else path for path in paths])


def _index_ids(project_root, paths):
    """`{path from the git top folder: blob id}` holding, for each of
    `paths`, the id the index holds where it is the one `git hash-object`
    gives for what the disk holds, else None or nothing, so a status and a
    run, which hashes every file, take the same fingerprint. What git says
    of a path is asked once while a `projects.snapshot` call runs.

    git reads a file as unchanged from its size and time (`_clean_index`),
    though the line-ending settings, the attributes and the filters of today
    would write another blob for it. Not answered, and so hashed:

    - a file a filter that runs here, `ident` or `working-tree-encoding`
      converts;
    - a file whose line endings git converts and whose blob holds a carriage
      return, as one committed with CRLF before `* text=auto` was written;
    - any other file whose size is not its blob's, as one checked out with
      CRLF under a setting since taken out.

    None is answered while a `.gitattributes` is deleted and not committed.
    """
    clean = _clean_index(project_root)
    if not clean:
        return {}
    top = projects_module.toplevel(project_root)
    known = projects_module.kept_now('index_ids', top, dict)
    asked = {path: clean[path] for path in paths
             if path in clean and path not in known}
    if asked:
        found = _unconverted(top, asked)
        known.update((path, found.get(path)) for path in asked)
    return known


def _unconverted(top, clean):
    if any(path.rsplit('/', 1)[-1] == '.gitattributes'
           and not os.path.exists(os.path.join(top, path))
           for path in _index(top)[1]):
        return {}
    paths = sorted(clean)
    blobs = sorted(set(clean.values()))
    given, sizes = side_by_side(
        lambda: _attributes(top, paths),
        lambda: _git_text(top, ['cat-file', '--batch-check=%(objectsize)'],
                          '\n'.join(blobs) + '\n'))
    if given is None or sizes is None:
        return {}
    sizes = dict(zip(blobs, sizes.split('\n')))
    settings = _git_settings(top)
    line_ends = settings.get('core.autocrlf') is not None \
        and not _is_off(settings['core.autocrlf'])
    kept, converted = {}, {}
    for path in paths:
        attributes = given.get(path) or {}
        name = attributes.get('filter')
        if 'ident' in attributes or 'working-tree-encoding' in attributes \
                or name and any('filter.%s.%s' % (name, kind) in settings
                                for kind in ('clean', 'process')):
            continue
        if _converts_line_ends(attributes, line_ends):
            converted[path] = clean[path]
            continue
        try:
            size = os.stat(os.path.join(top, path)).st_size
        except (OSError, ValueError):
            continue
        if sizes.get(clean[path]) == str(size):
            kept[path] = clean[path]
    if converted:
        holding = _holding_a_return(top, converted)
        if holding is not None:
            kept.update((path, blob) for path, blob in converted.items()
                        if path not in holding)
    return kept


# Up to this many paths, asking git of each costs no more than finding out
# whether it need be asked at all.
_FEW = 1000


def _attributes(top, paths):
    """`{path: {attribute: value}}` for the attributes of `_CONVERTING` git
    gives each of `paths`, a path with none left out, or None where git
    fails. git is not asked of a long list where no attributes file could
    name one of them."""
    if len(paths) > _FEW and not _any_attributes(top, paths):
        return {}
    said = _git_text(top, ['check-attr', '-z', '--stdin']
                     + list(_CONVERTING), '\0'.join(paths) + '\0')
    if said is None:
        return None
    said = said.split('\0')
    given = {}
    for at in range(0, len(said) - 2, 3):
        if said[at + 2] not in _NOT_SET or said[at + 2] == 'unset' \
                and said[at + 1] in ('text', 'crlf'):
            given.setdefault(said[at], {})[said[at + 1]] = said[at + 2]
    return given


def _any_attributes(top, paths):
    """False where there is no attributes file git would read for one of
    `paths`: no `.gitattributes`, tracked or not, in the folder of one or a
    folder above it, no `info/attributes`, and neither the person's nor the
    machine's. True where git cannot say where those two sit, as before git
    2.41."""
    if any(entry[0].endswith('.gitattributes') for entry in _index(top)[0]):
        return True
    folders = {''}
    for path in paths:
        folder = posixpath.dirname(path)
        while folder not in folders:
            folders.add(folder)
            folder = posixpath.dirname(folder)
    if any(os.path.exists(os.path.join(top, folder, '.gitattributes'))
           for folder in folders):
        return True
    named = side_by_side(
        lambda: _git_text(top, ['rev-parse', '--git-path',
                                'info/attributes']),
        lambda: _git_text(top, ['var', 'GIT_ATTR_GLOBAL']),
        lambda: _git_text(top, ['var', 'GIT_ATTR_SYSTEM']))
    return any(name is None or os.path.exists(
        os.path.join(top, name.strip())) for name in named)


def _converts_line_ends(attributes, line_ends):
    """True where git writes a file with these attributes with LF line ends;
    `line_ends` is whether `core.autocrlf` is on."""
    if attributes.get('text') == 'unset':
        return False
    if 'text' in attributes or 'eol' in attributes:
        return True
    if 'crlf' in attributes:
        return attributes['crlf'] != 'unset'
    return line_ends


def _holding_a_return(top, paths):
    """The paths whose blob in the index holds a carriage return, every one
    of `paths` that does among them, or None where git cannot say. A short
    list is given to git, a long one is found by reading the whole index."""
    named = [':(top,literal)' + path for path in paths] \
        if len(paths) <= 100 else []
    try:
        result = subprocess.run(
            ['git', '-c', 'grep.fullName=true', 'grep', '--cached', '-l',
             '-z', '--no-color', '--no-recurse-submodules', '--no-textconv',
             '-F', '-e', '\r', '--'] + named, capture_output=True, cwd=top,
            timeout=60)
    except (subprocess.SubprocessError, OSError):
        return None
    # 1 is `git grep` finding nothing.
    if result.returncode not in (0, 1):
        return None
    return set(result.stdout.decode('utf-8', 'replace').split('\0'))


def _one_blob_id(project_root, path):
    try:
        result = subprocess.run(
            ['git', 'hash-object', '--', path], capture_output=True,
            cwd=project_root, timeout=10)
    except (subprocess.SubprocessError, OSError):
        return ''
    if result.returncode != 0:
        return ''
    return result.stdout.decode('utf-8', 'replace').strip()


def blob_id(project_root, path):
    """The blob id of one working-tree file, or `''`."""
    return blob_ids(project_root, [path])[path]


def _hash_lines(lines):
    digest = hashlib.sha256()
    digest.update('\n'.join(sorted(lines)).encode('utf-8'))
    return digest.hexdigest()


def _files_part(project_root, paths):
    ids = blob_ids(project_root, sorted(set(paths)))
    return _hash_lines('%s %s' % (path, ids[path]) for path in ids)


# ---------------------------------------------------------------------------
# code
# ---------------------------------------------------------------------------

def pathspec(entry, top=False):
    """The git pathspec for one `> Scope:` entry.

    An entry holding `*`, `?` or `[` is a glob, so `scripts/**/*.py` reaches
    every Python file under `scripts/` and `src/*.py` stops at `src/`. Any
    other entry is a literal path: a file names itself and a directory names
    every file under it. With `top`, the entry, its leading `/` taken off,
    is a path from the git top folder.
    """
    entry = entry.strip().rstrip('/')
    magic = 'top,' if top else ''
    if top:
        entry = entry.lstrip('/')
    if any(char in entry for char in _GLOB_CHARS):
        return ':(%sglob)' % magic + entry
    return ':(%sliteral)' % magic + entry


def expand_scope(project_root, scope):
    """`(files, unmatched)` for a list of `> Scope:` entries.

    `files` is every file the entries reach, tracked or not
    (`loose_files`), sorted and without
    repeats, less each in a descendant project's folder: those files are
    that project's. `unmatched` lists, in the order given, each entry that
    reaches no file: a path that does not exist, a glob that matches
    nothing, or a file git ignores.

    An entry written from the git top folder, `/libs/common/**`, is a
    shared path: it reaches the files there that no project other than
    this one and its ancestors owns, each named from the project's folder
    as git names it (`../../libs/common/x.py`). An entry reaching into
    another project (`projects.scope_reach`) is dropped, in neither list:
    the specs warn of it (`specs.spec_mistakes`).
    """
    files = set()
    unmatched = []
    prunes = projects_module.prune_dirs(project_root)
    for entry in scope or ():
        entry = entry.strip()
        if not entry:
            continue
        if projects_module.scope_reach(project_root, entry, prunes):
            continue
        found = projects_module.kept_now(
            ('scope', entry), project_root,
            lambda entry=entry: _entry_files(project_root, entry, prunes))
        if not found:
            unmatched.append(entry)
        files.update(found)
    return sorted(files), unmatched


def _entry_files(project_root, entry, prunes):
    """The files one `> Scope:` entry reaches, as `expand_scope`
    counts them: a tuple, so an answer kept for the whole of one status
    is never changed by a caller."""
    if projects_module.is_shared(entry):
        return tuple(projects_module.shared_files(project_root, _listed(
            project_root, pathspec(entry, top=True)) or []))
    listed = _under(project_root, entry)
    if listed is None:
        listed = _listed(project_root, pathspec(entry)) or []
    return tuple(projects_module.keep_own(listed, prunes))


def _under(project_root, entry):
    """What `_listed` answers for one entry that is a plain path inside
    the project's folder, from the index read once (`_index`), or None where
    git has to be asked: a glob, a path not written plainly, and outside a
    `projects.snapshot` call."""
    entry = entry.strip().rstrip('/')
    if any(char in entry for char in _GLOB_CHARS + ("\\",)) \
            or posixpath.normpath(entry) != entry \
            or entry.split('/')[0] in ('', '.', '..'):
        return None
    read = _index(project_root)
    if read is None:
        return None
    prefix = projects_module.git_prefix(project_root)
    paths = projects_module.kept_now(
        'index_paths', projects_module.toplevel(project_root),
        lambda: sorted({entry[0] for entry in read[0]}.union(
            loose_files(project_root))))
    whole, found = prefix + entry, []
    at = bisect.bisect_left(paths, whole)
    if at < len(paths) and paths[at] == whole:
        found.append(entry)
    at = bisect.bisect_left(paths, whole + '/')
    while at < len(paths) and paths[at].startswith(whole + '/'):
        found.append(paths[at][len(prefix):])
        at += 1
    return found


def code_hash(project_root, scope):
    """The `code` part: sha256 over `<path> <blob>` for each file in scope.

    A scope naming nothing, or naming only paths that reach no file,
    hashes to the sha256 of the empty string. The file Purlin writes for the
    project's agent counts only where an entry names it, not a folder of it.
    """
    files, _ = expand_scope(project_root, scope)
    named = {entry.strip() for entry in scope or ()}
    return _files_part(project_root, [
        path for path in files
        if path in named or not projects_module.is_written(path)])


def project_files(project_root):
    """Every tracked file but `RECORDS`, and each file of code git does not
    track (`_loose_code`), sorted: what an anchor covers. The folders of the
    projects below are covered too, less, at any depth, Purlin's records
    (`projects.is_record`) and the file it writes for the agent."""
    found = _git_lines(project_root, ['ls-files', '-z', '--'] + list(RECORDS))
    return sorted(set(_loose_code(project_root)).union(
        path for path in found or () if not projects_module.is_record(path)
        and not projects_module.is_written(path)))


def project_hash(project_root, skip=()):
    """The `code` part of an anchor: `_files_part` over `project_files`,
    less each file in one of the folders `skip` names, each path `/`
    separated and taken off the project folder.

    The blob id of a regular file git reads as unchanged comes from the
    index (`git ls-files -s`); only the files `git ls-files -m` names, any
    link or submodule, and the files of code git does not track are read
    in the working tree. The answer
    equals `_files_part(project_root, project_files(project_root))`, and a
    large project is not read whole on every status.
    """
    staged, changed = _own_index(project_root)
    skip = set(skip)
    if staged is None or changed is None:
        return _files_part(project_root, projects_module.keep_own(
            project_files(project_root), skip))
    changed = set(changed)
    ids = {}
    slow = projects_module.keep_own(_loose_code(project_root), skip)
    for entry in staged:
        head, _, path = entry.partition('\t')
        if projects_module.is_record(path) \
                or projects_module.is_written(path) \
                or projects_module.pruned(path, skip):
            continue
        fields = head.split()
        if (len(fields) == 3 and fields[0] in ('100644', '100755')
                and fields[2] == '0' and path not in changed):
            ids[path] = fields[1]
        else:
            slow.append(path)
    ids.update(blob_ids(project_root, sorted(set(slow) - set(ids))))
    return _hash_lines('%s %s' % (path, ids[path]) for path in ids)


def _own_index(project_root):
    """`(staged, changed)` as `git ls-files -s -z` and `git ls-files -m -z`
    give them in `project_root`, `RECORDS` left out: from the index read
    once (`_index`) while a `projects.snapshot` call runs, else from git."""
    read = _index(project_root)
    if read is None:
        return (_git_lines(project_root,
                           ['ls-files', '-s', '-z', '--'] + list(RECORDS)),
                _git_lines(project_root,
                           ['ls-files', '-m', '-z', '--'] + list(RECORDS)))
    entries, changed = read
    prefix = projects_module.git_prefix(project_root)

    def own(path):
        if prefix and not path.startswith(prefix):
            return None
        path = path[len(prefix):]
        if path == '.purlin/config.json' or path == '.purlin/evidence' \
                or path.startswith('.purlin/evidence/'):
            return None
        return path
    staged = []
    for path, _tag, mode, blob, stage in entries:
        mine = own(path)
        if mine is not None:
            staged.append('%s %s %s\t%s' % (mode, blob, stage, mine))
    return staged, set(filter(None, (own(path) for path in changed)))


# The part of an anchor's code that is the project's own files, beside one
# part per direct child's folder.
OWN_PART = '.'
# How a part read from a clean folder's git trees opens.
TREE = 'tree:'


def code_part(project_root, info, cache=None):
    """The `code` part of one spec's fingerprint.

    `project_hash` for an anchor of a project with no project below it,
    `parts_hash` of `anchor_parts` for an anchor of one with children, and
    `code_hash` of its `> Scope:` otherwise. `cache` is a dict a caller
    passes to take the project hash once for many anchors.
    """
    if not info.get('is_anchor'):
        return code_hash(project_root, info.get('scope') or [])
    parts = anchor_parts(project_root, cache)
    if parts is not None:
        return parts_hash(parts)
    if cache is None:
        return project_hash(project_root)
    if 'project_hash' not in cache:
        cache['project_hash'] = project_hash(project_root)
    return cache['project_hash']


def parts_hash(parts):
    """The `code` part of an anchor whose code is split in parts: sha256
    over `<folder> <part>` for each part."""
    return _hash_lines('%s %s' % (folder, value)
                       for folder, value in parts.items())


def anchor_parts(project_root, cache=None):
    """`{folder: part}` for an anchor of a project with children, or None
    for a project with no project below it, whose anchors keep one `code`
    part over every file.

    One part is the project's own files, under `OWN_PART`: every tracked
    file but `RECORDS` outside the children's folders, hashed file by
    file. Each direct child's folder, its own descendants included, is one
    more, keyed by its path from the project folder, Purlin's records and
    the settings files at any depth left out of each:

    - a folder with no change git sees outside those files is read from
      git's trees at HEAD (`tree_lines`), `tree:<sha256>`;
    - a folder with such a change, or a checkout with no commit, is hashed
      file by file from the working tree, a bare sha256, which no `tree:`
      part ever equals.

    So a commit in one child changes that child's part alone, and one that
    changes only its settings, as `purlin:init --update` makes, changes none.
    `cache` also takes what `OlderParts` reads.
    """
    if cache is not None and 'parts' in cache:
        return cache['parts']
    found = None
    kids = projects_module.children(project_root)
    if kids:
        base = os.path.abspath(project_root)
        folders = [os.path.relpath(kid, base).replace(os.sep, '/')
                   for kid in kids]
        found = {OWN_PART: project_hash(project_root, folders)}
        holders = projects_module.prune_dirs(project_root)
        changed = changed_folders(project_root, folders)
        read = {}
        for folder in folders:
            lines = None if folder in changed else tree_lines(
                project_root, folder, holders)
            read[folder] = (TREE, lines) if lines else (
                '', _file_lines(project_root, folder))
            found[folder] = _lines_part(*read[folder])
        if cache is not None:
            cache['older_parts'] = OlderParts(project_root, read)
    if cache is not None:
        cache['parts'] = found
    return found


def _lines_part(opening, lines, settings=()):
    """A part: `opening`, then the sha256 over `lines`, `{path: id}`, the
    settings files left out, with `settings`, another such dict, added."""
    kept = [(path, held) for path, held in lines.items()
            if not projects_module.is_settings(path)]
    return opening + _hash_lines('%s %s' % pair for pair in
                                 kept + list(dict(settings).items()))


class OlderParts(object):
    """The child parts of an anchor as Purlin 0.10.4 took them,
    each covering the child's settings files, so that an upgrade, which
    writes the new version in each, outdates nothing.

    A part stored then is current where it is the part taken now with the
    settings files of some commit on this branch added: everything else it
    covers is as it is now. Nothing is asked of git until such a part is
    compared."""

    # How many commits that changed a settings file are read back.
    COMMITS = 200

    def __init__(self, project_root, read):
        self._root = project_root
        # `{folder: (opening, {path: id})}`, the settings files among them.
        self._read = read
        self._now = self._past = None

    def now(self):
        """`{folder: part}`, each child's part as 0.10.4 would take it: a
        folder whose settings file is changed and not committed is hashed
        file by file."""
        if self._now is None:
            changed = changed_folders(self._root, list(self._read), True)
            self._now = {}
            for folder, (opening, lines) in self._read.items():
                if opening and folder in changed:
                    opening, lines = '', _file_lines(self._root, folder)
                self._now[folder] = _lines_part(opening, lines,
                                                self._settings(lines))
        return self._now

    def current(self, folder, stored):
        """True where `stored`, a part of `folder` 0.10.4 took, was taken
        over what the folder holds now, its settings files aside."""
        opening, lines = self._read.get(folder) or ('', {})
        if not lines or self.now()[folder] == stored:
            return bool(lines)
        held = self._settings(lines)
        if _lines_part(opening, lines, held) == stored:
            return True
        for changes in self._changes():
            mine = {path: old for path, old in changes.items()
                    if path.startswith(folder + '/')}
            if not mine:
                continue
            held.update(mine)
            if _lines_part(opening, lines, {
                    path: old for path, old in held.items()
                    if old.strip('0')}) == stored:
                return True
        return False

    @staticmethod
    def _settings(lines):
        return {path: held for path, held in lines.items()
                if projects_module.is_settings(path)}

    def _changes(self):
        """`[{path: the id it held before}]`, one per commit of this branch
        that changed a settings file of a child, newest first; an id of
        zeros where that commit added the file."""
        if self._past is None:
            paths = sorted(path for _opening, lines in self._read.values()
                           for path in self._settings(lines))
            said = _git_text(self._root, [
                '-c', 'core.quotePath=false', 'log', '--first-parent', '-m', '--raw', '--no-abbrev',
                '--no-renames', '--relative', '--format=%x01',
                '-n', str(self.COMMITS), 'HEAD', '--']
                + [':(literal)' + path for path in paths]) if paths else ''
            self._past = [{
                line.split('\t', 1)[1]: line.split()[2]
                for line in entry.splitlines() if line.startswith(':')}
                for entry in (said or '').split('\x01')]
        return self._past


def changed_folders(project_root, folders, settings=False):
    """The folders of `folders` holding a tracked file git sees changed,
    staged or not, or a file of code it does not track, outside Purlin's
    records and, without `settings`, the settings files."""
    entries = projects_module.status_entries(
        project_root, '--untracked-files=no', '--no-renames',
        paths=[':(literal)' + folder for folder in folders])
    found = set()
    for path in [path for _code, path in entries or ()] \
            + _loose_code(project_root):
        if projects_module.is_record(path) \
                or projects_module.is_written(path) \
                or projects_module.is_settings(path) and not settings:
            continue
        for folder in folders:
            if projects_module.pruned(path, {folder}):
                found.add(folder)
    return found


def _file_lines(project_root, folder):
    """`{path: blob id}`, read from the working tree, for the tracked files
    under `folder` and the files of code git does not track there, Purlin's
    records and the file it writes for the agent left out."""
    listed = _git_lines(project_root,
                        ['ls-files', '-z', '--', ':(literal)' + folder])
    return blob_ids(project_root, sorted({
        path for path in listed or () if not projects_module.is_record(path)
        and not projects_module.is_written(path)
    }.union(path for path in _loose_code(project_root)
            if projects_module.pruned(path, {folder}))))


def tree_lines(project_root, folder, holders):
    """`{path: object id}` for a folder read from git's trees at HEAD, or
    None where HEAD holds none.

    The folder's entries are listed with `git ls-tree`, and so are those of
    each folder between it and a project folder inside it, and of that
    project's `.purlin/`, leaving out `.purlin/evidence/` and
    `.purlin/runtime/`. Every other entry is named by its own object id, a
    folder by its tree's: one git call, whatever the size of the folder, and
    one more where a project folder holds `.claude/` (`_without_written`).
    `holders` is `projects.prune_dirs(project_root)`.
    """
    inside = sorted(holder for holder in set(holders) | {folder}
                    if holder == folder or holder.startswith(folder + '/'))
    opened = set()
    for holder in inside:
        parts = holder.split('/')
        for depth in range(folder.count('/') + 1, len(parts) + 1):
            opened.add('/'.join(parts[:depth]))
        opened.add(holder + '/.purlin')
    listed = _git_lines(project_root, ['ls-tree', '-z', 'HEAD', '--']
                        + [path + '/' for path in sorted(opened)])
    if not listed:
        return None
    lines = {}
    for entry in listed:
        head, _, path = entry.partition('\t')
        fields = head.split()
        if len(fields) != 3 or path in opened \
                or projects_module.is_record(path + '/'):
            continue
        lines[path] = fields[2]
    for holder in inside:
        if holder + '/.claude' in lines:
            _without_written(project_root, holder, lines)
    return lines


def _without_written(project_root, holder, lines):
    """Give `lines`' entry for the `.claude/` of `holder` the id git would
    give that folder without the file Purlin writes in it, and take the entry
    out where the folder holds nothing else. A folder without the file keeps
    its own id."""
    path = holder + '/' + projects_module.WRITTEN
    folder = path.rsplit('/', 1)[0]
    claude = folder.rsplit('/', 1)[0]
    listed = _git_lines(project_root, ['ls-tree', '-z', 'HEAD', '--',
                                       claude + '/', folder + '/'])
    held = {}
    for entry in listed or ():
        head, _, name = entry.partition('\t')
        held[name] = head.split()
    if path not in held:
        return

    def tree(of):
        # git lists a tree's entries in the order it hashes them in.
        body = b''.join(
            ('%s %s' % (fields[0].lstrip('0'), name[len(of) + 1:])).encode(
                'utf-8', 'surrogateescape') + b'\0'
            + bytes.fromhex(fields[2])
            for name, fields in held.items() if name.rsplit('/', 1)[0] == of)
        return hashlib.new(
            'sha256' if len(lines[claude]) == 64 else 'sha1',
            b'tree %d\0' % len(body) + body).hexdigest() if body else None
    del held[path]
    for of in (folder, claude):
        made = tree(of)
        if of == claude:
            lines[claude] = made
            if made is None:
                del lines[claude]
        elif made is None:
            held.pop(of, None)
        elif of in held:
            held[of][2] = made


def stale_parts(stored, now):
    """The folders, sorted, whose part differs between a stored fingerprint
    and one taken now, where both hold `parts`; else `[]`. A part stored
    with no `version` is read as `OlderParts` says."""
    older = getattr(now, 'older_parts', None) \
        if isinstance(stored, dict) and stored.get('version') is None else None
    stored = stored.get('parts') if isinstance(stored, dict) else None
    now = now.get('parts') if isinstance(now, dict) else None
    if not isinstance(stored, dict) or not isinstance(now, dict):
        return []
    return sorted(folder for folder in set(stored) | set(now)
                  if stored.get(folder) != now.get(folder) and not (
                      older is not None and folder in stored
                      and older.current(folder, stored[folder])))


# The two reasons a feature spec is incomplete.
NO_SCOPE_LINE = 'no > Scope: line'
SCOPE_NAMES_NOTHING = '> Scope: names nothing that exists'


def incomplete_reason(project_root, feature, features=None):
    """Why a feature spec names no files, or None when it names some.

    A feature spec is incomplete when it has no `> Scope:` line, or when its
    scope reaches no file: Purlin then cannot tell which code belongs
    to it. An anchor is never incomplete: its code part is the project.
    """
    features = _features(project_root, features)
    info = _info(feature, features)
    if info.get('is_anchor'):
        return None
    scope = [entry for entry in info.get('scope') or () if entry.strip()]
    if not scope:
        return NO_SCOPE_LINE
    files, _ = expand_scope(project_root, scope)
    return None if files else SCOPE_NAMES_NOTHING


# ---------------------------------------------------------------------------
# spec
# ---------------------------------------------------------------------------

def rule_line(spec_path, rule_id, text):
    """The line one rule contributes to the `spec` part: `<spec> <RULE-N> <text>`.

    This is the one place that decides what of a rule the fingerprint reads.
    """
    return '%s %s %s' % (spec_path, rule_id, _normalise(text))


def proof_line(spec_path, proof_id, proof):
    """`<spec> <PROOF-N> <rules> <text>`, then `@manual`, `@slow` and
    `@env(<os>)`, then, for an AI proof, `@ai(<models>)`, the models joined
    by `,` with `runs=<n>` after them where the proof sets it and
    `pass=<k>` after that where it sets a pass bar, and
    `@graded(<grader>)` where it names one."""
    parts = [spec_path, proof_id, ','.join(proof.get('rules') or ()),
             _normalise(proof.get('text'))]
    if proof.get('manual'):
        parts.append('@manual')
    if proof.get('slow'):
        parts.append('@slow')
    if proof.get('env'):
        parts.append('@env(%s)' % proof['env'])
    if proof.get('ai'):
        named = list(proof['ai'])
        if proof.get('runs'):
            named.append('runs=%d' % proof['runs'])
        if proof.get('bar'):
            named.append('pass=%d' % proof['bar'])
        parts.append('@ai(%s)' % ','.join(named))
        if proof.get('graded'):
            parts.append('@graded(%s)' % proof['graded'])
    return ' '.join(parts)


def spec_lines(feature, features):
    """The spec's own rule and proof lines, which the `spec` part hashes, sorted."""
    info = _info(feature, features)
    path = info['spec_path']
    lines = [rule_line(path, rule_id, info['rules'][rule_id])
             for rule_id in info.get('rule_order', ())]
    lines += [proof_line(path, proof_id, proof)
              for proof_id, proof in sorted(info.get('proofs', {}).items())]
    return sorted(lines)


def spec_hash(feature, features):
    """The `spec` part."""
    return _hash_lines(spec_lines(feature, features))


# ---------------------------------------------------------------------------
# tests
# ---------------------------------------------------------------------------

def marker_index(project_root):
    """`{feature: [paths]}` for every tracked test file that carries a marker.

    A test file is one a suite of the `tests` setting names; the markers are
    read as `markers.py` reads them, so the run and the fingerprint read the
    same markers. A tracked file that is no longer on the disk carries none.
    """
    return markers_module.marker_index(project_root)


def marker_files(project_root, feature, index=None):
    """The tracked files that carry a marker for one feature, sorted."""
    if index is None:
        index = marker_index(project_root)
    return list(index.get(feature, []))


def tests_setting_line(project_root):
    """`tests-setting <sha256>` for the `tests` setting of
    `.purlin/config.json`, read from the working tree, or None where the
    file holds no `tests`: the line 0.10.4's `tests` part ended on, read
    now only to compare a fingerprint stored with no `version`.

    The sha256 is taken over the setting as JSON with sorted keys, so the
    file's layout, and every other key of it, `version` included, change
    nothing.
    """
    return _setting_line(markers_module.load_config(project_root))


def _setting_line(config):
    if not isinstance(config, dict) or 'tests' not in config:
        return None
    text = json.dumps(config['tests'], sort_keys=True, separators=(',', ':'))
    return 'tests-setting %s' % hashlib.sha256(
        text.encode('utf-8')).hexdigest()


def tests_hash(project_root, feature, index=None):
    """The `tests` part: sha256 over `<path> <blob>` for each marker file."""
    return _tests_hashes(project_root, feature, index)[0]


def _tests_hashes(project_root, feature, index=None):
    """`(tests, legacy)`: the `tests` part, and the same with
    `tests_setting_line` added where the settings file holds `tests`, the
    part as 0.10.4 took it."""
    ids = blob_ids(project_root,
                   sorted(set(marker_files(project_root, feature, index))))
    lines = ['%s %s' % (path, ids[path]) for path in ids]
    setting = tests_setting_line(project_root)
    tests = _hash_lines(lines)
    if setting is None:
        return tests, tests
    return tests, _hash_lines(lines + [setting])


def command_hash(project_root, feature, index=None, cache=None):
    """The sha256 of how the feature's tests are run: the `run`, `cwd`,
    `report` and `format` of each suite of the `tests` setting that runs a
    test file carrying a marker for it, or None where no suite does.

    A suite's `name` and `files`, the order of its keys and a suite that
    runs none of the feature's tests are not read. `run` is read as the
    suite's command stands, its white space runs read as one space where it
    holds no quote and no backslash; `cwd` is a path from the git top
    folder, `''` where the entry names none. `cache` is a dict a caller
    passes to read the setting once for many features.
    """
    cache = {} if cache is None else cache
    if 'suites' not in cache:
        cache['suites'] = markers_module.read_suites(project_root)[0]
    ran = {}
    for path in marker_files(project_root, feature, index):
        suite = markers_module.suite_of(path, cache['suites'])
        if suite is not None:
            ran[suite.name] = suite
    if not ran:
        return None
    return _hash_lines(_suite_line(project_root, suite)
                       for suite in ran.values())


def _suite_line(project_root, suite):
    """What `command_hash` reads of one suite, as JSON with sorted keys."""
    run = suite.run
    if not any(char in run for char in '\'"\\'):
        run = _normalise(run)
    cwd = ''
    if suite.cwd is not None:
        cwd = os.path.relpath(suite.cwd, projects_module.toplevel(
            project_root) or project_root).replace(os.sep, '/')
    return json.dumps({'run': run, 'cwd': cwd, 'format': suite.format,
                       'report': (suite.report or '').strip()},
                      sort_keys=True)


def same_command(section, command):
    """True where a section's results were taken by the command `command`,
    `command_hash`'s answer now. A section that holds no `command`, as one
    Purlin 0.10.4 wrote or one recorded from reports, reads true."""
    stored = section.get('command')
    return stored is None or stored == command


# ---------------------------------------------------------------------------
# The fingerprint
# ---------------------------------------------------------------------------

def fingerprint(project_root, feature, features=None, index=None, cache=None):
    """`{spec, code, tests, version}` for one feature, taken from the
    working tree now, and `parts` beside them for an anchor of a project
    with children (`anchor_parts`). A `Fingerprint`, carrying
    `legacy_tests`, `older_parts` and `command`.

    `features` is `specs.scan_specs`'s answer, `index` is `marker_index`'s
    and `cache` is `code_part`'s; a caller taking many fingerprints passes
    all three so the specs are parsed, the test sources read and the project
    hashed once. A feature no spec defines raises `KeyError`.
    """
    features = _features(project_root, features)
    info = _info(feature, features)
    if cache is None:
        cache = {}
    tests, legacy = _tests_hashes(project_root, feature, index)
    found = Fingerprint(
        spec=spec_hash(feature, features),
        code=code_part(project_root, info, cache),
        tests=tests,
        version=VERSION,
    )
    found.legacy_tests = legacy
    found.command = command_hash(project_root, feature, index, cache)
    if info.get('is_anchor') and cache.get('parts') is not None:
        # An anchor of a project with children: its code, part by part.
        found['parts'] = dict(cache['parts'])
        found.older_parts = cache.get('older_parts')
    if not info.get('is_anchor'):
        def outside(section, path):
            from purlin import uncovered
            changed = uncovered.view(project_root, features).changed(
                section, path)
            return uncovered.reason(*changed) if changed else None
        found.outside = outside
    return found


def differing_parts(stored, now):
    """The parts, in `PARTS` order, on which two fingerprints differ.

    A stored fingerprint that is missing or is not an object differs on all
    three. One with no `version` is 0.10.4's: its `tests` is compared with
    `now`'s `legacy_tests` where `now` carries one, and the `code` of an
    anchor split in parts part by part (`stale_parts`). An empty answer
    means the evidence is current.
    """
    if not isinstance(stored, dict):
        return list(PARTS)
    now = now or {}
    seen = dict(now)
    if stored.get('version') is None \
            and getattr(now, 'legacy_tests', None) is not None:
        seen['tests'] = now.legacy_tests
    if stored.get('version') is None \
            and getattr(now, 'older_parts', None) is not None \
            and isinstance(stored.get('parts'), dict) \
            and stored.get('code') == parts_hash(stored['parts']) \
            and not stale_parts(stored, now):
        seen['code'] = stored['code']
    return [part for part in PARTS if stored.get(part) != seen.get(part)]


def same(stored, now):
    """True where a stored fingerprint was taken over the one taken now:
    no part differs (`differing_parts`) and `parts`, an anchor's code part
    by part, is the same."""
    if not isinstance(stored, dict) or differing_parts(stored, now):
        return False
    mine, taken = stored.get('parts'), (now or {}).get('parts')
    return mine == taken or isinstance(mine, dict) \
        and isinstance(taken, dict) and not stale_parts(stored, now)


def unversioned(now):
    """`now` as a section 0.10.4 wrote would store it: no `version`, its
    `tests` part covering the `tests` setting too, and each child's part its
    settings files."""
    out = {key: value for key, value in dict(now).items()
           if key != 'version'}
    if getattr(now, 'legacy_tests', None) is not None:
        out['tests'] = now.legacy_tests
    if getattr(now, 'older_parts', None) is not None:
        out['parts'] = dict(out['parts'], **now.older_parts.now())
        out['code'] = parts_hash(out['parts'])
    return out


def beside_tests(project_root, feature, features=None, index=None):
    """The files git does not track (`loose_files`) in the directory of one of
    the feature's marker files that no part of its fingerprint covers, sorted:
    a helper a test may read, which no result is tied to."""
    features = _features(project_root, features)
    info = _info(feature, features)
    known = marker_files(project_root, feature, index)
    folders = {posixpath.dirname(path) for path in known}
    found = {path for path in projects_module.keep_own(
        _own_loose(project_root), projects_module.prune_dirs(project_root))
        if posixpath.dirname(path) in folders}.difference(known)
    if found and info.get('is_anchor'):
        found = {path for path in found if not projects_module.is_code(path)}
    elif found:
        found.difference_update(expand_scope(
            project_root, info.get('scope') or [])[0])
    return sorted(found)


# ---------------------------------------------------------------------------
# Which features a run selects
# ---------------------------------------------------------------------------

@projects_module.snapshot
def selection(project_root, features=None, os_name=None, index=None,
              only=None):
    """`[{feature, selected, reasons, untracked, outside}]` for every spec, sorted,
    or for those `only` names.

    A feature is selected when any of these holds, and each that holds adds
    one reason, in this order:

    - no section for this operating system exists in either source of its
      evidence: `no run on <System> yet`, the system as a person reads it;
    - the newest such section's fingerprint differs from the one taken now:
      `<part> changed since <sha7>` for each part that differs;
    - code no spec covers changed since that section's results were taken
      (`uncovered`): `CHANGED_SINCE` for `OUTSIDE`;
    - that fingerprint is the one taken now and the status counts one of
      its rules under `rules to test` (`_left_to_test`): `<n> rules to
      test`, or `1 rule to test`, the status's own words;
    - an untracked, non-ignored file no part covers sits beside one of its
      marker files (`beside_tests`): `a file is not tracked`, with the files
      under `untracked`;
    - it names no files (`incomplete_reason`), so which code belongs to it
      cannot be told: `names no files, so every run includes it`.

    No commit is compared, so the answer survives a rebase, a merge and a
    tree with changes no commit holds. An anchor's `code` part is the
    project, so an edit to any tracked file outside `RECORDS` selects every
    anchor.
    """
    from purlin import evidence as evidence_module

    features = _features(project_root, features)
    names = sorted(features if only is None else set(only) & set(features))
    if not names:
        return []
    os_name = os_name or evidence_module.host_os()
    if index is None:
        index = marker_index(project_root)
    look_ahead(project_root, {name: features[name] for name in names}, index)
    look_for_untracked = bool(_own_loose(project_root))
    cache = {}
    to_test = None
    held = _held_evidence(project_root, features, names)
    out = []
    for name in names:
        reasons = []
        why = None
        loaded = held[name]
        mine = [entry for entry in evidence_module.sections(loaded)
                if entry['os'] == os_name]
        if not mine:
            reasons.append(NO_RUN_YET % evidence_module.os_word(os_name))
        else:
            newest = mine[0]
            for entry in mine[1:]:
                if (_text(entry['section'].get('at'))
                        > _text(newest['section'].get('at'))):
                    newest = entry
            now = fingerprint(project_root, name, features, index, cache)
            commit = _text(newest['section'].get('commit'))[:7]
            for part in differing_parts(newest['section'].get('fingerprint'),
                                        now):
                reasons.append(CHANGED_SINCE % (part, commit or 'unknown'))
            why = now.outside(newest['section'], newest['path'])
            if why:
                reasons.append(CHANGED_SINCE % (OUTSIDE, commit or 'unknown'))
            if not reasons:
                # The evidence is current and may still hold a result the
                # status sends the person to `purlin:test` for.
                if to_test is None:
                    to_test = _left_to_test(project_root)
                if to_test.get(name):
                    reasons.append(to_test[name])
        loose = beside_tests(project_root, name, features, index) \
            if look_for_untracked else []
        if loose:
            reasons.append(NOT_TRACKED)
        if incomplete_reason(project_root, name, features):
            reasons.append(NAMES_NO_FILES)
        out.append({'feature': name, 'selected': bool(reasons),
                    'reasons': reasons, 'untracked': loose,
                    'outside': why})
    return out


@projects_module.snapshot
def carry_plan(project_root, features=None, os_name=None, index=None):
    """`[{feature, run, carry, outside}]` for every spec, sorted: what a run over
    every feature runs here, and which sections it carries forward.

    `run` is true for a feature this machine runs: an anchor, always; a
    feature whose own evidence, the `local` file, holds no section for this
    operating system; one whose section there was taken over another spec,
    code or tests, by another command (`same_command`), or while files were
    changed and not committed; one whose
    section holds, for a proof this system can run, a result that is not a
    pass, an AI proof's result being read against the runs asked for now
    (`evidence.proof_results`); one with an untracked file beside its tests
    that no part covers (`beside_tests`); and one whose spec names no files.

    `carry` lists `(source, os)` for each section of the feature's evidence
    that was taken over the fingerprint taken now, by the command the
    `tests` setting gives now (`same_command`), with nothing uncommitted
    and no code outside every spec's scope changed since; `outside` says
    which did, None where that alone stopped none (`uncovered`). They come
    in the order `evidence.sections` reads them. The `local` section for
    this operating system is left out where the feature runs, since the run
    replaces it.
    """
    from purlin import evidence as evidence_module
    from purlin import outputs as outputs_module

    features = _features(project_root, features)
    os_name = os_name or evidence_module.host_os()
    if index is None:
        index = marker_index(project_root)
    look_ahead(project_root, features, index)
    look_for_untracked = bool(_own_loose(project_root))
    setting = outputs_module.runs_setting(project_root)
    cache = {}
    held = _held_evidence(project_root, features, features)
    out = []
    for name in sorted(features):
        info = features[name]
        now = fingerprint(project_root, name, features, index, cache)
        found = evidence_module.sections(held[name])
        current = [entry for entry in found
                   if same(entry['section'].get('fingerprint'), now)
                   and same_command(entry['section'], now.command)
                   and entry['section'].get('dirty') is not True]
        outside = [now.outside(entry['section'], entry['path'])
                   for entry in current]
        current = [entry for entry, why in zip(current, outside) if not why]
        here = next((entry['section'] for entry in current
                     if entry['source'] == 'local'
                     and entry['os'] == os_name), None)
        run = bool(info.get('is_anchor')) or here is None \
            or not _all_pass(here, os_name,
                             outputs_module.asked_runs(info, setting), now) \
            or bool(incomplete_reason(project_root, name, features))
        if not run and look_for_untracked:
            run = bool(beside_tests(project_root, name, features, index))
        out.append({'feature': name, 'run': run,
                    'carry': [(entry['source'], entry['os'])
                              for entry in current
                              if not (run and entry['source'] == 'local'
                                      and entry['os'] == os_name)],
                    'outside': next(filter(None, outside), None)})
    return out


def _held_evidence(project_root, features, names):
    """`{name: evidence.load's answer}`, git asked once of every commit the
    sections name (`uncovered.look_ahead`)."""
    from purlin import evidence as evidence_module
    held = {name: evidence_module.load(project_root, name) for name in names}
    look_outside(project_root, features, held)
    return held


def look_outside(project_root, features, held):
    """`uncovered.look_ahead` over the sections of `held`, an anchor's
    left out."""
    from purlin import evidence as evidence_module
    from purlin import uncovered
    uncovered.look_ahead(project_root, features, [
        entry['section'] for name, loaded in held.items()
        if name in features and not features[name].get('is_anchor')
        for entry in evidence_module.sections(loaded)])


def _all_pass(section, os_name, asked=None, now=None):
    """True where every result the section holds for a proof this system
    can run, one that is not `@manual` and not tagged for another system,
    is a pass. `asked` is `{proof id: runs}` for the feature's AI proofs:
    an entry holding `models` is a pass where every model passed that many
    runs (`evidence.entry_result`). With `now`, an entry holding a
    `fingerprint` of its own that `now` is not (`same`) is no pass: its
    result is out of date."""
    from purlin import evidence as evidence_module
    for entry in section.get('proofs') or ():
        if not isinstance(entry, dict) or entry.get('manual'):
            continue
        if now is not None and isinstance(entry.get('fingerprint'), dict) \
                and not same(entry['fingerprint'], now):
            return False
        if entry.get('env') and entry.get('env') != os_name:
            continue
        if evidence_module.entry_result(entry, asked) != 'pass':
            return False
    return True


def _left_to_test(project_root):
    """`{feature: reason}` for each feature the status counts a rule of
    under `rules to test`.

    The status decides it, in `summary.rule_kind`, and the payload carries
    its answer as each rule's `left`; the reason is the status's own words
    for the count, so the line `Left to do` prints and what a run selects
    cannot disagree. No payload is built where the summary the status kept
    of this project (`nested.kept_summary`) is current and says its tests
    are met, which they are not while a rule is to test.
    """
    from purlin import cache as cache_module
    from purlin import nested as nested_module
    from purlin import payload as payload_module
    from purlin import summary as summary_module
    one, many = next((kind[1], kind[2]) for kind in summary_module.KINDS
                     if kind[0] == 'to_test')
    if cache_module.active() and projects_module.is_child(project_root) \
            and (nested_module.kept_summary(project_root) or {}).get('met'):
        return {}
    found = {}
    for feature in payload_module.build_payload(
            project_root, with_projects=False)['features']:
        count = sum(1 for rule in feature.get('rules') or ()
                    if rule.get('left') == 'to_test')
        if count:
            found[feature.get('name')] = '%d %s' % (
                count, one if count == 1 else many)
    return found


# The reasons `selection` gives, in the words a run prints them in.
NO_RUN_YET = 'no run on %s yet'
CHANGED_SINCE = '%s changed since %s'
OUTSIDE = 'code no rule covers'
NOT_TRACKED = 'a file is not tracked'
NAMES_NO_FILES = 'names no files, so every run includes it'


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _normalise(text):
    return ' '.join((text or '').split())


def _text(value):
    return value if isinstance(value, str) else ''


def _features(project_root, features):
    return specs_module.scan_specs(project_root) if features is None else features


def _info(feature, features):
    info = features.get(feature)
    if info is None:
        raise KeyError('no spec defines the feature %s' % feature)
    return info
