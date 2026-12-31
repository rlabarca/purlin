"""Tests for what a status says of the projects above and below it.

`references/projects.md` ("What a project shows", "Caching", "Sparse
checkouts") is the behaviour. Each test reads the repository of
`dev/monorepo_project.py`: the root, `components/a`, `components/b` and
`components/b/sub`. The proofs are in `specs/mcp/summary.md`,
`specs/mcp/states.md` and `specs/mcp/projects.md`.

One repository is built for the module, with each child's own `.gitignore`
as `purlin:init` writes it and the tests of `components/b/sub`,
`components/a` and the root run and committed, `components/b` left not run.
A test that changes it works on a copy.
"""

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
              os.path.join(ROOT, 'scripts', 'run')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import mcp_project  # noqa: E402
import projects_project as built_project  # noqa: E402
import purlin_run  # noqa: E402
import purlin_status  # noqa: E402
import suites  # noqa: E402
from monorepo_project import Monorepo, git  # noqa: E402
from purlin import PURLIN_VERSION  # noqa: E402
from purlin import nested  # noqa: E402
from purlin import payload  # noqa: E402
from purlin import project as project_module  # noqa: E402
from purlin import status  # noqa: E402
from purlin import summary  # noqa: E402

CHILDREN = ('components/a', 'components/b', 'components/b/sub')
PAGE = 'purlin-report.html'


@pytest.fixture(scope='module')
def built(tmp_path_factory):
    made = Monorepo(str(tmp_path_factory.mktemp('built') / 'repo'))
    for rel in CHILDREN:
        made.write(rel, '.gitignore', suites.ignored())
    made.commit('chore: each child ignores what its runs write')
    for rel in ('components/b/sub', 'components/a', ''):
        made.evidence(rel, commit=True)
    yield made
    made.close()


def _copy(built, tmp_path):
    """A copy of the built repository, as a Monorepo of its own."""
    top = str(tmp_path / 'copy')
    shutil.copytree(built.top, top, symlinks=True)
    copy = Monorepo.__new__(Monorepo)
    copy.top, copy._made = top, False
    return copy


@pytest.fixture
def repo(built, tmp_path):
    return _copy(built, tmp_path)


def _text(repo, rel='', every=False):
    return status.sync_status(repo.path(rel), every_project=every)


def _lines(repo, rel=''):
    return _text(repo, rel).splitlines()


def _cells(line):
    return re.split(r'\s{2,}', line.strip())


def _row_line(lines, name):
    return next(line for line in lines if line.startswith(name + '  '))


def _builds(monkeypatch):
    """The folders a payload is built for from now on, by their path from
    nothing: each call to `payload.build_payload`, in order."""
    seen = []
    real = payload.build_payload

    def counting(project_root, *args, **kwargs):
        seen.append(os.path.realpath(project_root))
        return real(project_root, *args, **kwargs)
    monkeypatch.setattr(payload, 'build_payload', counting)
    return seen


def _rel(repo, folders):
    top = os.path.realpath(repo.top)
    return [os.path.relpath(folder, top).replace(os.sep, '/')
            for folder in folders]


def _children_built(repo, monkeypatch):
    """The children the root's status built a payload for."""
    seen = _builds(monkeypatch)
    _text(repo)
    monkeypatch.undo()
    return sorted(rel for rel in _rel(repo, seen) if rel != '.')


def _settle(repo):
    """Each child's status read once, so each holds its summary."""
    for rel in CHILDREN:
        _text(repo, rel)


# ---------------------------------------------------------------------------
# The opening and the project table
# ---------------------------------------------------------------------------

# purlin: summary PROOF-78
def test_the_root_lists_both_children_with_their_cells(repo):
    lines = _lines(repo)
    at = lines.index('Sign-off: not signed')
    assert lines[at + 1] == 'Projects: 2 · 1 met · 0 signed'
    header = next(index for index, line in enumerate(lines)
                  if line.startswith('Project '))
    spec = next(index for index, line in enumerate(lines)
                if line.startswith('Spec '))
    assert header < spec
    assert _cells(lines[header]) == ['Project', 'Tests', 'Sign-off', 'Rules',
                                     'Next']
    a, b = lines[header + 2], lines[header + 3]
    assert _cells(a) == ['a', 'components/a', 'met', 'not signed', '2 of 2',
                         'purlin:sign --project a']
    assert _cells(b) == ['b', 'components/b', 'not met', 'not signed',
                         '0 of 2 · 1 project, 0 not met',
                         '2 rules to test: purlin:test --project b']
    for column in ('Tests', 'Sign-off', 'Rules'):
        assert lines[header].index(column) == a.index(
            _cells(a)[['Tests', 'Sign-off', 'Rules'].index(column) + 2])


