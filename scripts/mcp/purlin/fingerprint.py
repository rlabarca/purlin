"""The fingerprint of a feature: what its evidence was taken over.

A fingerprint has three parts, each a sha256 hex string:

    spec   the spec's own rule and proof lines
    code   the files its `> Scope:` names, less those of the projects below
           it; for an anchor, the project: every tracked file but `RECORDS`,
           Purlin's records and the settings file, the projects below it
           included less their records. In a project with children an
           anchor's code is split in parts, one per child's folder and one
           for the project's own files (`anchor_parts`), which its
           fingerprint holds as `parts`
    tests  the test files that carry a marker for it, and the `tests`
           setting of `.purlin/config.json`

Every file is read from the working tree through `git hash-object`, so an edit
counts before it is committed. A file git does not track is left out of every
part: it would change the fingerprint on the one machine that holds it and
nowhere else. `untracked` names those files instead, so a caller can say that
they are not part of the evidence until they are added.

`> Description:` and every other metadata field are outside the `spec` part,
so rewording a description leaves every fingerprint as it was.

`references/formats/evidence_format.md` documents where a fingerprint is
stored and how a stored one is compared with one taken now. `selection` is
that compare, made for every feature at once: it is what a run with no
feature named runs.
"""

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

_GLOB_CHARS = ('*', '?', '[')

# What no anchor's code part reads: the records Purlin itself writes, the
# results of every run, the evidence package and its sign-offs; and the
# settings file, whose `tests` setting the `tests` part covers for an anchor
# as for a feature, so a changed `version` alone ends no result.
RECORDS = (':(exclude).purlin/evidence', ':(exclude).purlin/config.json')


# ---------------------------------------------------------------------------
# git
# ---------------------------------------------------------------------------

def _git_lines(project_root, args, stdin=None):
    """NUL-separated output of one git command, or `None` when git failed."""
    try:
        result = subprocess.run(
            ['git'] + list(args), capture_output=True, cwd=project_root,
            input=stdin.encode('utf-8') if stdin is not None else None,
            timeout=60)
    except (subprocess.SubprocessError, OSError):
        return None
    if result.returncode != 0:
        return None
    text = result.stdout.decode('utf-8', 'replace')
    return [part for part in text.split('\0') if part]


def blob_ids(project_root, paths):
    """`{path: blob id}` for each path, read from the working tree.

    A path that is not a file on the disk, or that git cannot hash, maps to
    `''`, so a deleted file changes a hash rather than raising.
    """
    ids = {path: '' for path in paths}
    present = [path for path in paths
               if '\n' not in path
               and os.path.isfile(os.path.join(project_root, path))]
    if not present:
        return ids
    # `--stdin-paths` reads each path from the git top folder wherever it
    # runs, so each is given from there.
    prefix = projects_module.git_prefix(project_root)
    named = [posixpath.normpath(prefix + path) if prefix else path
             for path in present]
    clean = _clean_index(project_root)
    if clean:
        # A regular file git reads as unchanged hashes to the blob id its
        # index holds: that is what `hash-object` would answer.
        rest = []
        for path, name in zip(present, named):
            if name in clean:
                ids[path] = clean[name]
            else:
                rest.append((path, name))
        if not rest:
            return ids
        present = [path for path, _name in rest]
        named = [name for _path, name in rest]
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
    staged = _git_lines(top, ['ls-files', '-s', '-v', '-z'])
    changed = _git_lines(top, ['ls-files', '-m', '-z'])
    if staged is None or changed is None:
        return None
    entries = []
    for entry in staged:
        head, _, path = entry.partition('\t')
        fields = head.split()
        if len(fields) == 4:
            entries.append((path, fields[0], fields[1], fields[2], fields[3]))
    return entries, set(changed)


