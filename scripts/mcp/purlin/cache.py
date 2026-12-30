"""What one status keeps for the next: `git blame` results and the sign-off checks.

The cache lives under `.purlin/runtime/cache/`, which git ignores, one JSON
file per kind, each holding the plugin version that wrote it and `SCHEMA`,
the number of the cache's shape. It is read only
while `using` runs, which `status.sync_status` and the status script's spec
view do, and while `reading` does, as `purlin:test --list` does, which writes
nothing; nothing else opens it, so the evidence package and `purlin:sign`
never read it. `PURLIN_NO_CACHE=1` turns it off, and with it a root's reuse of
its children's summaries (`nested.child_summary`).

A file that cannot be read, or that another version or another `SCHEMA`
wrote, is ignored and written again; deleting the folder changes no output.
Each is written whole beside its place and moved onto it, under a name of its
own, so two statuses at once never write into one file.

- `blame.json`: for each marked test file whose working tree equals its index
  entry, the blob id and the blame read for it, under the `HEAD` it was read
  at and the hash of the files that change how git reads a file
  (`.gitattributes`, `.git/info/attributes`, `.mailmap`) or its history (the
  commits a shallow clone ends at, the replace refs). After `HEAD` moves
  forward over commits with one parent each, the files any of them touched
  are blamed again and the others kept; after any other move (a merge, a
  checkout, a rebase, an amend) every file is.
- `signoffs.json`: each version's sign-offs as `signatures.load_signoffs`
  reads them, with how far `HEAD` is from each and the wording each package
  signed, under `HEAD`, the tags, the history read (as above) and the index
  entries of the sign-off files.
"""

import functools
import hashlib
import json
import os
import pathlib
import subprocess
import tempfile

from purlin import PURLIN_VERSION
from purlin import fingerprint as fingerprint_module
from purlin import projects as projects_module

FOLDER = os.path.join('.purlin', 'runtime', 'cache')
# Raised with each change to what a cache file or a child's summary holds or
# what it is kept under: one a checkout of another build wrote, its VERSION
# the same, is then never read. Purlin 0.10.4 wrote none.
SCHEMA = 5
_ACTIVE = {'depth': 0, 'saves': True}


def disabled():
    """True where `PURLIN_NO_CACHE` is set to anything but `0` or empty."""
    return os.environ.get('PURLIN_NO_CACHE', '') not in ('', '0')


def using(function):
    """`function`, with the cache read and written while it runs."""
    @functools.wraps(function)
    def caching(*args, **kwargs):
        _ACTIVE['depth'] += 1
        try:
            return function(*args, **kwargs)
        finally:
            _ACTIVE['depth'] -= 1
    return caching


def reading(function):
    """`function`, with the cache read and never written while it runs."""
    @functools.wraps(function)
    def answering(*args, **kwargs):
        saves, _ACTIVE['saves'] = _ACTIVE['saves'], False
        try:
            return using(function)(*args, **kwargs)
        finally:
            _ACTIVE['saves'] = saves
    return answering


def active():
    """True while `using` runs, the cache is not turned off and a status
    snapshot is open, so the index the cache trusts is one read for it."""
    return (bool(_ACTIVE['depth']) and not disabled()
            and projects_module.in_snapshot())


def _path(project_root, name):
    return os.path.join(project_root, FOLDER, name + '.json')


def load(project_root, name):
    """The data `save` wrote under `name`, or `{}` where the file is missing,
    cannot be read or was written by another version or `SCHEMA`."""
    try:
        with open(_path(project_root, name), encoding='utf-8') as handle:
            found = json.load(handle)
    except (IOError, OSError, ValueError):
        return {}
    if not isinstance(found, dict) \
            or found.get('version') != PURLIN_VERSION \
            or found.get('schema') != SCHEMA:
        return {}
    data = found.get('data')
    return data if isinstance(data, dict) else {}


def save(project_root, name, data):
    """Write `data` under `name`; a write that fails changes nothing.
    Nothing is written while `reading` runs."""
    if not _ACTIVE['saves']:
        return
    write_whole(_path(project_root, name), json.dumps(
        {'version': PURLIN_VERSION, 'schema': SCHEMA, 'data': data},
        separators=(',', ':'), sort_keys=True))


