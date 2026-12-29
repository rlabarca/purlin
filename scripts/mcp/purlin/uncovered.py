"""The files of code no spec covers, and whether one changed since a result.

A fingerprint covers the files a spec's `> Scope:` names. A break in any
other file changes no fingerprint, so a result taken before it would still
read as passing. `View.changed` answers for one section of the evidence
whether such a file changed since the results it holds were taken; a section
one did is out of date (`evidence.check`) and no run carries it.

A file of code here is any file of the project's own folder, tracked or
neither tracked nor ignored, but these: `NOT_CODE` and every `.md` file, the
files Purlin writes, a report a build wrote and Purlin recorded, a test file
the `tests` setting lists, and a file a `> Scope:` reaches. No language is known: a file `files` lists is a test file
where it carries a marker or declares a test as `markers` reads one. A file
in the folder of a project below belongs to that project. An anchor covers
every file already (`fingerprint.project_files`), so its scope is not read
and its sections are not asked.

The compare is git's: the commit the section names, and the one each result
it carries was taken at, against `HEAD`, and then what is not committed. A
section taken with nothing uncommitted is compared exactly. For one taken
with changes standing, git does not say which: a file last written before the
results were recorded stood then as it stands now. Nor does it say when a file
git does not track was written, so each is compared that way, and what the
tests themselves leave behind ends none of their results.

A squash or a rebase leaves a clone without the commit named. The newest
commit that wrote the evidence file then stands for it. With neither, or in a
shallow clone, what changed is not known, and the section is out of date.
"""

import calendar
import os
import re
import time

from purlin import fingerprint, markers
from purlin import projects as projects_module

NOT_CODE = ('specs/', '.purlin/', '.claude/', 'docs/')
WRITTEN = ('.gitignore', 'purlin-report.html')

ONE = '%s, which no rule covers, changed since %s'
MANY = '%s and %d more, which no rule covers, changed since %s'
UNKNOWN = ('whether code no rule covers changed since %s is not known, as this '
           'clone does not hold that commit')

# `{(folder, commit, HEAD): the paths that differ, or None where the clone
# lacks the commit}`. Two commits differ by the same files for good.
_DIFFERENT = {}
# `{folder: the report files recorded in it}`, paths from the folder.
_REPORTS = {}
_IDS = re.compile(r'^([0-9a-f]{40,64}) ([0-9a-f]{40,64})\n')


def reason(paths, commit):
    """Why a section is out of date, `paths` being `View.changed`'s answer."""
    short = commit[:7]
    if paths is None:
        return UNKNOWN % short
    return ONE % (paths[0], short) if len(paths) == 1 \
        else MANY % (paths[0], len(paths) - 1, short)


def leave_out(project_root, reports):
    """The files `reports`, paths from the project folder, are no code."""
    _REPORTS.setdefault(project_root, set()).update(reports)


def view(project_root, features):
    """The project's `View`, one for a whole `projects.snapshot` call."""
    return projects_module.kept_now(
        'uncovered', project_root, lambda: View(project_root, features))


def look_ahead(project_root, features, sections):
    """Ask git once what changed since every commit `sections` name."""
    leave_out(project_root, {
        listed['path'] for section in sections
        for listed in section.get('reports') or ()
        if isinstance(listed, dict) and isinstance(listed.get('path'), str)})
    if sections:
        view(project_root, features).compare(
            {commit for section in sections for commit in _commits(section)})


def _commits(section):
    """The commit a section names, then each its results were carried from."""
    found = [section.get('commit')]
    for entry in section.get('proofs') or ():
        carried = entry.get('carried') if isinstance(entry, dict) else None
        if isinstance(carried, dict):
            found.append(carried.get('commit'))
    return list(dict.fromkeys(
        commit for commit in found if isinstance(commit, str) and commit))


