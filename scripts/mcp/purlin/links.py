"""`purlin:status --links`: a static check of the links between specs and tests.

It reads the specs and the test files of the working tree, untracked ones
included, and nothing else: no evidence, no fingerprint, no history and no
network, and it writes nothing. Each problem is named in the line the
status or a test run already prints for it:

- a marker naming a spec, a rule or a proof the project does not have, or a
  rule that has proofs, or a spec of a project below
  (`markers.marker_problems`);
- a number written twice, lines left from a merge conflict, a line under
  `## Proof` that is not a proof line, two specs of one name, and a
  `> Scope:` entry reaching into another project (`specs.spec_mistakes`);
- a line under `## Rules` with no number (`specs.unnumbered_warnings`).

A proof no marked test names is not a problem: a spec comes before its
tests, so the check counts them on one line and the exit does not change.

With `--against <ref>` it also names each number this branch added that
`<ref>` took or retired (`collisions`), and it leaves out each problem the
merge base with `<ref>` already held, counting them on one line: an old
backlog never blocks a push. The merge base is read, only where there is a
problem to compare, from git's objects into a temporary folder outside the
repository (`_held_at`): a git hook may run the check while a commit is being
made, and nothing here writes the index, the tree or the git folder.
"""

import contextlib
import os
import re
import shutil
import subprocess
import tempfile
import time

from purlin import collisions as collisions_module
from purlin import markers as markers_module
from purlin import notices
from purlin import nested as nested_module
from purlin import projects as projects_module
from purlin import specs as specs_module

# The kinds of `specs.spec_mistakes` lines that break a link. The others,
# such as a field Purlin does not read, are the status's to warn of.
LINK_KINDS = frozenset(('same_name', 'to_repair', 'proof_unread',
                        'scope_reach'))

NO_TEST_ONE = '1 proof has no test yet. Run purlin:status to see it.'
NO_TEST_MANY = '%d proofs have no test yet. Run purlin:status to see them.'
ALREADY_ONE = '1 problem was already on %s. Run %s to see it.'
ALREADY_MANY = '%d problems were already on %s. Run %s to see them.'
CHECK_ONE = 'purlin:status --links'
CHECK_ALL = 'purlin:status --links --all-projects'
BASE_UNREAD = ('%s: merge base not read. The problems named here may be older '
               'than this branch. Run git fsck to see what is missing.')
FETCHED = '%s was fetched %s ago.'
# How long since a ref's last fetch before the run says so.
STALE_SECONDS = 24 * 60 * 60
SUMMARY = 'Links: %s in %s and %s.'
SUMMARY_PROJECTS = 'Links: %s in %s.'
PROJECT_LINE = '%s: %s in %s and %s.'


def counted(count, one, many=None):
    """`1 spec`, `2 specs`; `many` where the plural is not `one` + `s`."""
    return '%d %s' % (count, one if count == 1 else (many or one + 's'))


def problems_phrase(count):
    return 'no problems' if not count else counted(count, 'problem')


def check(project_root):
    """`{problems, specs, markers, without_test}` for the project at
    `project_root`: `problems` the lines naming each problem, in the order
    the status gives them, then each marker's by file and line."""
    features = specs_module.scan_specs(project_root)
    suites = markers_module.read_suites(project_root)[0]
    scanned = markers_module.scan(project_root, suites)
    problems = [line for line in specs_module.spec_mistakes(project_root,
                                                            features)
                if getattr(line, 'kind', None) in LINK_KINDS]
    problems.extend(specs_module.unnumbered_warnings(features))
    problems.extend(markers_module.marker_problems(scanned, features,
                                                   project_root))
    tied = markers_module.tied_ids(project_root, scanned)
    without = 0
    for name, info in features.items():
        for proof_id, proof in (info.get('proofs') or {}).items():
            if not proof.get('manual') and (name, proof_id) not in tied:
                without += 1
    return {'problems': problems, 'specs': len(features),
            'markers': sum(len(found.markers) for found in scanned.values()),
            'without_test': without}


def _without_line(count):
    if not count:
        return []
    return [NO_TEST_ONE if count == 1 else NO_TEST_MANY % count]


# Where a problem's line names a place that moves when lines are added
# above it: `<file>:<line>` and `at line <n>`.
_LINE_NUMBER = re.compile(r'(?<=[\w.]):\d+\b|(?<=at line )\d+')


def held_key(line):
    """A problem's line with each line number taken out: a problem the
    merge base held is the same problem wherever its line now is."""
    return _LINE_NUMBER.sub(':#', str(line))


def _git(cwd, *args):
    try:
        done = subprocess.run(['git'] + list(args), capture_output=True,
                              text=True, encoding='utf-8',
                              errors='surrogateescape', cwd=cwd, timeout=60)
    except (subprocess.SubprocessError, OSError):
        return None
    return done.stdout if done.returncode == 0 else None


