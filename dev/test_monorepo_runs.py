"""Tests for runs in a repository of nested projects.

`references/projects.md` is the behaviour: a suite's `cwd` and `{project}`,
`--project` and `--all-projects` for the run and for the update, the name
before each commit subject in a child, and a root anchor proven part by
part. Each test builds the repository of `dev/monorepo_project.py`: the
root, `components/a`, `components/b` and `components/b/sub`. The proofs
are in `specs/run/run_script.md`, `specs/run/evidence_writer.md`,
`specs/mcp/evidence.md`, `specs/init/update.md` and
`specs/mcp/config_engine.md`.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
for _path in (DEV, os.path.join(ROOT, 'scripts', 'mcp'),
              os.path.join(ROOT, 'scripts', 'init')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import monorepo_project  # noqa: E402
import suites  # noqa: E402
from monorepo_project import Monorepo, git  # noqa: E402
from purlin import PURLIN_VERSION  # noqa: E402
from purlin import evidence as evidence_module  # noqa: E402
from purlin import fingerprint  # noqa: E402
from purlin import frameworks  # noqa: E402
from purlin import markers  # noqa: E402

UPDATE_SCRIPT = os.path.join(ROOT, 'scripts', 'init', 'update.py')
HOST = evidence_module.host_os()
CHANGED = 'def one():\n    return 1\n\n\ndef two():\n    return 2\n# %s\n'
FAILING = 'def one():\n    return 1\n\n\ndef two():\n    return 3\n'


# ---------------------------------------------------------------------------
# The repositories
# ---------------------------------------------------------------------------

def _at(folder):
    """A `Monorepo` over a repository already on the disk."""
    made = Monorepo.__new__(Monorepo)
    made.top = folder
    made._made = False
    return made


def _copy(base, tmp_path):
    folder = str(tmp_path / 'repo')
    shutil.copytree(base.top, folder, symlinks=True)
    return _at(folder)


@pytest.fixture
def repo(tmp_path):
    made = Monorepo(str(tmp_path / 'repo'))
    yield made
    made.close()


@pytest.fixture(scope='module')
def fanned(tmp_path_factory):
    """`(repo, done)`: every project run and committed with
    `--all --test --commit --all-projects` from the root."""
    made = Monorepo(str(tmp_path_factory.mktemp('fanned') / 'repo'))
    done = made.run('', '--all', '--test', '--commit', '--all-projects')
    assert done.returncode == 0, done.stdout + done.stderr
    return made, done


@pytest.fixture(scope='module')
def failing(tmp_path_factory):
    """`(repo, done)`: as `fanned`, with `beta`'s PROOF-2 failing."""
    made = Monorepo(str(tmp_path_factory.mktemp('failing') / 'repo'))
    made.write('components/b', 'src/beta.py', FAILING)
    made.commit('feat: beta answers 3')
    done = made.run('', '--all', '--test', '--commit', '--all-projects')
    return made, done


@pytest.fixture
def ran(fanned, tmp_path):
    """A copy of `fanned`'s repository, to change."""
    return _copy(fanned[0], tmp_path)


def _section(repo, rel, feature, source='local'):
    path = repo.path(rel, '.purlin/evidence/%s/%s.json' % (source, feature))
    with open(path, encoding='utf-8') as handle:
        return json.load(handle)['platforms'][HOST]


def _cell(repo, rel, feature, rule='RULE-1'):
    for found in repo.payload(rel)['features']:
        if found['name'] == feature:
            for each in found['rules']:
                if each['id'] == rule:
                    return each['cells']['passed']
    raise KeyError(feature)


def _subjects(repo, count):
    return git(repo.top, 'log', '--format=%s', '-%d' % count).splitlines()


def _config(repo, rel):
    with open(repo.path(rel, '.purlin/config.json'), encoding='utf-8') as f:
        return json.load(f)


def _set_tests(repo, rel, entries):
    config = _config(repo, rel)
    config['tests'] = entries
    repo.write(rel, '.purlin/config.json', json.dumps(config, indent=2))


def _hex(value):
    return bool(re.match(r'^[0-9a-f]{64}$', value or ''))


# ---------------------------------------------------------------------------
# A suite's cwd and {project}
# ---------------------------------------------------------------------------

def _workspace(repo, run=None, cwd='.'):
    """The top holds `pytest.ini`; `components/a`'s suite runs `run` from
    `cwd`."""
    repo.write('', 'pytest.ini', '[pytest]\n')
    entry = suites.pytest_suite()
    entry['report'] = '.purlin/runtime/reports/pytest.xml'
    if run is not None:
        entry['run'] = run
    if cwd is not None:
        entry['cwd'] = cwd
    _set_tests(repo, 'components/a', [entry])
    repo.commit('chore: a workspace')
    return entry


# purlin: run_script PROOF-371
def test_a_suite_runs_from_its_cwd_with_paths_from_there(repo):
    _workspace(repo)
    done = repo.run('components/a', '--all', '--test')
    assert done.returncode == 0, done.stdout + done.stderr
    line = [text for text in done.stdout.splitlines()
            if text.startswith('Running pytest:')][0]
    words = line.split()
    assert 'components/a/tests/test_alpha.py' in words, line
    assert [word for word in words if word.endswith('test_alpha.py')] == [
        'components/a/tests/test_alpha.py'], line
    assert '--junitxml=components/a/.purlin/runtime/reports/pytest.xml' in line
    assert 'components/a/components/a/' not in done.stdout, done.stdout
    results = {entry['id']: entry['result']
               for entry in _section(repo, 'components/a', 'alpha')['proofs']}
    assert results == {'PROOF-1': 'pass', 'PROOF-2': 'pass'}