class View(object):
    """What `changed` reads of one project, each part asked once."""

    def __init__(self, project_root, features):
        self.root = project_root
        self.prefix = projects_module.git_prefix(project_root)
        self.head = (fingerprint._git_text(
            project_root, ['rev-parse', '-q', '--verify', 'HEAD']) or ''
        ).strip()
        self.prunes = projects_module.prune_dirs(project_root)
        self.suites = markers.read_suites(project_root)[0]
        self.plain, self.globs = set(), []
        for info in features.values():
            if not info.get('is_anchor'):
                for entry in info.get('scope') or ():
                    self._cover(entry.strip())
        self._code = {}
        self._since = {}
        self._loose = None
        self._wrote = None

    def _cover(self, entry):
        if projects_module.is_shared(entry):
            entry = entry.lstrip('/')
            if not entry.startswith(self.prefix):
                return
            entry = entry[len(self.prefix):]
        entry = re.sub(r'^(\./)+', '', entry).rstrip('/')
        if any(char in entry for char in '*?['):
            self.globs.append(re.compile(markers._glob_regex(entry)))
        else:
            self.plain.add('' if entry == '.' else entry)

    def is_code(self, path):
        """True for a file of code no spec covers, `path` from the project."""
        if path not in self._code:
            self._code[path] = self._is_code(path)
        return self._code[path]

    def _is_code(self, path):
        if path.startswith(NOT_CODE) or path.lower().endswith('.md') \
                or path in WRITTEN or projects_module.is_record(path) \
                or path in _REPORTS.get(self.root, ()) \
                or projects_module.pruned(path, self.prunes):
            return False
        parts = path.split('/')
        if '' in self.plain or any('/'.join(parts[:count]) in self.plain
                                   for count in range(1, len(parts) + 1)) \
                or any(glob.match(path) for glob in self.globs):
            return False
        return not self._is_test(path)

    def _is_test(self, path):
        suite = markers.suite_of(path, self.suites)
        if suite is None:
            return False
        try:
            with open(os.path.join(self.root, *path.split('/')),
                      encoding='utf-8') as handle:
                text = handle.read()
        except (IOError, OSError, UnicodeDecodeError):
            return False
        ext = os.path.splitext(path)[1].lower()
        return bool(markers.declared_tests(text, ext)
                    or markers.comment_markers(text, ext))

    def loose(self):
        """`{path: whether git tracks it}` for the files of code whose
        change no commit holds."""
        if self._loose is None:
            known = fingerprint.loose_files(self.root)
            self._loose = {
                path: code != '??' for code, path in projects_module.status_entries(
                    self.root, '--no-renames', '--untracked-files=all') or ()
                if (code != '??' or self.prefix + path in known)
                and self.is_code(path)}
        return self._loose

    def compare(self, commits):
        """Fill `_DIFFERENT` for each of `commits`, in one question."""
        wanted = [commit for commit in commits
                  if (self.root, commit, self.head) not in _DIFFERENT]
        if not wanted or not self.head:
            return
        # `<commit>:<folder>` is the project's own folder at that commit.
        names = [self.head] + wanted
        asked = ''.join('%s^{commit}\n%s:%s\n' % (
            name, name, self.prefix.rstrip('/')) for name in names)
        lines = (fingerprint._git_text(
            self.root, ['cat-file', '--batch-check=%(objectname)'],
            asked) or '').splitlines()
        if len(lines) != 2 * len(names):
            lines = ['missing'] * (2 * len(names))
        trees = {}
        for name, held, tree in zip(names, lines[::2], lines[1::2]):
            trees[name] = None if held.endswith('missing') \
                or tree.endswith('missing') else tree
        now = trees[self.head]
        pairs = sorted({tree for tree in trees.values() if tree and now})
        found = {tree: [] for tree in pairs}
        here = None
        for field in (fingerprint._git_text(
                self.root, ['diff-tree', '--stdin', '-r', '-z',
                            '--no-renames', '--name-only'],
                ''.join('%s %s\n' % (tree, now) for tree in pairs))
                or '').split('\0') if pairs else ():
            opened = _IDS.match(field)
            while opened:
                # Two trees that are the same give their names alone.
                here, field = opened.group(1), field[opened.end():]
                opened = _IDS.match(field)
            if field and here in found:
                found[here].append(field)
        for commit in wanted:
            _DIFFERENT[(self.root, commit, self.head)] = found.get(
                trees[commit])

    def since(self, commit, path):
        """The files of code that differ between `commit` and `HEAD`, or None
        where that is not known. `path` is the evidence file naming it."""
        if (commit, path) in self._since:
            return self._since[(commit, path)]
        self.compare([commit])
        different = _DIFFERENT.get((self.root, commit, self.head))
        if different is None:
            wrote = self._writer(path)
            if wrote:
                self.compare([wrote])
                different = _DIFFERENT.get((self.root, wrote, self.head))
        found = None if different is None else [
            name for name in different if self.is_code(name)]
        self._since[(commit, path)] = found
        return found

    def _writer(self, path):
        """The newest commit that wrote the evidence file `path`, or None."""
        if self._wrote is None:
            self._wrote = {}
            shallow = fingerprint._git_text(
                self.root, ['rev-parse', '--is-shallow-repository']) or ''
            commit = None
            for field in () if shallow.strip() == 'true' else (
                    fingerprint._git_text(self.root, [
                        'log', '-z', '--relative', '--name-only',
                        '--format=%x01%H', '--', '.purlin/evidence'])
                    or '').split('\0'):
                field = field.strip('\n')
                if field.startswith('\x01'):
                    commit = field[1:].strip()
                elif field:
                    self._wrote.setdefault(field, commit)
        return self._wrote.get(path)

    def changed(self, section, path):
        """`(paths, commit)` where a file of code no spec covers changed since
        the section's results were taken, `paths` None where that is not
        known; None where none did."""
        if not projects_module.toplevel(self.root):
            return None
        commits = _commits(section)
        dirty = section.get('dirty') is True
        loose = [name for name, tracked in self.loose().items()
                 if tracked and not dirty or self._newer(name, section)]
        if loose:
            return loose, commits[0] if commits else 'then'
        for commit in commits:
            found = self.since(commit, path)
            if found is None:
                return None, commit
            if dirty:
                found = [name for name in found if self._newer(name, section)]
            if found:
                return found, commit
        return None

    def _newer(self, name, section):
        """False where the file was last written before the results were
        recorded, to the second they are written in: it stood then as it
        stands now."""
        try:
            at = calendar.timegm(time.strptime(
                str(section.get('at')), '%Y-%m-%dT%H:%M:%SZ'))
            return int(os.stat(os.path.join(
                self.root, *name.split('/'))).st_mtime) > at
        except (OSError, ValueError):
            return True
