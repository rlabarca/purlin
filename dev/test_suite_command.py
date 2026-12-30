"""Proofs of what a section keeps of the command that took it: which edits
of the `tests` setting run a feature again under `--all`, and which carry
its results forward."""

import json
import os
import re
import subprocess
import sys

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
for _path in (DEV, os.path.join(os.path.dirname(DEV), 'scripts', 'mcp')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import suites  # noqa: E402
from purlin import evidence as purlin_evidence  # noqa: E402
from purlin import fingerprint as purlin_fingerprint  # noqa: E402
from run_project import _pytest_project, _run, _spec  # noqa: E402

HERE = purlin_evidence.host_os()
OTHER = 'windows' if HERE != 'windows' else 'linux'
SHA256 = re.compile('^[0-9a-f]{64}$')
CARRIED_BOTH = 'on 0 features and reused the results of 2.'


def _git(root, *args):
    done = subprocess.run(['git'] + list(args), cwd=str(root),
                          capture_output=True, encoding='utf-8')
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def _checkout(root):
    (root / '.gitignore').write_text(
        suites.ignored() + '__pycache__/\n.pytest_cache/\nstarted\nout/\n',
        encoding='utf-8')
    _git(root, '-c', 'init.defaultBranch=main', 'init', '-q', '.')
    for name, value in (('user.email', 'dev@example.com'),
                        ('user.name', 'Dev'), ('commit.gpgsign', 'false')):
        _git(root, 'config', name, value)
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', 'chore: start')
    return root


def _evidence_path(root, feature, source='local'):
    return root / '.purlin' / 'evidence' / source / ('%s.json' % feature)


def _section(root, feature):
    return json.loads(_evidence_path(root, feature).read_text(
        encoding='utf-8'))['platforms'][HERE]


def _settings(root, change, message='chore: the settings', **layout):
    """Commit the settings file with `change` made to its `tests` entries."""
    path = root / '.purlin' / 'config.json'
    config = json.loads(path.read_text(encoding='utf-8'))
    config['tests'] = change(config['tests'])
    path.write_text(json.dumps(config, **layout) + '\n', encoding='utf-8')
    _git(root, 'commit', '-q', '-am', message)


def _of_two(tmp_path, tests=None):
    """`login` and `export`, a passing test each, their evidence committed by
    `--all --test --commit`."""
    root = _pytest_project(tmp_path, body='')
    (root / 'tests' / 'test_feat.py').unlink()
    (root / 'src').mkdir()
    for name in ('login', 'export'):
        (root / 'src' / ('%s.py' % name)).write_text('VALUE = 1\n',
                                                     encoding='utf-8')
        (root / 'tests' / ('test_%s.py' % name)).write_text(
            '# purlin: %s PROOF-1\ndef test_%s():\n    assert True\n'
            % (name, name), encoding='utf-8')
        _spec(root, name, scope='src/%s.py' % name)
    if tests:
        path = root / '.purlin' / 'config.json'
        config = json.loads(path.read_text(encoding='utf-8'))
        path.write_text(json.dumps(dict(config, tests=tests)),
                        encoding='utf-8')
    _checkout(root)
    code, out = _run(root, '--all', '--test', '--commit')
    assert code == 0, out
    assert 'Tests: met' in out, out
    return root


def _started(out):
    return [line for line in out.splitlines() if line.startswith('Running ')]


# purlin: evidence PROOF-117
def test_a_section_holds_the_command_beside_its_fingerprint(tmp_path):
    root = _of_two(tmp_path)
    held = _section(root, 'login')
    assert SHA256.match(held['command']), held
    assert sorted(held['fingerprint']) == ['code', 'spec', 'tests', 'version']
    before = _evidence_path(root, 'login').read_bytes()
    code, out = _run(root, '--feature', 'login', '--test')
    assert code == 0 and _started(out), out
    assert _evidence_path(root, 'login').read_bytes() == before


# purlin: evidence PROOF-118
def test_a_command_that_selects_no_test_is_run_and_not_carried(tmp_path):
    root = _of_two(tmp_path)
    _settings(root, lambda tests: [dict(tests[0], run=tests[0]['run'].replace(
        '{files}', '-k nothing_matches {files}'))])
    code, out = _run(root, '--all', '--test', '--commit')
    assert code != 0, out
    assert len(_started(out)) == 1, out
    assert 'tests/test_login.py' in _started(out)[0], out
    assert 'tests/test_export.py' in _started(out)[0], out
    assert ' reused' not in out, out
    assert 'Tests: not met' in out, out
    assert '2 rules. 0 pass their tests.' in out, out


# purlin: evidence PROOF-119
def test_a_changed_suite_runs_its_own_features_alone(tmp_path):
    root = _of_two(tmp_path, tests=[
        suites.pytest_suite(files=('tests/test_login.py',), name='one'),
        suites.pytest_suite(files=('tests/test_export.py',), name='two')])
    _settings(root, lambda tests: [tests[0], dict(
        tests[1], report='.purlin/runtime/reports/other.xml')])
    code, out = _run(root, '--all', '--test')
    assert code == 0, out
    assert [line.split(':')[0] for line in _started(out)] == ['Running two'], \
        out
    assert 'on 1 feature and reused the results of 1.' in out, out


def _carries_both(root):
    code, out = _run(root, '--all', '--test', '--commit')
    assert code == 0, out
    assert _started(out) == [], out
    assert CARRIED_BOTH in out, out
    assert 'Tests: met' in out, out


# purlin: evidence PROOF-120
def test_keys_in_another_order_run_nothing_again(tmp_path):
    root = _of_two(tmp_path)
    _settings(root, lambda tests: [dict(reversed(list(tests[0].items())))],
              indent=4)
    _carries_both(root)


# purlin: evidence PROOF-121
def test_a_renamed_suite_runs_nothing_again(tmp_path):
    root = _of_two(tmp_path)
    _settings(root, lambda tests: [dict(tests[0], name='unit')])
    _carries_both(root)


# purlin: evidence PROOF-122
def test_a_suite_of_other_files_runs_nothing_again(tmp_path):
    root = _of_two(tmp_path)
    _settings(root, lambda tests: [suites.shell_suite()] + tests)
    _carries_both(root)


# purlin: evidence PROOF-123
def test_a_pattern_no_marked_file_matches_runs_nothing_again(tmp_path):
    root = _of_two(tmp_path)
    _settings(root, lambda tests: [dict(
        tests[0], files=['checks/*_test.py'] + tests[0]['files'])])
    _carries_both(root)


# purlin: evidence PROOF-124
def test_a_section_with_no_command_is_carried_as_before(tmp_path):
    root = _of_two(tmp_path)
    for name in ('login', 'export'):
        path = _evidence_path(root, name)
        data = json.loads(path.read_text(encoding='utf-8'))
        del data['platforms'][HERE]['command']
        path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n',
                        encoding='utf-8')
    _settings(root, lambda tests: [dict(tests[0], run=tests[0]['run']
                                        + ' -v')])
    _carries_both(root)