# purlin: run_script PROOF-372
def test_a_command_that_needs_the_top_runs_only_with_its_cwd(repo):
    run = 'test -f pytest.ini && ' + suites.pytest_suite()['run']
    _workspace(repo, run=run, cwd=None)
    done = repo.run('components/a', '--all', '--test')
    assert done.returncode == 1
    results = {entry['id']: entry['result']
               for entry in _section(repo, 'components/a', 'alpha')['proofs']}
    assert 'pass' not in results.values()
    entry = _config(repo, 'components/a')['tests'][0]
    entry['cwd'] = '.'
    _set_tests(repo, 'components/a', [entry])
    repo.commit('chore: run it from the top')
    done = repo.run('components/a', '--all', '--test')
    assert done.returncode == 0, done.stdout + done.stderr
    results = {entry['id']: entry['result']
               for entry in _section(repo, 'components/a', 'alpha')['proofs']}
    assert results == {'PROOF-1': 'pass', 'PROOF-2': 'pass'}


# purlin: run_script PROOF-373
def test_the_project_placeholder_is_filled_from_the_top(repo):
    run = 'pwd > {project}/where.txt && ' + suites.pytest_suite()['run']
    _workspace(repo, run=run)
    done = repo.run('components/a', '--all', '--test')
    assert done.returncode == 0, done.stdout + done.stderr
    with open(repo.path('components/a', 'where.txt'), encoding='utf-8') as f:
        where = f.read().strip()
    assert os.path.realpath(where) == os.path.realpath(repo.top)
    results = {entry['id']: entry['result']
               for entry in _section(repo, 'components/a', 'alpha')['proofs']}
    assert results == {'PROOF-1': 'pass', 'PROOF-2': 'pass'}


# purlin: run_script PROOF-374
def test_the_project_placeholder_at_the_top_is_a_dot(repo):
    entry = suites.pytest_suite()
    entry['run'] = 'run --filter ./{project} {files}'
    _set_tests(repo, '', [entry])
    found, problems = markers.read_suites(repo.top)
    assert problems == []
    assert found[0].run == 'run --filter ./. {files}'
    _set_tests(repo, 'components/b/sub', [entry])
    found, _problems = markers.read_suites(repo.path('components/b/sub'))
    assert found[0].run == 'run --filter ./components/b/sub {files}'


# purlin: run_script PROOF-375
def test_a_cwd_that_is_no_folder_leaves_its_suite_out(repo):
    entry = suites.pytest_suite()
    entry['cwd'] = 'nowhere'
    _set_tests(repo, 'components/a', [entry])
    repo.commit('chore: a cwd that is nowhere')
    done = repo.run('components/a', '--all', '--test')
    assert ('purlin: the pytest suite names the cwd "nowhere", which is no '
            'folder of this git checkout. Fix the tests setting in '
            '.purlin/config.json, then run purlin:test.') in done.stdout
    for value in ('../..', repo.top, '/'):
        entry['cwd'] = value
        found, problems = markers.read_suites(
            repo.path('components/a'), {'tests': [entry]})
        assert found == []
        assert problems == [markers.BAD_CWD % ('pytest', value)]


# purlin: run_script PROOF-376
def test_the_first_run_suggests_a_cwd_under_a_workspace(repo):
    child = repo.path('components/a')
    assert [entry.get('cwd') for entry in frameworks.suggest(child)] == [None]
    cases = [('pyproject.toml', '[tool.pytest.ini_options]\n'),
             ('pytest.ini', '[pytest]\n'),
             ('settings.gradle', 'include ":a"\n'),
             ('package.json', '{"workspaces": ["components/*"]}\n'),
             ('Cargo.toml', '[workspace]\nmembers = []\n'),
             ('app.sln', '\n')]
    for name, text in cases:
        repo.write('', name, text)
        suggested = frameworks.suggest(child)
        assert suggested and all(entry.get('cwd') == '.'
                                 for entry in suggested), name
        assert all(entry.get('cwd') is None
                   for entry in frameworks.suggest(repo.top)), name
        repo.remove('', name)
    repo.write('', 'package.json', '{"name": "top"}\n')
    assert all(entry.get('cwd') is None
               for entry in frameworks.suggest(child))


# ---------------------------------------------------------------------------
# --project and --all-projects
# ---------------------------------------------------------------------------

def _evidence_files(repo):
    found = []
    for rel in monorepo_project.PROJECTS:
        folder = repo.path(rel, '.purlin/evidence/local')
        if os.path.isdir(folder):
            found += ['%s:%s' % (rel, name) for name in sorted(
                os.listdir(folder))]
    return found


# purlin: run_script PROOF-377
def test_project_runs_the_one_named(repo):
    done = repo.run('', '--test', '--project', 'components/a')
    assert done.returncode == 0, done.stdout + done.stderr
    assert _evidence_files(repo) == ['components/a:alpha.json']
    shutil.rmtree(repo.path('components/a', '.purlin/evidence'))
    done = repo.run('', '--test', '--project', 'a')
    assert done.returncode == 0, done.stdout + done.stderr
    assert _evidence_files(repo) == ['components/a:alpha.json']


# purlin: run_script PROOF-378
def test_project_naming_nothing_is_refused(repo):
    done = repo.run('', '--test', '--project', 'nope')
    assert done.returncode == 2
    assert ('nope: no project below this one has that name or path. Run '
            'purlin:status to see the projects.') in done.stderr
    assert _evidence_files(repo) == []


# purlin: run_script PROOF-391
def test_a_feature_of_a_project_below_runs_there(repo):
    for feature in ('alpha', 'a:alpha'):
        done = repo.run('', '--test', '--feature', feature)
        assert done.returncode == 0, done.stdout + done.stderr
        assert 'alpha is in the project components/a.' in \
            done.stdout.splitlines(), done.stdout
        assert _evidence_files(repo) == ['components/a:alpha.json']
        shutil.rmtree(repo.path('components/a', '.purlin/evidence'))


