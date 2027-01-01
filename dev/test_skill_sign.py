"""What the sign skill, `skills/sign/SKILL.md`, must name.

One test per proof of `specs/skills/skill_sign.md`. The check is `must_name`
in `dev/skill_checks.py`, and the lines the skill shows are compared with
the ones `scripts/review/sign.py` prints.
"""

import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

from sign_project import git, signing_key, write
from skill_checks import ROOT, flat, json_block_under, must_name, read, skill_path

sys.path.insert(0, str(ROOT / 'scripts' / 'mcp'))
sys.path.insert(0, str(ROOT / 'scripts' / 'review'))
import sign  # noqa: E402
from purlin import PURLIN_VERSION, frameworks  # noqa: E402

SIGN = str(ROOT / 'scripts' / 'review' / 'sign.py')

SKILL = skill_path('sign')

COMMANDS = ('purlin:sign', '--show', '--answers', '--check', '--version',
            'purlin:test --all --commit', 'git push origin')
PATHS = ('scripts/review/sign.py', '.purlin/runtime/signoff-answers.json',
         '.purlin/evidence/package/<version>.json', 'VERSION')


# purlin: skill_sign PROOF-63
def test_the_sign_skill_holds_each_of_its_seven_commands():
    text = flat(read(SKILL))
    assert [name for name in COMMANDS if name not in text] == []
    assert must_name('sign', commands=COMMANDS) == []


# purlin: skill_sign PROOF-64
def test_the_sign_skill_holds_each_path_it_must_name():
    text = flat(read(SKILL))
    assert [name for name in PATHS if name not in text] == []
    assert must_name('sign', paths=PATHS) == []


def blocks(text):
    """Each fenced block of a Markdown text, as its lines, indentation
    kept."""
    found, block = [], None
    for line in text.splitlines():
        if line.startswith('```'):
            if block is None:
                block = []
            else:
                found.append(block)
                block = None
        elif block is not None:
            block.append(line)
    return found


def in_order(block, lines):
    """True where the block holds each of `lines` as a whole line, in that
    order."""
    at = -1
    for line in lines:
        if line not in block[at + 1:]:
            return False
        at = block.index(line, at + 1)
    return True


WALK_LINES = ['AI proofs run on claude-opus-5-5: 12 proofs, 5 runs each.',
              '  Graded by an AI: 6 proofs, by claude-haiku-4-5-20251001.',
              '  AI outputs kept with the package: 60 of 60.',
              "To read before you sign: 1 weak, 6 proofs graded by an AI."]


# purlin: skill_sign PROOF-66
def test_the_sign_skill_shows_the_walks_four_lines_about_ai_proofs():
    found = [block for block in blocks(read(SKILL))
             if in_order(block, WALK_LINES)]
    assert len(found) == 1, found
    assert found[0].count(
        'To read before you sign: 1 weak, 6 proofs graded by an AI.') == 1
    # A line with another indent, or the lines in another order, is not it.
    assert not in_order([line.strip() for line in found[0]], WALK_LINES)
    assert not in_order(found[0], WALK_LINES[::-1])
    # They are the walk's own lines with these values.
    assert WALK_LINES == [
        sign.MODEL_LINE % ('claude-opus-5-5', '12 proofs', '5 runs'),
        sign.OVERVIEW_GRADED % ('6 proofs', 'claude-haiku-4-5-20251001'),
        sign.OVERVIEW_AI_OUTPUTS % (60, 60),
        sign.AUDIT_SHOWN % ', '.join(['1 weak', sign.GRADED_MANY % 6])]


CHECK_LINE = 'AI outputs beside the package that match their sha256: 59 of 60.'
GRADED_RUN = ('  refund_skill RULE-3: PROOF-6 on claude-opus-5-5, run 1 of 5, '
              'accepted by claude-haiku-4-5-20251001: The reply refuses, gives '
              'the limit as the reason and blames nobody.')


# purlin: skill_sign PROOF-67
def test_the_sign_skill_shows_the_check_line_and_one_graded_run():
    lines = [line for block in blocks(read(SKILL)) for line in block]
    assert lines.count(CHECK_LINE) == 1, CHECK_LINE
    assert lines.count(GRADED_RUN) == 1, GRADED_RUN
    assert CHECK_LINE == sign.AI_OUTPUTS_MATCH % (59, 60)
    assert GRADED_RUN == sign.AUDIT_GRADED % (
        'refund_skill', 'RULE-3', 'PROOF-6', 'claude-opus-5-5', 1, 5,
        sign.GRADE_WORDS[True], 'claude-haiku-4-5-20251001',
        'The reply refuses, gives the limit as the reason and blames nobody.')


