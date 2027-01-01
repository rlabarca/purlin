"""Proofs of `covering`: `purlin:status --covering`, the rules that already
cover some files, driven through the script a session runs."""

import os
import re
import subprocess
import sys
import time

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
if DEV not in sys.path:
    sys.path.insert(0, DEV)

import monorepo_project  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(DEV), 'scripts', 'run',
                      'purlin_status.py')
CONFIG = '{"version": "0.0.1", "tests": []}\n'


def _spec(name, scope, rules=1, kind='Feature'):
    return '# %s: %s\n\n%s\n## Rules\n\n%s\n## Proof\n\n%s' % (
        kind, name, '> Scope: %s\n' % scope if scope else '',
        ''.join('- RULE-%d: %s holds %d\n' % (n, name, n)
                for n in range(1, rules + 1)),
        ''.join('- PROOF-%d (RULE-%d): proven %d\n' % (n, n, n)
                for n in range(1, rules + 1)))


def _ask(root, *words):
    done = subprocess.run(
        [sys.executable, SCRIPT, '--project-root', root, '--covering']
        + list(words), capture_output=True, encoding='utf-8')
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout.splitlines()


def _features(lines):
    return sorted({line.split(' RULE-')[0] for line in lines
                   if ' RULE-' in line})


def four_specs(folder):
    """A project whose specs scope a file, a folder, a pattern and a folder
    with no slash after it."""
    root = str(folder / 'repo')
    write = monorepo_project.write
    write(root, '.purlin/config.json', CONFIG)
    write(root, 'src/login.py', 'x = 1\n')
    for name, scope, rules in (('login', 'src/login.py', 2),
                               ('all', 'src/', 1), ('sql', 'src/**/*.sql', 1),
                               ('docs', 'docs', 1)):
        write(root, 'specs/core/%s.md' % name, _spec(name, scope, rules))
    subprocess.run(['git', 'init', '-q', root], check=True)
    return root


@pytest.fixture
def project(tmp_path):
    return four_specs(tmp_path)


@pytest.fixture
def repo(tmp_path):
    made = monorepo_project.Monorepo(str(tmp_path / 'repo'))
    yield made
    made.close()


# purlin: covering PROOF-1
@pytest.mark.parametrize('words, features', [
    (['src/login.py'], ['all', 'login']),
    (['src/new/x.sql'], ['all', 'sql']),
    (['src'], ['all', 'login', 'sql']),
    (['./docs/a.md'], ['docs']),
    (['srcs/a.py'], []),
    (['login', 'docs/a.md'], ['docs', 'login'])])
def test_the_specs_whose_scope_covers_a_path(project, words, features):
    assert _features(_ask(project, *words)) == features


# purlin: covering PROOF-2
def test_the_anchors_that_apply_are_named(repo):
    child = repo.path('components/a')
    lines = _ask(child, 'src/alpha.py')
    assert _features(lines) == ['alpha', 'security'], lines
    assert _features(_ask(child, 'other/x.py')) == ['security']


# purlin: covering PROOF-3
def test_a_line_per_rule_then_the_count(project):
    monorepo_project.write(project, 'specs/_anchors/house.md',
                           _spec('house', '', kind='Anchor'))
    assert _ask(project, 'src/login.py') == [
        'all RULE-1: all holds 1', 'login RULE-1: login holds 1',
        'login RULE-2: login holds 2', 'house RULE-1: house holds 1',
        '4 rules cover src/login.py: 3 from 2 specs and 1 from 1 anchor.']


# purlin: covering PROOF-4
def test_a_path_nothing_covers_is_said_so(project):
    os.remove(os.path.join(project, 'specs', 'core', 'docs.md'))
    assert _ask(project, 'docs/a.md') == ['No rule covers docs/a.md.']


# purlin: covering PROOF-5
def test_the_project_that_holds_it_answers(repo):
    for word in ('components/a/src/alpha.py', 'alpha'):
        lines = _ask(repo.top, word)
        assert _features(lines) == ['a:alpha', 'security'], lines
    spec = repo.path('components/a', 'specs', 'core', 'alpha.md')
    with open(spec, encoding='utf-8') as handle:
        text = handle.read()
    with open(spec, 'w', encoding='utf-8') as handle:
        handle.write(re.sub(r'(?m)^(> Scope: .*)$', r'\1, /libs/**', text))
    repo.write('', 'libs/common/x.py', 'x = 1\n')
    lines = _ask(repo.path('components/a'), '../../libs/common/x.py')
    assert 'alpha' in _features(lines), lines


# purlin: covering PROOF-6
def test_thousands_of_rules_are_read_in_two_seconds(project):
    for number in range(400):
        monorepo_project.write(
            project, 'specs/big/part_%d.md' % number,
            _spec('part_%d' % number, 'lib/part_%d.py' % number, 10))

    def state():
        return subprocess.run(
            ['git', 'status', '--porcelain', '--ignored',
             '--untracked-files=all'], cwd=project,
            capture_output=True, encoding='utf-8').stdout
    before = state()
    _ask(project, 'lib/part_7.py')
    started = time.time()
    lines = _ask(project, 'lib/part_7.py')
    took = time.time() - started
    assert _features(lines) == ['part_7'] and len(lines) == 11, lines
    assert took < 2, took
    assert state() == before
