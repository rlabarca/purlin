"""Tests for `--from-report`: evidence recorded from reports a build wrote.

Every report here is real. pytest runs in the temporary projects and writes
the JUnit XML each test hands to `--from-report`; the TRX, the Vitest JUnit
and the `go test -json` stream are the ones captured under
`dev/fixtures/reports/`, each beside the test source it was written for.
"""

import calendar
import datetime
import hashlib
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
for _path in (os.path.join(REPO, 'scripts', 'run'),
              os.path.join(REPO, 'scripts', 'mcp'),
              os.path.join(REPO, 'dev')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import evidence as evidence_writer                            # noqa: E402
import suites                                                 # noqa: E402
from purlin import evidence as evidence_reader                # noqa: E402
from reports_project import FIXTURES, GO_SPECS                # noqa: E402
from run_project import _ai_project, claude                   # noqa: E402,F401

RUN_SCRIPT = os.path.join(REPO, 'scripts', 'run', 'purlin_run.py')
SIGN_SCRIPT = os.path.join(REPO, 'scripts', 'review', 'sign.py')
STATUS_SCRIPT = os.path.join(REPO, 'scripts', 'run', 'purlin_status.py')
HERE_OS = evidence_reader.host_os()
with open(os.path.join(REPO, 'VERSION'), encoding='utf-8') as _handle:
    VERSION = _handle.read().strip()


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------

def _spec(feature, count, scope='src/'):
    rules = ''.join('- RULE-%d: rule %d\n' % (n, n)
                    for n in range(1, count + 1))
    proofs = ''.join('- PROOF-%d (RULE-%d): observe %d\n' % (n, n, n)
                     for n in range(1, count + 1))
    return ('# Feature: %s\n\n> Scope: %s\n\n## Rules\n\n%s\n## Proof\n\n%s'
            % (feature, scope, rules, proofs))


# A test per proof. `BREAK=<n>` fails test n, `SKIP=<n>` skips it with the
# reason `WHY`, so one file writes each report a test needs.
_ACT = ('import os\n\nimport pytest\n\n\n'
        'def _act(number):\n'
        "    if os.environ.get('SKIP') == str(number):\n"
        "        pytest.skip(os.environ.get('WHY', 'not today'))\n"
        "    assert os.environ.get('BREAK') != str(number)\n")


def _tests(feature, count):
    return _ACT + ''.join(
        '\n\n# purlin: %s PROOF-%d\ndef test_proof_%d():\n    _act(%d)\n'
        % (feature, n, n, n) for n in range(1, count + 1))


def _write(root, rel, text):
    path = os.path.join(str(root), *rel.split('/'))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)
    return path


def _git(root, *args, when=None):
    """git in `root`; `when`, in seconds since 1970, dates a commit."""
    env = dict(os.environ)
    if when is not None:
        env.update(GIT_COMMITTER_DATE='%d +0000' % when,
                   GIT_AUTHOR_DATE='%d +0000' % when)
    done = subprocess.run(['git'] + list(args), cwd=str(root), env=env,
                          capture_output=True, encoding='utf-8')
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def _written_at(root, when, *folders):
    """Date every file of `folders`, or of the whole project, `when`."""
    for top in folders or ('.',):
        for folder, dirs, files in os.walk(os.path.join(str(root), top)):
            dirs[:] = [name for name in dirs if name != '.git']
            for name in files:
                _aged(os.path.join(folder, name), when)


def _checkout(root, when=None):
    _git(root, '-c', 'init.defaultBranch=main', 'init', '-q', '.')
    _git(root, 'config', 'user.email', 'dev@example.com')
    _git(root, 'config', 'user.name', 'Dev')
    _git(root, 'config', 'commit.gpgsign', 'false')
    _commit(root, 'the project', when)
    if when is not None:
        _written_at(root, when)


def _commit(root, message, when=None):
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', message, when=when)


# A day before the captured reports of `dev/fixtures/reports/` were taken,
# further than any zone is from UTC: a checkout holding one is committed then.
BEFORE_THE_CAPTURES = 1790579361 - 86400


def _head(root):
    return _git(root, 'rev-parse', 'HEAD').strip()


def _config(root, tests, name=None):
    data = {'version': VERSION, 'tests': tests}
    if name:
        data['name'] = name
    _write(root, '.purlin/config.json', json.dumps(data))


def _project(tmp_path, features=(('login', 3),), tests=None, git=True,
             folder='project'):
    """A project of `features`, each `(name, proofs)` with its spec, its
    code `src/<name>.py` and its tests `tests/test_<name>.py`."""
    root = tmp_path / folder
    _config(root, tests or [suites.pytest_suite()])
    _write(root, '.gitignore', '.purlin/runtime/\n__pycache__/\n')
    for name, count in features:
        _write(root, 'specs/a/%s.md' % name,
               _spec(name, count, 'src/%s.py' % name))
        _write(root, 'src/%s.py' % name, 'VALUE = 1\n')
        _write(root, 'tests/test_%s.py' % name, _tests(name, count))
    if git:
        _checkout(root)
    return root


def _pytest(root, report, files, cwd=None, extra=(), **env):
    """Run pytest over `files` in `cwd` (the project by default) and write
    its JUnit report to `report`, a path from `root`. The report's path."""
    full = os.path.join(str(root), report)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p',
                    'no:cacheprovider'] + list(extra) + list(files)
                   + ['--junitxml=%s' % full],
                   cwd=str(cwd or root), capture_output=True,
                   env=dict(os.environ, **env))
    return full


def _run(root, *args, cwd=None):
    done = subprocess.run(
        [sys.executable, RUN_SCRIPT, '--project-root', str(root)]
        + list(args), capture_output=True, encoding='utf-8',
        cwd=str(cwd or root), stdin=subprocess.DEVNULL)
    return done.returncode, done.stdout + done.stderr


def _intake(root, *reports, action='--test', more=(), cwd=None):
    args = [action]
    for report in reports:
        args += ['--from-report', report]
    return _run(root, *(args + list(more)), cwd=cwd)


def _file(root, feature, source='local'):
    return os.path.join(str(root), '.purlin', 'evidence', source,
                        '%s.json' % feature)


def _section(root, feature, source='local'):
    with open(_file(root, feature, source), encoding='utf-8') as handle:
        return json.load(handle)['platforms'][HERE_OS]


def _results(root, feature, source='local'):
    return {entry['id']: entry['result']
            for entry in _section(root, feature, source)['proofs']}


def _entry(root, feature, proof_id, source='local'):
    (entry,) = [listed for listed in _section(root, feature, source)['proofs']
                if listed['id'] == proof_id]
    return entry


def _bytes(path):
    with open(path, 'rb') as handle:
        return handle.read()


def _sha(path):
    return hashlib.sha256(_bytes(path)).hexdigest()


def _evidence_bytes(root):
    found = {}
    top = os.path.join(str(root), '.purlin', 'evidence')
    for folder, _dirs, files in os.walk(top):
        for name in files:
            path = os.path.join(folder, name)
            found[os.path.relpath(path, top)] = _bytes(path)
    return found


def _recorded(tmp_path, features=(('login', 3),)):
    """A project whose tests ran and whose evidence is committed: `(root,
    the commit the section names)`."""
    root = _project(tmp_path, features)
    code, out = _run(root, '--all', '--test', '--commit')
    assert code == 0, out
    commit = _section(root, features[0][0])['commit']
    return root, commit


# ---------------------------------------------------------------------------
# Reading the reports
# ---------------------------------------------------------------------------