# purlin: summary PROOF-78
def test_rows_with_work_left_come_first(monkeypatch, repo):
    signed = {'word': 'signed 1.0.0 at abcdef0', 'version': '1.0.0',
              'commit': 'abcdef0' + '0' * 33, 'since': 0}
    summaries = {'components/a': dict(name='a', path='components/a',
                                      met=True, signoff=signed),
                 'components/b': dict(name='b', path='components/b',
                                      met=False, signoff={})}
    monkeypatch.setattr(nested, 'child_summary', lambda child: summaries[
        _rel(repo, [child])[0]])
    assert [row['name'] for row in nested.rows(repo.top)] == ['b', 'a']
    # Met and not signed at its code is work left too: b, whose next step
    # is `purlin:sign --project b`, still comes before a.
    summaries['components/b'] = dict(summaries['components/b'], met=True)
    assert [row['name'] for row in nested.rows(repo.top)] == ['b', 'a']
    summaries['components/b'] = dict(summaries['components/b'], met=True,
                                     signoff=signed)
    assert [row['name'] for row in nested.rows(repo.top)] == ['a', 'b']


def _fail_sub(repo):
    """Make `components/b/sub`'s RULE-1 test fail, and run it."""
    path = repo.path('components/b/sub', 'tests/test_gamma.py')
    with open(path, encoding='utf-8') as handle:
        text = handle.read()
    repo.write('components/b/sub', 'tests/test_gamma.py',
               text.replace('one() == 1', 'one() == 2'))
    repo.commit('test: gamma fails')
    repo.run('components/b/sub', '--all', '--test', '--commit')


# purlin: summary PROOF-79
def test_a_childs_row_rolls_up_its_own_descendants(repo):
    _fail_sub(repo)
    assert _cells(_row_line(_lines(repo), 'b'))[4] == \
        '0 of 2 · 1 project, 1 not met'
    repo.add_project('components/b/sub/deep', 'deep', 'delta')
    repo.write('components/b/sub/deep', '.gitignore', suites.ignored())
    repo.commit('chore: a project below sub')
    repo.evidence('components/b/sub/deep', commit=True)
    assert _cells(_row_line(_lines(repo), 'b'))[4] == \
        '0 of 2 · 2 projects, 1 not met'


# purlin: summary PROOF-80
def test_a_child_behind_the_plugin_names_its_update(repo):
    path = repo.path('components/a', '.purlin/config.json')
    with open(path, encoding='utf-8') as handle:
        config = json.load(handle)
    config['version'] = '0.9.0'
    repo.write('components/a', '.purlin/config.json', json.dumps(config))
    line = _row_line(_lines(repo), 'a')
    assert line.endswith('→ purlin:init --update --project a')
    row = next(row for row in repo.payload()['projects']
               if row['name'] == 'a')
    assert row['stamp_drift'] is True
    config['version'] = PURLIN_VERSION
    repo.write('components/a', '.purlin/config.json', json.dumps(config))
    assert '→' not in _row_line(_lines(repo), 'a')
    assert next(row for row in repo.payload()['projects']
                if row['name'] == 'a')['stamp_drift'] is False
    for name in ('a', 'b'):
        path = repo.path('components/' + name, '.purlin/config.json')
        with open(path, encoding='utf-8') as handle:
            config = dict(json.load(handle), version='0.9.0')
        repo.write('components/' + name, '.purlin/config.json',
                   json.dumps(config))
    lines = _lines(repo)
    assert '→' not in _row_line(lines, 'a') + _row_line(lines, 'b')
    assert lines.count("2 projects not at this plugin's version: "
                       'purlin:init --update --all-projects') == 1, lines


# purlin: summary PROOF-91
def test_a_child_newer_than_the_plugin_names_no_update(repo):
    path = repo.path('components/a', '.purlin/config.json')
    with open(path, encoding='utf-8') as handle:
        config = json.load(handle)
    repo.write('components/a', '.purlin/config.json',
               json.dumps(dict(config, version='99.0.0')))
    assert 'purlin:init --update' not in _row_line(_lines(repo), 'a')
    assert next(row for row in repo.payload()['projects']
                if row['name'] == 'a')['stamp_drift'] is False


def _row(name, settled):
    signoff = ({'word': 'signed 1.0.0 at abcdef0', 'version': '1.0.0',
                'commit': 'abcdef0' + '0' * 33, 'since': 0} if settled
               else {'word': 'not signed', 'version': None, 'commit': None,
                     'since': None})
    return {'name': name, 'path': 'components/' + name, 'met': settled,
            'signoff': signoff, 'rules': {'total': 2, 'passing': 2},
            'next': None if settled else '2 rules to fix: purlin:build '
            '--project ' + name, 'stamp_drift': False, 'descendants': None}


