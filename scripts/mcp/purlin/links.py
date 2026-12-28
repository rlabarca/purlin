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
backlog never blocks a push. The merge base is read from a temporary
worktree of it, one for every project checked, which is removed again.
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


def _git(cwd, *args, env=None):
    try:
        done = subprocess.run(['git'] + list(args), capture_output=True,
                              text=True, encoding='utf-8', errors='replace',
                              cwd=cwd, timeout=60, env=env)
    except (subprocess.SubprocessError, OSError):
        return None
    return done.stdout if done.returncode == 0 else None


@contextlib.contextmanager
def _base_tree(project_root, base):
    """The commit `base` checked out in a temporary worktree, as its folder,
    or None where one cannot be made. The checkout runs no hook and fetches
    no Git LFS file, so it stays local."""
    top = projects_module.toplevel(project_root)
    if not top:
        yield None
        return
    scratch = tempfile.mkdtemp(prefix='purlin-links-')
    tree = os.path.join(scratch, 'base')
    try:
        quiet = dict(os.environ, GIT_LFS_SKIP_SMUDGE='1')
        made = _git(top, '-c', 'core.hooksPath=' + scratch, 'worktree', 'add',
                    '-q', '--detach', tree, base, env=quiet)
        yield None if made is None else tree
    finally:
        _git(top, 'worktree', 'remove', '--force', tree)
        shutil.rmtree(scratch, ignore_errors=True)
        _git(top, 'worktree', 'prune')


def _held(project_root, tree):
    """The problems the project held in `tree`, `_base_tree`'s folder; none
    where the project is not there or no tree could be made."""
    if tree is None:
        return []
    prefix = projects_module.git_prefix(project_root)
    folder = os.path.join(tree, *prefix.rstrip('/').split('/')) \
        if prefix else tree
    return check(folder)['problems'] if os.path.isdir(folder) else []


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


def _checked(folders, against=None, base=None, tree=None):
    """`check` of each of `folders`, in order. With `against`, whose merge
    base is `base`, checked out at `tree`, each one's `problems` are this
    branch's alone, the numbers `against` took first, and its `already` how
    many more the merge base held."""
    found = []
    for folder in folders:
        one = dict(check(folder), folder=folder, already=0)
        if base:
            mine, one['already'] = _branch_only(one['problems'],
                                                _held(folder, tree))
            one['problems'] = _collision_lines(folder, against, base) + mine
        found.append(one)
    return found


def _report(folders, against, command, ending):
    """`(lines, exit code)` for the project at the first of `folders` and
    those below it given with it: every problem, the proofs with no test and
    the problems `against`'s merge base held, each counted over all of them,
    then the lines `ending` gives for what was found. `command` shows the
    problems counted."""
    head = []
    if against:
        base, why = collisions_module.against(folders[0], against)
        if base is None:
            return [why], 1
        fetched = _fetched_line(folders[0], against)
        head = [fetched] if fetched else []
        with _base_tree(folders[0], base) as tree:
            found = _checked(folders, against, base, tree)
    else:
        found = _checked(folders)
    problems = [line for one in found for line in one['problems']]
    already = sum(one['already'] for one in found)
    lines = head + problems + _without_line(sum(one['without_test']
                                                for one in found))
    if already:
        lines.append(ALREADY_ONE % (against, command) if already == 1
                     else ALREADY_MANY % (already, against, command))
    return lines + ending(found, len(problems)), 1 if problems else 0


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
