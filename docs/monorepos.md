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
  becomes a child when `purlin:init` runs there, and its parent lists it from its next run.
- **Each file belongs to one project**: the nearest project folder above it. The root's specs,
  tests and fingerprint leave its children's folders out.
- **A project summarizes its direct children.** The root above shows a row for `components/a`
  and one for `components/b`, and the row for `components/b` rolls up `components/b/sub`.
- **Siblings never read each other.** `components/a` knows nothing of `components/b`.

## Set it up

### A new repository

Run `purlin:init` at the root, then in each component:

```
purlin:init
```

In `components/a` it ends on:

```text
Nested project under the root. Its status lists this project from its next run.
```

It writes `"name": "a"` into `components/a/.purlin/config.json`. The name is used in the
child's tags, its commit subjects and its row at the root. You may change it.

### A repository that is already one project

`purlin:init --split <folder>` makes a folder into a child. It shows a dry run first. Here
`frames` is scoped both inside the folder and in `libs/common/`, and `--include frames` moves it
anyway:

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
  pytest: files **/test_*.py, cwd "."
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

With `--apply` it makes one commit, `chore(init): split components/vision into project vision`.
The evidence is not carried across. It ends on `Run purlin:test --all --project vision.`
`references/projects.md`, "Splitting a project", has every case and refusal.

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
| pytest | `pytest.ini`, or `pyproject.toml` with `[tool.pytest]` |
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
| `purlin:status vision:detect` | the spec `detect` of the project `vision` |
| `purlin:build detect` at the root | `detect` wherever it is, when exactly one project has it |

A spec name the root does not have is looked up in its descendants. Found once, the command runs
there and says so:

```text
detect is in the project components/vision.
```

Found in two projects, it is refused and asks you to name one:

```text
detect: spec name in several projects. components/vision and components/audio each have one. Name it as vision:detect.
```

**The boundary stops a change.** `purlin:build` edits only inside its project. A change that
needs code in another project is named with its owner, and the work stops there:

```text
components/audio/src/mix.py: in the project at components/audio. Its code and rules are that project's. Run purlin:build --project components/audio.
```

**What the agent reads.** In a child, the agent reads the `## Rules` section of each anchor the
child inherits before it builds. `purlin:status --rules <spec>` prints those lines alone.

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
  the root's own files. A commit in `components/a` puts only that part out of date. The cell
  reads `out of date in a`.
- **A test can scan the parts that changed alone.** A run that proves some parts sets
  `PURLIN_PARTS` to their folders. A test that reads it scans those folders. A test that ignores
  it scans everything, which is correct and slower.
- **A child shows the anchors it inherits, read-only.** Those with work left are rows under
  `Anchors from the root`, with the root's cells. The rest fold into one line:

```text
Anchors from the root: 4, all pass
```

- **They never block the child.** An inherited anchor counts in neither the child's `Tests:` nor
  its sign-off.
- **`purlin:test --all` in a child brings its part current.** It runs the root's suites from the
  root's `cwd`, for the child's folder alone, and writes the root's evidence for that anchor in
  the child's evidence commit.
- **A child's test cites no root anchor.** The anchor's tests live at the root.
- **A change to a root anchor shows in each child's drift.** After a pull, `purlin:drift` in a
  child reads its own specs and names each inherited anchor the pull changed, the first line
  below. At the root it names each child whose rules changed, the second:

```text
security: inherited anchor changed. 1 rule changed in the root. Read its rules again, then run purlin:test --all.
vision: 2 rules changed. Run purlin:drift --project vision.
```

## Reading the root

At a root with children, the status adds one line after the two facts, and a table:

```text
Purlin status: robot, plugin 0.10.4
Tests: met
Sign-off: signed 1.2.0, 3 commits since
Projects: 3 · 2 met · 1 signed
Dashboard: purlin-report.html (purlin:status --open opens it)

Project                   Tests    Sign-off                       Rules                        Next
─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
audio   components/audio  not met  not signed                     7 of 9                       2 rules to fix: purlin:build --project audio
vision  components/vision met      signed 1.4.0, 2 commits since  31 of 31 · 1 project, 0 not met
motor   components/motor  met      signed 0.3.0 at 9a8b7c6        12 of 12
─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
```

| Part | What it tells you |
|---|---|
| `Tests:`, `Sign-off:` | the root's own facts, about its own rules |
| `Projects: 3 · 2 met · 1 signed` | its direct children: how many, how many met, how many signed at their code |
| `Rules` | how many of the child's rules pass, of its total |
| `Next` | the child's first line of `Left to do`, its command carrying `--project` |
| `· 1 project, 0 not met` | a child with children of its own: how many it has, and how many of those are not met |

- **Work comes first.** Rows with work left are listed first.
- **A long table folds.** With more than 5 children, those met and signed at their code fold
  into one line: `27 more projects: met and signed. purlin:status --projects lists them.`
- **A child behind the plugin** shows `→ purlin:init --update --project <name>` in its row.
- **A root with no specs of its own** still gets the status and the dashboard, the table alone.
- **A repository with no children** reads exactly as a single project does.

