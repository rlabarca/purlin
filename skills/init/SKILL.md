---
name: init
description: Set a project up for Purlin, bring a project Purlin 0.9.5 set up to this version, or restore a file setup writes
---

# purlin:init

Set a project up for spec-driven development. **Paths.** Every `references/`, `templates/` and
`scripts/` path below is inside the plugin and is reached through `${CLAUDE_PLUGIN_ROOT}`; a
project carries none of them. Pass `project_root` on every Purlin tool call: the project folder, the nearest folder at or above the files you work on that holds `.purlin/config.json`.

Where the status shows Projects: or Part of:, or you pass --project, read references/projects.md.

A line marked **Stop and ask** is a question for the person: print it, end your turn, and act
only on their answer. Never answer it yourself.

## The one question

Setup asks one question and nothing else: `Commit the files setup wrote? [y/N]`. The default is
no; a yes commits them in one commit, `chore(init): set up Purlin`. It asks nothing about how the
tests run or what the project is called: the first `purlin:test` suggests the test commands, and
the project's name is read from the project's own files each time it is needed.

## Run it

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/init/scaffold.py" --project-root .
```

**Stop and ask** the question yourself. Pass `--yes` when they say yes to the commit; otherwise run
the script with its input empty, `< /dev/null`, so the question takes its default.

| Flag | What it does |
|------|--------------|
| `--project-root <dir>` | The project folder to set up |
| `--yes` | Commits setup's files that are not committed yet, without asking |
| `--update` | Brings a project Purlin 0.9.5 set up to the installed version, and restores a file setup writes to any other project that lacks one. See below |
| `--split <folder>` | Makes the folder a project of its own. **Stop and ask** before `--apply` |

A second run writes no file: what is there is kept. With `--yes` it commits what the first run
wrote.

## What setup writes

It writes `.purlin/` and `specs/`; `.purlin/config.json`; a block in `.gitignore`; and
`.purlin/evidence/` with one README saying what the folder holds. The folder for anchors,
`specs/_anchors/`, is made when the first anchor is written. It installs nothing in the project's
tests, and adds no git hook, no background job and no pipeline. The `.gitignore` block covers `.purlin/runtime/`, where a run's reports
land, and `purlin-report.html`, the dashboard page, which holds its own data and opens from
disk. `.purlin/evidence/` stays tracked. It prints every file it wrote, kept or copied, one per
line, then asks its question.

The settings file of a project with no parent holds two keys and no other; `version` is the plugin's `VERSION` file:

```json
{
  "version": "<the plugin's VERSION file>",
  "tests": []
}
```

In a folder below another project, setup also writes `name`, between `version` and `tests`: the
folder's own name, or its path's last two parts joined by `-` where another project below the
same root already goes by that name. It prints
`Nested project under <parent>. Its status lists this project from its next run.`, and names
the other name where it took one. `references/projects.md`, "A project's name", says what the
name does.

`tests` starts empty. The first `purlin:test` suggests a command for each test tool it recognises,
each with the flag that writes the report Purlin reads, and writes them together once the person
agrees. `references/supported_frameworks.md` shows every entry, and
`references/formats/marker_format.md` is the contract. Read and change the file with the
`purlin_config` tool rather than by hand, so a key the installed Purlin does not read is reported
instead of kept.

The file may hold one more key, `runs`: how many model runs the test of an AI proof gets on
each model, 3 where it is not set. Setup writes no `runs`: where a project wants another count
than 3, write it with the `purlin_config` tool.

Setup sets up no signing: `purlin:sign` checks for a key to sign with and, when there is none,
shows the commands that set one up.

## The refusals

Each names what is wrong and what fixes it, and writes nothing more:

- `This is not a git repository. Run git init, then purlin:init.`, exit 2.
- `.purlin/config.json cannot be read: <cause>. Fix the file by hand; nothing ran and nothing was saved.`, exit 1.
- `The files setup wrote are staged and not committed: <git's own message>`, where git refused
  the commit: fix what git named and commit them.

## Bringing a 0.9.5 project forward

`--update` reads the layout Purlin 0.9.5 leaves in a project. It asks before each migration, and
you put each of its questions to the person. Three steps:

1. **List.** Run it with its input empty, so every question takes its default, no, and nothing
   changes:

   ```bash
   sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/init/scaffold.py" --update --project-root . < /dev/null
   ```

   It prints each pending migration with its id, what it does and the files it touches, and
   under `config` the command it proposes for each test tool with the project's own command it
   was read from. It ends on `→ Run: purlin:init --update` and a line naming `--yes` and
   `--apply`, and prints no status.

2. **Stop and ask** the person about each migration listed and each proposed test command:
   whether to apply the migration, by what it does, and whether the command is the one the
   project uses. Take a corrected command word for word.

3. **Apply.** Pass each answer as a flag, so the script asks nothing:

   ```bash
   sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/init/scaffold.py" --update --project-root . --apply <id>,<id> --test-command "pytest=<command>"
   ```

| Flag | What it does |
|------|--------------|
| `--apply <id>[,<id>...]` | Applies exactly the migrations the person said yes to, and leaves the others pending |
| `--test-command <tool>=<command>` | Writes the command the person gave for that test tool, in place of the one proposed; once per tool |
| `--yes` | Applies every pending migration and uses each proposed command, when the person said yes to all of it |

A run that applied every pending migration ends on `→ Run: purlin:test --all --commit`. Run
that next, before any other command: every rule reads `not run` until it has. A test that fails
in that run and passes when its feature is run alone, with `purlin:test <feature>`, is the
project's own and not the update's. A run that left a
migration pending ends on `→ Run: purlin:init --update` and names each one still pending; do the
three steps again.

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
It prints `Applying <n> migrations: <ids>.`, one line of totals for each migration, then
`Purlin left these for you:` with the files that still hold text 0.9.5 used, and last
`These need you:` with the lines the person has to act on. Read those two parts to the person
as they are. A `CLAUDE.md`, an `AGENTS.md` or a file under `.claude/` stands first among what is
left, and is the one to change first: it tells the agent to write what this version does not
read. While a migration is pending the
status prints `→ Run: purlin:init --update`, and a test run stops and names it.

## Restoring a file setup writes

On a project 0.9.5 did not set up, the status prints `→ Run: purlin:init --update` where a file
setup writes is to restore: Purlin's lines in `.gitignore`, `.purlin/evidence/README.md`, the
`version` in `.purlin/config.json`, or the dashboard page at the project root. The same script
restores it, and none of the part above applies. Two steps:

1. **List.** Run the line of step 1 above. It prints `<n> files to restore in <folder>:` and one
   line per file, `<file>: <what the file is for>`, and ends on `→ Run: purlin:init --update`
   and `Nothing was restored. Add --yes to restore each file.`
2. **Stop and ask** the person whether to restore them, naming each file. On a yes, run it with
   `--update --project-root . --yes`.

It prints `Restoring <n> files: <files>.`, one line `restored <file>: <what the file is for>` for
each, and the commit, `chore(update): restore <files>`. It ends on the lines `purlin:status` ends
on, and the next step is the one they name.

## When you are done

Say what was written. The script ends on the lines `purlin:status` ends on, or, with no spec yet,
on `No specs found under specs/.` and the command that writes the first one. Name the next step
from what the tree shows:

- No specs and no code: `→ Run: purlin:spec "<one sentence about what the software must do>"`.
- Code but no specs: `→ Run: purlin:spec-from-code`.
- Specs but no tests: `→ Run: purlin:build <name>`.
- Specs and marked tests: `→ Run: purlin:test`, which suggests the test commands on its first run.
