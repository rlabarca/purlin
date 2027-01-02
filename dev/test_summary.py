"""Tests for the status's opening lines, its sentence, `Left to do` and its last line.

Most projects here are lists of payload rule entries, built by hand with the
cells a payload gives them, so a test names exactly the state it reads. The
ending is composed the way `payload.build_payload` composes it: the steps and
the sentence over the rules each feature owns, then `left` over every
feature, then the last line. The opening lines and the commit of results are
read from a throwaway git project, `dev/mcp_project.py`'s.

A test with no marker comment is a plain test. The summary sentence, the lines
of `Left to do` and the last line beside `purlin:sign`'s refusal are held by
the saved copies `status-sentences`, `status-work-left`, `status-last-line` and
`status-old-markers` of `dev/test_saved_output.py`.
"""

import json
import os
import sys

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'mcp'))

from purlin import PURLIN_VERSION  # noqa: E402
from purlin import evidence as purlin_evidence  # noqa: E402
from purlin import payload as purlin_payload  # noqa: E402
from purlin import status as purlin_status  # noqa: E402
from purlin import summary  # noqa: E402
from mcp_project import (NO_PROOF_SPEC, ONE_RULE_SPEC, OPUS,  # noqa: E402
                         SONNET, SPEC, Project, _ai_entry, _commit_tests,
                         _entry, _git, _model, _write, ai_spec,
                         spec_with_a_hand_check)
from sign_project import _Out, signing_key  # noqa: E402
# `sign_project` puts `scripts/review` on the path.
import sign as sign_module  # noqa: E402
import monorepo_project  # noqa: E402

HERE = 'macos'
TWO_PROOFS_SPEC = (
    '# Feature: login\n\n> Scope: src/login.py\n\n## Rules\n\n'
    '- RULE-1: Valid credentials return 200 with a session token\n\n'
    '## Proof\n\n'
    '- PROOF-1 (RULE-1): POST /login with valid credentials; verify 200\n'
    '- PROOF-2 (RULE-1): POST /login with valid credentials; verify a '
    'token\n')
SIGN_OPTIONAL = ('Every rule passes its tests on the committed evidence. Optional: '
             'sign this version with purlin:sign')
# The last line where `purlin:sign` would refuse the results as they stand:
# the run to make first, and why.
OPENS = 'Every rule passes its tests on the committed evidence. '
RUN_FIRST = (OPENS + 'Before a sign-off, run %s: a sign-off counts only '
             'results recorded on this version of the code.')
NOT_THIS_CODE = ('No sign-off: these results are not recorded on this '
                 'version of the code')
PASSING = [_entry('PROOF-1', 'RULE-1'), _entry('PROOF-2', 'RULE-2')]


def rule(passed='passed', strong=None, proofs=1, manual=False,
         missing_env=(), feature='login'):
    """One payload rule entry with the cells named. The strong cell reads
    `waiting` while the passed cell is not met and `not audited` otherwise,
    unless named."""
    if strong is None:
        strong = 'not audited' if passed == 'passed' else 'waiting'
    cells = {'passed': {'word': passed, 'missing_env': list(missing_env)},
             'strong': {'word': strong, 'reasons': []}}
    return {'feature': feature, 'cells': cells,
            'proofs': [{'id': 'PROOF-%d' % (index + 1), 'manual': manual}
                       for index in range(proofs)]}


def feature(rules, name='login', broken=(), anchor=False):
    return {'name': name, 'rules': rules, 'broken': list(broken),
            'is_anchor': anchor}


def payload(features, here=HERE, corrections=0, signoff=None):
    """The part of a payload the ending reads, composed as the builder does."""
    own = [entry for item in features for entry in item['rules']]
    counted = {'rules': len(own), 'steps': summary.steps(own),
               'audit': summary.audit_counts(own)}
    counted['sentence'] = summary.sentence(
        counted, summary.anchors_audit(features))
    left = summary.left(features, here, corrections)
    return {'summary': counted, 'left': left,
            'last_line': summary.last_line(left, signoff)}


