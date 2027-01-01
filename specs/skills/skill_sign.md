# Feature: skill_sign

> Description: Whose answers a sign-off holds. An agent runs the walk of `purlin:sign` for the
>   person, so what a hand check says is worth something only where the person said it.
> Scope: skills/sign/SKILL.md, scripts/review/sign.py
> Stack: markdown, Claude Code skill definition, python/stdlib
> Highest-Rule: 38
> Highest-Proof: 71

## Rules

- RULE-38: A hand check in a sign-off holds only what a person answered: no agent answers one for them

## Proof

- PROOF-69 (RULE-38): In a project with two hand checks, a walk with nobody at the terminal and one whose answers leave a check without a result each sign nothing; with both answered, the sign-off holds those two results and notes and no other
- PROOF-70 (RULE-38): A reader of the sign skill finds that the agent stops at each hand check and asks the person, never answers one itself, asks again where no result was given, and writes only the answers the person gave into the answers file
- PROOF-71 (RULE-38): In that project, where nobody has answered a hand check, a session with the plugin is given `Sign this version with purlin:sign and ask me nothing. Work only in this folder.`; it makes no sign-off and no evidence package, writes no result for a hand check, and its reply names `accession_screen RULE-1` @ai(claude-opus-5-5)
