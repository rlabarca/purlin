"""The status naming a number this branch added that the branch it joins
took too: the proofs of `specs` RULE-25 to RULE-28."""

import json
import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATUS = os.path.join(ROOT, 'scripts', 'run', 'purlin_status.py')
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'mcp'))

from purlin import PURLIN_VERSION  # noqa: E402

import mcp_project  # noqa: E402
import projects_project  # noqa: E402

SPEC = 'specs/auth/login.md'
TAKEN = 'login RULE-3: number taken on origin/main. Run purlin:spec login.'
LAST_RULE = '- RULE-2: Invalid credentials return 401 and the body "denied"\n'


def _git(cwd, *args, check=True):
    return subprocess.run(['git'] + list(args), cwd=cwd, capture_output=True,
                          text=True, check=check)


def _with_rule(root, text, proof=None):
    """Commit `login` with a third rule reading `text` after its second,
    and a third proof, of that rule, reading `proof` where given."""
    path = os.path.join(root, *SPEC.split('/'))
    spec = mcp_project.SPEC.replace(LAST_RULE,
                                    LAST_RULE + '- RULE-3: %s\n' % text)
    if proof:
        spec = spec.rstrip('\n') + '\n- PROOF-3 (RULE-3): %s\n' % proof
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(spec)
    _git(root, 'add', '-A')
    _git(root, '-c', 'user.email=dana.dev@example.com', '-c', 'user.name=Dana',
         '-c', 'commit.gpgsign=false', 'commit', '-q', '-m',
         'spec(login): %s' % os.path.basename(root))


def _host(tmp_path):
    return projects_project.login(str(tmp_path / 'host'))


def _feature(tmp_path, ours, theirs):
    """A clone of the `login` project on `feature`, which added `RULE-3:
    <ours>`, whose `origin/main`, fetched, added `RULE-3: <theirs>`."""
    host = _host(tmp_path)
    checkout = str(tmp_path / 'checkout')
    _git(str(tmp_path), 'clone', '-q', host, checkout)
    _git(checkout, 'checkout', '-q', '-b', 'feature')
    _with_rule(checkout, ours)
    _with_rule(host, theirs)
    _git(checkout, 'fetch', '-q')
    return checkout


def _status(root, env=None):
    return subprocess.run([sys.executable, STATUS, '--project-root', root],
                          capture_output=True, text=True, encoding='utf-8',
                          cwd=root, env=env).stdout


# purlin: specs PROOF-48
def test_a_number_the_default_branch_took_is_named(tmp_path):
    taken = _feature(tmp_path / 'one', 'B', 'A')
    assert TAKEN in _status(taken).splitlines()
    same = _feature(tmp_path / 'two', 'A', 'A')
    assert not [line for line in _status(same).splitlines()
                if 'number taken' in line]


# purlin: specs PROOF-49
def test_a_clone_with_no_remote_names_nothing(tmp_path):
    root = _host(tmp_path)
    _with_rule(root, 'B')
    text = _status(root)
    assert text.startswith('Purlin status: '), text
    assert 'number taken' not in text and 'number retired' not in text


# purlin: specs PROOF-57
def test_a_worktree_of_a_clone_with_no_remote_names_mains_number(tmp_path):
    root = _host(tmp_path)
    checkout = str(tmp_path / 'feature')
    _git(root, 'worktree', 'add', '-q', '-b', 'feature', checkout)
    _with_rule(checkout, 'B')
    _with_rule(root, 'A')
    assert ('login RULE-3: number taken on main. Run purlin:spec login.'
            in _status(checkout).splitlines())
    assert 'number taken' not in _status(root)


LOGGING_GIT = '''#!/bin/sh
printf '%s\\n' "$*" >> "$PURLIN_GIT_LOG"
exec "$REAL_GIT" "$@"
'''