@contextlib.contextmanager
def _environment(**values):
    """Each of `values` set in this process's environment, or taken out
    where None, until the block ends."""
    kept = {name: os.environ.get(name) for name in values}

    def put(named):
        for name, value in named.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    put(values)
    try:
        yield
    finally:
        put(kept)


def _as_discovered(project_root):
    """The block with no `GIT_DIR` where git finds the same git folder by
    itself. A hook of a linked worktree is given one, under which git takes
    the folder it runs in for the top of the checkout, so a project below
    the top would be read as if it stood there."""
    given = os.environ.get('GIT_DIR')
    if not given or os.environ.get('GIT_WORK_TREE'):
        return _environment()
    named = _git(project_root, 'rev-parse', '--absolute-git-dir')
    with _environment(GIT_DIR=None):
        found = _git(project_root, 'rev-parse', '--absolute-git-dir')
    return _environment(GIT_DIR=None if found and found == named else given)


def _write_files(tree, base, paths):
    """Write each of `paths` under `tree` as the commit `base` holds it, a
    link as the file it leads to; False where one could not be read."""
    paths = [path for path in paths if '\n' not in path]
    if not paths:
        return True
    asked = ''.join('%s:%s\n' % (base, path) for path in paths)
    try:
        done = subprocess.run(
            ['git', 'cat-file', '--batch', '--follow-symlinks'], cwd=tree,
            input=os.fsencode(asked), capture_output=True, timeout=60)
        if done.returncode:
            return False
        out, at = done.stdout, 0
        for path in paths:
            end = out.index(b'\n', at)
            words = out[at:end].split()
            at = end + 1
            if words[-1] in (b'missing', b'ambiguous'):
                return False
            size = int(words[-1])
            content, at = out[at:at + size], at + size + 1
            if words[1] != b'blob':     # a link that leads to no file
                continue
            full = os.path.join(tree, *path.split('/'))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, 'wb') as handle:
                handle.write(content)
    except (subprocess.SubprocessError, OSError, ValueError, IndexError):
        return False
    return True


def _is_setting_or_spec(path):
    return ('/' + path).endswith('/' + projects_module.CONFIG) \
        or (path.endswith('.md') and 'specs' in path.split('/')[:-1])


def _write_base(tree, base, folders):
    """Write what `check` reads of each of `folders`, project folders under
    `tree`, as `base` holds it: every settings file and spec, then the files
    each project's suites match. False where one could not be read."""
    # No hook of the project runs, and the index is one file, there alone.
    if _git(tree, '-c', 'core.hooksPath=' + os.path.join(tree, 'hooks'),
            '-c', 'core.splitIndex=false', 'read-tree', base) is None:
        return False
    listed = _git(tree, 'ls-files', '-z')
    if listed is None:
        return False
    every = [path for path in listed.split('\0') if path]
    if not _write_files(tree, base, filter(_is_setting_or_spec, every)):
        return False
    tests = set()
    for folder in folders:
        prefix = os.path.relpath(folder, tree).replace(os.sep, '/') + '/'
        prefix = '' if prefix == './' else prefix
        if not os.path.isdir(folder):
            continue
        suites = markers_module.read_suites(folder)[0]
        own = projects_module.keep_own(
            [path[len(prefix):] for path in every if path.startswith(prefix)],
            projects_module.prune_dirs(folder))
        tests.update(prefix + path for path in own
                     if markers_module.may_hold_markers(path, suites))
    return _write_files(tree, base, sorted(tests))


