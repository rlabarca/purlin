"""Tests for the renumbering helper (specs/spec/renumber.md).

Every test builds real git repositories in a temporary directory: a host is a
repository on disk that a checkout clones, and a merge that writes a number
twice is made for real, stopped on its conflict and resolved by hand, or left
as git stopped it for the helper to resolve.
"""

import json
import os
import re
import socket
import subprocess
import sys
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'scripts', 'spec', 'renumber.py')

DRY_RUN = 'Nothing is changed: this is a dry run.'
NOT_REACHED = ('origin was not reached, so numbers come from what this clone '
               'already holds.')
NO_BRANCH = ('--against: no branch to compare with, so nothing was compared. '
             'To name one, set base in .purlin/config.json.')
TESTS = [{'name': 'pytest', 'run': 'pytest {files}', 'report': None,
          'format': 'junit', 'files': ['tests/test_*.py']}]


# ---------------------------------------------------------------------------
# Repositories
# ---------------------------------------------------------------------------

def _git(args, cwd, check=True):
    return subprocess.run(['git'] + args, cwd=cwd, capture_output=True,
                          text=True, check=check)


def _sha(cwd, ref='HEAD'):
    return _git(['rev-parse', ref], cwd).stdout.strip()


def _write(root, path, text):
    full = os.path.join(root, *path.split('/'))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)


def _read(root, path):
    with open(os.path.join(root, *path.split('/')), 'rb') as handle:
        return handle.read()


def _identity(root):
    for key, value in (('user.email', 'test@test.com'), ('user.name', 'Test'),
                       ('pull.rebase', 'false'), ('commit.gpgsign', 'false')):
        _git(['config', key, value], root)


def _commit(root, files, message='feat: change'):
    for path, text in files.items():
        _write(root, path, text)
    _git(['add', '-A'], root)
    _git(['commit', '-q', '-m', message], root)
    return _sha(root)


def _repo(root, files):
    os.makedirs(root, exist_ok=True)
    _write(root, '.purlin/config.json', json.dumps({'tests': TESTS}))
    _git(['-c', 'init.defaultBranch=main', 'init', '-q'], root)
    _identity(root)
    _commit(root, files, 'chore: start')
    return root


def _clone(source, root):
    _git(['clone', '-q', source, root], os.path.dirname(root))
    _identity(root)
    return root


def _spec(rules, proofs, highest_rule, highest_proof):
    """`login`'s text: `rules` and `proofs` are lists of whole lines."""
    lines = ['# Feature: login', '',
             '> Highest-Rule: %d' % highest_rule,
             '> Highest-Proof: %d' % highest_proof, '', '## Rules', '']
    lines += ['- %s' % line for line in rules]
    lines += ['', '## Proof', '']
    lines += ['- %s' % line for line in proofs]
    return '\n'.join(lines) + '\n'


SPEC = 'specs/auth/login.md'
RULE = 'RULE-1: Signs a person in'
ONE = 'PROOF-1 (RULE-1): One'


def _marker(proof):
    return '# purlin: login %s\ndef test_it():\n    pass\n' % proof


def _merge(checkout, resolved):
    """Pull `origin/main` into `checkout`, stop on the conflict, write
    `resolved` over the spec and commit the merge."""
    stopped = _git(['pull', '-q', '--no-edit'], checkout, check=False)
    assert stopped.returncode != 0, stopped
    _write(checkout, SPEC, resolved)
    _git(['add', '-A'], checkout)
    _git(['commit', '-q', '--no-edit'], checkout)


def _merged_twice(tmp_path):
    """A checkout whose merge left `login` writing `PROOF-4` twice: its own
    `B` on line 13 above `origin/main`'s `A` on line 14. `tests/test_b.py`
    names `PROOF-4` from the branch, `tests/test_a.py` from `origin/main`,
    and the host's `qa/age-proofs`, cut before `A`, holds `B` too and adds
    `tests/test_qa.py` naming it."""
    host = _repo(str(tmp_path / 'host'),
                 {SPEC: _spec([RULE], [ONE], 1, 1)})
    checkout = _clone(host, str(tmp_path / 'checkout'))
    _commit(host, {SPEC: _spec([RULE], [ONE, 'PROOF-4 (RULE-1): A'], 1, 4),
                   'tests/test_a.py': _marker('PROOF-4')})
    _git(['checkout', '-q', '-b', 'qa/age-proofs', 'HEAD~1'], host)
    _commit(host, {SPEC: _spec([RULE], [ONE, 'PROOF-4 (RULE-1): B'], 1, 4),
                   'tests/test_qa.py': _marker('PROOF-4')})
    _git(['checkout', '-q', 'main'], host)
    _commit(checkout, {SPEC: _spec([RULE], [ONE, 'PROOF-4 (RULE-1): B'], 1, 4),
                       'tests/test_b.py': _marker('PROOF-4')})
    _merge(checkout, _spec([RULE], [ONE, 'PROOF-4 (RULE-1): B',
                                     'PROOF-4 (RULE-1): A'], 1, 4))
    return checkout


def _renumber(root, *args, answer='', feature='login'):
    """`(exit code, the lines printed)` for one run of the helper, `answer`
    being all there is on its input."""
    result = subprocess.run(
        [sys.executable, SCRIPT] + ([feature] if feature else [])
        + ['--project-root', root] + list(args),
        capture_output=True, text=True, input=answer)
    return result.returncode, result.stdout.splitlines()


def _files(root):
    """`{path: bytes}` for every file outside `.git`."""
    found = {}
    for folder, dirs, names in os.walk(root):
        dirs[:] = [name for name in dirs if name != '.git']
        for name in names:
            path = os.path.relpath(os.path.join(folder, name), root)
            found[path] = _read(root, path.replace(os.sep, '/'))
    return found


# ---------------------------------------------------------------------------
# A merge left as git stopped it
# ---------------------------------------------------------------------------

ABOUT = '> Description: Signing a person in.'
EIGHT = [1, 2, 3, 4, 5, 8]
EIGHT_RULES = ['RULE-%d: Rule %d' % (n, n) for n in EIGHT]
EIGHT_PROOFS = ['PROOF-%d (RULE-%d): Proof %d' % (n, n, n) for n in EIGHT]


def _login(rules, proofs, highest=(8, 8), about=ABOUT, wrap=0):
    """`login`'s text under a description: with `wrap` 0 and both
    `> Highest-` lines, `> Highest-Proof:` is line 6 and the first rule line
    10. `highest` None leaves both lines out."""
    lines = ['# Feature: login', '', about]
    lines += ['>   and what follows a wrong password.'] * wrap
    lines += ['> Scope: src/login.py']
    if highest:
        lines += ['> Highest-Rule: %d' % highest[0],
                  '> Highest-Proof: %d' % highest[1]]
    lines += ['', '## Rules', '']
    lines += ['- %s' % line for line in rules]
    lines += ['', '## Proof', '']
    lines += ['- %s' % line for line in proofs]
    return '\n'.join(lines) + '\n'


def _stopped(tmp_path, base, on_main, on_branch):
    """A checkout on `main` whose merge of `qa/login` stopped on a conflict
    in `login` and is left there. `main` holds `on_main`, pulled from the host
    it was cloned from, and `qa/login` holds `on_branch`, both made from
    `base`."""
    host = _repo(str(tmp_path / 'host'), {SPEC: base})
    checkout = _clone(host, str(tmp_path / 'checkout'))
    _git(['checkout', '-q', '-b', 'qa/login'], checkout)
    _commit(checkout, {SPEC: on_branch})
    _commit(host, {SPEC: on_main})
    _git(['checkout', '-q', 'main'], checkout)
    _git(['pull', '-q', '--no-edit'], checkout)
    stopped = _git(['merge', '--no-edit', 'qa/login'], checkout, check=False)
    assert stopped.returncode != 0 and 'CONFLICT' in stopped.stdout, stopped
    return checkout


def _collided(tmp_path):
    """The merge of the real-skills check: `main` adds `RULE-9`, `A`, with
    `PROOF-9`; `qa/login` adds `RULE-9`, `B`, with `PROOF-10`, and `PROOF-9`
    for `RULE-3`. Git stops on three conflicts: `> Highest-Proof:` at line
    6, the rule lines at line 20 and the proof lines at line 34."""
    return _stopped(
        tmp_path, _login(EIGHT_RULES, EIGHT_PROOFS),
        _login(EIGHT_RULES + ['RULE-9: A'],
               EIGHT_PROOFS + ['PROOF-9 (RULE-9): A proof'], (9, 9)),
        _login(EIGHT_RULES + ['RULE-9: B'],
               EIGHT_PROOFS + ['PROOF-9 (RULE-3): A boundary',
                               'PROOF-10 (RULE-9): B proof'], (9, 10)))


def _conflict_lines(root):
    return [line for line in _read(root, SPEC).decode('utf-8').splitlines()
            if line.startswith(('<<<<<<<', '=======', '>>>>>>>', '|||||||'))]


# ---------------------------------------------------------------------------
# The tests
# ---------------------------------------------------------------------------

class TestPlan:

    # purlin: renumber PROOF-1
    def test_a_dry_run_changes_nothing(self, tmp_path):
        root = _merged_twice(tmp_path)
        before = _files(root)
        code, lines = _renumber(root, '--dry-run')
        assert code == 0
        assert len(lines) > 1 and lines[-1] == DRY_RUN, lines
        assert _files(root) == before

    # purlin: renumber PROOF-2
    def test_the_line_not_on_the_default_branch_moves(self, tmp_path):
        _code, lines = _renumber(_merged_twice(tmp_path), '--dry-run')
        assert lines[0] == 'login: PROOF-4 at line 13 becomes PROOF-5: "B".', \
            lines

    # purlin: renumber PROOF-3
    def test_neither_line_on_the_default_branch(self, tmp_path):
        host = _repo(str(tmp_path / 'host'), {SPEC: _spec([RULE], [ONE], 1, 1)})
        checkout = _clone(host, str(tmp_path / 'checkout'))
        _commit(checkout, {SPEC: _spec([RULE], [
            ONE, 'PROOF-7 (RULE-1): X', 'PROOF-7 (RULE-1): Y'], 1, 7)})
        _code, lines = _renumber(checkout, '--dry-run')
        assert lines[0] == (
            'login: PROOF-7 at line 14 becomes PROOF-8: "Y". Neither line is '
            'on origin/main, so the later one moves.'), lines

    # purlin: renumber PROOF-4
    def test_no_default_branch(self, tmp_path):
        root = _repo(str(tmp_path / 'proj'), {SPEC: _spec([RULE], [
            ONE, 'PROOF-4 (RULE-1): A', 'PROOF-4 (RULE-1): B'], 1, 4)})
        _code, lines = _renumber(root, '--dry-run')
        assert lines[0] == (
            'login: PROOF-4 at line 14 becomes PROOF-5: "B". This checkout has '
            'no copy of a default branch, so the later one moves.'), lines


