# Several projects in one repository

For a team whose repository holds several components, each with its own specs, tests,
evidence and sign-off, under a root that holds the rules for all of them.

[projects.md](../references/projects.md) gives the exact rules. This page teaches them.

## What a monorepo looks like to Purlin

A project is a folder holding `.purlin/config.json`. One repository may hold several, at any
depth. The nearest project folder above another is its parent, and the folders below it are its
children.

```mermaid
flowchart TD
    R["<b>The root</b><br>.purlin/ at the top<br>anchors and integration tests"] --> A["<b>components/a</b><br>.purlin/"]
    R --> B["<b>components/b</b><br>.purlin/"]
    B --> S["<b>components/b/sub</b><br>.purlin/"]
```

- **The `.purlin/` folder is the boundary.** There is no list of projects to keep. A folder
  becomes a child when `purlin:init` sets it up, and its parent lists it from its next run.
- **Each file belongs to one project**: the nearest project folder above it. The root's specs,
  tests and fingerprint leave its children's folders out.
- **A project summarizes its direct children.** The root above shows a row for `components/a`
  and one for `components/b`, and the row for `components/b` rolls up `components/b/sub`.
- **Siblings never read each other.** `components/a` knows nothing of `components/b`.

## Set it up

Every project of a monorepo is set up from one session at the root. `purlin:init` sets up the
root, `purlin:init --project <folder>` sets up a folder below it, and `--project` and
`--all-projects` reach the projects below for every step after that. No `cd` and no second
session is needed. Pick the case that matches the repository:

| The repository | Steps |
|---|---|
| New, no code yet | `purlin:init`, `purlin:init --project <folder>` for each component, specs, then the first test run |
| Code, no Purlin yet | The same, with `purlin:spec-from-code --project <folder>` writing each component's specs once every component is set up, and the root's own specs last |
| Components set up, no root | The top folder prints `No Purlin project here. <n> projects below: <paths>. ...`: run `purlin:init` there, then the first test run |
| One Purlin project already | `purlin:init --split <folder>` for each component; `purlin:init --project <folder>` for one added later |

The examples below are a shop with two components, `components/cart` and
`components/search`, each a Python module with a pytest test.

### A new repository

**1. Set up the root.** Run `purlin:init` and answer yes to its one question,
`Commit the files setup wrote? [y/N]`. `--yes` commits without asking: an agent passes it only
where you have agreed to the commit.

```text
wrote .purlin/
wrote specs/
wrote .purlin/config.json
wrote .gitignore
wrote .purlin/evidence/
wrote .purlin/evidence/README.md
copied scripts/report/dist/purlin-report.html to purlin-report.html
wrote .claude/rules/purlin.md
Wrote .claude/rules/purlin.md, which tells an agent working here that the project has rules. Claude Code loads it by itself.
Committed 719907a, the files setup wrote:
  .purlin/config.json
  .gitignore
  .purlin/evidence/README.md
  .claude/rules/purlin.md

No specs found under specs/.
→ Run: purlin:spec <name> to write the first spec.
```

**2. Set up each component.** Run `purlin:init --project components/cart`, then
`purlin:init --project components/search`. A folder that is not there yet is created first,
and the output opens on `wrote <folder>/`; the `wrote` lines after it are paths from the
child's folder. Each sets its folder up as `purlin:init` run in that folder would, and commits
with the child's name in front:

```text
wrote components/cart/
wrote .purlin/
wrote specs/
wrote .purlin/config.json
wrote .gitignore
wrote .purlin/evidence/
wrote .purlin/evidence/README.md
copied scripts/report/dist/purlin-report.html to purlin-report.html
Nested project under the root. Its status lists this project from its next run.
Committed 93f78f6, the files setup wrote:
  .purlin/config.json
  .gitignore
  .purlin/evidence/README.md

No specs found under specs/.
→ Run: purlin:spec <name> --project cart to write the first spec.
```

Run from the root, every command it names carries `--project cart`, so you run it where you are.

```text
search: chore(init): set up Purlin
cart: chore(init): set up Purlin
chore(init): set up Purlin
```

`--project` takes one folder per run, as a path from the root or, for a project already set up,
its name. Setup takes a folder, and creates a missing one, only at a relative path inside the
root's folder, links followed, with no `..`, `.`, `.purlin` or `.git` part; a bare name no project
has, such as `cart`, is the folder `cart` at the root. Any other path is refused, and nothing is
written:

```text
../elsewhere: no folder to set up. No project below this one has that name, and setup creates a folder only at a relative path inside this project, with no .., ., .purlin or .git part. Run purlin:init --project with a path below this project.
```

**3. Write the specs.** `<name>:<spec>` names a spec of one project from the root:
`purlin:spec cart:total` writes `components/cart/specs/`, and `purlin:build cart:total` writes
the code and its marked tests in `components/cart`.