class TestTheReports:

    # purlin: report_intake PROOF-1
    def test_no_test_is_started_and_the_report_is_left_alone(self, tmp_path):
        suite = suites.pytest_suite()
        suite['run'] = 'touch ran.txt && ' + suite['run']
        root = _project(tmp_path, tests=[suite])
        report = _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        before = _sha(report)
        code, out = _intake(root, 'out/core.xml')
        assert code == 0, out
        assert not os.path.exists(os.path.join(str(root), 'ran.txt'))
        assert _sha(report) == before
        assert _results(root, 'login') == {
            'PROOF-1': 'pass', 'PROOF-2': 'pass', 'PROOF-3': 'pass'}

    # purlin: run_script PROOF-289
    def test_with_no_test_command_the_tool_found_is_set(self, tmp_path):
        root = _project(tmp_path)
        _config(root, [])
        _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        code, out = _intake(root, 'out/core.xml')
        assert code == 0, out
        assert 'Test command for pytest: ' in out and '[y/N]' not in out, out
        assert _results(root, 'login')['PROOF-1'] == 'pass'

    # purlin: report_intake PROOF-2
    def test_a_folder_of_three_formats(self, tmp_path):
        root = tmp_path / 'project'
        shutil.copytree(os.path.join(FIXTURES, 'dotnet', 'App.Tests'),
                        str(root / 'App.Tests'))
        for part in ('cart', 'tax'):
            shutil.copytree(os.path.join(FIXTURES, 'go', part),
                            str(root / part))
        shutil.copy(os.path.join(FIXTURES, 'go', 'go.mod'), str(root))
        _write(root, 'specs/a/greeting.md',
               _spec('greeting', 5, 'App.Tests/'))
        for name, text in GO_SPECS.items():
            _write(root, 'specs/a/%s.md' % name, text)
        _write(root, 'specs/a/login.md', _spec('login', 3, 'src/login.py'))
        _write(root, 'src/login.py', 'VALUE = 1\n')
        _write(root, 'tests/test_login.py', _tests('login', 3))
        _config(root, [
            suites.pytest_suite(),
            {'name': 'dotnet', 'run': 'true', 'report': 'out',
             'format': 'trx', 'files': ['**/*.cs']},
            {'name': 'go', 'run': 'true', 'report': None,
             'format': 'gotest', 'files': ['**/*_test.go']}])
        _write(root, '.gitignore', '.purlin/runtime/\n__pycache__/\n')
        _checkout(root, BEFORE_THE_CAPTURES)
        _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        shutil.copy(os.path.join(FIXTURES, 'dotnet', 'dotnet.trx'),
                    str(root / 'out'))
        shutil.copy(os.path.join(FIXTURES, 'go', 'report.json'),
                    str(root / 'out'))
        code, out = _intake(root, 'out')
        assert 'report not read' not in out, out
        assert _entry(root, 'login', 'PROOF-1')['result'] == 'pass'
        assert _entry(root, 'greeting', 'PROOF-1')['result'] == 'pass'
        assert _entry(root, 'greeting', 'PROOF-2')['result'] == 'fail'
        assert _entry(root, 'cart', 'PROOF-1')['result'] == 'pass'
        assert _entry(root, 'cart', 'PROOF-2')['result'] == 'fail'
        files = {name: _entry(root, name, 'PROOF-1')['reported']['report']
                 ['file'] for name in ('login', 'greeting', 'cart')}
        assert files == {'login': 'out/core.xml', 'greeting': 'out/dotnet.trx',
                         'cart': 'out/report.json'}, out
        assert code == 1, out

    # purlin: report_intake PROOF-3
    def test_a_missing_report_stops_the_run(self, tmp_path):
        root, _taken = _recorded(tmp_path)
        before = _evidence_bytes(root)
        code, out = _intake(root, 'missing.xml')
        assert code == 1, out
        assert out.splitlines()[0] == (
            'missing.xml: report not read. It does not exist. Run '
            'purlin:test to run the tests instead.')
        assert _evidence_bytes(root) == before

    # purlin: report_intake PROOF-4
    def test_a_file_that_is_no_report_stops_the_run(self, tmp_path):
        root = _project(tmp_path)
        _write(root, 'README.md', '# A project\n')
        code, out = _intake(root, 'README.md')
        assert code == 1, out
        assert out.splitlines()[0] == (
            'README.md: report not read. It is not JUnit XML, TRX or go '
            'test -json output. Run purlin:test to run the tests instead.')
        assert not os.path.exists(os.path.join(str(root), '.purlin',
                                               'evidence'))

    # purlin: report_intake PROOF-5
    def test_a_suite_cwd_names_its_files_from_another_folder(self, tmp_path):
        top = tmp_path / 'top'
        child = top / 'child'
        suite = suites.pytest_suite()
        suite['cwd'] = '.'
        _config(child, [suite], name='child')
        _write(child, 'specs/a/login.md', _spec('login', 1, 'src/'))
        _write(child, 'src/login.py', 'VALUE = 1\n')
        _write(child, 'tests/test_a.py', _tests('login', 1))
        _write(top, '.gitignore', '.purlin/runtime/\n__pycache__/\n')
        _checkout(top)
        # xunit1 writes `file`, named from where pytest ran: the top.
        _pytest(child, 'out/a.xml', ['child/tests/test_a.py'], cwd=top,
                extra=['-o', 'junit_family=xunit1'])
        assert b'file="child/tests/test_a.py"' in _bytes(
            str(child / 'out' / 'a.xml'))
        code, out = _intake(child, 'out/a.xml')
        assert code == 0, out
        assert _results(child, 'login') == {'PROOF-1': 'pass'}


# ---------------------------------------------------------------------------
# What is recorded
# ---------------------------------------------------------------------------

def _cells(root, feature='login'):
    """`{rule: its passed cell}` as the status reads it."""
    from purlin import payload as payload_module
    data = payload_module.build_payload(str(root))
    (found,) = [each for each in data['features'] if each['name'] == feature]
    return {rule['id']: rule['cells']['passed'] for rule in found['rules']}


