# Feature: skill_test

> Description: What a session with the test skill does about a run that outlasts one command: it
>   waits for the end and reads it before it says anything is done.
> Scope: skills/test/SKILL.md
> Stack: markdown, Claude Code skill definition
> Highest-Rule: 27
> Highest-Proof: 61

## Rules

- RULE-26: `skills/test/SKILL.md` tells a session to start a full run in the background where it will outlast one command, say first that it reaches real models and takes minutes, and wait for it to end and read its last lines before saying anything is done

## Proof

- PROOF-60 (RULE-26): The text of `skills/test/SKILL.md` holds the sentences `A full run with AI proofs outlasts one command: start it in the background, and say first that it reaches real models and takes minutes. Then wait for it to end and read its last lines before you say anything is done. The work is not finished while the run is going: never end a reply on a run still in progress.`
