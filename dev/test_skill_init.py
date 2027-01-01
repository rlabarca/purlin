"""What the init skill, `skills/init/SKILL.md`, has an agent do with a request
to update a project.

One test per proof of `specs/skills/skill_init.md`. Two read the skill's part on
updating; the third runs the line that part gives, with nothing to answer from,
on projects 0.9.5 and this release set up.
"""

import os
import re
import shlex
import shutil
import subprocess
import sys

import pytest

from skill_checks import ROOT, flat, read, skill_path

sys.path.insert(0, str(ROOT / 'scripts' / 'init'))

import update                                                 # noqa: E402

SKILL = skill_path('init')
SCAFFOLD = ROOT / 'scripts' / 'init' / 'scaffold.py'

RUN_PATH = '"${CLAUDE_PLUGIN_ROOT}/scripts/init/scaffold.py"'

UPDATE_HEADING = '## Updating a project'


def part(heading):
    """The skill's lines from `heading` to the next heading."""
    text = read(SKILL)
    start = text.index(heading)
    end = text.index('\n## ', start + 1)
    return text[start:end].splitlines()


def _line_with(lines, names):
    hits = [index for index, line in enumerate(lines)
            if all(name in line for name in names)]
    assert hits, names
    return hits[0]


# purlin: skill_init PROOF-99
def test_the_request_is_the_yes():
    lines = part(UPDATE_HEADING)
    [ran] = [index for index, line in enumerate(lines) if RUN_PATH in line]
    assert lines[ran].endswith('--update --project-root . --yes'), lines[ran]
    text = flat('\n'.join(lines))
    assert ("A person's request to update is the yes for all of it. "
            'Ask nothing first.') in flat('\n'.join(lines[:ran]))
    assert text.count('**Stop and ask**') == 1
    assert '**Stop and ask** only before removing a workflow file' in text
    assert 'never pushes' in text


# purlin: skill_init PROOF-105
def test_the_update_uses_the_plugin_that_is_loaded():
    lines = part(UPDATE_HEADING)
    [ran] = [index for index, line in enumerate(lines) if RUN_PATH in line]
    assert ('This plugin is the release to update to: never look up, fetch '
            'or install another copy.') in flat('\n'.join(lines[:ran]))


def _committed_empty(root):
    with open(os.path.join(root, 'main.py'), 'w', encoding='utf-8') as handle:
        handle.write('')
    _committed(root)


def _committed(root):
    for args in (['-c', 'init.defaultBranch=main', 'init', '-q'],
                 ['config', 'user.name', 'Test Person'],
                 ['config', 'user.email', 'test@example.com'],
                 ['config', 'commit.gpgsign', 'false'],
                 ['add', '-A'], ['commit', '-qm', 'init']):
        subprocess.run(['git'] + args, cwd=root, check=True,
                       capture_output=True)


# purlin: skill_init PROOF-100
@pytest.mark.parametrize('made_by', ['0.9.5', '0.10.4', 'two files gone'])
def test_the_line_it_hands_updates_unasked(tmp_path, made_by):
    lines = part(UPDATE_HEADING)
    words = shlex.split(lines[_line_with(lines, [RUN_PATH])])
    root = str(tmp_path / 'project')
    gone = ('.gitignore', '.purlin/evidence/README.md')
    workflow = os.path.join(root, '.github', 'workflows', 'mine.yml')
    env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(ROOT))

    def script(*args):
        done = subprocess.run([sys.executable, str(SCAFFOLD)] + list(args),
                              capture_output=True, encoding='utf-8',
                              timeout=300, env=env, cwd=root,
                              stdin=subprocess.DEVNULL)
        assert done.returncode == 0, done.stdout + done.stderr
        return done.stdout
    if made_by == '0.9.5':
        shutil.copytree(str(ROOT / 'dev' / 'fixtures' / 'upgrade-0.9.5'),
                        root)
        for name in ('gitignore', 'purlin-095'):
            os.rename(os.path.join(root, ('_' if name == 'gitignore' else '.')
                                   + name),
                      os.path.join(root, '.' + name.split('-')[0]))
        os.makedirs(os.path.dirname(workflow), exist_ok=True)
        with open(workflow, 'w', encoding='utf-8') as handle:
            handle.write('on: push\n# reads login.proofs-unit.json\n')
        _committed(root)
    else:
        os.makedirs(root)
        _committed_empty(root)
        script('--project-root', '.', '--yes')
        if made_by == '0.10.4':
            path = os.path.join(root, '.purlin', 'config.json')
            with open(path, encoding='utf-8') as handle:
                text = handle.read()
            with open(path, 'w', encoding='utf-8') as handle:
                handle.write(re.sub(r'"version": "[^"]*"',
                                    '"version": "0.10.4"', text))
        else:
            for name in gone:
                os.remove(os.path.join(root, name))
        subprocess.run(['git', 'commit', '-qam', 'before the update'],
                       cwd=root, check=True)
    origin = str(tmp_path / 'origin.git')
    for args in (['init', '-q', '--bare', origin],
                 ['remote', 'add', 'origin', origin]):
        subprocess.run(['git'] + args, cwd=root, check=True)
    out = script(*words[3:])
    assert '[y/N]' not in out, out
    listed = subprocess.run(['git', 'ls-remote', 'origin'], cwd=root,
                            capture_output=True, encoding='utf-8')
    assert listed.stdout == ''
    assert update.pending(root) == []
    assert '→ Run: purlin:init --update' not in out, out
    assert [name for name in gone
            if not os.path.isfile(os.path.join(root, name))] == []
    if made_by == '0.9.5':
        assert os.path.isfile(workflow) and 'mine.yml' in out, out
    if made_by == 'two files gone':
        assert [name for name in gone if 'restored ' + name not in out] == []
