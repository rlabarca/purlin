"""What one status keeps for the next: `git blame` results and the sign-off checks.

The cache lives under `.purlin/runtime/cache/`, which git ignores, one JSON
file per kind, each holding the plugin version that wrote it. It is read only
while `using` runs, which `status.sync_status` and the status script's spec
view do; nothing else opens it, so the evidence package and `purlin:sign`
never read it. `PURLIN_NO_CACHE=1` turns it off, and with it a root's reuse of
its children's summaries (`nested.child_summary`).

A file that cannot be read, or that another version wrote, is ignored and
written again; deleting the folder changes no output.

- `blame.json`: for each marked test file whose working tree equals its index
  entry, the blob id and the blame read for it, under the `HEAD` it was read
  at and the hash of the files that change how git reads a file
  (`.gitattributes`, `.git/info/attributes`, `.mailmap`). After `HEAD` moves
  forward, the files the move touched are blamed again and the others kept;
  after any other move (a checkout, a rebase, an amend) every file is.
- `signoffs.json`: each version's sign-offs as `signatures.load_signoffs`
  reads them, with how far `HEAD` is from each and the wording each package
  signed, under `HEAD`, the tags and the index entries of the sign-off files.
"""

import functools
import hashlib
import json
import os
import pathlib
import subprocess

from purlin import PURLIN_VERSION
from purlin import projects as projects_module

FOLDER = os.path.join('.purlin', 'runtime', 'cache')
_ACTIVE = {'depth': 0}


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


def active():
    """True while `using` runs, the cache is not turned off and a status
    snapshot is open, so the index the cache trusts is one read for it."""
    return (bool(_ACTIVE['depth']) and not disabled()
            and projects_module.in_snapshot())


def _path(project_root, name):
    return os.path.join(project_root, FOLDER, name + '.json')


def load(project_root, name):
    """The data `save` wrote under `name`, or `{}` where the file is missing,
    cannot be read or was written by another version."""
    try:
        with open(_path(project_root, name), encoding='utf-8') as handle:
            found = json.load(handle)
    except (IOError, OSError, ValueError):
        return {}
    if not isinstance(found, dict) or found.get('version') != PURLIN_VERSION:
        return {}
    data = found.get('data')
    return data if isinstance(data, dict) else {}


def save(project_root, name, data):
    """Write `data` under `name`; a write that fails changes nothing."""
    path = _path(project_root, name)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + '.tmp', 'w', encoding='utf-8') as handle:
            json.dump({'version': PURLIN_VERSION, 'data': data}, handle,
                      separators=(',', ':'), sort_keys=True)
        os.replace(path + '.tmp', path)
    except (IOError, OSError):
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


# ---------------------------------------------------------------------------
# Blame
# ---------------------------------------------------------------------------

def _reading_files(project_root):
    """The hash of what changes how git reads a file's lines and who wrote
    them: every `.gitattributes` the index holds, `.git/info/attributes`,
    `.mailmap`, the `blame.*` and `mailmap.*` git settings, and the files
    those settings name, each as it is on the disk."""
    top = projects_module.toplevel(project_root)
    if not top:
        return None
    listed = _git(top, 'ls-files', '-z', '--', ':(glob)**/.gitattributes',
                  '.mailmap')
    common = _git(top, 'rev-parse', '--git-common-dir')
    names = sorted(part for part in (listed or '').split('\0') if part)
    paths = [os.path.join(top, *name.split('/')) for name in names]
    if common:
        paths.append(os.path.join(top, common.strip(), 'info', 'attributes'))
    settings = _git(top, 'config', '--get-regexp', r'^(blame|mailmap)\.') or ''
    for line in settings.splitlines():
        name, _, value = line.partition(' ')
        if name.endswith(('ignorerevsfile', '.file')) and value:
            paths.append(os.path.join(top, os.path.expanduser(value)))
    lines = [settings]
    for path in paths:
        try:
            lines.append('%s %s' % (path, hashlib.sha256(
                pathlib.Path(path).read_bytes()).hexdigest()))
        except (IOError, OSError):
            lines.append('%s -' % path)
    return _sha('\n'.join(lines))


class Blames(object):
    """The blame of each clean marked test file, kept between statuses."""

    def __init__(self, project_root):
        from purlin import fingerprint as fingerprint_module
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
        listed = _git(self.root, 'diff', '--name-only', '--no-renames', '-z',
                      '--relative', before, self.head, '--')
        if listed is None:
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
    """`HEAD`, every tag with what it points at, and the index entries under
    `.purlin/evidence/package`: what the sign-off checks read."""
    tags = _git(project_root, 'for-each-ref', '--format=%(refname) '
                '%(objectname)', 'refs/tags')
    index = _git(project_root, 'ls-files', '-s', '-z', '--',
                 '.purlin/evidence/package')
    at = head(project_root)
    if tags is None or index is None or not at:
        return None
    return {'head': at, 'tags': _sha(tags), 'index': _sha(index)}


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
