"""Tests for `--from-report`: evidence recorded from reports a build wrote.

Every report here is real. pytest runs in the temporary projects and writes
the JUnit XML each test hands to `--from-report`; the TRX, the Vitest JUnit
and the `go test -json` stream are the ones captured under
`dev/fixtures/reports/`, each beside the test source it was written for.
"""

import calendar
import hashlib
import json
import os
import platform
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


def _checkout(root, when=None):
    _git(root, '-c', 'init.defaultBranch=main', 'init', '-q', '.')
    _git(root, 'config', 'user.email', 'dev@example.com')
    _git(root, 'config', 'user.name', 'Dev')
    _git(root, 'config', 'commit.gpgsign', 'false')
    _commit(root, 'the project', when)


def _commit(root, message, when=None):
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', message, when=when)


# The second before the captured reports of `dev/fixtures/reports/` were
# taken: a checkout holding one is committed then.
BEFORE_THE_CAPTURES = 1790579361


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
    def test_a_kept_proof_reads_out_of_date_once_its_code_changes(
            self, tmp_path):
        from purlin import payload as payload_module
        root, taken = _recorded(tmp_path)
        _write(root, 'src/login.py', 'VALUE = 2\n')
        _commit(root, 'feat: login answers 2')
        code, out = self._two_of_three(root)
        assert code == 1, out
        assert _results(root, 'login') == {
            'PROOF-1': 'pass', 'PROOF-2': 'fail', 'PROOF-3': 'pass'}
        assert _entry(root, 'login', 'PROOF-3')['carried']['commit'] == taken
        data = payload_module.build_payload(str(root))
        (login,) = [feature for feature in data['features']
                    if feature['name'] == 'login']
        cells = {rule['id']: rule['cells']['passed'] for rule in login['rules']}
        assert (cells['RULE-1']['word'], cells['RULE-2']['word']) == (
            'passed', 'failed'), cells
        assert cells['RULE-3']['word'] == 'out of date', cells
        assert cells['RULE-3']['reasons'] == [
            'code changed since %s' % taken[:7]], cells

    # purlin: report_intake PROOF-8
    def test_the_kept_line_and_a_feature_left_alone(self, tmp_path):
        root, commit = _recorded(tmp_path, (('login', 3), ('signup', 2)))
        before = _bytes(_file(root, 'signup'))
        _code, out = self._two_of_three(root)
        assert 'login: 2 proofs updated, 1 kept from %s.' % commit[:7] \
            in out.splitlines(), out
        assert _bytes(_file(root, 'signup')) == before

    # purlin: report_intake PROOF-9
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
        code, out = _intake(read, 'out/core.xml')
        assert code == 0, out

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
                'does not take these results. Commit them and run this '
                'again.') in out.splitlines(), out
        assert _section(root, 'login')['dirty'] is True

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
        import re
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
        assert ('out/jest.xml: 0 of 6 cases tie to a marked test. Check its '
                "test tool's report settings in "
                'references/supported_frameworks.md.') in out.splitlines(), out
        assert not os.path.exists(_file(root, 'login'))
        assert code == 0, out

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
        assert code == 0, out

    # purlin: report_intake PROOF-19
    def test_a_path_from_the_top_ties_in_its_own_child(self, tmp_path):
        root = _two_children(tmp_path)
        _pytest(root, 'out/all.xml', ['alpha/tests/test_api.py',
                                      'beta/tests/test_api.py'],
                extra=['-o', 'junit_family=xunit1', '--import-mode=importlib'],
                BREAK='1')
        text = _bytes(str(root / 'out' / 'all.xml'))
        assert b'file="alpha/tests/test_api.py"' in text
        assert b'file="beta/tests/test_api.py"' in text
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

