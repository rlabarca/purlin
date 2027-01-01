"""Proofs for `.claude/rules/purlin.md`, the words that tell an agent a
project has rules: `scripts/mcp/purlin/agent_rules.py`, driven through setup,
the update and the status as a person runs them. Two are plain tests: what an
update says of a file that was there with other words, and the status naming a
file that is missing or different. `bash dev/run_tests.sh` and the workflow
`tests.yml` run them."""

import hashlib
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCAFFOLD = os.path.join(ROOT, 'scripts', 'init', 'scaffold.py')
STATUS = os.path.join(ROOT, 'scripts', 'run', 'purlin_status.py')
FILE = '.claude/rules/purlin.md'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'mcp'))

from purlin import agent_rules  # noqa: E402

SPEC = ('# Feature: login\n\n## Rules\n\n- RULE-1: A wrong password never signs '
        'in\n\n## Proof\n\n- PROOF-1 (RULE-1): A wrong password is refused\n')


def _read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)


TEXT = _read(os.path.join(ROOT, 'templates', 'agent-rules.md'))


def _git(root, *args):
    done = subprocess.run(['git'] + list(args), cwd=root, check=True,
                          capture_output=True, encoding='utf-8')
    return done.stdout


def _run(script, root, *args):
    done = subprocess.run([sys.executable, script, '--project-root', root]
                          + list(args), capture_output=True, encoding='utf-8',
                          stdin=subprocess.DEVNULL)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


@pytest.fixture
def repo(tmp_path):
    root = str(tmp_path / 'repo')
    os.makedirs(root)
    _git(root, 'init', '-q', '-b', 'main')
    for name, value in (('user.name', 'Dev'), ('commit.gpgsign', 'false'),
                        ('user.email', 'dev@example.com')):
        _git(root, 'config', name, value)
    return root


# purlin: agent_rules PROOF-1
@pytest.mark.parametrize('folder', ['', 'app'])
def test_setup_leaves_the_words_in_the_topmost_project(repo, folder):
    _write(os.path.join(repo, 'README.md'), 'A repository.\n')
    _git(repo, 'add', '-A')
    _git(repo, 'commit', '-qm', 'chore: a readme')
    project = os.path.join(repo, folder)
    os.makedirs(project, exist_ok=True)
    _run(SCAFFOLD, project, '--yes')
    assert _read(os.path.join(project, FILE)) == TEXT
    assert _git(project, 'ls-files', FILE).strip() == FILE
    assert folder == '' or not os.path.exists(os.path.join(repo, '.claude'))
    assert 0 < len(TEXT.split()) <= 90
    child = os.path.join(project, 'part')
    os.makedirs(child)
    _run(SCAFFOLD, child, '--yes')
    assert not os.path.exists(os.path.join(child, '.claude'))
    assert _git(repo, 'status', '--porcelain') == ''
    assert FILE not in _run(STATUS, child)


# purlin: agent_rules PROOF-4
def test_the_update_writes_the_words_unasked_and_says_so(repo):
    _write(os.path.join(repo, 'specs/core/login.md'), SPEC)
    _run(SCAFFOLD, repo, '--yes')
    _git(repo, 'rm', '-q', FILE)
    os.remove(os.path.join(repo, '.purlin/evidence/README.md'))
    _git(repo, 'commit', '-qam', 'chore: as 0.10.4 left it')
    printed = _run(SCAFFOLD, repo, '--update')
    assert _read(os.path.join(repo, FILE)) == TEXT
    line, = [line.strip() for line in printed.splitlines()
             if line.strip().startswith('Wrote ' + FILE)]
    assert line.startswith('Wrote %s, which tells an agent' % FILE), line
    asked = [line for line in printed.splitlines() if '[y/N]' in line]
    assert asked == ['Restore .purlin/evidence/README.md? [y/N] n']
    assert _git(repo, 'log', '-1', '--format=%s').strip() == \
        'chore(update): restore ' + FILE
    assert _git(repo, 'show', '--format=', '--name-only').split() == [FILE]


@pytest.mark.parametrize('older', [False, True])
def test_a_file_whose_words_changed_is_updated_not_restored(
        repo, older):
    _run(SCAFFOLD, repo, '--yes')
    _write(os.path.join(repo, FILE), 'Older words.\n')
    settings = os.path.join(repo, '.purlin/config.json')
    config = json.loads(_read(settings))
    version = config['version']
    if older:
        config['version'] = '0.10.4'
        _write(settings, json.dumps(config, indent=2) + '\n')
    _git(repo, 'commit', '-qam', 'chore: as an older release left it')
    printed = _run(SCAFFOLD, repo, '--update', '--yes')
    both = ('.purlin/config.json, ' if older else '') + FILE
    assert printed.splitlines()[0] == (
        'Updating to Purlin %s. Updating %s.' % (version, both)), printed
    first = 'update .purlin/config.json to %s, ' % version if older else ''
    assert _git(repo, 'log', '-1', '--format=%s').strip() == (
        'chore(update): %supdate %s' % (first, FILE))