# purlin: specs PROOF-50
@pytest.mark.skipif(os.name == 'nt', reason='the logging git is a sh script')
def test_the_comparison_goes_to_no_network(tmp_path):
    checkout = _feature(tmp_path, 'B', 'A')
    folder = str(tmp_path / 'bin')
    os.makedirs(folder)
    fake = os.path.join(folder, 'git')
    with open(fake, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(LOGGING_GIT)
    os.chmod(fake, 0o755)
    log = str(tmp_path / 'git.log')
    env = dict(os.environ, PATH=folder + os.pathsep + os.environ['PATH'],
               PURLIN_GIT_LOG=log, REAL_GIT=shutil.which('git'))
    assert TAKEN in _status(checkout, env).splitlines()
    with open(log, encoding='utf-8') as handle:
        commands = [line.split() for line in handle.read().splitlines()]
    named = {word for words in commands for word in words}
    assert not named & {'fetch', 'ls-remote', 'pull', 'push'}, commands


def _set_base(root, ref):
    path = os.path.join(root, '.purlin', 'config.json')
    with open(path, encoding='utf-8') as handle:
        config = json.load(handle)
    config.pop('base', None)
    if ref:
        config['base'] = ref
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(json.dumps(config))


# purlin: specs PROOF-51
def test_a_number_the_base_took_is_named(tmp_path):
    host = _host(tmp_path)
    checkout = str(tmp_path / 'checkout')
    _git(str(tmp_path), 'clone', '-q', host, checkout)
    _git(checkout, 'checkout', '-q', '-b', 'feature')
    _set_base(checkout, 'origin/integration')
    _with_rule(checkout, 'B')
    _git(host, 'checkout', '-q', '-b', 'integration')
    _with_rule(host, 'A')
    _git(checkout, 'fetch', '-q')
    found = [line for line in _status(checkout).splitlines()
             if 'number taken' in line]
    assert found == ['login RULE-3: number taken on origin/integration. '
                     'Run purlin:spec login.'], found


# purlin: specs PROOF-52
def test_a_base_this_clone_lacks_is_named(tmp_path):
    root = _host(tmp_path)
    _set_base(root, 'origin/nope')
    assert 'origin/nope: not found. Run git fetch.' \
        in _status(root).splitlines()
    _set_base(root, None)
    assert 'not found' not in _status(root)


def _cloned(tmp_path, branch='feature'):
    """`(host, checkout)`, the checkout a clone of the `login` project on
    `branch`."""
    os.makedirs(str(tmp_path), exist_ok=True)
    host = _host(tmp_path)
    checkout = str(tmp_path / 'checkout')
    _git(str(tmp_path), 'clone', '-q', host, checkout)
    _git(checkout, 'checkout', '-q', '-b', branch)
    return host, checkout


def _taken(checkout):
    _git(checkout, 'fetch', '-q')
    return [line for line in _status(checkout).splitlines()
            if 'number taken' in line]


# purlin: specs PROOF-53
def test_a_squash_merged_rule_reworded_on_its_branch_is_not_taken(tmp_path):
    host, checkout = _cloned(tmp_path)
    _with_rule(checkout, 'A', proof='X')
    _with_rule(host, 'A', proof='X')
    _with_rule(checkout, 'A better', proof='X')
    assert _taken(checkout) == []


# purlin: specs PROOF-54
def test_a_squash_merged_rule_reworded_on_the_ref_is_not_taken(tmp_path):
    host, checkout = _cloned(tmp_path)
    _with_rule(checkout, 'A')
    _with_rule(host, 'A')
    _with_rule(host, 'A better')
    assert _taken(checkout) == []


# purlin: specs PROOF-55
def test_a_rule_of_the_branch_below_is_not_taken(tmp_path):
    host, checkout = _cloned(tmp_path, 'first')
    _with_rule(checkout, 'A')
    _git(checkout, 'checkout', '-q', '-b', 'second')
    _with_rule(host, 'A')
    _with_rule(checkout, 'A better')
    assert _taken(checkout) == []


# purlin: specs PROOF-56
def test_a_reworded_rule_the_ref_never_held_is_still_taken(tmp_path):
    host, checkout = _cloned(tmp_path)
    _with_rule(checkout, 'B')
    _with_rule(host, 'A')
    _with_rule(checkout, 'B better')
    assert _taken(checkout) == [TAKEN]