# purlin: run_script PROOF-392
def test_a_feature_two_projects_below_hold_is_refused(repo):
    repo.write('components/b/sub', 'specs/core/alpha.md',
               monorepo_project.spec('alpha', 'src/**'))
    repo.commit('feat: sub holds alpha too')
    done = repo.run('', '--test', '--feature', 'alpha')
    assert done.returncode == 2, done.stdout + done.stderr
    assert 'components/a and components/b/sub' in done.stderr
    assert 'a:alpha or sub:alpha' in done.stderr
    assert _evidence_files(repo) == []


# purlin: run_script PROOF-393
def test_features_of_two_projects_are_refused(repo):
    done = repo.run('', '--test', '--feature', 'alpha', '--feature', 'beta')
    assert done.returncode == 2, done.stdout + done.stderr
    assert ('purlin: the features named are in the projects components/a '
            'and components/b. Run the features of each project on their '
            'own.') in done.stderr.splitlines()
    assert _evidence_files(repo) == []


# purlin: run_script PROOF-394
def test_a_feature_of_no_project_below_is_refused(repo):
    done = repo.run('', '--test', '--feature', 'nope:alpha')
    assert done.returncode == 2
    assert ('nope: no project below this one has that name or path. Run '
            'purlin:status to see the projects.') in done.stderr
    assert _evidence_files(repo) == []


# purlin: run_script PROOF-379
def test_all_projects_records_evidence_in_each_project(fanned):
    repo, _done = fanned
    assert _evidence_files(repo) == [
        ':integration.json', ':security.json', 'components/a:alpha.json',
        'components/b:beta.json', 'components/b/sub:gamma.json']
    subjects = _subjects(repo, 5)
    assert [subject.split(': ')[0] for subject in subjects[:4]] == [
        'purlin', 'b', 'a', 'sub']
    assert subjects[0].startswith('purlin: evidence at ')
    assert subjects[-1] == 'chore: the repository of projects'


# purlin: run_script PROOF-380
def test_all_projects_exits_on_the_worst_run(failing):
    repo, done = failing
    assert done.returncode == 1
    assert _evidence_files(repo) == [
        ':integration.json', ':security.json', 'components/a:alpha.json',
        'components/b:beta.json', 'components/b/sub:gamma.json']


# purlin: run_script PROOF-381
def test_all_projects_prints_one_line_per_project(fanned):
    repo, done = fanned
    lines = done.stdout.splitlines()
    assert lines[:3] == ['sub: met, 1 feature run, 0 reused',
                         'a: met, 1 feature run, 0 reused',
                         'b: met, 1 feature run, 0 reused']
    assert 'Purlin status: a,' not in done.stdout
    assert done.stdout.rstrip().splitlines()[-1].startswith('Every rule')
    with open(repo.path('components/a', '.purlin/runtime/run.log'),
              encoding='utf-8') as handle:
        assert 'Purlin status: a,' in handle.read()


# purlin: run_script PROOF-382
def test_all_projects_shows_a_project_not_met_whole(failing):
    _repo, done = failing
    text = done.stdout
    assert 'b: not met, 1 feature run, 0 reused' in text.splitlines()
    assert 'Purlin status: b,' in text
    lines = text.splitlines()
    assert '--- pytest output (last 60 lines) ---' in lines, text
    assert '--- end of pytest output ---' in lines, text
    opened = lines.index('--- pytest output (last 60 lines) ---')
    closed = lines.index('--- end of pytest output ---')
    block = lines[opened:closed + 1]
    assert 'FAILED tests/test_beta.py::test_two - AssertionError: assert 3 == 2' \
        in block, text
    assert '1 failed, 1 passed' in '\n'.join(block), text
    # b's output opens on the line naming it, then its own first line, the
    # suite it ran.
    after = lines[lines.index('b: not met, 1 feature run, 0 reused') + 1:]
    opening = [line for line in after if line.strip()]
    assert opening[0] == 'b:', text
    first = opening[1]
    assert first.startswith('Running pytest:'), text
    assert 'tests/test_beta.py' in first, text
    # Line for line, b's output is the one its run.log ends on, from that
    # first line to its last, each command carrying `--project b`.
    with open(_repo.path('components/b', '.purlin/runtime/run.log'),
              encoding='utf-8') as handle:
        logged = handle.read().rstrip('\n').split('\n')
    logged = logged[len(logged) - logged[::-1].index(first.replace(
        ' --project b', '')) - 1:]
    assert logged[-1].strip(), logged
    at = lines.index(first)
    printed = lines[at:at + len(logged)]
    assert [line.replace(' --project b', '') for line in printed] == logged, text
    assert 'Tests: not met' in printed, text
    assert text.index('b: not met, 1 feature run, 0 reused') \
        < text.index('--- pytest output (last 60 lines) ---') \
        < text.index('FAILED tests/test_beta.py::test_two') \
        < text.index('--- end of pytest output ---') \
        < text.index('beta RULE-2: rule to fix.') \
        < text.index('Purlin status: b,') \
        < text.rindex('Purlin status: ')
    assert 'Purlin status: a,' not in text


# purlin: run_script PROOF-389
def test_all_projects_names_a_childs_commands_with_its_project(failing):
    repo, done = failing
    lines = done.stdout.splitlines()
    assert ('beta RULE-2: rule to fix. tests/test_beta.py::test_two fails. '
            'Run purlin:build beta --project b.') in lines, done.stdout
    assert '  1 rule to fix: purlin:build --project b' in lines, done.stdout
    assert not [line for line in lines
                if line.endswith(('Run purlin:build beta.',
                                  ': purlin:build'))], done.stdout
    with open(repo.path('components/b', '.purlin/runtime/run.log'),
              encoding='utf-8') as handle:
        assert 'Run purlin:build beta.' in handle.read()


