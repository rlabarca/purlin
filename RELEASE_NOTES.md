# Release Notes

## v0.11.0

An agent records what your software must never break, and leaves the rest as plain tests. A build
that already runs the marked tests hands its reports to Purlin instead of running them again. A hand
check records a result. The status shows each rule on one line, and reads `met` only for the files
as they are on the disk.

A project coming from 0.10 has nothing it must do unless it signs from a saved answers file: see
[Upgrading](#coming-from-010).

### Direction

Purlin is becoming two small things: guidance while agents work, and a gate after. What lasts is a
short list of what must never break, owned by a person, a proof tied to each, and a signature.
Later releases wind down the rest: results reused by default, the audit as its own step, the long
skills, and `purlin:spec-from-code` as a step. The dashboard and `purlin:drift` are frozen: they
work as they do now and gain nothing new. Each thing that goes is named in one release before it is
removed in a later one. 0.11.0 removes none of them.

### The evidence a sign-off carries

- **A hand check records a result.** The walk asks for `pass`, `fail` or `not done`, then for the
  note. Only a pass is signed: any other result ends the walk with nothing signed and names the
  check. The package, the status and the dashboard show the result. In an answers file a stop's
  `answer` is the result, in place of `note`.
- **A run names every commit its results came from**, with how many came from each, in the package
  and under the run's line in the walk.
- **A test has two last changes in the package**: its own lines, as before, and any file the
  `tests` setting lists for its suite. Each says what it covers. Add a shared helper to that list
  and a change to it shows.
- **One command for a release.** [The sign-off](docs/sign-off.md) and
  [Purlin in regulated work](docs/regulated.md) both give `purlin:test --clean --commit`, which
  runs every test. The second says which versions Purlin records, the operating system's and its
  own, and that it does not record those of your language or test tool.
- **A pass bar for an AI proof.** `@ai(<model>, runs=24, pass=18)` passes on a model when at least
  18 of its 24 model runs pass. With no `pass=` every one must.
- **An earlier result of an AI proof is kept.** A later one over the same inputs does not drop it,
  and the signer reads it. The evidence also records the model the provider reported, the tokens
  and the seconds of each model run.
- **A grader is checked against a person.** `purlin_ai.py check-grader` asks a proof's grader about
  outputs you judged. The signer reads how often the two agreed, or
  `grader not checked against a person`.

### Results and commands you can rely on

- **The status shows each rule on one line**, with whether its tests pass, so you review what the
  project must hold without opening a file:
  `cart RULE-1: A discount never takes a total below zero  passed`. Over 40 rules one line names
  `purlin:status <name>` instead, whose view now gives each rule's sentence too. A line over 120
  characters ends ` ...`; `purlin:status --rules <name>` prints it whole. On the dashboard a
  spec's rules are one line each, and a press gives the whole sentence.
- **The status says when results were reused.** `Tests: met` alone means every test ran on the code
  as it is. Else it counts the others: `Tests: met, 27 results reused from earlier runs`. The
  dashboard and the sign-off say it too. `purlin:test --clean --commit` runs every test: optional,
  except before a release. "Reused" replaces "carried forward" and "kept" in every line a run prints.
- **Your test command is set, not asked.** Setup writes the command of the test tool you name, with
  `--test-tool`, or of the one it finds. The first run does where setup could not. `--commit` commits
  the setting with the work.
- **Asking for an update is the yes.** Your agent updates the project, says what changed and pushes
  nothing. It asks only before removing a workflow file that may be your own.

### Large projects

What 0.11.0 adds for a large project is on the side of its rules, and for many agents at work on one
machine. The way to record results is Purlin's own run, on a machine where the tests run. Taking in
a report from another machine is limited: it ties a case only where the report names its test file
by a path this checkout has, or one from the top folder. It does not map one folder to another, and
a report it can tie nothing of is refused with the reason.

#### Your build's reports become evidence

- **`purlin:test --from-report <path>`** reads the JUnit XML, TRX or `go test -json` reports the
  project's own build wrote, ties each case to its marked test as a run does, and writes the
  evidence. It starts no test. Several reports go in one call or one call after another, and what
  each brings is added. The format is read from the file's content.
- **Each proof keeps its latest result.** A report updates the proofs whose tests it holds. Every
  other proof keeps its result, and the spec's view shows its age:
  `reused from bf1cf09 on macOS, 3 days`. Once the code changed it reads `out of date`, not `not run`. An AI proof is never taken from a report.
- **A report counts by the code it ran on.** Tests run first and committed after stand. A report is
  refused for a feature where the spec, a file in its scope or a marked test was written in this
  checkout after the tests ran, as an edit or a checkout of another branch does. The other features
  are recorded, and the run exits 1.
- **A report from another machine** is recorded as that machine's with `--machine <name>` and
  `--system <os>`. It must name the commit it ran on, with `--on-commit <commit>`, and that commit's
  files are compared with yours.
- **An older pass never replaces a newer failure** over the same files: the run says so and exits 1.
- **They count for a sign-off, and the signer is told.** The evidence must name the report's time,
  path and sha256, the commit, the machine, who recorded it and whether anything was uncommitted.
  The walk says which rules came from a report. Purlin cannot tell a report written by hand, and
  whether the machine is one you trust stays the signer's judgment.
- **A report with no time of its own**, as `node --test` writes, gives results for the status alone:
  `purlin:test --all` does not carry them and a sign-off does not count them.
- **On a build server**, `scripts/run/purlin_run.py --ci --from-report <folder> --commit` records
  the `ci/` section after the tests. `--all-projects` records one build's reports in each project;
  a case two projects could both hold is recorded by neither and named.
- **Each tool's report settings** are in `references/supported_frameworks.md`, "Reports your build
  writes": pytest needs `-o junit_family=xunit1`, and jest the four `JEST_JUNIT_*` variables.
- **Two runs of one project at once** never record each other's results. The second waits for the
  first's suite to finish, and says so.

#### A run that stops early

- **A suite cut short, or one that cannot load, keeps what was recorded.** Tests with no result keep
  their earlier one, `out of date` where the code changed since. The run names the limit that stopped
  it: its own, or the suite's command's.
- **Evidence of a feature with no spec here is removed in the open**: one line names each and where
  its spec went, and the commit says the same.
- **A run far wider than your change says so before it starts**, with the command for the features
  you touched.
- **An update of every project is one commit.**

#### What a run would start

- **`purlin:test --list`** prints each feature the same run would start, why, and its proofs and
  test files. It starts nothing and writes nothing.
- **`--against [<ref>]`** lists what the branch changed instead, uncommitted and untracked files
  included, and reads no result. A helper no `> Scope:` names, such as a `conftest.py`, is not seen,
  so the listing is not a guarantee.
- **It costs about what a status does.** On the generated repository of 16 projects below, every
  project listed takes 2.6 s after a status.
- **`--json`** prints either listing as one object, for a job runner that starts the tests itself.
  With `--all-projects` one call covers every project.

#### Number collisions repaired before the merge

- **A safe number when the rule is written.** `scripts/spec/renumber.py <spec> --next`, which
  `purlin:spec` runs, fetches the remote the work joins, for 10 seconds at most and at most once in
  5 minutes, goes on where it cannot, saying so where the remote does not answer, and gives the
  number above every one the spec holds on any branch this clone knows:
  `login: the next rule is RULE-10 and the next proof is PROOF-2.` `--rules <n> --proofs <m>` asks
  for several.
- **A number given is claimed** for the worktree that asked, until a branch holds it or for 14 days,
  so no other worktree of the clone gets it. Asked again before it is written, `--next` gives the
  same number back.
- **The `base` setting names the branch a project's work joins**, as `"base": "origin/integration"`.
  The status, `purlin:drift` and `--against` with no ref compare with it, else with the remote's
  default branch, else, with no remote, with the clone's own `main` or `master`. A child project
  with no `base` takes that of the project above.
- **A collision shows in the plain status.** On a branch, each number the branch added that the
  branch its work joins took or retired is named, with no flag:
  `login RULE-9: number taken on origin/main. Run purlin:spec login.` `--against <ref>` names
  another target. A rule merged once and then reworded is no collision. The evidence package leaves
  these lines out.
- **The branch's own collisions are fixed without a question.** Before a commit holding a spec,
  `purlin:spec` and `purlin:build` run `renumber.py --all --against --yes`, and
  `purlin:test --commit` does the same before it starts a test. It fetches first, as `--next` does.
  A number still to move is work left, `1 number to move: purlin:spec`, and the status then offers no
  sign-off. Only lines the branch added move, above the highest number either side has held, with
  the branch's test comments, committed or not. Another branch is named only where a test comment it
  wrote itself has to follow. It still stops and asks where both sides changed the same line. Where
  both sides wrote the same proof line for a rule that moves, the branch's takes a number of its own.
  With no branch to compare with, it changes nothing and exits 0.
- **Resolving a conflict moves no test comment whose own number stays.** 0.10.4 could move the
  comments of other tests in the same run, after an earlier merge had moved both their proofs and
  the comments.
- **Lines that still cite a moved number are named**, up to 20, and left to you:
  `docs/guide.md:3 names login PROOF-4, which is not changed. If it means the line that moves, change it to PROOF-5.`
- **The backstop** is a pull request check running
  `scripts/run/purlin_status.py --links --all-projects --against`, which fails on a collision that
  got through.

#### A fast status and a link check

- **The status reads git once per checkout** and hashes only changed files; each scope entry, the
  markers, the sign-offs and the pin check are read once per status; a child naming a shared path
  is reused while those files are unchanged. The output is the same.
  Files git would convert, such as one with other line endings, are hashed too, so a status and a
  run agree. With `core.checkStat=minimal` or `core.trustctime=false`, every file is hashed.
- **`git blame` and the sign-off checks are kept between statuses** under
  `.purlin/runtime/cache/`. Only the status and `purlin:test --list` read them. A sign-off signed
  with a GPG key is verified by every status. `PURLIN_NO_CACHE=1` turns the cache off.
- **Timings**, warm, the median of 3: Purlin itself 14.3 s to 3.7 s; a generated repository of 16
  projects and 5,300 proofs 3.6 s to 2.2 s at its root, and 31.4 s to 18.2 s cold.
  [monorepos.md](docs/monorepos.md#big-repositories) has the table.
- **`purlin:status --links`** checks the links between specs and tests alone, with no evidence,
  fingerprint or history: a marker naming nothing, a number written twice, a marker on another
  project's spec, lines left from a merge conflict. It exits 1 on any, in 0.9 s on Purlin's two
  projects. A proof with no test yet is counted, not failed. With `--against [<ref>]` only problems
  the branch added fail, over every project with `--all-projects`. It changes no file and nothing in
  the git folder, so it is safe in a pre-commit hook. Purlin installs no hook.
- **A settings edit puts no result out of date.** The fingerprint's `tests` part covers the marked
  test files alone, and the notice that a tests setting changed is gone. Where the edit changes the
  command that runs a feature's tests, `purlin:test --all` runs that feature again and a sign-off
  refuses the old result. A section written by 0.10.4 is compared as 0.10.4 compared it.
- **A number written twice fails only the rule it touches.** A line left from a merge conflict
  still fails every rule of its spec, and a run still exits 1.

### Rules that matter

- **A rule is something the software must never break**: breaking it would harm a user or their data,
  break something another program or team depends on, make a result read better than the truth, or
  open a security hole. The skills and the agent definition write a rule for nothing else, and
  they say it of the result a person or a program sees, not of the code. So a request adds fewer
  rules. `references/musts.md` is the one home of these criteria.
- **Your old rules are left as written.** A rule's words change only when a request makes them
  untrue. A new command that must keep an old rule adds a case to that rule's test.
- **Ask your agent to trim the rules you have.** It shows a card per spec, with the protection lost,
  and removes none before your yes (`references/spec_quality_guide.md`, "Reviewing the rules a
  project has").
- **Purlin's own rules went through that review**: 1,110 became 515, each removal approved by a
  person.
- **A proof names an operating system only where that system could change the answer**, in a
  project that supports it: paths, other programs, locks, text encoding. The rule stays the same on
  every system. Whether your software runs there in general is for your own CI.
- **The rest stays a plain test**, tied to no rule. It is the project's own: Purlin does not run,
  count or record it.
- **A request that conflicts with a rule changes the rule.** The agent changes the rules so they
  agree with the request and with each other, and stops to ask only where the request is ambiguous.
- **The reply ends on a closing report**: each rule added, changed or removed, and what was left as
  a plain test. These are judgment calls, and you say which to change.
- **`.claude/rules/purlin.md`** tells your agent the project has rules, in at most 90 words, which
  Claude Code loads by itself. Setup and `purlin:init --update` write it and say so. Text of your
  own there is moved to `.claude/rules/purlin-kept.md`, and your `CLAUDE.md` is not changed. The
  file is part of no fingerprint.
- **`purlin:status --covering <path or spec> [...]`** prints each rule that already covers some
  files, one line each, then their count. A project of 4,000 rules answers in under 2 seconds.
- **A reworded proof whose test still shows it** is cleared by one line in a commit message,
  `Tests read: login PROOF-4`, with the test left as it is. Until then the tests read `not met` and
  a sign-off is refused.
- **An agent loads fewer words** than under 0.10.4 to record a rule and build it, to fix a bug, and
  to finish and look at the status. A test holds each total under the released one.

### The status never says more than it knows

- **A result counts only for the files the tests ran over.** The fingerprint is taken before the
  first test starts. A spec, a code file or a test changed while they ran leaves the results out of
  date, and the run says so.
- **A file git does not track counts by its content**, under a feature's scope or as a marked test
  file. Committing it as it is changes nothing. An anchor counts such a file where it is code.
- **A spec that cannot be read is named, never skipped.** Where its file is not UTF-8 text, each
  rule still legible in it reads `failed`, and a test run exits 1.
- **A suite that cannot load its tests** has no result reused: the run shows the tool's error,
  and no rule passes on an earlier result.
- **A child project's run never replaces the root's own result** of an anchor it inherits. A
  violation in the child stands beside it and fails the rule until the child repairs it.
- **`purlin:anchor sync` pins the commit its copy was read from.** Where the source moves while it
  is read, it writes nothing and exits 2.
- **A settings edit puts no result out of date.** Where the edit changes the command that runs a
  feature's tests, `purlin:test --all` runs that feature again and a sign-off refuses the old
  result.
- **A number written twice fails only the rule it touches.** A line left from a merge conflict
  still fails every rule of its spec, and a run still exits 1.

### Commands and settings added

- `purlin:test --from-report <path> [...] [--machine <name>] [--system <os>] [--on-commit <commit>]`,
  with `--commit` and `--all-projects`; `scripts/run/purlin_run.py --ci --from-report <path>`.
  Refused beside `--audit`, `--clean`, `--all`, `--settle` and `--feature`.
- `purlin:test --list [feature ... | --all | --against [<ref>]] [--json]`, with `--all-projects`.
- `purlin:status --covering <path or spec> [...]`.
- `purlin:status --links [--all-projects] [--against [<ref>]]`.
- `purlin:status --against [<ref>]`, the collisions against another target.
- `scripts/spec/renumber.py --all --against [<ref>]` and
  `scripts/spec/renumber.py <spec> --next [--rules <n>] [--proofs <m>]`, run by the skills.
- `pass=<k>` beside `runs=<n>` in an `@ai(...)` tag.
- The `base` setting in `.purlin/config.json`, which the `purlin_config` tool writes too.

### Formats

| File | Format-Version | What changed |
|---|---|---|
| `spec_format.md` | 26 to 27 | `pass=` in an `@ai(...)` tag; a number written twice fails only the rules it touches; a spec that is not UTF-8 text is named |
| `marker_format.md` | 7 to 8 | reading a report a build wrote: the format from its content, which proofs a report updates, the `cwd` a report's names are read from |
| `evidence_format.md` | 20 to 27 | 21: `reports` on a section recorded from reports; what a `ci/` section holds; proofs carried within a section; the fingerprint's `version`, and its `tests` part without the `tests` setting; `command`; `from_report`; `bar`, `earlier` and what each model run records; `graders`. 22: `machine` in `from_report`. 23: `part` on a result a child's run added. 24: files git does not track count. 25: `.claude/rules/purlin.md` counts in no part. 26: `commit` in `from_report`; runs at once write one after the other. 27: `kept`, an earlier result that no longer counts |
| `package_format.md` | 20 to 23 | `from_report` on a run and on a test whose result a report gave; `commits` on a run; `result` on a hand check; `covers` and `suite_change` on a test; `report_commit` on a run |
| `signature_format.md` | 19 to 21 | `shown.ai_proofs`, the lines on the AI proofs; `result` in `notes`; `commits` in `shown.runs` |

### Coming from 0.10

**Nothing is required, with one exception.** A saved answers file for `purlin:sign --answers` must
give `pass`, `fail` or `not done` as the `answer` of each hand check's stop. For the rest, run
`purlin:init --update`: it writes the version, `.claude/rules/purlin.md` and the page, in one commit.
[Upgrading](docs/upgrading.md#from-0104-to-0110) says what to change if your build already runs the
tests, if you renumber with a tool of your own, or if a hook of yours checks ids.

- **Your specs, tests and evidence stand.** Rules keep the form 0.10 reads, and nothing asks you to
  remove one. A result 0.10.4 recorded is compared as 0.10.4 compared it, so it stays current.
- **Your sign-offs count.** One reads `1 commit since` after the update, because the update is a
  commit. `purlin:test --all --commit` reuses the unchanged results without running them; then
  sign again if you sign. A hand check signed under 0.10 reads `before hand checks had a result`.
- **The status prints more lines**, one per rule. A script of yours that reads its text may need a
  change; the evidence files are the form to read from a program.
- **A status may name work 0.10 did not see**: an untracked file in a scope, or a spec that is not
  UTF-8 text.

**Coming from 0.10.0 to 0.10.3**, run the same command;
[its section](docs/upgrading.md#from-0100-to-0103) says what changes at once. An existing sign-off
reads `1 commit since` after the update: `purlin:test --all --commit` reuses the unchanged results
without running them, then sign again if you sign.

**Update the plugin on every machine, together.** A plugin older than the project now says so and
records nothing:
`This project was set up by Purlin 0.11.1, newer than this plugin, 0.11.0. Run claude plugin update purlin@purlin --scope project.`
0.10.4 and earlier have no such check. They read your specs and packages, read results 0.11.0
recorded as `out of date`, and their `purlin:init --update` writes the older version back.
The status then names the commit that did, and `purlin:init --update` puts it right.

## v0.10.4

One repository can hold several Purlin projects, each with its own specs, tests, evidence and
sign-off, under a root that holds the rules for all of them. Closes
[#15](https://github.com/rlabarca/purlin/issues/15).

### Nested projects

- **A project is a folder holding `.purlin/config.json`.** One repository may hold several, at
  any depth. The nearest project folder above another is its parent. There is no list of
  projects to keep: a folder becomes a child when it is set up, and its parent lists it from its
  next run. Each file belongs to the nearest project above it, and siblings never read each
  other. A repository with one `.purlin/` folder reads exactly as before.
- **A new guide, [Several projects in one repository](docs/monorepos.md)**, with real output for
  each step, and a new reference, `references/projects.md`, which holds every rule.
- **The root shows its children.** Its status adds `Projects: 2 · 1 met · 1 signed` and a table,
  one row per direct child: its `Tests`, its `Sign-off`, its rules passing and its next step.
  More than 5 children fold those met and signed into one line. A child's status reads
  `Part of: <parent>`. The dashboard has a `Projects` section that links each child's own page.
- **A root anchor covers every project**, proven in one part per child. A commit in one child
  puts only that part out of date. A child shows the anchors it inherits under
  `Anchors from the root`, read-only, and they never block it.
- **Each project signs at its own pace.** A child's tag is `signed/<name>/<version>` and its
  commit subjects open `<name>: `. The root is refused a sign-off while a child is not signed at
  its code, and `purlin:sign` at the root offers to sign each such child first.
- **A root with no spec of its own** may exist only to list its children: it gets the full
  status and dashboard, its table alone.
- **A child's name** is the `name` in its `.purlin/config.json`, else its manifest's name, else
  its path from the git top folder.

### Commands added

- `purlin:init --project <path|name>` sets a folder up from the root, creating it where it is
  missing, one folder per run.
- Every command takes `--project <name|path>` and runs in the project of that name or path;
  `references/purlin_commands.md` gives each one's syntax. `<name>:<spec>` names a spec of one
  project, and a spec name the root does not have is looked up below it.
- `--all-projects` runs `purlin:test`, `purlin:audit` and `purlin:init --update` in each project
  below, deepest first, then here, with one line per project and its own commits.
  `scripts/run/purlin_run.py --ci --commit --all-projects` does the same on another system.
- `purlin:status --projects` lists every child row, none folded. `purlin:status --rules <spec>`
  prints a spec's rule lines alone, for an agent to read an inherited anchor before it builds.
- `purlin:init --split <folder>` makes a folder of a project into a child: a dry run first, then
  one commit with `--apply` that moves the specs scoped inside it and writes its setup.
  `--include <spec>` moves a spec scoped across the edge, `--move-tests <glob>` moves tests from
  outside, and `--name <name>` names the child.
- A `tests` entry takes `cwd`, the folder its command runs in, and `{project}`, the child's path,
  for a workspace that runs every test from the top folder.
- A scope entry opening with `/`, such as `/libs/common/**`, names shared code from the git top
  folder.

### Formats

Each format a consumer reads changed, except the anchor's:

| File | Format-Version | What changed |
|---|---|---|
| `spec_format.md` | 25 to 26 | `/` scope entries; an entry reaching into another project is warned of |
| `marker_format.md` | 6 to 7 | the walk stops at a child's folder; `cwd` and `{project}` in a `tests` entry; a marker naming a parent's anchor |
| `evidence_format.md` | 19 to 20 | a root anchor's section holds one part per child; `dirty` counts an uncommitted `.purlin/config.json` |
| `signature_format.md` | 18 to 19 | a child's tag and subject |
| `package_format.md` | 19 to 20 | `projects[]`, each direct child's signed state; `same_code` reads false after a change to `.purlin/config.json` |

The dashboard's payload is at schema 21, adding `projects`, `parent` and `inherited`.

### Changed

- **A change to `.purlin/config.json` now puts a sign-off out of date**, and the results for a
  sign-off with it, whatever key changes, in a single project as in a nested one.

### Fixed

- **A project in a subfolder of a repository misread itself.** Git names paths from its top
  folder, so a project below it misread its own evidence, its uncommitted changes and what made
  its sign-off stale. Every git read now runs from the project folder, and the same project
  reads, runs, signs and drifts the same in a subfolder as at the top.
- **A sign-off in a child named another project's commit.** `Signing <version> at <sha>` stepped
  back to a sibling's or the root's commit; it now steps back over the project's own folder.
- **`purlin:init --update` would have dropped a child's `name`**, reading it as a 0.9.5 setting.

### Purlin's own repository

- **The dashboard is a nested project**, `dashboard` at `scripts/report/`, with its own specs,
  tests, evidence and tag `signed/dashboard/<version>`. A release signs it first, then the root.
- **The shipped page moved to `scripts/report/dist/purlin-report.html`**, so the dashboard
  project's own board never overwrites it. `purlin:init` copies it from there.

### Upgrading from 0.10.3

For a single project, `purlin:init --update` writes the new `version` into
`.purlin/config.json` and commits it, so a 0.10.3 sign-off then reads
`signed <version>, 1 commit since`. Run `purlin:test --all --commit`, then `purlin:sign`, to
sign again at the new code. To split one, run `purlin:init --split <folder>` and read its dry
run first.

## v0.10.3

A guide to spending less on models, with two measured trials, and the evidence names the model
behind each planted bug.

### Spending less on models

- **A new guide, [Spending less on models](docs/spending-less.md).** It says where Purlin uses a
  model and who chooses it, what Purlin does by default, and what you can do: run Purlin from an
  orchestrator, choose the planted bugs' model, or work by hand.
- **The orchestrator pattern.** Spec and sign in a session on Opus; build with
  `claude -p --model sonnet`; test, audit and status as scripts that start no session. In a
  trial of 3 runs per arm it cost $6.37 a run against $7.90 for one Opus session, 19% less,
  and passed all 90 acceptance checks.
- **The planted bugs' model.** The audit's own calls go to the model `ANTHROPIC_MODEL` names,
  else Claude Code's default. They are more than half the cost of a first audit, about $0.09 a
  rule on Opus.
- The idea and the first trial came from
  [PR #10](https://github.com/rlabarca/purlin/pull/10).

### Writing a spec

- **Every name the input gives goes into a rule or a proof, word for word:** a function and its
  arguments in their order, a field, a file, a format. `purlin:spec` lists each and checks a
  rule or a proof holds it before it shows the rules, so a build started in a new session
  guesses nothing the input settled.
- **Each rule has a proof of its own.** A proof names several rules only where it drives one flow
  through all of them, so one weak test does not make several rules weak.

Neither lowers the cost of a run by itself. In the trial, without them, a build started in a
new session failed 8 of 90 checks and its audit found 74% of rules strong; with them it
passed all 90 and found 88% strong.

### The audit

- **Each planted bug records the model that wrote it**, under `model` in the evidence. A bug
  kept from an earlier audit keeps its own model, and one written before 0.10.3 reads
  `unknown`. `evidence_format.md` and `package_format.md` are at Format-Version 19.

### The dashboard

- **The top bar names the project** beside the mark, where 0.10.2 showed `purlin`.

### Upgrading from 0.10.2

Nothing to do. Evidence written by 0.10.2 reads as before; its planted bugs read `unknown` for
their model until the audit plants them again.

## v0.10.2

`purlin:init --update` commits only the files it changed.

### Fixed

- **A run that changed nothing made a commit anyway.** Answering no to every question still
  committed whatever you had staged, under the subject `chore(update): restore ` with nothing
  after it.
- **Every update commit took your staged changes with it.** A restore or a migration from 0.9.5
  committed the files it wrote together with anything already staged. It now commits its own
  files alone, and what you staged stays staged. One exception: a file the update itself
  rewrites, such as `.gitignore`, is committed as the update left it.

## v0.10.1

The dashboard opens anywhere, and Purlin reads git the same on Windows as on macOS and Linux.

### The dashboard

- **The page carries its own data.** `purlin-report.html` no longer reads
  `.purlin/report-data.js` beside it, so it opens with no server: from disk, in the browser pane
  of the Claude Code desktop app, as an email attachment or as an artifact. The next command
  removes the old data file. A copy you send carries what the board shows, signer email
  addresses included.
- **`purlin:status --open` shows it.** It writes the page, then opens it in your default
  browser, or prints its path where no browser can be reached, as on a CI runner.
- **The status names it.** Its fourth line reads
  `Dashboard: purlin-report.html (purlin:status --open opens it)` wherever it wrote the page.
- **The agent keeps it current.** After it changes a spec, a test, code in scope, the settings
  or the checkout, it runs `purlin:status` before it ends its turn.

### Windows

- **A commit message outside cp1252 no longer stops `purlin:drift`.** A curly quote or an
  arrow such as `”` or `←` raised `UnicodeDecodeError`. Every program Purlin starts is now read
  as UTF-8, whatever the system's own encoding.

### Upgrading from 0.10.0

1. `purlin:init --update` adds `/purlin-report.html` to `.gitignore` where it is missing. A
   project 0.10.0 set up already has it.
2. `purlin:status` writes the new page.

## v0.10.0

0.10.0 is a different tool from 0.9.5. Purlin keeps two things in your repository, the evidence
and a person's sign-off, and shows two facts about them. It no longer installs anything in your
test suite.

### The key changes

- **A test is any test of yours with one comment above it**: `# purlin: login PROOF-1`. The
  proof plugins, the proof files and the git hooks are gone.
- **You name your own test command.** The first test run suggests one and you confirm it.
- **Two facts replace the receipt.** `Tests: met` and `Sign-off: signed 0.10.0 at a1b2c3d`.
  Nothing gates a commit or a push.
- **A result goes out of date** when its rule, its test or its code changes, until the next run.
- **The audit plants a bug.** A rule reads `strong` when its test catches the bug and `weak`
  when it does not. 0.9.5 graded a test by reading it.
- **`purlin:sign` signs the evidence, and it is optional.** It builds one evidence package and
  takes a signature in a signed commit. The first writes the tag `signed/<version>`.
- **A prompt or a skill is tested like code.** Tag a proof `@ai(<model>)`; add
  `@graded(<grader>)` for a second model to judge the output.
- **Slow proofs stay out of the way.** Tag one `@slow` and only `purlin:test --all` runs it.
- **An anchor covers the whole project.** A spec names no anchor.

### What is gone

- `purlin:verify` and its receipts, `purlin:unit-test`, `purlin:find` and `purlin:rename`.
- The `HOLLOW` grade, and grading a test by reading it. `strong` and `weak` stay.
- The tier tags `@integration` and `@e2e`. `@windows` is now `@env(windows)`.
- Every setting but `version`, `tests` and `runs`, and the per-person settings file.
- The design tie to Figma, the skills for Claude Desktop, and C and PHP support.
- The workflow files for other systems. A run on Windows is your project's own setup.

### Upgrading from 0.9.5

1. `purlin:init --update` lists each change, asks before it, and makes one commit with a
   backup.
2. `purlin:test --all --commit` runs every test. Every rule reads `not run` until it does.

[docs/upgrading.md](docs/upgrading.md) walks it. 0.9.5's receipts and `@manual` stamps do not
carry forward.

### Words from 0.9.5, and what to say now

| 0.9.5 | 0.10.0 |
|-------|--------|
| `purlin:verify`, receipt | `purlin:test --all --commit`, then `purlin:sign` |
| `purlin:unit-test` | `purlin:test` |
| proof marker, `@pytest.mark.proof(...)` | the comment `purlin: <feature> PROOF-<n>` |
| proof plugin | your own test command |
| `STRONG`, `WEAK`, `HOLLOW` | `strong` or `weak`, by a planted bug |
| `@manual(<email>, <date>, <sha>)` | a hand check, noted at the sign-off |
| `purlin:find` | `purlin:status <name>` |

### Limits

- The parts are proven on Windows. The whole path on Windows, from setup to a sign-off, was
  not walked.
- Purlin works with Claude Code alone. It cannot prove your code is correct, and it makes no
  claim of compliance.

The formats stand at spec 25, anchor 12, evidence 18, signature 18, package 18 and marker 6.

## 0.9.5 — Windows-scoped proof checks & C# support

### Fixed

- **`purlin:audit` now runs on Windows.** The audit toolchain shells out to `scripts/audit/static_checks.py`, which was unusable on Windows for three independent reasons, each fixed here (issue #3):
  - **`import fcntl` crashed the module on load.** `fcntl` is POSIX-only, so *every* subcommand (`--read-cache`, `--load-criteria`, `--check-proof-file`, Pass 1, `--write-cache`, `--prune-cache`) died with `ModuleNotFoundError` before doing any work. `fcntl` is now imported under `try/except ImportError` behind a `_HAS_FCNTL` flag, and the audit-cache lock goes through `_lock_exclusive`/`_unlock` helpers that use `fcntl.flock` on POSIX and `msvcrt.locking` on Windows — preserving the exclusive read→merge→write serialization that keeps concurrent subagent writers from clobbering each other (`static_checks` RULE-25/RULE-29).
  - **Text I/O assumed UTF-8.** ~16 `open()` calls omitted `encoding=`, so on a Windows cp1252/ASCII locale they raised `UnicodeDecodeError` reading the tool's own UTF-8 files (e.g. `references/audit_criteria.md`). Every text-mode `open()` now specifies `encoding='utf-8'` (`static_checks` RULE-30).
  - **`--load-criteria` printed non-ASCII to a non-UTF-8 console.** Even after the read fix, the criteria text (which contains `✓`/`⚠` glyphs) raised `UnicodeEncodeError` on an ASCII stdout. `static_checks.py` now reconfigures stdout/stderr to UTF-8 at startup (`static_checks` RULE-30).

### Added

- **Deterministic Pass-1 coverage for C#/.NET tests.** Pass 1 previously recognized only pytest/Jest/Shell markers, so xUnit/NUnit/MSTest tests carrying `[Trait("PurlinProof", "feature:PROOF-N:RULE-N:tier")]` produced zero proofs and the structural checker silently no-op'd on `.cs` files. The new `check_csharp` analyzer parses those trait markers, locates each `[Fact]`/`[Theory]` method body via a C#-aware brace/string scanner, and runs assert-true / no-assertion detection — recognizing xUnit `Assert.*`, NUnit `Assert.That`, MSTest `Assert.*`, FluentAssertions `.Should()`, and Playwright fluent assertions (`Expect(...)`/`Assertions.Expect(...)` chained to a `To*Async()` matcher) as assertions (`static_checks` RULE-31). A bare `Expect(x)` with no matcher chain is still flagged `no_assertions`. The dispatch was extracted into `analyze_test_file()` and now routes `.cs`. `references/supported_frameworks.md` documents the new coverage. To keep this broader structural acceptance from masking weak tests, the Pass-2 audit criteria gained a "presence/visibility-only assertion" WEAK check (`references/audit_criteria.md` → Criteria-Version 17).
- **Portable interpreter guidance in `purlin:audit`.** `skills/audit/SKILL.md` documents a `python3 → python → py -3` fallback for invoking `static_checks.py`, since stock Windows does not put `python3` on PATH (`skill_audit` RULE-15).
- **`purlin:audit` reaches C# tests even when `test_file` is empty.** Under `dotnet test`, `TestCase.CodeFilePath` is often null (no surfaced source info), so the xUnit logger emits proof entries with a blank `test_file` — which previously blocked the audit skill from locating the `.cs` code to scan (Pass 1) or read (Pass 2). `static_checks.py` now exposes `--resolve-source <test_name>`, which derives the declaring type from the fully-qualified `test_name` and locates its `.cs` file (skipping `bin`/`obj`), and `skills/audit/SKILL.md` uses it as a fallback (`static_checks` RULE-32, `skill_audit` RULE-16). Populating `test_file` natively still requires `RunConfiguration.CollectSourceInformation=true` with full PDBs — now documented.

### Testing

- New proofs: `static_checks` PROOF-44/45 (AST structural guards — no unconditional `fcntl` import; `encoding='utf-8'` on every text-mode `open()`), PROOF-46–49 (C# assert-true / no-assertion / multi-framework assertion recognition / `.cs` dispatch), PROOF-50 (Windows lock path driven through an injected fake `msvcrt`, `@integration`), PROOF-51 (full CLI pipeline via real subprocess, `@e2e`), PROOF-52 (the cp1252 failure reproduced by running `--load-criteria` under `PYTHONUTF8=0`/`LC_ALL=C`, `@e2e`); `skill_audit` PROOF-15. PROOF-55 covers the Playwright assertion recognition (and the bare-`Expect` negative). Windows behavior is now verified for real on a `windows-latest` GitHub Actions runner — `.github/workflows/windows-proofs.yml` runs PROOF-53 (native `msvcrt` lock path, `_HAS_FCNTL` genuinely False) and PROOF-54 (`--load-criteria` under the native console codec) in the dedicated `@windows` proof tier and commits the results back — in addition to the host simulation (fake `msvcrt`) and ASCII-locale subprocess repro. Independent audit of the new proofs: STRONG at 100% integrity, 0 WEAK/HOLLOW.

## 0.9.4 — Plugin-bundled MCP server & e2e proof quality

### Fixed

- **MCP server no longer version-pinned in consumer projects.** `purlin:init` wrote a project-level `.mcp.json` entry with an absolute path into the versioned plugin cache (`~/.claude/plugins/cache/purlin/purlin/<version>/scripts/mcp/purlin_server.py`). Project-scope `.mcp.json` takes precedence over plugin-provided servers and old cache directories stick around, so every plugin update silently stranded the project on the previous release's server — fresh data, stale code, no error (this is exactly how a 0.9.3 project kept rendering dashboards with 0.9.1 logic). The server is now bundled with the plugin itself: `.claude-plugin/plugin.json` declares it under `mcpServers` with `${CLAUDE_PLUGIN_ROOT}`, which Claude Code resolves to the installed plugin path on every launch, so the server always tracks the installed version (`skill_init` RULE-38/39). Init no longer writes a `purlin` entry into the project's `.mcp.json`; it removes the legacy entry while preserving any other MCP servers in the file (`skill_init` RULE-40).

  **Upgrading an existing project:** after updating the plugin, run `purlin:init --mcp` once (new flag — runs only the migration step) to remove the stale entry, then `/reload-plugins` (or restart the session).

- **`sync_status` flags the legacy entry automatically.** When the project's `.mcp.json` defines a `purlin` server pinned to a plugin-cache path, every status report opens with an advisory naming the pinned path and a `→ Run: purlin:init --mcp` directive — so pre-0.9.4 projects surface the migration on their first status call instead of relying on release notes (`sync_status` RULE-38). Dev checkouts (purlin entries pointing outside the plugin cache) are exempt.

### Added

- **E2E proofs must be observable flows.** Reverse-engineering UI-heavy codebases with `purlin:spec-from-code` produced implementation-coupled proofs tagged `@e2e` ("Assert `config.ts` AES-decrypts...", "Assert `loginRedirect` uses scope X") — satisfiable without launching the app, steering builders into unit-style tests that audit WEAK/HOLLOW. The quality guide now has a canonical **"E2E proof descriptions (observable flows)"** section (`references/spec_quality_guide.md`): `@e2e` proofs read as arrange → act → observe through the real running app, never name source files or internal functions, observe data contracts at the boundary they cross (outbound request, rendered output, storage state after a real flow), and stay tool-agnostic — executable by Playwright, Cypress, an MCP-driven browser, or screenshot + vision (`purlin_references` RULE-13).
- **E2E Proof Tier Integrity audit criteria.** `references/audit_criteria.md` (Criteria-Version 16) adds two Pass 2 WEAK criteria at HIGH priority applying to ALL `@e2e` proofs, not just design anchors: **tier mismatch** (test tagged `@e2e` never drives a browser/renderer/full stack — or the converse, a render/flow test with no tier tag) and **source-constant assertion** (asserting a config constant where the rule describes runtime behavior) (`purlin_references` RULE-14). The version bump does not invalidate audit caches — the cache key excludes the criteria version.
- **E2E runner reality check in `purlin:spec-from-code`.** Phase 1 records an `e2e_capable` flag; when a category's generated proofs include `@e2e` and no e2e runner is detected, the skill warns in the category review block and the Phase 4 summary instead of silently emitting unrunnable proofs (`skill_spec_from_code` RULE-32). `references/supported_frameworks.md` gains an **"End-to-end (browser) proofs"** section documenting interim proof emission through the existing Vitest/Jest markers or shell `purlin_proof` wrappers (`purlin_references` RULE-15).

### Changed

- **`purlin:spec-from-code` enforces proof quality at generation time.** The step 7 tier review now runs an inverse check — every `@e2e` description must match its tag or be rewritten/retagged (`skill_spec_from_code` RULE-30) — and step 11 validation rejects proof descriptions naming source files or internal symbols (`skill_spec_from_code` RULE-31). `purlin:spec` applies the same observable-flow check in Validate-Before-Commit (`skill_spec` RULE-8).

### Testing

- New proofs: `skill_spec_from_code` PROOF-42..45, `skill_spec` PROOF-9, `purlin_references` PROOF-13/14/15 (grep guards over the skill and reference text). Independent audit of the new proofs: 0 WEAK/HOLLOW (all structural documentation guards, excluded from integrity scoring); 3 advisory regex-precision findings applied before commit. Full suite 372 passed, 40/40 features VERIFIED.
- `skill_init` PROOF-40/41 now parse `.claude-plugin/plugin.json` directly (asserting `mcpServers.purlin` uses `python3` with `${CLAUDE_PLUGIN_ROOT}` args) and PROOF-42 verifies the legacy `.mcp.json` migration instructions, replacing the old greps for project-level `.mcp.json` creation.

## 0.9.3 — Dashboard visibility before tests exist

Quality-of-life release fixing the "empty dashboard" experience after `purlin:spec-from-code`: a freshly specced project now shows its full rule set and coverage plan in `purlin-report.html` before a single test has run.

### Added

- **Planned proofs in the dashboard.** The report data (`.purlin/report-data.js`) now includes the `PROOF-N` entries declared in each spec's `## Proof` section that have no executed result yet — status `"planned"`, tier parsed from the proof's `@tag` (default unit), empty test location (`report_data` RULE-8). The dashboard renders them greyed with a "not run" tag in the Proof column instead of a bare dash (`purlin_report` RULE-33), so the intended coverage plan is visible immediately after spec generation. Planned proofs are display-only: proved/total counts, vhash, rule status, and feature status are computed from executed proofs exactly as before (`report_data` RULE-22). Proof results are still written only when tests run (`purlin:unit-test` / `purlin:build` / `purlin:verify`).

### Changed

- **Category sections are expanded by default.** Previously every category started collapsed, so a project with many small categories looked like it had no specs at all. Categories now render expanded; collapsing one is remembered per browser via localStorage (`purlin_report` RULE-20, persistence unchanged per RULE-21).
- **`purlin:spec-from-code` no longer creates single-spec folders.** A new Phase 2 taxonomy step merges single-feature categories into the closest related category, or — when nothing fits — places the spec directly at `specs/<name>.md` with no folder (`skill_spec_from_code` RULE-29). Uncategorized specs display under "other" in the dashboard.
- **Docs and skill wording aligned with actual behavior.** PASSING criteria say "all rules" (matching `_determine_status`); verify receipt format documented as `features=N/T`; installation/testing/lifecycle guides corrected (committed digest, real GitHub Actions example, shell plugin path); spec-from-code guide documents the post-generation build lifecycle; lifecycle PM diagram regenerated.

### Testing

- New proofs: planned-proof emission and dedup against executed results including required/global anchor rules (`report_data` PROOF-22), coverage isolation (PROOF-23), greyed "not run" rendering with no audit tag (`purlin_report` PROOF-33, Playwright), and the single-spec folder ban (`skill_spec_from_code` PROOF-41). Dashboard PROOF-19/20/21 updated for the expanded-by-default behavior. Independent audit of the changed proofs: 5 STRONG, 0 WEAK/HOLLOW.

## 0.9.2 — .NET test support (xUnit)

Incremental release adding .NET to the supported test ecosystems, backed by a refactor of the proof-plugin specs.

### Added

- **xUnit/.NET proof plugin.** `scripts/proof/xunit_purlin.cs` is a custom `dotnet test` logger (`ITestLoggerWithParameters`, FriendlyName `purlin`) that collects proof traits in-process — no `.trx` post-parsing — and emits feature-scoped proof JSON per the shared proof-plugin contract. Mark tests with a trait:

  ```csharp
  [Fact]
  [Trait("PurlinProof", "feature_name:PROOF-1:RULE-1:unit")]
  public void ValidLogin() { ... }
  ```

  Because the marker is a test trait rather than a parsed title string, NUnit `[Category]`/`[Property]` and MSTest `[TestProperty]` surface the same way — the logger covers C#, F#, and VB.NET test projects. Run with `dotnet test --logger purlin -- RunConfiguration.CollectSourceInformation=true`. Setup is manual for now (the .NET test platform only discovers loggers from assemblies named `*TestLogger.dll`) — see `references/formats/proofs_format.md` for wiring steps. Proven by an integration suite that drives a real `dotnet test --logger purlin` run; independent audit: 6/6 STRONG.

- **`purlin:init` presents every shipped framework.** The framework selection list now covers all shipped plugins — pytest, Jest, Vitest, C, PHP, SQL, Shell, and xUnit (plus "other") — instead of only the auto-detected subset (`skill_init` RULE-48). Frameworks that need manual wiring (xUnit) print their setup steps after the plugin file is copied.

### Changed

- **Proof-plugin specs split per framework.** The monolithic `proof_plugins` spec is gone, replaced by one spec per plugin (`proof_plugins_pytest`, `_jest`, `_vitest`, `_shell`, `_c`, `_php`, `_sql`, `_xunit`) plus a `proof_common` anchor that holds the shared contract: feature-scoped overwrite, tier file naming, marker→JSON field mapping. Proof markers were re-homed to their per-plugin specs.
- `references/supported_frameworks.md` is now Format-Version 5: adds an **Additional Plugins (manual setup)** section for shipped-but-not-auto-scaffolded plugins (currently xUnit).

### Testing

- New integration proofs drive the compiled xUnit logger through a real `dotnet test` run (`dev/test_multilang_proof_plugins.py::TestXUnitProofPlugin`).
- Strengthened existing proofs: C plugin proofs regenerated from a real `gcc` run, Vitest RULE-1 marker parse now asserted inline, pytest "call phase only" boundary proved, and three audit-pipeline proofs recorded from a full-suite run.

## 0.9.1 — Vitest reporter & JS/TS audit fixes

Bug-fix release addressing two reported issues in JavaScript/TypeScript proof handling.

### Fixed

- **Vitest reporter silently emitted zero proofs on Vitest 2.x+ (#1).** `scripts/proof/vitest_purlin.ts` collected proofs in `onTaskUpdate`, whose pack shape changed in Vitest 2 (`[id, result, meta]`, where `result` lacks `name`/`file`), so the marker regex never matched and tests passed with no `.proofs-*.json` written. The reporter now collects in `onFinished(files)` via a recursive file→suite→test walk — the hook whose shape is stable across Vitest 2.x–4.x — mapping `result.state` to pass/fail, skipping unrun tasks, and resolving `test_file` from the file task's `filepath`.
- **All Vitest projects now scaffold the native `vitest_purlin.ts`.** Vitest never calls Jest's `onTestResult`/`onRunComplete` hooks, so the previous "Vitest → `jest_purlin.js`" mapping was also silently broken. Vitest loads `.ts` reporters natively via Vite, so one reporter covers both JS and TS projects.
- **`check_js` audit regex misfired on common Vitest patterns (#2).** `scripts/audit/static_checks.py::check_js()` used a lazy `(.*?)\}\s*\)` body matcher that truncated at the first inner `}` (options objects, destructured params, type assertions) and a `[^"']*` title class that dropped titles containing apostrophes. Replaced with a stdlib brace-balancing tokenizer that tracks string/template/regex literals and comments.
- **Claude plugin manifest version lagged the release.** `.claude-plugin/plugin.json` — the version consumers install against via the plugin marketplace — was left at `0.9.0`. It now reads `0.9.1`, and a new guard (`purlin_version` RULE-5 / PROOF-5) asserts the manifest version stays in lockstep with the `VERSION` file, joining the existing `templates/config.json` check so this can't silently recur.

### Testing

- PROOF-29 was strengthened to actually drive the compiled reporter via a synthetic Vitest 2.x+ task tree (the old proof only ran `tsc` + `node` on hand-built JSON and never invoked the reporter). New regression proofs cover the exact issue #2 repro.
- Docs aligned: `references/supported_frameworks.md` (Format-Version 3), `references/formats/proofs_format.md`, and `docs/testing-workflow-guide.md` now describe the native Vitest reporter and tested version range.

## 0.9.0 — Rule-Proof Runtime

Complete redesign. Purlin v0.9.0 replaces the v1 system (35 skills, 5 agents, 8 hooks, 8 MCP tools) with a minimal rule-proof runtime.

### What Changed

**Specs replace features.** The `features/` directory and its companion files (`.impl.md`, scenarios, Given/When/Then) are gone. Specs live in `specs/<category>/<name>.md` using a 3-section format: `## What it does`, `## Rules`, `## Proof`. Rules are numbered (`RULE-N`), proofs map to rules (`PROOF-N (RULE-N)`).

**Proofs replace tests.json.** Test runners emit `*.proofs-*.json` files next to specs. Proof markers in tests: `@pytest.mark.proof("feature", "PROOF-1", "RULE-1")` for pytest, `[proof:feature:PROOF-1:RULE-1:tier]` in Jest test titles, `purlin_proof()` for shell.

**`sync_status` replaces `purlin_scan`.** One MCP tool reads specs and proof files, diffs them, reports coverage with `→` directives that tell the agent exactly what to do.

**Verification is new.** `purlin:verify` runs all tests, issues receipts for features with 100% rule coverage. `vhash = sha256(sorted RULE IDs + sorted proof IDs/statuses)`.

**12 skills** (down from 35). All optional — no skill invocation required to write any file.

**2 hard gates** (down from 8). Invariant write protection + proof coverage for receipts.

**2 MCP tools:** `sync_status`, `purlin_config`.

**2 hooks:** `PreToolUse` gate for invariants, `SessionStart` for cleanup.

**1 agent** (down from 5). No modes, no role-based permissions.

### Key Differences from v1

| v1 | v0.9.0 |
|----|--------|
| `features/<category>/<name>.md` | `specs/<category>/<name>.md` |
| Scenarios (Given/When/Then) | Rules (RULE-N) + Proofs (PROOF-N) |
| `tests/<feature>/tests.json` | `specs/<category>/<feature>.proofs-<tier>.json` |
| 3 modes (PM, Engineer, QA) | 1 agent, no modes |
| `purlin_scan` + `purlin_status` | `sync_status` |
| Role-based permissions | No permissions (skills are optional) |
| 35 skills | 12 skills |
| Write guard with file classifications | Gate hook for invariants only |

### New in v0.9.0

- **Invariants with external sources:** `> Source:` + `> Pinned:` metadata. Git-sourced and Figma-sourced. Auto-sync with `purlin:invariant sync`.
- **Manual proof stamps:** `@manual(email, date, commit_sha)` in spec's `## Proof` section. Staleness detection via `> Scope:` file tracking.
- **Verification receipts:** `*.receipt.json` files with `vhash` and commit SHA. `--audit` mode for CI.
- **Feature-scoped proof overwrite:** Each test run replaces only its feature's entries in the proof file, preserving others.

### Tier Rename (0.9.0)

- `default` → `unit` (isolated logic, controlled inputs)
- `slow` → `integration` (real dependencies — DB, APIs, filesystem)
- `e2e` and `manual` unchanged
- Rename your proof files: `*.proofs-default.json` → `*.proofs-unit.json`
- Update pytest markers: `@pytest.mark.slow` → `@pytest.mark.integration`
- Update jest markers: tier segment in `[proof:...]` tag
- Update shell env var: `PURLIN_PROOF_TIER=slow` → `PURLIN_PROOF_TIER=integration`

### MCP Server Spec Split (0.9.0)

- `specs/mcp/mcp_server.md` (34 rules) split into 4 focused specs:
  - `mcp_transport.md` (7 rules) — JSON-RPC transport
  - `sync_status.md` (15 rules) — rule coverage reporting
  - `drift.md` (11 rules) — structured change summary
  - `purlin_config.md` (1 rule) — config read/write
- Tool names: `sync_status`, `purlin_config`, `drift`

### Teammate Spawning Now Invisible (0.9.0)

- "team up" / "create a purlin team" removed as user-facing concept
- Teammates are automatically spawned by verify and audit
- Auditor, builder, reviewer still exist as agents — just no longer user-managed

### Migration

Keep your old `features/` directory — `purlin:spec-from-code` detects it and migrates your existing specs to the new 3-section format. Old scenarios and rules are used as primary input for generating new-format specs, so you don't lose the work you've already done. Remove only the non-spec artifacts (`rm -rf .purlin/ pl-* *.sh`), then run `purlin:init` followed by `purlin:spec-from-code`.
