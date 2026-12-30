"""Tests for where a project sits in its checkout (specs/mcp/projects.md).

Each test builds real git repositories in a temporary folder. The builders
and the golden captures of Purlin 0.10.3 are in `dev/projects_project.py`.
A project "inside `sub/dir/`" is built at `<repo>/sub/dir` of a repository
that also holds `README.md` and `other/tool.py` at its top; the same project
"at the top" is built at a folder named `dir` that is its own checkout.
"""

import json
import os
import shutil
import subprocess
import sys

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
for _path in (DEV, os.path.join(ROOT, 'scripts', 'mcp'),
              os.path.join(ROOT, 'scripts', 'review'),
              os.path.join(ROOT, 'scripts', 'export'),
              os.path.join(ROOT, 'scripts', 'init')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import projects_project as built_project  # noqa: E402
import sign_project  # noqa: E402
from projects_project import git, write  # noqa: E402
from purlin import drift as purlin_drift  # noqa: E402
from purlin import payload as purlin_payload  # noqa: E402
from purlin import projects  # noqa: E402


def _real(path):
    return os.path.realpath(path)


@pytest.fixture
def scratch(tmp_path):
    return str(tmp_path)


def _both(scratch, build):
    """`(top root, sub root)`: `build` run at the top of its own checkout
    and inside `sub/dir/` of a bigger one."""
    top = build(os.path.join(scratch, 'a', built_project.NAME))
    repository = os.path.join(scratch, 'b', 'repo')
    sub = build(os.path.join(repository, 'sub', built_project.NAME),
                repository)
    return top, sub


# ---------------------------------------------------------------------------
# The git path helpers
# ---------------------------------------------------------------------------

def _nested_checkout(scratch):
    """A checkout with `specs/a.md` at its top and the project `sub/dir`
    holding its own `specs/a.md`. `(top, project)`."""
    top = os.path.join(scratch, 'repo')
    project = os.path.join(top, 'sub', 'dir')
    os.makedirs(project)
    git(top, 'init', '-q', '-b', 'main')
    write(top, 'specs/a.md', 'top\n')
    write(project, 'specs/a.md', 'project\n')
    write(project, '.purlin/config.json', '{}\n')
    git(top, 'add', '-A')
    git(top, 'commit', '-q', '-m', 'chore: start')
    return top, project


# purlin: projects PROOF-1
def test_the_git_prefix_is_the_path_from_the_top(scratch):
    top, project = _nested_checkout(scratch)
    assert projects.git_prefix(project) == 'sub/dir/'
    assert projects.git_prefix(top) == ''


# purlin: projects PROOF-2
def test_a_file_at_a_commit_is_read_from_the_project_folder(scratch):
    _top, project = _nested_checkout(scratch)
    name = projects.show_spec('HEAD', 'specs/a.md')
    assert name == 'HEAD:./specs/a.md'
    shown = subprocess.run(['git', 'show', '--end-of-options', name],
                           cwd=project, capture_output=True, text=True,
                           encoding='utf-8')
    assert shown.stdout == 'project\n', shown.stderr
    # The plain form reads the top folder's file, which is the mistake.
    plain = subprocess.run(['git', 'show', 'HEAD:specs/a.md'], cwd=project,
                           capture_output=True, text=True, encoding='utf-8')
    assert plain.stdout == 'top\n'


# purlin: projects PROOF-3
def test_paths_from_the_top_become_paths_from_the_project(scratch):
    _top, project = _nested_checkout(scratch)
    assert projects.to_project_paths(
        project, ['sub/dir/src/a.py', 'other/b.py', 'sub/dirt/c.py']) == [
            'src/a.py']


# purlin: projects PROOF-19
def test_paths_at_the_top_are_kept(scratch):
    top, _project = _nested_checkout(scratch)
    assert projects.to_project_paths(top, ['src/a.py', 'other/b.py']) == [
        'src/a.py', 'other/b.py']


# ---------------------------------------------------------------------------
# The tree of projects
# ---------------------------------------------------------------------------

def _tree(scratch):
    """A root project with `components/a`, `components/b`, the untracked
    `components/b/sub`, and the ignored `build/c`. The root."""
    root = os.path.join(scratch, 'root')
    os.makedirs(root)
    git(root, 'init', '-q', '-b', 'main')
    for folder in ('', 'components/a', 'components/b'):
        write(root, '/'.join(filter(None, (folder, '.purlin/config.json'))),
              '{}\n')
    write(root, '.gitignore', 'build/\n')
    write(root, 'components/b/src/x.py', 'x = 1\n')
    git(root, 'add', '-A')
    git(root, 'commit', '-q', '-m', 'chore: start')
    write(root, 'components/b/sub/.purlin/config.json', '{}\n')
    write(root, 'build/c/.purlin/config.json', '{}\n')
    return root


def _under(root, *rels):
    return [os.path.join(root, *rel.split('/')) for rel in rels]


# purlin: projects PROOF-4
def test_projects_below_are_found_at_any_depth(scratch):
    root = _tree(scratch)
    assert projects.descendants(root) == _under(
        root, 'components/a', 'components/b', 'components/b/sub')
    assert projects.children(root) == _under(root, 'components/a',
                                             'components/b')
    assert projects.prune_dirs(root) == {'components/a', 'components/b',
                                         'components/b/sub'}
    assert projects.children(os.path.join(root, 'components', 'b')) == \
        _under(root, 'components/b/sub')


# purlin: projects PROOF-5
def test_parent_and_owner_are_the_nearest_project(scratch):
    root = _tree(scratch)
    sub = os.path.join(root, 'components', 'b', 'sub')
    assert projects.parent(sub) == _real(os.path.join(root, 'components',
                                                      'b'))
    assert projects.parent(root) is None
    assert projects.owner(os.path.join(
        root, 'components', 'b', 'src', 'x.py')) == _real(
            os.path.join(root, 'components', 'b'))


# purlin: projects PROOF-6
def test_a_project_above_the_checkout_is_no_parent(scratch):
    outside = os.path.join(scratch, 'outer')
    write(outside, '.purlin/config.json', '{}\n')
    project = os.path.join(outside, 'inner')
    write(project, '.purlin/config.json', '{}\n')
    git(project, 'init', '-q', '-b', 'main')
    assert projects.parent(project) is None


# purlin: projects PROOF-7
def test_a_project_is_labelled_by_name_manifest_or_path(scratch):
    root = _tree(scratch)
    a = os.path.join(root, 'components', 'a')
    b = os.path.join(root, 'components', 'b')
    assert projects.project_label(a) == 'components/a'
    write(b, 'package.json', json.dumps({'name': 'web-app'}))
    assert projects.project_label(b) == 'web-app'
    write(a, '.purlin/config.json', json.dumps({'name': 'dashboard'}))
    assert projects.project_label(a) == 'dashboard'


# ---------------------------------------------------------------------------
# The golden captures of 0.10.3
# ---------------------------------------------------------------------------

def _captured(case, top=False):
    root, folder = built_project.built(case, top=top)
    try:
        return built_project.capture(root)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _same_as_golden(case, top=False):
    text, data = _captured(case, top)
    golden_text, golden_data = built_project.golden(case)
    assert built_project.without_rule_lines(text) == golden_text
    assert data == golden_data


GOLDEN = os.path.join(DEV, 'fixtures', 'golden-0.10.3')


def _kept(case):
    """`(status text, dashboard data)` kept in
    `dev/fixtures/golden-0.10.3/<case>/`, read straight off the disk."""
    with open(os.path.join(GOLDEN, case, 'status.txt'),
              encoding='utf-8') as handle:
        text = handle.read()
    with open(os.path.join(GOLDEN, case, 'payload.json'),
              encoding='utf-8') as handle:
        return text, json.load(handle)


# purlin: projects PROOF-8
def test_the_sample_lab_reads_as_on_0_10_3():
    kept = os.path.join(os.path.dirname(DEV),
                        'dev/fixtures/golden-0.10.3/sample_lab/')
    assert os.path.realpath(kept) == os.path.realpath(
        os.path.join(GOLDEN, 'sample_lab'))
    assert sorted(os.listdir(kept)) == ['payload.json', 'status.txt']
    kept_text, kept_data = _kept('sample_lab')
    # The capture is the sample lab's own: its spec, its 8 rules, all
    # passing, and no `schema_version` in the data.
    assert 'sample_intake  8      12      8 of 8' in kept_text.splitlines()
    assert 'schema_version' not in kept_data
    text, data = _captured('sample_lab')
    assert built_project.without_rule_lines(text) == kept_text
    assert data == kept_data


# purlin: projects PROOF-9
def test_the_login_project_reads_as_on_0_10_3():
    _same_as_golden('login')


# ---------------------------------------------------------------------------
# A subfolder reads as the top folder
# ---------------------------------------------------------------------------

# purlin: projects PROOF-10
@pytest.mark.parametrize('case', ['sample_lab', 'login'])
def test_a_project_in_a_subfolder_reads_as_at_the_top(case):
    root, folder = built_project.built(case, top=True)
    try:
        repository = os.path.join(folder, 'repo')
        assert _real(root) == _real(os.path.join(repository, 'sub', 'dir'))
        # The repository also holds, at its top, a file at each path the
        # project holds outside `.purlin/`, each unlike the project's own.
        # A file read from the top folder rather than from `sub/dir/` reads
        # one of these, and the evidence then reads out of date.
        tracked = subprocess.run(
            ['git', 'ls-files'], cwd=root, capture_output=True, text=True,
            encoding='utf-8').stdout.split()
        beside = [path for path in tracked if not path.startswith('.purlin/')]
        assert beside
        for path in beside:
            write(repository, path, '# beside the project\n')
        text, data = built_project.capture(root)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    kept_text, kept_data = _kept(case)
    assert built_project.without_rule_lines(text) == kept_text
    assert data == kept_data


# purlin: projects PROOF-11
def test_a_subfolder_gives_the_same_fingerprints(scratch):
    top, sub = _both(scratch, built_project.login)
    assert built_project.fingerprints(sub, 'login') == \
        built_project.fingerprints(top, 'login')


def _lab_in_a_subfolder(scratch):
    repository = os.path.join(scratch, 'repo')
    return built_project.lab(os.path.join(repository, 'sub', 'dir'),
                             repository), repository


def _section(root):
    with open(os.path.join(root, '.purlin', 'evidence', 'local',
                           'sample_intake.json'), encoding='utf-8') as handle:
        return next(iter(json.load(handle)['platforms'].values()))


# purlin: projects PROOF-12
def test_a_change_beside_the_project_is_not_its_own(scratch):
    root, repository = _lab_in_a_subfolder(scratch)
    write(repository, 'other/tool.py', 'print("changed")\n')
    assert purlin_payload.build_payload(root)['dirty'] is False
    done = built_project.run(root, '--all', '--test')
    assert done.returncode == 0, done.stdout + done.stderr
    assert _section(root)['dirty'] is False


# purlin: projects PROOF-13
def test_a_change_in_the_project_is_its_own(scratch):
    root, _repository = _lab_in_a_subfolder(scratch)
    write(root, 'src/intake.py', '# changed\n')
    assert purlin_payload.build_payload(root)['dirty'] is True


# purlin: projects PROOF-20
def test_records_below_the_project_are_not_changes(scratch):
    root, repository = _lab_in_a_subfolder(scratch)
    write(root, 'nested/.purlin/evidence/local/x.json', '{}\n')
    git(repository, 'add', '-A', '--', 'sub/dir/nested')
    git(repository, 'commit', '-q', '-m', 'chore: nested records')
    write(root, 'nested/.purlin/evidence/local/x.json', '{"a": 1}\n')
    assert purlin_payload.build_payload(root)['dirty'] is False


# purlin: projects PROOF-52
def test_a_settings_change_is_the_projects_own(scratch):
    root, _repository = _lab_in_a_subfolder(scratch)
    path = os.path.join(root, '.purlin', 'config.json')
    with open(path, encoding='utf-8') as handle:
        settings = json.load(handle)
    settings['runs'] = 5
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(settings, handle, indent=2)
        handle.write('\n')
    assert purlin_payload.build_payload(root)['dirty'] is True
    done = built_project.run(root, '--all', '--test', '--clean')
    assert done.returncode == 0, done.stdout + done.stderr
    assert _section(root)['dirty'] is True


def _subjects(root, count):
    return git(root, 'log', '-n', str(count), '--format=%s').splitlines()


def _normalised(root, text):
    return built_project.normalise(text, built_project._volatile(root))


def _committed_run(root):
    done = built_project.run(root, '--all', '--test', '--commit')
    assert done.returncode == 0, done.stdout + done.stderr
    held = git(root, 'show', '--name-only', '--relative', '--format=',
               'HEAD').split()
    return (_normalised(root, done.stdout),
            [_normalised(root, line) for line in _subjects(root, 1)], held,
            _normalised(root, built_project.status_text(root)))


# purlin: projects PROOF-14
def test_a_committed_run_in_a_subfolder_matches_the_top(scratch):
    top, sub = _both(scratch, built_project.lab)
    at_top = _committed_run(top)
    in_sub = _committed_run(sub)
    assert in_sub[1][0].startswith('purlin: evidence at ')
    assert in_sub[2] == ['.purlin/evidence/local/sample_intake.json']
    assert in_sub == at_top


def _chosen(root):
    """The features the next run with none named runs, by its printed lines."""
    write(root, 'src/intake.py', built_project.sample_lab.SOURCE + '# x\n')
    done = built_project.run(root, '--test')
    assert done.returncode == 0, done.stdout + done.stderr
    return _normalised(root, done.stdout)


# purlin: projects PROOF-15
def test_a_change_selects_the_same_features_in_a_subfolder(scratch):
    top, sub = _both(scratch, built_project.lab)
    _committed_run(top)
    _committed_run(sub)
    at_top, in_sub = _chosen(top), _chosen(sub)
    assert 'sample_intake' in in_sub
    assert in_sub == at_top


# ---------------------------------------------------------------------------
# Signing, drift and the update from a subfolder
# ---------------------------------------------------------------------------

def _signable(root, top=None):
    """`sign_project`'s login project at `root`, both rules passing under
    `ci` and audited strong, its version 2.1.0, with a signing key."""
    top = top or root
    built_project._repository(root, top)
    config = {'version': built_project.PURLIN_VERSION,
              'tests': [{'name': 'pytest', 'run': 'pytest {files}',
                         'report': None, 'format': 'junit',
                         'files': ['tests/test_*.py']}]}
    write(root, '.purlin/config.json', json.dumps(config))
    write(root, '.gitignore', '.purlin/runtime/\n/purlin-report.html\n')
    write(root, 'specs/auth/login.md', sign_project.SPEC)
    write(root, 'src/login.py', 'def login(user, password):\n'
          '    return 200 if password == "secret" else 401\n')
    write(root, 'tests/test_login.py', sign_project.TEST_FILE)
    write(root, 'VERSION', '2.1.0\n')
    git(top, 'add', '-A')
    git(top, 'commit', '-q', '-m', 'chore: project under test')
    made = sign_project.Project.__new__(sign_project.Project)
    made.root = root
    made.evidence(commit_it=False, source='ci')
    made.audit('RULE-1')
    made.audit('RULE-2')
    git(top, 'add', '-A')
    git(top, 'commit', '-q', '-m', 'purlin: evidence at abc1234')
    git_dir = os.path.join(top, '.git')
    key = os.path.join(git_dir, 'signing-key')
    subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C',
                    'jane@acme.com', '-f', key], check=True)
    for name, value in (('user.email', 'jane@acme.com'),
                        ('user.name', 'Jane'), ('gpg.format', 'ssh'),
                        ('gpg.ssh.program', 'ssh-keygen'),
                        ('user.signingkey', key + '.pub')):
        subprocess.run(['git', 'config', name, value], cwd=top, check=True)
    return root


