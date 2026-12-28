"""Tests for drift in a repository of several projects (specs/mcp/drift.md).

Each test builds the repository of `dev/monorepo_project.py`: the root with
the anchor `security`, `components/a` (`a`, the spec `alpha`),
`components/b` (`b`, `beta`) and its child `components/b/sub` (`sub`,
`gamma`). Changes come in the way a person brings them in: a branch holding
them is merged into `main`, which git logs as a merge.
"""

import json
import os
import subprocess
import sys

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
for _path in (DEV, os.path.join(ROOT, 'scripts', 'mcp')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from monorepo_project import ANCHOR, Monorepo, git  # noqa: E402
from purlin import drift as purlin_drift  # noqa: E402

DRIFT_SCRIPT = os.path.join(ROOT, 'scripts', 'run', 'purlin_drift.py')
SPEC_PATHS = {'': 'specs/flows/integration.md',
              'components/a': 'specs/core/alpha.md',
              'components/b': 'specs/core/beta.md',
              'components/b/sub': 'specs/core/gamma.md'}
FEATURES = {'': 'integration', 'components/a': 'alpha',
            'components/b': 'beta', 'components/b/sub': 'gamma'}
INHERITED = ('%s: inherited anchor changed. %s Read its rules again, then '
             'run purlin:test --all.')
NO_SUCH = ('nowhere: no project below this one has that name or path. Run '
           'purlin:status to see the projects.')


@pytest.fixture
def repo(tmp_path):
    made = Monorepo(str(tmp_path / 'repo'))
    yield made
    made.close()


def _reword(repo, rel, rule='RULE-1'):
    """Reword one rule of the spec of the project at `rel`, and commit."""
    path = repo.path(rel, SPEC_PATHS[rel])
    with open(path, encoding='utf-8') as handle:
        text = handle.read()
    old = '- %s: %s answers' % (rule, FEATURES[rel])
    assert old in text
    repo.write(rel, SPEC_PATHS[rel],
               text.replace(old, '- %s: %s now answers' % (rule, FEATURES[rel])))
    repo.commit('feat: reword %s %s' % (FEATURES[rel], rule))


def _merged(repo, *steps):
    """Each of `steps`, a function of the repository making one commit, made
    on a branch, then the branch merged into `main`."""
    git(repo.top, 'checkout', '-q', '-b', 'incoming')
    for step in steps:
        step()
    git(repo.top, 'checkout', '-q', 'main')
    git(repo.top, 'merge', '-q', '--ff-only', 'incoming')


def _three_projects(repo):
    """The merge of PROOF-93: `alpha`, then `beta`, then `gamma` reworded."""
    _merged(repo, lambda: _reword(repo, 'components/a'),
            lambda: _reword(repo, 'components/b'),
            lambda: _reword(repo, 'components/b/sub'))


def _report(repo, rel='', since=None):
    return purlin_drift.compute_drift(repo.path(rel), since)


def _lines(repo, rel='', since=None):
    return _report(repo, rel, since)['view']['lines']


def _script(repo, *args):
    return subprocess.run(
        [sys.executable, DRIFT_SCRIPT, '--project-root', repo.top] + list(args),
        capture_output=True, text=True, encoding='utf-8', cwd=repo.top)


# purlin: drift PROOF-93
def test_a_child_reads_its_own_specs_and_commits(repo):
    _three_projects(repo)
    lines = _lines(repo, 'components/a')
    assert lines[0].startswith('Since your last merge, ')
    assert lines[0].endswith(', 1 commit).')
    assert lines[1:] == ['1 rule changed: alpha RULE-1.']
    assert not [line for line in lines
                if 'beta' in line or 'gamma' in line]


# purlin: drift PROOF-94
def test_a_descendants_commit_is_not_its_own(repo):
    _three_projects(repo)
    report = _report(repo, 'components/b')
    assert report['since']['commits'] == 1
    lines = report['view']['lines']
    assert '1 rule changed: beta RULE-1.' in lines
    assert not [line for line in lines
                if line.startswith('1 rule') and 'gamma' in line]


# purlin: drift PROOF-95
def test_a_count_of_commits_counts_the_roots_own(repo):
    _reword(repo, '')
    _reword(repo, 'components/a', 'RULE-2')
    done = _script(repo, '--since', '1')
    assert done.returncode == 0, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    assert lines[0].startswith('The last commit (')
    assert '1 rule changed: integration RULE-1.' in lines


def _reword_anchor(repo, proof_only=False):
    if proof_only:
        text = ANCHOR.replace('none holds the word password',
                              'no file holds the word password')
    else:
        text = ANCHOR.replace('No source file holds', 'No file holds')
    assert text != ANCHOR
    repo.write('', 'specs/_anchors/security.md', text)
    repo.commit('feat: reword the security anchor')


# purlin: drift PROOF-96
def test_a_root_anchor_change_shows_in_each_child(repo):
    _merged(repo, lambda: _reword_anchor(repo))
    line = INHERITED % ('security', '1 rule changed in the root.')
    assert line in _lines(repo, 'components/a')
    assert line in _lines(repo, 'components/b/sub')
    root = _lines(repo)
    assert '1 rule changed: security RULE-1.' in root
    assert not [one for one in root if 'inherited anchor changed' in one]


def _add_style(repo):
    repo.write('components/b', 'specs/_anchors/style.md',
               '# Anchor: style\n\n> Description: Style.\n\n## Rules\n\n'
               '- RULE-1: Every name is lower case\n\n## Proof\n\n'
               '- PROOF-1 (RULE-1): Every name is read; none holds a capital\n')
    repo.commit('feat: the style anchor')


# purlin: drift PROOF-97
def test_each_project_above_is_read(repo):
    _merged(repo, lambda: _add_style(repo),
            lambda: _reword_anchor(repo, proof_only=True))
    sub = _lines(repo, 'components/b/sub')
    assert INHERITED % ('style', '1 rule changed in components/b.') in sub
    assert INHERITED % ('security', 'Its proofs changed in the root.') in sub
    assert not [line for line in _lines(repo, 'components/a')
                if 'style' in line]


# purlin: drift PROOF-98
def test_the_root_names_each_child_that_changed(repo):
    _three_projects(repo)
    lines = _lines(repo)
    assert lines[1:] == [
        'No rule was added, changed or removed since your last merge.',
        'a: 1 rule changed. Run purlin:drift --project a.',
        'b: 1 rule changed. Run purlin:drift --project b.']
    assert not [line for line in lines if 'sub' in line or 'gamma' in line]


# purlin: drift PROOF-99
def test_project_names_a_project_below(repo):
    _three_projects(repo)
    for given in ('sub', 'components/b/sub'):
        done = _script(repo, '--project', given)
        assert done.returncode == 0, done.stdout + done.stderr
        assert '1 rule changed: gamma RULE-1.' in done.stdout.splitlines()
    done = _script(repo, '--project', 'nowhere')
    assert (done.returncode, done.stdout) == (2, NO_SUCH + '\n')


# purlin: drift PROOF-100
def test_the_keys_of_projects_above_and_below(repo, tmp_path):
    _three_projects(repo)
    keys = {rel: set(_report(repo, rel)['view'])
            for rel in ('', 'components/a', 'components/b')}
    assert 'anchors_inherited' in keys['components/a']
    assert 'projects_changed' not in keys['components/a']
    assert 'projects_changed' in keys['']
    assert 'anchors_inherited' not in keys['']
    assert {'anchors_inherited', 'projects_changed'} <= keys['components/b']
    alone = Monorepo(str(tmp_path / 'alone'), projects=[''])
    try:
        assert set(_report(alone)['view']) == set(purlin_drift.VIEW_KEYS)
    finally:
        alone.close()


def _with_base(repo, rel, ref):
    """Write `base` into the settings of the project at `rel`, or take it
    out where `ref` is None."""
    path = os.path.join(repo.path(rel), '.purlin', 'config.json')
    with open(path, encoding='utf-8') as handle:
        config = json.load(handle)
    config.pop('base', None)
    if ref:
        config['base'] = ref
    repo.write(rel, '.purlin/config.json', json.dumps(config))


# purlin: drift PROOF-102
def test_a_project_with_no_base_takes_the_one_above_it(repo):
    git(repo.top, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
    _with_base(repo, '', 'origin/integration')
    _with_base(repo, 'components/a', 'origin/a')
    sub = repo.path('components/b/sub')
    assert purlin_drift.base_branch(repo.path('components/a')) == 'origin/a'
    assert purlin_drift.base_branch(sub) == 'origin/integration'
    _with_base(repo, '', None)
    assert purlin_drift.base_branch(sub) == 'origin/main'
