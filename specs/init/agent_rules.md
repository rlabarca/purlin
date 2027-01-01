# Feature: agent_rules

> Description: `.claude/rules/purlin.md`, a few lines Claude Code loads into every session and
>   every helper agent of a project: the project has rules, what a test that proves one is, and
>   which two commands matter. An agent that is not told breaks rules it never heard of.
> Scope: scripts/mcp/purlin/agent_rules.py, templates/agent-rules.md
> Stack: python3 (stdlib only, 3.9 floor)
> Highest-Rule: 5
> Highest-Proof: 6

## Rules

- RULE-1: After setup or an update, an agent working in a project, or in one below it, is told of the rules in at most 90 words, and one working in a folder no project holds is not
- RULE-4: Setup and the update write the file without asking, and one line says what was written; an upgrade from 0.9.5 of which nobody accepted a step writes nothing
- RULE-5: No file a person wrote or edited is lost to setup or the update

## Proof

- PROOF-1 (RULE-1): A project at the top folder of a repository and one in its folder `app` are each set up, then one in a folder of each; the first two hold `.claude/rules/purlin.md`, committed, with the plugin's text of at most 90 words, the repository above `app` holds none, and the one below another writes none and its status names none
- PROOF-4 (RULE-4): A project with neither the file nor `.purlin/evidence/README.md` is updated with nobody to answer; the file is written and committed alone, one line opens `Wrote .claude/rules/purlin.md, which tells an agent`, and the README alone is asked about
- PROOF-5 (RULE-5): `.claude/rules/purlin.md` holds other text, Purlin's text with a line added, bytes that are not UTF-8, or is a link or a folder, tracked and not; setup and the update each leave what it held at `.claude/rules/purlin-kept.md`, or `-2` where that is taken, say so in one line and write Purlin's text, git holding the kept file only where it held the first; a text any release shipped is written over and none is kept; and today's template is among those texts
- PROOF-6 (RULE-5): On Windows, each of the texts, the link and the folder of PROOF-5 is moved aside whole by setup and by the update, and a text of Purlin's own whose lines end `\r\n` is written over @env(windows)