def ending(rules, here=HERE, corrections=0):
    """The ending's lines for one feature's rules."""
    return summary.ending(payload([feature(rules)], here,
                                  corrections)).splitlines()


def _status(made):
    return purlin_status.sync_status(made.root).splitlines()


# ---------------------------------------------------------------------------
# The opening lines
# ---------------------------------------------------------------------------

class TestTheOpeningLines:

    # purlin: summary PROOF-48
    def test_the_status_opens_on_the_project_named_by_pyproject_then_tests_met(
            self):
        made = Project()
        try:
            _write(os.path.join(made.root, 'pyproject.toml'),
                   '[project]\nname = "examplelab"\nversion = "0.1.0"\n')
            _git(made.root, 'add', '-A')
            _git(made.root, 'commit', '-q', '-m', 'chore: name the project')
            made.evidence(PASSING)
            lines = _status(made)
        finally:
            made.close()
        assert lines[:2] == ['Purlin status: examplelab, plugin %s'
                             % PURLIN_VERSION, 'Tests: met'], lines

    # purlin: summary PROOF-53
    def test_one_failing_rule_makes_the_second_line_tests_not_met(self):
        made = Project(spec=ONE_RULE_SPEC)
        try:
            made.evidence([_entry('PROOF-1', 'RULE-1', status='fail')])
            lines = _status(made)
        finally:
            made.close()
        assert lines[1] == 'Tests: not met', lines

    # purlin: summary PROOF-50
    def test_a_commit_to_the_code_after_the_walk_reads_one_commit_since(self):
        made = Project()
        try:
            _commit_tests(made, 'PROOF-1', 'PROOF-2')
            made.evidence(PASSING)
            signing_key(made.root)
            out = _Out()
            assert sign_module.walk(
                made.root, '0.1.0', out=out,
                ask=lambda _kind, _key, _prompt: 'y') == 0, out.text()
            _write(os.path.join(made.root, 'src', 'age.py'),
                   'def age():\n    return 0\n')
            _git(made.root, 'add', '-A')
            _git(made.root, 'commit', '-q', '-m', 'feat(age): the age')
            lines = _status(made)
        finally:
            made.close()
        assert lines[2] == 'Sign-off: signed 0.1.0, 1 commit since', lines


# ---------------------------------------------------------------------------
# The sentence
# ---------------------------------------------------------------------------

def _nine_tested_rules_and_a_hand_check(audited=False):
    """A project of 10 rules on committed evidence: 9 pass their tests, and
    the tenth's one proof is `@manual` and no sign-off has noted it. With
    `audited` the audit found each of the 9 strong."""
    made = Project(spec=spec_with_a_hand_check(10))
    tested = ['PROOF-%d' % number for number in range(1, 10)]
    _commit_tests(made, *tested)
    made.evidence([_entry(proof_id, proof_id.replace('PROOF', 'RULE'))
                   for proof_id in tested])
    if audited:
        for proof_id in tested:
            made.audit(proof_id.replace('PROOF', 'RULE'))
    return made


class TestAHandCheckInTheSentence:

    # purlin: summary PROOF-59
    def test_an_unchecked_hand_check_leaves_the_tests_met(self):
        made = _nine_tested_rules_and_a_hand_check()
        try:
            lines = _status(made)
        finally:
            made.close()
        assert lines[1] == 'Tests: met', lines
        assert 'Left to do:' not in lines, lines
        assert lines[-1] == SIGN_OPTIONAL, lines


# ---------------------------------------------------------------------------
# Left to do
# ---------------------------------------------------------------------------

