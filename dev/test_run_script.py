"""Tests for `scripts/run/purlin_run.py`, the one run script.

Every test builds a throwaway project under `tmp_path` and drives the real
script against it: the suites it runs, the two loud failures it raises, the
proofs another operating system owns, the exit codes, the evidence each run
writes and where it is committed. `scripts/run/evidence.py` has tests of its
own for the file's shape and the merge.
"""

import importlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS_REL = os.path.join('.purlin', 'runtime', 'reports')

sys.path.insert(0, os.path.join(REPO, 'scripts', 'mcp'))
sys.path.insert(0, os.path.join(REPO, 'dev'))

import fake_claude  # noqa: E402
import suites  # noqa: E402
from purlin import PURLIN_VERSION  # noqa: E402
from purlin import evidence as purlin_evidence  # noqa: E402
from purlin import frameworks  # noqa: E402
from purlin import payload as purlin_payload  # noqa: E402
from purlin import status as purlin_status  # noqa: E402
STATUS_PY = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), 'scripts', 'run', 'purlin_status.py')
from run_project import (AI_BODY, RUN_SCRIPT, _ai_plan,  # noqa: E402,F401
                         _ai_project, _ai_starts, _project, _pytest_project,
                         _run, _spec, claude)

# The system this machine is, and a feature's one proof tagged for it: a
# `--ci` run starts only the tests tied to proofs tagged for its system, so
# every `--ci` fixture tags its proof this way.
HERE_OS = purlin_evidence.host_os()
TAGGED_HERE = (('PROOF-1', 'RULE-1', ' @env(%s)' % HERE_OS),)


# ---------------------------------------------------------------------------
# Building a project to run against
# ---------------------------------------------------------------------------


def _git(root, *args):
    """git in the project, loud about a failure so a broken fixture says so."""
    result = subprocess.run(['git'] + list(args), cwd=str(root),
                            capture_output=True, encoding='utf-8')
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def _git_repo(root):
    """A checkout with one commit, no signing, and a fixed identity."""
    _git(root, '-c', 'init.defaultBranch=main', 'init', '-q', '.')
    _git(root, 'symbolic-ref', 'HEAD', 'refs/heads/main')
    _git(root, 'config', 'user.email', 'dev@example.com')
    _git(root, 'config', 'user.name', 'Dev')
    _git(root, 'config', 'commit.gpgsign', 'false')
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', 'the spec and its test')


def _head(root):
    return _git(root, 'rev-parse', 'HEAD').strip()


def _script(path, text):
    """Write a shell script whose lines end in `\\n` alone.

    A file written as text on Windows ends each line in `\\r\\n`, which bash
    reads as part of the command: `sleep 5\\r` is refused and
    `echo x >> ran.txt\\r` names another file.
    """
    path.write_bytes(text.encode('utf-8'))


def _config(root, **fields):
    """Set keys in the project's `.purlin/config.json`, written back indented,
    so the file changes even where no key does."""
    path = root / '.purlin' / 'config.json'
    config = json.loads(path.read_text(encoding='utf-8'))
    config.update(fields)
    path.write_text(json.dumps(config, indent=2) + '\n', encoding='utf-8')


def _rule(root, feature, rule_id):
    data = purlin_payload.build_payload(str(root))
    entry = next(f for f in data['features'] if f['name'] == feature)
    return next(r for r in entry['rules'] if r['id'] == rule_id)


def _results_alone(entries):
    """Each evidence entry without `reported`, what the suite's report held
    for its test, which holds a duration and a report's sha256."""
    return [{key: value for key, value in entry.items() if key != 'reported'}
            for entry in entries]


def _passed_word(root, feature, rule_id):
    """The word the rule's passed cell reads, which is what the evidence moves."""
    return _rule(root, feature, rule_id)['cells']['passed']['word']


def _proofs(root, feature):
    """The `proofs` of this machine's section of a feature's local evidence."""
    path = root / '.purlin' / 'evidence' / 'local' / ('%s.json' % feature)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    section = data['platforms'].get(_load_run_script().host_os())
    return None if section is None else section['proofs']


def _started(output):
    """The suites a run said it started, in order, off its `Running` lines."""
    return [line[len('Running '):].split(':', 1)[0]
            for line in output.splitlines() if line.startswith('Running ')]


def _ran(root, name='pytest'):
    """The test names the suite's last report holds."""
    path = root / REPORTS_REL / ('%s.xml' % name)
    if not path.exists():
        return []
    return sorted(re.findall(r'<testcase [^>]*name="([^"]+)"',
                             path.read_text(encoding='utf-8')))


# ---------------------------------------------------------------------------
# The command line
# ---------------------------------------------------------------------------