# purlin: run_script PROOF-395
def test_all_projects_names_the_project_a_test_command_is_for(repo):
    _set_tests(repo, 'components/b', [])
    repo.commit('chore: b sets no test command')
    done = repo.run('', '--all', '--test', '--commit', '--all-projects')
    lines = done.stdout.splitlines()
    at = lines.index('b: met, 1 feature run, 0 reused')
    assert lines[at + 1].startswith('b: Test command for pytest: '), lines
    assert done.stdout.count('Test command for ') == 1, done.stdout


def _failing_beta(repo):
    repo.write('components/b', 'src/beta.py', FAILING)
    repo.commit('feat: beta answers 3')


def _named_with(lines, name):
    """The lines naming a command, and those among them with a command
    that names no project: `(lines, those)`. One at least ends
    ` --project <name>`."""
    named = [line for line in lines if 'purlin:' in line]
    assert any(' --project %s' % name in line for line in named), named
    return named, [line for line in named if line.count('purlin:')
                   != line.count(' --project ')]


# purlin: run_script PROOF-396
def test_project_names_each_command_with_the_project(repo):
    _failing_beta(repo)
    done = repo.run('', '--test', '--all', '--project', 'components/b')
    assert done.returncode == 1, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    assert '  1 rule to fix: purlin:build --project b' in lines, done.stdout
    assert ('beta RULE-2: rule to fix. tests/test_beta.py::test_two fails. '
            'Run purlin:build beta --project b.') in lines, done.stdout
    named, bare = _named_with(lines, 'b')
    assert named and bare == [], done.stdout
    # The lines pytest printed are its own.
    opened = lines.index('--- pytest output (last 60 lines) ---')
    closed = lines.index('--- end of pytest output ---')
    assert not [line for line in lines[opened:closed]
                if '--project b' in line]


# purlin: run_script PROOF-397
def test_a_feature_run_below_names_each_command_with_its_project(repo):
    _failing_beta(repo)
    done = repo.run('', '--test', '--feature', 'beta')
    assert done.returncode == 1, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    assert lines[0] == 'beta is in the project components/b.', done.stdout
    assert '  1 rule to fix: purlin:build --project b' in lines, done.stdout
    named, bare = _named_with(lines, 'b')
    assert named and bare == [], done.stdout


# ---------------------------------------------------------------------------
# A root anchor, part by part
# ---------------------------------------------------------------------------

# purlin: run_script PROOF-383
def test_a_child_commit_stales_its_part_and_its_run_restores_it(ran):
    ran.write('components/a', 'src/alpha.py', CHANGED % 'a')
    ran.commit('feat: a')
    cell = _cell(ran, '', 'security')
    assert (cell['word'], cell['reasons']) == ('out of date',
                                               ['out of date in a'])
    done = ran.run('components/a', '--all', '--test', '--commit')
    assert done.returncode == 0, done.stdout + done.stderr
    assert ('Ran the tests of security, an anchor of the root, over '
            'components/a: passed.') in done.stdout
    assert _cell(ran, '', 'security')['word'] == 'passed'
    now = ran.fingerprint('', 'security')
    assert _section(ran, '', 'security')['fingerprint']['parts'][
        'components/a'] == now['parts']['components/a']
    held = git(ran.top, 'show', '--name-only', '--format=', 'HEAD').split()
    assert '.purlin/evidence/local/security.json' in held
    assert _subjects(ran, 1)[0].startswith('a: purlin: evidence at ')


# purlin: run_script PROOF-384
def test_the_root_suite_is_given_the_part(ran):
    test = monorepo_project.ANCHOR_TEST + (
        '\n\n# purlin: security PROOF-1\n'
        'def test_the_parts_are_kept():\n'
        '    with open(".purlin/runtime/parts.txt", "w") as handle:\n'
        '        handle.write(os.environ.get("PURLIN_PARTS", "none"))\n')
    ran.write('', 'tests/test_security.py', test)
    ran.commit('test: keep the parts')
    done = ran.run('', '--all', '--test', '--commit')
    assert done.returncode == 0, done.stdout + done.stderr
    ran.write('components/a', 'src/alpha.py', CHANGED % 'a')
    ran.commit('feat: a')
    done = ran.run('components/a', '--all', '--test', '--commit')
    assert done.returncode == 0, done.stdout + done.stderr
    with open(ran.path('', '.purlin/runtime/parts.txt'),
              encoding='utf-8') as handle:
        assert handle.read() == 'components/a'


# purlin: run_script PROOF-385
def test_a_failing_inherited_anchor_is_named_and_left(ran):
    path = ran.path('', '.purlin/evidence/local/security.json')
    with open(path, encoding='utf-8') as handle:
        data = json.load(handle)
    for entry in data['platforms'][HOST]['proofs']:
        entry['result'] = 'fail'
    data['platforms'][HOST]['rules'] = {'RULE-1': 'failed'}
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(data, handle)
    ran.write('components/a', 'src/alpha.py', CHANGED % 'a')
    ran.commit('feat: a, and a failing anchor')
    with open(path, 'rb') as handle:
        before = handle.read()
    done = ran.run('components/a', '--all', '--test')
    assert done.returncode == 0, done.stdout + done.stderr
    assert ('security, an anchor of the root, is out of date beyond this '
            'project. Run purlin:test --all in the root.') in done.stdout
    with open(path, 'rb') as handle:
        assert handle.read() == before


SCRIPTS_TEST = (
    'import os\n\nimport pytest\n\n\n'
    '# purlin: security PROOF-1\n'
    'def test_no_script_forces():\n'
    '    found = [os.path.join(folder, name) for folder, _dirs, names\n'
    '             in os.walk(os.environ.get("PURLIN_PARTS", "."))\n'
    '             for name in names if name.endswith(".sh")]\n'
    '    if not found:\n'
    '        pytest.skip("nothing to check: no script")\n'
    '    for path in found:\n'
    '        with open(path) as handle:\n'
    '            assert "--force" not in handle.read()\n')