def _shown(lines):
    return [line.split()[0] for line in lines[2:-1]
            if not line.startswith('─')]


# purlin: summary PROOF-81
def test_more_than_five_children_fold_those_met_and_signed():
    rows = [_row('n%d' % index, False) for index in range(2)] + \
        [_row('s%d' % index, True) for index in range(4)]
    lines = status.project_table({'projects': rows})
    assert _shown(lines[:-1]) == ['n0', 'n1']
    assert lines[-1] == ('4 more projects: met and signed. purlin:status '
                         '--projects lists them.')
    every = status.project_table({'projects': rows}, every=True)
    assert _shown(every) == ['n0', 'n1', 's0', 's1', 's2', 's3']
    assert not any('more projects' in line for line in every)
    five = status.project_table({'projects': rows[1:]})
    assert _shown(five) == ['n1', 's0', 's1', 's2', 's3']
    assert not any('more projects' in line for line in five)


# purlin: summary PROOF-82
def test_the_projects_flag_asks_for_every_row(monkeypatch, repo, capsys):
    asked = []
    monkeypatch.setattr(status, 'sync_status',
                        lambda root, every_project=False, against=None:
                        asked.append(every_project) or '')
    assert purlin_status.main(['--project-root', repo.top, '--projects']) == 0
    assert purlin_status.main(['--project-root', repo.top]) == 0
    assert asked == [True, False]


# ---------------------------------------------------------------------------
# What a child shows
# ---------------------------------------------------------------------------

# purlin: summary PROOF-83
def test_a_child_folds_the_anchors_it_inherits_that_pass(built):
    lines = _lines(built, 'components/a')
    rule = max(index for index, line in enumerate(lines)
               if line.startswith('─'))
    assert lines[rule + 1] == 'Anchors from the root: 1, all pass'
    assert not any(line.startswith('security') for line in lines)
    assert '2 rules. 2 pass their tests.' in lines


@pytest.fixture(scope='module')
def failing_anchor(built, tmp_path_factory):
    """The built repository with a file holding the word the root's anchor
    forbids in `components/a`, and the root's tests run and committed."""
    copy = _copy(built, tmp_path_factory.mktemp('failing'))
    copy.write('components/a', 'src/leak.py', 'KEY = "pass' + 'word"\n')
    copy.commit('chore: a leak')
    done = copy.run('', '--all', '--test', '--commit')
    assert 'security' in done.stdout + done.stderr
    return copy


# purlin: summary PROOF-84
def test_a_child_shows_an_inherited_anchor_that_fails_without_counting_it(
        failing_anchor):
    lines = _lines(failing_anchor, 'components/a')
    at = lines.index('Anchors from the root')
    assert _cells(lines[at + 1])[0] == 'security'
    assert _cells(lines[at + 1])[-1] == '0 of 1 · 1 failing'
    assert 'Tests: met, 2 results reused from earlier runs' in lines
    assert '2 rules. 2 pass their tests.' in lines
    assert 'Left to do:' not in lines


# purlin: summary PROOF-85
def test_a_child_names_its_parent(built):
    a = _lines(built, 'components/a')
    assert a[a.index('Sign-off: not signed') + 1] == 'Part of: the root'
    sub = _lines(built, 'components/b/sub')
    assert sub[sub.index('Sign-off: not signed') + 1] == \
        'Part of: components/b'


# purlin: summary PROOF-86
def test_a_sparse_checkout_without_the_parent(built, tmp_path):
    clone = str(tmp_path / 'clone')
    git(str(tmp_path), 'clone', '-q', '--no-checkout', built.top, clone)
    git(clone, 'sparse-checkout', 'set', 'components/a')
    git(clone, 'checkout', '-q', 'main')
    assert not os.path.exists(os.path.join(clone, '.purlin', 'config.json'))
    child = os.path.join(clone, 'components', 'a')
    lines = status.sync_status(child).splitlines()
    assert 'Part of: the project at the root, not in this checkout' in lines
    assert not any(line.startswith('Anchors from') for line in lines)
    data = payload.build_payload(child)
    assert data['parent']['in_checkout'] is False
    assert 'inherited' not in data


# purlin: summary PROOF-87
def test_a_root_with_no_spec_of_its_own_gets_the_whole_status(repo):
    for path in ('specs', 'tests', 'src', '.purlin/evidence/local'):
        repo.remove('', path)
    repo.commit('chore: the root holds no spec')
    lines = _lines(repo)
    assert lines[1:5] == ['Tests: met', 'Sign-off: not signed',
                          'Projects: 2 · 1 met · 0 signed',
                          'Dashboard: purlin-report.html (purlin:status '
                          '--open opens it)']
    assert any(line.startswith('Project ') for line in lines)
    assert not any(line.startswith('Spec ') for line in lines)
    assert 'No specs found under specs/.' not in lines
    with open(repo.path('', PAGE), encoding='utf-8') as handle:
        data = payload.page_data(handle.read())
    assert [row['name'] for row in data['projects']] == ['a', 'b']