KEPT = '.claude/rules/purlin-kept.md'
OTHERS = {'foreign': b'Our own words.\n', 'edited': None, 'latin': b'caf\xe9\n'}


# purlin: agent_rules PROOF-5
# purlin: agent_rules PROOF-6
@pytest.mark.parametrize('command', [(), ('--update',)])
@pytest.mark.parametrize('tracked', [True, False])
@pytest.mark.parametrize('held', sorted(OTHERS) + ['link', 'folder'])
def test_what_a_person_wrote_there_is_kept(repo, held, tracked, command):
    _write(os.path.join(repo, 'specs/core/login.md'), SPEC)
    _run(SCAFFOLD, repo, '--yes')
    path, kept = os.path.join(repo, FILE), os.path.join(repo, KEPT)
    text = OTHERS.get(held) or (TEXT + 'One more line.\n').encode()
    _git(repo, 'rm', '-q', FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if held == 'link':
        _write(os.path.join(repo, 'ours.md'), 'Our own words.\n')
        os.symlink(os.path.join('..', '..', 'ours.md'), path)
    elif held == 'folder':
        _write(os.path.join(path, 'ours.md'), 'Our own words.\n')
    else:
        with open(path, 'wb') as handle:
            handle.write(text)
    if tracked:
        _git(repo, 'add', '-A')
    _git(repo, 'commit', '-qm', 'chore: ours', '--allow-empty')
    printed = _run(SCAFFOLD, repo, *(command + ('--yes',)))
    assert _read(path) == TEXT and not os.path.islink(path)
    said = 'Moved what was in %s to %s: it was not Purlin\'s text.' % (FILE, KEPT)
    assert printed.count(said) == 1, printed
    if held == 'folder':
        assert _read(os.path.join(kept, 'ours.md')) == 'Our own words.\n'
    elif held == 'link':
        assert os.path.islink(kept) and _read(kept) == 'Our own words.\n'
    else:
        with open(kept, 'rb') as handle:
            assert handle.read() == text
    assert bool(_git(repo, 'ls-files', KEPT).strip()) == tracked
    if tracked:
        assert _git(repo, 'status', '--porcelain') == ''


# purlin: agent_rules PROOF-5
def test_what_the_project_tells_its_agent_is_left_alone(repo):
    _write(os.path.join(repo, 'CLAUDE.md'), '# Ours\n')
    _run(SCAFFOLD, repo, '--yes')
    _run(SCAFFOLD, repo, '--update', '--yes')
    _write(os.path.join(repo, 'specs/core/login.md'), SPEC)
    assert _read(os.path.join(repo, 'CLAUDE.md')) == '# Ours\n'
    status = _run(STATUS, repo)
    assert 'CLAUDE.md' not in status, status


# purlin: agent_rules PROOF-5
# purlin: agent_rules PROOF-6
def test_an_older_text_of_purlins_goes_and_no_kept_file_is_written_over(repo):
    _write(os.path.join(repo, 'specs/core/login.md'), SPEC)
    _run(SCAFFOLD, repo, '--yes')
    path, shipped = os.path.join(repo, FILE), agent_rules.SHIPPED
    assert hashlib.sha256(TEXT.encode()).hexdigest() == shipped[-1]
    with open(path, 'wb') as handle:
        handle.write(TEXT.replace('\n', '\r\n').encode())
    assert not agent_rules.foreign(repo)
    for text in ('First.\n', 'Second.\n'):
        _write(path, text)
        _run(SCAFFOLD, repo, '--update', '--yes')
    assert _read(os.path.join(repo, KEPT)) == 'First.\n'
    assert _read(os.path.join(
        repo, KEPT.replace('kept', 'kept-2'))) == 'Second.\n'


@pytest.mark.parametrize('held', [None, 'Older words.\n', ''])
def test_the_status_names_a_file_that_is_missing_or_different(repo, held):
    _write(os.path.join(repo, 'specs/core/login.md'), SPEC)
    _run(SCAFFOLD, repo, '--yes')
    path = os.path.join(repo, FILE)
    os.remove(path)
    if held is not None:
        _write(path, held)
    named = [line for line in _run(STATUS, repo).splitlines()
             if FILE + ': file to restore.' in line]
    assert len(named) == 1, named
    assert named[0].endswith('Run purlin:init --update.'), named
    _run(SCAFFOLD, repo, '--update', '--yes')
    assert _read(path) == TEXT
    after = _run(STATUS, repo)
    assert FILE not in after and 'purlin:init --update' not in after, after