class TestWhatIsRecorded:

    def _two_of_three(self, root):
        _pytest(root, 'out/core.xml', ['tests/test_login.py', '-k',
                                       'proof_1 or proof_2'], BREAK='2')
        return _intake(root, 'out/core.xml')

    # purlin: report_intake PROOF-6
    def test_a_proof_not_in_the_report_keeps_its_result(self, tmp_path):
        root, commit = _recorded(tmp_path)
        code, out = self._two_of_three(root)
        assert code == 1, out
        assert _results(root, 'login') == {
            'PROOF-1': 'pass', 'PROOF-2': 'fail', 'PROOF-3': 'pass'}
        kept = _entry(root, 'login', 'PROOF-3')
        assert kept['carried']['commit'] == commit
        assert 'carried' not in _entry(root, 'login', 'PROOF-1')

    # purlin: report_intake PROOF-7
    def test_a_proof_not_in_the_report_reads_out_of_date_once_its_code_changes(
            self, tmp_path):
        from purlin import payload as payload_module
        root, taken = _recorded(tmp_path)
        _write(root, 'src/login.py', 'VALUE = 2\n')
        _commit(root, 'feat: login answers 2')
        code, out = self._two_of_three(root)
        assert code == 1, out
        assert _results(root, 'login') == {
            'PROOF-1': 'pass', 'PROOF-2': 'fail', 'PROOF-3': 'not run'}
        data = payload_module.build_payload(str(root))
        (login,) = [feature for feature in data['features']
                    if feature['name'] == 'login']
        cells = {rule['id']: rule['cells']['passed'] for rule in login['rules']}
        assert (cells['RULE-1']['word'], cells['RULE-2']['word']) == (
            'passed', 'failed'), cells
        assert (cells['RULE-3']['word'], cells['RULE-3']['reasons']) == (
            'out of date', ['code changed since ' + taken[:7]]), cells

    # purlin: report_intake PROOF-61
    # purlin: report_intake PROOF-62
    @pytest.mark.parametrize('changed', [False, True])
    def test_a_test_the_report_does_not_hold_keeps_its_result(self, tmp_path,
                                                              changed):
        root = _project(tmp_path, (('login', 2),))
        path = 'tests/test_login.py'
        second = '\n\n# purlin: login PROOF-1\ndef test_more():\n    _act(9)\n'
        _write(root, path, _tests('login', 2) + second)
        _commit(root, 'test: one more')
        code, out = _run(root, '--all', '--test', '--commit')
        assert code == 0, out
        taken = _section(root, 'login')['commit'][:7]
        if changed:
            _write(root, 'src/login.py', 'VALUE = 2\n')
            _commit(root, 'feat: login answers 2')
        _pytest(root, 'out/core.xml', [path + '::test_proof_1'])
        code, out = _intake(root, 'out/core.xml')
        cells = _cells(root)
        if changed:
            for rule in ('RULE-1', 'RULE-2'):
                assert (cells[rule]['word'], cells[rule]['reasons']) == (
                    'out of date', ['code changed since ' + taken]), cells
        else:
            assert {cell['word'] for cell in cells.values()} == {'passed'}, out
        # A test deleted, and one no longer marked, stop counting.
        _write(root, path, _tests('login', 2).replace(
            '# purlin: login PROOF-2\n', ''))
        _commit(root, 'test: one fewer')
        _pytest(root, 'out/core.xml', [path + '::test_proof_1'])
        code, out = _intake(root, 'out/core.xml')
        cells = _cells(root)
        assert cells['RULE-1']['word'] == 'passed', (cells, out)
        assert cells['RULE-2']['word'] not in ('passed', 'out of date'), cells

    # purlin: report_intake PROOF-8
    def test_the_kept_line_and_a_feature_left_alone(self, tmp_path):
        root, commit = _recorded(tmp_path, (('login', 3), ('signup', 2)))
        before = _bytes(_file(root, 'signup'))
        _code, out = self._two_of_three(root)
        assert 'login: 2 proofs updated, 1 reused from %s.' % commit[:7] \
            in out.splitlines(), out
        assert _bytes(_file(root, 'signup')) == before

    # purlin: report_intake PROOF-9
    # purlin: report_intake PROOF-52
    def test_a_report_is_read_as_a_run_reads_it(self, tmp_path):
        root = _project(tmp_path)
        _pytest(root, 'out/core.xml', ['tests/test_login.py'], BREAK='2',
                SKIP='3')
        code, out = _intake(root, 'out/core.xml')
        assert code == 1, out
        assert _results(root, 'login') == {
            'PROOF-1': 'pass', 'PROOF-2': 'fail', 'PROOF-3': 'missing'}
        _pytest(root, 'out/core.xml', ['tests/test_login.py'], SKIP='3',
                WHY='nothing to check: no files')
        code, out = _intake(root, 'out/core.xml')
        assert code == 0, out
        assert _results(root, 'login')['PROOF-3'] == 'nothing to check'

    # purlin: report_intake PROOF-10
    def test_an_ai_proof_is_never_taken_from_a_report(self, tmp_path,
                                                      claude):
        root = _ai_project(tmp_path)
        _write(root, 'README.md', 'one\n')
        # The build's folder is ignored: untracked, it would make the run
        # below one taken with changes not committed.
        with open(str(root / '.gitignore'), 'a', encoding='utf-8') as handle:
            handle.write('out/\n')
        _checkout(root)
        _pytest(root, 'out/feat.xml', ['tests/test_feat.py'])
        code, out = _intake(root, 'out/feat.xml')
        assert code == 0, out
        assert _entry(root, 'feat', 'PROOF-2')['result'] == 'not run', out
        assert _entry(root, 'feat', 'PROOF-1')['result'] == 'pass', out
        os.remove(_file(root, 'feat'))
        code, out = _run(root, '--all', '--test', '--commit')
        assert code == 0, out
        first = _entry(root, 'feat', 'PROOF-2')
        assert first['result'] == 'pass'
        taken = _section(root, 'feat')
        code, out = _intake(root, 'out/feat.xml')
        assert code == 0, out
        entry = _entry(root, 'feat', 'PROOF-2')
        where = {key: taken[key] for key in ('commit', 'at', 'machine',
                                             'email')}
        assert entry['result'] == 'pass'
        assert entry['carried'] == where
        assert entry['models'] == [dict(model, carried=where)
                                   for model in first['models']]

    # purlin: report_intake PROOF-11
    def test_an_anchor_of_a_root_with_children(self, tmp_path):
        root = _project(tmp_path, git=False)
        _write(root, 'specs/_anchors/house_style.md',
               '# Anchor: house_style\n\n> Description: the style.\n\n'
               '## Rules\n\n- RULE-1: rule 1\n\n## Proof\n\n'
               '- PROOF-1 (RULE-1): observe 1\n')
        _write(root, 'tests/test_style.py', _ACT +
               '\n\n# purlin: house_style PROOF-1\ndef test_style():\n'
               '    _act(1)\n')
        child = root / 'alpha'
        _config(child, [suites.pytest_suite()], name='alpha')
        _write(child, 'specs/a/api.md', _spec('api', 1, 'src/'))
        _write(child, 'src/api.py', 'VALUE = 1\n')
        _write(child, 'tests/test_api.py', _tests('api', 1))
        _checkout(root)
        _pytest(root, 'out/style.xml', ['tests/test_style.py'])
        code, out = _intake(root, 'out/style.xml')
        assert ('house_style: not recorded. An anchor of a project with '
                'children is proven in parts. Run purlin:test --all.') \
            in out.splitlines(), out
        assert not os.path.exists(_file(root, 'house_style'))
        assert code == 0, out

    # purlin: report_intake PROOF-12
    def test_the_section_names_where_it_was_taken(self, tmp_path):
        root = _project(tmp_path)
        report = _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        code, out = _intake(root, 'out/core.xml')
        assert code == 0, out
        section = _section(root, 'login')
        assert section['commit'] == _head(root)
        assert section['machine'] == platform.node()
        assert section['runner'] == evidence_writer.runner_slug(
            'dev@example.com')
        assert section['reports'] == [{'path': 'out/core.xml',
                                       'sha256': _sha(report)}]

    # purlin: report_intake PROOF-40
    @pytest.mark.skipif(os.name == 'nt', reason='a link needs rights there')
    def test_a_project_reached_through_a_link(self, tmp_path):
        root = _project(tmp_path)
        _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        link = tmp_path / 'link'
        os.symlink(str(root), str(link))
        done = subprocess.run(
            [sys.executable, RUN_SCRIPT, '--project-root', str(link),
             '--test', '--from-report', 'out/core.xml'],
            capture_output=True, encoding='utf-8', cwd=str(root))
        assert done.returncode == 0, done.stdout + done.stderr
        assert _section(root, 'login')['reports'][0]['path'] == 'out/core.xml'

    # purlin: report_intake PROOF-13
    def test_the_status_reads_as_after_a_run(self, tmp_path):
        ran = _project(tmp_path / 'ran')
        code, out = _run(ran, '--all', '--test')
        assert code == 0, out
        read = _project(tmp_path / 'read')
        _pytest(read, 'out/core.xml', ['tests/test_login.py'])
        code, out = _intake(read, 'out/core.xml', more=['--on-commit', 'HEAD'])
        assert code == 0, out
        # A build's report is not left beside the code uncommitted.
        os.remove(os.path.join(str(read), 'out', 'core.xml'))

        def status(root):
            done = subprocess.run(
                [sys.executable, STATUS_SCRIPT, '--project-root', str(root)],
                capture_output=True, encoding='utf-8', cwd=str(root))
            return done.stdout.replace(str(root), '<root>')

        assert status(read) == status(ran)

    # purlin: report_intake PROOF-14
    def test_a_change_not_committed_is_named(self, tmp_path):
        root = _project(tmp_path)
        _write(root, 'src/login.py', 'VALUE = 3\n')
        _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        code, out = _intake(root, 'out/core.xml')
        assert code == 0, out
        assert ('1 file is not committed, first src/login.py. A sign-off '
                'does not take these results. Commit it, run the tests '
                'again, then record the new report.') in out.splitlines(), out
        assert _section(root, 'login')['dirty'] is True
        # What the line says, followed.
        _git(root, 'add', 'src')
        _git(root, 'commit', '-q', '-m', 'the change')
        _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        code, out = _intake(root, 'out/core.xml')
        assert code == 0, out
        assert 'not recorded' not in out and 'not committed, first' not in out
        assert _section(root, 'login')['dirty'] is False

    # purlin: report_intake PROOF-15
    def test_the_report_alone_leaves_the_tree_clean(self, tmp_path):
        root = _project(tmp_path)
        _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        assert '?? out/' in _git(root, 'status', '--porcelain')
        code, out = _intake(root, 'out/core.xml')
        assert code == 0, out
        assert _section(root, 'login')['dirty'] is False
        assert 'is not committed' not in out
        assert 'are not committed, first' not in out


# ---------------------------------------------------------------------------
# Reports that do not tie
# ---------------------------------------------------------------------------

def _jest_project(tmp_path, report):
    """The captured jest project with a `login` spec of 4 proofs, and the
    report `out/jest.xml`: the captured one, or with `file` taken out and
    each name given its outer titles, as jest-junit writes by default."""
    root = tmp_path / 'project'
    shutil.copytree(os.path.join(FIXTURES, 'jest', 'tests'),
                    str(root / 'tests'))
    _write(root, 'specs/a/login.md', _spec('login', 4, 'src/'))
    _config(root, [{'name': 'jest', 'run': 'true', 'report': 'out.xml',
                    'format': 'junit', 'files': ['tests/*.test.*']}])
    _write(root, '.gitignore', '.purlin/runtime/\n')
    _checkout(root, BEFORE_THE_CAPTURES)
    text = _bytes(os.path.join(FIXTURES, 'jest', 'jest.xml')).decode()
    if report == 'default':
        text = re.sub(r' file="[^"]*"', '', text)
        text = re.sub(r'classname="([^"]*)" name="([^"]*)"',
                      r'classname="\1 \2" name="\1 \2"', text)
    _write(root, 'out/jest.xml', text)
    return root


class TestReportsThatDoNotTie:

    # purlin: report_intake PROOF-16
    def test_a_report_none_of_whose_cases_ties_is_named(self, tmp_path):
        root = _jest_project(tmp_path, 'default')
        cases = _bytes(str(root / 'out' / 'jest.xml')).count(b'<testcase ')
        assert cases == 6
        code, out = _intake(root, 'out/jest.xml')
        assert ('out/jest.xml: nothing recorded, 0 of 6 cases tie to a marked '
                "test. It names no test file. Check its test tool's report "
                'settings in references/supported_frameworks.md.'
                ) in out.splitlines(), out
        assert not os.path.exists(_file(root, 'login'))
        assert code == 1, out

    # purlin: report_intake PROOF-63
    @pytest.mark.parametrize('named, why', [
        ('other/thing_test.py', 'other/thing_test.py, which no entry'),
        ('home/ci/project/tests/test_login.py',
         'home/ci/project/tests/test_login.py'),
        ('tests/test_login.py', 'tests/test_login.py, where none')])
    def test_a_report_that_records_nothing_is_a_failure(self, tmp_path, named,
                                                        why):
        root = _project(tmp_path)
        _write(root, 'out/core.xml', '<testsuites><testsuite name="t">'
               '<testcase file="%s" classname="t" name="test_other"/>'
               '</testsuite></testsuites>' % named)
        code, out = _intake(root, 'out/core.xml')
        assert code == 1, out
        assert 'out/core.xml: nothing recorded, 0 of 1 cases tie' in out, out
        assert why in out, out
        assert not os.path.exists(_file(root, 'login')), out

    # purlin: report_intake PROOF-17
    def test_the_same_tests_reported_with_purlins_settings_tie(self,
                                                              tmp_path):
        root = _jest_project(tmp_path, 'purlin')
        code, out = _intake(root, 'out/jest.xml')
        assert 'cases tie to a marked test' not in out, out
        assert _results(root, 'login')['PROOF-1'] == 'pass', out


