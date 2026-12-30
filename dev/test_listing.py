"""Proofs of `listing`: `purlin:test --list`, what a run would start."""

import json
import os
import re
import shutil
import subprocess
import sys

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
for _path in (DEV, os.path.join(ROOT, 'scripts', 'mcp')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import monorepo_project  # noqa: E402
import suites  # noqa: E402
import test_status_speed  # noqa: E402
from purlin import PURLIN_VERSION  # noqa: E402
from purlin import evidence as purlin_evidence  # noqa: E402
from run_project import _ai_project, _ai_starts, claude  # noqa: E402,F401

RUN_SCRIPT = os.path.join(ROOT, 'scripts', 'run', 'purlin_run.py')
HERE = purlin_evidence.os_word(purlin_evidence.host_os())
NONE_CHANGED = ('No spec, no file under a > Scope: and no marked test differs '
                'from the merge base with main.')


# ---------------------------------------------------------------------------
# The projects
# ---------------------------------------------------------------------------

def write(root, rel, text):
    path = os.path.join(str(root), *rel.split('/'))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)


def git(root, *args):
    done = subprocess.run(['git'] + list(args), cwd=str(root),
                          capture_output=True, text=True, encoding='utf-8')
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def commit(root, message='chore: change'):
    git(root, 'add', '-A')
    git(root, 'commit', '-q', '-m', message)


def spec(name, proofs=2, scope=None, tags=None):
    """A spec of `proofs` rules, one proof each; `tags` is `{number: tag}`."""
    tags = tags or {}
    return ('# Feature: %s\n\n> Scope: %s\n\n## Rules\n\n%s\n## Proof\n\n%s'
            % (name, scope or 'src/%s.py' % name,
               ''.join('- RULE-%d: rule %d\n' % (n, n)
                       for n in range(1, proofs + 1)),
               ''.join('- PROOF-%d (RULE-%d): observe %d%s\n'
                       % (n, n, n, ' ' + tags[n] if n in tags else '')
                       for n in range(1, proofs + 1))))


def marked(name, proofs=2):
    return ''.join('# purlin: %s PROOF-%d\ndef test_%s_%d():\n    pass\n\n\n'
                   % (name, n, name, n) for n in range(1, proofs + 1))


ANCHOR = ('# Anchor: house\n\n## Rules\n\n- RULE-1: No file is empty\n\n'
          '## Proof\n\n- PROOF-1 (RULE-1): Each file is read\n')


def add(root, name, proofs=2, scope=None, tags=None):
    write(root, 'specs/a/%s.md' % name, spec(name, proofs, scope, tags))
    write(root, 'src/%s.py' % name, 'VALUE = 1\n')
    write(root, 'tests/test_%s.py' % name, marked(name, proofs))


def add_anchor(root):
    write(root, 'specs/_anchors/house.md', ANCHOR)
    write(root, 'tests/test_house.py', marked('house', 1))


def project(root, names=('export', 'login')):
    """A committed checkout on `main` holding each of `names`."""
    root = str(root)
    write(root, '.purlin/config.json', json.dumps(
        {'version': PURLIN_VERSION, 'tests': [suites.pytest_suite()]}))
    write(root, '.gitignore', suites.ignored())
    write(root, 'README.md', 'A project.\n')
    for name in names:
        add(root, name)
    git(root, 'init', '-q', '-b', 'main')
    for key, value in (('user.name', 'Quinn'),
                       ('user.email', 'quinn.qa@example.com'),
                       ('commit.gpgsign', 'false')):
        git(root, 'config', key, value)
    commit(root, 'chore: the project')
    return root


def run(root, *args, env=None):
    """`purlin_run.py` at `root`; the finished process."""
    return subprocess.run(
        [sys.executable, RUN_SCRIPT, '--project-root', str(root)]
        + list(args), capture_output=True, text=True, encoding='utf-8',
        cwd=str(root), stdin=subprocess.DEVNULL, env=env)


def ran(root, *args):
    done = run(root, '--test', *args)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def lines_of(root, *args, code=0, env=None):
    done = run(root, '--list', *args, env=env)
    assert done.returncode == code, done.stdout + done.stderr
    return done.stdout.splitlines()