# purlin: run_script PROOF-435
# purlin: run_script PROOF-436
def test_a_childs_run_keeps_the_roots_own_result(ran):
    ran.write('', 'tests/test_security.py', SCRIPTS_TEST)
    ran.write('', 'deploy.sh', 'echo ship\n')
    ran.commit('test: scan the scripts')
    done = ran.run('', '--all', '--test', '--commit')
    assert done.returncode == 0, done.stdout + done.stderr
    first = _section(ran, '', 'security')

    def change(path, text):
        ran.write('components/a', path, text)
        ran.commit('feat: %s' % path)
        out = ran.run('components/a', '--all', '--test', '--commit').stdout
        assert 'out of date beyond this project' not in out, out
        assert 'Ran the tests of security' in out, out
        return (_cell(ran, '', 'security')['word'],
                [(entry['result'], entry.get('part'))
                 for entry in _section(ran, '', 'security')['proofs']])
    # A child with no script: the test finds nothing to check over it.
    assert change('src/alpha.py', CHANGED % 'a') == (
        'passed', [('pass', None)])
    entry, = _section(ran, '', 'security')['proofs']
    assert entry['carried']['commit'] == first['commit']
    # A violation, a change beside it, and its repair.
    failed = ('failed', [('pass', None), ('fail', 'components/a')])
    assert change('go.sh', 'push --force\n') == failed
    assert change('src/alpha.py', CHANGED % 'b') == failed
    # Over changes not committed the root's section stays as it was.
    before = _section(ran, '', 'security')
    ran.write('components/a', 'go.sh', 'push\n')
    out = ran.run('components/a', '--all', '--test').stdout
    assert 'over components/a: passed.' in out, out
    assert _section(ran, '', 'security') == before
    assert change('go.sh', 'push now\n') == ('passed', [('pass', None)])


# purlin: run_script PROOF-386
def test_all_projects_leaves_the_parts_to_the_root(ran):
    ran.write('components/a', 'src/alpha.py', CHANGED % 'a')
    ran.commit('feat: a')
    done = ran.run('', '--all', '--test', '--commit', '--all-projects')
    assert done.returncode == 0, done.stdout + done.stderr
    with open(ran.path('components/a', '.purlin/runtime/run.log'),
              encoding='utf-8') as handle:
        assert 'Ran the tests of security' not in handle.read()
    assert _cell(ran, '', 'security')['word'] == 'passed'


# purlin: run_script PROOF-387
def test_a_sibling_change_is_not_a_childs(ran):
    ran.write('components/b', 'src/beta.py', CHANGED % 'b')
    ran.commit('feat: b')
    done = ran.run('components/a', '--test')
    assert 'Nothing to run' in done.stdout
    ran.write('components/b', 'src/beta.py', CHANGED % 'b again')
    done = ran.run('components/a', '--feature', 'alpha', '--test')
    assert done.returncode == 0, done.stdout + done.stderr
    assert _section(ran, 'components/a', 'alpha')['dirty'] is False
    ran.write('components/a', 'src/alpha.py', CHANGED % 'a')
    done = ran.run('', '--feature', 'integration', '--test')
    assert done.returncode == 0, done.stdout + done.stderr
    assert _section(ran, '', 'integration')['dirty'] is True


# purlin: run_script PROOF-388
def test_a_commit_in_one_child_stales_that_part_alone(ran):
    stored = _section(ran, '', 'security')['fingerprint']['parts']
    ran.write('components/b', 'src/beta.py', CHANGED % 'b')
    ran.commit('feat: b')
    now = ran.fingerprint('', 'security')['parts']
    assert [folder for folder in sorted(now)
            if now[folder] != stored[folder]] == ['components/b']
    assert _cell(ran, '', 'security')['reasons'] == ['out of date in b']
    ran.write('components/b/sub', 'src/gamma.py', CHANGED % 'sub')
    ran.commit('feat: sub')
    assert _cell(ran, '', 'security')['reasons'] == ['out of date in b']


# ---------------------------------------------------------------------------
# The evidence a run writes
# ---------------------------------------------------------------------------

def _reword(repo, rel, feature, category, scope):
    text = monorepo_project.spec(feature, scope).replace(
        'answers 1', 'answers one')
    repo.write(rel, 'specs/%s/%s.md' % (category, feature), text)


# purlin: evidence_writer PROOF-111
def test_a_childs_commits_carry_its_name(ran):
    _reword(ran, 'components/a', 'alpha', 'core', 'src/alpha.py')
    done = ran.run('components/a', '--all', '--test', '--commit')
    assert done.returncode == 0, done.stdout + done.stderr
    subjects = _subjects(ran, 2)
    assert subjects[1] == 'a: purlin: specs, tests and settings for alpha'
    assert re.match(r'^a: purlin: evidence at [0-9a-f]{7}$', subjects[0])


# purlin: evidence_writer PROOF-112
def test_a_ci_commit_in_a_child_carries_its_name(ran):
    text = monorepo_project.spec('alpha', 'src/alpha.py').replace(
        'Calling alpha.one gives 1', 'Calling alpha.one gives 1 @env(%s)'
        % HOST)
    ran.write('components/a', 'specs/core/alpha.md', text)
    ran.commit('spec: alpha on this system')
    done = ran.run('components/a', '--ci', '--commit')
    assert done.returncode == 0, done.stdout + done.stderr
    assert re.match(r'^a: purlin: evidence at [0-9a-f]{7}$',
                    _subjects(ran, 1)[0])
    _reword(ran, '', 'integration', 'flows', 'src/**')
    done = ran.run('', '--all', '--test', '--commit')
    assert done.returncode == 0, done.stdout + done.stderr
    subjects = _subjects(ran, 2)
    assert subjects[1] == ('purlin: specs, tests and settings for '
                           'security, integration')
    assert re.match(r'^purlin: evidence at [0-9a-f]{7}$', subjects[0])