def _no_rules_of_its_own(repo):
    for path in ('specs', 'tests', 'src', '.purlin/evidence/local'):
        repo.remove('', path)
    repo.commit('chore: the root holds no spec')


# purlin: summary PROOF-88
def test_a_root_with_no_rule_ends_on_the_projects_not_met(repo):
    _no_rules_of_its_own(repo)
    lines = _lines(repo)
    assert lines[1] == 'Tests: met'
    assert not [line for line in lines if line.endswith('pass their tests.')
                or line.endswith('passes its tests.')]
    assert summary.LAST_LINE not in lines
    assert lines[-1] == '1 project not met: purlin:test --all-projects'
    data = repo.payload()
    assert data['last_line'] == lines[-1]
    assert data['summary']['sentence'] == ''


# purlin: summary PROOF-89
def test_a_root_with_no_rule_ends_on_the_projects_not_signed(repo):
    _no_rules_of_its_own(repo)
    repo.evidence('components/b', commit=True)
    lines = _lines(repo)
    assert 'Projects: 2 · 2 met · 0 signed' in lines
    assert summary.LAST_LINE not in lines
    assert lines[-1] == '2 projects not signed at their code: purlin:sign'


# purlin: summary PROOF-90
def test_a_root_with_no_rule_ends_as_its_own_facts_once_each_is_signed():
    signed = {'word': 'signed 1.0.0 at abc1234', 'version': '1.0.0',
              'commit': 'abc1234', 'since': 0}
    met = {'met': True, 'signoff': signed}
    assert summary.projects_ending([met, met], summary.LAST_LINE) == (
        '', summary.LAST_LINE)
    assert summary.projects_ending([met, dict(met, signoff={})], None) == (
        '', '1 project not signed at its code: purlin:sign')
    assert summary.projects_ending(
        [dict(met, met=False), dict(met, met=False)], None) == (
        '', '2 projects not met: purlin:test --all-projects')
    bare = {'met': True, 'signoff': {}, 'rules': {'total': 0, 'passing': 0},
            'descendants': None}
    assert summary.projects_ending(
        [met, dict(bare, next='purlin:spec <name> --project c1'),
         dict(bare, next='purlin:spec-from-code --project c2')], None) == (
        '', '2 projects with no spec: purlin:spec <name> --project c1 and '
            'purlin:spec-from-code --project c2')


# ---------------------------------------------------------------------------
# The payload
# ---------------------------------------------------------------------------

def _no_signoff():
    return {'word': 'not signed', 'version': None, 'commit': None,
            'since': None}


# purlin: states PROOF-355
def test_the_root_payload_lists_its_children(built):
    rows = built.payload()['projects']
    assert rows == [
        {'name': 'a', 'path': 'components/a',
         'report': 'components/a/' + PAGE,
         'report_exists': os.path.isfile(built.path('components/a', PAGE)),
         'met': True, 'signoff': _no_signoff(),
         'rules': {'total': 2, 'passing': 2},
         'next': 'purlin:sign --project a',
         'stamp_drift': False, 'descendants': None},
        {'name': 'b', 'path': 'components/b',
         'report': 'components/b/' + PAGE,
         'report_exists': os.path.isfile(built.path('components/b', PAGE)),
         'met': False, 'signoff': _no_signoff(),
         'rules': {'total': 2, 'passing': 0},
         'next': '2 rules to test: purlin:test --project b',
         'stamp_drift': False, 'descendants': {'count': 1, 'not_met': 0}},
    ]


# purlin: states PROOF-360
def test_a_child_met_and_not_signed_at_its_code_is_next_to_sign():
    strengthen = [{'kind': 'to_strengthen', 'count': 1,
                   'text': '1 rule to strengthen', 'command': 'purlin:build'}]
    test = [{'kind': 'to_test', 'count': 2, 'text': '2 rules to test',
             'command': 'purlin:test'}]
    unsigned = {'word': 'not signed', 'version': None, 'commit': None,
                'since': None}
    since = {'word': 'signed 1.0.0, 2 commits since', 'version': '1.0.0',
             'commit': 'abcdef0' + '0' * 33, 'since': 2}
    here = {'word': 'signed 1.0.0 at abcdef0', 'version': '1.0.0',
            'commit': 'abcdef0' + '0' * 33, 'since': 0}
    assert nested.next_line('a', True, [], unsigned) == \
        'purlin:sign --project a'
    assert nested.next_line('a', True, strengthen, since) == \
        'purlin:sign --project a'
    assert nested.next_line('a', True, strengthen, here) == \
        '1 rule to strengthen: purlin:build --project a'
    assert nested.next_line('a', True, [], here) is None
    assert nested.next_line('a', False, test, unsigned) == \
        '2 rules to test: purlin:test --project a'