# ---------------------------------------------------------------------------
# Several projects
# ---------------------------------------------------------------------------

def _two_children(tmp_path):
    root = tmp_path / 'top'
    _config(root, [suites.pytest_suite()])
    for name in ('alpha', 'beta'):
        child = root / name
        _config(child, [suites.pytest_suite()], name=name)
        _write(child, 'specs/a/%s_api.md' % name,
               _spec('%s_api' % name, 1, 'src/'))
        _write(child, 'src/api.py', 'VALUE = 1\n')
        _write(child, 'tests/test_api.py', _ACT +
               '\n\n# purlin: %s_api PROOF-1\ndef test_get():\n    _act(1)\n'
               % name)
    _write(root, '.gitignore', '.purlin/runtime/\n__pycache__/\n')
    _checkout(root)
    return root


class TestSeveralProjects:

    # purlin: report_intake PROOF-18
    def test_a_case_two_projects_tie_counts_in_neither(self, tmp_path):
        root = _two_children(tmp_path)
        _pytest(root, 'out/alpha.xml', ['tests/test_api.py'],
                cwd=root / 'alpha')
        assert b'classname="tests.test_api" name="test_get"' in _bytes(
            str(root / 'out' / 'alpha.xml'))
        code, out = _intake(root, 'out/alpha.xml', more=['--all-projects'])
        assert out.splitlines().count(
            'tests.test_api::test_get: tied in alpha and beta. Neither '
            'records it.') == 1, out
        for name in ('alpha', 'beta'):
            assert not os.path.exists(_file(root / name, '%s_api' % name))
        assert code == 1, out

    # purlin: report_intake PROOF-19
    # purlin: report_intake PROOF-53
    def test_a_path_from_the_top_ties_in_its_own_child(self, tmp_path):
        root = _two_children(tmp_path)
        _pytest(root, 'out/all.xml', ['alpha/tests/test_api.py',
                                      'beta/tests/test_api.py'],
                extra=['-o', 'junit_family=xunit1', '--import-mode=importlib'],
                BREAK='1')
        # pytest writes the path with this system's own separator.
        text = _bytes(str(root / 'out' / 'all.xml')).decode('utf-8')
        for name in ('alpha', 'beta'):
            assert 'file="%s"' % os.path.join(
                name, 'tests', 'test_api.py') in text
        code, out = _intake(root, 'out/all.xml', more=['--all-projects'])
        assert 'tied in' not in out, out
        assert _results(root / 'alpha', 'alpha_api') == {'PROOF-1': 'fail'}
        assert _results(root / 'beta', 'beta_api') == {'PROOF-1': 'fail'}
        assert code == 1, out


# ---------------------------------------------------------------------------
# Committing and the end of the run
# ---------------------------------------------------------------------------

class TestTheEnd:

    # purlin: report_intake PROOF-20
    def test_commit_commits_the_ci_evidence_alone(self, tmp_path):
        root = _project(tmp_path)
        _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        before = _head(root)
        code, out = _intake(root, 'out/', action='--ci', more=['--commit'])
        assert code == 0, out
        assert _git(root, 'rev-list', '%s..HEAD' % before).split() == [
            _head(root)]
        assert _git(root, 'log', '-1', '--format=%s').strip() == (
            'purlin: evidence at %s' % before[:7])
        changed = _git(root, 'show', '--name-only', '--format=',
                       'HEAD').split()
        assert changed == ['.purlin/evidence/ci/login.json']
        assert '?? out/' in _git(root, 'status', '--porcelain')

    def _five(self, tmp_path, **env):
        root = _project(tmp_path, (('login', 3), ('signup', 2)))
        _pytest(root, 'out/login.xml', ['tests/test_login.py'], **env)
        _pytest(root, 'out/signup.xml', ['tests/test_signup.py'])
        return root, _intake(root, 'out/login.xml', 'out/signup.xml')

    # purlin: report_intake PROOF-21
    def test_the_updated_line_and_the_status(self, tmp_path):
        root, (code, out) = self._five(tmp_path)
        assert code == 0, out
        assert 'Updated 5 proofs of 2 features from 2 reports.' \
            in out.splitlines(), out
        done = subprocess.run(
            [sys.executable, STATUS_SCRIPT, '--project-root', str(root)],
            capture_output=True, encoding='utf-8', cwd=str(root))
        assert out.rstrip('\n').endswith(done.stdout.rstrip('\n')), out

    # purlin: report_intake PROOF-22
    def test_a_failing_recorded_test_exits_1(self, tmp_path):
        _root, (code, out) = self._five(tmp_path, BREAK='1')
        assert code == 1, out
        assert 'Updated 5 proofs of 2 features from 2 reports.' \
            in out.splitlines(), out


# ---------------------------------------------------------------------------
# The captured reports, as a run reads them
# ---------------------------------------------------------------------------

def _copying(tmp_path, tool, report, fmt, files, spec, folder,
             when=BEFORE_THE_CAPTURES):
    """The captured project `tool` whose one suite copies its captured
    report: a run of it reads that report as the build wrote it."""
    root = tmp_path / folder
    shutil.copytree(os.path.join(FIXTURES, tool), str(root))
    _write(root, 'specs/a/%s.md' % spec[0], _spec(spec[0], spec[1], 'src/'))
    target = '.purlin/runtime/reports/%s' % report
    _config(root, [{'name': tool, 'run': 'cp %s %s' % (report, target),
                    'report': target, 'format': fmt, 'files': files}])
    _write(root, '.gitignore', '.purlin/runtime/\n')
    os.makedirs(os.path.join(str(root), '.purlin', 'runtime', 'reports'),
                exist_ok=True)
    _checkout(root, when)
    return root


class TestTheCapturedReports:

    @pytest.mark.parametrize('tool, report, fmt, files, spec, results', [
        ('dotnet', 'dotnet.trx', 'trx', ['**/*.cs'], ('greeting', 5),
         {'PROOF-1': 'pass', 'PROOF-2': 'fail', 'PROOF-3': 'missing',
          'PROOF-4': 'pass', 'PROOF-5': 'fail'}),
        ('vitest', 'vitest.xml', 'junit', ['tests/*.test.*'], ('login', 4),
         {'PROOF-1': 'pass', 'PROOF-2': 'pass', 'PROOF-3': 'missing',
          'PROOF-4': 'pass'}),
    ])
    # purlin: report_intake PROOF-23
    def test_a_captured_report_records_what_a_run_records(
            self, tmp_path, tool, report, fmt, files, spec, results):
        ran = _copying(tmp_path, tool, report, fmt, files, spec, 'ran')
        _run(ran, '--all', '--test')
        read = _copying(tmp_path, tool, report, fmt, files, spec, 'read')
        _code, out = _intake(read, report)
        assert _results(read, spec[0]) == results, out
        assert _results(ran, spec[0]) == results

    # purlin: report_intake PROOF-24
    def test_the_package_names_the_report(self, tmp_path):
        root = _project(tmp_path)
        report = _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        code, out = _intake(root, 'out/core.xml', more=['--commit'])
        assert code == 0, out
        sys.path.insert(0, os.path.join(REPO, 'scripts', 'export'))
        import package as package_module
        built = package_module.build(str(root), '1.0.0')
        tests = [test for feature in built['features']
                 if feature['name'] == 'login'
                 for rule in feature['rules']
                 for result in rule['results']
                 for test in result['tests']]
        assert tests, built
        for test in tests:
            assert test['reported']['report'] == {
                'file': 'out/core.xml', 'sha256': _sha(report)}, test


# ---------------------------------------------------------------------------
# A report older than the code
# ---------------------------------------------------------------------------

DO_AGAIN = ('Run the tests again and record the report they write, or run '
            'purlin:test.')


def _stamp(seconds):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(seconds))


def _by_hand(root, report, *names, timestamp=None, feature='login'):
    """A JUnit report in which each test of `names` passed."""
    _write(root, report, '<testsuites><testsuite name="s"%s>%s</testsuite>'
           '</testsuites>' % (
               '' if timestamp is None else ' timestamp="%s"' % timestamp,
               ''.join('<testcase classname="tests.test_%s" name="%s" '
                       'time="0.1"/>' % (feature, name) for name in names)))
    return os.path.join(str(root), *report.split('/'))


def _aged(path, seconds):
    os.utime(path, (seconds, seconds))


# Each captured report: the tool, its file, where a project holds its tests,
# the spec and the second it was taken in.
CAPTURES = {
    'jest': ('jest.xml', 'junit', ['tests/*.test.*'], ('login', 4),
             1790579362),
    'vitest': ('vitest.xml', 'junit', ['tests/*.test.*'], ('login', 4),
               1790579363),
    'dotnet': ('dotnet.trx', 'trx', ['**/*.cs'], ('greeting', 5),
               1790579383),
    'go': ('report.json', 'gotest', ['**/*_test.go'], ('cart', 2),
           1790611331),
}


