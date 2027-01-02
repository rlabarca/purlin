# Feature: purlin_agent

> Description: What a skill and the agent definition tell an agent to run and to read works in a
>   person's own project: each option is one its script takes, each page named is there, and an
>   agent edits no other project of the repository unasked.
> Scope: agents/purlin.md, skills/, references/
> Stack: markdown, Claude Code agent definition
> Highest-Rule: 34
> Highest-Proof: 70

## Rules

- RULE-21: Every flag a skill writes on a line that runs a script is one that script takes
- RULE-29: The agent definition says, in two sentences, that before it edits a file the agent finds the project that owns it with `scripts/mcp/purlin/projects.py --owner` and, where that is another project, names the owner and stops; and that before building in a project with a project above it the agent reads the `## Rules` section of each anchor it inherits, and its proofs only where a test it writes or changes cites one; both hold only where the status shows `Projects:` or `Part of:`, so an agent in a repository of one project takes neither step
- RULE-33: Every file a skill or the agent definition names is there, a skill's references where the skill says they are, and no skill, agent definition or reference names a file under `dev/`, which a person's project does not have

## Proof

- PROOF-52 (RULE-21): Each `--flag` on a line of a `SKILL.md` naming a `scripts/**/*.py` is in that script's `--help`; the same check on a copy of the test skill passing `--nonesuch` to `purlin_run.py` lists `--nonesuch`
- PROOF-64 (RULE-29): The text of `agents/purlin.md` holds one sentence naming `scripts/mcp/purlin/projects.py --owner` and `stop`, and the sentence after it names `## Rules`, `inherited` and `proofs`
- PROOF-66 (RULE-29): The paragraph of `agents/purlin.md` naming `--owner` opens `Where the status shows` and names `Projects:` and `Part of:`, and the paragraph opening `The status returns the two facts` holds `out of date` and names no `--owner`
- PROOF-69 (RULE-33): Each path under `references/` in every `SKILL.md` opens on `${CLAUDE_PLUGIN_ROOT}/`, which Claude Code replaces with the plugin's folder, and names a file there; a line naming `references/musts.md` bare is listed
