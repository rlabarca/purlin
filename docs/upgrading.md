# Upgrading

For the developer who set a project up with Purlin 0.9.5.

```
purlin:init --update
```

Ask your agent to update the project, or run it once, after the plugin updates. It brings the
project's layout to this release.
[RELEASE_NOTES.md](../RELEASE_NOTES.md) says what the release changes.

```mermaid
flowchart LR
    U["<b>purlin:init --update</b><br>applies what is pending"] --> C["<b>One commit</b><br>with a backup"]
    C --> T["purlin:test --all --commit"]
    T --> D(["Rules pass again"])
```

## Nothing counts until the project is upgraded

`purlin:status` prints only this after its first line:

```
This project was set up by Purlin 0.9.5. Nothing here counts until it is brought to <VERSION>.
→ Run: purlin:init --update
```

A test run stops and writes nothing.

## Your request is the yes

Your agent applies every pending migration and tells you what changed. It pushes nothing. It asks
only before removing a workflow file, which may be your own.

To choose instead, say so. The update then lists each migration with its id, what it does and the
files it touches, and one you turn down stays pending. Only the migrations your project needs are
listed.

| Migration | What it changes |
|-----------|-----------------|
| `design-refs` | removes each spec's design reference lines |
| `anchor-lines` | removes `> Requires:`, `> Global:` and `> Scope:` on an anchor: every anchor covers the whole project |
| `os-tags` | rewrites the Windows tag at the end of a proof to `@env(windows)` |
| `kind-tags` | drops the tag naming the kind of test, such as `@unit`; `@manual`, `@slow`, `@env(...)`, `@ai(...)` and `@graded(...)` stay |
| `untracked-files` | deletes the proof and run files 0.9.5 committed and its cache folder |
| `hooks` | deletes the git hooks 0.9.5 installed, and leaves a hook another tool wrote |
| `config` | writes `.purlin/config.json` holding `version` and `tests` alone |
| `evidence` | creates `.purlin/evidence/` with its README |
| `dashboard` | replaces `purlin-report.html` at the project root with the page the plugin ships |
| `workflows` | asks about each workflow under `.github/workflows/` that names a proof file |
| `lettered-proofs` | gives a proof such as `PROOF-7b` the next free number, in the spec and in its tests |
| `markers` | rewrites each 0.9.5 marker as one comment above the same test, `# purlin: <feature> PROOF-<n>`, and removes the lines naming what 0.9.5 used from `CLAUDE.md`, `AGENTS.md` and `.claude/` |
| `plugins` | removes the test plugins 0.9.5 copied into the project and what loaded them |

Under `config` the update proposes a command for each test tool, started the way your project
already starts it:

```
pytest: uv run --project pipeline pytest {files} --junitxml={report}
  package.json, "test:python", runs it as: uv run --project pipeline pytest pipeline/tests
Use this command for pytest? Press Enter to use it, or type the command to use instead:
```

Keep `{files}` and `{report}` in a command you type. A run puts the test files and the
report's path there.

To answer without typing:

| Flag | What it does |
|------|--------------|
| `--yes` | applies every pending migration and uses each proposed test command |
| `--apply <id>[,<id>...]` | applies the migrations named and leaves the others pending |
| `--test-command <tool>=<command>` | writes that command for the test tool; give it once per tool |

`--yes` and `--apply` remove no workflow. Each one that names a proof file is kept and named,
for you to remove by hand.

## Everything applied lands in one commit, with a backup

The update prints one line of totals for each migration, then the commit:

```
  anchor-lines: removed the lines naming anchors from 53 specs
  config: wrote the tests setting: pytest, vitest
  markers: rewrote 533 markers in 95 files
  committed 670def1 as chore(update): migrate to <VERSION> (anchor-lines, config, markers)
```

- Each file a migration rewrote is copied first to `.purlin/runtime/update-backup/`. Each
  change is listed in `update.log` there. Git ignores the folder.
- A file the update deleted is in git, at the commit before the update.
- The `verify:` commits 0.9.5 made stay in git as the earlier record.

Delete the backup folder once the tests pass.

## The update names what it left for you

It ends with three lists. It changes nothing in them.

- `Purlin left these for you:` names each file that still holds text 0.9.5 used. The files
  that instruct an agent come first. Change those first.
- `These need you:` names each line the update could not rewrite, with what to do.
- A test left with its 0.9.5 marker is not counted. Every status and every run names it until
  you rewrite it:

```
2 tests: marker from Purlin 0.9.5. It is not read. For each, write the proof with purlin:spec, put the comment above the test, and take the old tag out.
  tests/test_export.py:12  export RULE-3
  tests/test_lock.py:90  lock RULE-4
```

## Then run every test

```
purlin:test --all --commit
```

The evidence 0.9.5 kept is gone with its files. Every rule reads `not run` until this run:

```
476 rules. 0 pass their tests.
Left to do:
  476 rules to test: purlin:test
```