def listed(root, *args):
    """The names listed, read from the JSON."""
    return [entry['name'] for entry in data_of(root, *args)['features']]


def data_of(root, *args):
    done = run(root, '--list', '--json', *args)
    assert done.returncode == 0, done.stdout + done.stderr
    return json.loads(done.stdout)


def section(root, feature):
    """The feature's results of this system on this machine."""
    path = os.path.join(root, '.purlin', 'evidence', 'local',
                        '%s.json' % feature)
    with open(path, encoding='utf-8') as handle:
        return json.load(handle)['platforms'][purlin_evidence.host_os()]


@pytest.fixture
def two(tmp_path):
    """`export` and `login`, never run."""
    return project(tmp_path / 'project')


@pytest.fixture
def current(two):
    """`export` and `login`, their results committed and current."""
    ran(two, '--all', '--commit')
    return two


@pytest.fixture
def cart(tmp_path):
    """`cart`: PROOF-1, and PROOF-2, which is slow."""
    root = project(tmp_path / 'project', names=())
    add(root, 'cart', tags={2: '@slow'})
    commit(root)
    return root


@pytest.fixture
def branch(two):
    """`two` with the branch `feature` checked out from `main`."""
    git(two, 'checkout', '-q', '-b', 'feature')
    return two


@pytest.fixture
def mono():
    made = monorepo_project.Monorepo()
    yield made
    made.close()


# ---------------------------------------------------------------------------
# What a run would start
# ---------------------------------------------------------------------------

# purlin: listing PROOF-1
def test_the_plain_listing_is_what_the_same_run_then_selects(current):
    write(current, 'src/login.py', 'VALUE = 2\n')
    assert listed(current) == ['login']
    printed = ran(current)
    assert 'Selected 1 of 2 features: login (' in printed, printed
    assert 'Ran pytest on 1 feature.' in printed, printed


# purlin: listing PROOF-2
def test_the_listing_of_all_is_what_the_same_run_then_runs(tmp_path):
    root = project(tmp_path / 'project')
    add_anchor(root)
    commit(root)
    ran(root, '--all', '--commit')
    write(root, 'src/login.py', 'VALUE = 2\n')
    assert listed(root, '--all') == ['house', 'login']
    printed = ran(root, '--all')
    assert 'Ran pytest on 2 features and reused the results of 1.' in printed, printed


def command(root, rename=None, more=None, add=''):
    """The pytest suite of the settings, its command, name or company
    changed."""
    path = os.path.join(root, '.purlin', 'config.json')
    with open(path, encoding='utf-8') as handle:
        config = json.load(handle)
    config['tests'][0]['run'] += add
    config['tests'][0]['name'] = rename or config['tests'][0]['name']
    config['tests'] += [more] if more else []
    write(root, '.purlin/config.json', json.dumps(config))


# purlin: listing PROOF-34
def test_all_names_a_command_that_changed(current):
    sha = section(current, 'login')['commit'][:7]
    command(current, add=' -v')
    found = lines_of(current, '--all')
    assert ('login: test command changed since %s. PROOF-1, PROOF-2 in '
            'tests/test_login.py.' % sha) in found, found
    assert not [line for line in found if 'not all passes' in line], found


# purlin: listing PROOF-35
def test_all_names_results_a_report_gave(current):
    write(current, '.gitignore', suites.ignored() + 'out/\n')
    commit(current)
    subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p',
                    'no:cacheprovider', 'tests/test_login.py',
                    '--junitxml=out/login.xml'], cwd=current,
                   capture_output=True, check=True)
    report = os.path.join(current, 'out', 'login.xml')
    with open(report, encoding='utf-8') as handle:
        text = re.sub(r' timestamp="[^"]*"', '', handle.read())
    write(current, 'out/login.xml', text)
    ran(current, '--from-report', 'out/login.xml', '--commit')
    found = lines_of(current, '--all')
    assert [line.split('. ')[0] for line in found[:-1]] == [
        'login: its results are from a report with no time of its own'], found
    printed = ran(current, '--all')
    assert 'Ran pytest on 1 feature and reused the results of 1.' in printed, printed
    assert 'reports' not in section(current, 'login')


