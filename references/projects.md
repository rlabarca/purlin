# Projects in one repository

The one home of nested projects: one git repository holding several Purlin projects, a parent
and its children. Read it where the status shows `Projects:` or `Part of:`, or where a command
carries `--project` or `--all-projects`. A repository with one `.purlin/` folder holds one
project, and nothing on this page applies to it.

**An agent reads "On every task" and stops.** Read a later section only where its row of the table
that ends "On every task" names your case.

Other pages own the parts this page points at: `references/evidence_and_signoff.md` the two
facts and the tag, `references/formats/evidence_format.md` the evidence and its fingerprint,
`references/formats/marker_format.md` the `tests` setting, `references/formats/package_format.md`
the package, `references/commit_conventions.md` the subjects and `references/purlin_commands.md`
the syntax of every command.

## On every task

**One project owns each file**: the nearest folder at or above it that holds
`.purlin/config.json`. `purlin:spec` writes only to the owning project's `specs/`, and
`purlin:build` edits only inside its project. Before you write or edit a file, find its owner:

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/mcp/purlin/projects.py" --owner <path>
```

It prints one line: the owner's path from the git top folder, `.` for the top folder, a tab and
its name. A path no project owns prints `<path>: no Purlin project holds it.` and exits 1. Where
the owner is not the project you work in, print this line, with `<owner>` the path it printed,
and stop:
`<path>: in the project at <owner>. Its code and rules are that project's. Run purlin:build --project <owner>.`

**Each project keeps its own** `specs/`, `.purlin/config.json`, whose `tests` setting names its
tests and runs them from its folder, and results in `.purlin/evidence/`. A project never writes
in another's.

**`--project` on a skill the agent runs.** For `purlin:spec`, `purlin:build`,
`purlin:spec-from-code`, `purlin:anchor`, `purlin:status`, `purlin:drift` and `purlin:sign`,
`--project <name|path>` makes that project's folder the project for the whole skill: pass the
folder as `project_root` to every Purlin tool call, pass `--project-root <folder>` to every
script the skill names in place of `--project-root .`, and write every file under that folder.
`purlin:spec <name> --project cart` writes `components/cart/specs/`, as `purlin:spec cart:<name>`
does.

**An anchor of a project above holds here too.** The status lists it under `Anchors from <parent>`,
read-only. Read its `## Rules` before you build, and never copy it down.

| Read on only where | Section |
|--------------------|---------|
| a command prints a line about another project | "Messages" |
| you give a spec by name and it is in another project | "The project a command acts on" |
| the status shows a table or a line you must explain | "What a project shows" |
| you set a project up, name one or split one | "Setting up every project from the root", "A project's name", "Splitting a project" |
| a sign-off is asked for | "Signing a parent" |

## The boundary

**A project is a folder holding `.purlin/config.json`**, tracked or untracked and not ignored
by git, outside Purlin's records (`.purlin/evidence/` and `.purlin/runtime/`, where a run keeps
copies of other projects). That file is the only boundary. There is no list of projects to keep.

| Word | Meaning |
|------|---------|
| project folder | The nearest folder at or above a path that holds `.purlin/config.json`, inside the same git top folder |
| parent | The nearest project folder above a project's own folder |
| child | A project whose parent is this project |
| descendant | A child, a child's child, and so on, at any depth |
| root | A project with no parent |
| sibling | Another child of the same parent |

- **A project owns its folder less its descendants' folders.** Every file belongs to exactly
  one project: the nearest project folder above it. That project is the file's owner.
- **Any depth.** Each project summarizes its direct children, and each child's row rolls up its
  own descendants.
- **Siblings are never listed or read.** One exception, the boundary: where a path is touched,
  Purlin names the project that owns it and stops there.
- **Deleting a child's `.purlin/` folds it back.** Its files join the parent's walk and
  fingerprint on the next run. Adding `.purlin/config.json` to a folder makes it a child on the
  next run of its parent; nothing is registered.

## The project a command acts on

Every command acts on one project folder, found in this order:

1. `--project <name|path>`: a project's `name`, or its path from the git top folder. Every
   command takes it, as `references/purlin_commands.md` gives.
2. The project folder of the session's working folder.

A script given `--project`, or a feature it routes to a project below, prints that project's
output with each command ending `--project <name>`, as the session above runs it:
`1 rule to test: purlin:test --project web`, `→ Run: purlin:spec <name> --project c1 to write the
first spec.` A line that names a project already, and the lines a test tool printed, are left
as they are.