CUE = ('Where the status shows Projects: or Part of:, or with --project, read '
       '${CLAUDE_PLUGIN_ROOT}/references/projects.md, "On every task".')


# purlin: skill_sign PROOF-68
def test_the_sign_skill_carries_the_projects_cue_once():
    lines = read(SKILL).splitlines()
    assert lines.count(CUE) == 1
    assert read(SKILL).count('references/projects.md') == 1


# --- the answers file the skill shows ------------------------------------------

ANSWERS = '.purlin/runtime/signoff-answers.json'
SIGNER = 'quinn.qa@example.com'
# A spec with one hand check and one tested rule: its name, then the two
# rule numbers.
HAND_SPEC = ('# Feature: %s\n\n'
             '> Description: A screen a person reads and a value a test '
             'reads.\n'
             '> Scope: src/%s.py\n\n'
             '## Rules\n\n'
             '- RULE-%d: The screen shows the colour of the tube\n'
             '- RULE-%d: The value is 1\n\n'
             '## Proof\n\n'
             '- PROOF-1 (RULE-%d): Open the screen for a red tube; it reads '
             '`red` @manual\n'
             '- PROOF-2 (RULE-%d): Call `value()`; it returns `1`\n')
HAND_TEST = ('from src.%s import value\n\n\n'
             '# purlin: %s PROOF-2\n'
             'def test_the_value_is_1():\n'
             '    assert value() == 1\n')


def _hand_check_project():
    """A project whose hand checks are `accession_screen RULE-1` and
    `sample_age RULE-6`, every other rule passing in evidence a real run
    committed, with a throwaway key to sign with."""
    root = tempfile.mkdtemp()
    for name, manual, tested in (('accession_screen', 1, 2),
                                 ('sample_age', 6, 5)):
        write(os.path.join(root, 'specs', 'lab', name + '.md'),
              HAND_SPEC % (name, name, manual, tested, manual, tested))
        write(os.path.join(root, 'src', name + '.py'),
              'def value():\n    return 1\n')
        write(os.path.join(root, 'tests', 'test_%s.py' % name),
              HAND_TEST % (name, name))
    write(os.path.join(root, 'src', '__init__.py'), '')
    write(os.path.join(root, 'VERSION'), '0.1.0\n')
    write(os.path.join(root, '.gitignore'),
          '.purlin/runtime/\n__pycache__/\n.pytest_cache/\n')
    write(os.path.join(root, '.purlin', 'config.json'),
          json.dumps({'version': PURLIN_VERSION,
                      'tests': frameworks.suggest(root)}))
    git(root, 'init', '-q', '-b', 'main')
    git(root, 'config', 'user.email', 'dev@example.com')
    git(root, 'config', 'user.name', 'Dev')
    git(root, 'config', 'commit.gpgsign', 'false')
    git(root, 'add', '-A')
    git(root, 'commit', '-q', '-m', 'chore: project under test')
    ran = subprocess.run(
        [sys.executable, os.path.join(ROOT, 'scripts', 'run', 'purlin_run.py'),
         '--all', '--test', '--commit', '--project-root', root],
        capture_output=True, text=True, encoding='utf-8')
    assert ran.returncode == 0, ran.stdout + ran.stderr
    signing_key(root, SIGNER)
    return root


def test_the_answers_file_the_sign_skill_shows_is_walked():
    answers = json_block_under(read(SKILL), 'Step 5')
    root = _hand_check_project()
    try:
        write(os.path.join(root, *ANSWERS.split('/')), json.dumps(answers))
        walk = subprocess.run(
            [sys.executable, SIGN,
             '--answers', ANSWERS], cwd=root,
            capture_output=True, text=True, encoding='utf-8')
        assert walk.returncode == 0, walk.stdout + walk.stderr
        signoffs = glob.glob(os.path.join(
            root, '.purlin', 'evidence', 'package', '0.1.0.signoffs',
            '*.json'))
        assert len(signoffs) == 1, signoffs
        with open(signoffs[0], encoding='utf-8') as handle:
            notes = json.load(handle)['notes']
        assert {'feature': 'accession_screen', 'rule': 'RULE-1',
                'result': 'pass', 'note': 'the tube is red'} in notes
        assert [(note['feature'], note['rule']) for note in notes] == [
            ('accession_screen', 'RULE-1'), ('sample_age', 'RULE-6')]
    finally:
        shutil.rmtree(root, ignore_errors=True)
