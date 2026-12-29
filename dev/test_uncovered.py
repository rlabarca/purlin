"""Tests for `scripts/mcp/purlin/uncovered.py`: code no spec's scope covers.

Each builds a real git checkout whose one rule depends on `tools/helper.py`,
which no `> Scope:` names, and runs the shipped scripts over it.
"""

import json
import os
import subprocess
import sys
import time

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
RUN = os.path.join(ROOT, 'scripts', 'run', 'purlin_run.py')
STATUS = os.path.join(ROOT, 'scripts', 'run', 'purlin_status.py')
sys.path.insert(0, DEV)

import suites                                                 # noqa: E402

SPEC = ('# Feature: one\n\n> Description: One.\n%s\n## Rules\n\n'
        '- RULE-1: One is one\n\n## Proof\n\n- PROOF-1 (RULE-1): One is 1\n')
GOOD = 'def two():\n    return 2\n'
BAD = 'def two():\n    return 3\n'
HELPER = 'tools/helper.py'
PASSES = '1 rule. 1 passes its tests.'


class Checkout(object):
    def __init__(self, root, scope='> Scope: src/\n'):
        self.root = str(root)
        os.makedirs(self.root)
        for args in (('init', '-q', '-b', 'main'),
                     ('config', 'user.email', 'dana@example.com'),
                     ('config', 'user.name', 'Dana'),
                     ('config', 'commit.gpgsign', 'false')):
            self.git(*args)
        self.project('', scope)
        self.commit('the project')

    def project(self, folder, scope='> Scope: src/\n'):
        self.write(folder + '.purlin/config.json', json.dumps(
            {'version': '0.11.0', 'tests': [suites.pytest_suite()]}))
        self.write(folder + '.gitignore', suites.ignored())
        self.write(folder + 'specs/core/one.md', SPEC % scope)
        self.write(folder + 'src/one.py', 'def one(two):\n    return two - 1\n')
        self.write(folder + HELPER, GOOD)
        self.write(folder + 'tests/test_one.py', (
            'import os, runpy\n\nHERE = os.path.dirname(os.path.dirname('
            'os.path.abspath(__file__)))\n\n\ndef read(path):\n    return '
            'runpy.run_path(os.path.join(HERE, *path.split("/")))\n\n\n'
            '# purlin: one PROOF-1\ndef test_one():\n'
            '    extra = os.path.join(HERE, "tools", "extra.py")\n'
            '    assert not os.path.exists(extra)\n'
            '    assert read("src/one.py")["one"]('
            'read("tools/helper.py")["two"]()) == 1\n'))

    def git(self, *args):
        done = subprocess.run(('git',) + args, cwd=self.root,
                              capture_output=True, encoding='utf-8')
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    def write(self, path, text):
        full = os.path.join(self.root, *path.split('/'))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'w', encoding='utf-8', newline='') as handle:
            handle.write(text)

    def commit(self, message):
        self.git('add', '-A')
        self.git('commit', '-q', '--allow-empty', '-m', message)

    def _script(self, script, args):
        done = subprocess.run(
            [sys.executable, script, '--project-root', self.root]
            + list(args), capture_output=True, encoding='utf-8',
            stdin=subprocess.DEVNULL, cwd=self.root)
        return done.returncode, done.stdout + done.stderr

    def run(self, *args):
        return self._script(RUN, ('--test',) + (
            args or ('--all', '--commit')))

    def status(self):
        return self._script(STATUS, ())[1]


@pytest.fixture
def checkout(tmp_path):
    made = Checkout(tmp_path / 'p')
    code, out = made.run()
    assert code == 0 and 'Tests: met' in out, out
    return made


def edited(made):
    made.write(HELPER, BAD)


def committed(made):
    made.write(HELPER, BAD)
    made.commit('break the helper')


def deleted(made):
    os.remove(os.path.join(made.root, *HELPER.split('/')))


def new(made):
    made.write('tools/extra.py', '')
    later(made, 'tools/extra.py')


def later(made, path):
    """Date the file 5 seconds on: results are recorded to the second."""
    at = time.time() + 5
    os.utime(os.path.join(made.root, *path.split('/')), (at, at))


def repair(made):
    made.write(HELPER, GOOD)
    extra = os.path.join(made.root, 'tools', 'extra.py')
    if os.path.exists(extra):
        os.remove(extra)
    made.commit('repair it')