def _captured(tmp_path, tool, when):
    """The captured project `tool`, committed at the second `when`, and the
    name of its report, a new file as a download leaves it."""
    report, fmt, files, spec, _taken = CAPTURES[tool]
    root = tmp_path / tool
    if root.exists():
        shutil.rmtree(str(root))
    root = _copying(tmp_path, tool, report, fmt, files, spec, tool, when)
    return root, report, spec[0]


HERE = platform.node()


class TestAReportOlderThanTheCode:

    # purlin: report_intake PROOF-42
    def test_a_commit_of_other_files_refuses_nothing(self, tmp_path):
        base = _project(tmp_path, (('login', 3), ('signup', 2)))
        _pytest(base, 'out/core.xml', ['tests/test_login.py'])
        when = int(time.time()) + 60

        def readme(root):
            _write(root, 'README.md', 'words\n')
            _git(root, 'add', 'README.md')
            _git(root, 'commit', '-q', '-m', 'words', when=when)

        def reworded(root):
            _git(root, 'commit', '-q', '--amend', '-m', 'said better',
                 when=when)

        def merged(root):
            _git(root, 'checkout', '-q', '-b', 'other')
            _write(root, 'src/signup.py', 'VALUE = 2\n')
            _git(root, 'add', 'src')
            _git(root, 'commit', '-q', '-m', 'signup', when=when)
            _git(root, 'checkout', '-q', 'main')
            _git(root, 'merge', '-q', '--no-ff', '-m', 'merge', 'other',
                 when=when)
        for change in (readme, reworded, merged):
            root = tmp_path / change.__name__
            shutil.copytree(str(base), str(root))
            before = _head(root)
            change(root)
            assert _head(root) != before
            code, out = _intake(root, 'out/core.xml')
            assert code == 0 and 'not recorded' not in out, (change, out)
            assert set(_results(root, 'login').values()) == {'pass'}

    # purlin: report_intake PROOF-43
    def test_an_amend_or_a_merge_that_changes_the_code_refuses(self,
                                                               tmp_path):
        base = _project(tmp_path)
        now = int(time.time())
        # The other branch's change is older than the report.
        _git(base, 'checkout', '-q', '-b', 'other')
        _write(base, 'src/login.py', 'VALUE = broken\n')
        _git(base, 'commit', '-q', '-a', '-m', 'break it', when=now - 60)
        _git(base, 'checkout', '-q', 'main')
        _pytest(base, 'out/core.xml', ['tests/test_login.py'])

        def amended(root):
            _write(root, 'src/login.py', 'VALUE = broken\n')
            _git(root, 'commit', '-q', '-a', '--amend', '--no-edit',
                 when=now + 60)
            _written_at(root, now + 60, 'src')

        def merged(root):
            _git(root, 'merge', '-q', '--no-ff', '-m', 'merge', 'other',
                 when=now + 60)
            _written_at(root, now + 60, 'src')
        for change in (amended, merged):
            root = tmp_path / change.__name__
            shutil.copytree(str(base), str(root))
            change(root)
            code, out = _intake(root, 'out/core.xml')
            assert ', before src/login.py was last changed.' in out, (
                change, out)
            assert code == 1 and _evidence_bytes(root) == {}, out

    # purlin: report_intake PROOF-44
    def test_one_project_s_commit_refuses_no_other_s_reports(self, tmp_path):
        root = _two_children(tmp_path)
        _pytest(root, 'out/all.xml', ['alpha/tests/test_api.py',
                                      'beta/tests/test_api.py'],
                extra=['-o', 'junit_family=xunit1', '--import-mode=importlib'])
        _write(root, 'alpha/tests/test_api.py',
               _bytes(str(root / 'alpha/tests/test_api.py')).decode()
               + '\n\nMORE = 1\n')
        _git(root, 'add', 'alpha')
        _git(root, 'commit', '-q', '-m', 'alpha alone',
             when=int(time.time()) + 60)
        _written_at(root, int(time.time()) + 60, 'alpha')
        code, out = _intake(root, 'out/all.xml', more=['--all-projects'])
        (line,) = [line for line in out.splitlines()
                   if 'not recorded' in line]
        assert 'not recorded for alpha_api. It was taken at ' in line, line
        assert code == 1, out
        assert not os.path.exists(_file(root / 'alpha', 'alpha_api'))
        assert _results(root / 'beta', 'beta_api') == {'PROOF-1': 'pass'}

    # purlin: report_intake PROOF-27
    def test_an_evidence_commit_refuses_no_report(self, tmp_path):
        root = _project(tmp_path, (('login', 3), ('signup', 2)))
        _pytest(root, 'out/login.xml', ['tests/test_login.py'])
        _pytest(root, 'out/signup.xml', ['tests/test_signup.py'])
        code, out = _intake(root, 'out/login.xml', more=['--commit'])
        assert code == 0, out
        # The evidence commit, dated a minute after the second report.
        _git(root, 'commit', '-q', '--amend', '--no-edit',
             when=int(time.time()) + 60)
        code, out = _intake(root, 'out/signup.xml', more=['--commit'])
        assert code == 0, out
        assert 'not recorded' not in out
        assert set(_results(root, 'signup').values()) == {'pass'}

    @pytest.mark.skipif(not hasattr(time, 'tzset'),
                        reason='TZ sets the zone on POSIX alone')
    @pytest.mark.parametrize('zone', ['America/New_York', 'Asia/Tokyo', 'UTC'])
    # purlin: report_intake PROOF-28
    def test_each_format_says_when_it_was_taken(self, tmp_path, monkeypatch,
                                                zone):
        monkeypatch.setenv('TZ', zone)
        for tool, found in CAPTURES.items():
            # The jest report's time names no zone: read in Tokyo, it is the
            # local one, 9 hours before it as UTC.
            read = found[4] - (9 * 3600 if (tool, zone) == (
                'jest', 'Asia/Tokyo') else 0)
            root, report, _name = _captured(tmp_path, tool, found[4] + 60)
            _code, out = _intake(root, report)
            assert '%s: not recorded for %s. It was taken at %s, before' % (
                report, found[3][0], _stamp(read)) in out, out
            assert _evidence_bytes(root) == {}, tool
            root, report, name = _captured(tmp_path, tool,
                                           BEFORE_THE_CAPTURES)
            _code, out = _intake(root, report)
            assert 'not recorded' not in out, out
            assert _entry(root, name, 'PROOF-1')['result'] == 'pass', out

    @pytest.mark.skipif(not hasattr(time, 'tzset'),
                        reason='TZ sets the zone on POSIX alone')
    # purlin: report_intake PROOF-45
    def test_a_time_with_no_zone_is_never_read_as_newer(self, tmp_path,
                                                        monkeypatch):
        monkeypatch.setenv('TZ', 'America/New_York')
        root = _project(tmp_path)
        made = int(_git(root, 'log', '-1', '--format=%ct'))
        report = _by_hand(root, 'out/core.xml', 'test_proof_1',
                          timestamp=_stamp(made - 7200).rstrip('Z'))
        assert os.stat(report).st_mtime >= made
        code, out = _intake(root, 'out/core.xml')
        (line,) = [line for line in out.splitlines()
                   if 'not recorded' in line]
        assert 'It was taken at %s, before' % _stamp(made - 7200) in line
        assert (' Its time names no zone, so it was read as the earlier of '
                'local time and UTC. Run the tests again') in line, line
        assert code == 1 and _evidence_bytes(root) == {}, out

    @pytest.mark.parametrize('timestamp', [None, '0001-01-01T00:00:00Z'])
    # purlin: report_intake PROOF-29
    def test_a_report_with_no_time_is_taken_at_an_unknown_one(
            self, tmp_path, timestamp):
        root = _project(tmp_path)
        report = _by_hand(root, 'out/core.xml', 'test_proof_1',
                          timestamp=timestamp)
        made = int(_git(root, 'log', '-1', '--format=%ct'))
        _aged(report, made - 60)
        code, out = _intake(root, 'out/core.xml')
        assert ('out/core.xml: not recorded for login. It was taken at %s, '
                'before' % _stamp(made - 60)) in out, out
        assert code == 1, out
        _aged(report, made)
        code, out = _intake(root, 'out/core.xml')
        assert code == 0, out
        entry = _entry(root, 'login', 'PROOF-1')
        assert entry['result'] == 'pass'
        assert entry['from_report'] == {'at': '', 'machine': HERE,
                                        'commit': ''}

    # purlin: report_intake PROOF-46
    def test_each_result_names_when_its_report_was_taken(self, tmp_path):
        root = _project(tmp_path)
        made = int(_git(root, 'log', '-1', '--format=%ct'))
        _by_hand(root, 'out/all.xml', 'test_proof_1', 'test_proof_2',
                 'test_proof_3', timestamp=_stamp(made + 5))
        _by_hand(root, 'out/one.xml', 'test_proof_1',
                 timestamp='%s+02:00' % _stamp(made + 7200 + 9).rstrip('Z'))
        for report in ('out/all.xml', 'out/one.xml'):
            code, out = _intake(root, report)
            assert code == 0, out
        assert {entry['id']: entry['from_report']['at']
                for entry in _section(root, 'login')['proofs']} == {
            'PROOF-1': _stamp(made + 9), 'PROOF-2': _stamp(made + 5),
            'PROOF-3': _stamp(made + 5)}

    # purlin: report_intake PROOF-47
    def test_a_report_with_no_time_is_said_not_to_count(self, tmp_path):
        root = _project(tmp_path)
        said = ('out/core.xml: recorded, but a sign-off does not count its '
                'results: it holds no time of its own. '
                'references/supported_frameworks.md says which tools write '
                'one.')
        made = int(_git(root, 'log', '-1', '--format=%ct'))
        for action, timestamp, times in (
                ('--ci', None, 1), ('--test', None, 1),
                ('--ci', _stamp(made + 5), 0),
                ('--test', _stamp(made + 6), 0)):
            _by_hand(root, 'out/core.xml', 'test_proof_1',
                     timestamp=timestamp)
            code, out = _intake(root, 'out/core.xml', action=action)
            assert code == 0, out
            assert out.splitlines().count(said) == times, out
            assert _entry(root, 'login', 'PROOF-1',
                          'ci' if action == '--ci' else 'local')[
                'from_report'] == {'at': timestamp or '', 'machine': HERE,
                                   'commit': ''}

    # purlin: report_intake PROOF-30
    # purlin: report_intake PROOF-54
    def test_a_file_edited_after_the_report_refuses_its_feature(self,
                                                               tmp_path):
        root = _project(tmp_path, (('login', 3), ('signup', 2)))
        _pytest(root, 'out/core.xml', ['tests/test_login.py',
                                       'tests/test_signup.py'])
        _write(root, 'src/login.py', 'VALUE = 2\n')
        _aged(str(root / 'src' / 'login.py'), int(time.time()) + 60)
        code, out = _intake(root, 'out/core.xml')
        (line,) = [line for line in out.splitlines()
                   if 'not recorded' in line]
        assert line.startswith(
            'out/core.xml: not recorded for login. It was taken at '), line
        assert line.endswith(', before src/login.py was last changed. '
                             + DO_AGAIN), line
        assert code == 1, out
        assert not os.path.exists(_file(root, 'login'))
        assert set(_results(root, 'signup').values()) == {'pass'}

    # purlin: report_intake PROOF-48
    # purlin: report_intake PROOF-55
    @pytest.mark.parametrize('case', [
        'committed after its tests ran', 'the branch it ran on',
        'another branch, broken here', 'another branch, its file gone here',
        'another branch and back'])
    def test_a_report_of_this_checkout_speaks_for_the_files_it_ran_on(
            self, tmp_path, case):
        root = _project(tmp_path)
        _write(root, 'src/extra.py', 'VALUE = 1\n')
        spec = root / 'specs/a/login.md'
        spec.write_text(spec.read_text(encoding='utf-8').replace(
            '> Scope: src/login.py', '> Scope: src/login.py, src/extra.py'),
            encoding='utf-8')
        _commit(root, 'the extra')
        now = int(time.time())
        _written_at(root, now - 3600)
        _git(root, 'checkout', '-q', '-b', 'fix')
        _write(root, 'src/login.py', 'VALUE = "fixed"\n')
        _aged(str(root / 'src/login.py'), now - 600)
        if case == 'another branch, its file gone here':
            os.remove(str(root / 'src/extra.py'))
            _git(root, 'rm', '-q', '--cached', 'src/extra.py')
            _aged(str(root / 'src'), now - 600)
        if case != 'committed after its tests ran':
            _git(root, 'commit', '-q', '-a', '-m', 'fix it', when=now - 600)
        _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        refused = None
        if case == 'committed after its tests ran':
            _git(root, 'commit', '-q', '-a', '-m', 'fix it', when=now + 60)
        elif case != 'the branch it ran on':
            _git(root, 'checkout', '-q', 'main')
            refused = 'src/login.py'
            if case == 'another branch, its file gone here':
                _written_at(root, now - 600, 'src')
                _aged(str(root / 'src/extra.py'), now + 60)
                refused = 'src/extra.py'
            elif case == 'another branch and back':
                _git(root, 'checkout', '-q', 'fix')
            if refused == 'src/login.py':
                _aged(str(root / refused), now + 60)
        code, out = _intake(root, 'out/core.xml')
        if refused:
            assert ', before %s was last changed. ' % refused in out, out
            assert code == 1 and _evidence_bytes(root) == {}, out
        else:
            assert code == 0 and 'not recorded' not in out, out
            assert set(_results(root, 'login').values()) == {'pass'}

    # purlin: report_intake PROOF-49
    def test_a_report_whose_commit_is_named_is_compared_with_it(self,
                                                                tmp_path):
        root = _project(tmp_path, (('login', 3), ('signup', 2)))
        _pytest(root, 'out/core.xml', ['tests/test_login.py',
                                       'tests/test_signup.py'])
        ran = _head(root)
        _write(root, 'src/login.py', 'VALUE = 2\n')
        _git(root, 'commit', '-q', '-a', '-m', 'change it')
        _written_at(root, int(time.time()) + 60)
        code, out = _intake(root, 'out/core.xml',
                            more=['--on-commit', ran[:9]])
        assert ('out/core.xml: not recorded for login. It ran on commit %s, '
                'and src/login.py is not as that commit holds it. %s' % (
                    ran[:7], DO_AGAIN)) in out.splitlines(), out
        assert code == 1 and not os.path.exists(_file(root, 'login')), out
        assert set(_results(root, 'signup').values()) == {'pass'}
        code, out = _intake(root, 'out/core.xml', more=['--on-commit', 'HEAD'])
        assert code == 0 and 'not recorded' not in out, out
        code, out = _intake(root, 'out/core.xml', more=['--on-commit', 'nope'])
        assert (code, out) == (1, 'out/core.xml: report not read. nope is no '
                               'commit of this repository.\n')

    # purlin: report_intake PROOF-32
    def test_a_result_of_uncommitted_changes_is_not_kept(self, tmp_path):
        root = _project(tmp_path)
        _write(root, 'notes.txt', 'one\n')
        _commit(root, 'docs: a note')
        _write(root, 'notes.txt', 'two\n')
        code, out = _run(root, '--all', '--test')
        assert code == 0 and _section(root, 'login')['dirty'] is True, out
        _write(root, 'notes.txt', 'one\n')
        _pytest(root, 'out/core.xml', ['tests/test_login.py', '-k',
                                       'proof_1'])
        _code, out = _intake(root, 'out/core.xml')
        assert _section(root, 'login')['dirty'] is False
        assert _results(root, 'login') == {
            'PROOF-1': 'pass', 'PROOF-2': 'not run', 'PROOF-3': 'not run'}
        assert '  2 rules to test: purlin:test' in out.splitlines(), out


