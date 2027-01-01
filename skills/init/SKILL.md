---
name: init
description: Set a project up for Purlin, bring a project Purlin 0.9.5 set up to this version, or restore a file setup writes
---

# purlin:init

Set a project up for spec-driven development. **Paths.** Every `references/`, `templates/` and
`scripts/` path below is inside the plugin and is reached through `${CLAUDE_PLUGIN_ROOT}`. Pass `project_root` on every Purlin tool call: the project folder, the nearest folder at or above the files you work on that holds `.purlin/config.json`.

Where the status shows Projects: or Part of:, or with --project, read ${CLAUDE_PLUGIN_ROOT}/references/projects.md, "On every task".

A line marked **Stop and ask** is a question for the person: print it, end your turn, and act
only on their answer. Never answer it yourself.

## The one question

Setup asks one question and nothing else: `Commit the files setup wrote? [y/N]`. The default is
no; a yes commits them in one commit, `chore(init): set up Purlin`. It says how it set the tests
to run and asks nothing about it. The project's name is read from the project's own files each time
it is needed.

## Run it

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/init/scaffold.py" --project-root .
```

**Stop and ask** the question yourself. Pass `--yes` when they say yes to the commit; otherwise run
the script with its input empty, `< /dev/null`, so the question takes its default. Where the person
named a test tool, pass it: `--test-tool pytest`.

| Flag | What it does |
|------|--------------|
| `--project-root <dir>`, `--project <name\|path>` | The project folder to set up |
| `--yes` | Commits setup's files that are not committed yet, without asking |
| `--test-tool <tool>` | Writes that tool's test command: `pytest`, `vitest`, `jest`, `dotnet`, `go`, `sql` or `shell`; once per tool |
| `--update` | Brings the project up to the installed version. See "Updating a project" |
| `--split <folder>` | Makes the folder a project of its own. **Stop and ask** before `--apply` |

A second run writes nothing; with `--yes` it commits what the first run wrote.

## What setup writes

It writes `.purlin/` and `specs/`; `.purlin/config.json`; a block in `.gitignore`; and
`.purlin/evidence/` with one README saying what the folder holds. The folder for anchors,
`specs/_anchors/`, is made when the first anchor is written. It installs nothing in the project's
tests, and adds no git hook, no background job and no pipeline. The `.gitignore` block covers `.purlin/runtime/`, where a run's reports
land, and `purlin-report.html`, the dashboard page. `.purlin/evidence/` stays tracked. It writes `.claude/rules/purlin.md` too, unasked: a few
lines telling an agent the project has rules. What a person wrote there is kept beside it. It
prints every file it wrote, kept or copied, then asks its question.

The settings file holds two keys and no other; `version` is the plugin's `VERSION` file:

```json
{
  "version": "<the plugin's VERSION file>",
  "tests": [<one entry per test tool>]
}
```

`tests` gets the entry of the tool named, or of the one tool found, and setup prints a line saying
so. With none or several found it stays empty, and the first `purlin:test` sets it. `${CLAUDE_PLUGIN_ROOT}/references/supported_frameworks.md` shows every entry, and `${CLAUDE_PLUGIN_ROOT}/references/formats/marker_format.md` is the contract. Read and change the file with the
`purlin_config` tool rather than by hand, so a key the installed Purlin does not read is reported
instead of kept.

The file may hold `base`, the branch the project's work joins where it is not the default one, and
`runs`: how many model runs the test of an AI proof gets on
each model, 3 where it is not set. Setup writes no `runs`: where a project wants another count
than 3, write it with the `purlin_config` tool.

Setup sets up no signing: `purlin:sign` checks for a key to sign with and, when there is none,
shows the commands that set one up.

## The refusals

Each names what is wrong and what fixes it, and writes nothing more:

- `This is not a git repository. Run git init, then purlin:init.`, exit 2.
- `.purlin/config.json cannot be read: <cause>. Fix the file by hand; nothing ran and nothing was saved.`, exit 1.
- Under `--update`, a line holding `newer than this plugin`, exit 1: the person updates the plugin.
- `The files setup wrote are staged and not committed: <git's own message>`, where git refused
  the commit: fix what git named and commit them.

## Updating a project