# purlin: listing PROOF-3
def test_a_feature_named_is_listed_though_it_is_current(current):
    found = lines_of(current, '--feature', 'export')
    assert found == [
        'export: named. PROOF-1, PROOF-2 in tests/test_export.py.',
        'Listed 1 of 2 features: 2 proofs in 1 test file. Nothing was run. '
        'Run purlin:test export to run them.']


# purlin: listing PROOF-4
def test_a_name_no_spec_has_is_refused_as_the_run_refuses_it(two):
    done = run(two, '--list', '--feature', 'nope')
    assert done.returncode == 2
    assert done.stderr.strip() == (
        'purlin: no spec named nope under specs/. Run purlin:status to see '
        'the specs this project has.')


# purlin: listing PROOF-5
def test_a_child_lists_the_anchor_above_whose_part_it_would_prove(mono):
    for rel in ('components/a', 'components/b/sub', 'components/b', ''):
        mono.evidence(rel, commit=True)
    mono.write('components/a', 'src/alpha.py',
               monorepo_project.source('alpha') + '\n\nMORE = 1\n')
    mono.commit()
    found = lines_of(mono.path('components/a'), '--all')
    house = [line for line in found if ':security: ' in line]
    assert len(house) == 1, found
    assert 'PROOF-1 in tests/test_security.py.' in house[0]
    printed = mono.run('components/a', '--test', '--all').stdout
    assert 'Ran the tests of security, an anchor of the root' in printed


# purlin: listing PROOF-6
def test_a_line_gives_the_reason_the_proofs_and_their_file(current):
    write(current, 'src/login.py', 'VALUE = 2\n')
    with open(os.path.join(current, '.purlin', 'evidence', 'local',
                           'login.json'), encoding='utf-8') as handle:
        (section,) = json.load(handle)['platforms'].values()
    assert lines_of(current)[0] == (
        'login: code changed since %s. PROOF-1, PROOF-2 in '
        'tests/test_login.py.' % section['commit'][:7])


# purlin: listing PROOF-7
def test_a_slow_proof_that_starts_is_named_with_its_tag(cart):
    write(cart, 'tests/test_cart.py',
          '# purlin: cart PROOF-2\ndef test_cart_2():\n    pass\n')
    assert lines_of(cart, '--all')[0] == (
        'cart: no run on %s yet. PROOF-2 @slow in tests/test_cart.py.' % HERE)


# purlin: listing PROOF-33
def test_the_first_ten_proofs_of_a_file_are_named_and_the_rest_counted(
        tmp_path):
    root = project(tmp_path / 'project', names=())
    add(root, 'big', proofs=12)
    commit(root)
    assert lines_of(root)[0].endswith(
        '. %s and 2 more in tests/test_big.py.'
        % ', '.join('PROOF-%d' % n for n in range(1, 11)))
    assert len(data_of(root)['features'][0]['proofs']) == 12


# purlin: listing PROOF-8
def test_the_last_line_counts_and_says_nothing_was_run(current):
    write(current, 'src/login.py', 'VALUE = 2\n')
    assert lines_of(current)[-1] == (
        'Listed 1 of 2 features: 2 proofs in 1 test file. Nothing was run. '
        'Run purlin:test to run them.')


# purlin: listing PROOF-9
def test_with_nothing_out_of_date_the_run_says_so_and_so_does_the_list(
        current):
    found = lines_of(current)
    assert len(found) == 2, found
    assert found[0].startswith('Nothing to run:')
    assert found[0] in ran(current).splitlines()
    assert found[1] == 'Listed 0 of 2 features. Nothing was run.'


# purlin: listing PROOF-10
def test_no_suite_no_ai_proof_and_no_model_is_started(tmp_path, claude):
    _install, directory = claude
    before = sorted(os.listdir(str(directory)))
    suite = suites.pytest_suite()
    suite['run'] = 'touch ran.txt; ' + suite['run']
    root = _ai_project(tmp_path, tests=[suite])
    (entry,) = data_of(root, '--all')['features']
    assert [(proof['id'], proof['tags']) for proof in entry['proofs']] == [
        ('PROOF-1', []), ('PROOF-2', ['slow', 'ai'])]
    assert not os.path.exists(os.path.join(str(root), 'ran.txt'))
    assert _ai_starts(root) == []
    assert sorted(os.listdir(str(directory))) == before


