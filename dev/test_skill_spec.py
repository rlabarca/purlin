"""What the spec skill, `skills/spec/SKILL.md`, must name and say.

One test for each proof of `specs/skills/skill_spec.md`. The check of the
names is `must_name` in `dev/skill_checks.py`.
"""

from skill_checks import flat, must_name, read, skill_path, under_heading

SKILL = skill_path('spec')

COMMANDS = ('sync_status', 'purlin:build', 'purlin:drift')
FILES = ('scripts/purlin_python.sh', 'scripts/spec/renumber.py',
         'references/spec_quality_guide.md',
         'references/formats/spec_format.md',
         'references/commit_conventions.md')


# purlin: skill_spec PROOF-62
def test_the_spec_skill_holds_each_command_and_file():
    text = flat(read(SKILL))
    assert [name for name in COMMANDS + FILES if name not in text] == []
    assert must_name('spec', commands=COMMANDS, paths=FILES) == []


WHERE_THE_LINES_GO = (
    'In a spec that has neither line, both go after the last `>` line of '
    'the header: `> Highest-Rule:` first, then `> Highest-Proof:`.')


# purlin: skill_spec PROOF-63
def test_the_spec_skill_says_where_the_two_highest_lines_go():
    text = read(SKILL)
    ids = text[text.index('\n## Ids\n'):]
    ids = ids[:ids.index('\n## ', 1)]
    assert WHERE_THE_LINES_GO in flat(ids)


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
def test_the_part_on_proofs_asks_which_check_and_where_it_may_ask_picks_no_model():
    part = flat(_proofs())
    assert [sentence for sentence in ASKS if sentence not in part] == []
    assert 'Where you may ask, never pick a model yourself' in part


# purlin: skill_spec PROOF-66
def test_the_part_on_proofs_says_what_to_do_where_it_may_not_ask():
    assert NO_ASKING in flat(_proofs())


def _part(heading):
    return under_heading(read(SKILL), heading)


# purlin: skill_spec PROOF-67
def test_the_ids_part_asks_for_the_next_numbers_and_claims_them():
    part = _part('Ids')
    assert 'git fetch' not in part
    assert ('Add `--rules <n> --proofs <m>` for the numbers you need, 0 for '
            'none; each is claimed for every worktree of this clone.') \
        in flat(part)
    assert any(line.rstrip().endswith('scripts/spec/renumber.py" <name> --next')
               for line in part.splitlines()), part


# purlin: skill_spec PROOF-68
def test_every_commit_of_a_spec_repairs_the_branchs_numbers_first():
    part = _part('Before a commit')
    assert any(line.rstrip().endswith(
        'scripts/spec/renumber.py" --all --against --yes')
        for line in part.splitlines()), part
    assert '**Stop and ask**' in part


# purlin: skill_spec PROOF-69
def test_the_intake_part_asks_which_of_two_contradicting_rules_holds():
    part = flat(_part('Intake'))
    for sentence in (
            "Before adding or changing a rule, read the spec's other rules.",
            'Where it contradicts one, or makes an exception one denies, '
            'name both and **Stop and ask** which holds.'):
        assert sentence in part, sentence