class TestComments:

    # purlin: renumber PROOF-5
    def test_a_comment_written_for_the_moving_line_moves(self, tmp_path):
        root = _merged_twice(tmp_path)
        _code, lines = _renumber(root, '--dry-run')
        assert 'tests/test_b.py:1 names login PROOF-4 and moves to PROOF-5.' \
            in lines, lines
        _renumber(root, '--yes')
        assert _read(root, 'tests/test_b.py').startswith(
            b'# purlin: login PROOF-5\n')

    # purlin: renumber PROOF-6
    def test_a_comment_written_for_the_kept_line_stays(self, tmp_path):
        root = _merged_twice(tmp_path)
        _code, lines = _renumber(root, '--dry-run')
        assert not [line for line in lines if 'test_a.py' in line], lines
        _renumber(root, '--yes')
        assert _read(root, 'tests/test_a.py').startswith(
            b'# purlin: login PROOF-4\n')

    # purlin: renumber PROOF-7
    def test_an_uncommitted_comment_is_named_not_changed(self, tmp_path):
        root = _merged_twice(tmp_path)
        _write(root, 'tests/test_new.py', _marker('PROOF-4'))
        _code, lines = _renumber(root, '--dry-run')
        assert ('tests/test_new.py:1 names login PROOF-4 and is not committed, '
                'so it is not changed: check which proof it means.') in lines, \
            lines
        _renumber(root, '--yes')
        assert _read(root, 'tests/test_new.py').startswith(
            b'# purlin: login PROOF-4\n')

    # purlin: renumber PROOF-8
    def test_a_test_marked_while_proof_4_read_a_moves_to_proof_6_where_a_is_now(
            self, tmp_path):
        # The test is committed while PROOF-4 reads `A`, and is not changed
        # again; a later commit rewords PROOF-4 to `B` and writes `A` under
        # PROOF-6.
        root = _repo(str(tmp_path / 'proj'), {
            SPEC: _spec([RULE], [ONE, 'PROOF-4 (RULE-1): A'], 1, 4),
            'tests/test_login.py': _marker('PROOF-4')})
        _commit(root, {SPEC: _spec([RULE], [
            ONE, 'PROOF-4 (RULE-1): B', 'PROOF-6 (RULE-1): A'], 1, 6)},
            'spec(login): PROOF-4 reworded, its old wording now PROOF-6')
        _code, lines = _renumber(root, '--dry-run')
        assert lines[0] == ('tests/test_login.py:1 names login PROOF-4 and '
                            'moves to PROOF-6, where its old wording is now.'), \
            lines
        _renumber(root, '--yes')
        assert _read(root, 'tests/test_login.py').startswith(
            b'# purlin: login PROOF-6\n')


class TestTheRest:

    # purlin: renumber PROOF-9
    def test_the_highest_line_is_raised(self, tmp_path):
        root = _merged_twice(tmp_path)
        _code, lines = _renumber(root, '--dry-run')
        assert 'login: > Highest-Proof: 4 becomes 5.' in lines, lines
        _renumber(root, '--yes')
        assert b'\n> Highest-Proof: 5\n' in _read(root, SPEC)

    # purlin: renumber PROOF-10
    def test_a_comment_on_another_branch_is_named(self, tmp_path):
        root = _merged_twice(tmp_path)
        before = _sha(root, 'refs/remotes/origin/qa/age-proofs')
        _code, lines = _renumber(root, '--dry-run')
        sentence = (
            'origin/qa/age-proofs names login PROOF-4 at tests/test_qa.py:1, '
            'which this checkout does not change. If it means the line that '
            'moves, move it to PROOF-5 on that branch.')
        assert sentence in lines, lines
        assert [line for line in lines if 'names login' in line
                and 'which this checkout' in line] == [
            line for line in lines if line.startswith('origin/qa/age-proofs')]
        # The one comment is named once, the last line before the two that
        # close a dry run, and in the run that makes the edits.
        assert [line for line in lines if 'origin/' in line] == [sentence], \
            lines
        assert lines.index(sentence) == len(lines) - 3, lines
        _code, lines = _renumber(root, '--yes')
        assert [line for line in lines if 'origin/' in line] == [sentence], \
            lines
        assert _sha(root, 'refs/remotes/origin/qa/age-proofs') == before

    # purlin: renumber PROOF-11
    def test_a_moved_rule_takes_its_new_proofs(self, tmp_path):
        host = _repo(str(tmp_path / 'host'), {SPEC: _spec([RULE], [ONE], 1, 1)})
        checkout = _clone(host, str(tmp_path / 'checkout'))
        _commit(host, {SPEC: _spec([RULE, 'RULE-2: Main'], [
            ONE, 'PROOF-2 (RULE-2): Main proof'], 2, 2)})
        _commit(checkout, {SPEC: _spec([RULE, 'RULE-2: Branch'], [
            ONE, 'PROOF-3 (RULE-2): Branch proof'], 2, 3)})
        _merge(checkout, _spec(
            [RULE, 'RULE-2: Branch', 'RULE-2: Main'],
            [ONE, 'PROOF-2 (RULE-2): Main proof',
             'PROOF-3 (RULE-2): Branch proof'], 2, 3))
        _code, lines = _renumber(checkout, '--dry-run')
        assert 'login: PROOF-3 at line 16 now names RULE-3.' in lines, lines
        assert not [line for line in lines if 'PROOF-2' in line], lines
        _renumber(checkout, '--yes')
        text = _read(checkout, SPEC).decode('utf-8')
        assert '- PROOF-2 (RULE-2): Main proof\n' in text
        assert '- PROOF-3 (RULE-3): Branch proof\n' in text

    # purlin: renumber PROOF-12
    def test_a_run_with_yes_makes_the_edits_and_commits_nothing(self, tmp_path):
        root = _merged_twice(tmp_path)
        head = _sha(root)
        code, lines = _renumber(root, '--yes')
        assert code == 0
        assert lines[-1] == ('Renumbered in login: 1 spec line and 1 test '
                             'comment. Nothing is committed.'), lines
        assert _sha(root) == head
        status = _git(['status', '--porcelain'], root).stdout.splitlines()
        assert sorted(status) == [' M specs/auth/login.md',
                                  ' M tests/test_b.py'], status


class TestAsking:

    # purlin: renumber PROOF-15
    def test_a_run_with_nothing_to_answer_from_changes_nothing(self, tmp_path):
        root = _merged_twice(tmp_path)
        before = _files(root)
        code, lines = _renumber(root)
        assert code == 1
        assert lines[0] == 'login: PROOF-4 at line 13 becomes PROOF-5: "B".', \
            lines
        assert lines[-2:] == ['Do it? [y/N] ', 'Nothing is changed.'], lines
        # The whole plan, each of its four lines once and in its place, then
        # the question and the ending: nothing else is printed.
        assert lines == [
            'login: PROOF-4 at line 13 becomes PROOF-5: "B".',
            'tests/test_b.py:1 names login PROOF-4 and moves to PROOF-5.',
            'login: > Highest-Proof: 4 becomes 5.',
            'origin/qa/age-proofs names login PROOF-4 at tests/test_qa.py:1, '
            'which this checkout does not change. If it means the line that '
            'moves, move it to PROOF-5 on that branch.',
            'Do it? [y/N] ', 'Nothing is changed.'], lines
        assert _files(root) == before

    # purlin: renumber PROOF-16
    def test_a_run_answered_y_renumbers(self, tmp_path):
        root = _merged_twice(tmp_path)
        code, lines = _renumber(root, answer='y\n')
        assert code == 0
        assert lines[-1] == ('Renumbered in login: 1 spec line and 1 test '
                             'comment. Nothing is committed.'), lines
        assert b'- PROOF-5 (RULE-1): B\n' in _read(root, SPEC)