# purlin: evidence_writer PROOF-113
def test_a_project_with_a_name_and_no_parent_carries_it(tmp_path):
    solo = Monorepo(str(tmp_path / 'solo'), projects=[''])
    config = _config(solo, '')
    config['name'] = 'solo'
    solo.write('', '.purlin/config.json', json.dumps(config))
    solo.commit('chore: a name')
    done = solo.run('', '--all', '--test', '--commit')
    assert done.returncode == 0, done.stdout + done.stderr
    assert re.match(r'^solo: purlin: evidence at [0-9a-f]{7}$',
                    _subjects(solo, 1)[0])


# purlin: evidence_writer PROOF-114
def test_a_root_anchor_section_holds_its_parts(fanned):
    repo, _done = fanned
    parts = _section(repo, '', 'security')['fingerprint']['parts']
    assert sorted(parts) == ['.', 'components/a', 'components/b']
    assert parts['components/a'].startswith('tree:')
    assert parts['components/b'].startswith('tree:')
    assert 'parts' not in _section(repo, 'components/a', 'alpha')[
        'fingerprint']


# ---------------------------------------------------------------------------
# The fingerprint, part by part
# ---------------------------------------------------------------------------

# purlin: evidence PROOF-106
def test_a_root_anchor_is_split_in_parts(repo, tmp_path):
    taken = repo.fingerprint('', 'security')
    assert sorted(taken['parts']) == ['.', 'components/a', 'components/b']
    lines = sorted('%s %s' % pair for pair in taken['parts'].items())
    assert taken['code'] == hashlib.sha256(
        '\n'.join(lines).encode('utf-8')).hexdigest()
    solo = Monorepo(str(tmp_path / 'solo'), projects=[''])
    try:
        alone = solo.fingerprint('', 'security')
        assert 'parts' not in alone
        assert alone['code'] == fingerprint.project_hash(solo.top)
    finally:
        solo.close()


# purlin: evidence PROOF-107
def test_a_child_commit_changes_its_part_alone(repo):
    before = repo.fingerprint('', 'security')['parts']
    repo.write('components/a', 'src/alpha.py', CHANGED % 'a')
    repo.commit('feat: a')
    after = repo.fingerprint('', 'security')['parts']
    assert [folder for folder in sorted(after)
            if after[folder] != before[folder]] == ['components/a']
    repo.write('components/b/sub', '.purlin/evidence/local/x.json', '{}\n')
    repo.commit('purlin: a record')
    assert repo.fingerprint('', 'security')['parts'] == after


# purlin: evidence PROOF-108
def test_a_clean_part_is_read_from_the_trees(repo):
    part = repo.fingerprint('', 'security')['parts']['components/b']
    assert part.startswith('tree:') and _hex(part[len('tree:'):])
    repo.write('components/b/sub', 'src/gamma.py', CHANGED % 'sub')
    repo.commit('feat: sub')
    assert repo.fingerprint('', 'security')['parts']['components/b'] != part


# purlin: evidence PROOF-109
def test_a_part_with_a_change_never_matches_a_tree(repo):
    clean = repo.fingerprint('', 'security')['parts']['components/a']
    original = monorepo_project.source('alpha')
    repo.write('components/a', 'src/alpha.py', CHANGED % 'a')
    dirty = repo.fingerprint('', 'security')['parts']['components/a']
    assert _hex(dirty)
    repo.write('components/a', 'src/alpha.py', original)
    assert repo.fingerprint('', 'security')['parts']['components/a'] == clean
    repo.write('components/a', 'src/alpha.py', CHANGED % 'a')
    repo.commit('feat: a')
    committed = repo.fingerprint('', 'security')['parts']['components/a']
    assert committed.startswith('tree:') and committed not in (clean, dirty)


def _stamp(repo, rel, version):
    config = _config(repo, rel)
    config['version'] = version
    repo.write(rel, '.purlin/config.json', json.dumps(config, indent=2)
               + '\n')


# purlin: evidence PROOF-139
def test_a_childs_version_changes_no_part(repo):
    before = repo.fingerprint('', 'security')['parts']
    for rel in ('components/a', 'components/b/sub'):
        _stamp(repo, rel, '0.9.9')
    assert repo.fingerprint('', 'security')['parts'] == before
    repo.commit('chore: the version')
    assert repo.fingerprint('', 'security')['parts'] == before


def _upgraded(ran):
    """`ran`, whose `security` section holds the parts 0.10.4 took and no
    `version`, committed, and whose four projects' settings then changed
    `version` in a commit."""
    path = '.purlin/evidence/local/security.json'
    data = json.loads(open(ran.path('', path), encoding='utf-8').read())
    section = data['platforms'][HOST]
    section['fingerprint'] = fingerprint.unversioned(
        ran.fingerprint('', 'security'))
    entries = [line.split('\t') for rel in ('', '.purlin/') for line in git(
        ran.top, 'ls-tree', 'HEAD', 'components/a/' + rel).splitlines()]
    lines = sorted('%s %s' % (name, head.split()[2]) for head, name in entries
                   if name not in ('components/a/.purlin',
                                   'components/a/.purlin/evidence'))
    assert lines[0].startswith('components/a/.purlin/config.json '), lines
    assert section['fingerprint']['parts']['components/a'] == (
        'tree:' + hashlib.sha256('\n'.join(lines).encode()).hexdigest())
    ran.write('', path, json.dumps(data, indent=2) + '\n')
    ran.commit('purlin: evidence')
    for rel in ('', 'components/a', 'components/b', 'components/b/sub'):
        _stamp(ran, rel, '0.9.9')
    ran.commit('chore: the version')
    return ran