A person's request to update is the yes for all of it. Ask nothing first.
This plugin is the release to update to: never look up, fetch or install another copy. Run:

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/init/scaffold.py" --update --project-root . --yes
```

Then say in a few lines what it changed. It commits, and never pushes. **Stop and ask** only before removing a workflow file that names a proof
file: the run keeps and names each, since it may be the person's own.

## Bringing a 0.9.5 project forward

On a project 0.9.5 set up, that command applies each migration and takes the test command each tool
is run by now. Where the person wants to choose, the same line with `< /dev/null` in place of `--yes`
lists each migration by its id and changes nothing, and these flags give their answers:

| Flag | What it does |
|------|--------------|
| `--apply <id>[,<id>...]` | Applies these migrations and leaves the others pending |
| `--test-command <tool>=<command>` | Writes the command the person gave for that test tool, word for word; once per tool |

A run that applied every pending migration ends on `→ Run: purlin:test --all --commit`. Run
that next, before any other command: every rule reads `not run` until it has. A test that fails
in that run and passes when its feature is run alone, with `purlin:test <feature>`, is the
project's own and not the update's. A run that left a
migration pending ends on `→ Run: purlin:init --update` and names each one still pending.

Between them the migrations:

- rewrite or remove each line 0.9.5 wrote into a spec that this version does not read, the tag
  naming a kind of test at the end of each proof included; `@manual`, `@slow`, `@env(...)`, `@ai(...)` and `@graded(...)` stay;
- remove the files 0.9.5 kept that this version does not use, and its two git hooks;
- name each workflow that names a proof file. `--yes` and `--apply` remove none: each is kept and
  named, and the person removes it by hand;
- rewrite `.purlin/config.json` to `version` and `tests`, writing `tests` from the frameworks
  the old settings named, with the command the project runs each test tool by, and naming every
  key they drop;
- write `.purlin/evidence/` with its README;
- replace the dashboard page at the project root;
- give each proof numbered with a letter, such as `PROOF-7b`, the next free number in its spec;
- rewrite each 0.9.5 marker as one comment above the same test, and remove a docstring line of
  that test that holds nothing but a 0.9.5 tag; in the same migration, remove each line naming
  what 0.9.5 used from `CLAUDE.md`, `AGENTS.md` and the files under `.claude/`, a list item
  whole and a sentence of a paragraph alone;
- remove what loaded 0.9.5's test plugins from the project's test configuration.

Every file it rewrites is first copied to `.purlin/runtime/update-backup/`, which git ignores;
a file it deletes is in git, at the commit before the update.
It commits what it applied in one commit, `chore(update): migrate to <version> (<migrations>)`.
It prints `Updating to Purlin <version>. Applying <n> migrations: <ids>.`,
one line of totals for each migration, then
`Purlin left these for you:` with the files that still hold text 0.9.5 used, and last
`These need you:` with the lines the person has to act on. Read those two parts to the person
as they are. Change a `CLAUDE.md`, an `AGENTS.md` or a file under `.claude/` first: it tells the
agent to write what this version does not read. While a migration is pending the
status prints `→ Run: purlin:init --update`, and a test run stops and names it.

## Restoring a file setup writes

On any other project the same command restores what setup writes and the project lacks: Purlin's
lines in `.gitignore`, `.purlin/evidence/README.md`, the `version` in `.purlin/config.json`,
`.claude/rules/purlin.md`, and the dashboard page at the project root. Until then the status prints
`→ Run: purlin:init --update`.

It prints `Updating to Purlin <version>. Restoring <n> files: <files>.`,
one line `restored <file>: <what the file is for>` for
each, and the commit, `chore(update): restore <files>`. Of `.purlin/config.json`, and of `.claude/rules/purlin.md` where its words alone changed, each says `update`. It ends on the lines `purlin:status` ends
on, and the next step is the one they name.

## When you are done

Say what was written. The script ends on the lines `purlin:status` ends on, or, with no spec yet,
on `No specs found under specs/.` and the command that writes the first one. Name the next step
from what the tree shows:

- No specs and no code: `→ Run: purlin:spec "<one sentence about what the software must do>"`.
- Code but no specs: `→ Run: purlin:spec-from-code`.
- Specs but no tests: `→ Run: purlin:build <name>`.
- Specs and marked tests: `→ Run: purlin:test`.