# ---------------------------------------------------------------------------
# What a sign-off counts
# ---------------------------------------------------------------------------

class TestWhatASignOffCounts:

    @staticmethod
    def _committed(tmp_path, action, timed=True):
        """`login`'s passing results recorded from pytest's own report and
        committed, nothing else changed."""
        root = _project(tmp_path)
        _write(root, '.gitignore',
               '.purlin/runtime/\n__pycache__/\nout/\npurlin-report.html\n')
        _commit(root, 'ignore the reports')
        report = _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        if not timed:
            text = _bytes(report).decode()
            _write(root, 'out/core.xml',
                   re.sub(r' timestamp="[^"]*"', '', text))
        code, out = _intake(root, 'out/core.xml', action=action,
                            more=['--commit'])
        assert code == 0, out
        assert set(_results(root, 'login', 'ci' if action == '--ci'
                            else 'local').values()) == {'pass'}
        return root

    @staticmethod
    def _shown(root):
        done = subprocess.run(
            [sys.executable, SIGN_SCRIPT, '--project-root', str(root),
             '--version', '1.0.0', '--show'], capture_output=True,
            encoding='utf-8', cwd=str(root), stdin=subprocess.DEVNULL)
        return done.returncode, (done.stdout + done.stderr).splitlines()

    # purlin: signatures PROOF-346
    def test_a_report_counts_in_either_folder(self, tmp_path):
        for action in ('--test', '--ci'):
            root = self._committed(tmp_path / action.strip('-'), action)
            code, lines = self._shown(root)
            assert code == 0, lines
            assert not [line for line in lines
                        if line.startswith('No sign-off')], lines

    # purlin: signatures PROOF-347
    def test_one_from_a_report_with_no_time_is_refused(self, tmp_path):
        here = evidence_reader.os_word(HERE_OS)
        for action, command in (('--ci', 'purlin:test on %s' % here),
                                ('--test', 'purlin:test --all --commit')):
            root = self._committed(tmp_path / action.strip('-'), action, False)
            assert self._shown(root) == (1, [
                'No sign-off: these results were recorded from a report with '
                'no time of its own: login on %s. Run %s, then purlin:sign.'
                % (here, command)])
        code, out = _run(root, '--test', '--all', '--commit')
        assert code == 0, out
        assert self._shown(root)[0] == 0

    # purlin: signatures PROOF-348
    def test_one_whose_environment_is_not_whole_is_refused(self, tmp_path):
        root = self._committed(tmp_path, '--test')
        whole = _section(root, 'login')
        assert evidence_reader.report_gaps(whole) == []

        def less(change):
            section = json.loads(json.dumps(whole))
            change(section)
            return evidence_reader.report_gaps(section)

        def no_file(section):
            for entry in section['proofs']:
                entry['reported']['report'] = None
        assert less(no_file) == ['path and sha256']
        for key, word in (('commit', 'commit'), ('machine', 'machine'),
                          ('email', 'git email'),
                          ('dirty', 'word on uncommitted changes')):
            assert less(lambda section: section.pop(key)) == [word]
        assert less(lambda section: section.update(email='unknown')) == [
            'git email']
        path = _file(root, 'login')
        data = json.loads(_bytes(path).decode())
        del data['platforms'][HERE_OS]['machine']
        _write(root, os.path.relpath(path, str(root)).replace(os.sep, '/'),
               json.dumps(data, indent=2))
        _commit(root, 'purlin: evidence edited')
        code, lines = self._shown(root)
        assert code == 1 and len(lines) == 1, lines
        assert lines[0].startswith(
            'No sign-off: these results were recorded from a report with no '
            'machine: login on '), lines

    # purlin: signatures PROOF-349
    def test_the_walk_says_a_report_gave_the_results(self, tmp_path):
        root = self._committed(tmp_path, '--test')
        section = _section(root, 'login')
        held = section['proofs'][0]['from_report']['at']
        text = _bytes(str(root / 'out' / 'core.xml')).decode()
        # The report's own time, with this machine's offset, in UTC.
        given = datetime.datetime.fromisoformat(
            re.search(r'timestamp="([^"]+)"', text).group(1))
        assert held == given.astimezone(datetime.timezone.utc).strftime(
            '%Y-%m-%dT%H:%M:%SZ')

        def words(at):
            return '%s %s UTC' % (at[:10], at[11:16])
        _code, lines = self._shown(root)
        assert (
            'Taken from a report, not from a run by Purlin: recorded by '
            'dev@example.com on %s at %s on %s, its tests run at %s on a '
            'commit that was not named: 3 rules on %s.' % (platform.node(), words(section['at']),
                        section['commit'][:7], words(held),
                        evidence_reader.os_word(HERE_OS))) in lines, lines
        assert not [line for line in lines if line.startswith('Tests run by')]
        # The same report again, its commit named.
        ran_on = _head(root)
        code, out = _intake(root, 'out/core.xml',
                            more=['--on-commit', 'HEAD', '--commit'])
        assert code == 0, out
        _code, again = self._shown(root)
        assert [line for line in again if line.startswith('Taken from a')
                and 'UTC on %s: 3 rules' % ran_on[:7] in line], again
        _write(root, 'README.md', 'words\n')
        _commit(root, 'words')
        code, out = _run(root, '--test', '--all', '--commit')
        assert code == 0, out
        _code, lines = self._shown(root)
        assert [line for line in lines if line.startswith(
            'Reused, taken from a report, not from a run by Purlin: '
            'recorded by dev@example.com on %s, the newest at '
            % platform.node())], lines

    # purlin: package PROOF-137
    def test_the_package_says_which_results_a_report_gave(self, tmp_path):
        root = _project(tmp_path, (('login', 3), ('signup', 2)))
        code, out = _run(root, '--test', '--all', '--commit')
        assert code == 0, out
        report = _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        code, out = _intake(root, 'out/core.xml', more=['--commit'])
        assert code == 0, out
        held = {'at': _entry(root, 'login', 'PROOF-1')['from_report']['at'],
                'commit': None}
        assert held['at']
        sys.path.insert(0, os.path.join(REPO, 'scripts', 'export'))
        import package as package_module
        built = package_module.build(str(root), '1.0.0')
        assert [(run['rules'], run.get('from_report', 'none'), run['by'],
                 run['machine']) for run in built['runs']] == [
            (2, 'none', 'dev@example.com', platform.node()),
            (3, held['at'], 'dev@example.com', platform.node())]
        tests = {feature['name']: [
            test for rule in feature['rules'] for result in rule['results']
            for test in result['tests']] for feature in built['features']}
        assert len(tests['login']) == 3 and len(tests['signup']) == 2
        for test in tests['login']:
            assert test['from_report'] == held
            assert test['reported']['report'] == {
                'file': 'out/core.xml', 'sha256': _sha(report)}
        assert not [test for test in tests['signup'] if 'from_report' in test]


