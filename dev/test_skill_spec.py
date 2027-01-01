"""What the spec skill, `skills/spec/SKILL.md`, has an agent ask, leave alone
and look up.

The tests with a comment above them prove `skill_spec`. The last two, that the
shape the skill shows is read and proven and that the lookup it names works,
are plain tests: `bash dev/run_tests.sh` and the workflow `tests.yml` run them.
"""

import os
import re
import subprocess
import sys

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
if DEV not in sys.path:
    sys.path.insert(0, DEV)

import suites  # noqa: E402
from sign_project import Project  # noqa: E402
from skill_checks import flat, read, skill_path, under_heading  # noqa: E402

SKILL = skill_path('spec')

AI_LINES = (
    '- PROOF-9 (RULE-9): With the sample report, the reply names the three '
    'findings by their ids @ai(claude-opus-5-5)',
    '- PROOF-10 (RULE-10): Asked for a refund over the limit, the reply '
    'refuses and blames nobody @ai(claude-opus-5-5) '
    '@graded(claude-haiku-4-5-20251001)')
ASKS = ('Where a sentence about what an AI does could be checked exactly, '
        'graded or by hand, **Stop and ask** which.',
        'Where you may ask, never pick a model yourself: the model is what '
        'is being validated.')
NO_ASKING = (
    'Where you may not ask, because the person said to ask nothing or '
    'nobody is there to answer, name the model you are running on in each '
    '`@ai(...)` tag, pick a grader for a graded proof, and say so as the '
    'first thing in your reply: `These proofs are shown on <model> and '
    'graded by <grader>, which I chose. Change the tags if you validate on '
    'another model.`')


def _proofs():
    return under_heading(read(SKILL), 'Proofs')


# purlin: skill_spec PROOF-64
def test_the_part_on_proofs_shows_the_two_tags_with_their_models():
    lines = _proofs().splitlines()
    assert [line for line in AI_LINES if line not in lines] == []


# purlin: skill_spec PROOF-65
@pytest.mark.parametrize('sentence', ASKS + (NO_ASKING,),
                         ids=['which check', 'may ask', 'may not ask'])
def test_the_part_on_proofs_leaves_the_model_to_the_person(sentence):
    assert sentence in flat(_proofs())


def _part(heading):
    return under_heading(read(SKILL), heading)


# purlin: skill_spec PROOF-75
def test_a_merge_that_decides_nothing_is_resolved_without_asking():
    part = flat(_part('Renumbering'))
    assert ('Where it prints `No need to ask`, run it with `--yes` without '
            'asking and say in one line what it did. Otherwise show every '
            'line it prints and **Stop and ask**') in part, part
    assert "'No need to ask: " in read('scripts/spec/renumber.py')


# purlin: skill_spec PROOF-74
def test_a_new_case_leaves_the_words_of_the_recorded_rule_alone():
    spec, build = flat(_part('Procedure')), flat(read(skill_path('build')))
    assert ('leave its line as written, even where it names only the old '
            'command: the new case is a row in its test. Change a line only '
            'where the request makes it false.') in spec
    assert ("such as a new command that must keep it, is a row in that "
            "test's table under the comment it has. The rule and its proof "
            'stay as written.') in build
    for text in (flat(read(SKILL)), build):
        assert re.search(r'\bwiden', text, re.I) is None


# purlin: skill_spec PROOF-76
def test_a_review_of_the_rules_asks_before_it_removes_one():
    named = ('`${CLAUDE_PLUGIN_ROOT}/references/spec_quality_guide.md`, '
             '"Reviewing the rules a project has"')
    assert named in flat(_part('Procedure'))
    guide = read('references/spec_quality_guide.md').split(
        '\n## Reviewing the rules a project has\n')[1]
    card = guide.index('1. Write a card for each spec')
    lost = guide.index('**Protection lost.**')
    ask = guide.index('2. **Stop and ask.** Remove nothing before a yes.')
    removes = guide.index('3. Make one commit per spec.')
    assert card < lost < ask < removes
    assert not re.search(r'\bremove\b', guide[:ask]), guide[:ask]


def test_a_spec_in_the_shape_the_skill_shows_is_read_counted_and_proven():
    # The example holds headings of its own.
    shape = read(SKILL).split('\n## The shape\n')[1].split('\n## Proofs\n')[0]
    shown = re.search(r'```markdown\n(.*?)```', shape, re.S).group(1)
    assert '`purlin: login PROOF-1`' in shape
    made = Project(spec=shown, config={'tests': [suites.pytest_suite()]})
    try:
        for path in ('src/auth.py', 'src/session.py'):
            with open(os.path.join(made.root, path), 'w') as handle:
                handle.write('ANSWER = 1\n')
        made.edit_test(''.join(
            '# purlin: login PROOF-%d\ndef test_%d():\n    assert True\n\n\n'
            % (n, n) for n in (1, 2)))
        done = subprocess.run(
            [sys.executable, os.path.join(os.path.dirname(DEV), 'scripts',
                                          'run', 'purlin_run.py'),
             '--test', '--project-root', made.root], capture_output=True,
            encoding='utf-8', cwd=made.root)
        assert done.returncode == 0, done.stdout + done.stderr
        assert 'Markers: 2 tied to a test, 0 not tied.' in done.stdout
        assert '2 rules. 2 pass their tests.' in done.stdout
    finally:
        made.close()


def test_the_rules_already_recorded_are_looked_up_before_one_is_written():
    part = _part('Procedure')
    command, = [line.strip() for line in part.splitlines()
                if '--covering' in line and line.strip().startswith('sh ')]
    assert command.endswith('scripts/run/purlin_status.py" --project-root . '
                            '--covering <path> [<path>...]'), command
    assert part.index('--covering') < part.index('Write the rules in')
    assert 'Take no `purlin:status` first' in flat(part)
    assert 'Open a spec only to change it' in flat(part)
    made = Project()
    try:
        done = subprocess.run(
            [sys.executable, os.path.join(os.path.dirname(DEV), 'scripts',
                                          'run', 'purlin_status.py'),
             '--project-root', '.', '--covering', 'src/login.py'],
            capture_output=True, encoding='utf-8', cwd=made.root)
        assert done.returncode == 0, done.stdout + done.stderr
        assert 'login RULE-1: ' in done.stdout, done.stdout
    finally:
        made.close()