class TestConflicts:

    # purlin: renumber PROOF-17
    def test_a_conflict_of_two_added_rules_keeps_both(self, tmp_path):
        root = _collided(tmp_path)
        assert _read(root, SPEC).decode('utf-8').splitlines()[19] == \
            '<<<<<<< HEAD'
        _code, lines = _renumber(root, '--dry-run')
        assert ('login: the conflict at line 20 keeps both sides: 1 line from '
                'HEAD and 1 from qa/login.') in lines, lines
        code, lines = _renumber(root, '--yes')
        assert code == 0, lines
        text = _read(root, SPEC).decode('utf-8')
        assert _conflict_lines(root) == []
        assert '- RULE-9: A\n' in text and '- RULE-10: B\n' in text, text

    # purlin: renumber PROOF-18
    def test_a_conflict_of_two_highest_lines_takes_the_higher(self, tmp_path):
        root = _collided(tmp_path)
        before = _read(root, SPEC).decode('utf-8').splitlines()
        assert before[5:10] == ['<<<<<<< HEAD', '> Highest-Proof: 9', '=======',
                                '> Highest-Proof: 10', '>>>>>>> qa/login']
        _code, lines = _renumber(root, '--dry-run')
        assert ('login: the conflict at line 6 takes > Highest-Proof: 10, the '
                'higher of 9 and 10.') in lines, lines
        # The conflict took 10 and not 9: the renumbering the same plan
        # holds raises the line from 10, and from no other number.
        assert [line for line in lines if '> Highest-Proof:' in line] == [
            'login: the conflict at line 6 takes > Highest-Proof: 10, the '
            'higher of 9 and 10.',
            'login: > Highest-Proof: 10 becomes 11.'], lines
        _code, lines = _renumber(root, '--yes')
        assert [line for line in lines if '> Highest-Proof:' in line] == [
            'login: the conflict at line 6 takes > Highest-Proof: 10, the '
            'higher of 9 and 10.',
            'login: > Highest-Proof: 10 becomes 11.'], lines
        after = _read(root, SPEC).decode('utf-8').splitlines()
        assert [line for line in after
                if line.startswith('> Highest-Proof:')] == [
            '> Highest-Proof: 11'], after
        # The one line left, at the place the conflict opened, line 6.
        assert [(number, line) for number, line in enumerate(after, 1)
                if line.startswith('> Highest-Proof:')] == [
            (6, '> Highest-Proof: 11')], after

    # purlin: renumber PROOF-19
    def test_one_conflict_resolved_and_nothing_renumbered(self, tmp_path):
        root = _stopped(
            tmp_path, _login(EIGHT_RULES, EIGHT_PROOFS, None),
            _login(EIGHT_RULES, EIGHT_PROOFS + ['PROOF-9 (RULE-1): Main'],
                   None),
            _login(EIGHT_RULES, EIGHT_PROOFS + ['PROOF-10 (RULE-2): Branch'],
                   None))
        code, lines = _renumber(root, '--yes')
        assert code == 0
        assert lines[-1] == ('Resolved 1 conflict in login. Nothing is '
                             'committed.'), lines
        text = _read(root, SPEC).decode('utf-8')
        assert '- PROOF-9 (RULE-1): Main\n' in text
        assert '- PROOF-10 (RULE-2): Branch\n' in text
        assert _conflict_lines(root) == []
        assert _git(['status', '--porcelain'], root).stdout.splitlines() == [
            'UU specs/auth/login.md']

    # purlin: renumber PROOF-105
    @pytest.mark.parametrize('ours, theirs, said', [
        ((EIGHT_RULES, EIGHT_PROOFS + ['PROOF-9 (RULE-1): Main'], (8, 9)),
         (EIGHT_RULES, EIGHT_PROOFS + ['PROOF-10 (RULE-2): Branch'], (8, 10)),
         'No need to ask: both sides are kept and no number moves.'),
        ((EIGHT_RULES + ['RULE-9: A'], EIGHT_PROOFS, (9, 8)),
         (EIGHT_RULES + ['RULE-9: B'], EIGHT_PROOFS, (9, 8)),
         'Ask first: a number or a test comment moves.'),
        ((EIGHT_RULES[:1] + ['RULE-2: A2'] + EIGHT_RULES[2:], EIGHT_PROOFS),
         (EIGHT_RULES[:1] + ['RULE-2: B2'] + EIGHT_RULES[2:], EIGHT_PROOFS),
         'Ask first: a conflict is left.'),
        ((EIGHT_RULES[:1] + ['RULE-2: A2'] + EIGHT_RULES[2:],
          EIGHT_PROOFS + ['PROOF-9 (RULE-1): Main'], (8, 9)),
         (EIGHT_RULES[:1] + ['RULE-2: B2'] + EIGHT_RULES[2:],
          EIGHT_PROOFS + ['PROOF-10 (RULE-2): Branch'], (8, 10)),
         'Ask first: a conflict is left.')])
    def test_a_dry_run_says_whether_anything_is_decided(
            self, tmp_path, ours, theirs, said):
        root = _stopped(tmp_path, _login(EIGHT_RULES, EIGHT_PROOFS),
                        _login(*ours), _login(*theirs))
        code, lines = _renumber(root, '--dry-run')
        assert lines[-2] == said, lines
        assert [line for line in lines
                if line.startswith(('No need', 'Ask first'))] == [said]

    # purlin: renumber PROOF-106
    @pytest.mark.parametrize('how', ['moved by an earlier merge',
                                     'reworded and not read since'])
    def test_resolving_a_conflict_moves_no_comment_whose_number_stays(
            self, tmp_path, how):
        # Two tests written for PROOF-9 and PROOF-10. Either a merge then
        # moved both proofs and both comments up one, leaving the tests
        # below the comments as they were, or PROOF-10 alone was reworded and
        # its words went to PROOF-11.
        two = ('# purlin: login %s\ndef test_grows():\n    pass\n\n\n'
               '# purlin: login %s\ndef test_refuses():\n    pass\n')
        tests = 'tests/test_map.py'
        moved = how.startswith('moved')
        proofs = EIGHT_PROOFS + (
            ['PROOF-9 (RULE-1): Main', 'PROOF-10 (RULE-1): Grows',
             'PROOF-11 (RULE-1): Refuses'] if moved else
            ['PROOF-9 (RULE-1): Grows', 'PROOF-10 (RULE-1): Shrinks',
             'PROOF-11 (RULE-1): Refuses'])
        root = _repo(str(tmp_path / 'proj'), {
            SPEC: _login(EIGHT_RULES, EIGHT_PROOFS + [
                'PROOF-9 (RULE-1): Grows', 'PROOF-10 (RULE-1): Refuses'],
                (8, 10)),
            tests: two % ('PROOF-9', 'PROOF-10')})
        _commit(root, {SPEC: _login(EIGHT_RULES, proofs, (8, 11)),
                       tests: two % (('PROOF-10', 'PROOF-11') if moved else
                                     ('PROOF-9', 'PROOF-10'))})
        _git(['checkout', '-q', '-b', 'qa/login'], root)
        _commit(root, {SPEC: _login(EIGHT_RULES, proofs + [
            'PROOF-13 (RULE-2): Branch'], (8, 13))})
        _git(['checkout', '-q', 'main'], root)
        _commit(root, {SPEC: _login(EIGHT_RULES, proofs + [
            'PROOF-12 (RULE-2): Main too'], (8, 12))})
        assert _git(['merge', 'qa/login'], root, check=False).returncode
        before = _read(root, tests)
        _code, lines = _renumber(root, '--dry-run')
        assert lines[-2] == ('No need to ask: both sides are kept and no '
                             'number moves.'), lines
        code, lines = _renumber(root, '--yes')
        assert code == 0 and not [line for line in lines if tests in line], \
            lines
        assert _read(root, tests) == before
        # Once the merge is committed, a comment that names the proof its
        # test shows is not taken for one left behind.
        _git(['commit', '-qam', 'merge: qa/login'], root)
        _code, lines = _renumber(root, '--dry-run')
        assert lines[0] == (
            'login: nothing to renumber.' if moved else
            'tests/test_map.py:6 names login PROOF-10 and moves to PROOF-11, '
            'where its old wording is now.'), lines

    # purlin: renumber PROOF-20
    def test_a_line_both_sides_changed_is_left(self, tmp_path):
        rules = ['RULE-1: Rule 1', 'RULE-2: Rule 2']
        proofs = ['PROOF-1 (RULE-1): Proof 1', 'PROOF-2 (RULE-2): Proof 2']
        root = _stopped(
            tmp_path, _login(rules, proofs, (2, 2), wrap=7),
            _login([rules[0], 'RULE-2: A2'], proofs, (2, 2), wrap=7),
            _login([rules[0], 'RULE-2: B2'], proofs, (2, 2), wrap=7))
        before = _read(root, SPEC)
        assert before.decode('utf-8').splitlines()[17:22] == [
            '<<<<<<< HEAD', '- RULE-2: A2', '=======', '- RULE-2: B2',
            '>>>>>>> qa/login']
        _code, lines = _renumber(root, '--dry-run')
        assert ('login: the conflict at line 18 is left: both sides changed '
                'RULE-2. Resolve it by hand, then run purlin:spec login '
                'again.') in lines, lines
        code, _lines = _renumber(root, '--yes')
        assert code == 1
        assert _read(root, SPEC).decode('utf-8').splitlines()[17:22] == \
            before.decode('utf-8').splitlines()[17:22]

    # purlin: renumber PROOF-21
    def test_a_conflict_holding_another_kind_of_line_is_left(self, tmp_path):
        root = _stopped(
            tmp_path, _login(EIGHT_RULES, EIGHT_PROOFS),
            _login(EIGHT_RULES, EIGHT_PROOFS,
                   about='> Description: Signing in, for product.'),
            _login(EIGHT_RULES, EIGHT_PROOFS,
                   about='> Description: Signing in, for QA.'))
        assert _read(root, SPEC).decode('utf-8').splitlines()[2] == \
            '<<<<<<< HEAD'
        _code, lines = _renumber(root, '--dry-run')
        assert ('login: the conflict at line 3 is left: it holds a line that '
                'is not a rule, a proof or a > Highest- line. Resolve it by '
                'hand, then run purlin:spec login again.') in lines, lines


# ---------------------------------------------------------------------------
# Every spec, and the numbers another branch took
# ---------------------------------------------------------------------------

def _run(root, *args, answer=''):
    """`(exit code, the lines printed)` for a run naming no spec."""
    result = subprocess.run(
        [sys.executable, SCRIPT, '--project-root', root] + list(args),
        capture_output=True, text=True, input=answer)
    return result.returncode, result.stdout.splitlines()


def _lines_of(root, path=SPEC):
    return _read(root, path).decode('utf-8').splitlines()


SIGNUP = 'specs/auth/signup.md'


def _doubled_two(tmp_path):
    """A checkout with no remote whose `login` writes `PROOF-2` twice and
    whose `signup` writes `RULE-2` twice."""
    login = _spec([RULE], [ONE, 'PROOF-2 (RULE-1): A', 'PROOF-2 (RULE-1): B'],
                  1, 2)
    signup = _spec(['RULE-1: Opens', 'RULE-2: A', 'RULE-2: B'],
                   ['PROOF-1 (RULE-1): One'], 2, 1).replace(
        '# Feature: login', '# Feature: signup')
    return _repo(str(tmp_path / 'repo'), {SPEC: login, SIGNUP: signup})


class TestEverySpec:

    # purlin: renumber PROOF-22
    def test_all_renumbers_every_spec_in_one_run(self, tmp_path):
        root = _doubled_two(tmp_path)
        code, lines = _run(root, '--all', '--yes')
        assert code == 0, lines
        assert lines[-1] == ('Renumbered in 2 specs: 2 spec lines and 0 test '
                             'comments. Nothing is committed.'), lines
        assert '- PROOF-3 (RULE-1): B' in _lines_of(root)
        assert '- RULE-3: B' in _lines_of(root, SIGNUP)

    # purlin: renumber PROOF-23
    def test_all_dry_run_plans_both_and_changes_nothing(self, tmp_path):
        root = _doubled_two(tmp_path)
        before = _files(root)
        code, lines = _run(root, '--all', '--dry-run')
        assert code == 0
        assert any(line.startswith('login: PROOF-2 at line') for line in lines)
        assert any(line.startswith('signup: RULE-2 at line') for line in lines)
        assert lines.count(DRY_RUN) == 1 and lines[-1] == DRY_RUN, lines
        assert _files(root) == before


def _branches(tmp_path, on_main, on_feature, base=None, main_marker=None,
              feature_marker=True):
    """A repository whose `feature` branch, checked out, and `main` each
    changed `login` from `base`; `feature` commits `tests/test_b.py` marking
    `login RULE-9` where `feature_marker`, and `main` commits
    `tests/test_a.py` marking it where `main_marker`."""
    base = base or _spec(EIGHT_RULES, EIGHT_PROOFS, 8, 8)
    root = _repo(str(tmp_path / 'repo'), {SPEC: base})
    _git(['checkout', '-q', '-b', 'feature'], root)
    files = {SPEC: on_feature}
    if feature_marker:
        files['tests/test_b.py'] = _marker('RULE-9')
    _commit(root, files)
    _git(['checkout', '-q', 'main'], root)
    files = {SPEC: on_main}
    if main_marker:
        files['tests/test_a.py'] = _marker('RULE-9')
    _commit(root, files)
    _git(['checkout', '-q', 'feature'], root)
    return root