# purlin: summary PROOF-99
def test_a_number_to_move_is_a_childs_next_step_before_a_sign_off():
    unsigned = {'word': 'not signed', 'version': None, 'commit': None,
                'since': None}
    move = [{'kind': 'to_move', 'count': 1, 'text': '1 number to move',
             'command': 'purlin:spec'}]
    assert nested.next_line('a', True, move, unsigned) == \
        '1 number to move: purlin:spec --project a'
    assert nested.next_line('a', True, [], unsigned) == \
        'purlin:sign --project a'


# purlin: states PROOF-361
def test_a_child_with_no_spec_is_next_to_write_one(repo):
    from monorepo_project import config
    for rel, name in (('components/c', 'c'), ('components/d', 'd')):
        repo.write(rel, '.purlin/config.json',
                   json.dumps(config(name), indent=2) + '\n')
        repo.write(rel, '.gitignore', suites.ignored())
    repo.write('components/c', 'src/c.py', 'def one():\n    return 1\n')
    repo.write('components/d', 'README.md', 'Nothing yet.\n')
    repo.commit('chore: set up c and d')
    wanted = {'c': 'purlin:spec-from-code --project c',
              'd': 'purlin:spec <name> --project d'}
    rows = {row['name']: row for row in repo.payload()['projects']}
    assert {name: rows[name]['next'] for name in wanted} == wanted
    # The same command the child's own status names on its `Run:` line.
    for name, rel in (('c', 'components/c'), ('d', 'components/d')):
        command = wanted[name][:-len(' --project ' + name)]
        assert any(line.startswith('\u2192 Run: %s to ' % command)
                   for line in _lines(repo, rel)), name
    # Read again from each child's summary, the cache gives the same.
    before = dict(nested.COUNTS)
    lines = _lines(repo)
    assert nested.COUNTS['reused'] - before['reused'] >= 2
    rows = {row['name']: row for row in repo.payload()['projects']}
    assert {name: rows[name]['next'] for name in wanted} == wanted
    for name in wanted:
        assert _cells(_row_line(lines, name))[-1] == wanted[name]
        assert 'purlin:sign' not in _row_line(lines, name)


# purlin: states PROOF-356
def test_a_child_payload_names_its_parent(built):
    a = built.payload('components/a')
    assert a['project'] == 'a'
    assert a['parent'] == {
        'name': project_module.project_name(built.top), 'path': '',
        'report': '../../' + PAGE,
        'report_exists': os.path.isfile(built.path('', PAGE)),
        'in_checkout': True}
    sub = built.payload('components/b/sub')['parent']
    assert (sub['name'], sub['path'], sub['report']) == \
        ('b', 'components/b', '../' + PAGE)
    assert 'parent' not in built.payload()


# purlin: states PROOF-357
def test_a_child_inherits_the_root_anchor_read_only(built, failing_anchor):
    a = built.payload('components/a')
    security = next(feature for feature in built.payload()['features']
                    if feature['name'] == 'security')
    assert len(a['inherited']) == 1
    entry = dict(a['inherited'][0])
    assert entry.pop('from') == {
        'name': project_module.project_name(built.top), 'path': '',
        'report': '../../' + PAGE}
    assert entry == security
    failing = failing_anchor.payload('components/a')
    cell = failing['inherited'][0]['rules'][0]['cells']['passed']['word']
    assert cell == 'failed'
    assert failing['met'] is True
    assert failing['left'] == []
    assert failing['summary']['rules'] == 2


# purlin: states PROOF-358
def test_a_single_project_carries_none_of_the_three_keys():
    root, folder = built_project.built('sample_lab')
    try:
        data = payload.build_payload(root)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    assert not {'projects', 'parent', 'inherited'} & set(data)


# purlin: states PROOF-359
def test_the_root_writes_each_childs_page_first(repo):
    for rel in CHILDREN + ('',):
        for name in (PAGE, '.purlin/runtime/summary.json'):
            if os.path.exists(repo.path(rel, name)):
                repo.remove(rel, name)
    _text(repo)
    root_page = repo.path('', PAGE)
    for rel in ('components/a', 'components/b'):
        page = repo.path(rel, PAGE)
        assert os.path.isfile(page)
        assert os.stat(page).st_mtime_ns <= os.stat(root_page).st_mtime_ns
    with open(root_page, encoding='utf-8') as handle:
        data = payload.page_data(handle.read())
    assert [row['report_exists'] for row in data['projects']] == [True, True]


