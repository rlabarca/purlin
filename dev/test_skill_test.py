"""What the test skill, `skills/test/SKILL.md`, tells a session to do about a
long run: the one proof of `specs/skills/skill_test.md`."""

from skill_checks import flat, read, skill_path

FULL_RUN = (
    'A full run with AI proofs outlasts one command: start it in the '
    'background, and say first that it reaches real models and takes '
    'minutes. Then wait for it to end and read its last lines before you '
    'say anything is done. The work is not finished while the run is going: '
    'never end a reply on a run still in progress.')


# purlin: skill_test PROOF-60
def test_the_skill_waits_for_a_full_run_to_end():
    assert FULL_RUN in flat(read(skill_path('test')))