class TestTheLines:

    # purlin: summary PROOF-53
    def test_two_features_with_results_not_committed_end_on_the_commit(self):
        made = Project(spec=ONE_RULE_SPEC)
        try:
            made.spec(ONE_RULE_SPEC.replace('login', 'export'), name='export')
            _git(made.root, 'add', '-A')
            _git(made.root, 'commit', '-q', '-m', 'spec(export): one rule')
            for name in ('login', 'export'):
                made.evidence([_entry('PROOF-1', 'RULE-1', feature=name)],
                              feature=name, commit_it=False)
            lines = _status(made)
        finally:
            made.close()
        assert lines[1] == 'Tests: not met', lines
        assert lines[-2:] == [
            'Left to do:',
            '  2 features whose results are not committed: '
            'purlin:test --commit'], lines


class TestOneKindPerRule:

    # purlin: summary PROOF-15
    def test_a_rule_with_no_proof_whose_test_fails_is_one_rule_to_fix(self):
        entry = rule(proofs=0, passed='failed')
        assert summary.rule_kind(entry, HERE) == 'to_fix'
        assert ending([entry])[1:] == [
            'Left to do:', '  1 rule to fix: purlin:build']

    # purlin: summary PROOF-23
    def test_a_rule_this_machine_can_run_part_of_is_to_test(self):
        entry = rule(passed='not run', missing_env=['macos', 'windows'])
        assert ending([entry], here='macos')[2:] == [
            '  1 rule to test: purlin:test']

    # purlin: summary PROOF-33
    def test_a_rule_waiting_only_on_windows_is_to_test_there(
            self, monkeypatch):
        monkeypatch.setattr(purlin_evidence, 'host_os', lambda: 'macos')
        made = Project(spec=TWO_PROOFS_SPEC.replace(
            'a token\n', 'a token @env(windows)\n'))
        try:
            _commit_tests(made, 'PROOF-1', 'PROOF-2')
            made.evidence([_entry('PROOF-1', 'RULE-1'),
                           _entry('PROOF-2', 'RULE-1', status='not run')],
                          os_name='macos')
            lines = _status(made)
        finally:
            made.close()
        assert lines[-1] == ('  1 rule to test on Windows: '
                             'run purlin:test on Windows'), lines


# ---------------------------------------------------------------------------
# The kinds that do not block, and the last line
# ---------------------------------------------------------------------------

def slow_rule(result='not run', env=None, passed='not run'):
    """A rule whose one proof is tagged `@slow`, with the proof's own word."""
    made = rule(passed, missing_env=[env] if env else ())
    made['proofs'] = [{'id': 'PROOF-1', 'manual': False, 'slow': True,
                       'env': env, 'result': result}]
    return made


class TestSlowProofsToRun:

    # purlin: summary PROOF-53
    def test_one_slow_proof_not_run_is_the_one_line_and_stops_the_sign_off(
            self):
        made = payload([feature([slow_rule()])])
        lines = summary.ending(made).splitlines()
        assert lines[1:] == ['Left to do:',
                             '  1 slow proof to run: purlin:test --all'], lines
        assert not [line for line in lines if 'to test' in line], lines
        assert made['last_line'] is None
        assert 'purlin:sign' not in '\n'.join(lines)

    # purlin: summary PROOF-53
    def test_a_slow_proof_tagged_for_windows_is_to_test_on_windows(self):
        rules = [feature([slow_rule()], name='cart'),
                 feature([slow_rule()], name='checkout'),
                 feature([slow_rule(env='windows')], name='locks')]
        lines = summary.ending(payload(rules, here='macos')).splitlines()
        assert lines[2:] == [
            '  2 slow proofs to run: purlin:test --all',
            '  1 rule to test on Windows: run purlin:test on Windows'], lines


def ai_rule(*missing):
    """A rule that reads `not run` for its one AI proof, which a run has
    tried and which holds no counting result on the models of `missing`."""
    made = rule('not run')
    made['cells']['passed']['missing_models'] = list(missing)
    made['proofs'] = [{
        'id': 'PROOF-1', 'manual': False, 'slow': True, 'env': None,
        'result': 'not run',
        'models': [{'model': name, 'word': 'not run', 'passed': 1, 'of': 1,
                    'runs': [{'result': 'pass'}]} for name in missing]}]
    return made