# ---------------------------------------------------------------------------
# The summary each child keeps, and its key
# ---------------------------------------------------------------------------

def _head_tree(repo, rel):
    return git(repo.top, 'rev-parse', 'HEAD:' + rel).strip()


# purlin: projects PROOF-43
def test_the_root_reuses_each_unchanged_childs_summary(monkeypatch, repo):
    _settle(repo)
    with open(repo.path('components/a', '.purlin/runtime/summary.json'),
              encoding='utf-8') as handle:
        held = json.load(handle)
    assert held['key']['tree'] == _head_tree(repo, 'components/a')
    assert held['key']['plugin'] == PURLIN_VERSION
    before = dict(nested.COUNTS)
    seen = _builds(monkeypatch)
    _text(repo)
    reused_rows = repo.payload()['projects']
    monkeypatch.undo()
    assert _rel(repo, seen) == ['.', '.']
    assert nested.COUNTS['reused'] - before['reused'] == 4
    for rel in CHILDREN:
        repo.remove(rel, '.purlin/runtime/summary.json')
    assert repo.payload()['projects'] == reused_rows


# purlin: states PROOF-401
@pytest.mark.parametrize('rel, name, spec, row', [
    ('components/a', 'a', 'alpha', 'a'),
    ('components/b/sub', 'sub', 'gamma', 'b')])
def test_a_line_saying_a_test_was_read_moves_its_own_childs_row(
        repo, rel, name, spec, row):
    path = 'specs/core/%s.md' % spec
    with open(repo.path(rel, path),
              encoding='utf-8') as handle:
        text = handle.read()
    old = 'Calling %s.one gives 1' % spec
    assert text.count(old) == 1
    for other in CHILDREN:
        repo.evidence(other, commit=True)

    def met():
        rows = {row['name']: row for row in repo.payload()['projects']}
        if row != name:
            # The row of the project between counts the one below it.
            return rows[row]['descendants']['not_met'] == 0
        return rows[row]['met']
    assert met() is True
    repo.write(rel, path, text.replace(old, old.replace('1', 'exactly 1')))
    repo.commit('%s: spec(%s): PROOF-1 is exact' % (name, spec))
    repo.evidence(rel, commit=True)
    assert met() is False
    assert '1 test not read against its reworded proof' in _text(repo, rel)

    def say(*options):
        git(repo.top, 'commit', '-q', '--allow-empty', *options)
    say('-m', 'read\n\nTests read: %s PROOF-1' % spec)
    assert met() is False
    say('-m', 'read\n\nTests read: %s:%s PROOF-1' % (name, spec))
    assert met() is True
    # Another commit changes nothing of it: its row is still met.
    say('-m', 'chore: nothing')
    assert met() is True
    git(repo.top, 'reset', '-q', '--soft', 'HEAD~1')
    say('--amend', '-m', 'read')
    assert met() is False


# purlin: projects PROOF-44
def test_a_child_commit_rebuilds_that_child_alone(monkeypatch, repo):
    _settle(repo)
    before = nested.cache_key(repo.path('components/a'))
    repo.write('components/a', 'src/alpha.py',
               'def one():\n    return 1\n\n\ndef two():\n    return 2\n#\n')
    repo.commit('chore: alpha changes')
    after = nested.cache_key(repo.path('components/a'))
    assert after['tree'] != before['tree']
    assert _children_built(repo, monkeypatch) == ['components/a']
    repo.write('components/b', 'src/beta.py', '# changed\n')
    repo.commit('chore: beta changes')
    assert nested.cache_key(repo.path('components/a')) == after


# purlin: projects PROOF-45
def test_an_uncommitted_edit_rebuilds_the_child(monkeypatch, repo):
    _settle(repo)
    before = nested.cache_key(repo.path('components/a'))
    repo.write('components/a', 'src/alpha.py', 'def one():\n    return 1\n')
    first = nested.cache_key(repo.path('components/a'))
    assert first['porcelain_sha'] != before['porcelain_sha']
    assert _children_built(repo, monkeypatch) == ['components/a']
    repo.write('components/a', 'src/alpha.py', 'def one():\n    return 3\n')
    second = nested.cache_key(repo.path('components/a'))
    assert second['porcelain_sha'] != first['porcelain_sha']
    assert second['tree'] == first['tree']
    assert _children_built(repo, monkeypatch) == ['components/a']