def write_whole(path, text):
    """Write `text` to a file of its own name beside `path` and move it onto
    `path`. A write or a move that fails leaves `path` as it was and nothing
    beside it."""
    made = None
    try:
        folder = os.path.dirname(path)
        os.makedirs(folder, exist_ok=True)
        handle, made = tempfile.mkstemp(
            prefix=os.path.basename(path) + '.', suffix='.tmp', dir=folder)
        with os.fdopen(handle, 'w', encoding='utf-8') as out:
            out.write(text)
        os.replace(made, path)
    except (IOError, OSError):
        if made is not None:
            try:
                os.remove(made)
            except OSError:
                pass


def _git(root, *args):
    try:
        done = subprocess.run(['git'] + list(args), capture_output=True,
                              cwd=root, timeout=60)
    except (subprocess.SubprocessError, OSError):
        return None
    if done.returncode != 0:
        return None
    return done.stdout.decode('utf-8', 'replace')


def _sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def head(project_root):
    found = projects_module.kept_now(
        'head', project_root, lambda: _git(project_root, 'rev-parse', 'HEAD'))
    return (found or '').strip() or None


def _history(project_root):
    """`(common folder, hash)`: git's own folder, and the hash of what
    changes which commits a walk back from `HEAD` meets while `HEAD` stays
    where it is: the commits a shallow clone ends at, the grafts and the
    replace refs. The hash is None where git cannot say."""
    def read():
        top = projects_module.toplevel(project_root)
        if not top:
            return None, None
        common, replaced = fingerprint_module.side_by_side(
            lambda: _git(top, 'rev-parse', '--git-common-dir'),
            lambda: _git(top, 'for-each-ref',
                         '--format=%(refname) %(objectname)', 'refs/replace'))
        if common is None or replaced is None:
            return None, None
        folder = os.path.join(top, common.strip())
        return folder, _sha('\n'.join([replaced] + _hashed(
            [os.path.join(folder, 'shallow'),
             os.path.join(folder, 'info', 'grafts')])))
    return projects_module.kept_now('history', project_root, read)


def _hashed(paths):
    """`<path> <sha256>` for each file as it is on the disk, `<path> -` for
    one that cannot be read."""
    lines = []
    for path in paths:
        try:
            lines.append('%s %s' % (path, hashlib.sha256(
                pathlib.Path(path).read_bytes()).hexdigest()))
        except (IOError, OSError):
            lines.append('%s -' % path)
    return lines


# ---------------------------------------------------------------------------
# Blame
# ---------------------------------------------------------------------------

def _reading_files(project_root):
    """The hash of what changes how git reads a file's lines and who wrote
    them: every `.gitattributes` the index holds, `.git/info/attributes`,
    `.mailmap`, the `blame.*` and `mailmap.*` git settings, the files those
    settings name, each as it is on the disk, and the history (`_history`)."""
    top = projects_module.toplevel(project_root)
    common, history = _history(project_root)
    if not top or not history:
        return None
    listed, settings = fingerprint_module.side_by_side(
        lambda: _git(top, 'ls-files', '-z', '--',
                     ':(glob)**/.gitattributes', '.mailmap'),
        lambda: _git(top, 'config', '--get-regexp', r'^(blame|mailmap)\.'))
    names = sorted(part for part in (listed or '').split('\0') if part)
    paths = [os.path.join(top, *name.split('/')) for name in names]
    paths.append(os.path.join(common, 'info', 'attributes'))
    settings = settings or ''
    for line in settings.splitlines():
        name, _, value = line.partition(' ')
        if name.endswith(('ignorerevsfile', '.file')) and value:
            paths.append(os.path.join(top, os.path.expanduser(value)))
    return _sha('\n'.join([settings, history] + _hashed(paths)))