def _held_at(base, folders):
    """`{folder: the problems it held}` at the commit `base`, for each of
    `folders`, or None where `base` could not be read.

    The files are read from git's objects into a temporary folder, with an
    index of its own there. Every git call made for them is given that
    index and that folder by name, whatever the caller's environment says,
    so none can reach the index of a commit being made, and none fetches."""
    git_dir = _git(folders[0], 'rev-parse', '--absolute-git-dir')
    if not git_dir:
        return None
    prefixes = [projects_module.git_prefix(folder).rstrip('/')
                for folder in folders]
    scratch = os.path.realpath(tempfile.mkdtemp(prefix='purlin-links-'))
    tree = os.path.join(scratch, 'base')
    os.mkdir(tree)
    copies = [os.path.join(tree, *prefix.split('/')) if prefix else tree
              for prefix in prefixes]
    try:
        with _environment(GIT_DIR=git_dir.strip(), GIT_WORK_TREE=tree,
                          GIT_INDEX_FILE=os.path.join(scratch, 'index'),
                          GIT_PREFIX=None, GIT_NO_LAZY_FETCH='1'):
            if not _write_base(tree, base, copies):
                return None
            return {folder: check(copy)['problems']
                    if os.path.isdir(copy) else []
                    for folder, copy in zip(folders, copies)}
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _fetched_line(project_root, ref):
    """`<ref> was fetched <n> days ago.` where `ref` is a remote branch and
    the newer of its reflog's last entry and `FETCH_HEAD` is over a day
    old; else None, and None where neither says when."""
    named = (_git(project_root, 'rev-parse', '--symbolic-full-name',
                  '--end-of-options', ref) or '').split()
    # Older gits echo `--end-of-options` as a line of its own.
    full = named[-1] if named else ''
    if not full.startswith('refs/remotes/'):
        return None
    times = []
    when = _git(project_root, 'reflog', 'show', '-n', '1',
                '--format=%gd', '--date=unix', full)
    found = re.search(r'@\{(\d+)\}', when or '')
    if found:
        times.append(int(found.group(1)))
    path = _git(project_root, 'rev-parse', '--git-path', 'FETCH_HEAD')
    if path:
        path = os.path.join(project_root, path.strip())
        if os.path.isfile(path):
            times.append(os.path.getmtime(path))
    if not times:
        return None
    age = time.time() - max(times)
    if age <= STALE_SECONDS:
        return None
    return FETCHED % (ref, counted(int(age // STALE_SECONDS), 'day'))


def _branch_only(problems, held):
    """`(this branch's problems, how many are among those `held`)`."""
    left = {}
    for line in held:
        left[held_key(line)] = left.get(held_key(line), 0) + 1
    mine = []
    already = 0
    for line in problems:
        key = held_key(line)
        if left.get(key):
            left[key] -= 1
            already += 1
        else:
            mine.append(line)
    return mine, already


def _collision_lines(project_root, ref, base):
    features = specs_module.scan_specs(project_root)
    return [collisions_module.line(entry, ref, notices.run(
        'purlin:spec %s' % entry['feature']))
        for entry in collisions_module.collisions(project_root, ref,
                                                  features, base)]


def _report(folders, against, command, ending):
    """`(lines, exit code)` for the project at the first of `folders` and
    those below it given with it: every problem, the proofs with no test and
    the problems `against`'s merge base held, each counted over all of them,
    then the lines `ending` gives for what was found. `command` shows the
    problems counted."""
    with _as_discovered(folders[0]):
        head = []
        base = None
        if against:
            base, why = collisions_module.against(folders[0], against)
            if base is None:
                return [why], 1
            fetched = _fetched_line(folders[0], against)
            head = [fetched] if fetched else []
        found = [dict(check(folder), folder=folder) for folder in folders]
        already = 0
        if base:
            already, unread = _leave_out_held(found, against, base)
            head += unread
            for one in found:
                one['problems'] = _collision_lines(
                    one['folder'], against, base) + one['problems']
        problems = [line for one in found for line in one['problems']]
        lines = head + problems + _without_line(sum(one['without_test']
                                                    for one in found))
        if already:
            lines.append(ALREADY_ONE % (against, command) if already == 1
                         else ALREADY_MANY % (already, against, command))
        return lines + ending(found, len(problems)), 1 if problems else 0


def _leave_out_held(found, against, base):
    """`(count, lines)`: take out of each of `found` the problems the merge
    base `base` held, and count them; `lines` says so where `base` could not
    be read, and then nothing is taken out."""
    asked = [one for one in found if one['problems']]
    if not asked:
        return 0, []
    held = _held_at(base, [one['folder'] for one in asked])
    if held is None:
        return 0, [BASE_UNREAD % against]
    count = 0
    for one in asked:
        one['problems'], already = _branch_only(one['problems'],
                                                held[one['folder']])
        count += already
    return count, []


def _counts(one):
    return (problems_phrase(len(one['problems'])),
            counted(one['specs'], 'spec'), counted(one['markers'], 'marker'))


def report(project_root, against=None):
    """`(lines, exit code)` of `--links` for one project, against the branch
    `against` names where it names one."""
    return _report([project_root], against, CHECK_ONE,
                   lambda found, _total: [SUMMARY % _counts(found[0])])


def report_all(project_root, against=None):
    """`(lines, exit code)` of `--links --all-projects`: each project's
    problems, the counts over all of them, then one line per project and the
    total. With `against`, every project is read against the one merge base
    and one checkout of it."""
    folders = [project_root] + sorted(projects_module.descendants(
        project_root))

    def ending(found, total):
        return [PROJECT_LINE % ((nested_module.display_name(one['folder']),)
                                + _counts(one)) for one in found] \
            + [SUMMARY_PROJECTS % (problems_phrase(total),
                                   counted(len(found), 'project'))]
    return _report(folders, against, CHECK_ALL, ending)