# purlin: projects PROOF-46
def test_a_config_change_rebuilds_the_child(monkeypatch, repo):
    _settle(repo)
    before = nested.cache_key(repo.path('components/a'))
    path = repo.path('components/a', '.purlin/config.json')
    with open(path, encoding='utf-8') as handle:
        config = json.load(handle)
    config['runs'] = 2
    repo.write('components/a', '.purlin/config.json', json.dumps(config))
    assert nested.cache_key(repo.path('components/a'))['config_sha'] != \
        before['config_sha']
    assert _children_built(repo, monkeypatch) == ['components/a']


# purlin: projects PROOF-47
def test_a_new_tag_of_the_childs_own_rebuilds_it(monkeypatch, repo):
    _settle(repo)
    a, b = repo.path('components/a'), repo.path('components/b')
    before_a, before_b = nested.cache_key(a), nested.cache_key(b)
    git(repo.top, 'tag', 'signed/a/1.0.0')
    after_a = nested.cache_key(a)
    assert after_a['tags_sha'] != before_a['tags_sha']
    assert nested.cache_key(b) == before_b
    assert _children_built(repo, monkeypatch) == ['components/a']
    git(repo.top, 'tag', 'signed/b/1.0.0')
    assert nested.cache_key(a) == after_a


# purlin: projects PROOF-56
def test_a_number_main_took_since_rebuilds_the_child(repo):
    alpha = 'components/a', 'specs/core/alpha.md'
    with open(repo.path(*alpha), encoding='utf-8') as handle:
        text = handle.read()
    last = '- RULE-2: alpha answers 2\n'
    assert last in text
    git(repo.top, 'checkout', '-q', '-b', 'feature')
    repo.write(*alpha, text.replace(last, last + '- RULE-3: B\n')
               + '- PROOF-3 (RULE-3): See B\n')
    repo.commit('spec(alpha): B')
    _settle(repo)
    a, b = (nested.cache_key(repo.path(rel))
            for rel in ('components/a', 'components/b'))
    git(repo.top, 'checkout', '-q', 'main')
    repo.write(*alpha, text.replace(last, last + '- RULE-3: A\n'))
    repo.commit('spec(alpha): A')
    git(repo.top, 'checkout', '-q', 'feature')
    assert nested.cache_key(repo.path('components/b')) == b
    after = nested.cache_key(repo.path('components/a'))
    assert after['base_specs'] != a['base_specs']
    assert dict(after, base_specs=None) == dict(a, base_specs=None)
    row = next(row for row in repo.payload()['projects']
               if row['name'] == 'a')
    assert row['next'] == '1 number to move: purlin:spec --project a', row


# purlin: projects PROOF-48
def test_another_plugin_version_rebuilds_every_child(monkeypatch, repo):
    _settle(repo)
    before = nested.cache_key(repo.path('components/a'))
    monkeypatch.setattr(nested, 'PURLIN_VERSION', '99.0.0')
    assert nested.cache_key(repo.path('components/a'))['plugin'] == '99.0.0'
    assert before['plugin'] == PURLIN_VERSION
    seen = _builds(monkeypatch)
    _text(repo)
    assert sorted(set(_rel(repo, seen)) - {'.'}) == list(CHILDREN)


def _sharing(repo):
    """`components/a`'s spec names `/libs/**`, which holds `libs/util.py`,
    both committed, and each child's status read once."""
    repo.write('.', 'libs/util.py', 'def util():\n    return 1\n')
    path = repo.path('components/a', 'specs/core/alpha.md')
    with open(path, encoding='utf-8') as handle:
        text = handle.read()
    repo.write('components/a', 'specs/core/alpha.md', text.replace(
        '> Scope: src/alpha.py', '> Scope: src/alpha.py, /libs/**'))
    repo.commit('spec(alpha): shared code')
    _settle(repo)


# purlin: projects PROOF-49
def test_a_child_reading_shared_files_is_reused_until_one_changes(
        monkeypatch, repo):
    _sharing(repo)
    before = nested.cache_key(repo.path('components/a'))
    assert before['shared_sha']
    assert _children_built(repo, monkeypatch) == []
    repo.write('.', 'libs/util.py', 'def util():\n    return 2\n')
    repo.commit('chore: libs/util.py changes')
    after = nested.cache_key(repo.path('components/a'))
    assert after['shared_sha'] != before['shared_sha']
    assert after['tree'] == before['tree']
    assert _children_built(repo, monkeypatch) == ['components/a']


# purlin: projects PROOF-55
def test_an_uncommitted_edit_to_a_shared_file_rebuilds_the_child(
        monkeypatch, repo):
    _sharing(repo)
    assert _children_built(repo, monkeypatch) == []
    repo.write('.', 'libs/util.py', 'def util():\n    return 3\n')
    assert _children_built(repo, monkeypatch) == ['components/a']
    _text(repo, 'components/a')
    assert _children_built(repo, monkeypatch) == []


