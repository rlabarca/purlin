# Feature: skill_init

> Description: What an agent does with a request to update a project: the whole update, unasked,
>   with the plugin it is running, stopping only before something of the person's would be lost.
> Scope: skills/init/SKILL.md
> Stack: markdown, Claude Code skill definition
> Highest-Rule: 90
> Highest-Proof: 105

## Rules

- RULE-88: A person's request to update a project is the yes for it: the skill has the agent apply the whole update without a question, say what changed and push nothing, use the plugin it is running and no other copy, and ask only before something of the person's would be lost, a workflow file that names a proof file

## Proof

- PROOF-99 (RULE-88): The skill's part on updating holds one line that runs the setup script, with `--update` and `--yes`, says before it that the request is the yes, and holds one `Stop and ask`, on removing a workflow file
- PROOF-100 (RULE-88): That line, run with nothing to answer from on a project 0.9.5 set up that holds a workflow naming a proof file, and on one this release set up whose `version` is `0.10.4`, asks nothing, leaves `workflows` alone pending on the first and nothing on the second, keeps the workflow, and pushes nothing to `origin`
- PROOF-105 (RULE-88): Before the line it runs, the skill's part on updating says that this plugin is the release to update to, and never to look up, fetch or install another copy