Every Purlin tool call names `project_root`: the project folder, the nearest folder at or above
the files you work on that holds `.purlin/config.json`. A session started at the root reaches a
child by passing the child's folder. The tools take no other argument for it.

**A spec name is routed.** At a project that has no spec of that name, Purlin looks it up in the
descendants by file name alone, `*/specs/**/<name>.md` through `git ls-files`, and parses no
spec to route:

- found in this project, or in none: the command runs here, as for any name;
- found in one project below: the command runs there and says `alpha is in the project components/a.`;
- found in more than one below: the command is refused, naming each, as "Messages" below gives.

`<name>:<spec>` names a spec of one project outright, such as `vision:login`; the child's path
is accepted in place of its name, `components/vision:login`.

`purlin:test` and `purlin:audit` route each feature they are given the same way. Features that
fall in two projects are refused, and you run each project's features on their own.

**The boundary stops work.** A change needed in another project is named with its owner, and the
work stops there: "On every task" gives the command that finds the owner of a path, and the line
to print. `projects.py --tree [--project-root <dir>]` prints the project of that folder and each
project below it, one line each, its name, a tab and its path, indented two spaces for each level
down.

## What each command does in a tree

| Command | In any project | At a project with projects below it |
|---------|----------------|-------------------------------------|
| `purlin:spec` | Writes to the owning project's `specs/`. A rule about code another project owns is refused with the boundary line, naming the owner. Rule ids are numbered per spec, as in any project | The same |
| `purlin:spec-from-code` | Reads the code of its own folder, the folders of the projects below it left out | The same, then one line per child holding no spec: `purlin:spec-from-code --project <path>` |
| `purlin:build` | Edits only inside its project, after reading the `## Rules` of each anchor it inherits. A change needed elsewhere is named with its owner, and the work stops. Its commits carry the child's subject prefix ("Commits and tags in a child") | The same |
| `purlin:anchor` | `create`, `add` and `sync` write this project's `specs/_anchors/`; an anchor covers this folder and the folders below it. The anchors of the projects above already cover this one: do not copy one down | The same. A root anchor covers the whole tree |
| `purlin:drift` | Reads its own `specs/` and the commits that changed its own folder. Each anchor of a project above that the range changed is a line, `<anchor>: inherited anchor changed. <n> rules changed in <place>. Read its rules again, then run purlin:test --all.` | The same, plus one line per child whose rules changed: `<name>: <n> rules changed. Run purlin:drift --project <name>.` |

## A project's name

A child's name is the `name` of its `.purlin/config.json`. `purlin:init --split` writes the
folder's own name there, or `--name <name>`. `purlin:init` run in a child's folder writes the
folder's own name too, or, where another project below the same root already goes by it, the
folder path's last two parts joined by `-`: `components/b/sub` becomes `b-sub`. Change it in
the file. A name holds letters, digits, `.`, `_` and `-`, opening on a letter or a digit,
and one that does not is warned of and not used. Where a child carries no `name`, Purlin reads the name its own manifest gives
(`package.json`, `pyproject.toml`, `Cargo.toml` or a `*.csproj`), and then its path from the git
top folder. It never reads the `origin` remote, which every child shares.

The name is used in the tag `signed/<name>/<version>`, in the prefix `<name>: ` of every commit
subject Purlin writes in that child, in the root's table, and in `<name>:<spec>`. Moving the
folder keeps the name, so the tags and the history still match. The root has no name: it keeps
`signed/<version>` and unprefixed subjects. A project with no parent that does carry a `name` in
its `.purlin/config.json` signs and commits as a child: `signed/<name>/<version>` and `<name>: `
subjects. Two children with one name are a warning at their
parent.

## The `tests` setting in a child

Two additions to a `tests` entry (`references/formats/marker_format.md`, "The `tests` setting"):

- **`cwd`**, a folder from the git top folder, written `"cwd": "."` for the top itself. The
  suite's command runs there. Without it the command runs in the project folder.
- **`{project}`** in `run` becomes the child's path from the git top folder, for a workspace
  command such as `pnpm -w --filter ./{project} test`.