def _clean_index(project_root):
    """`{path from the git top folder: blob id}` for each regular file the
    index holds at stage 0, marked neither assume-unchanged nor
    skip-worktree, that `git ls-files -m` does not name: the files whose
    working-tree blob id is the index's. `{}` outside a `projects.snapshot`
    call."""
    read = _index(project_root)
    if read is None:
        return {}
    top = projects_module.toplevel(project_root)

    def clean():
        entries, changed = read
        return {path: blob for path, tag, mode, blob, stage in entries
                if tag == 'H' and mode in ('100644', '100755')
                and stage == '0' and path not in changed}
    return projects_module.kept_now('clean_index', top, clean)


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

    `files` is every tracked file the entries reach, sorted and without
    repeats, less each in a descendant project's folder: those files are
    that project's. `unmatched` lists, in the order given, each entry that
    reaches no tracked file: a path that does not exist, a glob that
    matches nothing, or a file git does not track.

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
    """The tracked files one `> Scope:` entry reaches, as `expand_scope`
    counts them: a tuple, so an answer kept for the whole of one status
    is never changed by a caller."""
    if projects_module.is_shared(entry):
        return tuple(projects_module.shared_files(project_root, _git_lines(
            project_root, ['ls-files', '-z', '--',
                           pathspec(entry, top=True)]) or []))
    return tuple(projects_module.keep_own(_git_lines(
        project_root, ['ls-files', '-z', '--', pathspec(entry)]) or [],
        prunes))


def code_hash(project_root, scope):
    """The `code` part: sha256 over `<path> <blob>` for each file in scope.

    A scope naming nothing, or naming only paths that reach no tracked file,
    hashes to the sha256 of the empty string.
    """
    files, _ = expand_scope(project_root, scope)
    return _files_part(project_root, files)


def project_files(project_root):
    """Every tracked file but `RECORDS`, sorted: what an anchor covers. The
    folders of the projects below are covered too, less Purlin's records
    at any depth (`projects.is_record`)."""
    found = _git_lines(project_root, ['ls-files', '-z', '--'] + list(RECORDS))
    return sorted(set(path for path in found or ()
                      if not projects_module.is_record(path)))


def project_hash(project_root, skip=()):
    """The `code` part of an anchor: `_files_part` over `project_files`,
    less each file in one of the folders `skip` names, each path `/`
    separated and taken off the project folder.

    The blob id of a regular file git reads as unchanged comes from the
    index (`git ls-files -s`); only the files `git ls-files -m` names, and
    any link or submodule, are hashed from the working tree. The answer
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
    slow = []
    for entry in staged:
        head, _, path = entry.partition('\t')
        if projects_module.is_record(path) \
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
    more, keyed by its path from the project folder, Purlin's records at
    any depth left out of each:

    - a folder with no change git sees outside those records is read from
      git's trees at HEAD (`tree_part`), `tree:<sha256>`;
    - a folder with such a change, or a checkout with no commit, is hashed
      file by file from the working tree, a bare sha256, which no `tree:`
      part ever equals.

    So a commit in one child changes that child's part alone.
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
        for folder in folders:
            tree = None if folder in changed else tree_part(
                project_root, folder, holders)
            found[folder] = tree or folder_hash(project_root, folder)
    if cache is not None:
        cache['parts'] = found
    return found


def changed_folders(project_root, folders):
    """The folders of `folders` holding a tracked file git sees changed,
    staged or not, outside Purlin's records."""
    entries = projects_module.status_entries(
        project_root, '--untracked-files=no', '--no-renames',
        paths=[':(literal)' + folder for folder in folders])
    found = set()
    for _code, path in entries or ():
        if projects_module.is_record(path):
            continue
        for folder in folders:
            if projects_module.pruned(path, {folder}):
                found.add(folder)
    return found


def folder_hash(project_root, folder):
    """A part hashed file by file: `_files_part` over the tracked files
    under `folder`, Purlin's records left out."""
    listed = _git_lines(project_root,
                        ['ls-files', '-z', '--', ':(literal)' + folder])
    return _files_part(project_root, [
        path for path in listed or () if not projects_module.is_record(path)])


def tree_part(project_root, folder, holders=None):
    """`tree:<sha256>` for a folder read from git's trees at HEAD, or None
    where HEAD holds none.

    The folder's entries are listed with `git ls-tree`, and so are those of
    each folder between it and a project folder inside it, and of that
    project's `.purlin/`, leaving out `.purlin/evidence/` and
    `.purlin/runtime/`. Every other entry is named by its own object id, a
    folder by its tree's: one git call, whatever the size of the folder.
    `holders` is `projects.prune_dirs(project_root)`.
    """
    holders = projects_module.prune_dirs(project_root) \
        if holders is None else holders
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
    lines = []
    for entry in listed:
        head, _, path = entry.partition('\t')
        fields = head.split()
        if len(fields) != 3 or path in opened \
                or projects_module.is_record(path + '/'):
            continue
        lines.append('%s %s' % (path, fields[2]))
    return TREE + _hash_lines(lines)