**4. Run every project's tests.** `purlin:test --all --commit --all-projects` runs each project
below, then the root. A project with no `tests` setting suggests one and asks before writing
it:

```text
cart: not met, 0 features run, 0 carried
search: not met, 0 features run, 0 carried

cart:
No test command is set in .purlin/config.json, so nothing ran.
Suggested for pytest: python3 -m pytest {files} --junitxml={report}
Suggested tests setting: [{"name": "pytest", "run": "python3 -m pytest {files} --junitxml={report}", "report": ".purlin/runtime/reports/pytest.xml", "format": "junit", "files": ["**/test_*.py", "**/*_test.py", "**/tests/**", "**/test/**"]}]
Write this tests setting to .purlin/config.json and commit that file? [y/N]
...
```

Each project's output opens on its name, so you know which project a question is about.

On a yes the run writes each project's setting, commits it in that project and runs:

```text
cart: met, 1 feature run, 0 carried
search: met, 1 feature run, 0 carried

Purlin status: shop, plugin 0.11.0
Tests: met
Sign-off: not signed
Projects: 2 · 2 met · 0 signed
...
```

The root has no spec of its own yet, so it runs nothing and ends on its status, which step 5
shows whole. Its anchors and integration tests come later ("Rules across the repo").

**5. Read the root.** `purlin:status` lists each project below:

```text
Purlin status: shop, plugin 0.11.0
Tests: met
Sign-off: not signed
Projects: 2 · 2 met · 0 signed
Dashboard: purlin-report.html (purlin:status --open opens it)

Project                    Tests  Sign-off    Rules   Next
──────────────────────────────────────────────────────────────────────────────────
cart    components/cart    met    not signed  1 of 1  purlin:sign --project cart
search  components/search  met    not signed  1 of 1  purlin:sign --project search
──────────────────────────────────────────────────────────────────────────────────

2 projects not signed at their code: purlin:sign
```

The root has no rule of its own, so it counts none and its last line speaks for the projects
below: `<n> projects not met: purlin:test --all-projects` while one is not met, then the
projects with no spec, then those not signed. `Tests: met` is the root's own fact.

Each project made its own commits, its name in front:

```text
search: purlin: evidence at 53c7ab5
search: purlin: specs, tests and settings for matches
search: purlin: specs, tests and settings
cart: purlin: evidence at 31463a2
cart: purlin: specs, tests and settings for total
cart: purlin: specs, tests and settings
```

### A repository with code and no Purlin

The same shop, its code and tests already committed, with a `pytest.ini` at the top folder that
runs every test from there.

**1. Set up the root, then each component, before any spec.** `purlin:init`, then
`purlin:init --project components/cart` and `purlin:init --project components/search`, each
answered yes to `Commit the files setup wrote? [y/N]`. The output is the one above; where a
folder holds code, a component's ends on:

```text
No specs found under specs/.
→ Run: purlin:spec-from-code --project cart to write the specs this code already implies.
```

Pass over that line at the root until every component is set up. Until then the root sees the
components' code as its own: specs written then are the root's, scoped into the components, and
each is dropped later as `scope reaches into another project`. The root's own specs, its anchors
and integration tests, come after step 3 ("Rules across the repo").

**2. Write each component's specs from its code.** `purlin:spec-from-code --project components/cart`,
then `purlin:spec-from-code --project components/search`. Each reads the code and tests of its
own folder and writes that project's specs and test markers. At the root, `purlin:spec-from-code`
reads the root's own folders alone, and names each project below that holds no spec yet.

**3. Run every project's tests.** `purlin:test --all --commit --all-projects`. The suggested
setting carries `"cwd": "."`, because the test setup is at the top folder:

```text
cart: not met, 0 features run, 0 carried
search: not met, 0 features run, 0 carried

cart:
No test command is set in .purlin/config.json, so nothing ran.
Suggested for pytest: python3 -m pytest {files} --junitxml={report}
Suggested tests setting: [{"name": "pytest", "run": "python3 -m pytest {files} --junitxml={report}", "report": ".purlin/runtime/reports/pytest.xml", "format": "junit", "files": ["**/test_*.py", "**/*_test.py", "**/tests/**", "**/test/**"], "cwd": "."}]
Write this tests setting to .purlin/config.json and commit that file? [y/N]
...
```

On a yes each project's tests run from the top folder, and the root's status reads as in
step 5 above. A workspace tool that runs one package by its path takes `{project}`, the child's
path, in its command: "Tests that run from the top folder" below has the setting.

### A repository that is already one project

`purlin:init --split <folder>` makes a folder into a child, moving the specs whose scope lies
inside it. It shows a dry run first. Here `frames` is scoped both inside the folder and in
`libs/common/`, and `--include frames` moves it anyway:

```text
purlin:init --split components/vision --include frames

Project vision at components/vision.
Setup in components/vision:
  writes .purlin/
  writes specs/
  writes .purlin/config.json
  writes .gitignore
  writes .purlin/evidence/
  writes .purlin/evidence/README.md
  copies purlin-report.html
Specs to move: 3
  specs/vision/calibrate.md → components/vision/specs/vision/calibrate.md
    Scope: src/calibrate.py
  specs/vision/detect.md → components/vision/specs/vision/detect.md
    Scope: src/detect.py
  specs/vision/frames.md → components/vision/specs/vision/frames.md
    Scope: src/frames.py, /libs/common/**
Tests that move with the folder: 2 files.
  components/vision/tests/test_calibrate.py
  components/vision/tests/test_detect.py
Tests outside components/vision that cite these specs:
  tests/integration/test_pipeline.py: detect, frames
  move these into components/vision, or keep them as root integration tests
  --move-tests <glob> moves the ones it matches into components/vision/tests/.
Tests setting for vision:
  pytest: files tests/test_*.py, cwd "."
Evidence stays where it is and is not carried.
Dry run: nothing was changed. Run purlin:init --split components/vision --include frames --apply to split.
```

- each spec whose `> Scope:` lies wholly inside the folder moves to the child's `specs/`, and
  its scope paths are rewritten from the child's folder;
- the marked tests inside the folder move with it, and those outside are listed for you to
  decide: `--move-tests <glob>` moves the ones it matches into the child's `tests/`;
- a spec whose scope straddles the folder's edge stays unless you name it with `--include`,
  and its paths outside the folder become shared paths;
- anchors stay at the root, where they cover the child too.

Without `--include frames`, the same dry run leaves `frames` where it is:

```text
Specs across the edge of components/vision, not moved: 1
  specs/vision/frames.md: libs/common/** outside. Pass --include frames to move it, those as shared paths.
```

`--name <name>` gives the child another name than its folder's. With `--apply` it makes one
commit and ends on:

```text
Committed cda4f7b, chore(init): split components/vision into project vision.

Run purlin:test --all --project vision.
```

The evidence is not carried across.
`references/projects.md`, "Splitting a project", has every case and refusal.

Split each component the same way, one `--split` per run, then run
`purlin:test --all --commit --all-projects` at the root.

### Adding a component to a monorepo

A new folder becomes a project the same way, from the root. Here `components/ship` holds its
code, a test and a spec, committed. `purlin:init --project components/ship`, answered yes, keeps
the `specs/` folder it finds:

```text
wrote .purlin/
kept specs/
wrote .purlin/config.json
wrote .gitignore
wrote .purlin/evidence/
wrote .purlin/evidence/README.md
copied scripts/report/dist/purlin-report.html to purlin-report.html
Nested project under the root. Its status lists this project from its next run.
Committed 7f71da7, the files setup wrote:
  .purlin/config.json
  .gitignore
  .purlin/evidence/README.md

1 rule. 0 pass their tests.
Left to do:
  1 rule to test: purlin:test --project ship
```

`purlin:test --all --commit --all-projects` then carries forward what has not changed, suggests
the new project's setting and, on a yes, runs it. The root ends on:

```text
search: met, 0 features run, 1 carried
ship: met, 1 feature run, 0 carried
...
Project                    Tests  Sign-off    Rules   Next
──────────────────────────────────────────────────────────────────────────────────
search  components/search  met    not signed  1 of 1  purlin:sign --project search
ship    components/ship    met    not signed  1 of 1  purlin:sign --project ship
──────────────────────────────────────────────────────────────────────────────────
```

`purlin:test --all --commit --project ship` runs the new project alone.

A component with no code yet is set up the same way, and its folder need not exist. From the
root of the shop, `purlin:init --project components/c1`, answered yes, creates the folder first:

```text
wrote components/c1/
wrote .purlin/
wrote specs/
wrote .purlin/config.json
wrote .gitignore
wrote .purlin/evidence/
wrote .purlin/evidence/README.md
copied scripts/report/dist/purlin-report.html to purlin-report.html
Nested project under the root. Its status lists this project from its next run.
Committed d0e07d2, the files setup wrote:
  .purlin/config.json
  .gitignore
  .purlin/evidence/README.md

No specs found under specs/.
→ Run: purlin:spec <name> --project c1 to write the first spec.
```

With `components/c2` set up the same way, the root's `Next` names each new project's first
spec, the same command its own status names, and no sign-off until it has a rule:

```text
Project                    Tests  Sign-off    Rules   Next
─────────────────────────────────────────────────────────────────────────────────────
c1      components/c1      met    not signed  0 of 0  purlin:spec <name> --project c1
c2      components/c2      met    not signed  0 of 0  purlin:spec <name> --project c2
cart    components/cart    met    not signed  1 of 1  purlin:sign --project cart
search  components/search  met    not signed  1 of 1  purlin:sign --project search
─────────────────────────────────────────────────────────────────────────────────────
```

The root's last line names them first, as they come before a sign-off:

```text
2 projects with no spec: purlin:spec <name> --project c1 and purlin:spec <name> --project c2
```

A folder that holds code reads `purlin:spec-from-code --project <name>` there instead.

### A child's name

`purlin:init` writes the folder's name as the child's `name`, in `.purlin/config.json`:

```json
{
  "version": "0.11.0",
  "name": "a",
  "tests": []
}
```

The name is used in the child's tags, its commit subjects and its row at the root. Where another
project below the root already goes by the folder's name, the child takes the folder path's
last two parts joined by `-`, and the line says so:

```text
Nested project under the root. Its status lists this project from its next run. Named b-sub: sub is already the name of the project at components/a/sub.
```

A child set up below another child names that parent: `Nested project under a.` Change the
name in `.purlin/config.json`; "Moving, renaming, removing" below says what a rename keeps.

### Tests that run from the top folder

A workspace often runs every test from the top folder. A `tests` entry then carries `cwd`, a
folder from the git top folder, and the placeholder `{project}`, the child's path:

```json
"tests": [
  {"name": "vitest",
   "run": "pnpm -w --filter ./{project} test -- --reporter=junit --outputFile={report}",
   "cwd": ".",
   "report": ".purlin/runtime/reports/vitest.xml",
   "format": "junit",
   "files": ["src/**/*.test.ts"]}
]
```

`files` and `report` stay relative to the child's folder; the run hands them to the command
named from `cwd`. The first run suggests `"cwd": "."` when it finds the test setup at the top
folder:

| Tool | What it finds at the top folder |
|---|---|
| pnpm, npm, yarn | a `package.json` with `workspaces`, or `pnpm-workspace.yaml` |
| pytest | `pytest.ini`, or `pyproject.toml` with a `[tool.pytest` table |
| dotnet | a `*.sln` |
| Cargo | `Cargo.toml` with `[workspace]` |
| Gradle | `settings.gradle` |

### Code no project owns

A shared library outside every project folder is named in a scope from the top folder, with a
leading `/`:

```markdown
> Scope: src/detect.py, /libs/common/**
```

A change under `libs/common/` puts this feature's results out of date. A scope entry that
reaches into another project's folder is dropped, with a warning naming the owner.

## Daily work

**Start Claude anywhere.** A session works on the project folder it started in: the nearest
`.purlin/` at or above it. Three ways reach another project from the same session:

| You type | It acts on |
|---|---|
| `purlin:status --project components/a` | the project at that path, or of that name |
| `purlin:status b:beta` | the spec `beta` of the project `b` |
| `purlin:build alpha` at the root | `alpha` wherever it is, when exactly one project has it |

A spec name the root does not have is looked up in its descendants. Found once, the command runs
there and says so:

```text
alpha is in the project components/a.
specs/core/alpha.md: 2 rules
  RULE-1  passed  not audited
    PROOF-1  passed  tests/test_alpha.py::test_one
...
```

Found in two projects, it is refused and asks you to name one:

```text
alpha: spec name in several projects. components/a and components/b each have one. Name it as a:alpha or b:alpha.
```

A name or path no project below has is refused too:

```text
zed: no project below this one has that name or path. Run purlin:status to see the projects.
```

**The boundary stops a change.** `purlin:build` edits only inside its project. A change that
needs code in another project is named with its owner, and the work stops there:

```text
components/b/src/beta.py: in the project at components/b. Its code and rules are that project's. Run purlin:build --project components/b.
```

The agent finds the owner of a path with `scripts/mcp/purlin/projects.py --owner <path>`, which
prints the owner's path and name, and `--tree`, which prints this project and every project
below it:

```text
mono	.
  a	components/a
  b	components/b
    sub	components/b/sub
```

**What the agent reads.** In a child, the agent reads the `## Rules` section of each anchor the
child inherits before it builds. `purlin:status --rules <spec>` prints those lines alone:

```text
- RULE-1: No source file holds the word password
```

## Rules across the repo

A root anchor covers every project. A rule such as "no component logs secrets" is written once
at the root, and the root's tests prove it over the whole tree.

```mermaid
flowchart LR
    A["<b>Root anchor</b><br>specs/_anchors/security.md"] --> P1["<b>Part: the root</b><br>its own files"]
    A --> P2["<b>Part: components/a</b><br>its folder"]
    A --> P3["<b>Part: components/b</b><br>its folder, sub included"]
    P2 --> C(["A commit in components/a<br>stales this part alone"])
```