`files` and `report` stay relative to the project folder. The run hands `{files}` and
`{report}` over named from `cwd`, `components/a/tests/test_a.py` for `tests/test_a.py`, and
reads the report's names back the same way. A `cwd` that is no folder of the checkout leaves its
suite out, and the run names it. The entry written for a test tool carries `"cwd": "."` in a project below the git
top folder when there is a workspace test configuration there: `pytest.ini`, a `pyproject.toml`
with `[tool.pytest`, a `package.json` with `workspaces`, a `*.sln`, a `Cargo.toml` with
`[workspace]`, a `settings.gradle` or a `pnpm-workspace.yaml`.

## Scope across projects

A feature's `> Scope:` covers files of its own project. Two forms reach further:

- **A shared path**, written from the git top folder with a leading `/`, such as
  `/libs/common/**`. It names code no project other than this one or one of its ancestors
  owns: code in no project, or in an ancestor's own files, such as the root's `libs/`. A
  commit changing a file there puts the feature's results, and the project's sign-off, out of
  date, and the parent's sign-off is refused until the project signs again.
- **An entry reaching into another project** is warned and dropped, naming the owner: an
  entry whose path lies in a descendant's folder, and a shared path owned by a sibling, a
  sibling's descendant or this project's own descendant. A root feature's scope never covers
  a child's files; a child's never covers a sibling's.

A root feature's fingerprint leaves out every descendant's folder.

## Anchors across projects

**A root anchor covers the whole tree**, children included, and the root's own tests prove it.
Its evidence holds one part per direct child's folder and one for the root's own files
(`references/formats/evidence_format.md`, "The fingerprint"). A commit in a child puts only that
child's part out of date, and the rule's reason in `purlin:status <anchor>` reads
`out of date in <name>`.

- A clean part records the folder's git trees at `HEAD`, Purlin's records left out at any
  depth, as `tree:<sha256>`, read with one `git ls-tree`. A part with uncommitted changes is
  hashed file by file, which a `tree:` record never matches. The project's own part, `.`, is
  hashed file by file.
- Only a child's run proves some parts: it sets `PURLIN_PARTS` to their folders, from the git
  top folder, separated by `:`. The root's own run proves every part and sets none. A test that reads it scans those folders only. A test that ignores it scans
  everything, which is still correct and slower.
- `purlin:test --all` in a child proves the stale parts of the anchors it inherits: it runs the
  root's suites in the root's `cwd`, only the test files carrying that anchor's markers, with
  `PURLIN_PARTS` set to the part's folder, and writes the root's evidence file for that anchor,
  the one part as it is now and every other as it was. The result is the child's: the root's own
  results stay, and a test that fails over the child is added beside them, so the rule reads
  `failed` until the child is repaired. A test that finds nothing to check there changes nothing.
  It prints
  `Ran the tests of <anchor>, an anchor of <parent>, over <folder>: passed.` The child's
  evidence commit carries that file; a run over uncommitted changes prints the result and leaves
  the file as it was. It does so only where the root's own results pass or found nothing to check,
  were taken with nothing uncommitted and over the spec and tests as they are now; otherwise it
  prints
  `<anchor>, an anchor of <parent>, is out of date beyond this project. Run purlin:test --all in <parent>.`
  and leaves it. An inherited anchor never changes the child's exit code.
- A child's own test names no anchor of an ancestor. Its marker is a test comment to correct,
  as "Messages" gives.