def every_file(top):
    """`{path: bytes}` of every file outside `.git`."""
    found = {}
    for folder, names, files in os.walk(top):
        if '.git' in names:
            names.remove('.git')
        for name in files:
            path = os.path.join(folder, name)
            with open(path, 'rb') as handle:
                found[path] = handle.read()
    return found


# purlin: listing PROOF-11
def test_nothing_is_written_here_or_in_a_project_below(mono):
    # The root's own results are current, so the plain listing asks the
    # status's data what is left to test.
    mono.evidence('', commit=True)
    for rel in ('', 'components/a', 'components/b', 'components/b/sub'):
        shutil.rmtree(mono.path(rel, '.purlin/runtime'), ignore_errors=True)
    status = git(mono.top, 'status', '--porcelain', '--ignored')
    files = every_file(mono.top)
    for args in ((), ('--all',), ('--all-projects',), ('--against', 'main'),
                 ('--all-projects', '--all', '--json')):
        lines_of(mono.top, *args)
        assert git(mono.top, 'status', '--porcelain', '--ignored') == status
        assert every_file(mono.top) == files, args


# purlin: listing PROOF-12
def test_a_slow_proof_a_plain_run_leaves_out_is_named_apart(cart):
    found = lines_of(cart)
    assert found[0].endswith(' PROOF-1 in tests/test_cart.py.'), found
    left = ('Left out 1 slow proof: cart PROOF-2. purlin:test --all runs it '
            'when it is due.')
    assert found[1] == left
    assert left in ran(cart).splitlines()


# ---------------------------------------------------------------------------
# --json
# ---------------------------------------------------------------------------

# purlin: listing PROOF-13
def test_the_object_holds_each_feature_with_its_proofs_and_tests(cart):
    found = data_of(cart)
    test = {'file': 'tests/test_cart.py', 'name': 'test_cart_1'}
    slow = {'file': 'tests/test_cart.py', 'name': 'test_cart_2'}
    assert found == {
        'against': None,
        'features': [{
            'project': 'project', 'name': 'cart',
            'reason': 'no run on %s yet' % HERE,
            'proofs': [{'id': 'PROOF-1', 'tags': [], 'tests': [test]}],
            'left_out': [{'id': 'PROOF-2', 'tags': ['slow'],
                          'tests': [slow]}]}],
        'files': ['tests/test_cart.py']}


# purlin: listing PROOF-14
def test_files_are_the_test_files_of_the_listed_proofs_each_once(two):
    add(two, 'stock')
    write(two, 'tests/test_login.py', marked('login') + marked('stock', 1))
    commit(two)
    found = data_of(two)
    assert len(found['features']) == 3
    assert found['files'] == sorted({
        test['file'] for entry in found['features']
        for proof in entry['proofs'] for test in proof['tests']})
    assert found['files'] == ['tests/test_export.py', 'tests/test_login.py',
                              'tests/test_stock.py']


# purlin: listing PROOF-15
def test_every_path_is_from_the_git_top_folder(tmp_path):
    top = tmp_path / 'repo'
    inner = project(top / 'services' / 'billing')
    shutil.rmtree(os.path.join(inner, '.git'))
    git(top, 'init', '-q', '-b', 'main')
    found = data_of(inner)
    assert found['files'] == ['services/billing/tests/test_export.py',
                              'services/billing/tests/test_login.py']
    assert {test['file'] for entry in found['features']
            for proof in entry['proofs'] for test in proof['tests']} \
        == set(found['files'])


# ---------------------------------------------------------------------------
# --against
# ---------------------------------------------------------------------------

def base7(root):
    return git(root, 'merge-base', 'HEAD', 'main')[:7]