# purlin: evidence PROOF-157
@pytest.mark.parametrize('scope', ['> Scope: src/\n', ''])
@pytest.mark.parametrize('broken', [edited, committed, deleted, new])
def test_a_break_no_rule_covers_never_reads_as_passing(tmp_path, scope,
                                                       broken):
    made = Checkout(tmp_path / 'p', scope)
    code, out = made.run()
    assert code == 0 and 'Tests: met' in out, out
    since = made.git('rev-parse', 'HEAD~1')[:7]
    broken(made)
    named = 'tools/extra.py' if broken is new else HELPER
    said = ('1 feature: results out of date. %s, which no rule covers, '
            'changed since %s. Run purlin:test.' % (named, since))
    lines = made.status().splitlines()
    assert 'Tests: not met' in lines and said in lines, lines
    assert PASSES not in lines, lines
    code, out = made.run()
    assert code == 1 and 'Tests: not met' in out, out
    assert 'one RULE-1: rule to fix.' in out, out
    if scope:
        assert out.startswith('Running 1 feature again: %s, which no rule '
                              'covers, changed since %s.\n' % (named, since))
    repair(made)
    code, out = made.run()
    assert code == 0 and 'Tests: met' in out, out


# purlin: evidence PROOF-157
def test_a_plain_run_takes_them_again_too(checkout):
    committed(checkout)
    code, out = checkout.run('--commit')
    assert code == 1 and 'one (code no rule covers changed since' in out, out


# purlin: evidence PROOF-158
@pytest.mark.parametrize('path,text', [
    ('docs/a.txt', 'a\n'), ('README.md', 'a\n'), ('.claude/a.py', 'a = 1\n'),
    ('tests/test_plain.py', 'def test_a():\n    assert True\n')])
def test_what_is_no_code_ends_no_result(checkout, path, text):
    checkout.write(path, text)
    checkout.commit('another file')
    assert 'Tests: met' in checkout.status()
    code, out = checkout.run()
    assert code == 0 and 'Ran nothing on 0 features' in out, out


# purlin: evidence PROOF-158
def test_a_file_belongs_to_the_project_whose_folder_holds_it(tmp_path):
    made = Checkout(tmp_path / 'p')
    made.project('parts/a/')
    made.commit('a project below')
    code, out = made.run('--all', '--commit', '--all-projects')
    assert code == 0, out
    made.write('parts/a/' + HELPER, BAD)
    made.commit('break it below')
    lines = made.status().splitlines()
    assert 'Tests: met' in lines, lines
    below = made._script(STATUS, ('--project', 'parts/a'))[1]
    assert 'Tests: not met' in below, below


# purlin: evidence PROOF-158
def test_what_the_tests_leave_behind_ends_none_of_their_results(tmp_path):
    made = Checkout(tmp_path / 'p')
    test = os.path.join(made.root, 'tests', 'test_one.py')
    with open(test, 'a', encoding='utf-8') as handle:
        handle.write('    open(os.path.join(HERE, "left.dat"), "w").close()\n')
    made.commit('a test that leaves a file')
    code, out = made.run()
    assert code == 0 and os.path.exists(made.root + '/left.dat'), out
    assert 'Tests: met' in made.status()


# purlin: evidence PROOF-159
def test_a_squash_keeps_the_results_and_a_shallow_clone_cannot_tell(
        tmp_path):
    made = Checkout(tmp_path / 'p')
    made.git('checkout', '-q', '-b', 'work')
    made.write(HELPER, GOOD + '# the same\n')
    made.commit('work')
    sha = made.git('rev-parse', 'HEAD')
    assert made.run()[0] == 0
    made.git('checkout', '-q', 'main')
    made.git('merge', '-q', '--squash', 'work')
    made.commit('the work, squashed')
    made.git('branch', '-D', 'work')
    made.git('reflog', 'expire', '--expire=now', '--all')
    made.git('gc', '-q', '--prune=now')
    assert subprocess.run(['git', 'cat-file', '-e', sha], cwd=made.root,
                          stderr=subprocess.DEVNULL).returncode != 0
    assert 'Tests: met' in made.status()
    made.commit('one more')
    shallow = str(tmp_path / 'shallow')
    subprocess.run(['git', 'clone', '-q', '--depth', '1',
                    'file://' + made.root, shallow], check=True)
    out = made._script(STATUS, ('--project-root', shallow))[1]
    assert 'Tests: not met' in out and 'is not known' in out, out
    committed(made)
    assert 'Tests: not met' in made.status()


# purlin: evidence PROOF-160
def test_a_result_0_10_4_carried_over_a_break_does_not_pass(checkout):
    path = os.path.join(checkout.root, '.purlin', 'evidence', 'local',
                        'one.json')
    taken = checkout.git('rev-parse', 'HEAD~1')
    committed(checkout)
    head = checkout.git('rev-parse', 'HEAD')
    with open(path, encoding='utf-8') as handle:
        data = json.load(handle)
    for section in data['platforms'].values():
        for entry in section['proofs']:
            entry['carried'] = {'commit': taken, 'at': section['at'],
                                'machine': section['machine'],
                                'email': section['email']}
        section['commit'] = head
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(data, handle, indent=2)
    checkout.commit('evidence as 0.10.4 carried it')
    out = checkout.status()
    assert 'Tests: not met' in out and HELPER in out, out