**What a child shows of them.** The inherited anchors are read-only in the child and carry the
root's cells. They never count in the child's `Tests:` and never block its sign-off. Those with
work left are rows under `Anchors from <parent>`; the rest fold into
`Anchors from <parent>: <n>, all pass`. Before building in a child, read the `## Rules` section
of each inherited anchor (`purlin:status --rules <spec>` prints a spec's rule lines alone), and
read its proofs only where a test you write or change touches one.

A child's own anchors cover its own folder and its descendants'.

## What a project shows

**A child** shows its status as any project does, with two additions: the line
`Part of: <parent>` below the two facts, and the `Anchors from <parent>` section.

Wherever a line names a parent, `<parent>` is its path from the git top folder, and a parent at
the git top folder itself reads `the root`: `Part of: components/b`, `Part of: the root`,
`Anchors from the root: 4, all pass`. `<path>` in `the project at <path>` follows the same rule.
One line differs: `Nested project under <parent>.`, which setup prints, names a parent that has
a parent of its own by its name, and one with none as `the root`.

**A parent** keeps `Tests:` and `Sign-off:` as its own, then adds a third line:

```
Projects: 2 · 1 met · 1 signed
```

and a table above its anchors and specs, one row per direct child:

| Column | It reads |
|--------|----------|
| `Project` | the child's name, with its path beside it |
| `Tests` | `met` or `not met` |
| `Sign-off` | the child's sign-off fact |
| `Rules` | `<passing> of <n>` |
| `Next` | Where the child has no spec, the command its own status names for its first spec, `purlin:spec-from-code --project <name>` where it holds code, else `purlin:spec <name> --project <name>`; else `purlin:sign --project <name>` where the child's tests are met, nothing of a blocking kind is left and it is not signed at its code; else its first `Left to do` line, its command ending `--project <name>` |

- A child with children of its own appends `· <k> projects, <j> not met` to its row.
- A child whose `.purlin/config.json` `version` differs from the plugin's and is not newer shows
  `→ purlin:init --update --project <name>` in its row. Several such are one line under the table,
  `<n> projects not at this plugin's version: purlin:init --update --all-projects`.
- Rows not both met and signed at their code come first, then the rest, each group by name.
  With more than 5 children, those met and signed at their code
  fold into one line, `<n> more projects: met and signed. purlin:status --projects lists them.`
  The dashboard shows every row.
- A parent with no specs of its own gets the full status and dashboard, its table alone.
- A parent with no rule of its own leaves out the `0 rules.` sentence and keeps `Tests:` as its
  own fact. Its last line speaks for its direct children, the first of these that applies:
  `<n> projects not met: purlin:test --all-projects`;
  `<n> projects with no spec: <each one's Next>`; `<n> projects not signed at their code:
  purlin:sign`, whose walk signs them first; else the line its own facts give.
- With no children, the status and the dashboard are those of a single project, unchanged.

**The dashboard.** A parent's page has a `Projects` section between the notices and the
anchors. Each row links to the child's own `purlin-report.html`; a child with no page yet reads
`no dashboard yet: run purlin:status --project <name>`. The parent's refresh writes each child's
page first. A child's page names `Part of <parent>` in its top bar, linking to the parent's page,
and shows the `Anchors from <parent>` table.

## Staleness and dirtiness span the folder

A project's sign-off goes stale, and its runs read uncommitted changes, on any change in its
folder, its descendants' folders included, except Purlin's records: `.purlin/evidence/` and
`.purlin/runtime/` at any depth. A sibling's change never counts. The root's sign-off covers its
children this way.

## Caching

Each project's status and test runs write `.purlin/runtime/summary.json`, which git ignores. Its
key is:

- the git tree hash of the folder at HEAD, `git rev-parse HEAD:<path>`;
- the folder's `git status --porcelain -- .` lines;
- the hash of its `.purlin/config.json`;
- its list of `signed/<name>/*` tags;
- the git tree hash of its `specs/` on the branch its work joins;
- the plugin's version, and the number of the shape Purlin keeps its caches in;
- where a spec of the project names a shared path, `/<path>`, each file those paths reach with
  what it holds now.

A parent reuses a child's summary while its key matches and no commit since changed the child's
code, and rebuilds the others. A change and its undoing leave the key as it was, but not the
results: they were taken before both. Delete the file to have it rebuilt; with `PURLIN_NO_CACHE=1` a parent reads no
summary and builds every child.

Each status also keeps, under `.purlin/runtime/cache/`, the `git blame` of each marked test file
and each version's sign-off checks, for the next status. The checks are kept only while every
sign-off of that version counts and is signed with an SSH key; any other signature is verified
again by each status. The status reads them, and `purlin:test --list`, which writes none; the evidence
package and `purlin:sign` never do. Deleting the folder changes no output, and `PURLIN_NO_CACHE=1`
turns it off too.

## Running every project

`--all-projects` is taken by `purlin:test`, `purlin:audit` and `purlin:init --update`. It runs
each descendant, deepest first, then this project, each in its own folder with its own
settings. With `--commit` each project gets its own commits.

The output is one line per project below, `not met` where its status does not read
`Tests: met`, then the full output of each project below that is not met or exited non-zero,
each opening on the line `<name>:`, so a question it asks, such as the `tests` setting's, names
its project, then this project's own full output last:

```
sub: met, 0 features run, 1 reused
a: not met, 1 feature run, 0 reused
b: not met, 1 feature run, 0 reused
```

This project's own output names its commands as run here, `Run purlin:build alpha.`. In the
output of a project below, each command ends `--project <name>`, as the `Next` column does:
`Run purlin:build beta --project b.` and `1 rule to fix: purlin:build --project b`. Its
`.purlin/runtime/run.log` keeps them as run in that project.

Each project's full output is added to its `.purlin/runtime/run.log`. The exit code is the
highest of the runs'. A project with no spec of its own and projects below it runs nothing
itself: its part is its status, and it exits 0. Under `--all` a project below proves no part of an anchor it inherits:
this project's own run proves every part. A run on another system takes it too:
`scripts/run/purlin_run.py --ci --commit --all-projects` runs each project's `@env` proofs and
commits each project's `ci/` evidence.

**Reports across projects.** `purlin:test --from-report <path> --all-projects` reads the reports
once and records them in each project below, deepest first, then here. Each project ties only the
cases of its own test files, and a path named from the folder the run started in is also read
from each project's own folder, so one report the root's build wrote records each child's cases
in that child. A case two projects both tie is recorded by neither and named. An anchor of a
project with children is not recorded from reports: `purlin:test --all` proves its parts.

**Listing across projects.** `purlin:test --list --all-projects` answers for every project in one
call, deepest first, then this one, with a feature of a project below named
`<project>:<feature>`. With `--against <ref>` every project is compared with one merge base.
`references/purlin_commands.md`, "What a run would start", gives the output.

**Links across projects.** `purlin:status --links --all-projects` checks this project and each
below it, prints every problem, then one line per project and the total:

```
purlin: no problems in 45 specs and 1886 markers.
dashboard: no problems in 2 specs and 166 markers.
Links: no problems in 2 projects.
```

A marker in a parent naming a spec of a project below is a problem there, as in the status.
With `--against` beside it, every project is read against one merge base, read once, so one
call checks a pull request. Each line counts what the branch added in that project:

```
2 problems were already on origin/main. Run purlin:status --links --all-projects to see them.
purlin: no problems in 45 specs and 1886 markers.
dashboard: 1 problem in 2 specs and 167 markers.
Links: 1 problem in 2 projects.
```

The branch compared with is the one of the project the command runs in, for all of them. A project
that sets no `base` takes that of the nearest project above it that does
(`references/drift_criteria.md`, "Config field ownership").

`purlin:init --update --all-projects` prints `<name>: nothing pending, at <version>.` for a
project below with nothing pending, and `<name>: <n> pending.` then that project's whole update
for one with work pending, asking its questions as any update does. What they changed is one commit,
`chore(update): update <n> projects to <version>`, or a project's own where only one changed.

`--project <name|path>` runs one command in the project below of that name or path instead.
Every command takes it, `references/purlin_commands.md` gives each one's syntax, and
`scripts/run/purlin_run.py --ci` takes it too. A name or path no project below has is refused
with exit 2. `purlin:init` takes it to set a folder up ("Setting up every project from the
root").

## Commits and tags in a child

- **Subjects.** Every subject Purlin writes in a child opens `<name>: `, as
  `dashboard: purlin: evidence at a1b2c3d` and `dashboard: sign(0.10.4): <email>`. The root's
  are unchanged.
- **Tags.** A child's first sign-off of a version writes `signed/<name>/<version>`; the root's
  writes `signed/<version>`. Each project reads only the tags whose rest, after its own prefix,
  holds no `/`, so the root never reads `signed/dashboard/0.10.4` as its own.
- **The version** is read from the child's own folder, as `references/evidence_and_signoff.md`
  says for any project.

## Signing a parent

Each project signs at its own pace. A parent's sign-off is strict:

- Its package records each direct child's signed state (`projects[]`,
  `references/formats/package_format.md`).
- It is refused while a direct child is not signed at its code, never signed or changed by a
  commit since:
  `No sign-off: the project at <path> is not signed at this code. Run purlin:sign --project <name>.`
- `purlin:sign` at the parent offers to sign each such child first, each after the projects below it, asking
  `Sign <name> (<path>) first? yes / no`, naming the child as the parent's `Projects` table does;
  a child whose name is its path is named by the path alone, `Sign <path> first? yes / no`. Each
  child gets its own walk, signed commit and tag, then the parent's walk runs. Any answer but yes
  ends on the refusal above.
- `--show` prints each such child's walk under `Sign <name> (<path>) first? yes / no`, in the same
  order, then the parent's, and ends on `Answer each stop, then run purlin:sign --answers <file>.`
- `--answers <file>` reads each child's answers under `projects`, keyed by its name, as
  `{"projects": {"sub": {"answer": "yes", "audit": "go on", "stops": {...}}}}`, beside the
  parent's own `audit`, `stops` and `sign`. A child's `sign` is the file's own where it names
  none. A child's `version` there is the version it signs, for a child that states none. Every
  answer is read before anything is signed.
- `--version` names the parent's version alone. A child reads its own, from its folder or its
  `version` in the answers file. In a child's stop every command carries `--project <name>`, and
  a child that states no version is refused with
  `<path>: no version: nothing in this project states one. Write it to <path>/VERSION, or run purlin:sign --project <name> --version <version>.`
- Bump a child's `VERSION` before its `purlin:test --all --commit`, never after: the commit that
  changes `VERSION` puts the results out of date, and the sign-off refuses them.
- The rule is the same at every depth: a child with children of its own signs after them.
- `purlin:sign --check <folder>` checks every package of the project at that folder and of each
  project below it: `<package path>: The package matches its fingerprint.` for each, the path
  from the folder checked, such as `components/a/.purlin/evidence/package/1.4.0.json`, then its
  `Reports beside the package` line.
- `purlin:sign --project <name>` runs in the child of that name, or the folder named.

## Setting up every project from the root

Every step runs in one session at the root: no `cd`, no second session.
`purlin:init --project <path|name>` sets up the one folder it names as `--project-root <folder>`
would, with the same files, nested line and commit subject, `<name>: chore(init): set up Purlin`.
It reads a project's name or path below the root first, then a folder's path from the root, in
the same git checkout, held to the same path checks as a folder it creates. Where nothing is at
that path, setup creates the folder and prints
`wrote <path>/` before its other lines, as long as the path is relative, every part of it a plain
name, none of them `..`, `.`, `.purlin` or `.git`, and the folder lies inside the root's folder,
links followed, so the new project's nearest project above is the root or one below it. A bare
name no project and no folder has is such a path: `--project c1` creates `c1` at the root.
Setting up a folder inside a child, `--project components/a/sub`, makes a project of that child's.
Any other value is refused with exit 2 and nothing written. One folder per run.

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/init/scaffold.py" --project-root . --project <folder> [--yes]
```

Setup asks one question, `Commit the files setup wrote? [y/N]`. `--yes` commits without asking:
pass it only where the person has agreed to the commit.

A folder set up below a project prints, after the files it wrote:

```
Nested project under the root. Its status lists this project from its next run.
```

The parent is named `the root` where it has no parent of its own, and by its name otherwise.
Where the folder's own name was taken ("A project's name"), the line goes on
` Named b-sub: sub is already the name of the project at components/a/sub.`

| The repository | The commands, in order, at the root |
|---|---|
| New | `purlin:init`; `purlin:init --project <folder>` for each component; `purlin:spec <name>:<spec>` for each spec; `purlin:test --all --commit --all-projects`; `purlin:status` |
| Code, no Purlin | `purlin:init`; `purlin:init --project <folder>` for each component; `purlin:spec-from-code --project <folder>` for each; `purlin:test --all --commit --all-projects`; `purlin:status`; then the root's own specs, its anchors and integration tests |
| Components set up, no root | `purlin:init` at the top folder, which printed `No Purlin project here. <n> projects below: <paths>. ...`; `purlin:test --all --commit --all-projects` |
| One Purlin project | `purlin:init --split <folder>` for each component ("Splitting a project"); `purlin:test --all --commit --all-projects` |
| A component added later | `purlin:init --project <folder>`; `purlin:test --all --commit --all-projects` |

**Code, no Purlin: set up every component before writing any spec.** Until the components are
set up, the root sees their code as its own, so its setup ends on
`→ Run: purlin:spec-from-code to write the specs this code already implies.` Pass over that line:
specs written then are the root's, scoped into the components, and each is dropped later as
`scope reaches into another project`. Set up each component, write each one's specs with
`purlin:spec-from-code --project <folder>`, and write the root's own specs, its anchors and
integration tests, only after.

The first test run in a project with an empty `tests` setting sets one and says so, per project;
where the test setup is at the git top folder the entry carries `"cwd": "."` ("The `tests`
setting in a child"). `docs/monorepos.md`, "Set it up", shows each case's output.

## The words an agent reads

Setup writes `.claude/rules/purlin.md`, a few lines telling an agent the project has rules, in
the folder of the project with no project above it. A child writes none and its status says
nothing of one: the file above serves it.

Claude Code loads the file of the folder a session starts in and of each folder above, so a
session started in a child has it. Where one folder of a bigger repository uses Purlin, the file
is in that folder: a session started there has it, one started above it has it once it works on
a file there, and work elsewhere in the repository is told nothing. A child that had the file
before a project was set up above it keeps its copy, which no update refreshes; delete it.

## Splitting a project

`purlin:init --split <folder>` makes a folder of a project into a child. `<folder>` is a path
from the project folder.

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/init/scaffold.py" --project-root . --split <folder> [--include <spec>]... [--move-tests <glob>]... [--name <name>] [--apply]
```

Without `--apply` it is a dry run: it prints the plan and changes nothing. Show the plan to the
person, ask about each spec it lists as straddling and each test it lists outside the folder,
and run it again with their answers as flags and `--apply`. The plan, in the order it prints it:

1. **The child's setup**, as `purlin:init` writes it in the folder: `.purlin/config.json` with
   `name` set to the folder's own name, or to `--name <name>`, `version` and `tests`; the `.gitignore` block;
   `.purlin/evidence/` with its README; `specs/`.
2. **Specs to move.** Each spec whose every `> Scope:` entry lies inside the folder moves to
   `<folder>/specs/<its category>/`, each entry rewritten from the child's folder:
   `components/vision/src/detect.py` becomes `src/detect.py`, and the folder itself becomes
   `**`. No other line of the spec changes.
3. **Specs across the edge**, scoped both inside and outside the folder, are listed with their
   entries outside and stay. `--include <spec>` moves one, each entry outside written as a
   shared path, `/<path from the git top folder>`. A glob that reaches both sides is never
   moved: split the entry with `purlin:spec` first.
4. **Specs refused**: one whose scope reaches into another project stays, even with
   `--include`, with the line `<spec>: scope reaches into the project at <path>.` from
   "Messages".
5. **Tests that move with the folder**: the marked test files inside it stay where they are. One
   citing a spec that does not move is named; its marker names nothing in the child.
6. **Tests outside the folder** that cite a moved spec are listed with the specs they cite, then
   `move these into <folder>, or keep them as root integration tests`. `--move-tests <glob>`,
   matched against their paths from the project folder, moves those it matches into
   `<folder>/tests/` with `git mv`, their markers unchanged.
7. **The child's `tests` setting**, from the parent's entries: a glob inside the folder is
   rewritten from it, a glob of the parent's own folders keeps its last part in each folder of
   the child that holds a matching test (`qa/test_*.py` becomes `tests/test_*.py` for a test
   moved into `tests/`), and an entry that matches no test of the child is left out. Where the
   parent's folder holds a workspace test configuration (the files "The `tests` setting in a
   child" lists, or `pnpm-workspace.yaml`), each entry carries `cwd`, the parent's path from the
   git top folder.

Anchors never move, nor does a spec with no `> Scope:` line or one wholly outside the folder.
No evidence moves: the moved features read `not run` in the child until it runs. Where the parent
holds results of theirs, the split says they stay and that the parent's next run removes them.

With `--apply` it makes one commit, `chore(init): split <folder> into project <name>`, holding
exactly the setup files and the moves, and ends on `Run purlin:test --all --project <name>.`
It refuses, exits 1 and changes nothing for:

- a folder outside the project, or the project's own folder or one holding it;
- a folder that is already a project, or lies in one below this project;
- uncommitted changes anywhere in the project;
- with `--apply`, a move landing on a file that is already there, two tests landing on one path
  under `<folder>/tests/`, or a tracked `<folder>/purlin-report.html`, which the child's
  dashboard would overwrite.

## Sparse checkouts

A child works without its parent in the checkout. Its status reads
`Part of: the project at <path>, not in this checkout`, and its inherited anchors are left out
with that one line.

## Messages

Each line Purlin prints about projects, and what to do.

| Message | What to do |
|---------|------------|
| `Nested project under <parent>. Its status lists this project from its next run.` | Nothing: `purlin:init` set a child up. A ` Named <name>: ...` after it says the folder's own name was taken and which name it wrote |
| `No Purlin project here. <n> projects below: <paths>. Run purlin:init here to see them together.` | Run `purlin:init` in this folder, or start the session in one of the folders named |
| `<name>: project name used twice. <path> and <path> both carry it. Change "name" in one .purlin/config.json.` | Give one of the two children another `name` |
| `<spec>: scope reaches into another project. <entry> is in the project at <path>; its files are that project's. Run purlin:spec <spec>.` | Take the entry out of the scope, or write the rule in the owning project. A shared path, `/...`, owned by a sibling or a descendant reads the same |
| `<feature> <ID>: test comment to correct. <anchor> is an anchor of the project at <path>; its tests belong there. Run purlin:build.` | Move the test to the project that owns the anchor, or take the marker off |
| `<spec> <ID>: test comment to correct. <spec> is a spec of the project at <path>; its tests belong there. Run purlin:build.` | Move the test into the project below that owns the spec, or name a spec of this project |
| `<case>: tied in <a> and <b>. Neither records it.` | `--from-report --all-projects` found a case both projects' test files could hold. Write the report with each case's file, as `references/supported_frameworks.md`, "Reports your build writes", says |
| `<anchor>: not recorded. An anchor of a project with children is proven in parts. Run purlin:test --all.` | Run `purlin:test --all` here: a report cannot prove an anchor's parts |
| `<name>: no problems in <n> specs and <m> markers.` | Nothing: one line per project of `purlin:status --links --all-projects` |
| `<spec>: spec name in several projects. <path> and <path> each have one. Name it as <name>:<spec> or <name>:<spec>.` | Run the command again with one of the forms named |
| `<name>: no project below this one has that name or path. Run purlin:status to see the projects.` | Name the project as its `name` or its path |
| `<value>: no folder to set up. No project below this one has that name, and setup creates a folder only at a relative path inside this project, with no .., ., .purlin or .git part. Run purlin:init --project with a path below this project.` | Give a relative path inside the root, or run setup from the project that holds the folder |
| `<spec> is in the project <path>.` | Nothing: the command ran in that project |
| `purlin: the features named are in the projects <path> and <path>. Run the features of each project on their own.` | Run `purlin:test` or `purlin:audit` once per project |
| `<path>: in the project at <owner>. Its code and rules are that project's. Run purlin:build --project <owner>.` | Make the change in the owning project, in its own session or with `--project` |
| `→ purlin:init --update --project <name>` | Run it to bring the child up to the plugin's version |
| `<n> projects not at this plugin's version: purlin:init --update --all-projects` | The same, for several children: run it once |
| `No sign-off: the project at <path> is not signed at this code. Run purlin:sign --project <name>.` | Sign the child first, or answer yes where `purlin:sign` offers to |
| `<path>: no version: nothing in this project states one. Write it to <path>/VERSION, or run purlin:sign --project <name> --version <version>.` | Ask the person for the child's version: write its `VERSION` and commit it, then run `purlin:test --all --commit --project <name>`, or give `version` under its entry in `projects` of the answers file |
| `No sign-off: signed/<name>/<version> is at <sha7>, and the code has changed since. To sign this code, name a new version: write it to <path>/VERSION, or run purlin:sign --project <name> --version <version>.` | The child's code changed after its sign-off: give it a new version as the line says |
| `<n> projects not met: purlin:test --all-projects` | A parent with no rule of its own: run the projects below, then follow each row's `Next` |
| `<n> projects with no spec: <commands>` | Write each child's first spec with the command its row names |
| `<n> projects not signed at their code: purlin:sign` | Run `purlin:sign` at the parent: its walk offers to sign each first |
| `<name>:` | Opens the output `--all-projects` shows of a project below: each line under it, a question included, is about that project |
| `Part of: the project at <path>, not in this checkout` | Nothing, or add the parent's folder to the sparse checkout to see its anchors |
| `<name>: <n> rules changed. Run purlin:drift --project <name>.` | Run it to see the child's changes |
| `<anchor>: inherited anchor changed. <n> rules changed in <place>. Read its rules again, then run purlin:test --all.` | Read the anchor's `## Rules` again before building, then run `purlin:test --all`. `Its proofs changed in <place>.` stands in for the count where no rule changed |
| `<path>: no Purlin project holds it.` | `projects.py --owner` found no project above the path: it is outside every project |
