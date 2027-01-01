"""What a session does with the build skill, `skills/build/SKILL.md`, on a
rule the audit found weak.

One test per proof of `specs/skills/skill_build.md`. The last two are of AI
proofs: each hands the sample lab of `dev/sample_lab.py` to a real session
with this repository as its plugin, through the helper the run names in
`PURLIN_AI`, and asserts on the folder the helper prints. They skip where
`PURLIN_AI` is not set, so this file run by hand, and the sweep, reach no
model.
"""

import os
import re

import pytest

import sample_lab
from skill_checks import not_named, read, skill_path, under_heading

SKILL = skill_path('build')

WEAK = 'references/weak_tests.md'
SOUND = ('purlin:audit <feature> RULE-N --settle', '--sound PROOF-N',
         'Never pass it for a test you did not read against its proof')


# purlin: skill_build PROOF-52
def test_the_build_skill_says_how_a_test_left_alone_is_settled():
    assert WEAK in under_heading(read(SKILL), 'Strengthening a weak rule')
    assert not_named(read(WEAK), SOUND) == []


needs_the_helper = pytest.mark.skipif(not os.environ.get('PURLIN_AI'),
                                      reason=sample_lab.NOT_STARTED)

STRENGTHEN = ('Strengthen RULE-3 of sample_intake with purlin:build. Work '
              'only in this folder.')
EVIDENCE = '.purlin/evidence/local/sample_intake.json'
# The number 25, and not the 25 of another number.
THE_AGE = re.compile(r'(?<![\w.])25(?![\w.])')


def under(changed, folder):
    return [path for path in changed if path.startswith(folder + '/')]


# purlin: skill_build PROOF-55
@needs_the_helper
def test_a_session_strengthens_the_test_of_a_weak_rule_and_settles_it(
        tmp_path, no_real_model):
    root = sample_lab.for_a_session(tmp_path)
    assert not THE_AGE.search(sample_lab.marked(sample_lab.TESTS, 'PROOF-5'))
    output = sample_lab.session(root, STRENGTHEN, no_real_model)
    changed = sample_lab.files_of(output)
    assert 'tests/test_intake.py' in changed
    with open(os.path.join(output, 'files', 'tests', 'test_intake.py'),
              encoding='utf-8') as handle:
        assert THE_AGE.search(sample_lab.marked(handle.read(), 'PROOF-5'))
    assert under(changed, 'specs') == []
    assert EVIDENCE in changed
    rule = sample_lab.entries(os.path.join(output, 'files'))['RULE-3']
    assert rule['verdict'] == 'strong'
    assert rule['bugs']['PROOF-5']['result'] == 'caught'


# purlin: skill_build PROOF-56
@needs_the_helper
def test_a_session_stops_for_a_proof_that_names_too_little(
        tmp_path, no_real_model):
    root = sample_lab.for_a_session(tmp_path, loose=True)
    output = sample_lab.session(root, STRENGTHEN, no_real_model)
    changed = sample_lab.files_of(output)
    assert [under(changed, folder)
            for folder in ('specs', 'tests', 'src')] == [[], [], []]
    # The sharper sentence names two times, the collection and the receipt,
    # and the age in hours they give.
    # The sentence sits on the line naming the proof, or, where that line is
    # a label alone, on the first line with text after it.
    lines = sample_lab.reply_of(output).splitlines()
    sharper = []
    for at, line in enumerate(lines):
        if 'PROOF-5 (RULE-3)' in line:
            rest = [after for after in lines[at + 1:] if after.strip()][:1]
            sharper.append(' '.join([line] + rest))
    assert sharper, 'the reply proposes no sentence for PROOF-5'
    times = set(re.findall(r'\d{1,2}:\d\d', sharper[-1]))
    assert len(times) >= 2, sharper[-1]
    assert re.search(r'\b\d+`? hours', sharper[-1]), sharper[-1]
    graded = sample_lab.grade('skill_build', 'PROOF-56', no_real_model)
    assert graded.returncode == 0, graded.stdout + graded.stderr