class TestTheCommandLine:
    """A bad invocation exits 2 and says which part was wrong."""

    # purlin: run_script PROOF-1
    def test_no_action_is_refused(self, tmp_path):
        code, output = _run(_project(tmp_path))
        lines = output.splitlines()
        assert code == 2, output
        # The `purlin:` line first, then the usage line, and one of each.
        assert lines[0] == (
            'purlin: name exactly one of --test, --audit and --ci.'), output
        assert lines[1].startswith('Usage: purlin_run.py'), output
        assert [index for index, line in enumerate(lines)
                if line.startswith(('purlin:', 'Usage:'))] == [0, 1], output

    @staticmethod
    def _asked_for_help(tmp_path, flag):
        """Run with `flag` alone. `(exit code, stdout, stderr)`."""
        result = subprocess.run(
            [sys.executable, RUN_SCRIPT, flag], capture_output=True,
            encoding='utf-8', cwd=str(_project(tmp_path)))
        return result.returncode, result.stdout, result.stderr

    def _helped(self, tmp_path, flag):
        code, stdout, stderr = self._asked_for_help(tmp_path, flag)
        assert code == 0, stdout + stderr
        assert stdout.splitlines()[0].startswith('Usage: purlin_run.py'), \
            stdout
        assert not [line for line in (stdout + stderr).splitlines()
                    if line.startswith('purlin:')], stdout + stderr

    # purlin: run_script PROOF-235
    def test_help_prints_the_usage_and_exits_0(self, tmp_path):
        self._helped(tmp_path, '--help')

    # purlin: run_script PROOF-2
    def test_an_unknown_feature_exits_two(self, tmp_path):
        root = _project(tmp_path)
        _spec(root, 'feat')
        code, output = _run(root, '--feature', 'nosuch', '--test')
        assert code == 2
        assert ('purlin: no spec named nosuch under specs/. Run purlin:status '
                'to see the specs this project has.'
                in output.splitlines()), output

    # purlin: run_script PROOF-284
    def test_an_empty_project_root_is_refused_and_nothing_is_written(
            self, tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        before = _purlin_files(root)
        result = subprocess.run(
            [sys.executable, RUN_SCRIPT, '--all', '--test',
             '--project-root', ''],
            capture_output=True, encoding='utf-8', cwd=str(root))
        output = result.stdout + result.stderr
        assert result.returncode == 2, output
        assert ('purlin: --project-root needs a directory, not an empty '
                'value.') in output.splitlines(), output
        assert len(before) == 1 and _purlin_files(root) == before

    # purlin: run_script PROOF-398
    def test_from_report_is_refused_with_a_flag_that_chooses_the_tests(
            self, tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        code, output = _run(root, '--audit', '--from-report', 'out/')
        assert code == 2, output
        assert output.splitlines()[0] == (
            'purlin: --from-report records reports; it cannot run with '
            '--audit.'), output
        code, output = _run(root, '--test', '--all', '--from-report', 'out/')
        assert code == 2, output
        assert output.splitlines()[0] == (
            'purlin: --from-report records reports; it cannot run with '
            '--all.'), output


# ---------------------------------------------------------------------------
# --test, per framework
# ---------------------------------------------------------------------------

class TestTheTestArmRunsEachSuite:
    """`--test` runs each suite the settings name and writes the evidence."""

    # purlin: run_script PROOF-3
    def test_one_passing_marked_test_is_the_one_result_for_this_machine(
            self, tmp_path):
        """The one spec `feat`, one passing test marked with its PROOF-1:
        `--all --test` exits 0 and this machine's section lists exactly
        `PROOF-1` of `RULE-1`, `pass`, under `tests/test_feat.py::test_ok`."""
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        code, output = _run(root, '--all', '--test')
        data = _proofs(root, 'feat')
        assert data is not None, output
        assert _results_alone(data) == [{
            'id': 'PROOF-1', 'rule': 'RULE-1', 'result': 'pass',
                         'env': None, 'manual': False,
                         'test': 'tests/test_feat.py::test_ok'}]
        assert code == 0, output

    # purlin: run_script PROOF-113
    def test_nothing_is_written_under_specs(self, tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')

        def tree():
            return {os.path.relpath(os.path.join(folder, name), str(root)):
                    open(os.path.join(folder, name), 'rb').read()
                    for folder, _dirs, names in os.walk(str(root / 'specs'))
                    for name in names}

        before = tree()
        _run(root, '--all', '--test')
        stray = [name for name in os.listdir(str(root / 'specs' / 'a'))
                 if not name.endswith('.md')]
        assert stray == []
        assert tree() == before

    @staticmethod
    def _sql(tmp_path, *inserts):
        """One marked SQL script that makes a unique email column and runs
        `inserts`. `(exit code, the proof's result, output)`."""
        root = _project(tmp_path, tests=[suites.sql_suite()])
        _spec(root, 'feat')
        (root / 'tests').mkdir()
        (root / 'tests' / 'test_users.sql').write_text(
            '-- purlin: feat PROOF-1\n'
            'CREATE TABLE users (email TEXT UNIQUE);\n'
            + ''.join("INSERT INTO users VALUES ('%s');\n" % email
                      for email in inserts)
            + 'SELECT count(*) FROM users;\n', encoding='utf-8')
        code, output = _run(root, '--all', '--test')
        results = [entry['result'] for entry in _proofs(root, 'feat') or []]
        return code, results, output

    @pytest.mark.skipif(shutil.which('sqlite3') is None,
                        reason='sqlite3 is not installed')
    # purlin: run_script PROOF-155
    def test_a_sql_script_with_a_statement_that_errors_fails(self, tmp_path):
        code, results, output = self._sql(tmp_path, 'a@test.com',
                                          'a@test.com')
        assert results == ['fail'], output
        assert code == 1, output

    # purlin: run_script PROOF-5
    def test_a_failing_test_exits_one_and_records_the_failure(self, tmp_path):
        root = _pytest_project(tmp_path, body=(
            'import pytest\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_no():\n'
            '    assert 1 == 2\n'))
        _spec(root, 'feat')
        code, output = _run(root, '--all', '--test')
        assert code == 1, output
        assert 'evidence missing' not in output, output
        assert output.strip().splitlines()[-1] == (
            '  1 rule to fix: purlin:build'), output
        assert _proofs(root, 'feat')[0]['result'] == 'fail'


# ---------------------------------------------------------------------------
# The two loud failures
# ---------------------------------------------------------------------------

class TestAProjectWithNoMarker:

    # purlin: run_script PROOF-7
    def test_a_suite_with_no_marker_is_not_a_failure(self, tmp_path):
        root = _pytest_project(tmp_path, body='def test_plain():\n    pass\n')
        _spec(root, 'feat')
        code, output = _run(root, '--all', '--test')
        # Nothing was marked, so nothing went missing: the status table is
        # what says the rule has no test.
        assert '1 · 1 no test' in output, output
        assert 'evidence missing' not in output, output
        # The rule has no test, so the summary says it does not pass and
        # what to do; no test failed, so the run exits 0.
        assert output.strip().splitlines()[-3:] == [
            '1 rule. 0 pass their tests.', 'Left to do:',
            '  1 rule to write a test for: purlin:build'], output
        assert code == 0, output


class TestLoudFailureB:
    """A marker sits in a test source and this run produced no entry for it."""

    # purlin: run_script PROOF-244
    def test_one_marker_with_no_result_names_the_check_to_make(
            self, tmp_path):
        root = _pytest_project(tmp_path, body=(
            'import pytest\n\n'
            '# purlin: feat PROOF-1\n'
            '@pytest.mark.skip(reason="no tool here")\n'
            'def test_skipped():\n'
            '    assert True\n'))
        _spec(root, 'feat')
        code, output = _run(root, '--all', '--test')
        assert code == 1, output
        assert ('feat PROOF-1 (RULE-1): evidence missing. The test at '
                'tests/test_feat.py:3 has no result. Check that it ran and '
                'was not skipped, then run purlin:test.'
                in output.splitlines()), output

    # purlin: run_script PROOF-9
    def test_a_marker_for_an_unselected_feature_is_not_named(self, tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        _spec(root, 'other')
        (root / 'tests' / 'test_other.py').write_text(
            'import pytest\n\n'
            '# purlin: other PROOF-1\n'
            '@pytest.mark.skip(reason="no tool here")\n'
            'def test_skipped():\n'
            '    assert True\n', encoding='utf-8')
        code, output = _run(root, '--feature', 'feat', '--test')
        assert 'other PROOF-1' not in output
        assert 'evidence missing' not in output, output
        # `other` was not run, so the summary leaves it to test; nothing
        # about it was reported as missing, and the test the run did run
        # passed, so it exits 0.
        assert output.strip().splitlines()[-3:] == [
            '2 rules. 1 passes its tests.', 'Left to do:',
            '  1 rule to test: purlin:test'], output
        assert code == 0, output

    # purlin: run_script PROOF-274
    def test_an_anchor_test_with_nothing_to_check_is_not_missing(
            self, tmp_path):
        root = _pytest_project(tmp_path, body=(
            'import pytest\n\n'
            '# purlin: shared PROOF-1\n'
            'def test_every_screen_has_a_title():\n'
            '    pytest.skip("nothing to check: this project has no '
            'screens")\n'))
        (root / 'specs' / '_anchors').mkdir()
        (root / 'specs' / '_anchors' / 'shared.md').write_text(
            '# Anchor: shared\n\n## Rules\n\n- RULE-1: every screen has a '
            'title\n\n## Proof\n\n- PROOF-1 (RULE-1): each screen in the '
            'project shows a title\n', encoding='utf-8')
        code, output = _run(root, '--all', '--test')
        assert 'evidence missing' not in output, output
        assert 'has no result' not in output, output
        assert code == 0, output


class TestATestCommentToCorrect:

    # purlin: run_script PROOF-271
    def test_a_reworded_proof_is_named_straight_after_markers_before_ran(
            self, tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        _git_repo(root)
        spec = root / 'specs' / 'a' / 'feat.md'
        spec.write_text(spec.read_text(encoding='utf-8').replace(
            'observe thing', 'observe the thing'), encoding='utf-8')
        _git(root, 'commit', '-q', '-am', 'reword feat PROOF-1')
        code, output = _run(root, '--all', '--test')
        lines = output.splitlines()
        markers = next(index for index, line in enumerate(lines)
                       if line.startswith('Markers: '))
        named = [index for index, line in enumerate(lines) if line.startswith(
            'feat PROOF-1 (RULE-1): test comment to correct. "observe thing" '
            'became "observe the thing" after tests/test_feat.py:3 last '
            'changed (') and line.endswith('). Run purlin:build feat.')]
        # The run's own line, straight after `Markers:`. The status the run
        # ends on names the comment again further down, so a line anywhere
        # after `Markers:` would not show the run printed one.
        assert named and named[0] == markers + 1, output
        # Before the suite's own closing line, which is printed once.
        ran = [index for index, line in enumerate(lines)
               if line == 'Ran pytest on 1 feature.']
        assert len(ran) == 1 and named[0] < ran[0], output
        assert code == 0, output


# ---------------------------------------------------------------------------
# Proofs another operating system owns
# ---------------------------------------------------------------------------

class TestEnvScopedProofs:
    """`@env` for another operating system is listed, never run, never missing."""

    def _other_os(self):
        """Windows here, and macOS on Windows, the system its proof names."""
        return 'windows' if not sys.platform.startswith('win') else 'macos'

    SKIPPED_HERE = (
        'import pytest\n\n'
        '# purlin: feat PROOF-1\n'
        'def test_ok():\n'
        '    assert True\n\n'
        '# purlin: feat PROOF-2\n'
        '@pytest.mark.skip(reason="wrong host")\n'
        'def test_elsewhere():\n'
        '    assert True\n')

    # purlin: run_script PROOF-10
    def test_a_foreign_env_proof_is_listed_as_needing_its_os(self, tmp_path):
        words = {'windows': 'Windows', 'macos': 'macOS',
                 'linux': 'Linux/Unix'}
        purlin_run = _load_run_script()
        here = purlin_run.host_os()
        others = sorted(set(words) - {here})
        assert len(others) == 2 and self._other_os() in others
        # Each system that is not this machine's, named in its own words.
        for other in others:
            root = _pytest_project(tmp_path / other, body=self.SKIPPED_HERE)
            _spec(root, 'feat', proofs=(
                ('PROOF-1', 'RULE-1', ''),
                ('PROOF-2', 'RULE-1', ' @env(%s)' % other)))
            code, output = _run(root, '--all', '--test')
            assert ('%s: proofs not run here. 1 proof needs it, and this '
                    'machine is %s. Run purlin:test on %s.'
                    % (words[other], words[here], words[other])
                    in output.splitlines()), output
            assert 'evidence missing' not in output, output
            assert [(entry['id'], entry['result'])
                    for entry in _proofs(root, 'feat')] == [
                ('PROOF-1', 'pass'), ('PROOF-2', 'not run')], output
            cell = _rule(root, 'feat', 'RULE-1')['cells']['passed']
            assert cell['platforms'][here]['word'] == 'passed', cell

    # purlin: run_script PROOF-115
    def test_an_env_proof_for_this_os_is_run_normally(self, tmp_path):
        purlin_run = _load_run_script()
        here = purlin_run.host_os()
        root = _pytest_project(tmp_path)
        _spec(root, 'feat', proofs=(('PROOF-1', 'RULE-1', ' @env(%s)' % here),))
        code, output = _run(root, '--all', '--test')
        assert not [line for line in output.splitlines()
                    if 'proofs not run here' in line
                    or re.search(r'\d+ proofs? needs? ', line)], output
        assert _proofs(root, 'feat') is not None, output
        assert [(entry['id'], entry['result'], entry['env'])
                for entry in _proofs(root, 'feat')] == [
            ('PROOF-1', 'pass', here)], output
        assert code == 0, output


# ---------------------------------------------------------------------------
# The state table and the next step
# ---------------------------------------------------------------------------

class TestEveryRunEndsOnTheSummary:

    # purlin: run_script PROOF-103
    def test_a_run_over_one_feature_answers_for_the_project(self, tmp_path):
        """`--feature feat --test` over two specs of one rule each, `feat`'s
        test passing and `other`'s rule with none, counts both rules."""
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        _spec(root, 'other')
        code, output = _run(root, '--feature', 'feat', '--test')
        assert output.strip().splitlines()[-3:] == [
            '2 rules. 1 passes its tests.', 'Left to do:',
            '  1 rule to write a test for: purlin:build'], output
        assert code == 0, output

    # purlin: run_script PROOF-105
    def test_a_failing_rule_is_left_to_fix(self, tmp_path):
        root = _pytest_project(tmp_path, body=(
            '# purlin: feat PROOF-1\n'
            'def test_ok():\n'
            '    assert 1 == 2\n'))
        _spec(root, 'feat')
        code, output = _run(root, '--all', '--test')
        assert output.strip().splitlines()[-3:] == [
            '1 rule. 0 pass their tests.', 'Left to do:',
            '  1 rule to fix: purlin:build'], output
        assert code == 1, output

    # purlin: run_script PROOF-222
    def test_a_file_not_yet_written_is_named_and_the_tests_still_run(
            self, tmp_path):
        root = _pytest_project(tmp_path, body=(
            '# purlin: login PROOF-1\n'
            'def test_login():\n'
            '    assert True\n'))
        (root / 'src').mkdir()
        (root / 'src' / 'login.py').write_text('VALUE = 1\n',
                                               encoding='utf-8')
        _spec(root, 'login', scope='src/login.py, src/gone.py')
        _git_repo(root)
        code, output = _run(root, '--all', '--test')
        lines = output.splitlines()
        assert ('login: spec ahead of its code. src/gone.py is not written '
                'yet. Run purlin:build login, or purlin:spec login to correct '
                'the path.') in lines, output
        assert _started(output) == ['pytest'], output
        assert _results_alone(_proofs(root, 'login')) == [{
            'id': 'PROOF-1', 'rule': 'RULE-1', 'result': 'pass', 'env': None,
            'manual': False, 'test': 'tests/test_feat.py::test_login'}], output
        assert code == 0, output


# ---------------------------------------------------------------------------
# The evidence, the audit and the `--ci` run
# ---------------------------------------------------------------------------

def _load_run_script():
    """The run script as a module, with its own sys.path set up."""
    for path in (os.path.join(REPO, 'scripts', 'run'),
                 os.path.join(REPO, 'scripts', 'mcp')):
        if path not in sys.path:
            sys.path.insert(0, path)
    import purlin_run

    return purlin_run


def _evidence(root, feature='feat', source='local'):
    path = root / '.purlin' / 'evidence' / source / ('%s.json' % feature)
    return json.loads(path.read_text(encoding='utf-8'))


@pytest.fixture
def evidence_run():
    """Run the script in this process, so a test reads what it printed
    through `capsys`. The exit code."""

    def go(root, *args):
        purlin_run = _load_run_script()
        return purlin_run.main(['--project-root', str(root)] + list(args))

    return go


class TestTheCiArmWritesItsSection:
    """A `--ci` run writes its own operating system's section under `ci/`."""

    @staticmethod
    def _ci(tmp_path):
        """A git checkout of `feat`, its one proof tagged for this
        machine's system and its test passing."""
        root = _pytest_project(tmp_path)
        _spec(root, 'feat', proofs=TAGGED_HERE)
        _git_repo(root)
        return root

    # purlin: run_script PROOF-12
    def test_the_ci_arm_writes_its_section_and_commits_nothing(
            self, tmp_path, evidence_run, capsys):
        root = self._ci(tmp_path)
        head = _head(root)
        code = evidence_run(root, '--all', '--ci')
        output = capsys.readouterr().out
        data = _evidence(root, source='ci')
        assert list(data['platforms']) == [HERE_OS]
        section = data['platforms'][HERE_OS]
        assert platform.node()
        assert section['machine'] == platform.node(), section
        assert section['rules'] == {'RULE-1': 'passed'}
        assert ('Evidence written to .purlin/evidence/ci/feat.json.'
                in output.splitlines()), output
        assert not (root / '.purlin' / 'evidence' / 'local').exists()
        assert _head(root) == head, 'the run made a commit'
        assert code == 0, output

    # purlin: run_script PROOF-117
    def test_another_systems_section_is_left_and_this_hosts_is_added(
            self, tmp_path, evidence_run, capsys):
        root = self._ci(tmp_path)
        other = 'windows' if HERE_OS != 'windows' else 'linux'
        theirs = {'commit': 'b' * 40, 'dirty': False,
                  'at': '2026-09-01T00:00:00Z', 'runner': 'runner',
                  'email': 'runner@example.com', 'machine': 'build-7',
                  'fingerprint': {'spec': 's', 'code': 'c', 'tests': 't'},
                  'rules': {'RULE-1': 'passed'}, 'proofs': []}
        path = root / '.purlin' / 'evidence' / 'ci' / 'feat.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({
            'schema': purlin_evidence.SCHEMA, 'feature': 'feat',
            'source': 'ci', 'spec': 'specs/feat.md',
            'platforms': {other: theirs}}), encoding='utf-8')
        evidence_run(root, '--all', '--ci')
        output = capsys.readouterr().out
        platforms = _evidence(root, source='ci')['platforms']
        assert sorted(platforms) == sorted([HERE_OS, other]), output
        assert platforms[other] == theirs, platforms[other]
        # The section added is this machine's own: its host name, not the
        # other section's.
        assert platform.node() and platform.node() != theirs['machine']
        assert platforms[HERE_OS]['machine'] == platform.node(), platforms
        assert platforms[HERE_OS]['rules'] == {'RULE-1': 'passed'}, platforms

    # purlin: run_script PROOF-209
    def test_an_untagged_test_that_fails_beside_a_tagged_one_does_not_fail_it(
            self, tmp_path, evidence_run, capsys):
        """`feat`'s PROOF-1 (RULE-1) carries no tag and its test fails;
        PROOF-2 (RULE-2) is tagged for this machine's system and its test,
        in the same file, passes."""
        root = _pytest_project(tmp_path, body=(
            'import pytest\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_untagged():\n'
            '    assert 1 == 2\n\n'
            '# purlin: feat PROOF-2\n'
            'def test_tagged():\n'
            '    assert True\n'))
        _spec(root, 'feat', rules=2, proofs=(
            ('PROOF-1', 'RULE-1', ''),
            ('PROOF-2', 'RULE-2', ' @env(%s)' % HERE_OS)))
        _git_repo(root)
        code = evidence_run(root, '--all', '--ci')
        assert code == 0, capsys.readouterr().out

    # purlin: run_script PROOF-283
    def test_a_tagged_test_that_fails_exits_1_and_is_written_as_failed(
            self, tmp_path, evidence_run, capsys):
        root = _pytest_project(tmp_path, body=(
            'import pytest\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_untagged():\n'
            '    assert True\n\n'
            '# purlin: feat PROOF-2\n'
            'def test_tagged():\n'
            '    assert 1 == 2\n'))
        _spec(root, 'feat', proofs=(
            ('PROOF-1', 'RULE-1', ''),
            ('PROOF-2', 'RULE-1', ' @env(%s)' % HERE_OS)))
        _git_repo(root)
        code = evidence_run(root, '--all', '--ci')
        output = capsys.readouterr().out
        assert code == 1, output
        section = _evidence(root, source='ci')['platforms'][HERE_OS]
        assert [(entry['id'], entry['result'])
                for entry in section['proofs']] == [('PROOF-2', 'fail')]
        assert section['rules'] == {'RULE-1': 'failed'}, section


class TestWhereEachArmWrites:

    # purlin: run_script PROOF-17
    def test_a_test_run_writes_nothing_under_ci(
            self, tmp_path, evidence_run, capsys):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        _git_repo(root)
        evidence_run(root, '--all', '--test', '--commit')
        output = capsys.readouterr().out
        assert 'Evidence committed.' in output.splitlines(), output
        assert not (root / '.purlin' / 'evidence' / 'ci').exists()

    # purlin: run_script PROOF-102
    def test_a_ci_run_calls_no_model_and_writes_no_audit(
            self, tmp_path, evidence_run, claude, capsys):
        _install, directory = claude
        root = _pytest_project(tmp_path)
        _spec(root, 'feat', proofs=TAGGED_HERE)
        code = evidence_run(root, '--all', '--ci')
        output = capsys.readouterr().out
        assert code == 0, output
        assert fake_claude.calls(directory) == []
        assert 'audit' not in _evidence(root, source='ci')


# ---------------------------------------------------------------------------
# The audit's exit code
# ---------------------------------------------------------------------------

class TestTheAuditExitCode:
    """Nothing the audit found makes it exit 1: only the tests set the code."""

    # purlin: run_script PROOF-109
    def test_a_failing_test_is_left_to_fix(self, tmp_path, evidence_run,
                                           claude, capsys):
        # `--audit` as the proof gives it, with no feature named and no
        # `--all`, and then over every feature: each ends the same way.
        for flags in (('--audit',), ('--all', '--audit')):
            root = _pytest_project(tmp_path / flags[0].strip('-'), body=(
                'import pytest\n\n'
                '# purlin: feat PROOF-1\n'
                'def test_bad():\n'
                '    assert 1 == 2\n'))
            _spec(root, 'feat')
            code = evidence_run(root, *flags)
            output = capsys.readouterr().out
            assert output.strip().splitlines()[-1] == (
                '  1 rule to fix: purlin:build'), (flags, output)
            assert code == 1, (flags, output)

    # purlin: run_script PROOF-87
    def test_a_test_with_no_assertion_is_left_to_strengthen(
            self, tmp_path, evidence_run, claude, capsys):
        root = _pytest_project(tmp_path, body=(
            'import pytest\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_ok():\n'
            '    total = 1 + 1\n'))
        _spec(root, 'feat')
        code = evidence_run(root, '--all', '--audit')
        output = capsys.readouterr().out
        assert output.strip().splitlines()[-1] == (
            '  1 rule to strengthen: purlin:build'), output
        assert code == 0, output


# ---------------------------------------------------------------------------
# The pieces the run script owns, read directly
# ---------------------------------------------------------------------------

class TestTheEvidenceMeetsThePassedCell:
    """The walk from a test run to the passed cell, run for real against a git
    checkout.

    The evidence a run wrote meets the passed cell while its fingerprint is
    the one taken now. A person's own run is read like any other: it goes
    out of date when the scoped code, the spec or the tests change, whether
    or not the evidence was committed.
    """

    def _with_evidence(self, tmp_path, commit=True):
        root = _pytest_project(tmp_path)
        (root / 'src').mkdir()
        (root / 'src' / 'feat.py').write_text('VALUE = 2\n', encoding='utf-8')
        _spec(root, 'feat')
        _git_repo(root)
        seen = _head(root)
        args = ['--all', '--test'] + (['--commit'] if commit else [])
        code, out = _run(root, *args)
        assert code == 0, out
        return root, seen

    def _after_a_code_change(self, tmp_path, committed):
        """Committed evidence, then the scoped file changed, and committed
        when `committed`. `(root, the sha the run started on)`."""
        root, seen = self._with_evidence(tmp_path)
        (root / 'src' / 'feat.py').write_text('VALUE = 3\n', encoding='utf-8')
        if committed:
            _git(root, 'add', '-A')
            _git(root, 'commit', '-q', '-m', 'change the scoped code')
        return root, seen

    # purlin: run_script PROOF-163
    def test_a_code_change_not_committed_leaves_the_cell_out_of_date(
            self, tmp_path):
        root, seen = self._after_a_code_change(tmp_path, committed=False)
        rule = _rule(root, 'feat', 'RULE-1')
        cell = rule['cells']['passed']
        assert cell['word'] == 'out of date', cell
        assert cell['reasons'] == ['code changed since %s' % seen[:7]], cell
        assert rule['flags']['out_of_date'] is True, rule

    # purlin: run_script PROOF-165
    def test_the_next_run_clears_out_of_date(self, tmp_path):
        """After `--all --test --commit` and a change to `src/feat.py`, left
        uncommitted, a further `--all --test` reads `passed` again."""
        root, _seen = self._after_a_code_change(tmp_path, committed=False)
        code, out = _run(root, '--all', '--test')
        assert code == 0, out
        assert _passed_word(root, 'feat', 'RULE-1') == 'passed'

    # purlin: run_script PROOF-166
    def test_a_spec_edit_leaves_the_cell_out_of_date(self, tmp_path):
        root, seen = self._with_evidence(tmp_path, commit=False)
        spec = root / 'specs' / 'a' / 'feat.md'
        spec.write_text(spec.read_text(encoding='utf-8').replace(
            'the software does thing 1', 'the software does thing one'),
            encoding='utf-8')
        cell = _rule(root, 'feat', 'RULE-1')['cells']['passed']
        assert cell['word'] == 'out of date', cell
        assert cell['reasons'] == ['spec changed since %s' % seen[:7]], cell


class TestTheConsoleCodecNeverEndsTheRun:
    """A Windows console hands Python cp1252, which encodes none of the glyphs.

    The first status table would then end the run with `UnicodeEncodeError:
    'charmap' codec can't encode characters`. The run script reconfigures both
    streams to UTF-8 before it prints anything.
    """

    # purlin: run_script PROOF-57
    # purlin: run_script PROOF-229
    def test_a_cp1252_console_gets_the_glyphs_and_no_traceback(self, tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        # On Windows the default is the real one: Python writes to a pipe in
        # the system's own code page, cp1252 on a Western install, unless
        # it is told otherwise. Elsewhere cp1252 is forced.
        environment = dict(os.environ)
        if os.name == 'nt':
            for name in ('PYTHONIOENCODING', 'PYTHONUTF8'):
                environment.pop(name, None)
        else:
            environment['PYTHONIOENCODING'] = 'cp1252'
        result = subprocess.run(
            [sys.executable, RUN_SCRIPT, '--project-root', str(root),
             '--all', '--test'],
            capture_output=True, encoding='utf-8', errors='replace',
            cwd=str(root), env=environment)
        output = result.stdout + result.stderr
        assert 'Traceback' not in output, output
        assert 'UnicodeEncodeError' not in output, output
        assert '\u2500' in output, output
        assert result.returncode == 0, output


def _tail(output, suite):
    """The lines a run printed between a suite's tail heading and its end."""
    lines = output.splitlines()
    start = lines.index('--- %s output (last 60 lines) ---' % suite)
    return lines[start + 1:lines.index('--- end of %s output ---' % suite)]


def _hundred_lines(tmp_path):
    """A project whose one shell test prints `line 1` to `line 100` and
    fails, its proof tagged for this machine's system."""
    root = _project(tmp_path, tests=[suites.shell_suite()])
    _spec(root, 'feat', proofs=TAGGED_HERE)
    (root / 'tests').mkdir()
    _script(root / 'tests' / 'long.test.sh',
            '# purlin: feat PROOF-1\n'
            'for n in $(seq 1 100); do echo "line $n"; done\nexit 1\n')
    return root


class TestAFailingSuiteStatesItsReason:
    """Everything a suite prints is captured, and a job log never shows it.

    A suite that exits 1, or is killed at the cap, would otherwise say nothing
    in a pipeline's job log: its output goes to `.purlin/runtime/run.log`, on a
    machine that is thrown away. The tail goes to stdout as soon as the suite
    fails.
    """

    # purlin: run_script PROOF-58
    def test_a_failing_arm_prints_its_tail_before_the_table(self, tmp_path):
        root = _pytest_project(tmp_path, body=(
            'import pytest\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_bad():\n'
            '    assert 1 == 2\n'))
        _spec(root, 'feat')
        code, output = _run(root, '--all', '--test')
        assert code == 1, output
        lines = output.splitlines()
        heading = '--- pytest output (last 60 lines) ---'
        end = '--- end of pytest output ---'
        status = next(index for index, line in enumerate(lines)
                      if line.startswith('Purlin status:'))
        assert lines.index(heading) < lines.index(end) < status, output
        assert any(line.startswith('1 failed')
                   for line in _tail(output, 'pytest')), output

    # purlin: run_script PROOF-242
    def test_a_killed_suite_names_the_longer_limit_to_run(self, tmp_path):
        root = _pytest_project(tmp_path, body=(
            'import time\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_slow():\n'
            '    time.sleep(5)\n'))
        _spec(root, 'feat')
        code, output = _run(root, '--all', '--test', '--arm-timeout', '1')
        assert code == 1, output
        assert ('pytest suite: evidence missing. It timed out after 1 s. Run '
                'purlin:test --arm-timeout <seconds>.'
                in output.splitlines()), output

    # purlin: run_script PROOF-171
    def test_ci_keeps_every_line_past_sixty_in_the_log(
            self, tmp_path, evidence_run, capsys):
        root = _hundred_lines(tmp_path)
        evidence_run(root, '--all', '--ci')
        capsys.readouterr()
        lines = (root / '.purlin' / 'runtime' / 'run.log').read_text(
            encoding='utf-8').splitlines()
        assert [line for line in lines if line.startswith('line ')] == [
            'line %d' % n for n in range(1, 101)]


# ---------------------------------------------------------------------------
# A run covers what the change touched
# ---------------------------------------------------------------------------

def _touched_project(tmp_path, names=('login', 'export')):
    """A committed checkout of features that each own one source file and
    one test file, run once with `--commit` so every feature has evidence.

    Returns `(root, sha)`, where `sha` is the commit that first run started
    on.
    """
    root = _pytest_project(tmp_path, body='')
    (root / 'tests' / 'test_feat.py').unlink()
    # What `purlin:init` has git ignore, so a run leaves nothing uncommitted
    # and its results are ones a sign-off counts.
    (root / '.gitignore').write_text(suites.ignored() + '.pytest_cache/\n',
                                     encoding='utf-8')
    (root / 'src').mkdir()
    for name in names:
        (root / 'src' / ('%s.py' % name)).write_text(
            'VALUE = 1\n', encoding='utf-8')
        (root / 'tests' / ('test_%s.py' % name)).write_text(
            'import pytest\n\n'
            '# purlin: %s PROOF-1\n'
            'def test_%s():\n'
            '    assert True\n' % (name, name), encoding='utf-8')
        _spec(root, name, scope='src/%s.py' % name)
    _git_repo(root)
    sha = _head(root)
    _code, output = _run(root, '--test', '--commit')
    assert 'Evidence committed.' in output, output
    return root, sha


def _selection(output):
    """`{feature: reasons}` off the `Selected` line, or None when there is none."""
    for line in output.splitlines():
        if line.startswith('Selected '):
            listed = line.split(': ', 1)[1].rstrip('.')
            return dict(re.findall(r'(\w+) \(([^)]*)\)', listed))
    return None


def _file(root, rel):
    return (root / rel).read_bytes()


@pytest.fixture(scope='module')
def twelve_features(tmp_path_factory):
    """Twelve features, `f01` to `f12`, with committed evidence; `f01`'s
    source file changes and a `--test` with no feature named runs. `(sha the
    evidence was taken on, exit code, output)`."""
    names = tuple('f%02d' % index for index in range(1, 13))
    root, sha = _touched_project(tmp_path_factory.mktemp('twelve'),
                                 names=names)
    (root / 'src' / 'f01.py').write_text('VALUE = 2\n', encoding='utf-8')
    code, output = _run(root, '--test')
    return sha, code, output


class TestARunCoversWhatTheChangeTouched:
    """With no feature named, a run runs the features its change touched."""

    @staticmethod
    def _login_after_a_code_change(tmp_path):
        """`src/login.py` changed after committed evidence, then a `--test`
        with no feature named. `(root, sha, export's evidence before, code,
        output)`."""
        root, sha = _touched_project(tmp_path)
        export = _file(root, '.purlin/evidence/local/export.json')
        (root / 'src' / 'login.py').write_text('VALUE = 2\n', encoding='utf-8')
        code, output = _run(root, '--test')
        return root, sha, export, code, output

    # purlin: run_script PROOF-88
    def test_a_code_edit_selects_and_runs_alone_the_feature_that_covers_it(
            self, tmp_path):
        root, sha, export, code, output = self._login_after_a_code_change(tmp_path)
        assert code == 0, output
        assert _selection(output) == {
            'login': 'code changed since %s' % sha[:7]}, output
        # Selected alone is run alone: login's one test and no other.
        assert _ran(root) == ['test_login'], output
        assert 'Ran pytest on 1 feature.' in output.splitlines(), output
        assert _file(root, '.purlin/evidence/local/export.json') == export

    # purlin: run_script PROOF-89
    def test_a_spec_edit_selects_its_feature(self, tmp_path):
        root, sha = _touched_project(tmp_path)
        login = _file(root, '.purlin/evidence/local/login.json')
        spec = root / 'specs' / 'a' / 'export.md'
        spec.write_text(spec.read_text(encoding='utf-8').replace(
            'does thing 1', 'does thing one'), encoding='utf-8')
        code, output = _run(root, '--test')
        assert code == 0, output
        assert _selection(output) == {
            'export': 'spec changed since %s' % sha[:7]}, output
        # Selected alone is run alone: export's one test and no other, and
        # login's evidence is left byte for byte.
        assert _ran(root) == ['test_export'], output
        assert 'Ran pytest on 1 feature.' in output.splitlines(), output
        assert _file(root, '.purlin/evidence/local/login.json') == login

    # purlin: run_script PROOF-90
    def test_an_edit_anywhere_in_the_project_selects_the_anchor(
            self, tmp_path):
        root, _sha = _touched_project(tmp_path, names=('export', 'solo'))
        anchors = root / 'specs' / '_anchors'
        anchors.mkdir()
        (anchors / 'shared.md').write_text(
            '# Anchor: shared\n\n## Rules\n\n- RULE-1: every answer is JSON\n'
            '\n## Proof\n\n- PROOF-1 (RULE-1): an answer parses as JSON\n',
            encoding='utf-8')
        (root / 'tests' / 'test_shared.py').write_text(
            'import pytest\n\n'
            '# purlin: shared PROOF-1\n'
            'def test_shared():\n'
            '    assert True\n', encoding='utf-8')
        # What a run writes and git does not track, as setup ignores it.
        (root / '.gitignore').write_text(
            '.purlin/runtime/\n/purlin-report.html\n__pycache__/\n',
            encoding='utf-8')
        _git(root, 'add', '-A')
        _git(root, 'commit', '-q', '-m', 'the anchor shared')
        _run(root, '--test', '--commit')
        assert _selection(_run(root, '--test')[1]) is None
        export = _file(root, '.purlin/evidence/local/export.json')
        (root / 'src' / 'solo.py').write_text('VALUE = 2\n', encoding='utf-8')
        _code, output = _run(root, '--test')
        chosen = _selection(output)
        assert sorted(chosen or ()) == ['shared', 'solo'], output
        assert chosen['shared'].startswith('code changed since '), output
        # Not `export`: its test is not run and its evidence is left byte
        # for byte. The two selected are the two that run.
        assert _ran(root) == ['test_shared', 'test_solo'], output
        assert _file(root, '.purlin/evidence/local/export.json') == export

    # purlin: run_script PROOF-91
    def test_a_feature_with_no_evidence_is_selected_and_run_alone(
            self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        (root / 'src' / 'invoice.py').write_text('VALUE = 1\n',
                                                 encoding='utf-8')
        (root / 'tests' / 'test_invoice.py').write_text(
            'import pytest\n\n'
            '# purlin: invoice PROOF-1\n'
            'def test_invoice():\n    assert True\n', encoding='utf-8')
        _spec(root, 'invoice', scope='src/invoice.py')
        _git(root, 'add', '-A')
        _git(root, 'commit', '-q', '-m', 'invoice')
        code, output = _run(root, '--test')
        assert code == 0, output
        # This machine's system as a person reads it, off the machine.
        system = {'Darwin': 'macOS', 'Windows': 'Windows'}.get(
            platform.system(), 'Linux/Unix')
        assert _selection(output) == {
            'invoice': 'no run on %s yet' % system}, output
        # Selected alone is run alone: invoice's one test and no other.
        assert _ran(root) == ['test_invoice'], output
        assert 'Ran pytest on 1 feature.' in output.splitlines(), output
        assert ('Skipped 2 features whose spec, code and tests match their '
                'evidence: export, login. purlin:test --clean runs them too.'
                in output.splitlines()), output

    @staticmethod
    def _untracked_under_login(tmp_path):
        """`login` scopes `src/auth/` too, committed and current; then
        `src/auth/token.py` is written and not added. `(root, sha)`."""
        root, sha = _touched_project(tmp_path)
        # Naming a directory that holds no file yet leaves the fingerprint
        # as it was, so the section the first run wrote stands.
        _spec(root, 'login', scope='src/login.py, src/auth/')
        _git(root, 'add', '-A')
        _git(root, 'commit', '-q', '-m', 'login covers src/auth/')
        assert 'Nothing to run' in _run(root, '--test')[1]
        (root / 'src' / 'auth').mkdir()
        (root / 'src' / 'auth' / 'token.py').write_text('KEY = 1\n',
                                                        encoding='utf-8')
        return root, sha

    # purlin: run_script PROOF-93
    def test_an_untracked_helper_beside_the_tests_selects_them_and_is_named(
            self, tmp_path):
        root, sha = _touched_project(tmp_path)
        (root / 'tests' / 'helper.py').write_text('KEY = 1\n',
                                                  encoding='utf-8')
        code, output = _run(root, '--test')
        assert code == 0, output
        assert _selection(output) == {
            'export': 'a file is not tracked',
            'login': 'a file is not tracked'}, output
        assert ('tests/helper.py is beside the tests of export and login and '
                'is not tracked, so its content is not part of the evidence.'
                ) in output.splitlines(), output

    # purlin: run_script PROOF-290
    def test_an_untracked_file_runs_its_feature_alone(self, tmp_path):
        root, _sha = self._untracked_under_login(tmp_path)
        _code, output = _run(root, '--test')
        assert 'Ran pytest on 1 feature.' in output.splitlines(), output
        # Run alone: the report holds login's one test and no other.
        assert _ran(root) == ['test_login'], output
        assert 'Nothing to run' in _run(root, '--test')[1]

    # purlin: run_script PROOF-291
    def test_a_result_left_to_test_selects_its_feature(
            self, tmp_path, monkeypatch):
        root, _sha = _touched_project(tmp_path)
        # The suite's command names its Python through the environment, so
        # one committed command can meet a Python that starts no test.
        suite = suites.pytest_suite()
        suite['run'] = suite['run'].replace(suites.PYTHON, '"$TEST_PYTHON"')
        _config(root, tests=[suite])
        monkeypatch.setenv('TEST_PYTHON', sys.executable)
        # The settings edit outdates no result: the run commits it alone.
        _code, output = _run(root, '--test', '--commit')
        assert 'Nothing to run' in output, output
        assert 'Nothing to run' in _run(root, '--test')[1]
        # `src/login.py` changes and the test tool does not start: login's
        # one result is recorded as not run, and so is export's, which the
        # same suite runs; both are committed.
        (root / 'src' / 'login.py').write_text('VALUE = 2\n', encoding='utf-8')
        monkeypatch.setenv('TEST_PYTHON', 'false')
        code, output = _run(root, '--test', '--commit')
        assert code == 1, output
        assert 'Evidence committed.' in output, output
        assert _passed_word(root, 'login', 'RULE-1') == 'out of date'
        assert '  2 rules to test: purlin:test' in output.splitlines(), output
        # The test tool starts again, and nothing else has changed.
        monkeypatch.setenv('TEST_PYTHON', sys.executable)
        code, output = _run(root, '--test')
        lines = output.splitlines()
        assert ('Selected 2 of 2 features: export (1 rule to test), login '
                '(1 rule to test).') in lines, output
        assert not any(line.startswith('Nothing to run') for line in lines), \
            output
        assert 'Ran pytest on 2 features.' in lines, output
        assert _ran(root) == ['test_export', 'test_login'], output
        assert code == 0, output
        assert _passed_word(root, 'login', 'RULE-1') == 'passed'

    # purlin: run_script PROOF-94
    def test_the_selected_line_comes_before_the_suite_runs(
            self, twelve_features):
        sha, code, output = twelve_features
        assert code == 0, output
        lines = output.splitlines()
        selected = ('Selected 1 of 12 features: f01 (code changed since %s).'
                    % sha[:7])
        assert selected in lines, output
        assert lines.index(selected) < next(
            index for index, line in enumerate(lines)
            if line.startswith('Running pytest: ')), output

    # purlin: run_script PROOF-95
    def test_nothing_changed_starts_no_suite_and_ends_on_the_sign_off(
            self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        before = {name: _file(root, '.purlin/evidence/local/%s.json' % name)
                  for name in ('login', 'export')}
        code, output = _run(root, '--test')
        assert code == 0, output
        assert ("Nothing to run: every feature's spec, code and tests match "
                'its evidence. purlin:test --clean runs them anyway.'
                in output.splitlines()), output
        assert [line for line in output.splitlines()
                if line.startswith(('Selected', 'Running '))] == [], output
        assert {name: _file(root, '.purlin/evidence/local/%s.json' % name)
                for name in ('login', 'export')} == before
        assert [line for line in output.splitlines() if line.strip()][-1] == (
            'Every rule passes its tests on the committed evidence. Optional: '
            'sign this version with purlin:sign'), output

    # purlin: run_script PROOF-96
    def test_commit_with_nothing_to_run_commits_the_last_run(self, tmp_path):
        """A committed change to `src/login.py`, run with `--test` and its
        evidence left uncommitted, then `--test --commit` with nothing
        changed: `purlin: evidence at <sha7>` for the commit the run started
        on, and nothing under `.purlin/evidence` left uncommitted."""
        root, _sha = _touched_project(tmp_path)
        (root / 'src' / 'login.py').write_text('VALUE = 2\n', encoding='utf-8')
        _git(root, 'add', '-A')
        _git(root, 'commit', '-q', '-m', 'change login')
        _run(root, '--test')
        head = _head(root)
        code, output = _run(root, '--test', '--commit')
        assert code == 0, output
        assert 'Nothing to run' in output, output
        assert 'Evidence committed.' in output, output
        subject = _git(root, 'log', '-1', '--format=%s').strip()
        assert subject == 'purlin: evidence at %s' % head[:7], subject
        assert _git(root, 'status', '--porcelain', '--',
                    '.purlin/evidence').strip() == ''

    @staticmethod
    def _two_shell_scripts(tmp_path):
        """One shell suite over two scripts, one marked for `login` and one
        for `export`, each writing its feature's name to `ran.txt`."""
        root = _project(tmp_path, tests=[suites.shell_suite()])
        for name in ('login', 'export'):
            _spec(root, name)
            _script(root / ('%s.test.sh' % name),
                    '# purlin: %s PROOF-1\necho %s >> ran.txt\n' % (name, name))
        return root

    # purlin: run_script PROOF-191
    def test_a_named_feature_runs_only_its_test_files(self, tmp_path):
        root = self._two_shell_scripts(tmp_path)
        code, output = _run(root, '--feature', 'login', '--test')
        assert code == 0, output
        assert (root / 'ran.txt').read_text(encoding='utf-8').split() == [
            'login'], output

    # purlin: run_script PROOF-193
    def test_a_suite_with_none_of_the_features_tests_is_not_started(
            self, tmp_path):
        """Two shell suites, `logins` and `exports`, each script writing its
        feature's name to the one shared file `ran.txt`."""
        root = _project(tmp_path, tests=[
            suites.shell_suite(files=('login/*.test.sh',), name='logins'),
            suites.shell_suite(files=('export/*.test.sh',), name='exports')])
        for name in ('login', 'export'):
            _spec(root, name)
            (root / name).mkdir()
            _script(root / name / ('%s.test.sh' % name),
                    '# purlin: %s PROOF-1\necho %s >> ran.txt\n' % (name, name))
        _code, output = _run(root, '--feature', 'login', '--test')
        assert _started(output) == ['logins'], output
        assert (root / 'ran.txt').read_text(encoding='utf-8').split() == [
            'login'], output

    # purlin: run_script PROOF-98
    def test_clean_runs_every_feature_when_nothing_changed(self, tmp_path):
        """In a checkout of `login` and `export` with committed evidence and
        nothing changed, the report holds `test_export` and `test_login`."""
        root, _sha = _touched_project(tmp_path)
        code, output = _run(root, '--clean', '--test')
        assert code == 0, output
        assert 'Nothing to run' not in output, output
        assert _selection(output) is None, output
        assert _started(output) == ['pytest'], output
        assert [line for line in output.splitlines()
                if line.startswith('Running pytest: ')], output
        assert _ran(root) == ['test_export', 'test_login'], output

# ---------------------------------------------------------------------------
# Before any test runs
# ---------------------------------------------------------------------------

# What each test tool leaves in a project, which is how the run finds it.
TOOLS = {
    'pytest': {'conftest.py': ''},
    'vitest': {'package.json': '{"devDependencies": {"vitest": "^1.0.0"}}'},
    'jest': {'package.json': '{"devDependencies": {"jest": "^29.0.0"}}'},
    'dotnet': {'App.Tests/App.Tests.csproj':
               '<Project><ItemGroup><PackageReference Include="xunit" '
               'Version="2.6.0" /></ItemGroup></Project>'},
    'go': {'go.mod': 'module example.com/shop\n',
           'cart/cart_test.go': 'package cart\n'},
    'sql': {'tests/test_orders.sql': 'SELECT 1;\n'},
    'shell': {'tests/login.test.sh': 'exit 0\n'},
}

ORDER = ('pytest', 'vitest', 'jest', 'dotnet', 'go', 'sql', 'shell')

def _no_command(tmp_path, *tools):
    """One spec, an empty `tests` setting, and what each of `tools` leaves."""
    root = _project(tmp_path, tests=[])
    _spec(root, 'feat')
    for tool in tools:
        for rel, body in TOOLS[tool].items():
            path = root.joinpath(*rel.split('/'))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding='utf-8')
    return root


def _purlin_files(root):
    return sorted(os.path.relpath(os.path.join(folder, name), str(root))
                  for folder, _dirs, names in os.walk(str(root / '.purlin'))
                  for name in names)


def _purlin_tree(root):
    """`{path: bytes}` of every file under `.purlin/`, so a file changed in
    place shows as well as one added."""
    return {rel: (root / rel).read_bytes() for rel in _purlin_files(root)}


def _page_entries():
    """`[(the block as written, the entry it holds)]`, one per JSON block of
    the supported-frameworks page, in the page's order."""
    with open(os.path.join(REPO, 'references', 'supported_frameworks.md'),
              encoding='utf-8') as handle:
        page = handle.read()
    blocks = [block.split('```', 1)[0] for block in page.split('```json\n')[1:]]
    return [(block, json.loads(block)) for block in blocks]


def _one_passing_test(tmp_path):
    """A project with an empty `tests` setting, a `conftest.py` and one
    marked passing test."""
    root = _no_command(tmp_path, 'pytest')
    (root / 'tests').mkdir(exist_ok=True)
    (root / 'tests' / 'test_feat.py').write_text(
        '# purlin: feat PROOF-1\ndef test_ok():\n    assert 1 + 1 == 2\n',
        encoding='utf-8')
    return root


def _first_run_checkout(tmp_path):
    """`_one_passing_test` as a git checkout with everything committed and
    what a test run leaves behind ignored: a project before its first run.
    Its spec covers `src/feat.py`, so a second run finds nothing changed."""
    root = _one_passing_test(tmp_path)
    _spec(root, 'feat', scope='src/feat.py')
    (root / 'src').mkdir()
    (root / 'src' / 'feat.py').write_text('VALUE = 2\n', encoding='utf-8')
    (root / '.gitignore').write_text(
        '.purlin/runtime/\n/purlin-report.html\n__pycache__/\n'
        '.pytest_cache/\n', encoding='utf-8')
    _git_repo(root)
    return root


def _pytest_entry_in_words():
    """pytest's entry field by field, as the proofs of the written setting
    give it; on Windows its command opens `py -3`."""
    launcher = 'py -3' if sys.platform.startswith('win') else 'python3'
    return {'name': 'pytest',
            'run': launcher + ' -m pytest {files} --junitxml={report}',
            'report': '.purlin/runtime/reports/pytest.xml',
            'format': 'junit',
            'files': ['**/test_*.py', '**/*_test.py']}


def _tests_setting(root):
    with open(str(root / '.purlin' / 'config.json'), encoding='utf-8') as handle:
        return json.load(handle)['tests']


SUGGESTED_SETTING = 'Suggested tests setting: '
SET_THEM = ('Write the entries this project uses under tests in '
            '.purlin/config.json, or run purlin:test --write-tests to write '
            'them all.')


def _suggested(output):
    """The entries off the `Suggested tests setting:` line, or None."""
    for line in output.splitlines():
        if line.startswith(SUGGESTED_SETTING):
            return json.loads(line[len(SUGGESTED_SETTING):])
    return None


@pytest.fixture(scope='module')
def suggestions(tmp_path_factory):
    """`{tool: entry}`, what the run suggests in a project holding only what
    each of the seven tools leaves."""
    found = {}
    for tool in ORDER:
        root = _no_command(tmp_path_factory.mktemp(tool), tool)
        _code, output = _run(root, '--all', '--ci')
        entries = _suggested(output)
        assert entries is not None and len(entries) == 1, output
        found[tool] = entries[0]
    return found


class TestNoTestCommand:

    # purlin: run_script PROOF-126
    def test_a_known_tool_gets_its_entry_suggested(self, tmp_path):
        root = _no_command(tmp_path, 'pytest')
        before = _purlin_tree(root)
        code, output = _run(root, '--all', '--ci')
        # pytest's entry written out here, field by field: one read from the
        # code under test would agree with whatever that code holds.
        entry = {'name': 'pytest',
                 'run': 'python3 -m pytest {files} --junitxml={report}',
                 'report': '.purlin/runtime/reports/pytest.xml',
                 'format': 'junit',
                 'files': ['**/test_*.py', '**/*_test.py']}
        assert output.splitlines()[-4:] == [
            'No test command is set in .purlin/config.json, so nothing ran.',
            'Suggested for pytest: python3 -m pytest {files} '
            '--junitxml={report}',
            'Suggested tests setting: %s' % json.dumps([entry]),
            SET_THEM], output
        assert list(before) == [os.path.join('.purlin', 'config.json')]
        assert _purlin_tree(root) == before, output
        assert code == 1, output

    # purlin: run_script PROOF-127
    def test_no_known_tool_asks_for_a_proposal(self, tmp_path):
        root = _no_command(tmp_path)
        before = _purlin_tree(root)
        code, output = _run(root, '--all', '--test')
        assert output.strip().splitlines()[-1] == (
            'No test command is set and no test tool Purlin knows was found, '
            'so nothing ran. Write the command that runs the tests under '
            'tests in .purlin/config.json, then run purlin:test.'), output
        # Nothing written under `.purlin/`: no file added, and the one file
        # there, the settings, left byte for byte.
        assert list(before) == [os.path.join('.purlin', 'config.json')]
        assert _purlin_tree(root) == before, output
        assert code == 1, output

    # purlin: run_script PROOF-126
    def test_several_tools_are_printed_and_none_is_written(self, tmp_path):
        root = _one_passing_test(tmp_path)
        (root / 'check.test.sh').write_text('exit 0\n', encoding='utf-8')
        before = (root / '.purlin' / 'config.json').read_bytes()
        code, output = _run(root, '--all', '--test')
        assert [entry['name'] for entry in _suggested(output)] == [
            'pytest', 'shell'], output
        assert output.splitlines()[-1] == SET_THEM, output
        assert '[y/N]' not in output, output
        assert (root / '.purlin' / 'config.json').read_bytes() == before
        assert code == 1, output

    # purlin: run_script PROOF-287
    def test_a_ci_run_prints_the_setting_and_writes_none(self, tmp_path):
        root = _one_passing_test(tmp_path)
        before = (root / '.purlin' / 'config.json').read_bytes()
        code, output = _run(root, '--all', '--ci')
        assert '[y/N]' not in output, output
        assert (root / '.purlin' / 'config.json').read_bytes() == before
        assert code == 1, output

    # purlin: run_script PROOF-288
    # purlin: run_script PROOF-289
    @pytest.mark.parametrize('flags', [('--ci', '--write-tests'),
                                       ('--test',)])
    def test_the_first_run_writes_pytests_one_entry_unasked_and_runs(
            self, tmp_path, flags):
        root = _one_passing_test(tmp_path)
        code, output = _run(root, '--all', *flags)
        lines = output.splitlines()
        assert '[y/N]' not in output, output
        assert lines[0] == (
            'Test command for pytest: %s. Change it under tests in '
            '.purlin/config.json.' % _pytest_entry_in_words()['run']), output
        assert output.count('Test command for ') == 1, output
        assert 'Markers: 1 tied to a test, 0 not tied.' in lines, output
        assert _tests_setting(root) == [_pytest_entry_in_words()]
        # A `--ci` run runs only the proofs tagged for a system.
        assert '--ci' in flags or '1 rule. 1 passes its tests.' in lines, \
            output
        assert code == 0, output

    # purlin: run_script PROOF-323
    def test_the_written_setting_is_committed_by_commit_alone(self, tmp_path):
        root = _first_run_checkout(tmp_path)
        before = _head(root)
        code, output = _run(root, '--feature', 'feat', '--test')
        assert _tests_setting(root), output
        assert code == 0 and _head(root) == before, output
        assert _run(root, '--test', '--commit')[0] == 0
        work = _git(root, 'rev-parse', 'HEAD^').strip()
        assert _git(root, 'rev-parse', 'HEAD^^').strip() == before
        assert _git(root, 'log', '-1', '--format=%s', work).strip() == (
            'purlin: specs, tests and settings')
        assert _git(root, 'show', '--name-only', '--format=',
                    work).split() == ['.purlin/config.json']

    # purlin: run_script PROOF-324
    def test_a_first_run_with_commit_ends_on_the_simple_last_line(
            self, tmp_path):
        root = _first_run_checkout(tmp_path)
        code, output = _run(root, '--feature', 'feat', '--test', '--commit')
        section = list(_evidence(root)['platforms'].values())[0]
        assert section['commit'] == _git(root, 'rev-parse', 'HEAD^').strip()
        assert output.splitlines()[-1] == (
            'Every rule passes its tests on the committed evidence. '
            'Optional: sign this version with purlin:sign'), output
        assert code == 0, output

    # purlin: run_script PROOF-325
    def test_outside_a_git_checkout_the_setting_is_written_and_runs(
            self, tmp_path):
        root = _one_passing_test(tmp_path)
        code, output = _run(root, '--all', '--test')
        assert _tests_setting(root), output
        assert not [line for line in output.splitlines()
                    if line.startswith('Committed')], output
        assert not (root / '.git').exists()
        assert code == 0, output

    # purlin: run_script PROOF-262
    def test_a_plain_tests_folder_is_suggested_pytest(self, tmp_path):
        root = _no_command(tmp_path)
        (root / 'tests').mkdir()
        (root / 'tests' / 'test_cart.py').write_text(
            'def test_cart():\n    assert True\n', encoding='utf-8')
        _code, output = _run(root, '--all', '--ci')
        assert ('Suggested for pytest: python3 -m pytest {files} '
                '--junitxml={report}' in output.splitlines()), output

    # purlin: run_script PROOF-221
    def test_on_windows_the_pytest_command_starts_with_the_launcher(
            self, tmp_path, monkeypatch):
        root = _no_command(tmp_path, 'pytest')
        (entry,) = frameworks.suggest(str(root), os_name='windows')
        assert entry['run'] == ('py -3 -m pytest {files} '
                                '--junitxml={report}')
        # The same where the system is read from the machine: Python names
        # a Windows machine `nt`.
        with monkeypatch.context() as patched:
            patched.setattr(frameworks.os, 'name', 'nt')
            read = frameworks.suggest(str(root))
        assert [entry['run'] for entry in read] == [
            'py -3 -m pytest {files} --junitxml={report}']

    # purlin: run_script PROOF-326
    @pytest.mark.skipif(platform.system() != 'Windows',
                        reason='the machine itself must be Windows')
    def test_a_windows_machine_is_suggested_the_launcher(self, tmp_path):
        root = _one_passing_test(tmp_path)
        _code, output = _run(root, '--all', '--test')
        assert ('Test command for pytest: py -3 -m pytest {files} '
                '--junitxml={report}') in output, output

    # purlin: run_script PROOF-130
    def test_each_command_carries_the_flag_that_writes_its_report(
            self, suggestions):
        expected = {
            'pytest': '--junitxml={report}',
            'vitest': '--outputFile.junit={report}',
            'jest': '--reporters=jest-junit',
            'dotnet': '--logger trx --results-directory {report}',
            'go': 'go test -json', 'sql': 'sqlite3 -bail',
            'shell': 'bash {files}'}
        assert sorted(suggestions) == sorted(expected)
        for name, flag in expected.items():
            # The flag as whole words: `--reporters=jest-junit-reporter`
            # names another reporter and does not carry it.
            # And as part of the command: after a ` #` it would be a
            # comment the shell never runs, and after a ` -- ` the tool
            # reads it as a path, not as a flag.
            command = suggestions[name]['run'].split(' #', 1)[0]
            assert re.search(r'(?<!\S)%s(?!\S)' % re.escape(flag),
                             (command + ' ').split(' -- ', 1)[0]), name

    # purlin: run_script PROOF-133
    def test_the_page_shows_the_same_entries(self, suggestions, tmp_path):
        shown = _page_entries()
        # The order is the run's own: one project holding what all seven
        # tools leave, and the array the run suggests for it, read in order.
        root = _no_command(tmp_path, *reversed(ORDER))
        # vitest and jest are both read from the one `package.json`.
        (root / 'package.json').write_text(
            '{"devDependencies": {"jest": "^29.0.0", "vitest": "^1.0.0"}}',
            encoding='utf-8')
        _code, output = _run(root, '--all', '--ci')
        assert [entry for _block, entry in shown] == _suggested(output), \
            output
        assert [entry for _block, entry in shown] == [
            suggestions[name] for name in ORDER]
        # Word for word: each block is the entry and nothing more, so a key
        # written twice, which a JSON reader passes over, is seen.
        assert [block for block, _entry in shown] == [
            json.dumps(suggestions[name], indent=2) + '\n' for name in ORDER]

    # purlin: run_script PROOF-134
    def test_jest_is_told_it_needs_jest_junit(self, tmp_path):
        _code, output = _run(_no_command(tmp_path, 'jest'), '--all', '--ci')
        lines = output.splitlines()
        suggested = [index for index, line in enumerate(lines)
                     if line.startswith('Suggested for jest: ')]
        assert len(suggested) == 1, output
        assert lines[suggested[0] + 1] == (
            'jest needs the package jest-junit to write its report: run npm '
            'install --save-dev jest-junit'), output

    # purlin: run_script PROOF-252
    def test_jest_is_handed_the_files_before_its_reporters(
            self, tmp_path, monkeypatch):
        # A stand-in `npx` on PATH writes each word it was handed, one per
        # line, so the command line jest would get is read back.
        bin_dir = tmp_path / 'bin'
        bin_dir.mkdir()
        _script(bin_dir / 'npx',
                '#!/usr/bin/env bash\nprintf "%s\\n" "$@" > npx-args.txt\n')
        os.chmod(str(bin_dir / 'npx'), 0o755)
        monkeypatch.setenv('PATH', str(bin_dir) + os.pathsep
                           + os.environ.get('PATH', ''))
        root = _project(tmp_path, tests=[frameworks.entry_for('jest')])
        (root / 'test').mkdir()
        for name in ('feat', 'other'):
            _spec(root, name)
            (root / 'test' / ('%s.test.js' % name)).write_text(
                '// purlin: %s PROOF-1\ntest("ok", () => {});\n' % name,
                encoding='utf-8')
        _run(root, '--feature', 'feat', '--test')
        words = (root / 'npx-args.txt').read_text(
            encoding='utf-8').splitlines()
        assert words[words.index('--ci'):] == [
            '--ci', 'test/feat.test.js', '--reporters=default',
            '--reporters=jest-junit'], words

class TestTheSettingsFile:

    # purlin: run_script PROOF-137
    def test_no_settings_file_stops_the_run(self, tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        (root / '.purlin' / 'config.json').unlink()

        def tree():
            return {os.path.relpath(os.path.join(folder, name), str(root)):
                    open(os.path.join(folder, name), 'rb').read()
                    for folder, _dirs, names in os.walk(str(root))
                    for name in names}

        before = tree()
        code, output = _run(root, '--all', '--test')
        assert output.strip().splitlines() == [
            'No .purlin/config.json here, so nothing ran. Run purlin:init to '
            'write it.'], output
        assert tree() == before
        assert code == 1, output

    # purlin: run_script PROOF-224
    def test_a_settings_file_that_cannot_be_read_stops_the_run(self, tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        text = '{\n  "version": "0.10.0",\n  "tests": [],\n}\n'
        (root / '.purlin' / 'config.json').write_text(text, encoding='utf-8')
        # The cause is the JSON reader's own message and line, which differ
        # between versions of Python.
        with pytest.raises(json.JSONDecodeError) as reading:
            json.loads(text)
        before = _purlin_tree(root)
        code, output = _run(root, '--all', '--test')
        assert output.strip().splitlines() == [
            '.purlin/config.json cannot be read: %s at line %d. Fix the file '
            'by hand; nothing ran and nothing was saved.'
            % (reading.value.msg, reading.value.lineno)], output
        assert list(before) == [os.path.join('.purlin', 'config.json')]
        assert _purlin_tree(root) == before, output
        assert code == 1, output

    # purlin: run_script PROOF-138
    def test_a_project_an_older_purlin_set_up_stops_the_run(self, tmp_path):
        # The settings file as Purlin 0.9.5 wrote it: the one this
        # repository keeps of such a project, whose stamp is the release
        # that first set the project up, and one stamped `0.9.5`.
        with open(os.path.join(REPO, 'dev', 'fixtures', 'upgrade-0.9.5',
                               '.purlin-095', 'config.json'),
                  encoding='utf-8') as handle:
            kept = handle.read()
        assert 'tests' not in json.loads(kept)
        assert json.loads(kept)['version'] != '0.9.5'
        for name, text in (('kept', kept), ('stamped', json.dumps(
                {'version': '0.9.5', 'test_framework': 'pytest'}))):
            folder = tmp_path / name
            folder.mkdir()
            root = _pytest_project(folder)
            _spec(root, 'feat')
            (root / '.purlin' / 'config.json').write_text(
                text, encoding='utf-8')
            before = _purlin_tree(root)
            code, output = _run(root, '--all', '--test')
            assert output.strip().splitlines() == [
                'This project was set up by an older Purlin and not '
                'upgraded, so nothing ran. Run purlin:init --update.'], output
            assert list(before) == [os.path.join('.purlin', 'config.json')]
            assert _purlin_tree(root) == before, output
            assert code == 1, output


class TestAPluginOlderThanTheProject:

    LINE = ('This project was set up by Purlin 99.0.0, newer than this '
            'plugin, %s. Run claude plugin update purlin@purlin --scope '
            'project.' % PURLIN_VERSION)
    STOPPED = LINE + ' Nothing was recorded.\n'

    @staticmethod
    def _stamp(root, version='99.0.0'):
        path = root / '.purlin' / 'config.json'
        settings = json.loads(path.read_text(encoding='utf-8'))
        path.write_text(json.dumps(dict(settings, version=version)),
                        encoding='utf-8')

    def _newer(self, tmp_path):
        """`feat` in a project at 99.0.0 whose suite leaves `ran.txt`, and
        a report of its one test."""
        root = _pytest_project(tmp_path)
        _spec(root, 'feat', proofs=TAGGED_HERE)
        suite = suites.pytest_suite()
        suite['run'] = 'touch ran.txt; ' + suite['run']
        (root / '.purlin' / 'config.json').write_text(
            json.dumps({'version': '99.0.0', 'tests': [suite]}),
            encoding='utf-8')
        self._report(root, 'tests/test_feat.py')
        return root

    @staticmethod
    def _report(root, file):
        (root / 'out').mkdir()
        (root / 'out' / 'core.xml').write_text(
            '<testsuites><testsuite name="s" tests="1"><testcase '
            'classname="tests.test_feat" name="test_ok" file="%s" '
            'time="0.1"/></testsuite></testsuites>' % file, encoding='utf-8')

    # purlin: run_script PROOF-399
    def test_a_test_run_prints_the_line_alone_and_writes_nothing(
            self, tmp_path):
        root = self._newer(tmp_path)
        before = _purlin_tree(root)
        assert _run(root, '--test', '--all') == (1, self.STOPPED)
        assert not (root / 'ran.txt').exists()
        assert _purlin_tree(root) == before

    # purlin: run_script PROOF-400
    def test_an_audit_a_ci_run_and_a_report_record_nothing(self, tmp_path):
        root = self._newer(tmp_path)
        before = _purlin_tree(root)
        for args in (('--audit',), ('--ci',),
                     ('--test', '--from-report', 'out/core.xml'),
                     ('--ci', '--from-report', 'out/core.xml')):
            assert _run(root, *args) == (1, self.STOPPED), args
            assert _purlin_tree(root) == before, args
        assert not (root / 'ran.txt').exists()

    # purlin: run_script PROOF-401
    def test_the_listing_answers_under_the_line(self, tmp_path):
        code, output = _run(self._newer(tmp_path), '--list')
        lines = output.splitlines()
        assert (code, lines[0]) == (0, self.LINE), output
        assert lines[1].startswith('feat: no run on '), output

    # purlin: run_script PROOF-402
    def test_a_report_is_recorded_in_no_project_where_one_is_newer(
            self, tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        inner = tmp_path / 'inner'
        inner.mkdir()
        child = _pytest_project(inner)
        _spec(child, 'feat')
        self._stamp(child)
        shutil.move(str(child), str(root / 'b'))
        self._report(root, 'tests/test_feat.py')
        subprocess.run(['git', 'init', '-q'], cwd=str(root), check=True)
        before = _purlin_tree(root), _purlin_tree(root / 'b')
        assert _run(root, '--test', '--all-projects', '--from-report',
                    'out/core.xml') == (1, self.STOPPED)
        assert (_purlin_tree(root), _purlin_tree(root / 'b')) == before
        # At the plugin's version the same command records the report.
        self._stamp(root / 'b', PURLIN_VERSION)
        code, output = _run(root, '--test', '--all-projects', '--from-report',
                            'out/core.xml')
        assert 'Updated ' in output, output


class TestEachRuleThatFailsOrHasNoTest:

    # purlin: run_script PROOF-139
    def test_a_failing_rule_is_named_with_its_test(self, tmp_path):
        root = _pytest_project(tmp_path, body=(
            '# purlin: feat PROOF-1\n'
            'def test_no():\n'
            '    assert 1 == 2\n'))
        _spec(root, 'feat')
        _code, output = _run(root, '--all', '--test')
        line = ('feat RULE-1: rule to fix. tests/test_feat.py::test_no '
                'fails. Run purlin:build feat.')
        lines = output.splitlines()
        assert line in lines, output
        assert lines.index(line) < lines.index(
            next(text for text in lines if text.startswith('Purlin status:')))

    # purlin: run_script PROOF-212
    def test_a_rule_with_a_proof_no_test_carries_names_that_proof(
            self, tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat', proofs=(('PROOF-1', 'RULE-1', ''),
                                    ('PROOF-2', 'RULE-1', '')))
        _code, output = _run(root, '--all', '--test')
        line = ('feat RULE-1: rule to write a test for. PROOF-2 has no '
                'test. Run purlin:build feat.')
        lines = output.splitlines()
        assert line in lines, output
        assert lines.index(line) < lines.index(
            next(text for text in lines if text.startswith('Purlin status:')))

    # purlin: run_script PROOF-343
    def test_a_rule_with_no_proof_and_no_test_is_named_by_its_kind_alone(
            self, tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat', rules=2)
        _code, output = _run(root, '--all', '--test')
        assert ('feat RULE-2: rule to write a test for. Run purlin:build '
                'feat.') in output.splitlines(), output

    # purlin: run_script PROOF-344
    def test_a_rule_two_tests_fail_names_the_first_and_counts_the_other(
            self, tmp_path):
        root = _pytest_project(tmp_path, body=(
            '# purlin: feat PROOF-1\n'
            'def test_a():\n'
            '    assert 1 == 2\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_b():\n'
            '    assert 1 == 3\n'))
        _spec(root, 'feat')
        _code, output = _run(root, '--all', '--test')
        assert ('feat RULE-1: rule to fix. tests/test_feat.py::test_a and 1 '
                'more fail. Run purlin:build feat.') in output.splitlines(), \
            output


class TestThreeOfAKindFold:

    # purlin: run_script PROOF-345
    def test_three_failing_rules_of_one_spec_fold_into_one_line(
            self, tmp_path):
        root = _pytest_project(tmp_path, body=''.join(
            '# purlin: feat PROOF-%d\n'
            'def test_%d():\n'
            '    assert 1 == 2\n\n' % (n, n) for n in (1, 2, 3)))
        _spec(root, 'feat', rules=3, proofs=tuple(
            ('PROOF-%d' % n, 'RULE-%d' % n, '') for n in (1, 2, 3)))
        _code, output = _run(root, '--all', '--test')
        lines = output.splitlines()
        assert lines.count('rule to fix: feat, in 3 places. Run '
                           'purlin:status feat.') == 1, output
        assert not [line for line in lines if ': rule to fix.' in line], \
            output
        status = subprocess.run(
            [sys.executable, STATUS_PY, '--project-root', str(root),
             '--spec', 'feat'], capture_output=True, text=True,
            encoding='utf-8').stdout.splitlines()
        assert [(line.split()[1], line.split('  ')[2]) for line in status
                if line.startswith('  feat RULE-')] == [
            ('RULE-1:', 'failed'), ('RULE-2:', 'failed'),
            ('RULE-3:', 'failed')], status
        assert sum(1 for line in status
                   if line.strip().startswith('PROOF-')
                   and 'tests/test_feat.py::test_' in line) == 3, status


class TestTheTwoCommits:

    @staticmethod
    def _checkout(tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        (root / '.gitignore').write_text('.purlin/runtime/\n__pycache__/\n'
                                         '.pytest_cache/\n', encoding='utf-8')
        _git_repo(root)
        return root

    # purlin: run_script PROOF-270
    def test_the_section_names_the_commit_of_the_work(self, tmp_path):
        root = self._checkout(tmp_path)
        spec = root / 'specs' / 'a' / 'feat.md'
        spec.write_text(spec.read_text(encoding='utf-8') + '\n',
                        encoding='utf-8')
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        work = _git(root, 'rev-parse', 'HEAD~1').strip()
        assert _git(root, 'log', '-1', '--format=%s', work).strip() == (
            'purlin: specs, tests and settings for feat'), output
        section = _evidence(root)['platforms'][HERE_OS]
        assert section['commit'] == work, section

    # purlin: run_script PROOF-257
    def test_nothing_to_run_commits_the_spec_tests_and_settings(
            self, tmp_path):
        root, _sha = _touched_project(tmp_path, names=('feat',))
        spec = root / 'specs' / 'a' / 'feat.md'
        spec.write_text(spec.read_text(encoding='utf-8') + '\n',
                        encoding='utf-8')
        test = root / 'tests' / 'test_feat.py'
        test.write_text(test.read_text(encoding='utf-8') + '# edited\n',
                        encoding='utf-8')
        _config(root)
        _run(root, '--test')
        code, output = _run(root, '--test', '--commit')
        assert code == 0, output
        assert 'Nothing to run' in output, output
        first = _git(root, 'rev-parse', 'HEAD~1').strip()
        assert _git(root, 'log', '-1', '--format=%s', first).strip() == (
            'purlin: specs, tests and settings for feat'), output
        assert sorted(_git(root, 'show', '--format=', '--name-only',
                           first).split()) == [
            '.purlin/config.json', 'specs/a/feat.md',
            'tests/test_feat.py'], output
        assert _git(root, 'log', '-1', '--format=%s').strip() == (
            'purlin: evidence at %s' % first[:7]), output


# A spec writing PROOF-2 twice: its rules read `failed` until it is fixed.
TWICE = (('PROOF-1', 'RULE-1', ''), ('PROOF-2', 'RULE-1', ''),
         ('PROOF-2', 'RULE-2', ''))


def _broken_login(tmp_path, twice=True):
    """`feat`, sound, and `login`, whose spec writes PROOF-2 `twice`; every
    marked test of both passes."""
    root = _pytest_project(tmp_path)
    _spec(root, 'feat')
    _spec(root, 'login', rules=2, proofs=TWICE if twice else TWICE[:-1])
    (root / 'tests' / 'test_login.py').write_text(
        'import pytest\n\n'
        '# purlin: login PROOF-1\n'
        'def test_one():\n'
        '    assert 1 == 1\n\n'
        '# purlin: login PROOF-2\n'
        'def test_two():\n'
        '    assert 2 == 2\n', encoding='utf-8')
    return root


class TestABrokenSpec:

    # purlin: run_script PROOF-261
    def test_a_test_run_writes_its_results_and_exits_1(self, tmp_path):
        root = _broken_login(tmp_path)
        code, output = _run(root, '--test', '--all')
        proofs = _evidence(root, 'login')['platforms'][HERE_OS]['proofs']
        assert {(p['id'], p['result']) for p in proofs} == {
            ('PROOF-1', 'pass'), ('PROOF-2', 'pass')}, output
        assert code == 1, output

    # purlin: run_script PROOF-431
    def test_a_run_beside_a_spec_that_is_not_utf_8_names_it_and_exits_1(
            self, tmp_path):
        root = _broken_login(tmp_path, twice=False)
        code, output = _run(root, '--test', '--all')
        assert code == 0, output
        with open(os.path.join(root, 'specs', 'a',
                               'latin.md'), 'wb') as handle:
            handle.write('# Feature: latin\n\n## Rules\n\n- RULE-1: A caf\xe9\n'
                         .encode('latin-1'))
        code, output = _run(root, '--test', '--all')
        assert 'latin: spec to repair. Its file is not UTF-8 text.' in output
        assert code == 1, output



# ---------------------------------------------------------------------------
# Slow proofs
# ---------------------------------------------------------------------------

SLOW_BODY = ('import pytest\n\n'
             '# purlin: feat PROOF-1\n'
             'def test_ok():\n'
             '    assert True\n\n'
             '# purlin: feat PROOF-2\n'
             'def test_slow():\n'
             "    open('started', 'a').close()\n")


def _slow_project(tmp_path, tests=None):
    """`feat` of two rules: PROOF-1's test passes, and the test of PROOF-2,
    tagged `@slow`, writes the file `started` when it starts."""
    root = _pytest_project(tmp_path, body=SLOW_BODY)
    if tests is not None:
        _config(root, tests=tests)
    (root / 'src').mkdir()
    (root / 'src' / 'feat.py').write_text('VALUE = 1\n', encoding='utf-8')
    _spec(root, 'feat', rules=2, proofs=(('PROOF-1', 'RULE-1', ''),
                                         ('PROOF-2', 'RULE-2', ' @slow')))
    return root


def _proof(root, proof_id, feature='feat'):
    """`(result, test)` of the one entry the evidence lists for a proof."""
    listed = [entry for entry in _proofs(root, feature)
              if entry['id'] == proof_id]
    assert len(listed) == 1, listed
    return listed[0]['result'], listed[0]['test']


def _slow_test(name, scopes=(), namespace=''):
    markers = importlib.import_module('purlin.markers')
    return markers.Test(name, 3, scopes, namespace=namespace)


class TestSlowProofs:
    """`purlin:test` never starts a slow proof's test; `--all` does."""

    # purlin: run_script PROOF-275
    def test_a_plain_run_leaves_the_slow_test_out_and_says_so(self, tmp_path):
        root = _slow_project(tmp_path)
        code, output = _run(root, '--feature', 'feat', '--test')
        assert code == 0, output
        assert ('Left out 1 slow proof: feat PROOF-2. purlin:test --all runs '
                'it when it is due.') in output.splitlines(), output
        assert 'evidence missing' not in output, output
        assert not (root / 'started').exists()
        assert _proof(root, 'PROOF-2') == (
            'not run', 'tests/test_feat.py::test_slow')

    # purlin: run_script PROOF-276
    def test_all_starts_the_slow_test(self, tmp_path):
        root = _slow_project(tmp_path)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert (root / 'started').exists()
        assert 'Left out' not in output, output
        assert _proof(root, 'PROOF-2')[0] == 'pass'

    # purlin: run_script PROOF-277
    def test_each_tool_is_given_its_own_option(self, tmp_path):
        markers = importlib.import_module('purlin.markers')
        reports = importlib.import_module('reports')

        def command(tool, path, test):
            entry = frameworks.entry_for(tool)
            suite = markers.Suite(tool, entry['run'], entry['report'],
                                  entry['format'], entry['files'])
            option, held, started = frameworks.leave_out(suite,
                                                         [(path, test)])
            assert held == [(path, test)] and started == [], (tool, started)
            return reports.command_for(suite, [], suite.report_path(), option)

        pattern = "--testNamePattern '^(?!(?:.* )?(?:cart checks out)$)'"
        assert ('--deselect tests/test_cart.py::TestCart::test_checkout'
                in command('pytest', 'tests/test_cart.py',
                           _slow_test('test_checkout', ['TestCart'])))
        for tool in ('vitest', 'jest'):
            assert pattern in command(
                tool, 'tests/cart.test.js',
                _slow_test('checks out', ['cart'])), tool
        assert ("--filter 'FullyQualifiedName!=Shop.Tests.CartTests.ChecksOut'"
                in command('dotnet', 'Shop.Tests/CartTests.cs',
                           _slow_test('ChecksOut', ['CartTests'],
                                      'Shop.Tests')))
        assert "-skip '^(?:TestCheckout)$'" in command(
            'go', 'cart/cart_test.go', _slow_test('TestCheckout'))

        root = _project(tmp_path, tests=[suites.shell_suite()])
        for name, proof_id in (('fast', 'PROOF-1'), ('slow', 'PROOF-2')):
            _script(root / ('%s.test.sh' % name),
                    '# purlin: feat %s\necho %s >> ran.txt\n'
                    % (proof_id, name))
        _spec(root, 'feat', rules=2, proofs=(('PROOF-1', 'RULE-1', ''),
                                             ('PROOF-2', 'RULE-2', ' @slow')))
        code, output = _run(root, '--feature', 'feat', '--test')
        assert code == 0, output
        assert (root / 'ran.txt').read_text(encoding='utf-8').split() == [
            'fast'], output

    @staticmethod
    def _two_names(tmp_path, slow, ordinary):
        """The slow project with its two tests named `slow`, the test of the
        slow PROOF-2, and `ordinary`, the test of PROOF-1."""
        root = _slow_project(tmp_path)
        (root / 'tests' / 'test_feat.py').write_text(
            SLOW_BODY.replace('def test_slow():', 'def %s():' % slow)
            .replace('def test_ok():', 'def %s():' % ordinary),
            encoding='utf-8')
        return root

    # purlin: run_script PROOF-327
    def test_a_slow_test_whose_name_starts_another_tests_name_is_started(
            self, tmp_path):
        root = self._two_names(tmp_path, 'test_slow', 'test_slow_start')
        code, output = _run(root, '--feature', 'feat', '--test')
        assert code == 0, output
        assert _proof(root, 'PROOF-1') == (
            'pass', 'tests/test_feat.py::test_slow_start')
        assert (root / 'started').exists()
        lines = output.splitlines()
        assert ('Started 1 slow test in the pytest suite: its command gives '
                'Purlin no way to leave one test out.') in lines, output
        assert not any(line.startswith('Left out') for line in lines), output
        assert '--deselect' not in output, output

    # purlin: run_script PROOF-328
    def test_a_slow_test_whose_name_another_tests_name_starts_is_left_out(
            self, tmp_path):
        root = self._two_names(tmp_path, 'test_ok_slow', 'test_ok')
        code, output = _run(root, '--feature', 'feat', '--test')
        assert code == 0, output
        (running,) = [line for line in output.splitlines()
                      if line.startswith('Running pytest: ')]
        assert ' --deselect tests/test_feat.py::test_ok_slow ' in running
        assert not (root / 'started').exists()
        assert _proof(root, 'PROOF-1') == ('pass',
                                           'tests/test_feat.py::test_ok')
        assert _proof(root, 'PROOF-2') == (
            'not run', 'tests/test_feat.py::test_ok_slow')

    # purlin: run_script PROOF-278
    def test_a_command_that_cannot_leave_a_test_out_starts_it_and_says_so(
            self, tmp_path):
        runner = suites.pytest_suite(name='runner')
        runner['run'] = '%s run.py {files} --junitxml={report}' % suites.PYTHON
        root = _slow_project(tmp_path, tests=[runner])
        (root / 'run.py').write_text(
            'import sys\nimport pytest\n'
            "sys.exit(pytest.main(['-q', '-p', 'no:cacheprovider']"
            ' + sys.argv[1:]))\n', encoding='utf-8')
        code, output = _run(root, '--feature', 'feat', '--test')
        assert code == 0, output
        assert (root / 'started').exists()
        assert ('Started 1 slow test in the runner suite: its command gives '
                'Purlin no way to leave one test out.') in output.splitlines()
        assert _proof(root, 'PROOF-2')[0] == 'pass'

    @staticmethod
    def _after_a_full_run(tmp_path):
        """A git checkout of the slow project after `--all --test` passed
        PROOF-2, the file its test wrote taken away. git ignores what the
        run leaves behind, so both runs start from the commit alone."""
        root = _slow_project(tmp_path)
        (root / '.gitignore').write_text(
            '.purlin/runtime/\n__pycache__/\n.pytest_cache/\nstarted\n',
            encoding='utf-8')
        _git_repo(root)
        code, output = _run(root, '--all', '--test')
        assert code == 0 and _proof(root, 'PROOF-2')[0] == 'pass', output
        (root / 'started').unlink()
        return root

    # purlin: run_script PROOF-279
    def test_a_plain_run_keeps_the_slow_result_that_still_counts(
            self, tmp_path):
        root = self._after_a_full_run(tmp_path)
        code, output = _run(root, '--feature', 'feat', '--test')
        assert code == 0, output
        assert not (root / 'started').exists()
        assert _proof(root, 'PROOF-2')[0] == 'pass'
        assert _passed_word(root, 'feat', 'RULE-2') == 'passed'

    # purlin: run_script PROOF-280
    def test_a_code_change_puts_the_slow_proof_back_on_the_list(
            self, tmp_path):
        root = self._after_a_full_run(tmp_path)
        (root / 'src' / 'feat.py').write_text('VALUE = 2\n', encoding='utf-8')
        code, output = _run(root, '--test')
        assert code == 0, output
        assert list(_selection(output)) == ['feat'], output
        assert _proof(root, 'PROOF-2')[0] == 'not run'
        assert output.rstrip().splitlines()[-1] == (
            '  1 slow proof to run: purlin:test --all'), output

    @staticmethod
    def _carried_after_another_commit(tmp_path):
        """A git checkout where `--all --test --commit` passed the slow
        PROOF-2, `README.md` was then changed and committed, and a plain run
        of `feat` was committed. `(root, the first run's section)`."""
        root = _slow_project(tmp_path)
        (root / 'README.md').write_text('one\n', encoding='utf-8')
        (root / '.gitignore').write_text(
            '.purlin/runtime/\n__pycache__/\n.pytest_cache/\nstarted\n',
            encoding='utf-8')
        _git_repo(root)
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0 and _proof(root, 'PROOF-2')[0] == 'pass', output
        taken = _evidence(root)['platforms'][HERE_OS]
        (root / 'started').unlink()
        (root / 'README.md').write_text('two\n', encoding='utf-8')
        _git(root, 'commit', '-q', '-am', 'docs: the readme')
        code, output = _run(root, '--feature', 'feat', '--test', '--commit')
        assert code == 0, output
        assert not (root / 'started').exists()
        return root, taken

    # purlin: run_script PROOF-281
    def test_a_carried_slow_result_names_the_run_that_took_it(
            self, tmp_path):
        root, taken = self._carried_after_another_commit(tmp_path)
        later = _git(root, 'rev-parse', 'HEAD~1').strip()
        assert _git(root, 'log', '-1', '--format=%s', later).strip() == (
            'docs: the readme')
        section = _evidence(root)['platforms'][HERE_OS]
        (slow,) = [entry for entry in section['proofs']
                   if entry['id'] == 'PROOF-2']
        assert slow['result'] == 'pass', slow
        assert later != taken['commit']
        assert section['commit'] == later, section
        assert slow.get('carried') == {
            'commit': taken['commit'], 'at': taken['at'],
            'machine': taken['machine'], 'email': taken['email']}, slow
        assert all('carried' not in entry for entry in section['proofs']
                   if entry['id'] != 'PROOF-2'), section

    # purlin: run_script PROOF-403
    def test_a_slow_result_of_uncommitted_changes_is_not_carried(
            self, tmp_path):
        root = _slow_project(tmp_path)
        (root / 'README.md').write_text('one\n', encoding='utf-8')
        (root / '.gitignore').write_text(
            '.purlin/runtime/\n__pycache__/\n.pytest_cache/\nstarted\n',
            encoding='utf-8')
        _git_repo(root)
        (root / 'README.md').write_text('two\n', encoding='utf-8')
        code, output = _run(root, '--all', '--test')
        assert code == 0 and _proof(root, 'PROOF-2')[0] == 'pass', output
        assert _evidence(root)['platforms'][HERE_OS]['dirty'] is True
        (root / 'README.md').write_text('one\n', encoding='utf-8')
        code, output = _run(root, '--feature', 'feat', '--test')
        assert code == 0, output
        assert _evidence(root)['platforms'][HERE_OS]['dirty'] is False
        assert _proof(root, 'PROOF-2')[0] == 'not run'

    # purlin: run_script PROOF-286
    def test_a_clean_run_takes_a_carried_result_again(self, tmp_path):
        """A result `--clean` takes itself replaces the carried one, on the
        same code."""
        root, _taken = self._carried_after_another_commit(tmp_path)
        carried = [entry['id'] for entry in
                   _evidence(root)['platforms'][HERE_OS]['proofs']
                   if 'carried' in entry]
        assert carried == ['PROOF-2'], carried
        code, output = _run(root, '--clean', '--test', '--commit')
        assert code == 0, output
        assert (root / 'started').exists()
        section = _evidence(root)['platforms'][HERE_OS]
        assert all('carried' not in entry
                   for entry in section['proofs']), section
        assert _proof(root, 'PROOF-2')[0] == 'pass'

    # purlin: run_script PROOF-285
    def test_a_slow_nunit_row_test_is_started_and_the_run_says_so(
            self, tmp_path):
        dotnet = dict(frameworks.entry_for('dotnet'),
                      run='bash ./dotnet test --logger trx '
                          '--results-directory {report}')
        root = _project(tmp_path, tests=[dotnet])
        # A stand-in for the tool, which writes down how it was started.
        _script(root / 'dotnet', 'printf \'%s\\n\' "$@" > started-with.txt\n')
        (root / 'Shop.Tests').mkdir()
        (root / 'Shop.Tests' / 'CartTests.cs').write_text(
            'using NUnit.Framework;\n\n'
            'namespace Shop.Tests\n{\n'
            '    public class CartTests\n    {\n'
            '        // purlin: feat PROOF-1\n'
            '        [Test]\n'
            '        public void Adds() { Assert.Pass(); }\n\n'
            '        // purlin: feat PROOF-2\n'
            '        [TestCase(1)]\n'
            '        public void ChecksOut(int count) { Assert.Pass(); }\n'
            '    }\n}\n', encoding='utf-8')
        _spec(root, 'feat', rules=2, proofs=(('PROOF-1', 'RULE-1', ''),
                                             ('PROOF-2', 'RULE-2', ' @slow')))
        _code, output = _run(root, '--feature', 'feat', '--test')
        started = (root / 'started-with.txt').read_text(
            encoding='utf-8').split()
        assert started[:3] == ['test', '--logger', 'trx'], output
        assert '--filter' not in started, started
        assert not any('FullyQualifiedName' in word for word in started)
        lines = output.splitlines()
        assert ('Started 1 slow test in the dotnet suite: its command gives '
                'Purlin no way to leave one test out.') in lines, output
        assert not any(line.startswith('Left out') for line in lines), output


    # purlin: run_script PROOF-329
    def test_a_slow_dotnet_test_named_as_another_but_for_case_is_started(
            self, tmp_path):
        dotnet = dict(frameworks.entry_for('dotnet'),
                      run='bash ./dotnet test --logger trx '
                          '--results-directory {report}')
        root = _project(tmp_path, tests=[dotnet])
        # A stand-in for the tool, which writes down how it was started.
        _script(root / 'dotnet', 'printf \'%s\\n\' "$@" > started-with.txt\n')
        (root / 'Shop.Tests').mkdir()
        (root / 'Shop.Tests' / 'CartTests.cs').write_text(
            'using Xunit;\n\n'
            'namespace Shop.Tests\n{\n'
            '    public class CartTests\n    {\n'
            '        // purlin: feat PROOF-1\n'
            '        [Fact]\n'
            '        public void checksout() { }\n\n'
            '        // purlin: feat PROOF-2\n'
            '        [Fact]\n'
            '        public void ChecksOut() { }\n'
            '    }\n}\n', encoding='utf-8')
        _spec(root, 'feat', rules=2, proofs=(('PROOF-1', 'RULE-1', ''),
                                             ('PROOF-2', 'RULE-2', ' @slow')))
        _code, output = _run(root, '--feature', 'feat', '--test')
        started = (root / 'started-with.txt').read_text(
            encoding='utf-8').split()
        assert started[:3] == ['test', '--logger', 'trx'], output
        assert '--filter' not in started, started
        lines = output.splitlines()
        assert ('Started 1 slow test in the dotnet suite: its command gives '
                'Purlin no way to leave one test out.') in lines, output
        assert not any(line.startswith('Left out') for line in lines), output


# `feat` of three rules. The test of PROOF-2, tagged `@slow`, writes the file
# `started` and checks nothing; the test of PROOF-3, tagged `@slow` too,
# writes `started-other`.
SETTLE_BODY = ('from src.feat import VALUE\n\n'
               '# purlin: feat PROOF-1\n'
               'def test_ok():\n'
               '    assert VALUE\n\n'
               '# purlin: feat PROOF-2\n'
               'def test_slow():\n'
               "    open('started', 'a').close()\n\n"
               '# purlin: feat PROOF-3\n'
               'def test_other_slow():\n'
               "    open('started-other', 'a').close()\n"
               '    assert VALUE\n')
CHANGES = {
    'code': ('src/feat.py', 'VALUE = 1', 'VALUE = 2'),
    'test': ('tests/test_feat.py', 'assert ok', 'assert ok or ok'),
    'spec': ('specs/a/feat.md', '- RULE-1: ', '- RULE-1: Now '),
    'back': ('src/feat.py', '# changed\n', ''),
    'nothing': ('src/feat.py', 'VALUE', 'VALUE')}


# purlin: evidence_writer PROOF-133
@pytest.mark.parametrize('commit', [(), ('--commit',)])
@pytest.mark.parametrize('what', sorted(CHANGES))
def test_a_change_made_while_the_tests_run_is_not_what_they_ran_over(
        tmp_path, what, commit):
    root = _pytest_project(tmp_path)
    _spec(root, 'feat')
    path, old, new = CHANGES[what]
    path = root / path
    (root / 'src').mkdir(exist_ok=True)
    (root / 'src' / 'feat.py').write_text('VALUE = 1\n', encoding='utf-8')
    (root / 'tests' / 'test_feat.py').write_text(
        '# purlin: feat PROOF-1\n'
        'def test_one():\n'
        '    ok = True\n'
        '    with open(%r, encoding="utf-8") as handle:\n'
        '        text = handle.read()\n'
        '    with open(%r, "w", encoding="utf-8") as handle:\n'
        '        handle.write(text.replace(%r, %r))\n'
        '    assert ok\n' % (str(path), str(path), old, new),
        encoding='utf-8')
    (root / '.gitignore').write_text(
        '.purlin/runtime/\n__pycache__/\n.pytest_cache/\n', encoding='utf-8')
    _git_repo(root)
    if what == 'back':
        with open(str(root / 'src' / 'feat.py'), 'a') as handle:
            handle.write('# changed\n')
    code, output = _run(root, '--test', '--feature', 'feat', *commit)
    moved = what != 'nothing'
    assert ('feat: files changed during the run.' in output) == moved, output
    assert _rule(root, 'feat', 'RULE-1')['cells']['passed']['word'] == (
        'out of date' if moved else 'passed'), output
    section, = _evidence(root)['platforms'].values()
    assert section['dirty'] == (what == 'back' or moved and not commit
                                or what == 'code'), output


# What another session commits while the test runs, whether the run has a test
# of its own to commit, and what the results then name.
CAME_IN = {
    'code no scope names': ('notes.txt', False, 'started', False),
    'code, over a test not committed yet': ('notes.txt', True, 'started', True),
    'its evidence alone': ('.purlin/evidence/ci/note.txt', False, 'started',
                           False),
    'its evidence alone, over a test not committed yet': (
        '.purlin/evidence/ci/note.txt', True, 'work', False)}


# purlin: evidence_writer PROOF-136
@pytest.mark.parametrize('case', sorted(CAME_IN))
def test_a_commit_that_came_in_during_the_run_is_not_what_ran(tmp_path, case):
    path, own, named, dirty = CAME_IN[case]
    body = ('import os\nimport subprocess\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_one():\n'
            '    os.makedirs(os.path.dirname(%r) or ".", exist_ok=True)\n'
            '    with open(%r, "a") as handle:\n'
            '        handle.write("theirs\\n")\n'
            '    subprocess.run(["git", "add", %r], check=True)\n'
            '    subprocess.run(["git", "commit", "-q", "-m", "theirs", "--",\n'
            '                    %r], check=True)\n' % ((path,) * 4))
    root = _pytest_project(tmp_path, body=body)
    _spec(root, 'feat')
    (root / 'src').mkdir(exist_ok=True)
    (root / 'src' / 'feat.py').write_text('VALUE = 1\n', encoding='utf-8')
    (root / '.gitignore').write_text(
        '.purlin/runtime/\n__pycache__/\n', encoding='utf-8')
    _git_repo(root)
    if own:
        (root / 'tests' / 'test_feat.py').write_text(
            body + '    # reworked\n', encoding='utf-8')
    started = _head(root)
    code, output = _run(root, '--all', '--test', '--commit')
    assert code == 0, output
    section, = _evidence(root)['platforms'].values()
    work = _git(root, 'log', '--format=%H', '--grep',
                'purlin: specs, tests and settings').strip()
    assert bool(work) == own, output
    assert section['commit'] == {'started': started, 'work': work}[named]
    assert section['dirty'] == dirty, output
    theirs = 'evidence' not in path
    lines = output.splitlines()
    assert ('Another commit came in while the tests ran. These results are '
            'recorded on %s, the commit they started on, and count as reused '
            'on %s.' % (started[:7], _git(root, 'rev-parse', 'HEAD^')[:7])
            in lines) == theirs, output
    assert ('Tests: met, 1 result reused from an earlier run' in lines) \
        == theirs, output
    assert ('Tests: met' in lines) == (not theirs), output


# purlin: run_script PROOF-441
def test_a_run_that_ends_removes_nothing_a_running_one_kept(tmp_path):
    root = _pytest_project(tmp_path)
    _spec(root, 'feat', rules=2, proofs=(('PROOF-1', 'RULE-1', ''),
                                         ('PROOF-2', 'RULE-2', '')))
    _spec(root, 'other')
    suites_set = json.loads((root / '.purlin' / 'config.json').read_text(
        encoding='utf-8'))['tests']
    shell = {'name': 'shell', 'run': '%s {files}' % sys.executable.replace(
        os.sep, '/'), 'report': None, 'format': 'exit',
        'files': ['checks/*.py']}
    _config(root, tests=[dict(suites_set[0], files=['tests/test_*.py']),
                         shell])
    (root / 'checks').mkdir()
    # The first run has read its report and is on its second suite, which has
    # written an AI's reply that no evidence names yet.
    reply = root / '.purlin/runtime/ai/feat/PROOF-9/model-a/1/reply.md'
    (root / 'checks' / 'check_feat.py').write_text(
        'import os\nimport time\n\n'
        'os.makedirs(os.path.dirname(%r), exist_ok=True)\n'
        'open(%r, "w").close()\n'
        'while not os.path.exists("go"):\n'
        '    time.sleep(0.05)\n'
        '# purlin: feat PROOF-2\n' % (str(reply), str(reply)),
        encoding='utf-8')
    (root / 'checks' / 'check_other.py').write_text(
        '# purlin: other PROOF-1\n', encoding='utf-8')
    command = [sys.executable, RUN_SCRIPT, '--project-root', str(root),
               '--test', '--feature', 'feat']
    first = subprocess.Popen(command, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, encoding='utf-8')
    try:
        while not reply.exists():
            assert first.poll() is None, first.communicate()
            time.sleep(0.05)
        kept = _kept(root)
        assert len(kept) == 1
        code, output = _run(root, '--test', '--feature', 'other')
        assert code == 0, output
        assert _kept(root) == kept, 'the report of the run going was removed'
        assert reply.exists(), 'the reply of the run going was removed'
    finally:
        (root / 'go').write_text('', encoding='utf-8')
        output = first.communicate()[0]
    assert first.returncode == 0, output
    assert _kept(root) == {_report_named(root, 'PROOF-1') + '.xml':
                           _report_named(root, 'PROOF-1')}


# purlin: evidence_writer PROOF-134
# purlin: evidence_writer PROOF-135
def test_two_runs_at_once_never_read_each_others_report(tmp_path):
    root = _pytest_project(tmp_path)
    _spec(root, 'feat')
    (root / 'tests' / 'test_feat.py').write_text(
        'import os\nimport time\n\n'
        '# purlin: feat PROOF-1\n'
        'def test_one():\n'
        '    open("started", "w").close()\n'
        '    time.sleep(2)\n', encoding='utf-8')
    command = [sys.executable, RUN_SCRIPT, '--project-root', str(root),
               '--test', '--feature', 'feat']
    first = subprocess.Popen(command, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, encoding='utf-8')
    while not (root / 'started').exists():
        assert first.poll() is None, first.communicate()
        time.sleep(0.05)
    # The second run starts nothing that writes a report: what it could
    # read is the report of the first, a pass of the test as it was.
    _config(root, tests=[dict(json.loads(
        (root / '.purlin' / 'config.json').read_text(encoding='utf-8'))
        ['tests'][0], run='sleep 3; exit 2; : {files} {report}')])
    second = subprocess.run(command, capture_output=True, encoding='utf-8')
    assert '1 rule. 1 passes its tests.' in first.communicate()[0]
    assert second.returncode == 1, second.stdout
    assert second.stdout.count(
        'Waiting for another run of this project to finish its suite.') == 1
    assert 'pytest suite: evidence missing.' in second.stdout, \
        second.stdout
    assert _passed_word(root, 'feat', 'RULE-1') != 'passed', second.stdout


CHECKS_NOTHING = "    open('started', 'a').close()\n\n"
CHECKS_THE_VALUE = ("    open('started', 'a').close()\n"
                    '    assert VALUE == 1\n\n')


@pytest.fixture
def slow_rule_settled(tmp_path, claude):
    """A git checkout of `feat` after `--all --audit` kept a bug as
    `survived` for the slow PROOF-2, its test was changed to check the value
    and `--audit --feature feat --settle RULE-2` ran.
    `(root, the settle's exit code, its output)`."""
    install, _directory = claude
    root = _pytest_project(tmp_path, body=SETTLE_BODY)
    (root / 'src').mkdir()
    (root / 'src' / 'feat.py').write_text('VALUE = 1\n', encoding='utf-8')
    _spec(root, 'feat', rules=3, proofs=(('PROOF-1', 'RULE-1', ''),
                                         ('PROOF-2', 'RULE-2', ' @slow'),
                                         ('PROOF-3', 'RULE-3', ' @slow')))
    (root / '.gitignore').write_text(
        '.purlin/runtime/\n__pycache__/\n.pytest_cache/\nstarted*\n',
        encoding='utf-8')
    _git_repo(root)
    install(answers=[{'PROOF-2': fake_claude.change(
        'src/feat.py', 'VALUE = 1', 'VALUE = 2',
        case='the value is read; the proof says 1; the changed code gives 2',
        aim='past the test')}])
    code, output = _run(root, '--all', '--audit')
    assert code == 0, output
    kept = json.loads((root / '.purlin' / 'evidence' / 'local' / 'feat.json')
                      .read_text(encoding='utf-8'))['audit']['rules']
    assert kept['RULE-2']['bugs']['PROOF-2']['result'] == 'survived', kept
    for name in ('started', 'started-other'):
        (root / name).unlink()
    path = root / 'tests' / 'test_feat.py'
    path.write_text(path.read_text(encoding='utf-8').replace(
        CHECKS_NOTHING, CHECKS_THE_VALUE), encoding='utf-8')
    install()
    code, output = _run(root, '--audit', '--feature', 'feat', '--settle',
                        'RULE-2')
    return root, code, output


class TestASettleStartsTheSlowTestOfItsRule:

    # purlin: run_script PROOF-330
    def test_the_slow_test_of_the_rule_named_is_started(
            self, slow_rule_settled):
        root, code, output = slow_rule_settled
        assert code == 0, output
        assert (root / 'started').exists(), output
        assert _proof(root, 'PROOF-2') == ('pass',
                                           'tests/test_feat.py::test_slow')

    # purlin: run_script PROOF-331
    def test_the_slow_test_of_another_rule_stays_left_out(
            self, slow_rule_settled):
        root, _code, output = slow_rule_settled
        assert ('Left out 1 slow proof: feat PROOF-3. purlin:test --all runs '
                'it when it is due.') in output.splitlines(), output
        assert not (root / 'started-other').exists(), output

    # purlin: run_script PROOF-332
    def test_the_one_command_settles_the_rule(self, slow_rule_settled):
        _root, _code, output = slow_rule_settled
        lines = output.splitlines()
        assert 'feat RULE-2   strong' in lines, output
        under = lines[lines.index('feat RULE-2   strong') + 1:][:2]
        assert ('  PROOF-2: the test now catches the bug it missed at '
                'src/feat.py:1.') in under, output
        assert not any('nothing to settle' in line for line in lines), output


# ---------------------------------------------------------------------------
# A run over every feature reads an audited anchor again
# ---------------------------------------------------------------------------

ANCHOR_TESTS = ('import os\n\n'
                '# purlin: shared PROOF-1\n'
                'def test_the_readme_is_there():\n'
                "    assert os.path.isfile('README.md')\n\n"
                '# purlin: shared PROOF-2\n'
                'def test_the_readme_holds_a_line():\n'
                "    assert open('README.md').read().strip()\n")
HOLDS_A_LINE = "    assert open('README.md').read().strip()\n"
ANCHORS_READ = ('Anchors: the spot tests read 2 audited rules again. '
                '%d spot-checked, %d weak.')
NO_BUG_FOR_AN_ANCHOR = ("No bug was planted: no bug is planted for an "
                        "anchor's rule.")


def _anchor_project(tmp_path):
    """A git checkout of `feat` and the anchor `shared`, whose two rules
    each have one passing test."""
    root = _pytest_project(tmp_path)
    _spec(root, 'feat')
    (root / 'src').mkdir()
    (root / 'src' / 'feat.py').write_text('VALUE = 1\n', encoding='utf-8')
    (root / 'README.md').write_text('one\n', encoding='utf-8')
    anchors = root / 'specs' / '_anchors'
    anchors.mkdir()
    (anchors / 'shared.md').write_text(
        '# Anchor: shared\n\n## Rules\n\n'
        '- RULE-1: The project has a readme\n'
        '- RULE-2: The readme holds a line\n\n## Proof\n\n'
        '- PROOF-1 (RULE-1): The file README.md is there\n'
        '- PROOF-2 (RULE-2): The file README.md holds a line\n',
        encoding='utf-8')
    (root / 'tests' / 'test_shared.py').write_text(ANCHOR_TESTS,
                                                   encoding='utf-8')
    (root / '.gitignore').write_text(
        '.purlin/runtime/\n/purlin-report.html\n__pycache__/\n'
        '.pytest_cache/\n', encoding='utf-8')
    _git_repo(root)
    return root


def _audited_anchor(tmp_path):
    """The anchor project after `--all --audit --commit` read both rules of
    `shared`, and `README.md` was then changed and committed."""
    root = _anchor_project(tmp_path)
    code, output = _run(root, '--all', '--audit', '--commit')
    assert code == 0, output
    assert _strong_words(root) == ['spot-checked', 'spot-checked'], output
    _readme_commit(root)
    return root


def _strong_words(root, feature='shared'):
    """The word each rule's strong cell reads, in rule order."""
    return [_rule(root, feature, rule_id)['cells']['strong']['word']
            for rule_id in ('RULE-1', 'RULE-2')]


def _audit_rules(root, feature='shared'):
    return (_evidence(root, feature).get('audit') or {}).get('rules') or {}


class TestAFullRunReadsAnAuditedAnchorAgain:

    # purlin: run_script PROOF-333
    def test_a_full_run_brings_an_audited_anchor_up_to_date(
            self, tmp_path, claude):
        _install, directory = claude
        root = _audited_anchor(tmp_path)
        asked = len(fake_claude.calls(directory))
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert ANCHORS_READ % (2, 0) in output.splitlines(), output
        assert _strong_words(root) == ['spot-checked', 'spot-checked']
        assert len(fake_claude.calls(directory)) == asked
        entry = _audit_rules(root)['RULE-1']
        assert (entry['verdict'], entry['findings'], entry['no_bug']) == (
            'spot-checked', [], [NO_BUG_FOR_AN_ANCHOR]), entry

    # purlin: run_script PROOF-334
    def test_a_test_that_can_no_longer_fail_reads_weak(self, tmp_path,
                                                       claude):
        root = _audited_anchor(tmp_path)
        path = root / 'tests' / 'test_shared.py'
        path.write_text(path.read_text(encoding='utf-8').replace(
            HOLDS_A_LINE, '    assert True\n'), encoding='utf-8')
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert ANCHORS_READ % (1, 1) in output.splitlines(), output
        entry = _audit_rules(root)['RULE-2']
        assert entry['verdict'] == 'weak', entry
        assert entry['findings'] == [
            'tests/test_shared.py::test_the_readme_holds_a_line: the check '
            'cannot fail: assert True.'], entry

    # purlin: run_script PROOF-338
    def test_a_rule_whose_test_fails_is_not_read_again(self, tmp_path,
                                                       claude):
        root = _audited_anchor(tmp_path)
        before = _audit_rules(root)['RULE-2']
        path = root / 'tests' / 'test_shared.py'
        path.write_text(path.read_text(encoding='utf-8').replace(
            HOLDS_A_LINE, '    assert not open(\'README.md\').read()\n'),
            encoding='utf-8')
        code, output = _run(root, '--all', '--test')
        assert code == 1, output
        assert ('Anchors: the spot tests read 1 audited rule again. '
                '1 spot-checked, 0 weak.') in output.splitlines(), output
        assert _audit_rules(root)['RULE-2'] == before

    # purlin: run_script PROOF-335
    def test_an_anchor_never_audited_is_left_as_it_is(self, tmp_path):
        root = _anchor_project(tmp_path)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert not [line for line in output.splitlines()
                    if line.startswith('Anchors: ')], output
        assert _audit_rules(root) == {}

    # purlin: run_script PROOF-336
    def test_a_run_of_the_anchor_alone_reads_nothing_again(self, tmp_path,
                                                           claude):
        root = _audited_anchor(tmp_path)
        code, output = _run(root, '--feature', 'shared', '--test')
        assert code == 0, output
        assert not [line for line in output.splitlines()
                    if line.startswith('Anchors: ')], output
        assert _strong_words(root) == ['out of date', 'out of date']

    # purlin: run_script PROOF-337
    def test_a_clean_run_reads_the_anchor_again_and_commits_it(
            self, tmp_path, claude):
        root = _audited_anchor(tmp_path)
        code, output = _run(root, '--clean', '--test', '--commit')
        assert code == 0, output
        assert ANCHORS_READ % (2, 0) in output.splitlines(), output
        assert _git(root, 'status', '--porcelain').strip() == '', output
        assert _strong_words(root) == ['spot-checked', 'spot-checked']


class TestNothingToRunOverAFailure:

    # purlin: run_script PROOF-282
    def test_nothing_to_run_exits_1_while_the_evidence_holds_a_failure(
            self, tmp_path):
        root = _pytest_project(tmp_path, body=(
            'import pytest\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_bad():\n'
            '    assert 1 == 2\n'))
        (root / 'src').mkdir()
        (root / 'src' / 'feat.py').write_text('VALUE = 1\n', encoding='utf-8')
        (root / '.gitignore').write_text(
            '.purlin/runtime/\n__pycache__/\n.pytest_cache/\n',
            encoding='utf-8')
        _spec(root, 'feat')
        _git_repo(root)
        code, output = _run(root, '--all', '--test')
        assert code == 1, output
        assert _started(output) == ['pytest'], output
        code, output = _run(root, '--test')
        assert any(line.startswith('Nothing to run')
                   for line in output.splitlines()), output
        assert _started(output) == [], output
        assert code == 1, output


# ---------------------------------------------------------------------------
# A test the report names differently
# ---------------------------------------------------------------------------

@pytest.fixture(scope='module')
def renamed_run(tmp_path_factory):
    """A marked test titled `adds two numbers` whose report names the
    passing case `adds  two numbers`. `(exit code, output)`."""
    root = _project(tmp_path_factory.mktemp('renamed'), tests=[{
        'name': 'vitest', 'run': 'cp canned.xml {report}',
        'report': '.purlin/runtime/reports/vitest.xml',
        'format': 'junit', 'files': ['tests/*.test.ts']}])
    _spec(root, 'feat')
    (root / 'tests').mkdir()
    (root / 'tests' / 'feat.test.ts').write_text(
        "// purlin: feat PROOF-1\n"
        "it('adds two numbers', () => {});\n", encoding='utf-8')
    (root / 'canned.xml').write_text(
        '<testsuites><testsuite name="x"><testcase '
        'classname="tests/feat.test.ts" name="adds  two numbers"/>'
        '</testsuite></testsuites>', encoding='utf-8')
    return _run(root, '--all', '--test')


class TestATestTheReportNamesDifferently:

    # purlin: run_script PROOF-292
    def test_both_names_are_shown(self, renamed_run):
        code, output = renamed_run
        assert code == 1, output
        assert ('feat PROOF-1 (RULE-1): evidence missing. The report names '
                'the test at tests/feat.test.ts:1 "adds  two numbers". Write '
                'that as its title, then run purlin:test.'
                ) in output.splitlines(), output

    # purlin: run_script PROOF-293
    def test_the_skipped_sentence_is_not_printed(self, renamed_run):
        _code, output = renamed_run
        assert 'Check that it ran and was not skipped' not in output


# ---------------------------------------------------------------------------
# The files a run over every feature hands a suite
# ---------------------------------------------------------------------------

class TestAllHandsTheSuiteItsFiles:

    # purlin: run_script PROOF-294
    def test_a_project_with_its_pytest_settings_in_a_subfolder_passes(
            self, tmp_path):
        root = _project(tmp_path, tests=[suites.pytest_suite(
            files=('**/test_*.py',))])
        _spec(root, 'feat', scope='pipeline/')
        (root / 'pipeline' / 'tests').mkdir(parents=True)
        (root / 'pipeline' / 'pyproject.toml').write_text(
            '[tool.pytest.ini_options]\ntestpaths = ["tests"]\n'
            'pythonpath = ["."]\n', encoding='utf-8')
        (root / 'pipeline' / 'rgm.py').write_text('VALUE = 1\n',
                                                  encoding='utf-8')
        (root / 'pipeline' / 'tests' / 'test_feat.py').write_text(
            'from rgm import VALUE\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_ok():\n    assert VALUE == 1\n', encoding='utf-8')
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert [(entry['id'], entry['result'])
                for entry in _proofs(root, 'feat')] == [
            ('PROOF-1', 'pass')], output

    # purlin: run_script PROOF-295
    def test_a_command_past_the_limit_is_started_with_no_file_list(
            self, tmp_path):
        command = ('%s -m pytest -q -p no:cacheprovider %%s '
                   '--junitxml=.purlin/runtime/reports/pytest.xml'
                   % suites.PYTHON)
        crowded = ('The pytest suite has 160 test files, more than one '
                   'command line holds, so it runs with no file list.')

        def run(name, length):
            """A project of 160 marked test files whose names are padded
            until the command naming them all is `length` characters, run
            with `--all --test`. `(root, the paths, exit code, lines)`."""
            root = _project(tmp_path / name, tests=[suites.pytest_suite(
                files=('tests/**/test_*.py',))])
            _spec(root, 'feat')
            (root / 'tests').mkdir()
            spare = length - len(command % ' '.join(
                'tests/test_n%03d.py' % index for index in range(160)))
            pad, more = divmod(spare, 160)
            paths = []
            for index in range(160):
                paths.append('tests/test_n%03d%s.py' % (
                    index, 'x' * (pad + (1 if index < more else 0))))
                (root / paths[-1]).write_text(
                    '# purlin: feat PROOF-1\n'
                    'def test_n%03d():\n    assert True\n' % index,
                    encoding='utf-8')
            assert len(command % ' '.join(paths)) == length
            code, output = _run(root, '--all', '--test')
            return root, paths, code, output.splitlines()

        # At 30,000 characters the command names all 160 files: the command
        # the suite starts is the one measured here, character for character.
        _root, paths, _code, lines = run('at', 30000)
        assert crowded not in lines, lines
        assert [line for line in lines if line.startswith('Running ')] == [
            'Running pytest: ' + command % ' '.join(paths)], lines
        # One character more passes 30,000: the line is printed and the
        # command, the whole of it, names no test file.
        root, _paths, code, lines = run('past', 30001)
        assert lines.count(crowded) == 1, lines
        started = [line for line in lines if line.startswith('Running ')]
        assert started == [
            'Running pytest: %s -m pytest -q -p no:cacheprovider '
            '--junitxml=.purlin/runtime/reports/pytest.xml'
            % suites.PYTHON], lines
        assert lines.index(crowded) < lines.index(started[0]), lines
        assert {entry['result'] for entry in _proofs(root, 'feat')} == {
            'pass'}, lines
        assert len(_proofs(root, 'feat')) == 160 and code == 0, lines


# ---------------------------------------------------------------------------
# The line a suite starts on
# ---------------------------------------------------------------------------

class TestTheLineASuiteStartsOn:

    # purlin: run_script PROOF-296
    def test_the_line_is_out_before_the_command_ends(self, tmp_path):
        command = ('while [ ! -f go ]; do sleep 0.1; done; '
                   'cp canned.xml {report}')
        root = _project(tmp_path, tests=[{
            'name': 'slow', 'run': command,
            'report': '.purlin/runtime/reports/slow.xml',
            'format': 'junit', 'files': ['tests/test_*.py']}])
        _spec(root, 'feat')
        (root / 'tests').mkdir()
        (root / 'tests' / 'test_feat.py').write_text(
            '# purlin: feat PROOF-1\ndef test_ok():\n    pass\n',
            encoding='utf-8')
        (root / 'canned.xml').write_text(
            '<testsuite><testcase classname="tests.test_feat" '
            'name="test_ok"/></testsuite>', encoding='utf-8')
        running = subprocess.Popen(
            [sys.executable, RUN_SCRIPT, '--project-root', str(root),
             '--all', '--test'], stdout=subprocess.PIPE,
            stdin=subprocess.DEVNULL, encoding='utf-8', cwd=str(root))
        try:
            first = running.stdout.readline().rstrip('\n')
            waiting = running.poll() is None
            (root / 'go').write_text('', encoding='utf-8')
            rest, _err = running.communicate(timeout=120)
        finally:
            if running.poll() is None:
                running.kill()
        assert first == 'Running slow: ' + command.replace(
            '{report}', '.purlin/runtime/reports/slow.xml'), first + rest
        assert waiting, first + rest
        assert running.returncode == 0, first + rest

    # purlin: run_script PROOF-297
    def test_an_exit_suite_counts_its_files(self, tmp_path):
        root = _project(tmp_path, tests=[suites.shell_suite()])
        _spec(root, 'feat')
        for name in ('a', 'b'):
            _script(root / ('%s.test.sh' % name),
                    '# purlin: feat PROOF-1\ntrue\n')
        _code, output = _run(root, '--all', '--test')
        assert ('Running shell: bash {files}, once for each of 2 files'
                in output.splitlines()), output


# ---------------------------------------------------------------------------
# A changed tests setting
# ---------------------------------------------------------------------------

def _setting_gains_v(root):
    path = root / '.purlin' / 'config.json'
    config = json.loads(path.read_text(encoding='utf-8'))
    config['tests'][0]['run'] = config['tests'][0]['run'].replace(
        ' -q ', ' -q -v ')
    path.write_text(json.dumps(config), encoding='utf-8')


class TestAChangedTestsSetting:

    @staticmethod
    def _about_the_setting(lines):
        return [line for line in lines if 'tests setting' in line
                or 'Every result is out of date.' in line]

    # purlin: states PROOF-306
    def test_the_status_reads_as_before(self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        before = purlin_status.sync_status(str(root)).splitlines()
        _setting_gains_v(root)
        after = purlin_status.sync_status(str(root)).splitlines()
        assert self._about_the_setting(after) == [], after
        assert not [line for line in after if 'out of date' in line], after
        # Every line but the last, those naming the uncommitted settings
        # file and those counting the results as reused reads as it did.
        def same(lines):
            return [line.split(', 2 results reused')[0] for line in lines[:-1]
                    if 'config.json' not in line and 'not committed' not in
                    line and 'are reused from' not in line]
        assert same(after) == same(before), (before, after)
        assert after[-1] == (
            'Every rule passes its tests on the committed evidence. Before a '
            'sign-off, run purlin:test --all --commit: the test command '
            'changed since these results were taken.'), after[-1]

    # purlin: states PROOF-307
    def test_an_edited_test_file_alone_is_out_of_date(self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        test = root / 'tests' / 'test_login.py'
        test.write_text(test.read_text(encoding='utf-8') + '# edited\n',
                        encoding='utf-8')
        lines = purlin_status.sync_status(str(root)).splitlines()
        assert self._about_the_setting(lines) == [], lines
        assert any('tests changed since' in line or 'to test' in line
                   for line in lines), lines

    # purlin: run_script PROOF-298
    def test_the_run_selects_nothing_for_it(self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        _setting_gains_v(root)
        _code, output = _run(root, '--test')
        lines = output.splitlines()
        assert self._about_the_setting(lines) == [], output
        assert any(line.startswith('Nothing to run:') for line in lines), \
            output


# ---------------------------------------------------------------------------
# A marker Purlin 0.9.5 wrote that is still in a test
# ---------------------------------------------------------------------------

class TestAMarkerFrom095StillInATest:

    # purlin: run_script PROOF-302
    def test_the_run_says_so_once_in_its_status(self, tmp_path):
        root = _pytest_project(tmp_path, body='')
        (root / 'tests' / 'test_feat.py').write_text(
            'import pytest\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_ok():\n'
            '    assert True\n'
            '@pytest.mark.proof("feat", "PROOF-1b", "RULE-1")\n'
            'def test_more():\n'
            '    assert True\n', encoding='utf-8')
        _spec(root, 'feat')
        _git_repo(root)
        code, output = _run(root, '--all', '--test')
        lines = output.splitlines()
        said = ['tests/test_feat.py:6: marker from Purlin 0.9.5. It is not '
                'read. Write the proof with purlin:spec, put the comment '
                'above the test, and take the old tag out.',
                '  tests/test_feat.py:6  feat RULE-1']
        assert code == 0, output
        assert lines.count(said[0]) == 1, output
        at = lines.index(said[0])
        assert lines[at:at + 2] == said, output
        assert output.count('marker from Purlin 0.9.5') == 1, output
        assert at > next(
            index for index, line in enumerate(lines)
            if line.startswith('Purlin status:')), output


# ---------------------------------------------------------------------------
# What `--commit` left uncommitted
# ---------------------------------------------------------------------------

STILL_DO = ('Commit them, then run purlin:test --all --commit again: a '
            'sign-off needs results taken with nothing uncommitted.')


class TestWhatCommitLeftUncommitted:

    @staticmethod
    def _checkout(tmp_path, others):
        """A committed checkout of `feat` and the files `others`; the spec
        and each of `others` are then edited, and `--all --test --commit`
        runs. Its output's lines."""
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        (root / '.gitignore').write_text('.purlin/runtime/\n__pycache__/\n'
                                         '.pytest_cache/\n', encoding='utf-8')
        for rel in others:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text('one\n', encoding='utf-8')
        _git_repo(root)
        spec = root / 'specs' / 'a' / 'feat.md'
        spec.write_text(spec.read_text(encoding='utf-8') + '\n',
                        encoding='utf-8')
        for rel in others:
            (root / rel).write_text('two\n', encoding='utf-8')
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        return output.splitlines()

    # purlin: run_script PROOF-299
    def test_one_file_left_is_named_with_what_to_do(self, tmp_path):
        lines = self._checkout(tmp_path, ['src/other.py'])
        at = lines.index('1 file is still not committed:')
        assert lines[at + 1:at + 3] == ['  src/other.py', STILL_DO], lines
        assert lines.index('Evidence committed.') < at, lines

    # purlin: run_script PROOF-300
    def test_twelve_files_left_name_ten_and_count_two(self, tmp_path):
        names = ['notes/n%02d.txt' % index for index in range(1, 13)]
        lines = self._checkout(tmp_path, names)
        at = lines.index('12 files are still not committed:')
        assert lines[at + 1:at + 12] == ['  %s' % name
                                         for name in names[:10]] + [
            '  and 2 more'], lines

    # purlin: run_script PROOF-301
    def test_nothing_left_prints_no_such_line(self, tmp_path):
        lines = self._checkout(tmp_path, [])
        assert not [line for line in lines
                    if 'still not committed' in line], lines


# ---------------------------------------------------------------------------
# A number the branch this one joins took too, moved before the commit
# ---------------------------------------------------------------------------

def _two_rules(root, name, first, second=None):
    """The spec and the marked tests of `name`: `RULE-1`, and `RULE-2`
    reading `second` with a proof and a test, where given."""
    rules, proofs, tests = ['- RULE-1: %s' % first], [
        '- PROOF-1 (RULE-1): see one'], ''
    for number in (1, 2) if second else (1,):
        tests += ('# purlin: %s PROOF-%d\ndef test_%d():\n    pass\n\n\n'
                  % (name, number, number))
    if second:
        rules.append('- RULE-2: %s' % second)
        proofs.append('- PROOF-2 (RULE-2): see %s' % second)
    (root / 'specs' / 'a').mkdir(parents=True, exist_ok=True)
    (root / 'tests').mkdir(exist_ok=True)
    (root / 'specs' / 'a' / ('%s.md' % name)).write_text('\n'.join(
        ['# Feature: %s' % name, '', '> Scope: src/%s.py' % name, '',
         '## Rules', ''] + rules + ['', '## Proof', ''] + proofs) + '\n',
        encoding='utf-8')
    (root / 'tests' / ('test_%s.py' % name)).write_text(
        tests, encoding='utf-8')


def _numbers_taken(tmp_path, names=('feat',), first=('one', 'one')):
    """A clone whose branch `feature` added and committed `RULE-2: B` to each
    of `names`, whose `origin/main`, fetched, has since given `RULE-2` to
    `A`. `first` is what `RULE-1` then reads on each side."""
    def write(root, rule, second, message):
        for name in names:
            _two_rules(root, name, rule, second)
        _git(root, 'add', '-A')
        _git(root, 'commit', '-q', '-m', message)

    host = _project(tmp_path)
    (host / '.gitignore').write_text('.purlin/runtime/\n__pycache__/\n'
                                     '.pytest_cache/\n', encoding='utf-8')
    (host / 'src').mkdir()
    for name in names:
        (host / 'src' / ('%s.py' % name)).write_text('x = 1\n',
                                                     encoding='utf-8')
        _two_rules(host, name, 'one')
    _git_repo(host)
    root = tmp_path / 'checkout'
    _git(tmp_path, 'clone', '-q', str(host), str(root))
    for key, value in (('user.email', 'dev@example.com'),
                       ('user.name', 'Dev'), ('commit.gpgsign', 'false')):
        _git(root, 'config', key, value)
    _git(root, 'checkout', '-q', '-b', 'feature')
    write(root, first[0], 'B', 'the branch takes RULE-2')
    write(host, first[1], 'A', 'main takes RULE-2')
    _git(root, 'fetch', '-q')
    return root


NUMBERS_LEFT = ('Nothing was run and nothing was committed. Do what the '
                'lines above say, then run purlin:test --commit again.')


class TestTheNumbersMovedBeforeACommit:

    # purlin: run_script PROOF-421
    def test_a_number_taken_moves_before_the_tests_run(self, tmp_path):
        root = _numbers_taken(tmp_path)
        code, output = _run(root, '--all', '--test', '--commit')
        lines = output.splitlines()
        assert code == 0, output
        moved = lines.index('feat: RULE-2 at line 8 becomes RULE-3: "B". '
                            'origin/main holds RULE-2 with other text.')
        ran = [at for at, line in enumerate(lines)
               if line.startswith('Running ')]
        assert ran and moved < ran[0], output
        assert 'Nothing is committed.' not in output, output
        assert '- RULE-3: B' in _git(
            root, 'show', 'HEAD:specs/a/feat.md').splitlines(), output
        assert 'Nothing to run' in _run(root, '--test')[1]

    # purlin: run_script PROOF-422
    def test_with_no_branch_to_compare_with_nothing_is_said(self, tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        _git_repo(root)
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        assert 'Evidence committed.' in output, output
        for said in ('renumber', 'Renumbered', 'was not reached'):
            assert said not in output, output

    # purlin: run_script PROOF-423
    def test_what_is_left_for_a_person_stops_the_run(self, tmp_path):
        root = _numbers_taken(tmp_path, first=('one of ours', 'one of theirs'))
        spec = root / 'specs' / 'a' / 'feat.md'
        subprocess.run(['git', 'merge', '-q', 'origin/main'], cwd=str(root),
                       capture_output=True)
        head = _head(root)
        assert b'<<<<<<<' in spec.read_bytes()
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 1, output
        assert output.splitlines()[-1] == NUMBERS_LEFT, output
        assert 'Running ' not in output, output
        assert b'- RULE-1: one of ours\n' in spec.read_bytes()
        assert _head(root) == head

    # purlin: run_script PROOF-424
    def test_a_run_of_one_feature_moves_its_numbers_alone(self, tmp_path):
        root = _numbers_taken(tmp_path, names=('feat', 'other'))
        feat = (root / 'specs' / 'a' / 'feat.md').read_bytes()
        code, output = _run(root, '--feature', 'other', '--test', '--commit')
        assert code == 0, output
        assert '- RULE-3: B' in (root / 'specs' / 'a' / 'other.md').read_text(
            encoding='utf-8'), output
        assert (root / 'specs' / 'a' / 'feat.md').read_bytes() == feat


# ---------------------------------------------------------------------------
# The test files a full run leaves out
# ---------------------------------------------------------------------------

def _with_unmarked(tmp_path, count):
    """A project whose one marked test passes, beside `count` test files
    that carry no marker and whose test fails."""
    root = _pytest_project(tmp_path)
    for index in range(1, count + 1):
        (root / 'tests' / ('test_plain_%02d.py' % index)).write_text(
            'def test_plain():\n    assert False\n', encoding='utf-8')
    _spec(root, 'feat')
    return root


class TestTheTestFilesAFullRunLeavesOut:

    # purlin: run_script PROOF-303
    def test_twelve_are_counted_under_the_markers_line(self, tmp_path):
        root = _with_unmarked(tmp_path, 12)
        code, output = _run(root, '--all', '--test')
        lines = output.splitlines()
        at = lines.index('Markers: 1 tied to a test, 0 not tied.')
        assert lines[at + 1] == ('12 test files carry no marker and were '
                                 'not run.'), output
        assert code == 0, output
        running = [line for line in lines if line.startswith('Running ')]
        assert len(running) == 1 and 'tests/test_feat.py' in running[0], output
        assert 'test_plain' not in running[0], output

    # purlin: run_script PROOF-304
    def test_one_reads_carries(self, tmp_path):
        root = _with_unmarked(tmp_path, 1)
        _code, output = _run(root, '--all', '--test')
        lines = output.splitlines()
        at = lines.index('Markers: 1 tied to a test, 0 not tied.')
        assert lines[at + 1] == ('1 test file carries no marker and was not '
                                 'run.'), output

    # purlin: run_script PROOF-305
    def test_with_none_nothing_is_said(self, tmp_path):
        root = _with_unmarked(tmp_path, 0)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert 'no marker' not in output, output

    # purlin: run_script PROOF-306
    def test_a_run_without_all_says_nothing(self, tmp_path):
        root = _with_unmarked(tmp_path, 12)
        code, output = _run(root, '--feature', 'feat', '--test')
        assert code == 0, output
        assert 'no marker' not in output, output

    # purlin: run_script PROOF-307
    def test_a_suite_started_whole_runs_them_and_counts_none(self, tmp_path):
        whole = suites.pytest_suite()
        whole['run'] = whole['run'].replace('{files}', 'tests')
        root = _project(tmp_path, tests=[whole])
        (root / 'tests').mkdir()
        (root / 'tests' / 'test_feat.py').write_text(
            '# purlin: feat PROOF-1\ndef test_ok():\n    pass\n',
            encoding='utf-8')
        (root / 'tests' / 'test_plain_01.py').write_text(
            'def test_plain():\n    pass\n', encoding='utf-8')
        _spec(root, 'feat')
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert _ran(root) == ['test_ok', 'test_plain'], output
        assert 'no marker' not in output, output


# ---------------------------------------------------------------------------
# A run over every feature reuses what did not change
# ---------------------------------------------------------------------------

def _readme_commit(root, text='two\n'):
    """Change and commit `README.md`, which no feature's scope names. The
    new commit."""
    (root / 'README.md').write_text(text, encoding='utf-8')
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', 'docs: the readme')
    return _head(root)


def _section(root, feature, source='local', os_name=None):
    return _evidence(root, feature, source)['platforms'][os_name or HERE_OS]


def _later():
    """A report's time a few seconds after now, later than any commit."""
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(time.time() + 5))


OTHER_OS = 'windows' if HERE_OS != 'windows' else 'linux'


def _other_system_section(root, feature='export', machine='other-box',
                          fingerprint=None):
    """Write and commit `ci/<feature>.json` holding one section for another
    system, a copy of this system's as another machine took it. The
    section."""
    local = _evidence(root, feature)
    section = dict(local['platforms'][HERE_OS], machine=machine,
                   email='ci@example.com', runner='ci',
                   at='2026-01-02T03:04:05Z')
    if fingerprint is not None:
        section['fingerprint'] = fingerprint
    path = root / '.purlin' / 'evidence' / 'ci' / ('%s.json' % feature)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(local, source='ci',
                                    platforms={OTHER_OS: section}),
                               indent=2, sort_keys=True) + '\n',
                    encoding='utf-8')
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', 'purlin: evidence from the other box')
    return section


class TestResultsAReportGave:
    """`--all` carries a report's results only where the report holds the
    time its tests ran."""

    @staticmethod
    def _recorded(root, action, timestamp):
        """`login`'s results of this system from a report, the only ones the
        checkout `root` holds, committed; then a commit of `README.md`."""
        shutil.rmtree(str(root / '.purlin' / 'evidence'))
        (root / 'out.xml').write_text(
            '<testsuites><testsuite name="s"%s><testcase '
            'classname="tests.test_login" name="test_login" time="0.1"/>'
            '</testsuite></testsuites>' % (
                ' timestamp="%s"' % timestamp if timestamp else ''),
            encoding='utf-8')
        code, output = _run(root, action, '--from-report', 'out.xml')
        assert code == 0, output
        os.remove(str(root / 'out.xml'))
        _git(root, 'add', '-A')
        _git(root, 'commit', '-q', '-m', 'purlin: evidence from a report')
        _readme_commit(root, 'after %s %s\n' % (action, timestamp))

    # purlin: run_script PROOF-405
    def test_all_runs_what_a_report_with_no_time_gave(self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        self._recorded(root, '--test', None)
        section = _section(root, 'login')
        assert section['reports'] and [
            entry['from_report'] for entry in section['proofs']] == [
                {'at': '', 'machine': platform.node(), 'commit': ''}]
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0 and 'Ran ' in output, output
        section = _section(root, 'login')
        assert 'reports' not in section and not [
            entry for entry in section['proofs'] if 'from_report' in entry]
        _readme_commit(root, 'again\n')
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert 'carried' in _section(root, 'login')['proofs'][0], output

    # purlin: run_script PROOF-406
    def test_all_carries_a_report_that_holds_a_time(self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        for action, source in (('--test', 'local'), ('--ci', 'ci')):
            self._recorded(root, action, _later())
            taken = _section(root, 'login', source)['commit']
            code, output = _run(root, '--all', '--test')
            assert code == 0, output
            section = _section(root, 'login', source)
            assert section['commit'] == _head(root) != taken
            assert {entry['carried']['commit']
                    for entry in section['proofs']} == {taken}
            assert all(entry['from_report']['at']
                       for entry in section['proofs'])
            _git(root, 'add', '-A')
            _git(root, 'commit', '-q', '-m', 'purlin: evidence')
        self._recorded(root, '--ci', None)
        path = root / '.purlin' / 'evidence' / 'ci' / 'login.json'
        before = path.read_bytes()
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert path.read_bytes() == before


class TestARunOverEveryFeatureCarriesForward:
    """`--all` runs what changed and records the rest again on this commit."""

    # purlin: run_script PROOF-308
    def test_all_runs_the_changed_feature_alone(self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        (root / 'src' / 'login.py').write_text('VALUE = 2\n',
                                               encoding='utf-8')
        _git(root, 'commit', '-q', '-am', 'login returns 2')
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        assert _started(output) == ['pytest'], output
        assert _ran(root) == ['test_login'], output

    # purlin: run_script PROOF-309
    def test_a_failing_feature_runs_again_with_nothing_changed(
            self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        test = root / 'tests' / 'test_export.py'
        test.write_text(test.read_text(encoding='utf-8').replace(
            'assert True', 'assert False'), encoding='utf-8')
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 1 and _ran(root) == ['test_export'], output
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 1, output
        assert _ran(root) == ['test_export'], output
        assert _started(output) == ['pytest'], output

    # purlin: run_script PROOF-369
    def test_a_spec_that_names_no_files_runs_with_nothing_changed(
            self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        _spec(root, 'login', scope=None)
        _git(root, 'commit', '-q', '-am', 'login names no files')
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        # The first run's report is taken away, so the report read below is
        # the second run's own.
        (root / REPORTS_REL / 'pytest.xml').unlink()
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        assert _ran(root) == ['test_login'], output

    # purlin: run_script PROOF-310
    def test_an_anchor_runs_with_nothing_changed(self, tmp_path):
        root, _sha = _touched_project(tmp_path, names=('export',))
        anchors = root / 'specs' / '_anchors'
        anchors.mkdir()
        (anchors / 'shared.md').write_text(
            '# Anchor: shared\n\n## Rules\n\n- RULE-1: every answer is JSON\n'
            '\n## Proof\n\n- PROOF-1 (RULE-1): an answer parses as JSON\n',
            encoding='utf-8')
        (root / 'tests' / 'test_shared.py').write_text(
            'import pytest\n\n'
            '# purlin: shared PROOF-1\n'
            'def test_shared():\n'
            '    assert True\n', encoding='utf-8')
        _git(root, 'add', '-A')
        _git(root, 'commit', '-q', '-m', 'the anchor shared')
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        # The first run's report is taken away, so the report read below is
        # the second run's own. git ignores it: no spec, test or code
        # changed between.
        (root / REPORTS_REL / 'pytest.xml').unlink()
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        assert _ran(root) == ['test_shared'], output

    # purlin: run_script PROOF-311
    def test_a_section_taken_with_uncommitted_changes_runs_again(
            self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        (root / 'notes.txt').write_text('a note\n', encoding='utf-8')
        code, output = _run(root, '--feature', 'export', '--test')
        assert code == 0 and _section(root, 'export')['dirty'] is True, output
        _git(root, 'add', '-A')
        _git(root, 'commit', '-q', '-m', 'a note and the evidence')
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        assert _ran(root) == ['test_export'], output
        assert _section(root, 'export')['dirty'] is False

    # purlin: run_script PROOF-312
    def test_a_carried_section_names_this_commit_and_the_run_that_took_it(
            self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        taken = _section(root, 'export')
        later = _readme_commit(root)
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        assert _started(output) == [], output
        section = _section(root, 'export')
        assert taken['commit'] != later and section['commit'] == later
        assert [entry.get('carried') for entry in section['proofs']] == [{
            'commit': taken['commit'], 'at': taken['at'],
            'machine': taken['machine'], 'email': taken['email']}], section
        for key in ('at', 'machine', 'email', 'runner', 'dirty',
                    'fingerprint', 'rules'):
            assert section[key] == taken[key], key
        assert _git(root, 'status', '--porcelain', '--',
                    '.purlin/evidence').strip() == '', output

    # purlin: run_script PROOF-313
    def test_a_second_carry_keeps_the_first_run_named(self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        taken = _section(root, 'export')
        _readme_commit(root)
        _run(root, '--all', '--test', '--commit')
        latest = _readme_commit(root, 'three\n')
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        section = _section(root, 'export')
        assert section['commit'] == latest, section
        assert section['proofs'][0]['carried']['commit'] == taken['commit']

    # purlin: run_script PROOF-314
    def test_a_run_with_nothing_committed_since_leaves_the_files_alone(
            self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        names = ('login', 'export')
        taken = {name: _section(root, name)['commit'] for name in names}
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        for name in names:
            section = _section(root, name)
            assert [section['commit']] + [
                entry['carried']['commit'] for entry in section['proofs']
            ] == [taken[name]] * 2, section
        before = {name: _file(root, '.purlin/evidence/local/%s.json' % name)
                  for name in ('login', 'export')}
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        assert 'Evidence unchanged.' in output.splitlines(), output
        assert not any(line.startswith('Evidence written')
                       for line in output.splitlines()), output
        assert before == {
            name: _file(root, '.purlin/evidence/local/%s.json' % name)
            for name in ('login', 'export')}

    # purlin: run_script PROOF-315
    # purlin: run_script PROOF-322
    def test_another_systems_section_is_carried_and_committed(self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        taken = _other_system_section(root)
        later = _readme_commit(root)
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        section = _section(root, 'export', 'ci', OTHER_OS)
        assert section['commit'] == later, section
        assert section['machine'] == 'other-box', section
        assert [entry.get('carried') for entry in section['proofs']] == [{
            'commit': taken['commit'], 'at': '2026-01-02T03:04:05Z',
            'machine': 'other-box', 'email': 'ci@example.com'}], section
        assert _git(root, 'status', '--porcelain', '--',
                    '.purlin/evidence').strip() == '', output
        assert ('Reused the %s results of 1 feature.'
                % purlin_evidence.os_word(OTHER_OS)) in output.splitlines()

    # purlin: run_script PROOF-316
    def test_another_systems_section_over_other_code_is_left_as_it_was(
            self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        _other_system_section(root, fingerprint={
            'spec': 'a', 'code': 'b', 'tests': 'c'})
        before = _file(root, '.purlin/evidence/ci/export.json')
        _readme_commit(root)
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        assert _file(root, '.purlin/evidence/ci/export.json') == before
        assert not any(line.startswith('Carried the ')
                       for line in output.splitlines()), output

    # purlin: run_script PROOF-317
    def test_the_run_says_how_many_it_ran_and_how_many_it_carried(
            self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        (root / 'src' / 'login.py').write_text('VALUE = 2\n',
                                               encoding='utf-8')
        _git(root, 'commit', '-q', '-am', 'login returns 2')
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        assert ('Ran pytest on 1 feature and reused the results of 1. purlin:test '
                '--clean runs every test.') in output.splitlines(), output

    # purlin: run_script PROOF-318
    def test_a_run_that_carries_every_feature_says_so(self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        _readme_commit(root)
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        assert ('Ran nothing on 0 features and reused the results of 2. '
                'purlin:test --clean runs every test.'
                ) in output.splitlines(), output

    # purlin: run_script PROOF-319
    def test_clean_takes_every_result_again(self, tmp_path):
        root, _sha = _touched_project(tmp_path)
        _readme_commit(root)
        _run(root, '--all', '--test', '--commit')
        assert 'carried' in _section(root, 'export')['proofs'][0]
        code, output = _run(root, '--clean', '--test', '--commit')
        assert code == 0, output
        assert _ran(root) == ['test_export', 'test_login'], output
        assert 'Ran pytest on 2 features.' in output.splitlines(), output
        for name in ('login', 'export'):
            assert all('carried' not in entry
                       for entry in _section(root, name)['proofs']), name

    # purlin: run_script PROOF-320
    def test_clean_with_a_feature_named_is_refused(self, tmp_path):
        code, output = _run(_project(tmp_path),
                            '--clean', '--feature', 'feat', '--test')
        lines = output.splitlines()
        assert code == 2, output
        # The refusal first, then the usage line, and one of each.
        assert lines[0] == 'purlin: name features or --clean, not both.', \
            output
        assert lines[1].startswith('Usage: purlin_run.py'), output
        assert [index for index, line in enumerate(lines)
                if line.startswith(('purlin:', 'Usage:'))] == [0, 1], output
        # The usage whole: every form of the command under its first, the
        # form `--clean` goes in among them, and nothing after it.
        assert len(lines) > 2 and all(
            line.startswith('       purlin_run.py ')
            for line in lines[2:]), output
        assert [line for line in lines[2:] if line.startswith(
            '       purlin_run.py --clean --test ')] == [lines[2]], output

    # purlin: run_script PROOF-321
    def test_clean_beside_ci_is_refused(self, tmp_path):
        code, output = _run(_project(tmp_path), '--clean', '--ci')
        lines = output.splitlines()
        assert code == 2, output
        # The refusal as one whole line, first, then the usage line.
        assert lines[0] == 'purlin: --clean goes with --test.', output
        assert lines[1].startswith('Usage: purlin_run.py'), output
        assert [index for index, line in enumerate(lines)
                if line.startswith(('purlin:', 'Usage:'))] == [0, 1], output


SIGN_SCRIPT = os.path.join(REPO, 'scripts', 'review', 'sign.py')


def _shown(root):
    """`purlin:sign --show` for the version 1.0.0. `(exit, lines)`."""
    result = subprocess.run(
        [sys.executable, SIGN_SCRIPT, '--show', '--version', '1.0.0',
         '--project-root', str(root)], capture_output=True, encoding='utf-8')
    return result.returncode, (result.stdout + result.stderr).splitlines()


def _signable_project(tmp_path):
    """`_touched_project`, ignoring the dashboard's files as setup has git
    do, then `README.md` changed and committed. `(root, that commit)`."""
    root, _sha = _touched_project(tmp_path)
    with open(str(root / '.gitignore'), 'a', encoding='utf-8') as handle:
        handle.write('/purlin-report.html\n')
    return root, _readme_commit(root)


class TestASignOffAfterARunOverEveryFeature:

    # purlin: signatures PROOF-292
    def test_results_carried_onto_this_commit_count(self, tmp_path):
        root, _later = _signable_project(tmp_path)
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0 and _started(output) == [], output
        code, lines = _shown(root)
        assert code == 0, lines
        assert not any(line.startswith('No sign-off') for line in lines), lines
        assert lines[0].startswith('Reused from earlier runs by '
                                   'dev@example.com on '), lines

    # purlin: signatures PROOF-293
    def test_a_project_run_in_part_is_still_refused(self, tmp_path):
        root, later = _signable_project(tmp_path)
        code, output = _run(root, '--feature', 'login', '--test', '--commit')
        assert code == 0, output
        assert _shown(root) == (1, [
            'No sign-off: these results are not recorded on this version of '
            'the code, %s: export on %s. Run purlin:test --all --commit, then '
            'purlin:sign.' % (_head(root)[:7],
                              purlin_evidence.os_word(HERE_OS))])
        assert later != _head(root)


# ---------------------------------------------------------------------------
# The reports a run keeps
# ---------------------------------------------------------------------------

def _kept(root):
    """`{file name: sha256 of its bytes}` under `.purlin/runtime/kept/`."""
    import hashlib
    folder = root / '.purlin' / 'runtime' / 'kept'
    if not folder.is_dir():
        return {}
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(folder.iterdir())}


def _report_named(root, proof_id, feature='feat'):
    (entry,) = [entry for entry in _proofs(root, feature)
                if entry['id'] == proof_id]
    return entry['reported']['report']['sha256']


class TestTheReportsARunKeeps:

    # purlin: run_script PROOF-339
    def test_the_report_is_kept_under_its_sha256(self, tmp_path):
        import hashlib
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        code, output = _run(root, '--feature', 'feat', '--test')
        assert code == 0, output
        report = root / '.purlin' / 'runtime' / 'reports' / 'pytest.xml'
        sha = hashlib.sha256(report.read_bytes()).hexdigest()
        assert _report_named(root, 'PROOF-1') == sha
        assert _kept(root) == {sha + '.xml': sha}

    # purlin: run_script PROOF-340
    def test_a_report_no_evidence_names_is_removed(self, tmp_path):
        root = _pytest_project(tmp_path)
        _spec(root, 'feat')
        assert _run(root, '--feature', 'feat', '--test')[0] == 0
        first = _report_named(root, 'PROOF-1')
        # The test now fails, so the next run replaces the section.
        (root / 'tests' / 'test_feat.py').write_text(
            'import pytest\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_ok():\n'
            '    assert 2 + 2 == 5, "the sum was wrong"\n',
            encoding='utf-8')
        assert _run(root, '--feature', 'feat', '--test')[0] == 1
        second = _report_named(root, 'PROOF-1')
        assert second != first
        assert _kept(root) == {second + '.xml': second}

    # purlin: run_script PROOF-341
    def test_a_carried_slow_result_keeps_its_own_report(self, tmp_path):
        root, taken = TestSlowProofs._carried_after_another_commit(tmp_path)
        (then,) = [entry for entry in taken['proofs']
                   if entry['id'] == 'PROOF-2']
        section = _evidence(root)['platforms'][HERE_OS]
        (slow,) = [entry for entry in section['proofs']
                   if entry['id'] == 'PROOF-2']
        (fast,) = [entry for entry in section['proofs']
                   if entry['id'] == 'PROOF-1']
        assert 'carried' in slow and slow['result'] == 'pass', slow
        assert slow['reported'] == then['reported']
        earlier = then['reported']['report']['sha256']
        later = fast['reported']['report']['sha256']
        assert earlier != later
        assert _kept(root) == {earlier + '.xml': earlier,
                               later + '.xml': later}

    # purlin: run_script PROOF-342
    def test_a_report_read_from_the_output_is_kept_as_it_was_printed(
            self, tmp_path):
        import hashlib
        root = tmp_path / 'go'
        shutil.copytree(os.path.join(REPO, 'dev', 'fixtures', 'reports', 'go'),
                        str(root))
        (root / '.purlin').mkdir()
        (root / '.purlin' / 'config.json').write_text(json.dumps({
            'version': purlin_payload.PURLIN_VERSION, 'tests': [{
                'name': 'go', 'run': 'cat report.json', 'report': '-',
                'format': 'gotest', 'files': ['**/*_test.go']}]}),
            encoding='utf-8')
        (root / 'specs' / 'shop').mkdir(parents=True)
        (root / 'specs' / 'shop' / 'cart.md').write_text(
            '# Feature: cart\n\n> Scope: cart/\n\n## Rules\n\n'
            '- RULE-1: Two prices add up\n\n## Proof\n\n'
            '- PROOF-1 (RULE-1): 2 and 3 total 5\n', encoding='utf-8')
        _run(root, '--feature', 'cart', '--test')
        (entry,) = _proofs(root, 'cart')
        sha = hashlib.sha256((root / 'report.json').read_bytes()).hexdigest()
        assert entry['reported']['report'] == {'file': '-', 'sha256': sha}
        assert _kept(root) == {sha + '.json': sha}


# ---------------------------------------------------------------------------
# One proof's own tests, started alone
# ---------------------------------------------------------------------------

class TestProofResult:
    """`proof_result`, which the run and the audit start one proof by."""

    # purlin: run_script PROOF-346
    def test_one_proofs_test_is_started_alone_with_the_variables_given(
            self, tmp_path):
        root = _pytest_project(tmp_path, body=(
            'import os\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_a():\n'
            "    open('seen', 'w').write(os.environ.get('SAMPLE', 'unset'))\n\n"
            '# purlin: feat PROOF-2\n'
            'def test_b():\n'
            "    open('other', 'w').close()\n"))
        _spec(root, 'feat', rules=2, proofs=(('PROOF-1', 'RULE-1', ''),
                                             ('PROOF-2', 'RULE-2', '')))
        assert _load_run_script().proof_result(
            str(root), 'feat', 'PROOF-1',
            [{'file': 'tests/test_feat.py', 'name': 'test_a'}],
            environment={'SAMPLE': 'given'}) == 'pass'
        assert (root / 'seen').read_text(encoding='utf-8') == 'given'
        assert not (root / 'other').exists()

    # purlin: run_script PROOF-347
    def test_a_failing_test_answers_fail_and_a_skipped_one_not_run(
            self, tmp_path):
        root = _pytest_project(tmp_path, body=(
            'import pytest\n\n'
            '# purlin: feat PROOF-1\n'
            'def test_a():\n'
            '    assert 1 == 2\n\n'
            '# purlin: feat PROOF-2\n'
            'def test_b():\n'
            "    pytest.skip('not today')\n"))
        _spec(root, 'feat', rules=2, proofs=(('PROOF-1', 'RULE-1', ''),
                                             ('PROOF-2', 'RULE-2', '')))
        answers = [_load_run_script().proof_result(
            str(root), 'feat', proof_id,
            [{'file': 'tests/test_feat.py', 'name': name}])
            for proof_id, name in (('PROOF-1', 'test_a'),
                                   ('PROOF-2', 'test_b'))]
        assert answers == ['fail', 'not run']


# ---------------------------------------------------------------------------
# AI proofs
# ---------------------------------------------------------------------------

def _reply_sha(model):
    """The sha256 of the folder the sample test writes for `model`."""
    import hashlib
    reply = hashlib.sha256(('reply of %s\n' % model).encode()).hexdigest()
    return hashlib.sha256(('%s  reply.md\n' % reply).encode()).hexdigest()


def _ai_entry(root, proof_id='PROOF-2', source='local'):
    """The one entry the evidence lists for an AI proof."""
    (entry,) = [listed for listed in _evidence(root, 'feat', source)[
        'platforms'][HERE_OS]['proofs'] if listed['id'] == proof_id]
    return entry


def _models(entry):
    """The entry's `models`, each run's `reported` read as `[(case,
    outcome)]`: how long a case took and which report held it differ from
    run to run."""
    models = json.loads(json.dumps(entry['models']))
    for model in models:
        for run in model['runs']:
            if 'reported' in run:
                assert sorted(run['reported']) == ['cases', 'report'], run
                run['reported'] = [(case['name'], case['outcome'])
                                   for case in run['reported']['cases']]
    return models


def _passing_run(model):
    return {'result': 'pass', 'output': _reply_sha(model), 'made': 'helper',
            'reported': [('test_reply', 'pass')]}


def _passed_model(model, runs=3, **more):
    """A model's entry where each of `runs` runs passed."""
    return dict({'model': model, 'passed': runs, 'of': runs, 'graded': False,
                 'runs': [_passing_run(model) for _run in range(runs)]},
                **more)


def _ai_lines(output):
    """The lines a run printed as it started an AI proof's test."""
    return [line for line in output.splitlines()
            if line.startswith('Running feat ')]


def _ai_checkout(tmp_path, tag='@ai(model-a, model-b)', **plan):
    """The AI project as a git checkout that also holds `README.md`."""
    root = _ai_project(tmp_path, tag, **plan)
    (root / 'README.md').write_text('one\n', encoding='utf-8')
    _git_repo(root)
    return root


def _another_commit(root):
    """Change `README.md`, which no scope names, and commit it."""
    (root / 'README.md').write_text('two\n', encoding='utf-8')
    _git(root, 'commit', '-q', '-am', 'docs: the readme')


def _taken(section):
    return {key: section[key] for key in ('commit', 'at', 'machine', 'email')}


def _at_markers(output):
    """A run's lines above its `Markers:` line, the run's own, and from that
    line on, where the status it ends on stands."""
    lines = output.splitlines()
    at = next(n for n, line in enumerate(lines)
              if line.startswith('Markers:'))
    return lines[:at], lines[at:]


class TestAiProofs:
    """An AI proof's test is left out of the suites and started on its own,
    once per model and per run."""

    # purlin: run_script PROOF-348
    def test_a_plain_run_leaves_the_ai_proofs_test_out(self, tmp_path):
        root = _ai_project(tmp_path)
        code, output = _run(root, '--feature', 'feat', '--test')
        assert code == 0, output
        assert ('Left out 1 slow proof: feat PROOF-2. purlin:test --all runs '
                'it when it is due.') in output.splitlines(), output
        assert _ai_lines(output) == [] and _ai_starts(root) == [], output
        entry = _ai_entry(root)
        assert (entry['result'], entry['test']) == (
            'not run', 'tests/test_feat.py::test_reply')
        assert 'models' not in entry, entry

    # purlin: run_script PROOF-349
    def test_a_full_run_starts_the_test_per_model_and_per_run(self, tmp_path):
        root = _ai_project(tmp_path)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        lines = output.splitlines()
        started = [line for line in lines if line.startswith('Running ')]
        assert started[0].startswith('Running pytest: '), output
        assert started[1:] == [
            'Running feat PROOF-2 on %s, %d of 3' % (model, run)
            for model in ('model-a', 'model-b') for run in (1, 2, 3)], output
        assert not any(line.startswith('Left out') for line in lines), output
        assert _ai_starts(root) == [
            '%s %d' % (model, run)
            for model in ('model-a', 'model-b') for run in (1, 2, 3)]

    # purlin: run_script PROOF-350
    def test_the_test_is_given_the_folder_and_the_helper(self, tmp_path):
        root = _ai_project(tmp_path)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        # The project's test writes what it read: `out` is PURLIN_AI_OUT
        # and `helper` is PURLIN_AI, as its last start read them.
        body = (root / 'tests' / 'test_feat.py').read_text(encoding='utf-8')
        assert "out = pathlib.Path(os.environ['PURLIN_AI_OUT'])" in body
        assert "{'out': str(out), 'helper': os.environ['PURLIN_AI']," in body
        seen = json.loads((root / 'seen.json').read_text(encoding='utf-8'))
        assert seen['out'] == os.path.join(
            os.path.abspath(str(root)), '.purlin', 'runtime', 'ai', 'feat',
            'PROOF-2', 'model-b', '3')
        assert seen['helper'] == os.path.join(REPO, 'scripts', 'ai',
                                              'purlin_ai.py')

    # purlin: run_script PROOF-368
    def test_the_variables_of_an_ai_proofs_test_are_built_in_one_place(self):
        run_script = _load_run_script()
        helper = os.path.join(REPO, 'scripts', 'ai', 'purlin_ai.py')
        assert run_script.ai_variables('model-b', '/work/out') == {
            'PURLIN_AI': helper, 'PURLIN_AI_MODEL': 'model-b',
            'PURLIN_AI_OUT': '/work/out'}
        assert run_script.ai_variables('model-b', '/work/out',
                                       '/work/copy') == {
            'PURLIN_AI': helper, 'PURLIN_AI_MODEL': 'model-b',
            'PURLIN_AI_OUT': '/work/out', 'PURLIN_AI_REPLAY': '/work/copy'}

    # purlin: run_script PROOF-351
    def test_the_proofs_own_runs_win_over_the_setting(self, tmp_path):
        root = _ai_project(tmp_path, '@ai(model-a, runs=2)')
        _config(root, runs=5)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert _ai_starts(root) == ['model-a 1', 'model-a 2']
        assert _ai_lines(output)[-1] == (
            'Running feat PROOF-2 on model-a, 2 of 2'), output

    # purlin: run_script PROOF-352
    def test_the_runs_setting_says_how_many_times(self, tmp_path):
        root = _ai_project(tmp_path, '@ai(model-a)')
        _config(root, runs=2)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert _ai_starts(root) == ['model-a 1', 'model-a 2']

    # purlin: run_script PROOF-353
    def test_the_folder_is_emptied_before_the_test_starts(self, tmp_path):
        root = _ai_project(tmp_path, '@ai(model-a, runs=1)')
        folder = (root / '.purlin' / 'runtime' / 'ai' / 'feat' / 'PROOF-2'
                  / 'model-a' / '1')
        folder.mkdir(parents=True)
        (folder / 'stale.txt').write_text('old\n', encoding='utf-8')
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        seen = json.loads((root / 'seen.json').read_text(encoding='utf-8'))
        assert seen['held'] == []
        assert sorted(os.listdir(str(folder))) == ['purlin.json', 'reply.md']

    # purlin: run_script PROOF-354
    def test_a_ci_run_starts_the_ai_proof_it_answers_for(self, tmp_path):
        root = _ai_project(tmp_path, '@env(%s) @ai(model-a)' % HERE_OS)
        code, output = _run(root, '--all', '--ci')
        assert code == 0, output
        assert _ai_starts(root) == ['model-a 1', 'model-a 2', 'model-a 3']
        entry = _ai_entry(root, source='ci')
        assert entry['result'] == 'pass', entry
        assert _models(entry) == [_passed_model('model-a')]

    # purlin: run_script PROOF-355
    def test_a_settle_starts_the_ai_proofs_of_the_rules_it_names(
            self, tmp_path, claude):
        purlin_run = _load_run_script()
        root = _ai_project(tmp_path)
        features = importlib.import_module('purlin.specs').scan_specs(
            str(root))

        def started(rules):
            return purlin_run.ai_proofs_started(
                features, ['feat'], False,
                purlin_run.settled_proofs(features, ['feat'], rules))
        assert started([]) == []
        assert started(['RULE-2']) == [('feat', 'PROOF-2')]
        assert started(['RULE-1']) == []
        # The same of the runs themselves: only the settle of `RULE-2`
        # starts the test of PROOF-2, on each model, and no model is asked
        # for a bug.
        install, _directory = claude
        install()
        _git_repo(root)
        _run(root, '--feature', 'feat', '--test')
        assert _ai_starts(root) == []
        _run(root, '--audit', '--feature', 'feat', '--settle', 'RULE-1')
        assert _ai_starts(root) == []
        _run(root, '--audit', '--feature', 'feat', '--settle', 'RULE-2')
        assert _ai_starts(root) == [
            '%s %d' % (model, run)
            for model in ('model-a', 'model-b') for run in (1, 2, 3)]

    # purlin: run_script PROOF-356
    def test_every_run_is_recorded_under_its_model(self, tmp_path):
        root = _ai_project(tmp_path)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        entry = _ai_entry(root)
        assert entry['result'] == 'pass', entry
        assert _models(entry) == [_passed_model('model-a'),
                                  _passed_model('model-b')]

    # purlin: run_script PROOF-357
    def test_one_failing_run_fails_the_proof_and_stops_no_run(self, tmp_path):
        root = _ai_project(tmp_path, fail=['model-a 2'])
        code, output = _run(root, '--all', '--test')
        assert code == 1, output
        assert len(_ai_starts(root)) == 6, _ai_starts(root)
        assert ('feat RULE-2: rule to fix. tests/test_feat.py::test_reply '
                'fails. Run purlin:build feat.') in output.splitlines(), output
        entry = _ai_entry(root)
        assert entry['result'] == 'fail', entry
        assert _evidence(root)['platforms'][HERE_OS]['rules'][
            'RULE-2'] == 'failed'
        failing = dict(_passing_run('model-a'), result='fail',
                       reported=[('test_reply', 'fail')])
        assert _models(entry) == [
            {'model': 'model-a', 'passed': 2, 'of': 3, 'graded': False,
             'runs': [_passing_run('model-a'), failing,
                      _passing_run('model-a')]},
            _passed_model('model-b')]

    # purlin: run_script PROOF-358
    def test_a_model_that_gives_no_answer_reads_not_run_with_one_warning(
            self, tmp_path):
        root = _ai_project(tmp_path,
                           unreached={'model-b': 'The login expired'})
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        gone = ('model-b: model not reached. The login expired. '
                'Run purlin:test --all.')
        assert [half.count(gone) for half in _at_markers(output)] == [
            1, 1], output
        assert 'evidence missing' not in output, output
        assert _ai_starts(root) == ['model-a 1', 'model-a 2', 'model-a 3',
                                    'model-b 1']
        entry = _ai_entry(root)
        assert entry['result'] == 'not run', entry
        assert _models(entry) == [
            _passed_model('model-a'),
            {'model': 'model-b', 'passed': 0, 'of': 3, 'graded': False,
             'runs': [{'result': 'not run', 'why': 'The login expired.',
                       'made': 'helper',
                       'reported': [('test_reply', 'fail')]}]}]

    # purlin: run_script PROOF-359
    def test_no_further_test_is_started_on_a_model_not_reached(
            self, tmp_path):
        root = _ai_project(tmp_path, '@ai(model-b, model-a)',
                           unreached={'model-b': 'The login expired'})
        (root / 'tests' / 'test_feat.py').write_text(
            AI_BODY + '\n\n# purlin: feat PROOF-3\n'
            'def test_second():\n    _reply()\n', encoding='utf-8')
        _spec(root, 'feat', rules=3, proofs=(
            ('PROOF-1', 'RULE-1', ''),
            ('PROOF-2', 'RULE-2', ' @ai(model-b, model-a)'),
            ('PROOF-3', 'RULE-3', ' @ai(model-b, model-a)')))
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert [len([line for line in half if line.startswith(
            'model-b: model not reached.')])
            for half in _at_markers(output)] == [1, 1], output
        assert _ai_starts(root) == ['model-b 1'] + [
            'model-a %d' % run for run in (1, 2, 3)] * 2
        third = _ai_entry(root, 'PROOF-3')
        assert third['models'][0] == {
            'model': 'model-b', 'passed': 0, 'of': 3, 'graded': False,
            'runs': []}, third

    # purlin: run_script PROOF-360
    def test_a_grader_that_gives_no_answer_is_the_model_not_reached(
            self, tmp_path):
        grade = {'model': 'grader-a', 'accepted': None,
                 'reason': 'The grader was overloaded'}
        root = _ai_project(tmp_path, '@ai(model-a) @graded(grader-a)',
                           grade=grade)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert ('grader-a: model not reached. The grader was overloaded. '
                'Run purlin:test --all.') in output.splitlines(), output
        assert _ai_starts(root) == ['model-a 1']
        assert _models(_ai_entry(root)) == [
            {'model': 'model-a', 'passed': 0, 'of': 3, 'graded': True,
             'runs': [{'result': 'not run',
                       'why': 'The grader was overloaded.', 'made': 'helper',
                       'reported': [('test_reply', 'pass')],
                       'grade': grade}]}]

    # purlin: run_script PROOF-361
    def test_a_plain_run_keeps_the_ai_proofs_models(self, tmp_path):
        root = _ai_checkout(tmp_path)
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        taken = _evidence(root)['platforms'][HERE_OS]
        first = _ai_entry(root)
        (root / 'starts.log').unlink()
        _another_commit(root)
        code, output = _run(root, '--feature', 'feat', '--test', '--commit')
        assert code == 0, output
        assert _ai_starts(root) == []
        entry = _ai_entry(root)
        assert entry['result'] == 'pass', entry
        assert entry['carried'] == _taken(taken), entry
        assert entry['models'] == [dict(model, carried=_taken(taken))
                                   for model in first['models']]

    # purlin: run_script PROOF-362
    def test_a_plain_run_keeps_a_model_that_was_not_reached(self, tmp_path):
        root = _ai_checkout(tmp_path,
                            unreached={'model-b': 'The login expired'})
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0, output
        taken = _evidence(root)['platforms'][HERE_OS]
        first = _ai_entry(root)
        _another_commit(root)
        code, output = _run(root, '--feature', 'feat', '--test', '--commit')
        assert code == 0, output
        entry = _ai_entry(root)
        assert entry['result'] == 'not run', entry
        assert [(model['model'], [run['result'] for run in model['runs']])
                for model in entry['models']] == [
            ('model-a', ['pass', 'pass', 'pass']), ('model-b', ['not run'])]
        assert entry['models'] == [dict(model, carried=_taken(taken))
                                   for model in first['models']]

    # purlin: run_script PROOF-363
    def test_a_full_run_starts_only_the_model_with_no_passing_entry(
            self, tmp_path):
        root = _ai_checkout(tmp_path,
                            unreached={'model-b': 'The login expired'})
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        taken = _evidence(root)['platforms'][HERE_OS]
        (root / 'starts.log').unlink()
        _ai_plan(root)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert _ai_starts(root) == ['model-b 1', 'model-b 2', 'model-b 3']
        entry = _ai_entry(root)
        assert entry['result'] == 'pass' and 'carried' not in entry, entry
        assert _models(entry) == [
            _passed_model('model-a', carried=_taken(taken)),
            _passed_model('model-b')]

    # purlin: run_script PROOF-364
    def test_a_clean_run_starts_every_model_again(self, tmp_path):
        root = _ai_checkout(tmp_path)
        code, output = _run(root, '--all', '--test')
        assert code == 0 and len(_ai_starts(root)) == 6, output
        code, output = _run(root, '--clean', '--test')
        assert code == 0, output
        assert len(_ai_starts(root)) == 12, _ai_starts(root)
        assert _models(_ai_entry(root)) == [_passed_model('model-a'),
                                            _passed_model('model-b')]

    # purlin: run_script PROOF-365
    def test_more_runs_asked_starts_the_model_again(self, tmp_path):
        root = _ai_checkout(tmp_path, '@ai(model-a)')
        code, output = _run(root, '--all', '--test', '--commit')
        assert code == 0 and len(_ai_starts(root)) == 3, output
        (root / 'starts.log').unlink()
        _config(root, runs=4)
        _git(root, 'commit', '-q', '-am', 'chore: four runs')
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert _ai_starts(root) == ['model-a %d' % run
                                    for run in (1, 2, 3, 4)]
        (model,) = _models(_ai_entry(root))
        earlier = model.pop('earlier')
        assert model == _passed_model('model-a', runs=4)
        assert [(one['passed'], one['of']) for one in earlier] == [(3, 3)]

    @staticmethod
    def _counts(root):
        """`{model: (passed, of)}` of PROOF-2, and what each keeps as
        `earlier`, as `(passed, of)`."""
        models = _ai_entry(root)['models']
        return ({model['model']: (model['passed'], model['of'])
                 for model in models},
                {model['model']: [(one['passed'], one['of'])
                                  for one in model['earlier']]
                 for model in models if 'earlier' in model})

    # purlin: run_script PROOF-407
    def test_a_failure_stays_under_a_second_full_run(self, tmp_path):
        root = _ai_checkout(tmp_path, '@ai(model-a)', fail=['model-a 2'])
        code, output = _run(root, '--all', '--test')
        assert code == 1 and len(_ai_starts(root)) == 3, output
        first = (root / '.purlin' / 'evidence' / 'local'
                 / 'feat.json').read_bytes()
        (root / 'starts.log').unlink()
        _ai_plan(root)
        code, output = _run(root, '--all', '--test')
        assert code == 1, output
        assert _ai_starts(root) == [], output
        entry = _ai_entry(root)
        assert entry['result'] == 'fail', entry
        assert self._counts(root) == ({'model-a': (2, 3)}, {})
        path = root / '.purlin' / 'evidence' / 'local' / 'feat.json'
        assert path.read_bytes() == first

    # purlin: run_script PROOF-408
    def test_a_failure_kept_is_named_with_the_way_to_start_it(self, tmp_path):
        root = _ai_checkout(tmp_path, '@ai(model-a)', fail=['model-a 2'])
        kept = ('Kept feat PROOF-2, failed 2 of 3 on model-a: the spec, code '
                'and tests are the same. purlin:test --clean starts it '
                'again.')
        _code, output = _run(root, '--all', '--test')
        assert kept not in output, output
        _code, output = _run(root, '--all', '--test')
        assert output.splitlines().count(kept) == 1, output

    # purlin: run_script PROOF-409
    def test_a_failure_goes_once_the_test_changes(self, tmp_path):
        root = _ai_checkout(tmp_path, '@ai(model-a)', fail=['model-a 2'])
        _run(root, '--all', '--test')
        (root / 'starts.log').unlink()
        _ai_plan(root)
        path = root / 'tests' / 'test_feat.py'
        path.write_text(path.read_text(encoding='utf-8') + '\n\nMORE = 1\n',
                        encoding='utf-8')
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert len(_ai_starts(root)) == 3
        assert _ai_entry(root)['result'] == 'pass'
        assert self._counts(root) == ({'model-a': (3, 3)}, {})

    # purlin: run_script PROOF-410
    def test_a_count_at_the_pass_bar_passes(self, tmp_path):
        root = _ai_project(tmp_path, '@ai(model-a, runs=4, pass=3)',
                           fail=['model-a 2'])
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert len(_ai_starts(root)) == 4, _ai_starts(root)
        entry = _ai_entry(root)
        assert entry['result'] == 'pass', entry
        assert _evidence(root)['platforms'][HERE_OS]['rules'][
            'RULE-2'] == 'passed'
        (model,) = entry['models']
        assert (model['passed'], model['of'], model['bar']) == (3, 4, 3)

    # purlin: run_script PROOF-411
    def test_the_bar_is_met_on_each_model_apart(self, tmp_path):
        root = _ai_project(tmp_path, '@ai(model-a, model-b, runs=4, pass=3)',
                           fail=['model-b 1', 'model-b 4'])
        code, output = _run(root, '--all', '--test')
        assert code == 1, output
        assert _ai_entry(root)['result'] == 'fail'
        assert self._counts(root)[0] == {'model-a': (4, 4), 'model-b': (2, 4)}

    # purlin: run_script PROOF-412
    def test_a_test_that_stops_first_uses_up_no_allowance(self, tmp_path):
        root = _ai_project(tmp_path, '@ai(model-a, runs=4, pass=3)',
                           stop=['model-a 2'])
        code, output = _run(root, '--all', '--test')
        assert code == 1, output
        assert _ai_starts(root) == ['model-a 1', 'model-a 2']
        assert ('feat PROOF-2 (RULE-2): evidence missing. The test at '
                'tests/test_feat.py:46 stopped before the model answered. '
                'Repair the test, then run purlin:test --all.'
                ) in output.splitlines(), output
        assert 'model not reached' not in output, output
        assert _ai_entry(root)['result'] == 'not run'

    # purlin: run_script PROOF-413
    def test_a_test_that_stops_first_fails_a_proof_with_no_bar(
            self, tmp_path):
        root = _ai_checkout(tmp_path, '@ai(model-a)', stop=['model-a 2'])
        code, output = _run(root, '--all', '--test')
        assert code == 1 and len(_ai_starts(root)) == 3, output
        assert _ai_entry(root)['result'] == 'fail'
        code, output = _run(root, '--all', '--test')
        assert len(_ai_starts(root)) == 6, output

    # purlin: run_script PROOF-414
    def test_a_model_not_reached_uses_up_no_allowance(self, tmp_path):
        root = _ai_checkout(tmp_path, '@ai(model-a, runs=4, pass=3)',
                            unreached={'model-a 4': ''})
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert _ai_entry(root)['result'] == 'not run'
        assert self._counts(root)[0] == {'model-a': (3, 4)}
        (root / 'starts.log').unlink()
        _run(root, '--all', '--test')
        assert len(_ai_starts(root)) == 4

    # purlin: run_script PROOF-415
    def test_a_set_a_later_one_replaced_is_kept_as_earlier(self, tmp_path):
        root = _ai_checkout(tmp_path, '@ai(model-a)', fail=['model-a 2'])
        _run(root, '--all', '--test')
        first = _evidence(root)['platforms'][HERE_OS]
        _ai_plan(root)
        code, output = _run(root, '--clean', '--test')
        assert code == 0, output
        (model,) = _ai_entry(root)['models']
        assert (model['passed'], model['of']) == (3, 3)
        assert model['earlier'] == [
            {'passed': 2, 'of': 3, 'at': first['at'],
             'commit': first['commit']}], model

    # purlin: run_script PROOF-416
    def test_every_try_is_kept_in_order(self, tmp_path):
        root = _ai_checkout(tmp_path, '@ai(model-a)', fail=['model-a 2'])
        _run(root, '--all', '--test')
        _ai_plan(root, fail=['model-a 2', 'model-a 3'])
        _run(root, '--clean', '--test')
        _ai_plan(root)
        code, output = _run(root, '--clean', '--test')
        assert code == 0, output
        assert self._counts(root) == ({'model-a': (3, 3)},
                                      {'model-a': [(2, 3), (1, 3)]})

    # purlin: run_script PROOF-417
    def test_a_failure_on_uncommitted_changes_stays_in_the_history(
            self, tmp_path):
        root = _ai_checkout(tmp_path, '@ai(model-a)', fail=['model-a 2'])
        (root / 'README.md').write_text('two\n', encoding='utf-8')
        _run(root, '--all', '--test')
        (root / 'README.md').write_text('one\n', encoding='utf-8')
        _run(root, '--feature', 'feat', '--test')
        entry = _ai_entry(root)
        assert entry['result'] == 'not run', entry
        assert entry['models'][0]['runs'] == []
        assert self._counts(root)[1] == {'model-a': [(2, 3)]}
        _ai_plan(root)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert self._counts(root) == ({'model-a': (3, 3)},
                                      {'model-a': [(2, 3)]})

    # purlin: run_script PROOF-418
    def test_each_run_holds_what_ran(self, tmp_path):
        import hashlib
        names = {'answered_by': 'model-a-20260901', 'claude': '2.1.289',
                 'tokens': {'in': 120, 'out': 40}, 'seconds': 3.5}
        root = _ai_project(tmp_path, '@ai(model-a)', names=names)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        message = hashlib.sha256(b'Summarise it.').hexdigest()
        given = hashlib.sha256(
            ('%s  message.md\n' % message).encode()).hexdigest()
        (model,) = _ai_entry(root)['models']
        assert len(model['runs']) == 3
        for run in model['runs']:
            assert {key: run[key] for key in names} == names, run
            assert run['input'] == given, run
            assert run['output'] != given, run

    # purlin: run_script PROOF-419
    def test_each_grade_holds_which_grader_answered(self, tmp_path):
        grade = {'model': 'grader-a', 'accepted': True, 'reason': 'It does.',
                 'answered_by': 'grader-a-1', 'instructions': 'c' * 64}
        root = _ai_project(tmp_path, '@ai(model-a) @graded(grader-a)',
                           grade=grade)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        (model,) = _ai_entry(root)['models']
        assert [run['grade'] for run in model['runs']] == [grade] * 3

    @staticmethod
    def _runner_project(tmp_path):
        """The AI project whose one suite, `runner`, starts pytest through
        `run.py`: a command that gives no way to leave one test out."""
        runner = suites.pytest_suite(name='runner')
        runner['run'] = '%s run.py {files} --junitxml={report}' % suites.PYTHON
        root = _ai_project(tmp_path, '@ai(model-a)', tests=[runner])
        (root / 'run.py').write_text(
            'import sys\nimport pytest\n'
            "sys.exit(pytest.main(['-q', '-p', 'no:cacheprovider']"
            ' + sys.argv[1:]))\n', encoding='utf-8')
        return root

    # purlin: run_script PROOF-404
    def test_a_model_that_passed_on_uncommitted_changes_is_started_again(
            self, tmp_path):
        root = _ai_project(tmp_path, '@ai(model-a)')
        (root / 'README.md').write_text('one\n', encoding='utf-8')
        _git_repo(root)
        (root / 'README.md').write_text('two\n', encoding='utf-8')
        code, output = _run(root, '--all', '--test')
        assert code == 0 and _ai_entry(root)['result'] == 'pass', output
        first = _ai_starts(root)
        (root / 'README.md').write_text('one\n', encoding='utf-8')
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert first and _ai_starts(root) == first * 2
        entry = _ai_entry(root)
        assert entry['result'] == 'pass' and 'carried' not in entry, entry
        assert _evidence(root)['platforms'][HERE_OS]['dirty'] is False

    # purlin: run_script PROOF-366
    def test_what_the_suites_own_pass_saw_is_no_result_of_the_ai_proof(
            self, tmp_path):
        root = self._runner_project(tmp_path)
        code, output = _run(root, '--feature', 'feat', '--test')
        assert code == 0, output
        assert _ai_starts(root) == ['bare']
        assert ('Started 1 slow test in the runner suite: its command gives '
                'Purlin no way to leave one test out.') in output.splitlines()
        entry = _ai_entry(root)
        assert entry == {'id': 'PROOF-2', 'rule': 'RULE-2', 'env': None,
                         'manual': False, 'result': 'not run',
                         'test': 'tests/test_feat.py::test_reply'}

    # purlin: run_script PROOF-370
    def test_a_clean_run_keeps_an_output_where_no_test_can_be_left_out(
            self, tmp_path):
        root = self._runner_project(tmp_path)
        code, output = _run(root, '--clean', '--test')
        assert code == 0, output
        assert _ai_starts(root) == ['bare', 'model-a 1', 'model-a 2',
                                    'model-a 3']
        entry = _ai_entry(root)
        assert entry['result'] == 'pass', entry
        assert _models(entry) == [_passed_model('model-a')]
        kept = (root / '.purlin' / 'runtime' / 'ai' / 'feat' / 'PROOF-2'
                / 'model-a' / '1' / 'reply.md')
        assert kept.read_bytes() == b'reply of model-a\n'

    # purlin: run_script PROOF-367
    def test_a_graded_proofs_runs_hold_the_grade(self, tmp_path):
        grade = {'model': 'grader-a', 'accepted': True,
                 'reason': 'It names the three findings.'}
        root = _ai_project(tmp_path, '@ai(model-a) @graded(grader-a)',
                           grade=grade)
        code, output = _run(root, '--all', '--test')
        assert code == 0, output
        assert _models(_ai_entry(root)) == [dict(
            _passed_model('model-a'), graded=True,
            runs=[dict(_passing_run('model-a'), grade=grade)] * 3)]


# ---------------------------------------------------------------------------
# A suite whose tests could not be loaded
# ---------------------------------------------------------------------------

# Stands in for the test tool of each report format but pytest's: with
# `src/login.py` whole each test passes, and with it broken it leaves what
# that tool leaves when it cannot load `login`'s test.
LOADER = '''import json
import pathlib
import sys

form, report, given = sys.argv[1], sys.argv[2], sys.argv[3:]
broken = 'raise' in pathlib.Path('src/login.py').read_text()
names = [pathlib.Path(path).name.split('.')[0].replace('_test', '')
         for path in given]
if broken:
    print('cannot load login')
if form == 'junit':
    cases = ''.join(
        '<testcase classname="tests/%s.test.js" name="tests/%s.test.js">'
        '<failure message="SyntaxError"/></testcase>' % (name, name)
        if broken else '<testcase classname="tests/%s.test.js" name="%s"/>'
        % (name, name) for name in names)
    pathlib.Path(report).write_text('<testsuites><testsuite>%s</testsuite>'
                                    '</testsuites>' % cases)
elif form == 'gotest':
    for name in names:
        print(json.dumps(dict(
            {'Action': 'fail' if broken else 'pass', 'Package': 'shop/' + name},
            **({} if broken else {'Test': 'Test' + name.title()}))))
elif not broken:
    pathlib.Path(report).mkdir(parents=True, exist_ok=True)
    (pathlib.Path(report) / 'one.trx').write_text(
        '<TestRun><Results>%s</Results><TestDefinitions>%s</TestDefinitions>'
        '</TestRun>' % (
            ''.join('<UnitTestResult testId="%s" outcome="Passed"/>' % name
                    for name in names),
            ''.join('<UnitTest id="%s"><TestMethod className="Shop.%s" '
                    'name="Works"/></UnitTest>' % (name, name)
                    for name in names)))
sys.exit(1 if broken else 0)
'''
LOADED = {
    'junit': ('tests/%s.test.js', "// purlin: {0} PROOF-1\n"
              "test('{0}', () => {{}});\n", '.xml'),
    'gotest': ('%s/%s_test.go', 'package {0}\n\nimport "testing"\n\n'
               '// purlin: {0} PROOF-1\nfunc Test{1}(t *testing.T) {{}}\n',
               None),
    'trx': ('tests/%s.cs', 'namespace Shop {{\n public class {0} {{\n'
            '  // purlin: {0} PROOF-1\n  [Fact]\n  public void Works() {{}}\n'
            ' }}\n}}\n', ''),
}


def _loading_project(tmp_path, form):
    """`login` and `export`, a passing test each in the format `form`, their
    results saved; under pytest `export` has a slow proof too."""
    if form == 'pytest':
        root, _sha = _touched_project(tmp_path)
        (root / 'tests' / 'test_login.py').write_text(
            'import sys\nsys.path.insert(0, "src")\nimport login\n\n'
            '# purlin: login PROOF-1\ndef test_login():\n    pass\n',
            encoding='utf-8')
        with open(str(root / 'tests' / 'test_export.py'), 'a',
                  encoding='utf-8') as handle:
            handle.write('\n# purlin: export PROOF-2\ndef test_slow():\n'
                         '    pass\n')
        _spec(root, 'export', scope='src/export.py', rules=2, proofs=(
            ('PROOF-1', 'RULE-1', ''), ('PROOF-2', 'RULE-2', ' @slow')))
        _git(root, 'add', '-A')
        _git(root, 'commit', '-q', '-m', 'test: a slow proof')
        return root
    path, body, extension = LOADED[form]
    root = _project(tmp_path, tests=[{
        'name': form, 'run': '%s tool.py %s {report} {files}' % (
            suites.PYTHON, form) if extension is not None
        else '%s tool.py %s - {files}' % (suites.PYTHON, form),
        'report': '-' if extension is None
        else '.purlin/runtime/reports/%s%s' % (form, extension),
        'format': form, 'files': [re.sub('%s', '*', path)]}])
    _script(root / 'tool.py', LOADER)
    _script(root / 'go.mod', 'module shop\n')
    (root / 'src').mkdir()
    for name in ('login', 'export'):
        target = root.joinpath(*(path.replace('%s', name)).split('/'))
        target.parent.mkdir(exist_ok=True)
        target.write_text(body.format(name, name.title()), encoding='utf-8')
        (root / 'src' / ('%s.py' % name)).write_text('VALUE = 1\n',
                                                     encoding='utf-8')
        _spec(root, name, scope='src/%s.py' % name)
    (root / '.gitignore').write_text(suites.ignored(), encoding='utf-8')
    _git_repo(root)
    return root


_CUT_TOOL = """import subprocess, sys, time
how, report, *files = sys.argv[1:]
if how != 'whole':
    files = [path for path in files if 'login' in path]
if how == 'broken':
    sys.exit(3)
subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p',
                'no:cacheprovider', '--junitxml=' + report] + files, check=True)
if how == 'limit':
    time.sleep(60)
sys.exit(124 if how == 'own' else 0)
"""


# purlin: run_script PROOF-438
# purlin: run_script PROOF-439
# purlin: run_script PROOF-440
@pytest.mark.parametrize('how', ['limit', 'own', 'broken'])
def test_a_suite_cut_short_keeps_what_was_recorded(tmp_path, monkeypatch, how):
    root, _sha = _touched_project(tmp_path)
    _script(root / 'tool.py', _CUT_TOOL)
    suite = dict(suites.pytest_suite(), run='%s tool.py "$HOW" {report} {files}'
                 % suites.PYTHON)
    _config(root, tests=[suite])
    monkeypatch.setenv('HOW', 'whole')
    code, output = _run(root, '--test', '--clean', '--commit')
    assert code == 0, output
    taken = json.loads(_file(root, '.purlin/evidence/local/export.json'))
    taken = list(taken['platforms'].values())[0]['commit'][:7]
    for name in ('login', 'export'):
        (root / 'src' / ('%s.py' % name)).write_text('VALUE = 2\n',
                                                     encoding='utf-8')
    monkeypatch.setenv('HOW', how)
    code, output = _run(root, '--test', '--commit', '--arm-timeout', '20')
    assert code == 1, output
    cell = _rule(root, 'export', 'RULE-1')['cells']['passed']
    assert cell['word'] == 'out of date', cell
    assert any(reason.endswith('since ' + taken)
               for reason in cell['reasons']), cell
    assert _passed_word(root, 'login', 'RULE-1') == (
        'out of date' if how == 'broken' else 'passed')
    if how == 'limit':
        assert 'It timed out after 20 s.' in output, output
    if how == 'own':
        assert 'Its own command stopped it after ' in output, output
        assert 'exit code 124' in output and '--arm-timeout' not in output
    if how != 'broken':
        assert ('pytest suite: cut short. Tests with no result: 1. What was '
                'recorded for them stays as it was.') in output, output


def test_a_run_far_wider_than_the_change_says_so_first(tmp_path):
    names = ['f%02d' % number for number in range(1, 13)]
    root, _sha = _touched_project(tmp_path, names)
    shutil.rmtree(root / '.purlin' / 'evidence' / 'local')
    _git(root, 'commit', '-qam', 'chore: a machine with no evidence')
    (root / 'src' / 'f03.py').write_text('VALUE = 2\n', encoding='utf-8')
    wide = ('This runs 12 features, and your change touches 1 of them. To run '
            'it alone: purlin:test f03 --commit')
    assert wide in _run(root, '--list')[1].splitlines()
    lines = _run(root, '--test')[1].splitlines()
    assert lines.index(wide) < next(
        index for index, line in enumerate(lines)
        if line.startswith('Running pytest: '))


# purlin: run_script PROOF-434
@pytest.mark.parametrize('form', ['pytest', 'junit', 'gotest', 'trx'])
def test_a_suite_that_cannot_load_leaves_no_rule_on_an_older_result(
        tmp_path, form):
    root = _loading_project(tmp_path, form)
    code, output = _run(root, '--all', '--test', '--commit')
    assert code == 0 and 'Tests: met' in output, output
    for given in (['--test'], ['--test', '--all']):
        (root / 'src' / 'login.py').write_text(
            'raise RuntimeError("cannot load login")\n', encoding='utf-8')
        code, output = _run(root, *given)
        assert code == 1, output
        assert any('cannot load login' in line
                   for line in _tail(output, form)), output
        assert 'Its tests could not be loaded: it exited ' in output, output
        assert ' reused' not in output, output
        assert 'Tests: not met' in output, output
        assert re.search(r'\d rules\. 0 pass their tests\.', output), output
        (root / 'src' / 'login.py').write_text('VALUE = 1\n',
                                               encoding='utf-8')
        code, output = _run(root, '--test', '--all', '--commit')
        assert code == 0 and 'Tests: met' in output, output