# purlin: listing PROOF-16
def test_a_changed_scope_file_lists_its_feature_alone(branch):
    write(branch, 'src/login.py', 'VALUE = 2\n')
    commit(branch)
    found = lines_of(branch, '--against', 'main')
    assert found == [
        'login: code changed since %s. PROOF-1, PROOF-2 in '
        'tests/test_login.py.' % base7(branch),
        'Listed 1 of 2 features: 2 proofs in 1 test file. Nothing was run. '
        'Run purlin:test login to run them.']


# purlin: listing PROOF-17
def test_an_unrelated_change_lists_nothing(branch):
    write(branch, 'README.md', 'Another line.\n')
    commit(branch)
    assert lines_of(branch, '--against', 'main') == [
        NONE_CHANGED, 'Listed 0 of 2 features. Nothing was run.']


# purlin: listing PROOF-18
def test_an_untracked_test_file_with_a_marker_is_seen(branch):
    write(branch, 'tests/test_extra.py',
          '# purlin: login PROOF-2\ndef test_extra():\n    pass\n')
    (entry,) = data_of(branch, '--against', 'main')['features']
    assert entry['name'] == 'login'
    assert entry['reason'] == 'tests changed since %s' % base7(branch)


# purlin: listing PROOF-19
def test_an_uncommitted_spec_edit_is_seen(branch):
    write(branch, 'specs/a/export.md', spec('export', proofs=3))
    (entry,) = data_of(branch, '--against', 'main')['features']
    assert entry['name'] == 'export'
    assert entry['reason'] == 'spec changed since %s' % base7(branch)


# purlin: listing PROOF-20
def test_a_glob_reaches_a_deleted_file_and_stops_at_its_folder(tmp_path):
    root = project(tmp_path / 'project', names=())
    add(root, 'deep', scope='src/**/*.py')
    add(root, 'flat', scope='src/*.py')
    write(root, 'src/deep/a.py', 'VALUE = 1\n')
    write(root, 'src/deep/b.py', 'VALUE = 1\n')
    commit(root)
    git(root, 'checkout', '-q', '-b', 'feature')
    git(root, 'rm', '-q', 'src/deep/a.py')
    commit(root)
    assert listed(root, '--against', 'main') == ['deep']
    write(root, 'src/deep/b.py', 'VALUE = 2\n')
    assert listed(root, '--against', 'main') == ['deep']
    write(root, 'src/flat.py', 'VALUE = 2\n')
    assert listed(root, '--against', 'main') == ['deep', 'flat']


# purlin: listing PROOF-21
def test_an_anchor_is_listed_for_any_file_but_a_record(tmp_path):
    root = project(tmp_path / 'project')
    add_anchor(root)
    commit(root)
    git(root, 'checkout', '-q', '-b', 'feature')
    write(root, '.purlin/evidence/local/login.json', '{}\n')
    write(root, '.purlin/config.json', json.dumps(
        {'version': PURLIN_VERSION, 'runs': 5,
         'tests': [suites.pytest_suite()]}))
    write(root, '.claude/rules/purlin.md', 'Another wording.\n')
    assert listed(root, '--against', 'main') == []
    write(root, 'README.md', 'Another line.\n')
    assert listed(root, '--against', 'main') == ['house']


# purlin: listing PROOF-22
@pytest.mark.skipif(os.name == 'nt', reason='the logging git is a sh script')
def test_no_history_hashing_or_network_is_asked_of_git(branch, tmp_path):
    folder = tmp_path / 'bin'
    write(folder, 'git', test_status_speed.LOGGING_GIT)
    os.chmod(str(folder / 'git'), 0o755)
    log = tmp_path / 'log'
    write(branch, 'src/login.py', 'VALUE = 2\n')
    found = lines_of(branch, '--against', 'main', env=dict(
        os.environ, PATH=str(folder) + os.pathsep + os.environ['PATH'],
        PURLIN_GIT_LOG=str(log), REAL_GIT=shutil.which('git')))
    assert found[0].startswith('login: ')
    asked = {test_status_speed._subcommand(line[4:].split())[0]
             for line in log.read_text(encoding='utf-8').splitlines()
             if line.startswith('git ')}
    assert {'diff', 'merge-base'} <= asked
    assert not asked & {'blame', 'log', 'fetch', 'ls-remote', 'hash-object'}