ANSWERS = {'audit': 'go on', 'audit_again': 'go on', 'hand': 'pass',
           'hand_note': 'checked',
           'sign': 'y'}


def _signed(root):
    import sign as sign_module
    out = sign_project._Out()
    code = sign_module.walk(root, None, ask=lambda kind, _key, _prompt:
                            ANSWERS[kind], out=out)
    return code, out.text()


# purlin: projects PROOF-16
def test_a_project_in_a_subfolder_signs(scratch):
    import sign as sign_module
    top, sub = _both(scratch, _signable)
    code, said = _signed(sub)
    assert code == 0, said
    repository = os.path.join(scratch, 'b', 'repo')
    held = git(repository, 'ls-tree', '-r', '--name-only', 'HEAD').split()
    assert 'sub/dir/.purlin/evidence/package/2.1.0.json' in held
    assert git(repository, 'tag', '--list', 'signed/*').split() == [
        'signed/2.1.0']
    assert sign_module.main(['--check', os.path.join(
        sub, '.purlin', 'evidence', 'package', '2.1.0.json')]) == 0
    top_code, top_said = _signed(top)
    assert top_code == 0, top_said
    in_sub = _normalised(sub, built_project.status_text(sub))
    assert 'Sign-off: signed 2.1.0' in in_sub
    assert in_sub == _normalised(top, built_project.status_text(top))


