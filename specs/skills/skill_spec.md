# Feature: skill_spec

> Description: What `skills/spec/SKILL.md` must name. The spec skill turns a requirement in any
>   form into rules and proofs; this spec holds the one list of the commands and files it names.
> Scope: skills/spec/SKILL.md, skills/build/SKILL.md, references/spec_quality_guide.md
> Stack: markdown, Claude Code skill definition
> Highest-Rule: 44
> Highest-Proof: 76

## Rules

- RULE-32: The spec skill names the commands `purlin:status`, `purlin:build` and `purlin:drift`, and the files `scripts/purlin_python.sh`, `scripts/spec/renumber.py`, `references/spec_quality_guide.md`, `references/formats/spec_format.md` and `references/commit_conventions.md`
- RULE-33: The spec skill says where `> Highest-Rule:` and `> Highest-Proof:` go in a spec that has neither: after the last `>` line of the header, `> Highest-Rule:` first
- RULE-34: The spec skill shows the two tags of an AI proof with the model in each, tells the agent to ask the person which kind of check a sentence about an AI gets and which models, and where it may ask never to pick a model itself
- RULE-35: The spec skill says what to do where it may not ask: name the model it runs on in each `@ai(...)` tag, pick a grader for a graded proof, and say so first in the reply
- RULE-36: The spec skill's part headed `Ids` takes the next numbers from `renumber.py <name> --next`, which fetches by itself, and says how to claim the ones it needs with `--rules` and `--proofs`, and its part headed `Before a commit` runs `renumber.py --all --against --yes`, naming no branch, before every commit holding a spec, stopping to ask only where it exits 1
- RULE-37: The spec skill sends the agent to `references/musts.md` for what is a rule, what happens when a request conflicts with one, and the closing report, and stops for the person only where the request's main intent is unclear; a consequence the request leaves unsaid is decided, built and reported
- RULE-40: A spec written in the shape the skill shows is read as the skill says: each rule has its proof, proven by a test whose comment names that proof
- RULE-41: The rules already recorded are looked up before a rule is written, with `purlin:status --covering`, and neither a whole status nor the spec files are read for it
- RULE-42: No skill has an agent reword a recorded rule or its proof for a new case of it: a line changes only where the request makes it false
- RULE-43: An agent resolves a merge in which nothing is decided without asking and says what it did, and asks wherever a number moves or both sides changed one line
- RULE-44: Asked to review the rules a project has, an agent removes none before a person has read, spec by spec, what protection is lost and said yes

## Proof

- PROOF-62 (RULE-32): The text of `skills/spec/SKILL.md` holds each of `purlin:status`, `purlin:build`, `purlin:drift`, `scripts/purlin_python.sh`, `scripts/spec/renumber.py`, `references/spec_quality_guide.md`, `references/formats/spec_format.md` and `references/commit_conventions.md`; none is missing
- PROOF-63 (RULE-33): A reader of the spec skill's part headed `Ids` finds the sentence ``In a spec that has neither line, both go after the last `>` line of the header: `> Highest-Rule:` first, then `> Highest-Proof:`.``
- PROOF-64 (RULE-34): A reader of the spec skill's part headed `Proofs` finds the two lines `- PROOF-9 (RULE-9): With the sample report, the reply names the three findings by their ids @ai(claude-opus-5-5)` and `- PROOF-10 (RULE-10): Asked for a refund over the limit, the reply refuses and blames nobody @ai(claude-opus-5-5) @graded(claude-haiku-4-5-20251001)`
- PROOF-65 (RULE-34): That part holds the sentences `Where a sentence about what an AI does could be checked exactly, graded or by hand, **Stop and ask** which.` and `Where you may ask, never pick a model yourself: the model is what is being validated.`
- PROOF-66 (RULE-35): That part holds the sentence `` Where you may not ask, because the person said to ask nothing or nobody is there to answer, name the model you are running on in each `@ai(...)` tag, pick a grader for a graded proof, and say so as the first thing in your reply: `These proofs are shown on <model> and graded by <grader>, which I chose. Change the tags if you validate on another model.` ``
- PROOF-67 (RULE-36): A reader of the part headed `Ids` finds a command ending `scripts/spec/renumber.py" <name> --next`, the sentence `` Add `--rules <n> --proofs <m>` for the numbers you need, 0 for none; each is claimed for every worktree of this clone. `` and no `git fetch`
- PROOF-68 (RULE-36): A reader of the part headed `Before a commit` finds a command ending `scripts/spec/renumber.py" --all --against --yes` and the words `**Stop and ask**`
- PROOF-69 (RULE-37): The text before the part headed `Procedure` says to read `references/musts.md` first; that part's only stop is the sentence opening `**Stop and ask**, once, only where the request's main intent is unclear`
- PROOF-72 (RULE-40): The example under `The shape`, with one test marked `purlin: login PROOF-1` and one `purlin: login PROOF-2`, is run; both markers are tied and both rules pass
- PROOF-73 (RULE-41): The part headed `Procedure` holds the command ending `scripts/run/purlin_status.py" --project-root . --covering <path> [<path>...]` before the step that writes the rules, and says ``Take no `purlin:status` first`` and `Open a spec only to change it`; the command, run on a project whose `login` covers the file, prints that spec's rules
- PROOF-74 (RULE-42): For a new command that must keep a recorded rule, the spec skill says to leave the rule's line as written and make the case a row in its test, and the build skill says the rule and its proof stay as written; neither says to widen or reword one
- PROOF-75 (RULE-43): The part headed `Renumbering` says that where the dry run prints `No need to ask`, the agent runs it with `--yes` without asking and says in one line what it did, and that anything else is asked; the script prints those words
- PROOF-76 (RULE-44): The spec skill sends such a request to the quality guide's section `Reviewing the rules a project has`; its steps there, in order, show a card for each spec that holds `Protection lost`, stop and ask, and only then remove a rule