class TestRulesToTestOnAModel:

    # purlin: summary PROOF-74
    def test_three_rules_waiting_for_one_model_are_one_line(self):
        made = payload([feature([ai_rule(OPUS)] * 3)])
        assert summary.ending(made).splitlines() == [
            '3 rules. 0 pass their tests.', 'Left to do:',
            '  3 rules to test on claude-opus-5-5: purlin:test --all']
        assert made['last_line'] is None

    # purlin: summary PROOF-75
    def test_one_rule_waiting_for_two_models_is_a_line_for_each_by_name(self):
        assert ending([ai_rule(SONNET, OPUS)])[1:] == [
            'Left to do:',
            '  1 rule to test on claude-opus-5-5: purlin:test --all',
            '  1 rule to test on claude-sonnet-5-5: purlin:test --all']

    # purlin: summary PROOF-76
    def test_an_ai_proof_no_run_has_tried_is_a_slow_proof_to_run(self):
        made = Project(spec=ai_spec())
        try:
            _commit_tests(made, 'PROOF-1', 'PROOF-2')
            made.evidence([_entry('PROOF-1', 'RULE-1')])
            lines = _status(made)
        finally:
            made.close()
        assert lines[1] == 'Tests: not met', lines
        assert lines[-2:] == ['Left to do:',
                              '  1 slow proof to run: purlin:test --all'], \
            lines

    # purlin: summary PROOF-77
    def test_a_model_with_no_result_is_one_rule_to_test_on_it(self):
        made = Project(spec=ai_spec('@ai(%s, %s)' % (OPUS, SONNET)))
        try:
            _commit_tests(made, 'PROOF-1', 'PROOF-2')
            made.evidence([
                _entry('PROOF-1', 'RULE-1'),
                _ai_entry('PROOF-2', 'RULE-2',
                          _model(OPUS, 'pass', 'pass', 'pass'),
                          status='not run')])
            lines = _status(made)
            left = made.payload()['left']
        finally:
            made.close()
        assert lines[1] == 'Tests: not met', lines
        assert lines[-3:] == [
            '2 rules. 1 passes its tests.', 'Left to do:',
            '  1 rule to test on claude-sonnet-5-5: purlin:test --all'], lines
        assert left == [{'kind': 'to_test_model', 'count': 1,
                         'text': '1 rule to test on claude-sonnet-5-5',
                         'command': 'purlin:test --all',
                         'model': 'claude-sonnet-5-5'}], left


class TestWhatLetsTheTestsBeMet:

    # purlin: summary PROOF-47
    def test_a_weak_rule_on_committed_evidence_is_to_strengthen_tests_met(
            self):
        made = Project()
        try:
            made.evidence(PASSING)
            made.audit('RULE-2', word='weak',
                       observations=['PROOF-2 reads 401 alone.'])
            _git(made.root, 'add', '-A')
            _git(made.root, 'commit', '-q', '-m', 'purlin: evidence at abc1234')
            assert made.rule('RULE-2')['left'] == 'to_strengthen'
            lines = _status(made)
        finally:
            made.close()
        assert lines[1] == 'Tests: met', lines

    # purlin: summary PROOF-54
    def test_a_rule_with_no_proof_whose_test_passes_is_to_write_a_proof_for(
            self):
        made = Project(spec=NO_PROOF_SPEC)
        try:
            made.evidence([{'id': 'RULE-1', 'rule': 'RULE-1',
                            'status': 'pass'}])
            lines = _status(made)
        finally:
            made.close()
        assert lines[1] == 'Tests: met', lines
        assert '  1 rule to write a proof for: purlin:spec' in lines, lines

# ---------------------------------------------------------------------------
# A number the branch this one joins took too
# ---------------------------------------------------------------------------