def _copying(tmp_path, tool, report, fmt, files, spec, folder):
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
    _checkout(root, BEFORE_THE_CAPTURES)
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
# the spec, the second it was taken in and the second its file was written.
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
    name of its report, last modified a second after it was taken."""
    report, fmt, files, spec, taken = CAPTURES[tool]
    root = tmp_path / tool
    if root.exists():
        shutil.rmtree(str(root))
    root = _copying(tmp_path, tool, report, fmt, files, spec, tool)
    _git(root, 'commit', '-q', '--amend', '--no-edit', when=when)
    _aged(str(root / report), taken + 1)
    return root, report, spec[0]


class TestAReportOlderThanTheCode:

    # purlin: report_intake PROOF-25
    def test_a_report_taken_before_the_code_was_committed(self, tmp_path):
        root = _project(tmp_path)
        report = _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        assert b'timestamp="' in _bytes(report)
        _write(root, 'src/login.py', 'VALUE = broken\n')
        _write(root, 'tests/test_login.py',
               _tests('login', 3) + '\n\nassert False\n')
        when = int(time.time()) + 60
        _git(root, 'add', 'src', 'tests')
        _git(root, 'commit', '-q', '-m', 'break it', when=when)
        code, out = _intake(root, 'out/core.xml', more=['--commit'])
        (line,) = [line for line in out.splitlines()
                   if 'not recorded' in line]
        taken = line.split('It was taken at ')[1].split(',')[0]
        assert 0 <= when - 60 - calendar.timegm(time.strptime(
            taken, '%Y-%m-%dT%H:%M:%SZ')) < 60, line
        assert line == (
            'out/core.xml: not recorded. It was taken at %s, before commit '
            '%s of %s. %s' % (taken, _head(root)[:7], _stamp(when), DO_AGAIN))
        assert code == 1, out
        assert _evidence_bytes(root) == {}

    # purlin: report_intake PROOF-26
    def test_several_such_reports_are_one_line(self, tmp_path):
        root = _project(tmp_path, (('login', 3), ('signup', 2)))
        _pytest(root, 'out/login.xml', ['tests/test_login.py'])
        _pytest(root, 'out/signup.xml', ['tests/test_signup.py'])
        when = int(time.time()) + 60
        _write(root, 'src/login.py', 'VALUE = 2\n')
        _git(root, 'add', 'src')
        _git(root, 'commit', '-q', '-m', 'change it', when=when)
        code, out = _intake(root, 'out')
        assert [line for line in out.splitlines()
                if 'not recorded' in line] == [
            'out/login.xml and 1 more: not recorded. They were taken before '
            'commit %s of %s. %s' % (_head(root)[:7], _stamp(when), DO_AGAIN)]
        assert code == 1, out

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
            root, report, _name = _captured(tmp_path, tool, found[4] + 60)
            _code, out = _intake(root, report)
            assert '%s: not recorded. It was taken at %s, before' % (
                report, _stamp(found[4])) in out, out
            assert _evidence_bytes(root) == {}, tool
            root, report, name = _captured(tmp_path, tool, found[4])
            _code, out = _intake(root, report)
            assert 'not recorded' not in out, out
            assert _entry(root, name, 'PROOF-1')['result'] == 'pass', out

    @pytest.mark.parametrize('timestamp', [None, '0001-01-01T00:00:00Z'])
    # purlin: report_intake PROOF-29
    def test_a_report_with_no_time_has_its_file_s(self, tmp_path, timestamp):
        root = _project(tmp_path)
        report = _by_hand(root, 'out/core.xml', 'test_proof_1',
                          timestamp=timestamp)
        made = int(_git(root, 'log', '-1', '--format=%ct'))
        _aged(report, made - 60)
        code, out = _intake(root, 'out/core.xml')
        assert ('out/core.xml: not recorded. It was taken at %s, before'
                % _stamp(made - 60)) in out, out
        assert code == 1, out
        _aged(report, made)
        code, out = _intake(root, 'out/core.xml')
        assert code == 0, out
        assert _entry(root, 'login', 'PROOF-1')['result'] == 'pass'

    # purlin: report_intake PROOF-30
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

    # purlin: report_intake PROOF-31
    def test_a_later_checkout_of_the_same_commit_refuses_nothing(self,
                                                                 tmp_path):
        root = _project(tmp_path)
        _pytest(root, 'out/core.xml', ['tests/test_login.py'])
        later = int(time.time()) + 3600
        for folder in ('src', 'tests', 'specs/a'):
            for name in os.listdir(str(root / folder)):
                if os.path.isfile(str(root / folder / name)):
                    _aged(str(root / folder / name), later)
        code, out = _intake(root, 'out/core.xml')
        assert code == 0, out
        assert set(_results(root, 'login').values()) == {'pass'}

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