# ---------------------------------------------------------------------------
# Reaching a child from the root
# ---------------------------------------------------------------------------

# purlin: projects PROOF-50
def test_a_child_is_reached_from_the_root(built, capsys):
    responses, _stderr = mcp_project._rpc(built.top, {
        'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
        'params': {'name': 'sync_status',
                   'arguments': {'project_root': built.path('components/a')}}})
    text = responses[0]['result']['content'][0]['text']
    assert text.splitlines()[0] == 'Purlin status: a, plugin %s' % \
        PURLIN_VERSION
    assert 'Part of: the root' in text.splitlines()
    assert text == status.sync_status(built.path('components/a'))
    for named in ('a', 'components/a'):
        capsys.readouterr()
        assert purlin_status.main(['--project-root', built.top,
                                   '--project', named]) == 0
        out = capsys.readouterr().out.rstrip('\n')
        assert out == purlin_run.with_project(text, 'a')
        assert ('Dashboard: purlin-report.html (purlin:status --open '
                '--project a opens it)') in out.splitlines()
        named_lines = [line for line in out.splitlines() if 'purlin:' in line]
        assert named_lines
        assert all(line.count('purlin:') == line.count(' --project a')
                   for line in named_lines), named_lines


def _script(root, *args):
    return subprocess.run(
        [sys.executable, os.path.join(ROOT, 'scripts', 'run',
                                      'purlin_status.py'),
         '--project-root', root] + list(args), capture_output=True,
        text=True, encoding='utf-8', cwd=root)


# purlin: projects PROOF-51
def test_the_rules_of_one_spec_alone(built):
    done = _script(built.path('components/a'), '--rules', 'security')
    assert (done.returncode, done.stdout) == (
        0, '- RULE-1: No source file holds the word password\n')
    done = _script(built.top, '--rules', 'gamma')
    assert (done.returncode, done.stdout) == (
        0, '- RULE-1: gamma answers 1\n- RULE-2: gamma answers 2\n')
    done = _script(built.top, '--rules', 'nothing')
    assert (done.returncode, done.stdout) == (
        1, 'nothing: no spec of this checkout has that name. Run '
        'purlin:status to see its specs.\n')


NO_SUCH_PROJECT = ('nowhere: no project below this one has that name or '
                   'path. Run purlin:status to see the projects.')


# purlin: projects PROOF-53
def test_status_of_no_project_below_is_refused(built):
    done = _script(built.top, '--project', 'nowhere')
    assert (done.returncode, done.stdout) == (2, NO_SUCH_PROJECT + '\n')


# purlin: projects PROOF-54
def test_sign_of_no_project_below_is_refused(built):
    done = subprocess.run(
        [sys.executable, os.path.join(ROOT, 'scripts', 'review', 'sign.py'),
         '--show', '--project', 'nowhere', '--project-root', built.top],
        capture_output=True, text=True, encoding='utf-8', cwd=built.top)
    assert done.returncode == 2, done.stdout + done.stderr
    assert done.stderr.splitlines() == [NO_SUCH_PROJECT]
    assert git(built.top, 'status', '--porcelain').strip() == ''


# ---------------------------------------------------------------------------
# The status skill
# ---------------------------------------------------------------------------

SKILL = os.path.join(ROOT, 'skills', 'status', 'SKILL.md')
CUE = ('Where the status shows Projects: or Part of:, or with --project, read '
       '${CLAUDE_PLUGIN_ROOT}/references/projects.md, "On every task".')


def _skill():
    with open(SKILL, encoding='utf-8') as handle:
        return handle.read()


def _usage(text):
    block = text.split('## Usage', 1)[1].split('```', 2)[1]
    return block.splitlines()


# purlin: skill_status PROOF-52
def test_the_skill_gives_the_three_new_usage_lines():
    lines = _usage(_skill())
    for usage in ('purlin:status --project <name>', 'purlin:status --projects',
                  'purlin:status --rules <name>'):
        assert any(line.startswith(usage + ' ') for line in lines), usage


# purlin: skill_status PROOF-53
def test_the_skill_holds_the_cue_line():
    text = _skill()
    assert CUE in text.splitlines()
    without = text.replace('references/projects.md', '')
    assert CUE not in without.splitlines()



# purlin: status_speed PROOF-16
def test_with_no_cache_the_root_builds_every_child(monkeypatch, repo):
    _settle(repo)
    assert _children_built(repo, monkeypatch) == []
    monkeypatch.setenv('PURLIN_NO_CACHE', '1')
    assert _children_built(repo, monkeypatch) == sorted(CHILDREN)