def stale_parts(stored, now):
    """The folders, sorted, whose part differs between a stored fingerprint
    and one taken now, where both hold `parts`; else `[]`."""
    stored = stored.get('parts') if isinstance(stored, dict) else None
    now = now.get('parts') if isinstance(now, dict) else None
    if not isinstance(stored, dict) or not isinstance(now, dict):
        return []
    return sorted(folder for folder in set(stored) | set(now)
                  if stored.get(folder) != now.get(folder))


# The two reasons a feature spec is incomplete.
NO_SCOPE_LINE = 'no > Scope: line'
SCOPE_NAMES_NOTHING = '> Scope: names nothing that exists'


def incomplete_reason(project_root, feature, features=None):
    """Why a feature spec names no files, or None when it names some.

    A feature spec is incomplete when it has no `> Scope:` line, or when its
    scope reaches no tracked file: Purlin then cannot tell which code belongs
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
    by `,` with `runs=<n>` after them where the proof sets it, and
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
    file holds no `tests`.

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


def _setting_line_at(project_root, commit):
    """`tests_setting_line` for the settings file as `commit` holds it, or
    None where that commit holds none, or none that can be read."""
    try:
        shown = subprocess.run(
            ['git', 'show', '--end-of-options',
             projects_module.show_spec(commit, '.purlin/config.json')],
            capture_output=True, cwd=project_root, timeout=60)
        if shown.returncode != 0:
            return None
        return _setting_line(json.loads(shown.stdout.decode('utf-8')))
    except (subprocess.SubprocessError, OSError, ValueError):
        return None


def setting_changed(project_root, features=None, os_name=None, index=None):
    """True where the `tests` setting changed since the evidence was taken.

    Shown, never guessed: for some feature, the newest section for this
    operating system names a commit whose settings file holds another
    `tests` setting than the one on disk, and the feature's marker files as
    they are now, hashed with that earlier setting, give the `tests` part
    the section stored. So the setting is the one thing that moved. A
    section taken over a setting no commit held shows nothing.
    """
    if features is None and os_name is None and index is None:
        return projects_module.kept_now(
            'setting_changed', project_root,
            lambda: _setting_changed(project_root, None, None, None))
    return _setting_changed(project_root, features, os_name, index)


def _setting_changed(project_root, features, os_name, index):
    from purlin import evidence as evidence_module

    now = tests_setting_line(project_root)
    if now is None:
        return False
    features = _features(project_root, features)
    os_name = os_name or evidence_module.host_os()
    earlier = {}
    for name in sorted(features):
        mine = [entry['section'] for entry
                in evidence_module.sections(
                    evidence_module.load(project_root, name))
                if entry['os'] == os_name]
        if not mine:
            continue
        newest = max(mine, key=lambda section: _text(section.get('at')))
        commit = _text(newest.get('commit'))
        if not commit:
            continue
        if commit not in earlier:
            earlier[commit] = _setting_line_at(project_root, commit)
        was = earlier[commit]
        if was is None or was == now:
            continue
        if index is None:
            index = marker_index(project_root)
        ids = blob_ids(project_root,
                       sorted(set(marker_files(project_root, name, index))))
        lines = ['%s %s' % (path, ids[path]) for path in ids] + [was]
        stored = newest.get('fingerprint')
        if isinstance(stored, dict) and stored.get('tests') \
                == _hash_lines(lines):
            return True
    return False


def tests_hash(project_root, feature, index=None):
    """The `tests` part: sha256 over `<path> <blob>` for each marker file
    and, where the settings file holds `tests`, `tests_setting_line`."""
    ids = blob_ids(project_root,
                   sorted(set(marker_files(project_root, feature, index))))
    lines = ['%s %s' % (path, ids[path]) for path in ids]
    setting = tests_setting_line(project_root)
    if setting is not None:
        lines.append(setting)
    return _hash_lines(lines)


# ---------------------------------------------------------------------------
# The fingerprint
# ---------------------------------------------------------------------------

def fingerprint(project_root, feature, features=None, index=None, cache=None):
    """`{spec, code, tests}` for one feature, taken from the working tree now,
    and `parts` beside them for an anchor of a project with children
    (`anchor_parts`).

    `features` is `specs.scan_specs`'s answer, `index` is `marker_index`'s
    and `cache` is `code_part`'s; a caller taking many fingerprints passes
    all three so the specs are parsed, the test sources read and the project
    hashed once. A feature no spec defines raises `KeyError`.
    """
    features = _features(project_root, features)
    info = _info(feature, features)
    if cache is None:
        cache = {}
    found = {
        'spec': spec_hash(feature, features),
        'code': code_part(project_root, info, cache),
        'tests': tests_hash(project_root, feature, index),
    }
    if info.get('is_anchor') and cache.get('parts') is not None:
        # An anchor of a project with children: its code, part by part.
        found['parts'] = dict(cache['parts'])
    return found


def differing_parts(stored, now):
    """The parts, in `PARTS` order, on which two fingerprints differ.

    A stored fingerprint that is missing or is not an object differs on all
    three. An empty answer means the evidence is current.
    """
    if not isinstance(stored, dict):
        return list(PARTS)
    return [part for part in PARTS if stored.get(part) != (now or {}).get(part)]


def untracked(project_root, feature, features=None, index=None):
    """Untracked, non-ignored files under a feature's scope or beside its tests.

    A file counts as beside the tests when it sits in the same directory as
    one of the feature's marker files. None of these is in the fingerprint;
    each joins it once `git add` tracks it. Sorted.
    """
    parts = untracked_parts(project_root, feature, features, index)
    return sorted(set(parts['scope']) | set(parts['tests']))


def untracked_parts(project_root, feature, features=None, index=None):
    """`{scope, tests}`: `untracked`'s answer, split by why each file counts.

    `scope` lists the files under a `> Scope:` entry and `tests` the files
    beside a marker file that no scope entry reaches, each sorted. An anchor
    names no files, so for an anchor `scope` is empty.
    """
    features = _features(project_root, features)
    info = _info(feature, features)
    in_scope = set()
    scope = () if info.get('is_anchor') else info.get('scope') or ()
    prunes = projects_module.prune_dirs(project_root)
    kept = [entry.strip() for entry in scope if entry.strip()
            and not projects_module.scope_reach(project_root, entry, prunes)]
    specs = [pathspec(entry) for entry in kept
             if not projects_module.is_shared(entry)]
    if specs:
        in_scope.update(projects_module.keep_own(_git_lines(
            project_root,
            ['ls-files', '-z', '--others', '--exclude-standard', '--']
            + specs) or [], prunes))
    shared = [pathspec(entry, top=True) for entry in kept
              if projects_module.is_shared(entry)]
    if shared:
        in_scope.update(projects_module.shared_files(project_root, _git_lines(
            project_root,
            ['ls-files', '-z', '--others', '--exclude-standard', '--']
            + shared) or []))
    beside = set()
    folders = {os.path.dirname(path)
               for path in marker_files(project_root, feature, index)}
    if folders:
        listed = _git_lines(
            project_root,
            ['ls-files', '-z', '--others', '--exclude-standard', '--']
            + [':(literal)' + folder if folder else '.'
               for folder in sorted(folders)]) or []
        beside.update(path for path in projects_module.keep_own(
            listed, prunes) if os.path.dirname(path) in folders)
    return {'scope': sorted(in_scope), 'tests': sorted(beside - in_scope)}


def any_untracked(project_root):
    """True when the project's own folders, every descendant project's
    folder left out, hold any untracked, non-ignored file at all.

    One git call, so a caller asking about every feature asks per feature
    only when the answer could be yes.
    """
    listed = _git_lines(project_root,
                        ['ls-files', '-z', '--others', '--exclude-standard'])
    return listed is None or bool(projects_module.keep_own(
        listed, projects_module.prune_dirs(project_root)))


# ---------------------------------------------------------------------------
# Which features a run selects
# ---------------------------------------------------------------------------

@projects_module.held
def selection(project_root, features=None, os_name=None, index=None):
    """`[{feature, selected, reasons, untracked}]` for every spec, sorted.

    A feature is selected when any of these holds, and each that holds adds
    one reason, in this order:

    - no section for this operating system exists in either source of its
      evidence: `no run on <System> yet`, the system as a person reads it;
    - the newest such section's fingerprint differs from the one taken now:
      `<part> changed since <sha7>` for each part that differs;
    - that fingerprint is the one taken now and the status counts one of
      its rules under `rules to test` (`_left_to_test`): `<n> rules to
      test`, or `1 rule to test`, the status's own words;
    - an untracked, non-ignored file sits under its scope or beside one of
      its marker files: `a file is not tracked`, with the files under
      `untracked` as `{scope, tests}`;
    - it names no files (`incomplete_reason`), so which code belongs to it
      cannot be told: `names no files, so every run includes it`.

    No commit is compared, so the answer survives a rebase, a merge and a
    tree with changes no commit holds. An anchor's `code` part is the
    project, so an edit to any tracked file outside `RECORDS` selects every
    anchor.
    """
    from purlin import evidence as evidence_module

    features = _features(project_root, features)
    os_name = os_name or evidence_module.host_os()
    if index is None:
        index = marker_index(project_root)
    look_for_untracked = any_untracked(project_root)
    cache = {}
    to_test = None
    out = []
    for name in sorted(features):
        reasons = []
        loaded = evidence_module.load(project_root, name)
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
            if not reasons:
                # The evidence is current and may still hold a result the
                # status sends the person to `purlin:test` for.
                if to_test is None:
                    to_test = _left_to_test(project_root)
                if to_test.get(name):
                    reasons.append(to_test[name])
        loose = {'scope': [], 'tests': []}
        if look_for_untracked:
            loose = untracked_parts(project_root, name, features, index)
            if loose['scope'] or loose['tests']:
                reasons.append(NOT_TRACKED)
        if incomplete_reason(project_root, name, features):
            reasons.append(NAMES_NO_FILES)
        out.append({'feature': name, 'selected': bool(reasons),
                    'reasons': reasons, 'untracked': loose})
    return out


@projects_module.held
def carry_plan(project_root, features=None, os_name=None, index=None):
    """`[{feature, run, carry}]` for every spec, sorted: what a run over
    every feature runs here, and which sections it carries forward.

    `run` is true for a feature this machine runs: an anchor, always; a
    feature whose own evidence, the `local` file, holds no section for this
    operating system; one whose section there was taken over another spec,
    code or tests, or while files were changed and not committed; one whose
    section holds, for a proof this system can run, a result that is not a
    pass, an AI proof's result being read against the runs asked for now
    (`evidence.proof_results`); one with an untracked, non-ignored file
    under its scope or beside one of its marker files; and one whose spec
    names no files.

    `carry` lists `(source, os)` for each section of the feature's evidence
    that was taken over the fingerprint taken now, with nothing uncommitted,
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
    look_for_untracked = any_untracked(project_root)
    setting = outputs_module.runs_setting(project_root)
    cache = {}
    out = []
    for name in sorted(features):
        info = features[name]
        now = fingerprint(project_root, name, features, index, cache)
        found = evidence_module.sections(
            evidence_module.load(project_root, name))
        current = [entry for entry in found
                   if entry['section'].get('fingerprint') == now
                   and entry['section'].get('dirty') is not True]
        here = next((entry['section'] for entry in current
                     if entry['source'] == 'local'
                     and entry['os'] == os_name), None)
        run = bool(info.get('is_anchor')) or here is None \
            or not _all_pass(here, os_name,
                             outputs_module.asked_runs(info, setting)) \
            or bool(incomplete_reason(project_root, name, features))
        if not run and look_for_untracked:
            loose = untracked_parts(project_root, name, features, index)
            run = bool(loose['scope'] or loose['tests'])
        out.append({'feature': name, 'run': run,
                    'carry': [(entry['source'], entry['os'])
                              for entry in current
                              if not (run and entry['source'] == 'local'
                                      and entry['os'] == os_name)]})
    return out


def _all_pass(section, os_name, asked=None):
    """True where every result the section holds for a proof this system
    can run, one that is not `@manual` and not tagged for another system,
    is a pass. `asked` is `{proof id: runs}` for the feature's AI proofs:
    an entry holding `models` is a pass where every model passed that many
    runs (`evidence.entry_result`)."""
    from purlin import evidence as evidence_module
    for entry in section.get('proofs') or ():
        if not isinstance(entry, dict) or entry.get('manual'):
            continue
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
    cannot disagree.
    """
    from purlin import payload as payload_module
    from purlin import summary as summary_module
    one, many = next((kind[1], kind[2]) for kind in summary_module.KINDS
                     if kind[0] == 'to_test')
    found = {}
    for feature in payload_module.build_payload(project_root)['features']:
        count = sum(1 for rule in feature.get('rules') or ()
                    if rule.get('left') == 'to_test')
        if count:
            found[feature.get('name')] = '%d %s' % (
                count, one if count == 1 else many)
    return found


# The reasons `selection` gives, in the words a run prints them in.
NO_RUN_YET = 'no run on %s yet'
CHANGED_SINCE = '%s changed since %s'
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
