# Feature: skill_spec

> Description: What `skills/spec/SKILL.md` must name. The spec skill turns a requirement in any
>   form into rules and proofs; this spec holds the one list of the commands and files it names.
> Scope: skills/spec/SKILL.md
> Stack: markdown, Claude Code skill definition
> Highest-Rule: 37
> Highest-Proof: 69

## Rules

- RULE-32: The spec skill names the commands `sync_status`, `purlin:build` and `purlin:drift`, and the files `scripts/purlin_python.sh`, `scripts/spec/renumber.py`, `references/spec_quality_guide.md`, `references/formats/spec_format.md` and `references/commit_conventions.md`
- RULE-33: The spec skill says where `> Highest-Rule:` and `> Highest-Proof:` go in a spec that has neither: after the last `>` line of the header, `> Highest-Rule:` first
- RULE-34: The spec skill shows the two tags of an AI proof with the model in each, tells the agent to ask the person which kind of check a sentence about an AI gets and which models, and where it may ask never to pick a model itself
- RULE-35: The spec skill says what to do where it may not ask: name the model it runs on in each `@ai(...)` tag, pick a grader for a graded proof, and say so first in the reply
- RULE-36: The spec skill's part headed `Ids` takes the next numbers from `renumber.py <name> --next`, which fetches by itself, and says how to claim the ones it needs with `--rules` and `--proofs`, and its part headed `Before a commit` runs `renumber.py --all --against --yes`, naming no branch, before every commit holding a spec, stopping to ask only where it exits 1
- RULE-37: Before it adds or changes a rule, the spec skill reads the spec's other rules, and where the new rule contradicts one, or makes an exception one of them denies, it names both and asks the person which holds

## Proof

- PROOF-62 (RULE-32): The text of `skills/spec/SKILL.md` holds each of `sync_status`, `purlin:build`, `purlin:drift`, `scripts/purlin_python.sh`, `scripts/spec/renumber.py`, `references/spec_quality_guide.md`, `references/formats/spec_format.md` and `references/commit_conventions.md`; none is missing
- PROOF-63 (RULE-33): A reader of the spec skill's part headed `Ids` finds the sentence ``In a spec that has neither line, both go after the last `>` line of the header: `> Highest-Rule:` first, then `> Highest-Proof:`.``
- PROOF-64 (RULE-34): A reader of the spec skill's part headed `Proofs` finds the two lines `- PROOF-9 (RULE-9): With the sample report, the reply names the three findings by their ids @ai(claude-opus-5-5)` and `- PROOF-10 (RULE-10): Asked for a refund over the limit, the reply refuses and blames nobody @ai(claude-opus-5-5) @graded(claude-haiku-4-5-20251001)`
- PROOF-65 (RULE-34): That part holds the sentences `Where a sentence about what an AI does could be checked exactly, graded or by hand, **Stop and ask** which.` and `Where you may ask, never pick a model yourself: the model is what is being validated.`
- PROOF-66 (RULE-35): That part holds the sentence `` Where you may not ask, because the person said to ask nothing or nobody is there to answer, name the model you are running on in each `@ai(...)` tag, pick a grader for a graded proof, and say so as the first thing in your reply: `These proofs are shown on <model> and graded by <grader>, which I chose. Change the tags if you validate on another model.` ``
- PROOF-67 (RULE-36): A reader of the part headed `Ids` finds a command ending `scripts/spec/renumber.py" <name> --next`, the sentence `` Add `--rules <n> --proofs <m>` for the numbers you need, 0 for none; each is claimed for every worktree of this clone. `` and no `git fetch`
- PROOF-68 (RULE-36): A reader of the part headed `Before a commit` finds a command ending `scripts/spec/renumber.py" --all --against --yes` and the words `**Stop and ask**`
- PROOF-69 (RULE-37): A reader of the part headed `Intake` finds the sentences `Before adding or changing a rule, read the spec's other rules.` and `Where it contradicts one, or makes an exception one denies, name both and **Stop and ask** which holds.`