# purlin: evidence PROOF-140
def test_an_upgrade_leaves_the_parts_0_10_4_took_current(ran):
    _upgraded(ran)
    cell = _cell(ran, '', 'security')
    assert (cell['word'], cell['reasons']) == ('passed', []), cell
    ran.write('components/a', 'src/alpha.py', CHANGED % 'a')
    ran.commit('feat: a')
    cell = _cell(ran, '', 'security')
    assert (cell['word'], cell['reasons']) == ('out of date',
                                               ['out of date in a']), cell


# purlin: evidence PROOF-141
def test_a_child_proves_its_part_of_an_anchor_0_10_4_ran(ran):
    _upgraded(ran)
    for rel in ('', 'components/a', 'components/b', 'components/b/sub'):
        _stamp(ran, rel, PURLIN_VERSION)
    ran.write('components/a', 'src/alpha.py', CHANGED % 'a')
    ran.commit('feat: a')
    done = ran.run('components/a', '--all', '--test', '--commit')
    assert done.returncode == 0, done.stdout + done.stderr
    assert ('Ran the tests of security, an anchor of the root, over '
            'components/a: passed.') in done.stdout, done.stdout
    held = _section(ran, '', 'security')['fingerprint']
    now = ran.fingerprint('', 'security')
    assert held['version'] == 2 and held['parts'] == now['parts'], held
    assert _cell(ran, '', 'security')['word'] == 'passed'


# purlin: evidence PROOF-156
def test_the_file_purlin_writes_for_an_agent_is_in_no_fingerprint(repo):
    git(repo.top, 'rm', '-q', suites.AGENT_RULES)
    repo.write('components/a', '.claude/settings.json', '{}\n')
    spec = repo.path('', 'specs', 'flows', 'integration.md')
    with open(spec, encoding='utf-8') as handle:
        text = handle.read()
    with open(spec, 'w', encoding='utf-8') as handle:
        handle.write(re.sub(r'(?m)^> Scope: .*$', '> Scope: ./', text))
    repo.commit('chore: before')

    def taken():
        found = [repo.fingerprint('', name) for name in ('security', 'integration')]
        return found + [fingerprint.unversioned(one) for one in found]
    before = taken()
    for text in (suites.agent_rules(), 'Mine.\n'):
        for rel in ('', 'components/a', 'components/b'):
            repo.write(rel, suites.AGENT_RULES, text)
        assert taken() == before
        repo.commit('chore: ' + text[:4])
        assert taken() == before
    repo.write('components/a', '.claude/settings.json', '{"a": 1}\n')
    repo.commit('chore: a setting')
    assert taken()[0]['parts'] != before[0]['parts']


# purlin: evidence PROOF-110
def test_the_cell_names_the_children_out_of_date(ran):
    ran.write('components/a', 'src/alpha.py', CHANGED % 'a')
    ran.commit('feat: a')
    cell = _cell(ran, '', 'security')
    assert cell['word'] == 'out of date'
    assert cell['reasons'] == ['out of date in a']
    ran.write('components/b', 'src/beta.py', CHANGED % 'b')
    ran.commit('feat: b')
    assert _cell(ran, '', 'security')['reasons'] == ['out of date in a and b']


# purlin: evidence PROOF-111
def test_a_change_of_the_roots_own_reads_as_before(ran):
    ran.write('', 'src/integration.py', CHANGED % 'root')
    ran.commit('feat: root')
    cell = _cell(ran, '', 'security')
    sha = _section(ran, '', 'security')['commit'][:7]
    assert (cell['word'], cell['reasons']) == (
        'out of date', ['code changed since %s' % sha])


# ---------------------------------------------------------------------------
# purlin:init --update over the projects
# ---------------------------------------------------------------------------

def _update(repo, rel, *args):
    return subprocess.run(
        [sys.executable, UPDATE_SCRIPT, '--project-root', repo.path(rel)]
        + list(args), capture_output=True, text=True, encoding='utf-8',
        stdin=subprocess.DEVNULL)


def _tree(repo, rel):
    """`{path: blob}` of every file of the project at `rel` at HEAD, less
    `components/a`'s."""
    listed = git(repo.top, 'ls-tree', '-r', 'HEAD').splitlines()
    found = {}
    for line in listed:
        head, path = line.split('\t', 1)
        if not path.startswith('components/a/'):
            found[path] = head.split()[2]
    return found


# purlin: update PROOF-233
def test_update_project_updates_the_one_named(repo):
    before = _tree(repo, '')
    done = _update(repo, '', '--yes', '--project', 'a')
    assert done.returncode == 0, done.stdout + done.stderr
    assert os.path.isfile(repo.path('components/a',
                                    '.purlin/evidence/README.md'))
    assert _tree(repo, '') == before
    assert not os.path.isfile(repo.path('', '.purlin/evidence/README.md'))
    done = _update(repo, '', '--yes', '--project', 'nope')
    assert done.returncode == 2
    assert 'nope' in done.stderr


@pytest.fixture
def updated(repo):
    """`(repo, done)`: `sub`, `b` and the root brought up to this release,
    then `--yes --all-projects` at the root."""
    for rel in ('components/b/sub', 'components/b', ''):
        done = _update(repo, rel, '--yes')
        assert done.returncode == 0, done.stdout + done.stderr
    head = git(repo.top, 'rev-parse', 'HEAD').strip()
    done = _update(repo, '', '--yes', '--all-projects')
    return repo, done, head