In a child, the status adds `Part of: <parent>` below the two facts, such as
`Part of: components/b` in `components/b/sub`, or `Part of: the root` in `components/a`.

**The dashboard.** The root's page has a `Projects` section between the notices and the
anchors, one row per child: its path, its `Tests` and `Sign-off`, its rules passing and its next
step. A row opens the child's own page, which the root's refresh writes first. A child with no
page yet reads `no dashboard yet: run purlin:status --project <path>`. A child's page names
`Part of <parent>` in its top bar, linking back. [dashboard.md](dashboard.md) describes the rest
of the page.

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
sub: met, 2 features run, 5 carried
a: not met, 3 features run, 8 carried
b: met, 0 features run, 14 carried

grip RULE-2: rule to fix. tests/test_grip.py::test_close fails. Run purlin:build grip --project a.
...
```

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

**Each project signs at its own pace.** `components/vision` signs 1.4 while `components/audio`
is mid-change. A child's tag names it, so two projects never collide on one version:

| Project | Tag | Commit subject |
|---|---|---|
| the root | `signed/1.2.0` | `sign(1.2.0): quinn.qa@labconnect.example` |
| `vision` | `signed/vision/1.4.0` | `vision: sign(1.4.0): quinn.qa@labconnect.example` |

Every commit Purlin writes in a child opens on its name, such as
`vision: purlin: evidence at a1b2c3d`.

**The root's sign-off is strict.** Its package records each direct child's signed state, and it
is refused while a child is not signed at its code:

```text
No sign-off: the project at components/audio is not signed at this code. Run purlin:sign --project audio.
```

`purlin:sign` at the root offers to sign each such child first:

```text
Sign components/audio first? yes / no
```

On yes, the child gets its own walk, signed commit and tag, then the root's walk runs.

```mermaid
flowchart LR
    S["<b>purlin:sign</b><br>at the root"] --> Q{"<b>Each child</b><br>signed at its code?"}
    Q -->|"no"| W["<b>Sign it first?</b><br>its own walk and tag"]
    W --> Q
    Q -->|"yes"| R(["<b>The root's walk</b><br>signed/1.2.0"])
```

`purlin:sign --check .` at the root checks every package in the tree.
[sign-off.md](sign-off.md) is the walk itself.

## Moving, renaming, removing

- **Moving a child's folder keeps its name**, so its tags and history still match it. Its row
  shows the new path. The move is a commit in the child's folder, so its sign-off reads
  `1 commit since` until it signs a new version.
- **Renaming a child** is a change to `name` in its `.purlin/config.json`. A tag written under
  the old name stays the old name's.
- **Deleting a child's `.purlin/` folds it back.** Its files join the parent's specs walk and
  fingerprint on the next run, and its row is gone.

## Sparse checkouts and big repos

**A child works without its parent.** In a sparse checkout that leaves the parent out, the child
reads:

```text
Part of: the project at the root, not in this checkout
```

and leaves out its inherited anchors with that one line.

**The root reads cached summaries.** Each project writes `.purlin/runtime/summary.json` when its
status or a run finishes. The root reuses a child's summary while nothing behind it changed:

- the child's committed folder, by git's tree hash;
- its uncommitted changes;
- its `.purlin/config.json`;
- its sign-off tags;
- the plugin's version.

A change to any of these rebuilds that child alone. A root anchor's part over a clean folder is
fingerprinted by the same tree hash, so an unchanged child costs no hashing.

## Troubleshooting

Each line Purlin prints about projects, and its fix. [projects.md](../references/projects.md#messages)
holds every one.

| You see | Do this |
|---|---|
| `No Purlin project here. 2 projects below: components/a, components/b. Run purlin:init here to see them together.` | Run `purlin:init` at this folder to make it the root, or start the session in one of the projects. |
| `a: project name used twice. components/a and tools/a both carry it. Change "name" in one .purlin/config.json.` | Give one child another `name`. |
| `detect: scope reaches into another project. components/audio/src/mic.py is in the project at components/audio; its files are that project's. Run purlin:spec detect.` | Take the entry out, or write the rule in the project that owns the code. |
| `security PROOF-2: test comment to correct. security is an anchor of the project at the root; its tests belong there. Run purlin:build.` | Move the test to the root, or take its marker off. |
| `detect: spec name in several projects. components/vision and components/audio each have one. Name it as vision:detect or audio:detect.` | Type the command again with `<name>:<spec>`. |
| `→ purlin:init --update --project audio` | Run it: the child was set up by another version of Purlin. |
| `No sign-off: the project at components/audio is not signed at this code. Run purlin:sign --project audio.` | Sign the child, or answer yes where `purlin:sign` offers to. |

## Read next

- [specs-and-anchors.md](specs-and-anchors.md) for writing an anchor.
- [running-and-evidence.md](running-and-evidence.md) for a run and its evidence.
- [sign-off.md](sign-off.md) for the sign-off walk.
- [projects.md](../references/projects.md) for every rule this page teaches.