# purlin: evidence PROOF-125
def test_another_systems_result_of_another_command_is_not_carried(tmp_path):
    root = _of_two(tmp_path)
    data = json.loads(_evidence_path(root, 'login').read_text(
        encoding='utf-8'))
    section = dict(data['platforms'][HERE], command='c' * 64,
                   machine='other-box')
    path = _evidence_path(root, 'login', 'ci')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(data, source='ci', platforms={
        OTHER: section}), indent=2, sort_keys=True) + '\n', encoding='utf-8')
    (root / 'README.md').write_text('changed\n', encoding='utf-8')
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', 'docs: a readme')
    before = path.read_bytes()
    code, out = _run(root, '--all', '--test', '--commit')
    assert code == 0, out
    assert 'Carried the' not in out, out
    assert path.read_bytes() == before


# purlin: evidence PROOF-126
def test_a_slow_result_of_another_command_is_not_kept(tmp_path):
    root = _pytest_project(tmp_path, body=(
        '# purlin: feat PROOF-1\ndef test_ok():\n    assert True\n\n'
        '# purlin: feat PROOF-2\ndef test_slow():\n    assert True\n'))
    (root / 'src').mkdir()
    (root / 'src' / 'feat.py').write_text('VALUE = 1\n', encoding='utf-8')
    _spec(root, 'feat', rules=2, proofs=(('PROOF-1', 'RULE-1', ''),
                                         ('PROOF-2', 'RULE-2', ' @slow')))
    _checkout(root)

    def results():
        return {entry['id']: entry['result']
                for entry in _section(root, 'feat')['proofs']}
    code, out = _run(root, '--all', '--test')
    assert code == 0, out
    assert results() == {'PROOF-1': 'pass', 'PROOF-2': 'pass'}
    _run(root, '--feature', 'feat', '--test')
    assert results() == {'PROOF-1': 'pass', 'PROOF-2': 'pass'}
    _settings(root, lambda tests: [dict(tests[0], run=tests[0]['run']
                                        + ' -v')])
    code, out = _run(root, '--feature', 'feat', '--test')
    assert code == 0, out
    assert results() == {'PROOF-1': 'pass', 'PROOF-2': 'not run'}