- **It is proven per part.** The anchor's evidence holds one part per direct child, plus one for
  the root's own files. A commit in `components/a` puts only that part out of date, and
  `purlin:status security` at the root names it:

```text
specs/_anchors/security.md: 1 rule
  RULE-1  out of date  waiting
    out of date: out of date in a
    PROOF-1  not run  tests/test_security.py::test_no_source_holds_a_password
```

- **A test can scan the parts that changed alone.** Only a child's run sets `PURLIN_PARTS`,
  to the folder of the part it proves; the root's own run proves every part and sets none. A test that reads it scans those folders. A test that ignores
  it scans everything, which is correct and slower.
- **A child shows the anchors it inherits, read-only.** Those with work left are rows under
  `Anchors from the root`, with the root's cells:

```text
Spec      Rules  Proofs  Tests
───────────────────────────────────────────────
Specs
alpha     2      2       0 of 2
Anchors from the root
security  1      1       0 of 1 · 1 out of date
───────────────────────────────────────────────
```

  The rest fold into one line below the table:

```text
Anchors from the root: 1, all pass
```

- **They never block the child.** An inherited anchor counts in neither the child's `Tests:` nor
  its sign-off.
- **`purlin:test --all` in a child brings its part current.** It runs the root's suites from the
  root's `cwd`, for the child's folder alone, and writes the root's evidence for that anchor in
  the child's evidence commit. The root's own result stays: a violation in the child fails the
  rule, and a child with nothing to check changes nothing. It prints one line for it:

```text
Ran the tests of security, an anchor of the root, over components/a: passed.
```

- **A child's test cites no root anchor.** The anchor's tests live at the root. A marker in a
  child naming one is a test comment to correct:

```text
security PROOF-1: test comment to correct. security is an anchor of the project at the root; its tests belong there. Run purlin:build.
```

- **A change to a root anchor shows in each child's drift.** After a pull that adds a rule to
  `security` and changes one of `beta`'s, `purlin:drift` in `components/b` reads its own specs
  and names each inherited anchor the pull changed:

```text
The last commit (d03fdba..c76e2ea, 1 commit).
1 rule changed: beta RULE-2.
security: inherited anchor changed. 1 rule changed in the root. Read its rules again, then run purlin:test --all.
```

  At the root it reads the root's own rules and names each child whose rules changed:

```text
The last commit (e83387d..c76e2ea, 1 commit).
1 rule added: security RULE-2.
1 proof added: security PROOF-2.
b: 1 rule changed. Run purlin:drift --project b.
```

## Reading the root

At a root with children, the status adds one line after the two facts, and a table:

```text
Purlin status: mono, plugin 0.11.0
Tests: not met
Sign-off: signed 1.2.0, 1 commit since
Projects: 2 · 1 met · 1 signed
Dashboard: purlin-report.html (purlin:status --open opens it)

Project          Tests    Sign-off                      Rules                          Next
───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
a  components/a  not met  signed 1.4.0, 1 commit since  0 of 2                         2 rules to test: purlin:test --project a
b  components/b  met      signed 0.3.0 at 5a3df60       2 of 2 · 1 project, 0 not met
───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

Spec         Rules  Proofs  Tests
──────────────────────────────────────────────────
Anchors
security     1      1       0 of 1 · 1 out of date
Specs
integration  2      2       2 of 2
──────────────────────────────────────────────────
...
```

Here one commit changed `components/a/src/alpha.py` after every project was signed. It puts
`a`'s rules and sign-off out of date, the root's sign-off too, since the root's folder holds
`a`'s, and the `components/a` part of the root anchor `security`.

| Part | What it tells you |
|---|---|
| `Tests:`, `Sign-off:` | the root's own facts, about its own rules |
| `Projects: 2 · 1 met · 1 signed` | its direct children: how many, how many met, how many signed at their code |
| `Rules` | how many of the child's rules pass, of its total |
| `Next` | the child's next step, its command ending `--project <name>`; [projects.md](../references/projects.md#what-a-project-shows) gives how it is chosen |
| `· 1 project, 0 not met` | a child with children of its own: how many it has, and how many of those are not met |

- **Work comes first.** Rows not both met and signed at their code are listed first, then the
  rest, each group by name.
- **A long table folds.** With more than 5 children, those met and signed at their code fold
  into one line: `27 more projects: met and signed. purlin:status --projects lists them.`
- **A child on another version than the plugin** shows `→ purlin:init --update --project <name>` in its row.
- **A root with no specs of its own** still gets the status and the dashboard, the table alone.
- **A repository with no children** reads exactly as a single project does.

In a child, the status adds `Part of: <parent>` below the two facts. In `components/b`, which
has a child of its own, it reads:

```text
Purlin status: b, plugin 0.11.0
Tests: met
Sign-off: not signed
Projects: 1 · 1 met · 0 signed
Part of: the root
Dashboard: purlin-report.html (purlin:status --open opens it)

Project                Tests  Sign-off    Rules   Next
───────────────────────────────────────────────────────────────────────────
sub  components/b/sub  met    not signed  2 of 2  purlin:sign --project sub
───────────────────────────────────────────────────────────────────────────
...
```

In `components/b/sub` the line reads `Part of: components/b`.

**The dashboard.** The root's page has a `Projects` section between the notices and the
anchors, one row per child: its path, its `Tests` and `Sign-off`, its rules passing and its next
step. A row opens the child's own page, which the root's refresh writes first. A child with no
page yet reads `no dashboard yet: run purlin:status --project <name>`. A child's page names
`Part of <parent>` in its top bar, linking back. [dashboard.md](dashboard.md) describes the rest
of the page.

![The root board of a repository holding three projects: the Projects section lists billing, search and auth, each with its path, its Tests and Sign-off badges, its rules passing and its next step, above the Anchors and Specs sections](images/dashboard-projects.png)

## Running everything

```
purlin:test --all --commit --all-projects
```

`--all-projects` runs each descendant, deepest first, then this project. Each project runs in
its own folder, writes its own evidence and makes its own commits. `purlin:audit` and
`purlin:init --update` take it too.

The output is one line per project, the full output of any project with work left, and this
project's own output last:

```text
sub: met, 0 features run, 1 carried
a: not met, 1 feature run, 0 carried
b: met, 1 feature run, 0 carried

Running pytest: python3 -m pytest -q -p no:cacheprovider tests/test_alpha.py --junitxml=.purlin/runtime/reports/pytest.xml
...
alpha RULE-2: rule to fix. tests/test_alpha.py::test_two fails. Run purlin:build alpha --project a.
...
Purlin status: a, plugin 0.11.0
Tests: not met
...
Left to do:
  1 rule to fix: purlin:build --project a
...
Purlin status: mono, plugin 0.11.0
Tests: met
...
```

Each command in a project's output below ends `--project <name>`, as the root's `Next` column
does, so you run it from where you started. The project's own `.purlin/runtime/run.log` keeps
them as run in that project, `purlin:build alpha`.

Each project's full output is in its own `.purlin/runtime/run.log`, and the run exits with
the highest exit code of the projects'.

**On another system**, a pipeline runs every project's proofs tagged for it:

```
scripts/run/purlin_run.py --ci --commit --all-projects
```