# purlin: listing PROOF-23
def test_no_evidence_is_read(branch):
    write(branch, 'src/login.py', 'VALUE = 2\n')
    before = run(branch, '--list', '--against', 'main')
    write(branch, '.purlin/evidence/local/login.json', '{ not json')
    after = run(branch, '--list', '--against', 'main')
    assert (after.stdout, after.stderr) == (before.stdout, before.stderr)
    assert before.stdout.startswith('login: ')


# purlin: listing PROOF-24
def test_with_no_ref_the_default_branch_is_the_one_compared_with(two,
                                                                 tmp_path):
    clone = str(tmp_path / 'clone')
    git(two, 'clone', '-q', two, clone)
    write(clone, 'src/login.py', 'VALUE = 2\n')
    bare = data_of(clone, '--against')
    assert bare == data_of(clone, '--against', 'origin/main')
    assert bare['against'] == {'ref': 'origin/main',
                               'merge_base': git(clone, 'rev-parse', 'HEAD')}
    assert [entry['name'] for entry in bare['features']] == ['login']


# purlin: listing PROOF-25
def test_with_no_branch_to_compare_with_it_says_so_and_fails(two):
    (line,) = lines_of(two, '--against', code=1)
    assert 'o branch to compare with' in line
    done = run(two, '--list', '--json', '--against')
    assert done.returncode == 1
    assert done.stderr.strip() == line
    assert done.stdout == ''


# purlin: listing PROOF-36
def test_a_command_the_branch_changed_lists_what_it_runs(branch):
    base = git(branch, 'rev-parse', '--short=7', 'main')
    command(branch, rename='unit', more={
        'name': 'shell', 'run': 'bash {files}', 'report': None,
        'format': 'exit', 'files': ['**/*.test.sh']})
    commit(branch)
    assert lines_of(branch, '--against', 'main')[0] == NONE_CHANGED
    command(branch, add=' -v')
    commit(branch)
    found = lines_of(branch, '--against', 'main')
    assert [line.split('. ')[0] for line in found[:-1]] == [
        '%s: test command changed since %s' % (name, base)
        for name in ('export', 'login')], found


# purlin: listing PROOF-37
def test_a_test_file_the_branch_removed_lists_its_feature(branch):
    base = git(branch, 'rev-parse', '--short=7', 'main')
    git(branch, 'mv', 'tests/test_login.py', 'tests/test_signin.py')
    commit(branch)
    line = lines_of(branch, '--against', 'main')[0]
    assert line == (
        'login: tests changed since %s; a test file was removed since %s. '
        'PROOF-1, PROOF-2 in tests/test_signin.py.' % (base, base))
    git(branch, 'rm', '-q', 'tests/test_signin.py')
    commit(branch)
    found = lines_of(branch, '--against', 'main')
    assert found[0] == ('login: a test file was removed since %s. It has no '
                        'marked test.' % base)
    assert found[1].startswith('Listed 1 of 2 features: ')


# purlin: listing PROOF-38
def test_a_comment_the_branch_took_out_lists_its_feature(two):
    shared = marked('export', 1) + '# purlin: login PROOF-2\n'
    write(two, 'tests/test_shared.py', shared + 'def test_both():\n    pass\n')
    commit(two)
    git(two, 'checkout', '-q', '-b', 'feature')
    write(two, 'tests/test_shared.py',
          marked('export', 1) + 'def test_both():\n    pass\n')
    commit(two)
    base = git(two, 'rev-parse', '--short=7', 'main')
    found = lines_of(two, '--against', 'main')
    assert [line.split('. ')[0] for line in found[:-1]] == [
        '%s: tests changed since %s' % (name, base)
        for name in ('export', 'login')], found


# purlin: listing PROOF-39
def test_a_helper_no_scope_names_is_not_seen(branch):
    write(branch, 'tests/conftest.py', 'raise RuntimeError\n')
    commit(branch)
    assert lines_of(branch, '--against', 'main')[0] == NONE_CHANGED