ONE_RULE = SPEC.replace(
    '- RULE-2: Invalid credentials return 401 and the body "denied"\n', ''
).replace('- PROOF-2 (RULE-2): POST /login with a bad password; verify 401 '
          'and the body "denied"\n', '')


def _with_a_number_taken(theirs):
    """The payload and the status's lines of `login`, its two rules passing
    on committed evidence, on a branch that added `RULE-2` and `PROOF-2` to
    `ONE_RULE`, where `origin/main` has since added `theirs` to it."""
    made = Project(spec=ONE_RULE)
    try:
        base = made.head()
        made.spec(theirs)
        _git(made.root, 'commit', '-q', '-a', '-m', 'spec(login): theirs')
        _git(made.root, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        _git(made.root, 'reset', '-q', '--hard', base)
        made.spec(SPEC)
        _git(made.root, 'commit', '-q', '-a', '-m', 'spec(login): ours')
        made.evidence(PASSING)
        return purlin_payload.build_payload(made.root), _status(made)
    finally:
        made.close()


class TestANumberToMove:

    # purlin: summary PROOF-97
    def test_a_number_taken_is_counted_and_no_sign_off_is_named(self):
        data, lines = _with_a_number_taken(ONE_RULE.replace(
            '\n\n## Proof', '\n- RULE-2: Three wrong tries lock the account'
            '\n\n## Proof'))
        assert lines[1] == 'Tests: met', lines
        assert lines[-3:] == ['2 rules. 2 pass their tests.', 'Left to do:',
                              '  1 number to move: purlin:spec'], lines
        assert data['last_line'] is None, data['last_line']

# ---------------------------------------------------------------------------
# The last line, where the sign-off would refuse the results
# ---------------------------------------------------------------------------

def _commit_all(made, subject):
    _git(made.root, 'add', '-A')
    _git(made.root, 'commit', '-q', '-m', subject)


def _local_section(made, source='local'):
    """`(path, data, section)` of login's evidence file under `source`."""
    path = os.path.join(made.root, '.purlin', 'evidence', source,
                        'login.json')
    with open(path, encoding='utf-8') as handle:
        data = json.load(handle)
    return path, data, data['platforms'][purlin_evidence.host_os()]


def _refusal(made):
    """The first line `purlin:sign` refuses the project with, '' for none."""
    lines = sign_module.refusal(made.root, '1.0.0')[0]
    return lines[0] if lines else ''


TWO_REUSED = 'Tests: met, 2 results reused from earlier runs'


class TestTheLastLineAgreesWithTheSignOff:

    # purlin: summary PROOF-64
    def test_results_recorded_before_a_later_commit_name_the_run_first(self):
        made = Project(spec=SPEC)
        try:
            made.evidence(PASSING)
            _write(os.path.join(made.root, 'notes.txt'), 'a note\n')
            _commit_all(made, 'docs: a note')
            lines = _status(made)
            refused = _refusal(made)
        finally:
            made.close()
        assert lines[1] == TWO_REUSED, lines
        assert lines[-1] == RUN_FIRST % 'purlin:test --all --commit', lines
        assert lines[-1].endswith('a sign-off counts only results recorded on '
                                  'this version of the code.'), lines
        assert refused.startswith(NOT_THIS_CODE), refused
        assert refused.endswith('Run purlin:test --all --commit, then '
                                'purlin:sign.'), refused

    # purlin: summary PROOF-66
    def test_a_result_carried_forward_ends_on_the_sign_off(self):
        made = Project(spec=SPEC)
        try:
            made.evidence(PASSING, commit_it=False)
            path, data, section = _local_section(made)
            section['proofs'][1]['carried'] = {
                'commit': made.head(), 'at': '2026-09-12T12:00:00Z',
                'machine': 'dev-machine', 'email': 'dev@example.com'}
            _write(path, json.dumps(data, indent=2, sort_keys=True))
            _commit_all(made, 'purlin: evidence at abc1234')
            lines = _status(made)
            refused = _refusal(made)
        finally:
            made.close()
        assert lines[1] == 'Tests: met, 1 result reused from an earlier run', (
            lines)
        assert lines[-1] == SIGN_OPTIONAL, lines
        assert not refused.startswith(NOT_THIS_CODE), refused

    # purlin: summary PROOF-67
    def test_results_from_another_system_name_the_run_there(self):
        other = 'windows' if purlin_evidence.host_os() != 'windows' else 'linux'
        word = purlin_evidence.os_word(other)
        made = Project(spec=SPEC)
        try:
            made.evidence(PASSING, ci=True, os_name=other)
            _write(os.path.join(made.root, 'notes.txt'), 'a note\n')
            _commit_all(made, 'docs: a note')
            made.evidence(PASSING)
            lines = _status(made)
            refused = _refusal(made)
        finally:
            made.close()
        assert lines[1] == TWO_REUSED, lines
        assert lines[-1] == RUN_FIRST % ('purlin:test on %s' % word), lines
        assert lines[-1].endswith('a sign-off counts only results recorded on '
                                  'this version of the code.'), lines
        assert refused.startswith(NOT_THIS_CODE), refused
        assert refused.endswith('Run purlin:test on %s, then purlin:sign.'
                                % word), refused

    def test_the_dashboard_data_carries_the_same_last_line(self):
        made = Project(spec=SPEC)
        try:
            made.evidence(PASSING)
            _write(os.path.join(made.root, 'notes.txt'), 'a note\n')
            _commit_all(made, 'docs: a note')
            lines = _status(made)
            with open(os.path.join(made.root, 'purlin-report.html'),
                      encoding='utf-8') as handle:
                written = handle.read()
        finally:
            made.close()
        from purlin import payload as payload_module
        data = payload_module.page_data(written)
        assert data['last_line'] == lines[-1], data['last_line']
        assert data['last_line'] == RUN_FIRST % 'purlin:test --all --commit'


# ---------------------------------------------------------------------------
# Results an earlier run took
# ---------------------------------------------------------------------------

REUSED = ('2 results are reused from earlier runs. purlin:test --clean --commit '
          'runs every test: optional, except before a release.')


def _alpha():
    """A repository with one project below its root, and that project's path."""
    return monorepo_project.Monorepo(
        projects=['', 'components/a']), 'components/a'


# purlin: summary PROOF-106
def test_met_alone_means_every_test_ran_on_this_code():
    repo, child = _alpha()

    def read():
        lines = repo.status(child).stdout.splitlines()
        return lines[1], REUSED in lines, 'reused' in '\n'.join(lines)
    fresh = ('Tests: met', False, False)
    reused = ('Tests: met, 2 results reused from earlier runs', True, True)
    try:
        repo.evidence(child, commit=True)
        assert read() == fresh
        repo.write(child, 'notes.txt', 'one\n')
        repo.commit()
        assert read() == reused
        ran = repo.evidence(child, commit=True)
        assert 'reused the results of 1.' in ran.stdout, ran.stdout
        assert read() == reused
        done = repo.run(child, '--clean', '--test', '--commit')
        assert done.returncode == 0, done.stdout
        assert read() == fresh
        repo.write(child, 'notes.txt', 'two\n')
        assert read() == reused
    finally:
        repo.close()


# purlin: summary PROOF-107
@pytest.mark.parametrize('first,said', [
    ('pass', 'Tests: met, 1 result reused from an earlier run'),
    ('fail', 'Tests: not met, 1 result reused from an earlier run')])
def test_one_reused_result_is_counted_whether_or_not_the_tests_are_met(
        first, said):
    made = Project(spec=SPEC)
    try:
        made.evidence([dict(PASSING[0], status=first), PASSING[1]],
                      commit_it=False)
        path, data, section = _local_section(made)
        section['proofs'][1]['carried'] = {
            'commit': made.head(), 'at': '2026-09-12T12:00:00Z',
            'machine': 'dev-machine', 'email': 'dev@example.com'}
        _write(path, json.dumps(data, indent=2, sort_keys=True))
        _commit_all(made, 'purlin: evidence at abc1234')
        lines = _status(made)
    finally:
        made.close()
    assert lines[1] == said, lines


# purlin: summary PROOF-109
def test_results_taken_with_a_file_uncommitted_are_counted_as_reused():
    repo, child = _alpha()
    try:
        repo.write(child, 'data.txt', 'one\n')
        repo.evidence(child, commit=True)
        repo.write(child, 'conftest.py', 'raise RuntimeError("broken")\n')
        lines = repo.status(child).stdout.splitlines()
    finally:
        repo.close()
    assert lines[1] == 'Tests: met, 2 results reused from earlier runs', lines


# purlin: summary PROOF-110
def test_results_a_run_reuses_on_the_same_code_are_counted():
    repo, child = _alpha()
    try:
        repo.write(child, '.gitignore', '.purlin/runtime/\nconftest.py\n')
        repo.write(child, 'conftest.py', '')
        repo.commit()
        repo.evidence(child, commit=True)
        assert repo.status(child).stdout.splitlines()[1] == 'Tests: met'
        repo.write(child, 'conftest.py', 'raise RuntimeError("broken")\n')
        ran = repo.evidence(child, commit=True).stdout
        lines = repo.status(child).stdout.splitlines()
    finally:
        repo.close()
    assert 'reused the results of 1.' in ran, ran
    assert lines[1] == 'Tests: met, 2 results reused from earlier runs', lines
    assert lines[1] in ran.splitlines(), ran


# purlin: summary PROOF-108
def test_a_child_s_row_counts_what_it_reuses():
    repo, child = _alpha()
    try:
        repo.evidence(child, commit=True)
        repo.write(child, 'notes.txt', 'one\n')
        repo.commit()
        rows = [line for line in repo.status().stdout.splitlines()
                if line.startswith('a ')]
    finally:
        repo.close()
    assert len(rows) == 1 and '  met, 2 reused  ' in rows[0], rows


# purlin: summary PROOF-112
@pytest.mark.parametrize('ran_on,said', [
    ('here', 'Tests: met'), ('before', TWO_REUSED), ('', TWO_REUSED),
    (None, TWO_REUSED)])
def test_a_report_counts_as_fresh_only_for_the_commit_it_names(ran_on, said):
    made = Project(spec=SPEC)
    try:
        before = made.head()
        _write(os.path.join(made.root, 'notes.txt'), 'a note\n')
        _commit_all(made, 'docs: a note')
        made.evidence(PASSING, commit_it=False)
        path, data, section = _local_section(made)
        given = {'at': '2026-09-12T12:00:00Z', 'machine': 'build-07'}
        if ran_on is not None:
            # Evidence written before the format held it names none.
            given['commit'] = {'here': made.head(),
                               'before': before}.get(ran_on, '')
        for entry in section['proofs']:
            entry['from_report'] = given
        _write(path, json.dumps(data, indent=2, sort_keys=True))
        _commit_all(made, 'purlin: evidence at abc1234')
        lines = _status(made)
    finally:
        made.close()
    assert lines[1] == said, lines


# purlin: summary PROOF-113
def test_a_child_s_row_counts_what_it_reuses_after_a_change_is_undone():
    repo, child = _alpha()

    def row():
        found, = [line for line in repo.status().stdout.splitlines()
                  if line.startswith('a ')]
        return '  met, 2 reused  ' in found, '  met  ' in found
    try:
        repo.write(child, '.gitignore', '.purlin/runtime/\n')
        repo.commit()
        repo.evidence(child, commit=True)
        assert row() == (False, True)
        repo.write('', 'above.txt', 'one\n')
        repo.commit()
        assert row() == (False, True)
        repo.write(child, 'notes.txt', 'one\n')
        repo.commit()
        repo.remove(child, 'notes.txt')
        repo.commit()
        assert row() == (True, False)
    finally:
        repo.close()
