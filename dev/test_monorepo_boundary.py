"""Tests for the boundary between projects in one repository.

`references/projects.md` is the behaviour. Each test builds the repository
of `dev/monorepo_project.py`: the root, `components/a`, `components/b` and
`components/b/sub`, each a project with its own spec, source and marked
tests. The proofs are in `specs/mcp/projects.md`, `specs/mcp/evidence.md`,
`specs/mcp/specs.md`, `specs/run/reports.md`, `specs/mcp/config_engine.md`
and `specs/mcp/server.md`.
"""

import json
import os
import shutil
import sys

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
for _path in (DEV, os.path.join(ROOT, 'scripts', 'mcp'),
              os.path.join(ROOT, 'scripts', 'init'),
              os.path.join(ROOT, 'scripts', 'review')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import config_engine  # noqa: E402
import monorepo_project  # noqa: E402
import suites  # noqa: E402
from monorepo_project import Monorepo  # noqa: E402
from purlin import fingerprint  # noqa: E402
from purlin import frameworks  # noqa: E402
from purlin import markers  # noqa: E402
from purlin import project as project_module  # noqa: E402
from purlin import projects  # noqa: E402
from purlin import server  # noqa: E402
from purlin import specs  # noqa: E402
from purlin import status  # noqa: E402

CHILDREN = ['components/a', 'components/b']
EVERY_TEST_FILE = ['**/tests/test_*.py']


@pytest.fixture
def repo(tmp_path):
    made = Monorepo(str(tmp_path / 'repo'))
    yield made
    made.close()


def _wide_root(repo):
    """Give the root a suite whose globs match every project's test files,
    so a walk that is not pruned reaches the children's tests."""
    config = monorepo_project.config()
    config['tests'] = [suites.pytest_suite(files=EVERY_TEST_FILE)]
    repo.write('', '.purlin/config.json', json.dumps(config))
    repo.commit('chore: a wide suite at the root')


def _rel(repo, folders):
    return [os.path.relpath(folder, repo.top).replace(os.sep, '/')
            for folder in folders]


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------

# purlin: projects PROOF-21
def test_the_root_reads_its_own_files_alone(repo):
    _wide_root(repo)
    assert _rel(repo, projects.children(repo.top)) == CHILDREN
    found = markers.scan(repo.top)
    assert sorted(found) == ['tests/test_integration.py',
                             'tests/test_security.py']
    data = repo.payload()
    assert [line for line in data['warnings'] if 'test comment' in line] == []
    before = repo.fingerprint('', 'integration')
    repo.write('components/a', 'src/alpha.py', '# changed\n')
    repo.commit('chore: a child changes')
    assert repo.fingerprint('', 'integration') == before


# purlin: projects PROOF-4
def test_a_new_project_is_found_with_nothing_wired(repo):
    repo.add_project('services/c', 'c', 'delta')
    assert _rel(repo, projects.children(repo.top)) == CHILDREN + [
        'services/c']
    _wide_root(repo)
    # `_wide_root` committed `services/c`, so its test file is tracked and
    # the root's suite matches it; the root reads no marker from it.
    assert 'services/c/tests/test_delta.py' not in markers.scan(repo.top)
    index = fingerprint.marker_index(repo.top)
    assert 'delta' not in index
    assert not [path for paths in index.values() for path in paths
                if path.startswith('services/')]
    assert 'services/c/tests/test_delta.py' not in markers.scan(
        repo.top, by_git=True)


# purlin: projects PROOF-4
def test_a_child_without_its_settings_folds_back(repo):
    _wide_root(repo)
    before = repo.fingerprint('', 'security')
    shutil.rmtree(repo.path('components/a', '.purlin'))
    repo.commit('chore: components/a is no project')
    assert _rel(repo, projects.children(repo.top)) == ['components/b']
    assert 'components/a/tests/test_alpha.py' in markers.scan(repo.top)
    assert 'components/a/src/alpha.py' in fingerprint.expand_scope(
        repo.top, ['**/*.py'])[0]
    assert repo.fingerprint('', 'security') != before


# purlin: projects PROOF-4
def test_settings_in_the_records_mark_no_project(repo):
    repo.write('', '.purlin/evidence/package/1.0.outputs/x/input/project/'
               '.purlin/config.json', '{}\n')
    repo.write('components/a', '.purlin/runtime/copy/.purlin/config.json',
               '{}\n')
    repo.commit('chore: records holding settings')
    assert _rel(repo, projects.descendants(repo.top)) == [
        'components/a', 'components/b', 'components/b/sub']


# ---------------------------------------------------------------------------
# Every walk of a project's files leaves the projects below out
# ---------------------------------------------------------------------------

# purlin: projects PROOF-25
def test_the_test_files_from_disk_leave_the_children_out(repo):
    suite = markers.read_suites(repo.top, {'tests': [
        suites.pytest_suite(files=EVERY_TEST_FILE)]})[0]
    repo.write('components/a', 'tests/test_new.py', 'def test_x():\n    pass\n')
    found = markers.test_files(repo.top, suite)
    assert sorted(found) == ['tests/test_integration.py',
                             'tests/test_security.py']


# purlin: projects PROOF-26
def test_the_test_files_git_lists_leave_the_children_out(repo):
    suite = markers.read_suites(repo.top, {'tests': [
        suites.pytest_suite(files=EVERY_TEST_FILE)]})[0]
    assert sorted(markers.test_files(repo.top, suite, by_git=True)) == [
        'tests/test_integration.py', 'tests/test_security.py']
    unset = markers.test_files(repo.top, [])
    assert 'tests/test_security.py' in unset
    assert not [path for path in unset if path.startswith('components/')]


# purlin: projects PROOF-27
def test_frameworks_are_read_from_the_project_alone(repo):
    repo.write('components/a', 'go.mod', 'module a\n')
    repo.write('components/a', 'x_test.go', 'package a\n')
    repo.write('components/b', 'checks/run.test.sh', 'exit 0\n')
    repo.write('', 'go.mod', 'module root\n')
    found = frameworks.detect_frameworks(repo.top)
    assert 'go' not in found and 'shell' not in found, found
    repo.write('', 'x_test.go', 'package root\n')
    assert 'go' in frameworks.detect_frameworks(repo.top)


# purlin: projects PROOF-28
def test_code_in_a_child_is_not_the_roots(tmp_path):
    made = Monorepo(str(tmp_path / 'bare'), projects=['', 'components/a'])
    shutil.rmtree(os.path.join(made.top, 'specs'))
    shutil.rmtree(os.path.join(made.top, 'src'))
    shutil.rmtree(os.path.join(made.top, 'tests'))
    made.commit('chore: the root holds no code')
    assert status.no_spec_lines(made.top)[1].endswith(
        'purlin:spec <name> to write the first spec.')
    made.write('', 'tools/x.py', 'x = 1\n')
    assert 'spec-from-code' in status.no_spec_lines(made.top)[1]


# purlin: projects PROOF-29
def test_old_markers_in_a_child_are_the_childs(repo):
    old = ('import pytest\n\n\n@pytest.mark.proof("alpha", "PROOF-1b", '
           '"RULE-1")\ndef test_old():\n    pass\n')
    repo.write('components/a', 'tests/test_old.py', old)
    repo.commit('test: an old marker in a child')
    assert status.old_markers(repo.top) == []
    assert [entry[0] for entry in status.old_markers(
        repo.path('components/a'))] == ['tests/test_old.py']


# purlin: projects PROOF-30
def test_the_update_walks_leave_the_children_out(repo):
    import update
    repo.write('components/a', 'tests/test_old.py', 'x = 1\n')
    repo.write('components/a', 'conftest.py',
               'pytest_plugins = ["pytest_purlin"]\n')
    repo.write('components/a', 'specs/core/alpha.proofs-unit.json', '{}\n')
    repo.write('', 'conftest.py', 'pytest_plugins = ["pytest_purlin"]\n')
    assert 'components/a/tests/test_old.py' not in update._test_files(
        repo.top)
    assert 'tests/test_integration.py' in update._test_files(repo.top)
    assert update._conftests(repo.top) == ['conftest.py']
    assert update._files_under(repo.top, 'components', ('*.json',)) == []
    assert update._files_under(repo.path('components/a'), 'specs',
                               ('*.json',)) == [
        'specs/core/alpha.proofs-unit.json']


# purlin: projects PROOF-31
def test_the_helper_search_reads_the_projects_own_files(repo):
    import plain_checks
    repo.write('components/a', 'tests/helpers.py', 'def check():\n'
               '    assert True\n')
    found = plain_checks._list_files(repo.top)
    assert not [path for path in found if path.startswith('components/')]
    assert 'tests/test_integration.py' in found
    assert not plain_checks._helper_elsewhere_asserts(
        repo.top, 'tests/test_integration.py', 'Python', ['check'])
    repo.write('', 'tests/helpers.py', 'def check():\n    assert True\n')
    assert plain_checks._helper_elsewhere_asserts(
        repo.top, 'tests/test_integration.py', 'Python', ['check'])


# ---------------------------------------------------------------------------
# Names
# ---------------------------------------------------------------------------

# purlin: projects PROOF-32
def test_two_children_with_one_name_are_warned(repo):
    line = ('a: project name used twice. components/a and components/b '
            'both carry it. Change "name" in one .purlin/config.json.')
    assert projects.name_warnings(repo.top) == []
    assert 'project name used twice' not in repo.status('').stdout
    repo.write('components/b', '.purlin/config.json',
               json.dumps(monorepo_project.config('a')))
    assert [str(warned) for warned in projects.name_warnings(repo.top)] == [
        line]
    assert line in repo.payload()['warnings']
    # The root's status text prints the warning as that exact line, once.
    printed = repo.status('').stdout.splitlines()
    assert printed.count(line) == 1, printed
    assert [shown for shown in printed
            if 'project name used twice' in shown] == [line]


# purlin: projects PROOF-33
def test_a_name_that_is_no_name_is_not_used(repo):
    repo.write('components/a', '.purlin/config.json',
               json.dumps(monorepo_project.config('a b/c')))
    assert projects.project_label(repo.path('components/a')) == \
        'components/a'
    # The root's row for the project carries that label, in the dashboard
    # data and in the status text, and the name `a b/c` labels nothing.
    rows = {row['path']: row['name'] for row in repo.payload()['projects']}
    assert rows['components/a'] == 'components/a'
    assert 'a b/c' not in rows.values()
    printed = repo.status('').stdout
    assert 'a b/c' not in printed
    assert [line.split()[:2] for line in printed.splitlines()
            if line.split()[1:2] == ['components/a']
            or line.split()[:1] == ['components/a']] == [
                ['components/a', 'not']]


# ---------------------------------------------------------------------------
# Routing a spec name
# ---------------------------------------------------------------------------

# purlin: projects PROOF-34
def test_a_name_one_child_holds_goes_there(repo):
    assert projects.route(repo.top, 'gamma') == (
        repo.path('components/b/sub'), 'gamma')
    assert projects.route(repo.top, 'integration') == (repo.top,
                                                       'integration')
    assert projects.route(repo.top, 'nothing') == (repo.top, 'nothing')
    done = repo.status('', '--spec', 'gamma')
    assert done.stdout.splitlines()[:2] == [
        'gamma is in the project components/b/sub.',
        'specs/core/gamma.md: 2 rules'], done.stdout


# purlin: projects PROOF-35
def test_a_name_two_children_hold_is_refused(repo):
    repo.write('components/a', 'specs/core/beta.md',
               monorepo_project.spec('beta', 'src/alpha.py'))
    line = ('beta: spec name in several projects. components/a and '
            'components/b each have one. Name it as a:beta or b:beta.')
    with pytest.raises(projects.RouteError) as raised:
        projects.route(repo.top, 'beta')
    assert str(raised.value) == line
    done = repo.status('', '--spec', 'beta')
    assert (done.returncode, done.stdout) == (1, line + '\n')


# purlin: projects PROOF-36
def test_a_qualified_name_names_the_project(repo):
    repo.write('components/a', 'specs/core/beta.md',
               monorepo_project.spec('beta', 'src/alpha.py'))
    for given in ('a:beta', 'components/a:beta'):
        assert projects.route(repo.top, given) == (
            repo.path('components/a'), 'beta')
    assert projects.route(repo.path('components/b'), 'sub:gamma') == (
        repo.path('components/b/sub'), 'gamma')
    with pytest.raises(projects.RouteError) as raised:
        projects.route(repo.top, 'nowhere:beta')
    assert str(raised.value) == (
        'nowhere: no project below this one has that name or path. Run '
        'purlin:status to see the projects.')


# ---------------------------------------------------------------------------
# A folder that is no project
# ---------------------------------------------------------------------------

NO_PROJECT = ('No Purlin project here. 2 projects below: components/a, '
              'components/b. Run purlin:init here to see them together.')


# purlin: projects PROOF-37
def test_a_folder_above_projects_names_them(repo):
    os.remove(repo.path('', '.purlin/config.json'))
    assert projects.no_project_here(repo.top) == NO_PROJECT
    done = repo.status('')
    assert (done.returncode, done.stdout) == (1, NO_PROJECT + '\n')
    answer = server.handle_request({
        'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
        'params': {'name': 'sync_status',
                   'arguments': {'project_root': repo.top}}})
    assert answer['result']['content'][0]['text'] == NO_PROJECT
    assert not os.path.exists(repo.path('', 'purlin-report.html'))


# purlin: projects PROOF-38
def test_an_empty_folder_still_reads_no_project_root(tmp_path):
    folder = str(tmp_path / 'empty')
    os.makedirs(folder)
    assert project_module.refusal(folder, folder) == (
        'No Purlin project root at %s: .purlin/config.json is not there. '
        'Run purlin:init.' % folder)


# ---------------------------------------------------------------------------
# Scope across projects
# ---------------------------------------------------------------------------

# purlin: specs PROOF-44
def test_a_scope_into_a_child_is_warned_and_dropped(repo):
    repo.write('', 'specs/flows/reach.md', monorepo_project.spec(
        'reach', 'components/a/src/alpha.py, src/integration.py'))
    repo.commit('spec(reach): reaches into a child')
    lines = [str(line) for line in specs.spec_mistakes(
        repo.top, specs.scan_specs(repo.top))]
    assert lines == [
        'reach: scope reaches into another project. '
        'components/a/src/alpha.py is in the project at components/a; its '
        "files are that project's. Run purlin:spec reach."]
    assert fingerprint.expand_scope(
        repo.top, ['components/a/src/alpha.py', 'src/integration.py']) == (
            ['src/integration.py'], [])


# purlin: specs PROOF-45
def test_a_shared_path_in_a_sibling_is_refused(repo):
    child = repo.path('components/a')
    repo.write('components/a', 'specs/core/shared.md', monorepo_project.spec(
        'shared', 'src/alpha.py, /components/b/src/**'))
    repo.commit('spec(shared): reaches into a sibling')
    lines = [str(line) for line in specs.spec_mistakes(
        child, specs.scan_specs(child))]
    assert lines == [
        'shared: scope reaches into another project. /components/b/src/** '
        "is in the project at components/b; its files are that project's. "
        'Run purlin:spec shared.']
    before = repo.fingerprint('components/a', 'shared')['code']
    repo.write('components/b', 'src/beta.py', '# changed\n')
    repo.commit('chore: the sibling changes')
    assert repo.fingerprint('components/a', 'shared')['code'] == before


# purlin: specs PROOF-46
def test_a_shared_path_no_project_owns_is_read(tmp_path):
    made = Monorepo(str(tmp_path / 'libs'),
                    projects=['components/a', 'components/b'])
    made.write('', 'libs/common/util.py', 'x = 1\n')
    made.write('components/a', 'specs/core/shared.md', monorepo_project.spec(
        'shared', 'src/alpha.py, /libs/common/**'))
    made.commit('spec(shared): shared code')
    child = made.path('components/a')
    # No warning at all names the spec's scope or `/libs/common/**`.
    lines = [str(line) for line in specs.spec_mistakes(
        child, specs.scan_specs(child))]
    assert lines == []
    # The scope as read from the spec reaches the shared file.
    scope = specs.scan_specs(child)['shared']['scope']
    assert scope == ['src/alpha.py', '/libs/common/**']
    files, missing = fingerprint.expand_scope(child, scope)
    assert sorted(files) == ['../../libs/common/util.py', 'src/alpha.py']
    assert missing == []


# purlin: specs PROOF-47
def test_nested_project_specs_are_not_the_parents(repo):
    repo.write('', 'specs/vendor/lib/.purlin/config.json', '{}\n')
    repo.write('', 'specs/vendor/lib/specs/core/vendored.md',
               monorepo_project.spec('vendored', 'src/v.py'))
    assert 'vendored' not in specs.scan_specs(repo.top)
    assert 'integration' in specs.scan_specs(repo.top)


# ---------------------------------------------------------------------------
# The fingerprint
# ---------------------------------------------------------------------------

# purlin: evidence PROOF-102
def test_a_features_code_part_leaves_the_children_out(repo):
    repo.write('', 'specs/flows/integration.md', monorepo_project.spec(
        'integration', '**/*.py'))
    repo.commit('spec(integration): every Python file')
    files = fingerprint.expand_scope(repo.top, ['**/*.py'])[0]
    assert not [path for path in files if path.startswith('components/')]
    before = repo.fingerprint('', 'integration')['code']
    repo.write('components/b/sub', 'src/gamma.py', '# changed\n')
    repo.commit('chore: a grandchild changes')
    assert repo.fingerprint('', 'integration')['code'] == before


# purlin: evidence PROOF-103
def test_an_anchor_covers_the_children_less_their_records(repo):
    files = fingerprint.project_files(repo.top)
    assert 'components/b/sub/src/gamma.py' in files
    repo.write('components/a', '.purlin/evidence/local/alpha.json', '{}\n')
    repo.commit('purlin: evidence at abc1234')
    before = repo.fingerprint('', 'security')['code']
    assert not [path for path in fingerprint.project_files(repo.top)
                if '.purlin/evidence/' in path]
    repo.write('components/a', '.purlin/evidence/local/alpha.json',
               '{"a": 1}\n')
    repo.commit('purlin: evidence at def5678')
    assert repo.fingerprint('', 'security')['code'] == before
    repo.write('components/a', 'src/alpha.py', '# changed\n')
    assert repo.fingerprint('', 'security')['code'] != before


# purlin: evidence PROOF-104
def test_a_shared_path_counts_in_the_code_part(tmp_path):
    made = Monorepo(str(tmp_path / 'libs'), projects=['', 'components/a'])
    made.write('', 'libs/common/util.py', 'x = 1\n')
    made.write('components/a', 'specs/core/alpha.md', monorepo_project.spec(
        'alpha', 'src/alpha.py, /libs/common/**'))
    made.commit('spec(alpha): shared code')
    before = made.fingerprint('components/a', 'alpha')['code']
    made.write('', 'libs/common/util.py', 'x = 2\n')
    made.commit('chore: the shared code changes')
    assert made.fingerprint('components/a', 'alpha')['code'] != before


# purlin: evidence PROOF-105
def test_an_untracked_file_in_a_child_selects_nothing_above(repo):
    repo.write('', 'specs/flows/integration.md', monorepo_project.spec(
        'integration', '**/*.py'))
    repo.commit('spec(integration): every Python file')
    before = repo.fingerprint('', 'integration')
    repo.write('components/a', 'src/new.py', 'y = 1\n')
    assert repo.fingerprint('', 'integration') == before
    assert fingerprint.beside_tests(repo.top, 'integration') == []
    repo.write('', 'src/new.py', 'y = 1\n')
    assert fingerprint.differing_parts(
        before, repo.fingerprint('', 'integration')) == ['code']


# ---------------------------------------------------------------------------
# A marker naming an ancestor's anchor
# ---------------------------------------------------------------------------

# purlin: reports PROOF-140
def test_a_marker_naming_the_roots_anchor_is_sent_there(repo):
    child = repo.path('components/b/sub')
    repo.write('components/b/sub', 'tests/test_sec.py',
               '# purlin: security PROOF-1\ndef test_x():\n    pass\n')
    found = markers.marker_problems(markers.scan(child),
                                    specs.scan_specs(child), child)
    assert [str(line) for line in found] == [
        'security PROOF-1: test comment to correct. security is an anchor '
        'of the project at the root; its tests belong there. Run '
        'purlin:build.']
    repo.write('components/b/sub', 'tests/test_sec.py',
               '# purlin: elsewhere PROOF-1\ndef test_x():\n    pass\n')
    assert [str(line) for line in markers.marker_problems(
        markers.scan(child), specs.scan_specs(child), child)] == [
        'elsewhere PROOF-1: test comment to correct. tests/test_sec.py:1 '
        'names it, and no spec has it. Run purlin:build.']


# ---------------------------------------------------------------------------
# The `name` setting
# ---------------------------------------------------------------------------

# purlin: config_engine PROOF-55
def test_name_is_a_setting():
    assert config_engine.settings_warnings(
        {'version': '1', 'name': 'dashboard', 'tests': []}) == []
    assert [str(line) for line in config_engine.settings_warnings(
        {'version': '1', 'name': 'my app', 'tests': []})] == [
        '.purlin/config.json: setting not read. name is not a name: it '
        'holds letters, digits, ., _ and -, opening on a letter or a digit. '
        'Correct it in the file.']


# purlin: server PROOF-134
# purlin: server PROOF-155
def test_the_configuration_tool_writes_a_name(repo):
    child = repo.path('components/a')
    assert server.handle_purlin_config(
        child, {'action': 'write', 'key': 'name', 'value': 'vision'}) == \
        'name is now "vision"; saved to .purlin/config.json.'
    with open(os.path.join(child, '.purlin', 'config.json'),
              encoding='utf-8') as handle:
        written = json.load(handle)
    assert written['name'] == 'vision' and written['tests']
    path = os.path.join(child, '.purlin', 'config.json')
    with open(path, 'rb') as handle:
        kept = handle.read()
    assert server.handle_purlin_config(
        child, {'action': 'write', 'key': 'name', 'value': 'a/b'}) == (
        '"a/b" is not accepted for name; it takes letters, digits, ., _ '
        'and -, opening on a letter or a digit. Nothing was saved.')
    with open(path, 'rb') as handle:
        assert handle.read() == kept