# ---------------------------------------------------------------------------
# Files that cannot be read
# ---------------------------------------------------------------------------

def _go_project(tmp_path):
    """The captured go project with a `cart` spec, and its stream's text."""
    root = tmp_path / 'go'
    shutil.copytree(os.path.join(FIXTURES, 'go'), str(root))
    os.remove(str(root / 'report.json'))
    for name, text in GO_SPECS.items():
        _write(root, 'specs/a/%s.md' % name, text)
    _config(root, [{'name': 'go', 'run': 'true', 'report': None,
                    'format': 'gotest', 'files': ['**/*_test.go']}])
    _write(root, '.gitignore', '.purlin/runtime/\n')
    _checkout(root, BEFORE_THE_CAPTURES)
    return root, _bytes(os.path.join(FIXTURES, 'go', 'report.json')).decode()


class TestFilesThatCannotBeRead:

    # purlin: report_intake PROOF-33
    def test_a_report_cut_short_in_a_folder_stops_the_run(self, tmp_path):
        root, _taken = _recorded(tmp_path)
        before = _evidence_bytes(root)
        _pytest(root, 'out/a.xml', ['tests/test_login.py', '-k', 'proof_1'])
        cut = _pytest(root, 'out/b.xml', ['tests/test_login.py', '-k',
                                          'proof_2'], BREAK='2')
        data = _bytes(cut)
        with open(cut, 'wb') as handle:
            handle.write(data[:len(data) // 2])
        code, out = _intake(root, 'out')
        assert out.splitlines() == [
            'out/b.xml: report not read. It is XML that cannot be parsed, as '
            'a report cut short is. Run purlin:test to run the tests '
            'instead.']
        assert code == 1
        assert _evidence_bytes(root) == before

    # purlin: report_intake PROOF-34
    def test_a_file_of_another_kind_in_a_folder_is_passed_over(self,
                                                               tmp_path):
        root = _project(tmp_path)
        _pytest(root, 'out/a.xml', ['tests/test_login.py'])
        _write(root, 'out/coverage.xml', '<coverage/>\n')
        _write(root, 'out/results.json', '{\n  "passed": 3\n}\n')
        _write(root, 'out/events.jsonl', '{"a": 1}\n{"a": 2}\n')
        _write(root, 'out/notes.txt', 'no report\n')
        code, out = _intake(root, 'out')
        assert code == 0, out
        assert 'report not read' not in out, out
        assert [entry['path'] for entry in
                _section(root, 'login')['reports']] == ['out/a.xml']
        code, out = _intake(root, 'out/coverage.xml')
        assert out.splitlines() == [
            'out/coverage.xml: report not read. It is not JUnit XML, TRX or '
            'go test -json output. Run purlin:test to run the tests instead.']
        assert code == 1

    # purlin: report_intake PROOF-41
    def test_a_file_that_cannot_be_parsed_is_named(self, tmp_path):
        root = _project(tmp_path)
        _pytest(root, 'out/a.xml', ['tests/test_login.py'])
        _write(root, 'out/empty.xml', '')
        _write(root, 'out/half.json', '{"a":')
        code, out = _intake(root, 'out')
        assert out.splitlines() == [
            '%s: report not read. It is not JUnit XML, TRX or go test -json '
            'output. Run purlin:test to run the tests instead.' % path
            for path in ('out/empty.xml', 'out/half.json')]
        assert code == 1

    # purlin: report_intake PROOF-35
    def test_a_subfolder_is_not_read(self, tmp_path):
        root = _project(tmp_path)
        _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        _write(root, 'out/old/b.xml', '<testsuites><testsuite name="s">')
        code, out = _intake(root, 'out')
        assert code == 0, out
        assert [entry['path'] for entry in
                _section(root, 'login')['reports']] == ['out/core.xml']

    # purlin: report_intake PROOF-36
    def test_a_plain_line_in_a_go_stream_is_passed_over(self, tmp_path):
        root, text = _go_project(tmp_path)
        _write(root, 'out/report.json', text)
        _code, out = _intake(root, 'out/report.json')
        plain = _results(root, 'cart')
        assert (plain['PROOF-1'], plain['PROOF-2']) == ('pass', 'fail'), out
        os.remove(_file(root, 'cart'))
        lines = text.splitlines()
        lines.insert(len(lines) // 2,
                     'FAIL\texample.com/shop/tax [build failed]')
        _write(root, 'out/report.json', '\n'.join(lines) + '\n')
        _code, out = _intake(root, 'out/report.json')
        assert 'report not read' not in out, out
        assert _results(root, 'cart') == plain

    # purlin: report_intake PROOF-39
    def test_a_marker_no_spec_has_is_passed_over(self, tmp_path):
        root, text = _go_project(tmp_path)
        os.remove(str(root / 'specs' / 'a' / 'tax.md'))
        _write(root, 'out/report.json', text)
        _code, out = _intake(root, 'out/report.json')
        assert 'Traceback' not in out, out
        assert _entry(root, 'cart', 'PROOF-1')['result'] == 'pass'
        assert not os.path.exists(_file(root, 'tax'))

    # purlin: report_intake PROOF-37
    def test_a_go_stream_cut_short_is_not_read(self, tmp_path):
        root, text = _go_project(tmp_path)
        _write(root, 'out/report.json', text.rstrip()[:-12])
        code, out = _intake(root, 'out/report.json')
        assert out.splitlines() == [
            'out/report.json: report not read. Its last line is cut short. '
            'Run purlin:test to run the tests instead.']
        assert code == 1

    # purlin: report_intake PROOF-38
    def test_utf_16_is_read(self, tmp_path):
        root = _project(tmp_path)
        report = _pytest(root, 'out/core.xml', ['tests/test_login.py'],
                         BREAK='2')
        text = _bytes(report).decode('utf-8')
        assert text.startswith('<?xml version="1.0" encoding="utf-8"?>')
        with open(report, 'wb') as handle:
            handle.write(text.replace('utf-8', 'utf-16', 1).encode('utf-16'))
        _code, out = _intake(root, 'out/core.xml')
        assert 'report not read' not in out, out
        assert _results(root, 'login') == {
            'PROOF-1': 'pass', 'PROOF-2': 'fail', 'PROOF-3': 'pass'}
        go, text = _go_project(tmp_path)
        _write(go, 'out/report.json', '')
        with open(str(go / 'out' / 'report.json'), 'wb') as handle:
            handle.write(text.encode('utf-16'))
        _code, out = _intake(go, 'out/report.json')
        assert 'report not read' not in out, out
        assert _entry(go, 'cart', 'PROOF-1')['result'] == 'pass'
        assert _entry(go, 'cart', 'PROOF-2')['result'] == 'fail'


# ---------------------------------------------------------------------------
# Where the reports ran, and several at once
# ---------------------------------------------------------------------------

OTHER = 'windows' if HERE_OS != 'windows' else 'linux'


def _named(root, report, host, *names):
    """A JUnit report of `names`, passing, written by a tool that names the
    machine `host`."""
    path = _by_hand(root, report, *names, timestamp=_stamp(time.time() + 5))
    with open(path, encoding='utf-8') as handle:
        text = handle.read()
    _write(root, report, text.replace(
        '<testsuite ', '<testsuite hostname="%s" ' % host))


class TestReportsOfOtherMachines:

    @staticmethod
    def _platforms(root):
        with open(_file(root, 'login'), encoding='utf-8') as handle:
            return json.load(handle)['platforms']

    # purlin: report_intake PROOF-50
    def test_a_report_is_recorded_as_the_machine_and_system_named(self,
                                                                  tmp_path):
        root = _project(tmp_path)
        code, out = _run(root, '--all', '--test')
        assert code == 0, out
        own = self._platforms(root)[HERE_OS]
        _named(root, 'out/core.xml', 'build-9', 'test_proof_1',
               'test_proof_2', 'test_proof_3')
        before = _evidence_bytes(root)
        for more, said in (
                (['--system', OTHER], 'Name the machine it ran on with '
                 '--machine.'),
                (['--machine', 'build-9'], 'out/core.xml: report not read. It '
                 'ran on another machine. Name the commit it ran on with '
                 '--on-commit.'),
                (['--system', 'beos'], '--system needs windows, macos or '
                 'linux'),
                (['--machine'], '--machine needs a value')):
            code, out = _intake(root, 'out/core.xml', more=more)
            assert code == (1 if len(more) == 2 and 'beos' not in more
                            else 2) and said in out, out
        code, out = _run(root, '--test', '--machine', 'build-9',
                         '--from-report', 'out/core.xml')
        assert code == 2 and '--machine goes after --from-report' in out, out
        assert _evidence_bytes(root) == before
        code, out = _intake(root, 'out/core.xml', more=[
            '--machine', 'build-9', '--system', OTHER,
            '--on-commit', 'HEAD'])
        assert code == 0 and 'it names the host' not in out, out
        held = self._platforms(root)
        assert held[HERE_OS] == own
        assert held[OTHER]['machine'] == 'build-9'
        assert {entry['from_report']['machine']
                for entry in held[OTHER]['proofs']} == {'build-9'}
        code, out = _intake(root, 'out/core.xml')
        assert code == 0 and (
            'out/core.xml: it names the host build-9. Its results are '
            'recorded as run on %s, %s. Name another with --machine and '
            '--system.' % (HERE, evidence_reader.os_word(HERE_OS))
        ) in out.splitlines(), out
        assert self._platforms(root)[HERE_OS]['machine'] == HERE

    # purlin: report_intake PROOF-51
    @pytest.mark.parametrize('second', [
        [], ['--machine', 'build-9', '--on-commit', 'HEAD'],
        ['--machine', 'build-9', '--on-commit', 'HEAD', '--system', OTHER]],
        ids=['one machine', 'two machines', 'two systems'])
    def test_reports_given_together_are_recorded_together(self, tmp_path,
                                                          second):
        given = [['--from-report', 'out/a.xml', '--from-report', 'out/b.xml']
                 + second]
        if not second:
            given.append(['--from-report', 'out/a.xml', 'out/b.xml'])
        for number, args in enumerate(given):
            root = _project(tmp_path / str(number))
            _named(root, 'out/a.xml', HERE, 'test_proof_1', 'test_proof_2')
            _named(root, 'out/b.xml', 'localhost', 'test_proof_3')
            code, out = _run(root, '--test', *args)
            assert code == 0, out
            held = self._platforms(root)
            passed = {system: {entry['id']: entry['from_report']['machine']
                               for entry in section['proofs']
                               if entry['result'] == 'pass'}
                      for system, section in held.items()}
            machine = 'build-9' if second else HERE
            both = {'PROOF-1': HERE, 'PROOF-2': HERE}
            if '--system' in second:
                assert passed == {HERE_OS: both,
                                  OTHER: {'PROOF-3': 'build-9'}}
            else:
                assert passed == {HERE_OS: dict(both, **{
                    'PROOF-3': machine})}
                assert held[HERE_OS]['machine'] == ', '.join(
                    sorted({HERE, machine}))


# purlin: report_intake PROOF-60
def test_an_older_report_never_replaces_a_newer_failure(tmp_path):
    root = _project(tmp_path)
    _pytest(root, 'out/core.xml', ['tests/test_login.py'])
    time.sleep(1.1)
    broken = dict(os.environ, BREAK='2')
    done = subprocess.run(
        [sys.executable, RUN_SCRIPT, '--project-root', str(root), '--test',
         '--feature', 'login'], capture_output=True, encoding='utf-8',
        env=broken, cwd=str(root))
    assert _results(root, 'login')['PROOF-2'] == 'fail', done.stdout
    before = _evidence_bytes(root)
    code, out = _intake(root, 'out/core.xml')
    assert code == 1, out
    said, = [line for line in out.splitlines() if 'not recorded' in line]
    assert re.match(r'login PROOF-2: feature not recorded\. The report passes '
                    r'it and was taken at \S+Z; it failed over the same files at '
                    r'\S+Z\. Run the tests again', said), said
    assert _intake(root, 'out/core.xml')[0] == 1
    assert _evidence_bytes(root) == before
    # A report with no time of its own is no newer than its file.
    path = str(root / 'out' / 'core.xml')
    written = os.stat(path).st_mtime
    _write(root, 'out/core.xml', re.sub(
        ' timestamp="[^"]*"', '', (root / 'out' / 'core.xml').read_text(
            encoding='utf-8')))
    _aged(path, written)
    code, out = _intake(root, 'out/core.xml')
    assert code == 1 and 'login PROOF-2: feature not recorded.' in out, out
    assert _evidence_bytes(root) == before
    assert _results(root, 'login')['PROOF-2'] == 'fail'
    time.sleep(1.1)
    _pytest(root, 'out/core.xml', ['tests/test_login.py'])
    code, out = _intake(root, 'out/core.xml')
    assert code == 0 and set(_results(root, 'login').values()) == {'pass'}, out


# purlin: evidence_writer PROOF-137
# purlin: evidence_writer PROOF-138
def test_reports_of_three_systems_recorded_at_once_all_stay(tmp_path):
    root = _project(tmp_path)
    _pytest(root, 'out/core.xml', ['tests/test_login.py'])
    going = [subprocess.Popen(
        [sys.executable, RUN_SCRIPT, '--test', '--from-report',
         'out/core.xml', '--machine', 'build-1', '--system', system,
         '--on-commit', 'HEAD', '--project-root', str(root)], cwd=str(root),
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8')
        for system in ('linux', 'macos', 'windows')]
    said = [one.communicate()[0] for one in going]
    assert [one.returncode for one in going] == [0, 0, 0], said
    with open(_file(root, 'login'), encoding='utf-8') as handle:
        assert sorted(json.load(handle)['platforms']) == [
            'linux', 'macos', 'windows'], said