class TestAgainst:

    # purlin: renumber PROOF-24
    def test_after_merging_main_the_branchs_line_moves(self, tmp_path):
        root = _branches(
            tmp_path,
            _spec(EIGHT_RULES + ['RULE-9: A'], EIGHT_PROOFS, 9, 8),
            _spec(EIGHT_RULES + ['RULE-9: B'], EIGHT_PROOFS, 9, 8),
            main_marker=True)
        stopped = _git(['merge', '--no-edit', 'main'], root, check=False)
        assert stopped.returncode != 0 and 'CONFLICT' in stopped.stdout
        code, lines = _run(root, '--all', '--against', 'main', '--yes')
        assert code == 0, lines
        spec = _lines_of(root)
        assert '- RULE-10: B' in spec and '- RULE-9: A' in spec, spec
        assert spec.index('- RULE-10: B') < spec.index('- RULE-9: A')

    # purlin: renumber PROOF-25
    def test_the_branchs_marker_moves_and_mains_stays(self, tmp_path):
        root = _branches(
            tmp_path,
            _spec(EIGHT_RULES + ['RULE-9: A'], EIGHT_PROOFS, 9, 8),
            _spec(EIGHT_RULES + ['RULE-9: B'], EIGHT_PROOFS, 9, 8),
            main_marker=True)
        _git(['merge', '--no-edit', 'main'], root, check=False)
        _run(root, '--all', '--against', 'main', '--yes')
        assert _lines_of(root, 'tests/test_b.py')[0] == '# purlin: login RULE-10'
        assert _lines_of(root, 'tests/test_a.py')[0] == '# purlin: login RULE-9'

    # purlin: renumber PROOF-26
    def test_a_moved_line_goes_above_the_highest_either_side_held(
            self, tmp_path):
        root = _branches(
            tmp_path,
            _spec(EIGHT_RULES + ['RULE-9: A'], EIGHT_PROOFS, 12, 8),
            _spec(EIGHT_RULES + ['RULE-9: B'], EIGHT_PROOFS, 9, 8))
        code, lines = _run(root, '--all', '--against', 'main', '--yes')
        assert code == 0, lines
        spec = _lines_of(root)
        assert '- RULE-13: B' in spec and '> Highest-Rule: 13' in spec, spec

    # purlin: renumber PROOF-27
    def test_a_number_main_retired_moves(self, tmp_path):
        root = _branches(
            tmp_path, _spec(EIGHT_RULES + ['RULE-9: A'], EIGHT_PROOFS, 9, 8),
            _spec(EIGHT_RULES + ['RULE-9: B'], EIGHT_PROOFS, 9, 8))
        _git(['checkout', '-q', 'main'], root)
        _commit(root, {SPEC: _spec(EIGHT_RULES, EIGHT_PROOFS, 9, 8)})
        _git(['checkout', '-q', 'feature'], root)
        code, lines = _run(root, '--all', '--against', 'main', '--yes')
        assert code == 0, lines
        assert '- RULE-10: B' in _lines_of(root), lines

    # purlin: renumber PROOF-28
    def test_a_left_conflict_exits_1_and_nothing_to_do_exits_0(
            self, tmp_path):
        rules = ['RULE-1: Rule 1', 'RULE-2: Rule 2']
        proofs = ['PROOF-1 (RULE-1): Proof 1', 'PROOF-2 (RULE-2): Proof 2']
        root = _stopped(
            tmp_path, _login(rules, proofs, (2, 2)),
            _login([rules[0], 'RULE-2: A2'], proofs, (2, 2)),
            _login([rules[0], 'RULE-2: B2'], proofs, (2, 2)))
        code, _lines = _renumber(root, '--yes')
        assert code == 1
        clean = _repo(str(tmp_path / 'clean'),
                      {SPEC: _spec([RULE], [ONE], 1, 1)})
        code, lines = _renumber(clean, '--yes')
        assert (code, lines) == (0, ['login: nothing to renumber.'])

    # purlin: renumber PROOF-29
    def test_a_ref_this_clone_lacks_is_said_so(self, tmp_path):
        root = _repo(str(tmp_path / 'repo'),
                     {SPEC: _spec([RULE], [ONE], 1, 1)})
        before = _files(root)
        code, lines = _run(root, '--all', '--against', 'origin/nope', '--yes')
        assert (code, lines) == (1, ['origin/nope: not found. Run git fetch.'])
        assert _files(root) == before

    # purlin: renumber PROOF-30
    def test_the_branchs_own_clash_moves_without_a_question(self, tmp_path):
        root = _branches(
            tmp_path,
            _spec(EIGHT_RULES + ['RULE-9: A'], EIGHT_PROOFS, 9, 8),
            _spec(EIGHT_RULES + ['RULE-9: B'], EIGHT_PROOFS, 9, 8))
        code, lines = _run(root, '--all', '--against', 'main', '--yes')
        assert code == 0, lines
        assert 'Do it? [y/N] ' not in lines
        assert lines[0] == ('login: RULE-9 at line 14 becomes RULE-10: "B". '
                            'main holds RULE-9 with other text.'), lines
        assert lines[-1] == ('Renumbered in 1 spec: 1 spec line and 1 test '
                             'comment. Nothing is committed.'), lines

    # purlin: renumber PROOF-31
    def test_a_line_both_sides_reworded_is_left_and_exits_1(self, tmp_path):
        rules = ['RULE-1: Rule 1', 'RULE-2: Rule 2']
        proofs = ['PROOF-1 (RULE-1): Proof 1', 'PROOF-2 (RULE-2): Proof 2']
        root = _branches(
            tmp_path, _spec([rules[0], 'RULE-2: A2'], proofs, 2, 2),
            _spec([rules[0], 'RULE-2: B2'], proofs, 2, 2),
            base=_spec(rules, proofs, 2, 2), feature_marker=False)
        _git(['merge', '--no-edit', 'main'], root, check=False)
        code, lines = _run(root, '--all', '--against', 'main', '--yes')
        assert code == 1, lines
        assert any('is left: both sides changed RULE-2' in line
                   for line in lines), lines


    # purlin: renumber PROOF-34
    def test_no_ref_named_compares_with_origin_main(self, tmp_path):
        host = _repo(str(tmp_path / 'host'),
                     {SPEC: _spec(EIGHT_RULES, EIGHT_PROOFS, 8, 8)})
        checkout = _clone(host, str(tmp_path / 'checkout'))
        _git(['checkout', '-q', '-b', 'feature'], checkout)
        _commit(checkout, {SPEC: _spec(EIGHT_RULES + ['RULE-9: B'],
                                       EIGHT_PROOFS, 9, 8)})
        _commit(host, {SPEC: _spec(EIGHT_RULES + ['RULE-9: A'],
                                   EIGHT_PROOFS, 9, 8)})
        _git(['fetch', '-q'], checkout)
        code, lines = _run(checkout, '--all', '--against', '--yes')
        assert code == 0, lines
        assert lines[0] == ('login: RULE-9 at line 14 becomes RULE-10: "B". '
                            'origin/main holds RULE-9 with other text.'), lines
        assert '- RULE-10: B' in _lines_of(checkout)

    # purlin: renumber PROOF-97
    def test_two_worktrees_with_no_remote_compare_with_main(self, tmp_path):
        one, two = _two_worktrees(tmp_path)
        _commit(one, {SPEC: A_9})
        _commit(two, {SPEC: B_9})
        _git(['merge', '-q', 'one'], str(tmp_path / 'main'))
        code, lines = _run(two, '--all', '--against', '--yes')
        assert code == 0, lines
        assert lines[0] == ('login: RULE-9 at line 14 becomes RULE-10: "B". '
                            'main holds RULE-9 with other text.'), lines
        assert '- RULE-10: B' in _lines_of(two)

    # purlin: renumber PROOF-35
    def test_no_ref_named_and_no_remote_prints_nothing(self, tmp_path):
        root = _repo(str(tmp_path / 'repo'),
                     {SPEC: _spec([RULE], [ONE], 1, 1)})
        before = _files(root)
        assert _run(root, '--all', '--against', '--yes') == (0, [])
        assert _files(root) == before

    # purlin: renumber PROOF-36
    def test_no_ref_named_and_no_yes_says_why_nothing_is_done(self, tmp_path):
        root = _doubled_two(tmp_path)
        before = _files(root)
        assert _renumber(root, '--against') == (0, [NO_BRANCH])
        assert _files(root) == before


def _status(root):
    return _git(['status', '--porcelain', '--ignored'], root).stdout


def _next(root, *args):
    """What `--next` prints, which is one line and exits 0."""
    code, lines = _renumber(root, '--next', *args)
    assert code == 0 and len(lines) == 1, (code, lines)
    return lines[0]


def _gives(rule, proof):
    return ('login: the next rule is RULE-%d and the next proof is PROOF-%d.'
            % (rule, proof))


EIGHT_SPEC = _spec(EIGHT_RULES, EIGHT_PROOFS, 8, 8)


def _two_worktrees(tmp_path, files=None, names=('one', 'two')):
    """Two worktrees of one clone, on the branches `one` and `two`, or one
    for each of `names`, each holding `login` with `RULE-8` and `PROOF-8` as
    its highest."""
    main = _repo(str(tmp_path / 'main'), dict(files or {}, **{SPEC: EIGHT_SPEC}))
    found = []
    for name in names:
        found.append(str(tmp_path / name))
        _git(['worktree', 'add', '-q', '-b', name, found[-1]], main)
    return found


def _claims_file(root):
    common = _git(['rev-parse', '--git-common-dir'], root).stdout.strip()
    return os.path.join(root, common, 'purlin', 'numbers.json')


def _aged(root, seconds):
    """Every claim of the clone, given `seconds` earlier than it was."""
    path = _claims_file(root)
    with open(path, encoding='utf-8') as handle:
        claims = json.load(handle)
    assert sorted(claims[SPEC]) == ['PROOF-9', 'RULE-9'], claims
    for claim in claims[SPEC].values():
        claim['at'] -= seconds
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(claims, handle)


HOUR = 60 * 60
DAYS_14 = 14 * 24 * HOUR


class TestNext:

    # purlin: renumber PROOF-32
    def test_next_reads_every_fetched_branch(self, tmp_path):
        host = _repo(str(tmp_path / 'host'),
                     {SPEC: _spec(EIGHT_RULES, EIGHT_PROOFS, 8, 8)})
        checkout = _clone(host, str(tmp_path / 'checkout'))
        _git(['checkout', '-q', '-b', 'feature'], host)
        _commit(host, {SPEC: _spec(
            EIGHT_RULES + ['RULE-9: B'],
            EIGHT_PROOFS + ['PROOF-14 (RULE-9): B'], 9, 14)})
        _git(['fetch', '-q'], checkout)
        before = _files(checkout)
        code, lines = _renumber(checkout, '--next')
        assert (code, lines) == (0, [
            'login: the next rule is RULE-10 and the next proof is PROOF-15.'])
        # No file of the checkout changes, and git lists none.
        assert _files(checkout) == before
        assert _status(checkout) == ''

    # purlin: renumber PROOF-33
    def test_next_with_no_other_branch_reads_the_spec_alone(self, tmp_path):
        root = _repo(str(tmp_path / 'repo'),
                     {SPEC: _spec(EIGHT_RULES, EIGHT_PROOFS, 8, 8)})
        assert _renumber(root, '--next') == (0, [
            'login: the next rule is RULE-9 and the next proof is PROOF-9.'])