# purlin: listing PROOF-40
def test_the_last_line_s_command_can_be_pasted(tmp_path, mono):
    names = ['a%d' % number for number in range(5)]
    root = project(tmp_path / 'project', names=names)
    git(root, 'checkout', '-q', '-b', 'feature')
    for name in names:
        write(root, 'src/%s.py' % name, 'VALUE = 2\n')
    last = lines_of(root, '--against', 'main')[-1]
    assert last.endswith(' Run purlin:test a0 a1 a2 a3 a4 to run them.'), last
    given = [word for name in names for word in ('--feature', name)]
    assert 'Ran pytest on 5 features.' in ran(root, *given)
    git(mono.top, 'checkout', '-q', '-b', 'feature')
    for folder, name in (('a', 'alpha'), ('b', 'beta')):
        mono.write('components/%s' % folder, 'src/%s.py' % name,
                   'def one():\n    return 1\n')
    mono.commit()
    last = lines_of(mono.top, '--all-projects', '--against', 'main')[-1]
    assert ' purlin:test a:alpha and purlin:test b:beta and ' in last, last


# purlin: listing PROOF-26
def test_a_ref_this_clone_lacks_is_named_and_exits_1(two):
    assert lines_of(two, '--against', 'origin/nope', code=1) == [
        'origin/nope: not found. Run git fetch.']


# ---------------------------------------------------------------------------
# Every project
# ---------------------------------------------------------------------------

# purlin: listing PROOF-27
def test_one_call_compares_every_project_with_one_merge_base(mono):
    git(mono.top, 'checkout', '-q', '-b', 'feature')
    # The root's anchor covers the files of `b` too.
    mono.write('components/b', 'src/beta.py', 'def one():\n    return 1\n')
    mono.commit()
    found = lines_of(mono.top, '--all-projects', '--against', 'main')
    assert [line.split(': ')[0] for line in found[:-1]] == ['b:beta',
                                                            'security']
    assert found[0].endswith(' in components/b/tests/test_beta.py.')
    assert found[-1].startswith('Listed 2 of 5 features: 3 proofs in 2 test '
                                'files. Nothing was run. ')


# purlin: listing PROOF-28
def test_every_project_is_listed_deepest_first_then_here(mono):
    found = lines_of(mono.top, '--all-projects')
    assert [line.split(': ')[0] for line in found[:-1]] == [
        'sub:gamma', 'a:alpha', 'b:beta', 'integration', 'security']
    assert found[-1] == (
        'Listed 5 of 5 features: 9 proofs in 5 test files. Nothing was run. '
        'Run purlin:test --all-projects to run them.')


# ---------------------------------------------------------------------------
# What stops it, and what it cannot go with
# ---------------------------------------------------------------------------

# purlin: listing PROOF-29
def test_with_no_settings_file_it_stops_as_a_run_does(tmp_path):
    line = ('No .purlin/config.json here, so nothing ran. Run purlin:init to '
            'write it.')
    assert lines_of(tmp_path, code=1) == [line]
    done = run(tmp_path, '--list', '--json')
    assert (done.returncode, done.stdout, done.stderr.strip()) == (1, '', line)


# purlin: listing PROOF-30
def test_with_no_test_command_it_suggests_one_and_asks_nothing(two):
    write(two, 'pytest.ini', '[pytest]\n')
    write(two, '.purlin/config.json', json.dumps(
        {'version': PURLIN_VERSION, 'tests': []}))
    before = every_file(two)
    found = lines_of(two, code=1)
    assert found[0] == ('No test command is set in .purlin/config.json, so '
                        'nothing ran.')
    assert any(line.startswith('Suggested tests setting: ') for line in found)
    assert not any('[y/N]' in line for line in found)
    assert every_file(two) == before


# purlin: listing PROOF-31
def test_a_flag_of_a_run_is_refused_beside_list(two):
    for flag in ('--commit', '--clean', '--write-tests', '--audit', '--ci'):
        done = run(two, '--list', flag)
        assert done.returncode == 2, flag
        assert done.stderr.splitlines()[0] == (
            'purlin: --list starts nothing and writes nothing; it cannot run '
            'with %s.' % flag)


