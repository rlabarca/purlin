# Feature: skill_init

> Description: What `skills/init/SKILL.md` must name. The init skill sets a project up for
>   Purlin, so its text is the only place a reader learns which script runs, with which
>   flags, and which files it writes.
> Scope: skills/init/SKILL.md
> Stack: markdown, Claude Code skill definition
> Highest-Rule: 90
> Highest-Proof: 105

## Rules

- RULE-87: The skill names what a reader needs to run setup: the line that runs `scripts/init/scaffold.py` through the interpreter lookup, `scripts/purlin_python.sh`, passing `--project-root`; only flags the script takes; the files setup writes, `.purlin/config.json`, `.purlin/evidence/` and `specs/`; and the references `references/supported_frameworks.md` and `references/formats/marker_format.md`
- RULE-88: A person's request to update a project is the yes for it: the skill has the agent apply the whole update without a question, say what changed and push nothing, use the plugin it is running and no other copy, and ask only before something of the person's would be lost, a workflow file that names a proof file
- RULE-89: For a project 0.9.5 did not set up the skill names the five files the update restores, and each line it quotes as printed is one the script prints there
- RULE-90: The skill says which tags the upgrade leaves at the end of a proof, the two AI tags among them, and that setup writes no `runs` setting

## Proof

- PROOF-2 (RULE-87): A reader of the init skill finds one line that runs `sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/init/scaffold.py"` with `--project-root`
- PROOF-24 (RULE-87): The setup script is asked for its usage with `--help`; it exits 0, and every flag the init skill hands a reader, on its lines that run the script, in its flag table and in each quoted run of flags in its sentences, is one the usage lists
- PROOF-42 (RULE-87): A reader of the init skill finds it names `.purlin/config.json`, `.purlin/evidence/`, `specs/`, `references/supported_frameworks.md` and `references/formats/marker_format.md`
- PROOF-99 (RULE-88): The skill's part on updating holds one line that runs the setup script, with `--update` and `--yes`, says before it that the request is the yes, and holds one `Stop and ask`, on removing a workflow file
- PROOF-100 (RULE-88): That line, run with nothing to answer from on a project 0.9.5 set up that holds a workflow naming a proof file, and on one this release set up whose `version` is `0.10.4`, asks nothing, leaves `workflows` alone pending on the first and nothing on the second, keeps the workflow, and pushes nothing to `origin`
- PROOF-105 (RULE-88): Before the line it runs, the skill's part on updating says that this plugin is the release to update to, and never to look up, fetch or install another copy
- PROOF-101 (RULE-89): The part on restoring names `.gitignore`, `.purlin/evidence/README.md`, `.purlin/config.json`, `.claude/rules/purlin.md` and the dashboard page
- PROOF-102 (RULE-89): That part quotes `Updating to Purlin <version>. Restoring <n> files: <files>.`, `restored <file>: <what the file is for>` and `chore(update): restore <files>`; the script run with `--update --yes` on a project this release set up, which lacks two of the files, prints `Updating to Purlin <version>. Restoring 2 files: .gitignore, .purlin/evidence/README.md.` first, `  restored .purlin/evidence/README.md: says what the evidence folder holds` third, and a fourth line ending `as chore(update): restore .gitignore, .purlin/evidence/README.md`
- PROOF-103 (RULE-90): A reader of the init skill finds ``; `@manual`, `@slow`, `@env(...)`, `@ai(...)` and `@graded(...)` stay;`` and the sentence ``Setup writes no `runs`: where a project wants another count than 3, write it with the `purlin_config` tool.``