It commits each project's `ci/` evidence.
[running-and-evidence.md](running-and-evidence.md#your-project-runs-the-tests-on-another-system)
has the worked example for one project.

## Signing

**Each project signs at its own pace.** `components/a` signs 1.4.0 while `components/b`
is mid-change. A child's tag names it, so two projects never collide on one version:

| Project | Tag | Commit subject |
|---|---|---|
| the root | `signed/1.2.0` | `sign(1.2.0): quinn.qa@example.com` |
| `a` | `signed/a/1.4.0` | `a: sign(1.4.0): quinn.qa@example.com` |
| `sub` | `signed/sub/0.1.0` | `sub: sign(0.1.0): quinn.qa@example.com` |

Every commit Purlin writes in a child opens on its name, such as
`a: purlin: evidence at 7f4432c`. The root reads only the `signed/<version>` tags as its own.

**The root's sign-off is strict.** Its package records each direct child's signed state, and it
is refused while a child is not signed at its code:

```text
Sign a (components/a) first? yes / no
No sign-off: the project at components/a is not signed at this code. Run purlin:sign --project a.
```

`purlin:sign` at the root offers to sign each such child first, each one after the projects
below it. On yes, the child gets its own walk, signed commit and tag, then the root's walk runs:

```text
Sign a (components/a) first? yes / no yes
...
Signing 1.4.0 at bd28a95.
  2 rules on macOS: 2 pass their tests, no hand check.
...
Tagged signed/a/1.4.0 at dde1ace.
...
Signing 1.2.0 at dde1ace.
  3 rules on macOS: 3 pass their tests, no hand check.
...
Tagged signed/1.2.0 at f324a9d.
```

`purlin:sign --show` prints each unsigned child's walk under its `Sign <name> (<path>) first?` line, then
the root's, and ends on `Answer each stop, then run purlin:sign --answers <file>.`

**Each project reads its own version.** `purlin:sign --version 1.2.0` at the root names the
root's version alone. A child reads its own `VERSION`, or the `version` under its entry in
`projects` of the answers file. Every command in a child's part of the walk carries
`--project <name>`. A child that states no version is named:

```text
Sign c1 (components/c1) first? yes / no
components/c1: no version: nothing in this project states one. Write it to components/c1/VERSION, or run purlin:sign --project c1 --version <version>.
```

Bump a project's `VERSION` before its `purlin:test --all --commit`, never after: the commit that
changes `VERSION` puts the results out of date, and the sign-off refuses them until the next run.

```mermaid
flowchart LR
    S["<b>purlin:sign</b><br>at the root"] --> Q{"<b>Each child</b><br>signed at its code?"}
    Q -->|"no"| W["<b>Sign it first?</b><br>its own walk and tag"]
    W --> Q
    Q -->|"yes"| R(["<b>The root's walk</b><br>signed/1.2.0"])
```

`purlin:sign --check .` at the root checks every package in the tree:

```text
.purlin/evidence/package/1.2.0.json: The package matches its fingerprint.
  Reports beside the package that match their sha256: 2 of 2.
components/a/.purlin/evidence/package/1.4.0.json: The package matches its fingerprint.
  Reports beside the package that match their sha256: 1 of 1.
...
```

[sign-off.md](sign-off.md) is the walk itself.

## Moving, renaming, removing

- **Moving a child's folder keeps its name**, so its tags and history still match it. Its row
  shows the new path. The move is a commit in the child's folder, so its sign-off reads
  `1 commit since` until it signs a new version.
- **Renaming a child** is a change to `name` in its `.purlin/config.json`. A tag written under
  the old name stays the old name's.
- **Deleting a child's `.purlin/` folds it back.** Its files join the parent's specs walk and
  fingerprint on the next run, and its row is gone.

## Big repositories

**A child works without its parent.** In a sparse checkout that leaves the parent out, the child
reads:

```text
Part of: the project at the root, not in this checkout
```

and leaves out its inherited anchors with that one line.

**The root reads cached summaries.** Each project writes `.purlin/runtime/summary.json` when its
status or a run finishes. The root rebuilds a child's row only when its folder, its config, its
tags, the plugin or a file its shared paths reach changed ([projects.md](../references/projects.md#caching) gives the key). A root anchor's part over a clean folder is
fingerprinted by the same tree hash, so an unchanged child costs no hashing.

**The status reads git once per checkout.** It takes every clean file's blob id from one
`git ls-files` and hashes only the files you changed. It keeps the `git blame` of each marked
test file and each version's sign-off checks under `.purlin/runtime/cache/`, for the next status.
Only the status reads that cache, never the evidence package or `purlin:sign`, and deleting it
changes no output. `PURLIN_NO_CACHE=1` turns it off, and the root's reuse of its children's
summaries with it.

Wall clock of one status, the median of 3, on an Apple M5 Max. The large repository is generated:
16 projects, 384 specs, 3,400 rules, 5,300 proofs and 1,300 marked test files over 2,000 commits.
Cold means `.purlin/runtime/` removed first; warm is the same status again; the edit appends to one
marked test file.

| | Cold | Warm | After one edit |
|---|---|---|---|
| Purlin itself, 0.10.4 | 14.2 s | 14.3 s | 14.2 s |
| Purlin itself, 0.11.0 | 7.5 s | 3.7 s | 3.8 s |
| Large repository, its root, 0.10.4 | 31.4 s | 3.6 s | 6.0 s |
| Large repository, its root, 0.11.0 | 18.2 s | 2.2 s | 3.1 s |
| Large repository, one child, 0.10.4 | 3.1 s | 3.1 s | 3.1 s |
| Large repository, one child, 0.11.0 | 1.6 s | 1.3 s | 1.3 s |

**The link check is for a hook.** `purlin:status --links` reads the specs and the marked tests and
nothing else: no evidence, no fingerprint, no history. It names a marker that points at nothing, a
number written twice, a marker on another project's spec and lines left from a merge conflict, and
exits 1 on any. A proof with no test yet is counted on one line, and is no failure. It takes
0.9 s on Purlin's two projects and 1.3 s on all 16 of the large repository:

```text
1 proof has no test yet. Run purlin:status to see it.
purlin: no problems in 45 specs and 1886 markers.
dashboard: no problems in 2 specs and 166 markers.
Links: no problems in 2 projects.
```

Purlin installs no hook. Add the line to your own hook or check:

```text
python3 <purlin>/scripts/run/purlin_status.py --links --all-projects
python3 <purlin>/scripts/run/purlin_status.py --links --all-projects --against
```

The second, for a pull request, fails only on what the branch added since it left the branch its
work joins. Problems already there are one count line, so an old backlog never blocks a push. It
also names a rule or proof number both branches took. One call checks every project.

- **It compares with the branch your `base` setting names, else the default branch.** Name another
  after the flag: `--against origin/release`.
  [working-together.md](working-together.md#two-branches-keep-their-numbers-apart) covers `base`.
- **It is safe in a pre-commit hook.** It reads the other branch from git's own store and changes
  no file, no index and no commit.
- **It needs history.** A shallow checkout has no common commit to compare from, and the check
  exits 1 and says so. Where the checkout knows no branch to compare with, as in a clone with no
  remote, it says so and checks the links alone.

**A job runner can ask what to run.** `--list` starts nothing, and `--json` prints one object: each
feature the branch changed, its proofs, their tests and the test files.

```text
python3 <purlin>/scripts/run/purlin_run.py --list --all-projects --against --json
```

```mermaid
flowchart LR
    L["<b>--list --against --json</b><br>what the branch changed"] --> J["<b>Your job runner</b><br>starts those tests"]
    J --> F["<b>--from-report</b><br>records their reports"]
    F --> E(["<b>Evidence</b><br>in each project"])
```

An anchor covers the whole project, so any changed file outside Purlin's own records lists
every anchor. The listing is not a guarantee: a `conftest.py` or a helper that no `> Scope:` names is
not seen. Name it in the scope, or run `purlin:test --clean` after a change to it. Where the checkout knows no branch to compare
with, `--list --against` exits 1 and prints no object.
[purlin_commands.md](../references/purlin_commands.md#what-a-run-would-start) holds each field.

**Reports from one build.** A workspace whose build runs every project's tests from the top folder
writes one set of reports. `purlin:test --from-report out/ --all-projects` records them in each
project: each ties only the cases of its own test files, and a case two projects could both hold is
recorded by neither and named. Write pytest's report with `-o junit_family=xunit1`, so each case
names its file. [running-and-evidence.md](running-and-evidence.md#your-build-already-ran-the-tests)
says what a report records.

## Purlin itself

Purlin's own repository is a root with one child. The dashboard, `scripts/report/`, is a nested
project named `dashboard`: its own `.purlin/config.json`, `VERSION`, specs under
`scripts/report/specs/` and tests under `scripts/report/tests/`. The page it builds and ships is
`scripts/report/dist/purlin-report.html`, so the child's own dashboard,
`scripts/report/purlin-report.html`, never overwrites it. The root's anchor
`security_no_dangerous_patterns` scans all of `scripts/`, the child included. The root's status,
taken mid-change on a branch:

```text
Purlin status: purlin, plugin 0.11.0
Tests: not met
Sign-off: signed 0.10.3, 49 commits since
Projects: 1 · 0 met · 0 signed
Dashboard: purlin-report.html (purlin:status --open opens it)

Project                    Tests    Sign-off    Rules    Next
──────────────────────────────────────────────────────────────────────────────────────────────────────────
dashboard  scripts/report  not met  not signed  0 of 59  59 rules to test: purlin:test --project dashboard
──────────────────────────────────────────────────────────────────────────────────────────────────────────
...
```

## Troubleshooting

Each line Purlin prints about projects, and its fix. [projects.md](../references/projects.md#messages)
holds every one.

| You see | Do this |
|---|---|
| `No Purlin project here. 2 projects below: components/a, components/b. Run purlin:init here to see them together.` | Run `purlin:init` at this folder to make it the root, or start the session in one of the projects. |
| `a: project name used twice. components/a and components/b/sub both carry it. Change "name" in one .purlin/config.json.` | Give one child another `name`. |
| `reach: scope reaches into another project. components/a/src/alpha.py is in the project at components/a; its files are that project's. Run purlin:spec reach.` | Take the entry out, or write the rule in the project that owns the code. |
| `security PROOF-1: test comment to correct. security is an anchor of the project at the root; its tests belong there. Run purlin:build.` | Move the test to the root, or take its marker off. |
| `alpha: spec name in several projects. components/a and components/b each have one. Name it as a:alpha or b:alpha.` | Type the command again with `<name>:<spec>`. |
| `zed: no project below this one has that name or path. Run purlin:status to see the projects.` | Name the project by its `name` or its path. |
| `../elsewhere: no folder to set up. No project below this one has that name, and setup creates a folder only at a relative path inside this project, with no .., ., .purlin or .git part. Run purlin:init --project with a path below this project.` | Give a relative path inside the root, or run setup from the project that holds the folder. |
| `→ purlin:init --update --project billing` | Run it: the child was set up by another version of Purlin. |
| `No sign-off: the project at components/a is not signed at this code. Run purlin:sign --project a.` | Sign the child, or answer yes where `purlin:sign` offers to. |

## Read next

- [specs-and-anchors.md](specs-and-anchors.md) for writing an anchor.
- [running-and-evidence.md](running-and-evidence.md) for a run and its evidence.
- [sign-off.md](sign-off.md) for the sign-off walk.
- [projects.md](../references/projects.md) for every rule this page teaches.