A test that fails in the full run and passes alone, with `purlin:test <feature>`, is a test of
the project's own. The upgrade did not change it.

The upgrade is done when `purlin:status` prints no `→ Run: purlin:init --update` line and
counts passing rules. From there the loop is the one [getting-started.md](getting-started.md)
walks.

## A project this release set up has nothing to upgrade

The command says so:

```
Nothing is pending: this project is at <VERSION>.
```

Where such a project lacks a file setup writes, `purlin:status` ends with
`→ Run: purlin:init --update`, and the command restores the file, in one commit. Your request is the yes here too. It restores five:

| File | What is restored |
|------|------------------|
| `.gitignore` | the lines for `.purlin/runtime/` and `/purlin-report.html` |
| `.purlin/config.json` | `version`, where it is not this release; `name`, `tests`, `runs` and `base` stay as they are |
| `.purlin/evidence/README.md` | the README, where there is none |
| `purlin-report.html` | the page the plugin ships, where the page at the project root is another |
| `.claude/rules/purlin.md` | the lines that tell your agent the project has rules, where they are missing or not this release's; what you wrote there is moved to `.claude/rules/purlin-kept.md` |

## Everyone on the project updates the plugin

`purlin:init --update` writes the release into `.purlin/config.json`. A checkout whose plugin is
older than that says so:

```
This project was set up by Purlin 0.11.1, newer than this plugin, 0.11.0. Run claude plugin update purlin@purlin --scope project.
```

`purlin:status` prints that line first and still answers. `purlin:test`, `purlin:audit`,
`purlin:sign` and `purlin:init --update` print it, ending `Nothing was recorded.`, and exit 1.

**Purlin 0.10.4 and earlier have no such check, and can undo the upgrade.** They read results
0.11.0 recorded as `out of date`, and tell their user to run `purlin:init --update`, which writes
the older version back and commits it. So everyone updates the plugin together. Where it happened,
a 0.11.0 status names the commit:

```
.purlin/config.json: version put back. 4f1c2ab changed it from 0.11.0 to 0.10.4, as an older plugin does. Run purlin:init --update.
```

## From 0.10.0 to 0.10.3

For a project set up with 0.10.0, 0.10.1, 0.10.2 or 0.10.3. Run `purlin:init --update` once.

- **What changes at once:** the `version` in `.purlin/config.json`, in one commit, and the page.
  No spec, test or result changes, and the results you have stay current.
- **Everyone updates the plugin together**, as the section above says.
- **A sign-off you have reads `1 commit since`**, because the update is a commit. To bring it
  current, run `purlin:test --all --commit`, which reuses each unchanged result without
  running its tests, then `purlin:sign`. A project that does not sign does neither.
- **Folders set up one by one become one tree.** Where one holds another, the outer is the parent,
  and its anchors now cover the inner ones: they read `out of date` until its next
  `purlin:test --all`. [monorepos.md](monorepos.md) shows what else a parent does.

Then read the next section.

## From 0.10.4 to 0.11.0

**Nothing is required, unless you sign from a saved answers file.** Run `purlin:init --update` as
for any release. Evidence written by 0.10.4 stays current, a parent's anchors over its child projects included, and the status is
faster. A sign-off reads `1 commit since` until you run
`purlin:test --all --commit`, which reuses the results, and sign again.

- **A settings edit puts no result out of date.** Where it changes the command that runs a
  feature's tests, `purlin:test --all` runs that feature again, and a sign-off refuses the old
  result.
- **A number written twice fails only its own rule**, until `purlin:spec` renumbers it.
- **A file git does not track counts.** One in a feature's scope that its tests did not run over puts
  the results out of date. Commit it or have git ignore it, then run `purlin:test --commit`.
- **Your agent is told the project has rules**, by `.claude/rules/purlin.md`, which the update
  writes and commits.
- **A hand check asks for a result**, pass, fail or not done, at your next sign-off. A saved
  answers file for `purlin:sign --answers` gives it as the `answer` of that stop.
- **The status shows each rule on one line**, up to 40 rules.
- **If your build already runs the marked tests**, add one step after them,
  `scripts/run/purlin_run.py --ci --from-report <report folder>`, before the code they test
  changes, and commit the evidence where your build keeps its work. For pytest set
  `junit_family=xunit1`; for jest set the four `JEST_JUNIT_*` variables
  [supported_frameworks.md](../references/supported_frameworks.md#reports-your-build-writes)
  lists.
- **If your work joins another branch than the default one**, name it in `.purlin/config.json`, as
  `"base": "origin/integration"`.
- **If you renumber by hand or with your own tool**, add
  `scripts/run/purlin_status.py --links --all-projects --against` to your pull request check,
  and drop the tool: `purlin:spec <spec>`, `purlin:build` and `purlin:test --commit` repair the
  branch's numbers before each commit holding a spec, as
  `scripts/spec/renumber.py --all --against --yes` does.
- **If you had a push hook of your own that checks ids**, replace its body with
  `scripts/run/purlin_status.py --links`.