def _reworded(root, top=None):
    built_project.login(root, top)
    path = os.path.join(root, 'specs', 'auth', 'login.md')
    with open(path, encoding='utf-8') as handle:
        text = handle.read()
    write(root, 'specs/auth/login.md', text.replace(
        'Invalid credentials return 401', 'Invalid credentials return 403'))
    git(top or root, 'add', '-A')
    git(top or root, 'commit', '-q', '-m', 'spec(login): 403')
    return root


def _drift_lines(root):
    report = json.loads(purlin_drift.drift(root, since='1'))
    return [_normalised(root, line) for line in report['view']['lines']]


# purlin: projects PROOF-17
def test_drift_in_a_subfolder_names_the_same_rules(scratch):
    top, sub = _both(scratch, _reworded)
    in_sub = _drift_lines(sub)
    assert any('login RULE-2' in line for line in in_sub), in_sub
    assert in_sub == _drift_lines(top)


OLD_PRE_PUSH = ('#!/usr/bin/env bash\n'
                '# Purlin pre-push hook: proof coverage check.\n')


# purlin: projects PROOF-18
def test_the_old_pre_push_hook_is_found_from_a_subfolder(scratch):
    import update
    repository = os.path.join(scratch, 'repo')
    root = built_project.login(os.path.join(repository, 'sub', 'dir'),
                               repository)
    hook = os.path.join(repository, '.git', 'hooks', 'pre-push')
    write(repository, '.git/hooks/pre-push', OLD_PRE_PUSH)
    assert [item['files'] for item in update.pending(root)
            if item['id'] == 'hooks'] == [['.git/hooks/pre-push']]
    git(repository, 'config', 'user.name', 'Quinn')
    git(repository, 'config', 'user.email', 'quinn@example.com')
    update.main(['--yes', '--project-root', root])
    assert not os.path.exists(hook)