# purlin: evidence PROOF-127
def test_a_section_from_reports_holds_the_command_it_kept(tmp_path):
    root = _pytest_project(tmp_path, body=''.join(
        '# purlin: feat PROOF-%d\ndef test_%d():\n    pass\n\n' % (n, n)
        for n in (1, 2, 3)))
    (root / 'src').mkdir()
    (root / 'src' / 'feat.py').write_text('VALUE = 1\n', encoding='utf-8')
    _spec(root, 'feat', rules=3, proofs=tuple(
        ('PROOF-%d' % n, 'RULE-%d' % n, '') for n in (1, 2, 3)))
    _checkout(root)
    (root / 'out').mkdir()
    for name, chosen in (('all', 'test_'), ('two', 'test_1 or test_2')):
        subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p',
                        'no:cacheprovider', 'tests/test_feat.py', '-k',
                        chosen, '--junitxml=out/%s.xml' % name],
                       cwd=str(root), capture_output=True, check=True)
    code, out = _run(root, '--feature', 'feat', '--test')
    assert code == 0, out
    taken = _section(root, 'feat')['command']
    code, out = _run(root, '--test', '--from-report', 'out/all.xml')
    assert code == 0, out
    assert 'command' not in _section(root, 'feat')
    code, out = _run(root, '--clean', '--test')
    assert code == 0, out
    code, out = _run(root, '--test', '--from-report', 'out/two.xml')
    assert code == 0, out
    assert _section(root, 'feat')['command'] == taken


@pytest.fixture
def settled(tmp_path):
    """A project whose `tests` setting a test rewrites, nothing run."""
    root = _pytest_project(tmp_path)
    _spec(root, 'feat')
    return _checkout(root)


def _hash_of(root, **changed):
    path = root / '.purlin' / 'config.json'
    config = json.loads(path.read_text(encoding='utf-8'))
    path.write_text(json.dumps(dict(config, tests=[dict(
        {'name': 'pytest', 'run': 'pytest {files}', 'report': 'r.xml',
         'format': 'junit', 'files': ['tests/test_*.py']}, **changed)])),
        encoding='utf-8')
    return purlin_fingerprint.command_hash(str(root), 'feat')


# purlin: evidence PROOF-128
@pytest.mark.parametrize('changed', [
    {'run': 'pytest -x {files}'}, {'cwd': 'tests'}, {'report': 's.xml'},
    {'format': 'exit'}], ids=lambda changed: list(changed)[0])
def test_each_field_that_says_how_a_test_runs_changes_the_command(settled,
                                                                  changed):
    assert _hash_of(settled, **changed) != _hash_of(settled)


# purlin: evidence PROOF-129
def test_spaces_count_only_in_a_command_that_quotes(settled):
    assert _hash_of(settled, run=' pytest   {files} ') == _hash_of(settled)
    assert _hash_of(settled, run='pytest -k "a  b" {files}') != _hash_of(
        settled, run='pytest -k "a b" {files}')
