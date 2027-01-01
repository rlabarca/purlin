# Feature: skill_spec

> Description: What the spec and build skills leave to the person: the model an AI proof is shown
>   on, the words of a recorded rule, a number two branches both took, and which rules go.
> Scope: skills/spec/SKILL.md, skills/build/SKILL.md, references/spec_quality_guide.md
> Stack: markdown, Claude Code skill definition
> Highest-Rule: 44
> Highest-Proof: 76

## Rules

- RULE-34: The spec skill shows the two tags of an AI proof with the model in each, tells the agent to ask the person which kind of check a sentence about an AI gets and which models, and where it may ask never to pick a model itself
- RULE-42: No skill has an agent reword a recorded rule or its proof for a new case of it: a line changes only where the request makes it false
- RULE-43: An agent resolves a merge in which nothing is decided without asking and says what it did, and asks wherever a number moves or both sides changed one line
- RULE-44: Asked to review the rules a project has, an agent removes none before a person has read, spec by spec, what protection is lost and said yes

## Proof

- PROOF-64 (RULE-34): A reader of the spec skill's part headed `Proofs` finds the two lines `- PROOF-9 (RULE-9): With the sample report, the reply names the three findings by their ids @ai(claude-opus-5-5)` and `- PROOF-10 (RULE-10): Asked for a refund over the limit, the reply refuses and blames nobody @ai(claude-opus-5-5) @graded(claude-haiku-4-5-20251001)`
- PROOF-65 (RULE-34): That part holds the sentences `Where a sentence about what an AI does could be checked exactly, graded or by hand, **Stop and ask** which.` and `Where you may ask, never pick a model yourself: the model is what is being validated.`
- PROOF-74 (RULE-42): For a new command that must keep a recorded rule, the spec skill says to leave the rule's line as written and make the case a row in its test, and the build skill says the rule and its proof stay as written; neither says to widen or reword one
- PROOF-75 (RULE-43): The part headed `Renumbering` says that where the dry run prints `No need to ask`, the agent runs it with `--yes` without asking and says in one line what it did, and that anything else is asked; the script prints those words
- PROOF-76 (RULE-44): The spec skill sends such a request to the quality guide's section `Reviewing the rules a project has`; its steps there, in order, show a card for each spec that holds `Protection lost`, stop and ask, and only then remove a rule