# purlin: listing PROOF-32
def test_against_names_the_features_itself_and_json_needs_list(two):
    done = run(two, '--list', '--against', 'main', '--all')
    assert done.returncode == 2
    assert done.stderr.splitlines()[0] == (
        'purlin: --against lists what the branch changed; it cannot run with '
        '--all.')
    done = run(two, '--test', '--json')
    assert done.returncode == 2
    assert done.stderr.splitlines()[0] == 'purlin: --json goes with --list.'


# ---------------------------------------------------------------------------
# What a listing reads of the last status
# ---------------------------------------------------------------------------

def _listing_here(root, *args):
    """`(what --list prints, the folders it built a payload for)`, asked in
    this process."""
    import contextlib
    import io
    import purlin_run
    from purlin import payload
    built, out, real = [], io.StringIO(), payload.build_payload

    def counting(folder, *more, **named):
        built.append(os.path.relpath(os.path.realpath(folder),
                                     os.path.realpath(root)))
        return real(folder, *more, **named)
    payload.build_payload = counting
    try:
        with contextlib.redirect_stdout(out):
            code = purlin_run.main(['--project-root', root, '--list']
                                   + list(args))
    finally:
        payload.build_payload = real
    assert code == 0, out.getvalue()
    return out.getvalue(), sorted(path.replace(os.sep, '/')
                                  for path in built)


# purlin: listing PROOF-41
def test_a_project_the_last_status_found_met_is_not_built(mono, monkeypatch):
    done = mono.run('', '--test', '--all', '--commit', '--all-projects')
    assert done.returncode == 0, done.stdout + done.stderr
    for rel in ('components/b/sub', 'components/b', 'components/a', ''):
        assert mono.status(rel).returncode == 0
    plain, every = ('--all-projects',), ('--all', '--all-projects')
    kept = [_listing_here(mono.top, *args) for args in (plain, every)]
    assert [built for _said, built in kept] == [['.'], ['.']]
    mono.write('components/a', 'notes.txt', 'x\n')
    changed = _listing_here(mono.top, *plain)
    assert changed[1] == ['.', 'components/a']
    monkeypatch.setenv('PURLIN_NO_CACHE', '1')
    assert _listing_here(mono.top, *plain)[0] == changed[0]
    mono.remove('components/a', 'notes.txt')
    assert [_listing_here(mono.top, *args)[0] for args in (plain, every)] \
        == [said for said, _built in kept]


# purlin: listing PROOF-42
def test_the_questions_asked_of_git_do_not_grow_with_the_features(tmp_path):
    started = []
    for count in (3, 12):
        root = project(tmp_path / str(count),
                       ['feat%02d' % n for n in range(count)])
        ran(root, '--all', '--commit')
        log = str(tmp_path / ('%d.trace' % count))
        lines_of(root, '--all', env=dict(os.environ, GIT_TRACE2_EVENT=log))
        with open(log, encoding='utf-8') as handle:
            started.append(sum(json.loads(line)['event'] == 'cmd_name'
                               for line in handle))
    assert started[0] == started[1], started


# purlin: listing PROOF-43
def test_a_scope_entry_reaches_what_git_lists(mono):
    from purlin import fingerprint, projects
    entries = ('src', 'src/', 'src/login.py', 'src/lo', './src', 'src/*.py',
               'gone.py')
    for rel in ('', 'components/a'):
        for path in ('src/login.py', 'src/deep/x.py', 'src-more/y.py',
                     'gone.py'):
            mono.write(rel, path, 'x = 1\n')
    mono.commit('feat: files')
    for rel in ('', 'components/a'):
        mono.remove(rel, 'gone.py')
        root = mono.path(rel)
        prunes = projects.prune_dirs(root)
        read = projects.snapshot(lambda: {
            entry: sorted(fingerprint._entry_files(root, entry, prunes))
            for entry in entries})()
        assert read == {entry: sorted(projects.keep_own(git(
            root, 'ls-files', '-z', '--', fingerprint.pathspec(entry)
            ).split('\0')[:-1], prunes))
            for entry in entries}, rel
        assert read['src/lo'] == [] and read['gone.py'] == ['gone.py']
        assert len(read['src']) == 3, read