class TestNextCounts:

    # purlin: renumber PROOF-37
    def test_next_gives_as_many_as_asked(self, tmp_path):
        root = _repo(str(tmp_path / 'repo'), {SPEC: EIGHT_SPEC})
        assert _next(root, '--rules', '3', '--proofs', '5') == (
            'login: the next rules are RULE-9 to RULE-11 and the next proofs '
            'are PROOF-9 to PROOF-13.')

    # purlin: renumber PROOF-38
    def test_next_leaves_out_a_kind_counted_0(self, tmp_path):
        root = _repo(str(tmp_path / 'repo'), {SPEC: EIGHT_SPEC})
        assert _next(root, '--rules', '0', '--proofs', '2') == (
            'login: the next proofs are PROOF-9 to PROOF-10.')
        assert 'the next rule is RULE-9 ' in _next(root)

    # purlin: renumber PROOF-39
    def test_a_count_next_cannot_give_is_refused(self, tmp_path):
        root = _repo(str(tmp_path / 'repo'), {SPEC: EIGHT_SPEC})
        for args in (['--rules', '2'],
                     ['--next', '--rules', '0', '--proofs', '0'],
                     ['--next', '--rules', '-1']):
            assert _renumber(root, *args) == (2, []), args
        assert _next(root) == _gives(9, 9)