class Blames(object):
    """The blame of each clean marked test file, kept between statuses."""

    def __init__(self, project_root):
        self.root = project_root
        self.head = head(project_root)
        self.reading = _reading_files(project_root)
        self.prefix = projects_module.git_prefix(project_root)
        self.clean = fingerprint_module._clean_index(project_root)
        self.files = {}
        self.seen = {}
        data = load(project_root, 'blame')
        if not self.head or not self.reading \
                or data.get('reading') != self.reading:
            return
        kept = data.get('files') if isinstance(data.get('files'), dict) else {}
        before = data.get('head')
        if before == self.head:
            self.files = kept
        elif before and self._forward(before):
            moved = self._touched(before)
            if moved is not None:
                self.files = {path: entry for path, entry in kept.items()
                              if path not in moved}

    def _forward(self, before):
        try:
            done = subprocess.run(
                ['git', 'merge-base', '--is-ancestor', before, self.head],
                capture_output=True, cwd=self.root, timeout=60)
        except (subprocess.SubprocessError, OSError):
            return False
        return done.returncode == 0

    def _touched(self, before):
        """The paths any commit from `before` to `HEAD` changed, one a later
        commit put back included, or None where one of them is a merge: a
        merge can change which commit a line is blamed on in a file it
        leaves as it was."""
        span = '%s..%s' % (before, self.head)
        merges, listed = fingerprint_module.side_by_side(
            lambda: _git(self.root, 'rev-list', '--min-parents=2',
                         '--max-count=1', span, '--'),
            lambda: _git(self.root, '-c', 'log.showSignature=false', 'log',
                         '--format=', '--name-only', '--no-renames', '-z',
                         '--relative', span, '--'))
        if merges is None or merges.strip() or listed is None:
            return None
        return set(part for part in listed.split('\0') if part)

    def _blob(self, path):
        name = os.path.normpath(self.prefix + path).replace(os.sep, '/') \
            if self.prefix else path
        return self.clean.get(name)

    def get(self, path):
        """The kept blame of `path`, or None where it must be read."""
        blob = self._blob(path)
        entry = self.files.get(path)
        if not blob or not isinstance(entry, dict) \
                or entry.get('blob') != blob:
            return None
        lines = _unpacked(entry)
        if lines is not None:
            self.seen[path] = entry
        return lines

    def put(self, path, lines):
        """Keep the blame just read of `path`, where it is clean."""
        blob = self._blob(path)
        if blob and lines is not None:
            self.seen[path] = dict(_packed(lines), blob=blob)

    def save(self):
        if self.head and self.reading:
            save(self.root, 'blame', {'head': self.head,
                                      'reading': self.reading,
                                      'files': self.seen})


def _packed(lines):
    """`[(sha, time, email)]` as the distinct commits and one index a line."""
    commits = []
    at = {}
    order = []
    for line in lines:
        key = tuple(line)
        if key not in at:
            at[key] = len(commits)
            commits.append(list(key))
        order.append(at[key])
    return {'commits': commits, 'lines': order}


def _unpacked(entry):
    try:
        commits = [tuple(commit) for commit in entry['commits']]
        return [commits[index] for index in entry['lines']]
    except (KeyError, IndexError, TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Sign-offs
# ---------------------------------------------------------------------------

def _signoff_key(project_root):
    """`HEAD`, every tag with what it points at, the history (`_history`)
    and the index entries under `.purlin/evidence/package`, off the one read
    of the index: what the sign-off checks read."""
    tags = _git(project_root, 'for-each-ref', '--format=%(refname) '
                '%(objectname)', 'refs/tags')
    index = fingerprint_module._index(project_root)
    _common, history = _history(project_root)
    at = head(project_root)
    if tags is None or index is None or not history or not at:
        return None
    folder = projects_module.git_prefix(project_root) \
        + '.purlin/evidence/package/'
    return {'head': at, 'tags': _sha(tags), 'history': history,
            'index': _sha('\0'.join(' '.join(entry) for entry in index[0]
                                    if entry[0].startswith(folder)))}


class Signoffs(object):
    """The sign-off checks of one project, kept between statuses."""

    def __init__(self, project_root):
        self.root = project_root
        self.key = _signoff_key(project_root)
        data = load(project_root, 'signoffs')
        self.data = {'key': self.key, 'kept': {}}
        if self.key and data.get('key') == self.key \
                and isinstance(data.get('kept'), dict):
            self.data['kept'] = data['kept']

    def answer(self, kind, name, ask, keep=None):
        """`ask()` for `kind` and `name`, kept while the key holds and,
        where `keep` is given, while `keep(answer)` is true."""
        if not self.key:
            return ask()
        slot = self.data['kept'].setdefault(kind, {})
        if name in slot:
            return slot[name]
        found = ask()
        if keep is None or keep(found):
            slot[name] = found
            save(self.root, 'signoffs', self.data)
        return found


def signoffs(project_root):
    """The `Signoffs` of `project_root` for this status, or None where the
    cache is not read."""
    if not active():
        return None
    return projects_module.kept_now('signoff_cache', project_root,
                                    lambda: Signoffs(project_root))