# purlin: update PROOF-234
def test_update_all_projects_runs_each_deepest_first(updated):
    repo, done, head = updated
    assert done.returncode == 0, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    shown = [line for line in lines if re.match(r'^(sub|a|b): ', line)]
    assert shown == ['sub: nothing pending, at %s.' % PURLIN_VERSION,
                     'a: 2 pending.',
                     'b: nothing pending, at %s.' % PURLIN_VERSION]
    assert any(line.startswith('Nothing is pending: this project is at')
               for line in lines[lines.index(shown[-1]) + 1:])
    assert git(repo.top, 'rev-list', '--count', '%s..HEAD' % head).strip() \
        == '1'


# purlin: update PROOF-245
def test_update_all_projects_is_one_commit(repo):
    rels = ('components/a', 'components/b', 'components/b/sub', '')
    for rel in rels:
        assert _update(repo, rel, '--yes').returncode == 0
        repo.write(rel, '.purlin/config.json', json.dumps(
            dict(_config(repo, rel), version='0.10.4')))
    repo.commit('chore: an older Purlin')
    head = git(repo.top, 'rev-parse', 'HEAD').strip()
    done = _update(repo, '', '--yes', '--all-projects')
    assert done.returncode == 0, done.stdout + done.stderr
    assert git(repo.top, 'rev-list', '--count', head + '..HEAD').strip() == '1'
    said = git(repo.top, 'log', '-1', '--format=%B').splitlines()
    assert said[0] == 'chore(update): update 4 projects to ' + PURLIN_VERSION
    line = 'chore(update): update .purlin/config.json to ' + PURLIN_VERSION
    assert set(said[2:6]) == {line, 'a: ' + line, 'b: ' + line, 'sub: ' + line}
    assert git(repo.top, 'status', '--porcelain') == ''


# purlin: update PROOF-235
def test_update_in_a_child_names_it_in_the_subject(updated):
    repo, _done, _head = updated
    assert _subjects(repo, 1)[0].startswith('a: chore(update): ')
    root_subjects = [subject for subject in _subjects(repo, 5)
                     if 'chore(update)' in subject
                     and not re.match(r'^(a|b|sub): ', subject)]
    assert root_subjects and root_subjects[0].startswith('chore(update): ')


# purlin: update PROOF-236
def test_update_leaves_a_project_with_nothing_pending(updated):
    repo, _done, head = updated
    changed = git(repo.top, 'diff', '--name-only', head, 'HEAD').split()
    assert changed and all(path.startswith('components/a/')
                           for path in changed)
    for rel in ('components/b', 'components/b/sub'):
        assert not os.path.exists(repo.path(
            rel, '.purlin/runtime/update-backup/update.log'))


# purlin: update PROOF-241
def test_update_all_projects_leaves_a_newer_project_as_it_is(repo):
    rel = 'components/a'
    repo.write(rel, '.purlin/config.json',
               json.dumps(dict(_config(repo, rel), version='99.0.0')))
    repo.commit('chore: a newer Purlin')
    head = git(repo.top, 'rev-parse', 'HEAD').strip()
    done = _update(repo, '', '--yes', '--all-projects')
    assert ('a: This project was set up by Purlin 99.0.0, newer than this '
            'plugin, %s. Run claude plugin update purlin@purlin --scope '
            'project.'
            % PURLIN_VERSION) in done.stdout.splitlines(), done.stdout
    assert done.returncode == 1
    assert git(repo.top, 'diff', '--name-only', head, '--', rel) == ''
    assert not os.path.exists(repo.path(rel, '.purlin/evidence/README.md'))
    assert os.path.isfile(repo.path('components/b',
                                    '.purlin/evidence/README.md'))


# purlin: update PROOF-237
def test_update_keeps_name_and_runs(repo):
    import update
    rel = 'components/a'
    config = _config(repo, rel)
    config['runs'] = 2
    repo.write(rel, '.purlin/config.json', json.dumps(config))
    repo.commit('chore: runs')
    assert 'config' not in [item['id'] for item in update.pending(
        repo.path(rel))]
    config['colour'] = 'red'
    repo.write(rel, '.purlin/config.json', json.dumps(config))
    repo.commit('chore: a colour')
    done = _update(repo, rel, '--yes')
    assert done.returncode == 0, done.stdout + done.stderr
    kept = _config(repo, rel)
    assert kept == {'version': PURLIN_VERSION, 'name': 'a',
                    'tests': config['tests'], 'runs': 2}


# ---------------------------------------------------------------------------
# The settings
# ---------------------------------------------------------------------------

# purlin: config_engine PROOF-56
def test_a_cwd_that_is_no_path_from_the_top_is_warned():
    import config_engine
    entry = suites.pytest_suite()
    bad = [dict(entry, name='unit', cwd='/abs'),
           dict(entry, name='api', cwd='../up')]
    assert [str(line) for line in config_engine.settings_warnings(
        {'version': '1', 'tests': bad})] == [
        '.purlin/config.json: setting not read. The cwd of the %s suite is '
        'not a path from the git top folder. Correct it in the file.' % name
        for name in ('unit', 'api')]
    good = [dict(entry, name='top', cwd='.'),
            dict(entry, name='child', cwd='components/a'),
            dict(entry, name='plain')]
    assert config_engine.settings_warnings(
        {'version': '1', 'tests': good}) == []


# purlin: run_script PROOF-390
def test_a_root_with_no_spec_of_its_own_ends_on_its_projects(tmp_path):
    made = Monorepo(str(tmp_path / 'repo'))
    git(made.top, 'rm', '-r', '-q', 'specs')
    made.commit('chore: the root holds no spec')
    done = made.run('', '--all', '--test', '--commit', '--all-projects')
    assert done.returncode == 0, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    assert 'Projects: 2 · 2 met · 0 signed' in lines, done.stdout
    assert 'No specs found under specs/.' not in lines, done.stdout