def _at_the_same_moment(tmp_path):
    """8 runs of `--next --rules 2 --proofs 3`, one in each of 8 worktrees of
    one clone, each a process of its own that waits for one file and then
    asks: `(rule numbers, proof numbers)`, each sorted."""
    go = str(tmp_path / 'go')
    wait = ('import os, runpy, sys, time\n'
            'print("ready", flush=True)\n'
            'while not os.path.exists(%r):\n'
            '    time.sleep(0.001)\n'
            'sys.argv = sys.argv[1:]\n'
            'runpy.run_path(sys.argv[0], run_name="__main__")\n' % go)
    started = [subprocess.Popen(
        [sys.executable, '-c', wait, SCRIPT, 'login', '--project-root', root,
         '--next', '--rules', '2', '--proofs', '3'],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for root in _two_worktrees(
            tmp_path, names=['w%d' % n for n in range(8)])]
    for process in started:
        assert process.stdout.readline() == 'ready\n'
    with open(go, 'w', encoding='utf-8'):
        pass
    rules, proofs = [], []
    for process in started:
        out, err = process.communicate(timeout=120)
        assert (process.returncode, err) == (0, ''), err
        given = re.fullmatch(
            r'login: the next rules are RULE-(\d+) to RULE-(\d+) and the next '
            r'proofs are PROOF-(\d+) to PROOF-(\d+)\.\n', out)
        assert given, out
        first, last, first_proof, last_proof = map(int, given.groups())
        rules += range(first, last + 1)
        proofs += range(first_proof, last_proof + 1)
    return sorted(rules), sorted(proofs)


class TestClaims:

    # purlin: renumber PROOF-40
    def test_a_second_worktree_gets_the_numbers_above(self, tmp_path):
        one, two = _two_worktrees(tmp_path)
        assert _next(one) == _gives(9, 9)
        assert _next(two) == _gives(10, 10)

    # purlin: renumber PROOF-41
    def test_8_worktrees_at_the_same_moment_share_no_number(self, tmp_path):
        rules, proofs = _at_the_same_moment(tmp_path)
        assert rules == list(range(9, 25))
        assert proofs == list(range(9, 33))

    # purlin: renumber PROOF-42
    @pytest.mark.skipif(os.name != 'nt', reason='the lock Windows gives')
    def test_8_worktrees_at_the_same_moment_on_windows(self, tmp_path):
        rules, proofs = _at_the_same_moment(tmp_path)
        assert rules == list(range(9, 25))
        assert proofs == list(range(9, 33))

    # purlin: renumber PROOF-43
    def test_a_claim_ends_once_a_branch_holds_the_number(self, tmp_path):
        one, two = _two_worktrees(tmp_path)
        assert _next(one) == _gives(9, 9)
        _commit(one, {SPEC: _spec(EIGHT_RULES + ['RULE-9: B'], EIGHT_PROOFS,
                                  9, 8)})
        assert _next(two, '--rules', '0') == 'login: the next proof is PROOF-10.'
        _git(['checkout', '-q', '--detach', 'main'], one)
        _git(['branch', '-q', '-D', 'one'], one)
        # The branch is gone and the claim ended while it stood.
        assert _next(two) == _gives(9, 10)

    # purlin: renumber PROOF-44
    def test_a_number_only_a_working_tree_holds_stays_claimed(self, tmp_path):
        one, two = _two_worktrees(tmp_path)
        assert _next(one) == _gives(9, 9)
        _write(one, SPEC, _spec(EIGHT_RULES + ['RULE-9: B'], EIGHT_PROOFS,
                                9, 8))
        assert _next(one, '--rules', '0') == 'login: the next proof is PROOF-9.'
        assert _next(two) == _gives(10, 10)

    # purlin: renumber PROOF-45
    def test_a_claim_under_14_days_old_counts(self, tmp_path):
        one, two = _two_worktrees(tmp_path)
        assert _next(one) == _gives(9, 9)
        _aged(one, DAYS_14 - HOUR)
        assert _next(two) == _gives(10, 10)

    # purlin: renumber PROOF-46
    def test_a_claim_over_14_days_old_has_ended(self, tmp_path):
        one, two = _two_worktrees(tmp_path)
        assert _next(one) == _gives(9, 9)
        _aged(one, DAYS_14 + HOUR)
        assert _next(two) == _gives(9, 9)

    # purlin: renumber PROOF-47
    def test_git_lists_nothing_new_in_any_worktree(self, tmp_path):
        roots = _two_worktrees(tmp_path, {'.gitignore': 'build/\n'})
        for root in roots:
            _write(root, 'build/out.txt', 'made here')
        before = [_status(root) for root in roots]
        assert before == ['!! build/\n'] * 2
        assert _next(roots[0]) == _gives(9, 9)
        assert [_status(root) for root in roots] == before

    # purlin: renumber PROOF-48
    def test_claims_that_cannot_be_read_are_written_again(self, tmp_path):
        one, two = _two_worktrees(tmp_path)
        assert _next(one, '--rules', '4') != _gives(9, 9)
        with open(_claims_file(one), 'w', encoding='utf-8') as handle:
            handle.write('{"specs')
        assert _next(one) == _gives(9, 9)
        assert _next(two) == _gives(10, 10)

    # purlin: renumber PROOF-49
    def test_next_outside_a_git_repository(self, tmp_path):
        root = str(tmp_path / 'plain')
        _write(root, '.purlin/config.json', json.dumps({'tests': TESTS}))
        _write(root, SPEC, EIGHT_SPEC)
        before = _files(root)
        assert _next(root) == _gives(9, 9)
        assert _next(root) == _gives(9, 9)
        assert _files(root) == before

    # purlin: renumber PROOF-50
    def test_next_where_the_claims_cannot_be_kept(self, tmp_path):
        root = _repo(str(tmp_path / 'repo'), {SPEC: EIGHT_SPEC})
        with open(os.path.join(root, '.git', 'purlin'), 'w',
                  encoding='utf-8') as handle:
            handle.write('in the way')
        done = subprocess.run(
            [sys.executable, SCRIPT, 'login', '--next', '--project-root', root],
            capture_output=True, text=True)
        assert (done.returncode, done.stdout, done.stderr) == (
            0, _gives(9, 9) + '\n', '')

    # purlin: renumber PROOF-51
    def test_two_projects_specs_of_one_name_have_claims_of_their_own(
            self, tmp_path):
        one, two = _two_worktrees(tmp_path, {
            path: text for name in ('a', 'b') for path, text in (
                ('apps/%s/.purlin/config.json' % name,
                 json.dumps({'tests': TESTS, 'name': name})),
                ('apps/%s/%s' % (name, SPEC), EIGHT_SPEC))})
        assert _next(os.path.join(one, 'apps', 'a')) == _gives(9, 9)
        assert _next(os.path.join(two, 'apps', 'b')) == _gives(9, 9)
        assert _next(os.path.join(two, 'apps', 'a')) == _gives(10, 10)


GUIDE = 'docs/guide.md'
CITED = ('%s:%d names %s, which is not changed. If it means the line that '
         'moves, change it to %s.')


def _cites(root):
    """The dry run's lines naming a line that cites a moved number."""
    code, lines = _renumber(root, '--dry-run')
    assert code == 0, lines
    return [line for line in lines if 'which is not changed.' in line
            or 'more line' in line]


class TestCited:

    # purlin: renumber PROOF-52
    def test_a_guide_citing_the_moved_number_is_named(self, tmp_path):
        root = _merged_twice(tmp_path)
        _commit(root, {GUIDE: '# Guide\n\nSee login PROOF-4.\n'})
        before = _read(root, GUIDE)
        named = CITED % (GUIDE, 3, 'login PROOF-4', 'PROOF-5')
        assert named == (
            'docs/guide.md:3 names login PROOF-4, which is not changed. If it '
            'means the line that moves, change it to PROOF-5.')
        assert _cites(root) == [named]
        _code, lines = _renumber(root, '--yes')
        assert named in lines, lines
        assert _read(root, GUIDE) == before

    # purlin: renumber PROOF-53
    def test_another_name_or_number_is_not_named(self, tmp_path):
        root = _merged_twice(tmp_path)
        _commit(root, {GUIDE: 'See login PROOF-40.\nSee my-login PROOF-4.\n'
                              'See signup PROOF-4.\nSee PROOF-4.\n'})
        assert _cites(root) == []

    # purlin: renumber PROOF-54
    def test_another_specs_proof_citing_it_is_named(self, tmp_path):
        root = _merged_twice(tmp_path)
        _commit(root, {SIGNUP: _spec(
            [RULE], ['PROOF-1 (RULE-1): Opens as login PROOF-4 says'], 1,
            1).replace('# Feature: login', '# Feature: signup')})
        assert _lines_of(root, SIGNUP)[11].endswith('login PROOF-4 says')
        assert _cites(root) == [CITED % (SIGNUP, 12, 'login PROOF-4',
                                         'PROOF-5')]

    # purlin: renumber PROOF-55
    def test_a_test_comment_the_plan_has_read_is_not_named(self, tmp_path):
        root = _merged_twice(tmp_path)
        assert [_lines_of(root, path)[0] for path
                in ('tests/test_a.py', 'tests/test_b.py')] == [
            '# purlin: login PROOF-4'] * 2
        _code, lines = _renumber(root, '--dry-run')
        assert not [line for line in lines
                    if line.endswith('change it to PROOF-5.')], lines

    # purlin: renumber PROOF-56
    def test_a_project_below_with_a_login_of_its_own_means_that_one(
            self, tmp_path):
        root = _merged_twice(tmp_path)
        files = {'apps/%s/%s' % (name, path): text for name in ('a', 'b')
                 for path, text in (
                     ('.purlin/config.json', json.dumps({'tests': TESTS})),
                     (GUIDE, 'See login PROOF-4.\n'))}
        files['apps/a/' + SPEC] = _spec([RULE], [ONE, 'PROOF-4 (RULE-1): C'],
                                        1, 4)
        _commit(root, files)
        assert _cites(root) == [CITED % ('apps/b/' + GUIDE, 1,
                                         'login PROOF-4', 'PROOF-5')]

    # purlin: renumber PROOF-57
    def test_the_words_of_the_moved_rules_own_proof_are_named(self, tmp_path):
        host = _repo(str(tmp_path / 'host'), {SPEC: _spec([RULE], [ONE], 1, 1)})
        checkout = _clone(host, str(tmp_path / 'checkout'))
        main = 'PROOF-2 (RULE-2): As RULE-2 says on main'
        branch = 'PROOF-3 (RULE-2): As RULE-2 says'
        _commit(host, {SPEC: _spec([RULE, 'RULE-2: Main'], [ONE, main], 2, 2)})
        _commit(checkout, {SPEC: _spec([RULE, 'RULE-2: Branch'],
                                       [ONE, branch], 2, 3)})
        _merge(checkout, _spec([RULE, 'RULE-2: Branch', 'RULE-2: Main'],
                               [ONE, main, branch], 2, 3))
        assert _lines_of(checkout)[15] == '- ' + branch
        assert _cites(checkout) == [CITED % (SPEC, 16, 'RULE-2', 'RULE-3')]

    # purlin: renumber PROOF-58
    def test_with_no_remote_the_doubled_rules_proof_is_named(self, tmp_path):
        root = _repo(str(tmp_path / 'repo'), {SIGNUP: _spec(
            ['RULE-1: Opens', 'RULE-2: A', 'RULE-2: B'],
            ['PROOF-2 (RULE-2): Two'], 2, 2).replace(
                '# Feature: login', '# Feature: signup')})
        assert _lines_of(root, SIGNUP)[13] == '- PROOF-2 (RULE-2): Two'
        _code, lines = _run(root, 'signup', '--dry-run')
        assert (CITED % (SIGNUP, 14, 'RULE-2', 'RULE-3')) in lines, lines

    # purlin: renumber PROOF-59
    def test_20_lines_are_all_named(self, tmp_path):
        root = _merged_twice(tmp_path)
        _git(['branch', '-q', '-r', '-D', 'origin/qa/age-proofs'], root)
        _commit(root, {GUIDE: 'See login PROOF-4.\n' * 20})
        assert _cites(root) == [
            CITED % (GUIDE, number, 'login PROOF-4', 'PROOF-5')
            for number in range(1, 21)]

    # purlin: renumber PROOF-60
    def test_past_20_lines_the_rest_are_counted(self, tmp_path):
        root = _merged_twice(tmp_path)
        _git(['branch', '-q', '-r', '-D', 'origin/qa/age-proofs'], root)
        _commit(root, {GUIDE: 'See login PROOF-4.\n' * 23})
        assert _cites(root) == [
            CITED % (GUIDE, number, 'login PROOF-4', 'PROOF-5')
            for number in range(1, 21)] + [
            '3 more lines name a number that moves and are not changed. '
            'Search the project for each number above.']

    # purlin: renumber PROOF-89
    def test_the_comments_of_other_branches_count_among_the_20(
            self, tmp_path):
        root = _branches(tmp_path, A_9, B_9)
        _commit(root, {GUIDE: 'See login RULE-9.\n' * 18})
        _on(root, 'stacked', 'feature', {
            'tests/test_%d.py' % n: _marker('RULE-9') for n in range(5)})
        lines = [line for line in _run(
            root, '--all', '--against', 'main', '--dry-run')[1]
            if 'login RULE-9' in line and 'moves to' not in line
            or 'more line' in line]
        assert lines == [
            CITED % (GUIDE, number, 'login RULE-9', 'RULE-10')
            for number in range(1, 19)] + [
            _elsewhere('stacked', 'tests/test_%d.py' % n) for n in (0, 1)] + [
            '3 more lines name a number that moves and are not changed. '
            'Search the project for each number above.']

    # purlin: renumber PROOF-61
    def test_a_line_that_cites_it_changes_no_exit_code(self, tmp_path):
        root = _merged_twice(tmp_path)
        _commit(root, {GUIDE: '# Guide\n\nSee login PROOF-4.\n'})
        code, lines = _renumber(root, '--yes')
        assert code == 0, lines
        assert lines[-1] == ('Renumbered in login: 1 spec line and 1 test '
                             'comment. Nothing is committed.'), lines


# ---------------------------------------------------------------------------
# The numbers another branch took: its comments, its duplicates and its cost
# ---------------------------------------------------------------------------

def _named(name, text):
    return text.replace('# Feature: login', '# Feature: ' + name)


A_9 = _spec(EIGHT_RULES + ['RULE-9: A'], EIGHT_PROOFS, 9, 8)
B_9 = _spec(EIGHT_RULES + ['RULE-9: B'], EIGHT_PROOFS, 9, 8)


class TestAgainstComments:

    # purlin: renumber PROOF-62
    def test_a_comment_not_committed_moves_with_the_number(self, tmp_path):
        root = _branches(tmp_path, A_9, B_9, feature_marker=False)
        _write(root, 'tests/test_new.py', _marker('RULE-9'))
        code, lines = _run(root, '--all', '--against', 'main', '--yes')
        assert code == 0, lines
        assert ('tests/test_new.py:1 names login RULE-9 and moves to '
                'RULE-10.') in lines, lines
        assert _lines_of(root, 'tests/test_new.py')[0] == \
            '# purlin: login RULE-10'

    # purlin: renumber PROOF-63
    def test_a_comment_whose_proof_was_reworded_since_moves(self, tmp_path):
        def spec(text):
            return _spec(EIGHT_RULES, EIGHT_PROOFS
                         + ['PROOF-9 (RULE-1): ' + text], 8, 9)
        root = _branches(tmp_path, spec('A'), spec('B'), feature_marker=False)
        _commit(root, {'tests/test_b.py': _marker('PROOF-9')})
        _commit(root, {SPEC: spec('B2')})
        code, lines = _run(root, '--all', '--against', 'main', '--yes')
        assert code == 0, lines
        assert '- PROOF-10 (RULE-1): B2' in _lines_of(root), lines
        assert _lines_of(root, 'tests/test_b.py')[0] == \
            '# purlin: login PROOF-10'

    # purlin: renumber PROOF-64
    def test_after_a_committed_merge_the_branchs_comments_move(self, tmp_path):
        root = _branches(tmp_path, A_9, B_9, main_marker=True)
        _git(['merge', '--no-edit', 'main'], root, check=False)
        _commit(root, {SPEC: _spec(EIGHT_RULES + ['RULE-9: A', 'RULE-9: B'],
                                   EIGHT_PROOFS, 9, 8)}, 'merge main')
        _write(root, 'tests/test_new.py', _marker('RULE-9'))
        code, lines = _run(root, '--all', '--against', 'main', '--yes')
        assert code == 0, lines
        assert '- RULE-10: B' in _lines_of(root)
        assert [_lines_of(root, 'tests/test_%s.py' % name)[0]
                for name in ('b', 'new', 'a')] == [
            '# purlin: login RULE-10', '# purlin: login RULE-10',
            '# purlin: login RULE-9']


class TestAgainstOnlyItsOwn:

    # purlin: renumber PROOF-65
    def test_a_number_main_writes_twice_stays(self, tmp_path):
        def signup(*more):
            return _named('signup', _spec(
                ['RULE-1: Opens', 'RULE-2: A', 'RULE-2: B'] + list(more),
                [ONE], 2 + len(more), 1))
        root = _repo(str(tmp_path / 'repo'),
                     {SPEC: EIGHT_SPEC, SIGNUP: signup()})
        _git(['checkout', '-q', '-b', 'feature'], root)
        _commit(root, {SIGNUP: signup('RULE-3: C')})
        before = _files(root)
        assert _run(root, '--all', '--against', 'main', '--yes') == (
            0, ['Nothing to renumber in 2 specs.'])
        assert _files(root) == before

    # purlin: renumber PROOF-66
    def test_the_line_the_merge_base_holds_stays(self, tmp_path):
        rules = EIGHT_RULES[:-1]
        root = _branches(
            tmp_path, _spec(rules + ['RULE-8: X2'], EIGHT_PROOFS, 8, 8),
            _spec(rules + ['RULE-8: Y', 'RULE-8: X'], EIGHT_PROOFS, 8, 8),
            base=_spec(rules + ['RULE-8: X'], EIGHT_PROOFS, 8, 8),
            feature_marker=False)
        code, lines = _run(root, '--all', '--against', 'main', '--yes')
        assert code == 0, lines
        spec = _lines_of(root)
        assert '- RULE-9: Y' in spec and '- RULE-8: X' in spec, spec


def _twelve(tmp_path):
    """A repository of 12 specs, each with a marked test, `main` having
    added `RULE-3` to all 12 since the branch `feature`, checked out."""
    def specs(*more):
        return {'specs/auth/s%d.md' % n: _named('s%d' % n, _spec(
            [RULE] + list(more), [ONE], 3 if more else 1, 1))
            for n in range(12)}
    root = _repo(str(tmp_path / 'repo'), dict(specs(), **{
        'tests/test_s%d.py' % n:
            '# purlin: s%d PROOF-1\ndef test_it():\n    pass\n' % n
        for n in range(12)}))
    _git(['branch', 'feature'], root)
    _commit(root, specs('RULE-3: Main'))
    _git(['checkout', '-q', 'feature'], root)
    return root


def _git_programs(root, *args):
    """`(what the run printed, the git subcommands it started)`."""
    log = root + '.trace'
    done = subprocess.run(
        [sys.executable, SCRIPT, '--project-root', root] + list(args),
        capture_output=True, text=True,
        env=dict(os.environ, GIT_TRACE2_EVENT=log))
    with open(log, encoding='utf-8') as handle:
        events = [json.loads(line) for line in handle]
    return done.stdout.splitlines(), [
        event['name'] for event in events if event['event'] == 'cmd_name']


class TestAgainstReadsLittle:

    # purlin: renumber PROOF-67
    def test_a_branch_that_changed_no_spec_reads_none(self, tmp_path):
        printed, started = _git_programs(
            _twelve(tmp_path), '--all', '--against', 'main', '--yes')
        assert printed == ['Nothing to renumber in 12 specs.']
        assert 'merge-base' in started
        assert not {'blame', 'show'} & set(started), started

    # purlin: renumber PROOF-68
    def test_a_spec_with_no_number_taken_starts_no_blame(self, tmp_path):
        root = _twelve(tmp_path)
        _commit(root, {'specs/auth/s4.md': _named('s4', _spec(
            [RULE, 'RULE-4: Mine'], [ONE], 4, 1))})
        printed, started = _git_programs(root, '--all', '--against', 'main',
                                         '--yes')
        assert printed == ['Nothing to renumber in 12 specs.']
        assert 'merge-base' in started and 'blame' not in started, started


# ---------------------------------------------------------------------------
# The comments of other branches
# ---------------------------------------------------------------------------

def _elsewhere(branch, path, item='RULE-9', to='RULE-10'):
    return ('%s names login %s at %s:1, which this checkout does not change. '
            'If it means the line that moves, move it to %s on that branch.'
            % (branch, item, path, to))


def _on(root, branch, start, files):
    """The commit of `files` on the new `branch`, cut from `start`; the
    branch checked out before is checked out again."""
    here = _git(['symbolic-ref', '--short', 'HEAD'], root).stdout.strip()
    _git(['checkout', '-q', '-b', branch, start], root)
    _commit(root, files)
    _git(['checkout', '-q', here], root)


def _of_branches(root):
    """The lines of the plan against `main` that name a branch's comment."""
    code, lines = _run(root, '--all', '--against', 'main', '--dry-run')
    assert code == 0 and lines[0] == TAKEN_9, lines
    return [line for line in lines if 'on that branch' in line]


TAKEN_9 = ('login: RULE-9 at line 14 becomes RULE-10: "B". main holds RULE-9 '
           'with other text.')


class TestOtherBranches:

    # purlin: renumber PROOF-90
    def test_a_branch_cut_from_main_is_not_named(self, tmp_path):
        root = _branches(tmp_path, A_9, B_9, main_marker=True)
        _git(['branch', 'agent-1', 'main'], root)
        _on(root, 'agent-2', 'main', {'notes.txt': 'x\n'})
        _on(root, 'agent-3', 'main', {'tests/test_3.py': _marker('RULE-9')})
        assert _of_branches(root) == []

    # purlin: renumber PROOF-91
    def test_a_branch_with_a_rule_of_its_own_there_is_not_named(
            self, tmp_path):
        root = _branches(tmp_path, A_9, B_9)
        _on(root, 'agent-1', 'main~1', {
            SPEC: _spec(EIGHT_RULES + ['RULE-9: C'], EIGHT_PROOFS, 9, 8),
            'tests/test_c.py': _marker('RULE-9')})
        assert _of_branches(root) == []

    # purlin: renumber PROOF-92
    def test_a_branch_stacked_on_this_one_is_named(self, tmp_path):
        root = _branches(tmp_path, A_9, B_9, main_marker=True)
        _on(root, 'stacked', 'feature', {
            'tests/test_more.py': _marker('RULE-9')})
        assert _of_branches(root) == [
            _elsewhere('stacked', 'tests/test_more.py')]

    # purlin: renumber PROOF-93
    def test_a_rule_reworded_since_the_branch_was_cut_is_named(
            self, tmp_path):
        root = _branches(tmp_path, A_9, _spec(
            EIGHT_RULES + ['RULE-9: First'], EIGHT_PROOFS, 9, 8))
        _on(root, 'stacked', 'feature', {
            'tests/test_more.py': _marker('RULE-9')})
        _commit(root, {SPEC: B_9})
        assert _of_branches(root) == [
            _elsewhere('stacked', 'tests/test_more.py')]

    # purlin: renumber PROOF-94
    def test_30_branches_of_main_start_no_more_git(self, tmp_path):
        root = _branches(tmp_path, A_9, B_9, main_marker=True)
        asked = ('--all', '--against', 'main', '--dry-run')
        printed, started = _git_programs(root, *asked)
        assert printed[0] == TAKEN_9
        for number in range(30):
            _on(root, 'agent-%d' % number, 'main', {'notes.txt': 'x\n'})
        os.remove(root + '.trace')
        assert _git_programs(root, *asked) == (printed, started)


# ---------------------------------------------------------------------------
# The fetch before --next, and the claims a move reads
# ---------------------------------------------------------------------------

MINUTE = 60


def _updated(root, ref, seconds):
    """Write git's own log of `ref` to say it was last updated `seconds`
    ago."""
    sha = _sha(root, 'refs/remotes/' + ref)
    _write(root, '.git/logs/refs/remotes/' + ref,
           '%s %s Test <test@test.com> %d +0000\tfetch\n'
           % ('0' * 40, sha, time.time() - seconds))


def _behind(tmp_path, seconds=6 * MINUTE):
    """A clone last updated `seconds` ago whose remote has since gained a
    branch adding `RULE-9`."""
    host = _repo(str(tmp_path / 'host'), {SPEC: EIGHT_SPEC})
    checkout = _clone(host, str(tmp_path / 'checkout'))
    _updated(checkout, 'origin/main', seconds)
    _git(['checkout', '-q', '-b', 'feature'], host)
    _commit(host, {SPEC: B_9})
    return checkout


def _fetching(root, *args):
    """`(what the helper printed, how many fetches it started)`."""
    log = root + '.trace'
    if os.path.exists(log):
        os.remove(log)
    done = subprocess.run(
        [sys.executable, SCRIPT] + list(args) + ['--project-root', root],
        capture_output=True, text=True,
        env=dict(os.environ, GIT_TRACE2_EVENT=log))
    with open(log, encoding='utf-8') as handle:
        started = [event['name'] for event in map(json.loads, handle)
                   if event['event'] == 'cmd_name']
    return done.stdout, started.count('fetch')


def _next_fetching(root):
    return _fetching(root, 'login', '--next')


def _never_answers(root, server):
    _git(['remote', 'set-url', 'origin', 'git://127.0.0.1:%d/x'
          % server.getsockname()[1]], root)


def _next_alone(root):
    """`--next`'s exit code and both its outputs."""
    done = subprocess.run(
        [sys.executable, SCRIPT, 'login', '--next', '--project-root', root],
        capture_output=True, text=True)
    return done.returncode, done.stdout, done.stderr


class TestNextFetches:

    # purlin: renumber PROOF-69
    def test_next_fetches_where_the_last_update_is_6_minutes_old(
            self, tmp_path):
        assert _next(_behind(tmp_path)) == _gives(10, 9)

    # purlin: renumber PROOF-70
    def test_next_fetches_nothing_a_minute_after_an_update(self, tmp_path):
        root = _behind(tmp_path, MINUTE)
        assert _next_fetching(root) == (_gives(9, 9) + '\n', 0)

    # purlin: renumber PROOF-71
    def test_a_remote_that_is_gone_is_passed_over(self, tmp_path):
        root = _behind(tmp_path)
        _git(['remote', 'set-url', 'origin', str(tmp_path / 'gone')], root)
        assert _next_alone(root) == (0, _gives(9, 9) + '\n', '')

    # purlin: renumber PROOF-72
    def test_a_remote_that_never_answers_is_given_10_seconds(self, tmp_path):
        root = _behind(tmp_path)
        with socket.create_server(('127.0.0.1', 0)) as server:
            _never_answers(root, server)
            started = time.monotonic()
            assert _next_alone(root) == (
                0, '%s\n%s\n' % (NOT_REACHED, _gives(9, 9)), '')
            took = time.monotonic() - started
        assert 9 < took < 25, took


def _taken_since(tmp_path, seconds):
    """A clone last updated `seconds` ago whose branch `feature` added
    `RULE-9: B`, and whose remote's `main` has since added `RULE-9: A`."""
    host = _repo(str(tmp_path / 'host'), {SPEC: EIGHT_SPEC})
    checkout = _clone(host, str(tmp_path / 'checkout'))
    _git(['checkout', '-q', '-b', 'feature'], checkout)
    _commit(checkout, {SPEC: B_9})
    _commit(host, {SPEC: A_9})
    _updated(checkout, 'origin/main', seconds)
    return checkout


class TestABareAgainstFetches:

    # purlin: renumber PROOF-95
    def test_a_base_that_moved_since_is_seen(self, tmp_path):
        os.makedirs(str(tmp_path / 'late'))
        os.makedirs(str(tmp_path / 'fresh'))
        late = _taken_since(tmp_path / 'late', 6 * MINUTE)
        code, lines = _run(late, '--all', '--against', '--yes')
        assert code == 0, lines
        assert '- RULE-10: B' in _lines_of(late), lines
        fresh = _taken_since(tmp_path / 'fresh', MINUTE)
        assert _run(fresh, '--all', '--against', '--yes') == (
            0, ['Nothing to renumber in 1 spec.'])

    # purlin: renumber PROOF-96
    def test_only_a_branch_that_changed_a_spec_fetches(self, tmp_path):
        host = _repo(str(tmp_path / 'host'), {SPEC: EIGHT_SPEC})
        asked = ('--all', '--against', '--yes')
        named = ('--all', '--against', 'origin/main', '--yes')
        for name, files, fetches in (('notes', {'notes.txt': 'x\n'}, 0),
                                     ('login', {SPEC: B_9}, 1)):
            root = _clone(host, str(tmp_path / name))
            _commit(root, files)
            _updated(root, 'origin/main', 6 * MINUTE)
            assert _fetching(root, *named)[1] == 0, name
            assert _fetching(root, *asked)[1] == fetches, name


def _clash_in_one(tmp_path):
    """Two worktrees, `RULE-9: B` on the first's branch and `RULE-9: A` on
    `main`."""
    one, two = _two_worktrees(tmp_path)
    _commit(str(tmp_path / 'main'), {SPEC: A_9})
    _commit(one, {SPEC: B_9})
    return one, two


class TestMovesAndClaims:

    # purlin: renumber PROOF-73
    def test_a_move_goes_above_the_claims(self, tmp_path):
        one, two = _two_worktrees(tmp_path)
        assert _next(two, '--rules', '2', '--proofs', '0') == (
            'login: the next rules are RULE-9 to RULE-10.')
        _commit(str(tmp_path / 'main'), {SPEC: A_9})
        _commit(one, {SPEC: B_9})
        code, lines = _run(one, '--all', '--against', 'main', '--yes')
        assert code == 0, lines
        assert '- RULE-11: B' in _lines_of(one), lines

    # purlin: renumber PROOF-74
    def test_a_number_a_move_took_is_claimed(self, tmp_path):
        one, two = _clash_in_one(tmp_path)
        _run(one, '--all', '--against', 'main', '--yes')
        assert '- RULE-10: B' in _lines_of(one)
        assert _next(two) == _gives(11, 9)

    # purlin: renumber PROOF-75
    def test_a_dry_run_claims_nothing(self, tmp_path):
        one, two = _clash_in_one(tmp_path)
        _code, lines = _run(one, '--all', '--against', 'main', '--dry-run')
        assert lines[-1] == DRY_RUN and 'becomes RULE-10' in lines[0], lines
        assert _next(two) == _gives(10, 9)


class TestAgainstStopsNothing:

    # purlin: renumber PROOF-76
    def test_a_branch_nobody_can_name_stops_nothing(self, tmp_path):
        never = _repo(str(tmp_path / 'never'),
                      {SPEC: _spec([RULE], [ONE], 1, 1)})
        _git(['remote', 'add', 'origin', str(tmp_path / 'host')], never)
        host = _repo(str(tmp_path / 'trunk'),
                     {SPEC: _spec([RULE], [ONE], 1, 1)})
        _git(['branch', '-q', '-m', 'trunk'], host)
        trunk = _clone(host, str(tmp_path / 'clone'))
        _git(['remote', 'set-head', 'origin', '-d'], trunk)
        _git(['remote', 'set-url', 'origin', str(tmp_path / 'gone')], trunk)
        for root in (never, trunk):
            before = _files(root)
            assert _run(root, '--all', '--against', '--yes') == (0, []), root
            assert _files(root) == before

    # purlin: renumber PROOF-78
    def test_a_rule_the_spec_already_lacked_stops_nothing(self, tmp_path):
        rules = [rule for rule in EIGHT_RULES if 'RULE-5' not in rule]
        assert len(rules) == 5 and 'PROOF-5 (RULE-5): Proof 5' in EIGHT_PROOFS
        root = _branches(
            tmp_path, _spec(rules + ['RULE-9: A'], EIGHT_PROOFS, 9, 8),
            _spec(rules + ['RULE-9: B'], EIGHT_PROOFS, 9, 8),
            base=_spec(rules, EIGHT_PROOFS, 8, 8))
        code, lines = _run(root, '--all', '--against', 'main', '--yes')
        assert code == 0, lines
        assert '- RULE-10: B' in _lines_of(root), lines
        assert '- PROOF-5 (RULE-5): Proof 5' in _lines_of(root), lines


SAME = 'PROOF-9 (RULE-9): Same'
LINKS_CLEAN = 'Links: no problems in 1 spec and 2 markers.'


def _same_proof(tmp_path):
    """`main` and `feature`, checked out, each with a `RULE-9` of its own,
    the same line for its proof, and a marked test of its own."""
    root = _branches(
        tmp_path, _spec(EIGHT_RULES + ['RULE-9: A'], EIGHT_PROOFS + [SAME],
                        9, 9),
        _spec(EIGHT_RULES + ['RULE-9: B'], EIGHT_PROOFS + [SAME], 9, 9),
        feature_marker=False)
    _commit(root, {'tests/test_b.py': _marker('PROOF-9')})
    _git(['checkout', '-q', 'main'], root)
    _commit(root, {'tests/test_a.py': _marker('PROOF-9')})
    _git(['checkout', '-q', 'feature'], root)
    return root


def _each_has_its_own(root):
    spec = _lines_of(root)
    assert [line for line in spec if '-9' in line[:9] or '-10' in line[:10]
            ] and sorted(line for line in spec if line[:3] in ('- R', '- P')
                         and ('9' in line or '10' in line)) == [
        '- PROOF-10 (RULE-10): Same', '- PROOF-9 (RULE-9): Same',
        '- RULE-10: B', '- RULE-9: A'], spec
    assert [_lines_of(root, 'tests/test_%s.py' % name)[0] for name in 'ab'
            ] == ['# purlin: login PROOF-9', '# purlin: login PROOF-10']
    checked = subprocess.run(
        [sys.executable, os.path.join(ROOT, 'scripts', 'run',
                                      'purlin_status.py'),
         '--project-root', root, '--links'], capture_output=True, text=True)
    assert checked.stdout.splitlines()[-1] == LINKS_CLEAN, checked.stdout
    assert checked.returncode == 0


class TestTheSameProof:

    # purlin: renumber PROOF-77
    def test_after_the_merge_each_rule_has_its_own_proof_and_test(
            self, tmp_path):
        root = _same_proof(tmp_path)
        assert _run(root, '--all', '--against', 'main', '--yes')[0] == 0
        _commit(root, {}, 'spec(login): renumber')
        _git(['merge', '--no-edit', 'main'], root, check=False)
        code, lines = _run(root, '--all', '--against', 'main', '--yes')
        assert code == 0, lines
        _commit(root, {}, 'merge main')
        _each_has_its_own(root)

    # purlin: renumber PROOF-79
    def test_a_spec_already_merged_gains_the_branchs_proof(self, tmp_path):
        root = _same_proof(tmp_path)
        _git(['merge', '--no-edit', 'main'], root, check=False)
        _commit(root, {SPEC: _spec(EIGHT_RULES + ['RULE-9: A', 'RULE-9: B'],
                                   EIGHT_PROOFS + [SAME], 9, 9)}, 'merge main')
        code, lines = _run(root, '--all', '--against', 'main', '--yes')
        assert code == 0, lines
        spec = _lines_of(root)
        assert spec.index('- PROOF-10 (RULE-10): Same') == \
            spec.index('- ' + SAME) + 1
        _each_has_its_own(root)

    # purlin: renumber PROOF-80
    def test_the_plan_says_the_proof_moves_with_its_rule(self, tmp_path):
        _code, lines = _run(_same_proof(tmp_path), '--all', '--against',
                            'main', '--dry-run')
        assert ('login: PROOF-9 at line 24 becomes PROOF-10 and names '
                'RULE-10: "Same". main holds the same line, which keeps '
                'PROOF-9.') in lines, lines


class TestWhatNextFetches:

    # purlin: renumber PROOF-81
    def test_the_remote_the_base_names_is_fetched(self, tmp_path):
        root = _clone(_repo(str(tmp_path / 'fork'), {SPEC: EIGHT_SPEC}),
                      str(tmp_path / 'checkout'))
        upstream = _clone(str(tmp_path / 'fork'), str(tmp_path / 'upstream'))
        _git(['remote', 'add', 'upstream', upstream], root)
        _git(['fetch', '-q', 'upstream'], root)
        for ref in ('origin/main', 'upstream/main'):
            _updated(root, ref, 6 * MINUTE)
        _commit(upstream, {SPEC: B_9})
        _write(root, '.purlin/config.json',
               json.dumps({'tests': TESTS, 'base': 'upstream/main'}))
        assert _next(root) == _gives(10, 9)

    # purlin: renumber PROOF-82
    def test_a_fetch_that_just_failed_is_not_tried_again(self, tmp_path):
        root = _behind(tmp_path)
        with socket.create_server(('127.0.0.1', 0)) as server:
            _never_answers(root, server)
            assert _next_fetching(root) == (
                '%s\n%s\n' % (NOT_REACHED, _gives(9, 9)), 1)
            started = time.monotonic()
            assert _next_fetching(root) == (_gives(9, 9) + '\n', 0)
            took = time.monotonic() - started
        assert took < 5, took

    # purlin: renumber PROOF-83
    def test_a_fetch_with_nothing_new_is_not_repeated(self, tmp_path):
        root = _clone(_repo(str(tmp_path / 'host'), {SPEC: EIGHT_SPEC}),
                      str(tmp_path / 'checkout'))
        _updated(root, 'origin/main', 6 * MINUTE)
        assert _next_fetching(root) == (_gives(9, 9) + '\n', 1)
        assert _next_fetching(root) == (_gives(9, 9) + '\n', 0)


class TestNextGivesBack:

    # purlin: renumber PROOF-84
    def test_asking_twice_gives_the_same_numbers(self, tmp_path):
        root = _repo(str(tmp_path / 'repo'), {SPEC: EIGHT_SPEC})
        assert [_next(root), _next(root)] == [_gives(9, 9)] * 2

    # purlin: renumber PROOF-85
    def test_asking_for_fewer_lets_the_rest_go(self, tmp_path):
        one, two = _two_worktrees(tmp_path)
        assert 'RULE-9 to RULE-508 ' in _next(one, '--rules', '500')
        assert _next(one) == _gives(9, 9)
        assert _next(two) == _gives(10, 10)

    # purlin: renumber PROOF-86
    def test_a_number_written_in_the_spec_is_not_given_back(self, tmp_path):
        root = _repo(str(tmp_path / 'repo'), {SPEC: EIGHT_SPEC})
        assert 'RULE-9 to RULE-10 ' in _next(root, '--rules', '2')
        _write(root, SPEC, B_9)
        assert _next(root) == _gives(10, 9)

    # purlin: renumber PROOF-87
    def test_a_number_another_worktree_claims_is_stepped_over(self, tmp_path):
        one, two = _two_worktrees(tmp_path)
        assert _next(one) == _gives(9, 9)
        assert _next(two) == _gives(10, 10)
        assert _next(one, '--rules', '3', '--proofs', '0') == (
            'login: the next rules are RULE-9, RULE-11 to RULE-12.')


class TestTheBranchComparedWith:

    # purlin: renumber PROOF-88
    def test_the_base_keeps_its_line_with_no_against(self, tmp_path):
        host = _repo(str(tmp_path / 'host'), {SPEC: _spec([RULE], [ONE], 1, 1)})
        _git(['checkout', '-q', '-b', 'integration'], host)
        _commit(host, {SPEC: _spec([RULE], [ONE, 'PROOF-4 (RULE-1): A'], 1, 4)})
        _git(['checkout', '-q', 'main'], host)
        root = _clone(host, str(tmp_path / 'checkout'))
        _commit(root, {
            '.purlin/config.json': json.dumps(
                {'tests': TESTS, 'base': 'origin/integration'}),
            SPEC: _spec([RULE], [ONE, 'PROOF-4 (RULE-1): B',
                                 'PROOF-4 (RULE-1): A'], 1, 4)})
        _code, lines = _renumber(root, '--dry-run')
        assert lines[0] == 'login: PROOF-4 at line 13 becomes PROOF-5: "B".', \
            lines


# purlin: renumber PROOF-104
def test_a_spec_that_is_not_utf_8_is_named_and_left(tmp_path):
    root = _repo(str(tmp_path / 'repo'), {SPEC: _spec(
        [RULE], [ONE, 'PROOF-4 (RULE-1): B', 'PROOF-4 (RULE-1): A'], 1, 4)})
    path = 'specs/auth/latin.md'
    held = '# Feature: latin\n\n## Rules\n\n- RULE-1: A caf\xe9\n'.encode(
        'latin-1')
    with open(os.path.join(root, *path.split('/')), 'wb') as handle:
        handle.write(held)
    code, lines = _renumber(root, '--all', '--yes', feature=None)
    assert code == 1, lines
    assert ('latin: spec to repair. Its file is not UTF-8 text. Save it as '
            'UTF-8, then run purlin:spec latin.') in lines, lines
    assert _read(root, path) == held
    assert b'PROOF-5 (RULE-1)' in _read(root, SPEC)
