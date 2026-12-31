# Purlin commands

The ten skills below. Six are the core loop; the rest support it. This page is the one home
of the skill one-liners: the frontmatter `description` of `skills/<name>/SKILL.md` and the
README table carry the sentence in the Purpose column below, and nothing repeats it in its own
words.

Plain language reaches every command. The syntax here is canonical, never required: "run the
tests" reaches `purlin:test` and "sign it off" reaches `purlin:sign`. Every run, every audit and
`purlin:status` end on the summary and `Left to do`, whose first line is the next step and its
command (`references/evidence_and_signoff.md`, "What is left to do").

No Purlin command pushes. Every push is yours: a sign-off ends on a line starting `Push`, with
the `git push origin` command, and pushing is your act.

Which tests a run starts:

- `purlin:test` with no feature named runs each feature that is out of date or has no run on
  this system, as `skills/test/SKILL.md` lists; with features named, those. Either way it never
  starts the test of a slow proof, one tagged `@slow` or `@ai`. It prints
  `Left out <n> slow proofs`, naming each, and reuses the result a slow proof already has while
  that result still counts.
- `purlin:test --all` covers every feature: it starts every test, slow ones included, of each
  feature that changed, does not pass or is run by another command now, and of every anchor, and
  reuses every other feature's results. Where an anchor's rule holds an audit entry, the spot tests then read it
  again, with no model asked.
- `purlin:test --clean` starts every test of every feature, slow ones included, and reuses no
  result. It reads an audited anchor's rules again as `--all` does.
- `--all` and `--clean` start the test of each AI proof they reach alone, after the suites, once
  per model run on each model the proof's tag names, and print
  `Running <feature> <PROOF-N> on <model>, <i> of <n>` as each starts. This takes minutes and
  reaches a real model. `--all` keeps a model's complete result, pass or fail, on the spec,
  code and tests as they stand, and starts the rest; `--clean` starts them all. It prints a
  failure it keeps: `Kept <feature> <PROOF-N>, failed <p> of <n> on <model>: the spec, code
  and tests are the same. purlin:test --clean starts it again.` An agent runs `--clean` past such a
  failure only where the person asks for another try. The result a later one replaces stays in
  the evidence as an earlier result. A
  model that gives no answer is named once,
  `<model>: model not reached. <why>. Run purlin:test --all.`, its proof reads `not run` on
  that model, never `failed`, and no other test is started on that model in that run.
  `references/formats/evidence_format.md`, "The models of an AI proof", says what is recorded.
- A test that also carries the comment of a proof that is not slow is started all the same. So
  is a slow test a suite's command cannot leave out, which the run names;
  `references/supported_frameworks.md` says how each test tool leaves a test out.
- `purlin:audit` runs the tests as `purlin:test` does. `purlin:audit <feature> RULE-N --settle`
  also starts the tests of the slow proofs of the rules it names, an AI proof's on each model
  included, and leaves every other slow test out.

The hand-off is `purlin:test --all --commit`, and the project's own run for the proofs tagged
for another system (`references/evidence_and_signoff.md`, "A run on another system"). That run
is `scripts/run/purlin_run.py --ci --commit`, which a pipeline runs and nobody types. Where
the build already ran the marked tests, `scripts/run/purlin_run.py --ci --from-report <path>
--commit` records the reports it wrote instead, starting no test.

## What a run would start

`purlin:test --list` prints the features the same command would run without `--list`, and starts
nothing. This section is the one home of its output.

```
login: code changed since 3c9d2e1. PROOF-1, PROOF-2 in tests/test_login.py.
stock: no run on macOS yet. PROOF-1 in tests/test_stock.py; PROOF-3 @env(windows) in tests/test_sync.py.
Left out 1 slow proof: stock PROOF-2. purlin:test --all runs it when it is due.
Listed 2 of 9 features: 4 proofs in 3 test files. Nothing was run. Run purlin:test to run them.
```

The reason is the one the run gives, `named` for a feature you named. The last line's command names every feature with `--against`, one
command for each project. More than 10 proofs of the
same files are the first 10 `and <n> more`. A feature of a project below is
`<project>:<feature>`, and every path is from the git top folder.

**`--against [<ref>]`** answers from the branch's own changes and reads no result: a feature is
listed where its spec file, a file under its `> Scope:` or a test file carrying one of its
markers differs between the merge base of `HEAD` and `<ref>` and the working tree, uncommitted
and untracked files included. A test file is read as the merge base holds it too, so one the
branch deleted or renamed lists the feature it tested, with `a test file was removed since
<sha7>`. Where `.purlin/config.json` changed, a feature another command now tests is listed with
`test command changed since <sha7>`. An anchor covers the whole project, so any changed file lists
it, Purlin's own records, `.purlin/config.json` and `.claude/rules/purlin.md` apart. An edit to a spec's description lists
its feature. Slow and AI proofs are listed with their tags. With no `<ref>` it compares with the
branch this checkout's work joins, and exits 1 where there is none.

It reads names, not what a test calls. A `conftest.py`, a fixture or a helper that no `> Scope:`
names is not seen, so a feature it breaks is not listed. Name such a file in the scope, or run
`purlin:test --clean`, which reuses no result.

**`--json`** prints one object, for a runner that starts the tests itself:

```json
{
  "against": {"ref": "origin/main", "merge_base": "3c9d2e1f0b..."},
  "features": [
    {
      "project": "shop",
      "name": "stock",
      "reason": "code changed since 3c9d2e1",
      "proofs": [
        {"id": "PROOF-1", "tags": [],
         "tests": [{"file": "tests/test_stock.py", "name": "TestStock::test_a_sale_takes_one"}]}
      ],
      "left_out": [
        {"id": "PROOF-2", "tags": ["slow"],
         "tests": [{"file": "tests/test_stock.py", "name": "TestStock::test_a_year_of_sales"}]}
      ]
    }
  ],
  "files": ["tests/test_stock.py"]
}
```

| Field | What it holds |
|-------|---------------|
| `against` | `null` without `--against`; else `ref` and the whole `merge_base` sha |
| `features[].project`, `name`, `reason` | The project's name as its status opens on it, the feature, and the reason of its line |
| `features[].proofs` | Each proof whose test the run would start, with every test tied to it. `id` is a `RULE-<n>` where a comment names a rule with no proof |
| `features[].left_out` | Each proof whose test the run would leave out, a slow one without `--all`, in the same shape. With `--against`, empty |
| `proofs[].tags` | `slow`, `ai` and `env(<os>)`, those it carries |
| `proofs[].tests[].name` | The test's name as the evidence gives it |
| `files` | The test files of every listed `proofs`, sorted, each once |

Any other line goes to stderr. A listing that exits 1 prints no object.

## The tools and their scripts

Purlin's server gives a session three tools, and a session lists each under its full name. The
status and drift have a script each, which prints what the tool answers. This section is the one
home of the two names and the two scripts.

| Tool | As a session lists it | The script |
|------|-----------------------|------------|
| `sync_status` | `mcp__plugin_purlin_purlin__sync_status` | `scripts/run/purlin_status.py [--project-root DIR] [--project NAME-or-path] [--spec NAME \| --rules NAME \| --covering PATH-or-NAME [...] \| --projects \| --links [--all-projects]] [--against [REF]]` |
| `drift` | `mcp__plugin_purlin_purlin__drift` | `scripts/run/purlin_drift.py [--project-root DIR] [--project NAME-or-path] [--since N-or-date] [--json]` |
| `purlin_config` | `mcp__plugin_purlin_purlin__purlin_config` | none |

`purlin_config` reads `.purlin/config.json` and writes its `name`, `tests`, `runs` or `base` setting.

Where the session lists a tool as a deferred tool, load it with ToolSearch first. Where the
session does not have it, run the script, as "Path resolution" below says, with
`--project-root .` from the project folder. The dashboard page, `purlin-report.html`, is never
read as the status: it holds what the last command saw.

Every Purlin tool call names `project_root`, the project folder: the nearest folder at or above
the files you work on that holds `.purlin/config.json`. In a repository of several projects it
need not be the git top folder (`references/projects.md`). A call that names none is refused:
`sync_status needs project_root: pass the project folder, the nearest folder at or above the files you work on that holds .purlin/config.json.`
A folder that is not set up, and Purlin's own folder, are refused by the tools and by both
scripts, each in one line:

```
No Purlin project root at /work/empty: .purlin/config.json is not there. Run purlin:init.
/home/user/purlin is Purlin's own folder, not your project. Pass the project folder, the nearest folder at or above the files you work on that holds .purlin/config.json.
```

`purlin_status.py` prints the status and exits 0, or the refusal and exits 1; a wrong command
line exits 2. With `--spec <name>` it prints each mistake Purlin sees in that spec, then an empty
line, and exits 1, or exits 0 where it sees none; either way it then prints that spec's view: its
path and rule count, one line per rule with its sentence and its two cells, the reasons of a cell that names work
to do, and its proof lines. A name no spec has prints only:

```
login: no spec of this checkout has that name. Run purlin:status to see its specs.
```

With no `--spec`, the lines under the table are its rules, each its spec, number, sentence and
whether its tests pass:

```
cart RULE-1: A discount never takes a total below zero  passed
```

A project of over 40 rules prints `Each rule on one line: purlin:status <name>` in their place. In
both, a line over 120 characters is cut and ends ` ...`; `--rules <name>` prints a spec's whole.

`--covering <path> [...]` prints the rules that already cover some files, and nothing else:

```
cart RULE-1: A discount never takes a total below zero
security RULE-2: No log line holds a card number
2 rules cover src/cart.py: 1 from 1 spec and 1 from 1 anchor.
```

A spec covers a path its `> Scope:` names, itself, by a folder or by a pattern, and the file need
not exist yet; the anchors that apply are listed after. A spec's name stands for that spec. A path
is read from the project folder. With nothing to list it prints `No rule covers src/cart.py.`

`purlin_drift.py` prints the view's lines, one per line, and exits 0. `--json` prints the tool's
answer. A `--since` drift refuses prints the reason and exits 2.

## The helper

`scripts/ai/purlin_ai.py` is the program the test of an AI proof starts. The test reads its
full path from the variable `PURLIN_AI` and starts it with the project's own Python. This
section is the one home of its command line.

```
purlin_ai.py run --skill <folder> | --plugin <folder> | --instructions <file>...
                 [--project <sample folder>] --input <file> | --say "<text>"
purlin_ai.py record --from <folder> [--model <name>]
purlin_ai.py grade --feature <name> --proof PROOF-N
purlin_ai.py check-grader --feature <name> --proof PROOF-N
```

| Command | Purpose | Writes | Prints |
|---------|---------|--------|--------|
| `run` | Ask the model for one output. `--skill` or `--plugin` starts a real Claude Code session with that one skill or plugin loaded, in a copy of `--project`. `--instructions` sends those files as the system prompt of one call with no tools, which is how a prompt or a Claude project's instructions are tested. The message is `--input <file>` or `--say "<text>"` | The output folder: `reply.md`, the last thing the AI said; `transcript.jsonl`, what the session did; `files/`, each file the session wrote or changed in the copy; `input/`, what the AI was given; and `purlin.json`, the helper's own record | The folder's path, alone |
| `record` | Hand over an output the test made its own way, with its own key or another tool. The test reads `PURLIN_AI_MODEL` to know which model to ask | The same folder, copied from `--from <folder>`, `input/` included where it holds one, where only `reply.md` is required, and recorded as made by the project's own test on the model `--model` names, or `PURLIN_AI_MODEL` | The folder's path, alone |
| `grade` | Have the grader the proof's `@graded(...)` names judge the output of this test against the proof's own sentence, read from the spec. The grader is shown the sentence, then what the AI was given, the files under `input/`, then what it produced, `reply.md` and the files under `files/`, and nothing else. It judges by the sentence alone: the input is there to check the output against | The grade, in the folder's `purlin.json` | `accept: <one reason>` or `reject: <one reason>` |
| `check-grader` | Ask the proof's grader about outputs a person judged, one folder each, holding `reply.md` and where needed `files/` and `input/`, under `.purlin/grader-check/<feature>/<PROOF-N>/pass/` and `fail/`. At least one under each. A person starts it, no test does, and it reaches a real model once per folder | The check, as `graders.<PROOF-N>` in the feature's file under `.purlin/evidence/local/`, which `purlin:test --all --commit` commits | A line per output the grader read otherwise, then `grader agreed with a person on 18 of 20 outputs: 9 of 10 passes, 9 of 10 fails.` |

`run` and `grade` also record what ran, where the program says it: the model the provider
reported, the version of `claude`, the tokens and the seconds.

One test makes one output: a second `run` or `record` in the same test is refused. Every other
line the helper prints goes to standard error and opens `purlin_ai.py: `.

`input/` keeps what the AI was given beside what it produced, so a reader of the evidence
sees what was graded:

| Under `input/` | What it holds |
|---|---|
| `message.md` | The message, as it was sent |
| `instructions/` | Each `--instructions` file, under its own file name. A second file of one name is kept as `<name>-2<extension>`, a third as `<name>-3<extension>` |
| `project/` | Each file of `--project` as it was before the session started, at its path in the sample. Not there where no `--project` is given |

The skill or the plugin itself is not kept. A model run the model did not answer keeps no `input/`.

A run sets the variables: `references/formats/marker_format.md`, "The test of an AI proof",
gives `PURLIN_AI`, `PURLIN_AI_MODEL` and `PURLIN_AI_OUT`. The audit also sets
`PURLIN_AI_REPLAY`, a folder holding a kept output: `run` and `record` then ask no model and
print that folder, and `grade` grades it. A test reads `PURLIN_AI`, and `PURLIN_AI_MODEL` where
it makes the output its own way, and no other.

Started by hand, with no `PURLIN_AI_OUT`, the helper writes to `.purlin/runtime/ai/by-hand/`,
emptied first. With no `PURLIN_AI_MODEL`, `run` exits 2 and says to set it.

Its limits:

- A session started with `--skill` or `--plugin` runs with its permission checks off, for 1800
  seconds at most, with none of the person's settings or connectors. It can write outside its
  copy of the sample, and with `--plugin` that includes the project's own plugin folder.
- `files/` holds what changed in the copy alone. A file the session deleted, or wrote anywhere
  else, leaves no trace there.
- `--instructions` gets 300 seconds. On Windows a long system prompt rides on the command line,
  which holds about 32,000 characters.
- The grader is always shown the message and the reply. Of the other files it is shown 50 at
  most, the files under `files/` first and then the rest of `input/`, and the others by name
  alone. Each text is cut to 20,000 characters.
- `input/project/` leaves out `.git/` at the top of the sample and every symbolic link.
- A claude.ai project cannot be driven from outside. Its instructions are tested with
  `--instructions`; what claude.ai itself adds to them is not.

## Stops

A line marked **Stop and ask** in a skill is a question for the person: the agent prints it,
ends its turn and acts only on the person's answer. It never answers it itself. This section is
the one home of the mark.

The scripts ask these questions themselves. Each script does nothing by default: it asks on its
input, takes the end of input as no, and goes on only with a typed answer or the flag.

| The question | The script | What goes on |
|--------------|------------|--------------|
| `Commit the files setup wrote? [y/N]` | `scripts/init/scaffold.py` | `--yes` |
| `Apply <id>, which will <what it does>? [y/N]`, once per migration but `agent-rules` | `scripts/init/update.py` | `--yes`, or `--apply <id>[,<id>...]` for those named |
| `Restore <file>? [y/N]`, once per missing file but `.claude/rules/purlin.md` | `scripts/init/update.py` | `--yes` |
| `Remove <file>? [y/N]`, once per workflow file that names a proof file | `scripts/init/update.py` | a typed yes alone; under `--yes` and `--apply` the file is kept and named |
| `Do it? [y/N]`, before renumbering one spec, or every spec with `--all`; `--against <ref>` moves this branch's numbers `<ref>` also took, or with no ref named the branch this checkout's work joins, and `<spec> --next` prints the next free numbers over every branch and asks nothing, 1 rule and 1 proof or as many as `--rules <n>` and `--proofs <m>` say. `--next`, and `--against` with no ref, fetch first, for 10 seconds at most and at most every 5 minutes | `scripts/spec/renumber.py` | `--yes` |
| `Sign the evidence package for <version> as <email>? [y/N]` | `scripts/review/sign.py` | a typed yes alone |
| `Sign the evidence package for <version> as <email>? Type that address to sign:` | `scripts/review/sign.py --answers <file>` | the signer's address, typed by the person, as `sign` in the answers file |
| `Sign <name> (<path>) first? yes / no`, once per project below that must sign first, deepest first | `scripts/review/sign.py` | a typed yes alone; under `--answers`, that project's answers under `projects`, by its name |

## Core

| Command | Purpose | Who runs it, and when |
|---------|---------|------------------------|
| `purlin:spec <name> [--project <name\|path>]` | Record what the software must never break. Use it when a person says what the software must do, must not do or should now do differently, before writing the code, and for any change to a file under specs/, instead of editing the file by hand. It adds, changes or removes rules and makes them agree with the ones already there | A developer's agent, or product or QA in Claude Code, at intake and whenever a rule turns out to be wrong. It resolves a conflict in the spec where both sides only added lines |
| `purlin:build [name] [--project <name\|path>]` | Write the code and the marked tests for a spec's rules, fix a failing rule, strengthen a weak test, and commit the changeset | A developer, on every change. With no name it reads the status and names the specs with rules that have no passing test. It repairs a marker comment that is nearly right and corrects a test whose proof was reworded. The project's own tests run while it works, and it ends on one `purlin:test --commit` |
| `purlin:test [feature ...] [--all \| --clean] [--commit] [--arm-timeout <seconds>] [--project <name\|path> \| --all-projects]`, `purlin:test --from-report <path> [...] [--machine <name>] [--system <os>] [--on-commit <commit>] [--commit]`, `purlin:test --list [feature ... \| --all \| --against [<ref>]] [--json]` | Run the project's marked tests and record the results as evidence; with --all --commit, the hand-off before a sign-off | A developer's agent, once when a piece of work is finished. Seconds; tests only, and never a slow proof's without `--all`. The first run in a project with no test command writes the one of the test tool it finds and goes on; where it finds several, it prints them and stops. It writes the evidence, commits it with `--commit`, and never pushes. `purlin:test --all --commit` is the hand-off to a sign-off. With `--from-report` it starts no test: it records the reports the project's own build already wrote, here or on the machine and commit named. With `--list` it prints what a run would start, starting nothing ("What a run would start") |
| `purlin:audit [feature ...] [--all] [--commit] [--arm-timeout <seconds>] [--project <name\|path> \| --all-projects]`, `purlin:audit <feature> RULE-N --settle [--sound PROOF-N]` | Check how much the tests are worth: heuristic spot tests and one planted bug per proof, written into the evidence | A developer, by hand, any time. It writes the evidence, commits it with `--commit`, and never pushes. Nothing waits on it. `purlin:build` runs it with `--settle` on a weak rule, and with `--sound` for a proof whose test it read and left as it was, as `references/review_criteria.md`, "Settling a finding", says |
| `purlin:sign [--version <version>] [--project <name\|path>]` | Sign off a version: build the evidence package from the committed evidence, walk its hand checks with a person, and sign it in a signed commit; also check a package against its fingerprint | Anyone with a key to sign with, in any project, at any time, after the hand-off; the sign-off names them, and several people may sign. The first sign-off of a version writes `signed/<version>`, or `signed/<name>/<version>` in a child project |
| `purlin:drift [--project <name\|path>]` | Report what a pull, a merge, a rebase or a checkout changed in the rules, the proofs and the tests, and name a number two branches both took | Everyone, after a pull, a merge, a rebase, a checkout, a clone or a reset |

## Supporting

| Command | Purpose | Who runs it, and when |
|---------|---------|------------------------|
| `purlin:init [--project <path\|name>]` | Set a project up for Purlin, bring a project Purlin 0.9.5 set up to this version, or restore a file setup writes | A developer, once. One question: whether to commit what it wrote |
| `purlin:anchor <cmd> [--project <name\|path>]` | Write rules that hold across the whole project as an anchor, pull an anchor from another repository, and keep its pin current | A developer, or product in Claude Code |
| `purlin:status [name] [--open] [--against [ref]] [--project <name\|path>]`, `purlin:status --covering <path\|name> [...]`, `purlin:status --links [--all-projects] [--against [ref]]` | Show where the project stands: whether the tests are met, whether it is signed, each rule's two cells, and what is left to do | Anyone with a checkout, any time; with a name, to see one spec's rules; with `--open`, to see the dashboard. After merging work from a worktree, in the main checkout. `--links` is for a push hook or a pull request check |
| `purlin:spec-from-code [dir] [--project <name\|path>]` | Write the specs for a codebase that has none, from the code and the tests it already has | A developer, once, on a codebase that has no specs. Optional |

## Syntax

```
  Specifying
  purlin:spec <name>              Write or edit a feature spec
  purlin:spec <name> --project <name|path>  The same, in the project below of that name or path
  purlin:spec <name>:<spec>       The same, for that spec of the project of that name; build, status, test and audit take this form too
  purlin:spec-from-code [dir]     Write the specs an existing codebase implies
  purlin:spec-from-code --project <name|path>  The same, in the project below of that name or path

  Building
  purlin:build [name]             Write a spec's code and its marked tests
  purlin:build [name] --project <name|path>  The same, in the project below of that name or path
  purlin:test                     Run the features the change touched, write the evidence
  purlin:test <feature> [...]     The same, for the features named
  purlin:test --all               The same, for every feature: what changed runs, the rest's results are reused
  purlin:test --clean             Run every test of every feature
  purlin:test --commit            The same, then commit the work and the evidence
  purlin:test --all --commit      The hand-off: every feature, and the results committed
  purlin:test --arm-timeout <seconds>  Give each suite longer
  purlin:test --project <name|path>  The same, in the project below of that name or path
  purlin:test --all-projects      The same, in each project below, deepest first, then here (references/projects.md)
    purlin:test --from-report <path> [...]  Record the reports a build already wrote, starting no test; it goes with no feature, --all, --clean or purlin:audit
    purlin:test --from-report <path> --machine <name> --system <os> --on-commit <commit>  The same, from another machine that ran that commit; with no --machine it is recorded as run on this one
  purlin:test --from-report <path> --all-projects  The same, each project below recording its own tests' cases
  purlin:test --list              What the same run would start, starting nothing; takes a feature, --all, --project and --all-projects
  purlin:test --list --against [<ref>]  The features the branch's changed files reach, read from no result
  purlin:test --list --json       Either listing as one JSON object

  Proving
  purlin:audit [feature ...]      Tests, spot tests and one planted bug per proof, into the evidence
  purlin:audit --all              The same, reading every passing rule again
  purlin:audit --commit           The same, then commit the work and the evidence
  purlin:audit --arm-timeout <seconds>  Give each suite, and each planted bug's test run, longer
  purlin:audit <feature> RULE-N --settle  Run the spot tests over the rule's tests again, plant each bug that survived again, and run its proof's test
  purlin:audit <feature> RULE-N --settle --sound PROOF-N  The same, where that proof's test was judged sound and left as it was
  purlin:audit --project <name|path>  The same, in the project below of that name or path
  purlin:audit --all-projects     The same, in each project below, deepest first, then here

  Signing
  purlin:sign                     Build the evidence package, walk its hand checks, then sign it
  purlin:sign --version <version>  The same, for the version named
  purlin:sign --show              The overview and every stop, asking nothing
  purlin:sign --answers <file>    The walk, with the answers a file gives
  purlin:sign --check <file>      Check a package file against its fingerprint
  purlin:sign --check <folder>    The same, for every package of the projects at and below it
  purlin:sign --project <name|path>  The same, in the project below of that name or path

  Reporting
  purlin:status                   The two facts, each rule on one line, the summary and Left to do
  purlin:status <name>            One spec: each rule on one line with its cells, and its proofs
  purlin:status --open            The status, then the dashboard opened in a browser
  purlin:status --project <name|path>  The status of a project below this one, by its name or path
  purlin:status --projects        The status with every row of the project table
  purlin:status --rules <name>    One spec's rule lines alone, an inherited anchor's included
  purlin:status --covering <path|name> [...]  Each rule that covers those files, or that spec, one line each
  purlin:status --links           The links between specs and tests alone, for a hook or a check
  purlin:status --links --all-projects  The same, for this project and each below
  purlin:status --links --against [ref]  The same, failing only on what this branch added since its merge base with <ref>, or, with none given, with the branch its work joins; takes --all-projects too
  purlin:status --against [ref]   The status, naming each number this branch added that <ref>, or the branch its work joins, also took
  purlin:drift                    What changed since your last pull
  purlin:drift --since <N|date>   A window other than since your last pull
  purlin:drift --project <name|path>  The drift of a project below this one, by its name or path

  Project
  purlin:init                     Set the project up
  purlin:init --project <path|name>  Set up that folder of this checkout from here, creating it where it is missing, one per run
  purlin:init --update            Bring a 0.9.5 project up to the installed plugin, or restore a file setup writes, the plugin's version in .purlin/config.json included
  purlin:init --update --project <name|path>  The same, in the project below of that name or path
  purlin:init --update --all-projects  The same, in each project below, deepest first, then here
  purlin:init --split <folder> [--apply] [--include <spec>] [--move-tests <glob>] [--name <name>]   Make a folder a project of its own; a dry run without --apply
  purlin:anchor create <name>     A local anchor
  purlin:anchor add <url> --path <file> [--name <name>] [--json]   Pin an anchor from another repository
  purlin:anchor sync [name|--all] [--check] [--json]   Advance a pin; with --check, report only
  purlin:anchor <cmd> --project <name|path>  The same, in the project below of that name or path
```

`--json` prints the anchor script's answer as JSON. Every command takes `--project <name|path>`;
`references/projects.md`, "The project a command acts on", says what it means for a skill the
agent runs.

## What each command writes

| Command | Writes |
|---------|--------|
| `purlin:spec`, `purlin:spec-from-code` | `specs/<category>/<name>.md`. Before a commit holding a spec, `purlin:spec` and `purlin:build` run `scripts/spec/renumber.py --all --against --yes`, and `purlin:test --commit` and `purlin:audit --commit` do the same before they start a test, which moves each number this branch added that the branch it joins also took, in the spec and in this branch's test comments that name it, committed or not, and commits nothing. `scripts/spec/renumber.py` keeps the numbers `--next` gave, and those a line moved to, in `purlin/numbers.json`, and when it last fetched in `purlin/fetches.json`, in the clone's git folder, which is not committed |
| `purlin:build` | Code, test files with a marker comment above each test, the repairs to marker comments it asked about, and the commit carrying the changeset |
| `purlin:test` | Each suite's report under `.purlin/runtime/reports/`, which is not committed, with `--all` or `--clean` the output of each model run under `.purlin/runtime/ai/<feature>/<PROOF-N>/<model>/<n>/`, which is not committed either, and this system's section of `.purlin/evidence/local/<feature>.json`. `--commit` makes two commits: the specs of the features run, the test files carrying their markers and `.purlin/config.json` as `purlin: specs, tests and settings for <feature>, ...`, then the evidence as `purlin: evidence at <sha7>`; it never pushes. On the first run it writes the `tests` entry of the one test tool it finds, or of each with `--write-tests`. With `--from-report` it writes the same section from the reports given, each listed under `reports` with its sha256, keeps each report's bytes under `.purlin/runtime/kept/`, and never changes a report file; `--commit` then commits the evidence alone, as `purlin: evidence at <sha7>`. `scripts/run/purlin_run.py --ci --from-report` writes `.purlin/evidence/ci/<feature>.json` the same way. `--list` writes nothing |
| `purlin:audit` | The same section, plus what the audit found under `audit`, in `.purlin/evidence/local/<feature>.json`, which `--commit` commits in the same two commits; it never pushes. A planted bug is made in a copy of the project and nowhere else |
| `purlin:sign` | Once the signer answers yes, or types their address where the agent asks, one signed commit `sign(<version>): <signer email>`. The first sign-off of a version carries `.purlin/evidence/package/<version>.json`, `.purlin/evidence/package/<version>.signoffs/<signer-slug>.json` and, under `.purlin/evidence/package/<version>.outputs/`, each test report and each output of a model run the package lists that the machine keeps, and writes the signed tag `signed/<version>` on that commit, `signed/<name>/<version>` and the subject prefix `<name>: ` in a child project, which a person pushes; a later sign-off adds its own file alone. `--show` and `--check` write nothing. The skill writes the answers it collects to `.purlin/runtime/signoff-answers.json`, which is not committed. On any refusal it writes nothing |
| `purlin:init` | `.purlin/`, `specs/`, `.purlin/config.json` holding `version` and `tests`, the entry of each test tool it is named or of the one it finds, a block in `.gitignore`, `.purlin/evidence/` with its README, `purlin-report.html` at the project root, and `.claude/rules/purlin.md`, a few lines telling an agent the project has rules (`references/projects.md`, "The words an agent reads"). It commits the files it wrote in one commit, `chore(init): set up Purlin`, once you agree or with `--yes`. `--update` commits what it applied as `chore(update): migrate to <VERSION> (<ids>)`. `--split <folder> --apply` writes the new project's setup files in the folder, moves the specs and tests `references/projects.md` says, and commits them as `chore(init): split <folder> into project <name>` |
| `purlin:anchor` | `specs/_anchors/<name>.md`, creating `specs/_anchors/` with the first anchor |
| `purlin:status` | `purlin-report.html`, the dashboard page, with the data it shows written into it, where git ignores the page or it is already there; git ignores it. It removes the `.purlin/report-data.js` an earlier version wrote. `purlin:test`, `purlin:audit` and `purlin:sign` write the same page when they finish. `--links` writes nothing: it reads no evidence, takes no fingerprint and walks no history |
| `purlin:drift` | Nothing. It reads only this checkout and never fetches |

## Exit codes

| Command | 0 | 1 | 2 |
|---------|---|---|---|
| `scripts/run/purlin_run.py --test`, `--audit` | everything asked happened | a tied test failed or did not run; evidence is missing; a marker names a feature, a proof or a rule no spec has, or a rule that has proofs; a spec under `specs/` writes a number twice or holds a line left from a merge conflict, after every test ran; no settings file; the settings file cannot be read; a project set up by 0.9.5 and not upgraded; a plugin older than the project; no spec; no test command; `--settle` names a rule its spec does not have, or `--sound` is refused; for `--audit`, a file of the project changed while the audit ran. A weak or unaudited rule never exits 1, and neither does a marker naming a proof that was reworded | a bad command line, or a feature named that no spec has |
| `scripts/run/purlin_run.py --ci` | the tests tied to the proofs tagged for this machine's system passed | one of those failed or could not run, or the plugin is older than the project, and nothing else | a bad command line |
| `scripts/run/purlin_run.py --test`, `--ci`, with `--from-report` | every report was read and recorded, and no recorded test failed | a path given is no report, or a file of a folder given cannot be parsed; a report of other code than the checkout holds, or one older than a failure of a test it passes; a path given from which no case ties to a marked test; `--on-commit` names no commit, `--system` another system with no `--machine`, or `--machine` another machine with no `--on-commit`; a recorded test failed; no settings file, or a settings file that cannot be read; a plugin older than a project read; no spec or no test command in any project read | a bad command line, such as `--from-report` beside `--audit`, `--clean`, `--all`, `--settle` or `--feature`: `--from-report records reports; it cannot run with <flag>` |
| `scripts/run/purlin_run.py --list` | whether or not anything is listed | with `--against`, a ref this clone lacks, no merge base, or, given bare, no branch to compare with; where `purlin:test` would stop before any test: the settings file, or, without `--against`, no spec or no test command | a bad command line, such as `--list` beside `--commit` or `--against` beside `--all`, or a feature named that no spec has |
| `scripts/run/purlin_status.py --links` | no problem | a problem; the settings file cannot be read; a project set up by 0.9.5 and not upgraded; with `--against`, a ref this clone lacks, or no merge base. A proof with no test yet never exits 1, and neither does a bare `--against` with no branch to compare with, which checks the links alone | a bad command line |
| `scripts/review/sign.py` | signed, shown, checked and matching, stopped, or answered no | a refusal, one line beginning `No sign-off:` or `No version:`, each of which `skills/sign/SKILL.md` gives in the order it is checked; a plugin older than the project or one below it; no key; a hand check answered `fail` or `not done`; the package was not written; the commit was not made; git could not write the tag; `--check` did not match | a bad command line |
| `scripts/review/ai_audit.py` | a rule was printed | the rule is not in the project; the settings file cannot be read | a bad command line |
| `scripts/ai/purlin_ai.py` | `run`, `record`: the folder was printed; `grade`: the grader accepted; `check-grader`: every output was graded | `run`, `record`: the folder already holds an output; `grade`: the grader rejected | the model gave no answer, or a bad command line. `purlin.json` tells the two apart, never the code: it holds `reached` false, or a `grade` whose `accepted` is null, where the model gave no answer, and a bad command line writes nothing |
| `scripts/init/scaffold.py` | set up; with `--split`, planned or split | the settings file cannot be read; with `--split`, the split was refused | a bad command line, not a git repository, no such project root, or a `--project` naming no project, no folder of the checkout and no folder setup may create |
| `scripts/init/update.py` | nothing pending, or applied | the settings file cannot be read | no project, a name after `--apply` that is no migration, or a `--test-command` not written `<tool>=<command>` |
| `scripts/mcp/purlin/markers.py --near-misses` | always | never | a bad command line |
| `scripts/anchor/upstream.py` | `add`: the anchor was written; `sync`: every pin is current, or was advanced | `sync --check` alone: a pin is behind | any error, such as a source that is refused or cannot be read, a name already taken or no `--path`; no project root; a bad command line |
| `scripts/spec/renumber.py` | planned or done, a dry run, nothing to do, `--next` printed, or `--against` with no ref named and no branch to compare with | the feature is no spec of this checkout; something is left for a person: a conflict left as it is, with no `--against`, a test comment not committed naming a moved number; or an answer that was not yes; with `--against`, a ref this clone lacks or no merge base | a bad command line |

A run that stops before running anything writes nothing and names the command that fixes it:

- `No .purlin/config.json here, so nothing ran. Run purlin:init to write it.`
- `.purlin/config.json cannot be read: <cause>. Fix the file by hand; nothing ran and nothing was saved.`
- `This project was set up by an older Purlin and not upgraded, so nothing ran. Run purlin:init --update.`
- `This project was set up by Purlin <version>, newer than this plugin, <version>. Run claude plugin update purlin@purlin --scope project.`
  The status prints it first and answers under it, as `--list` does; every run that would write
  evidence, and `purlin:sign`, print it alone, ending `Nothing was recorded.` The project's version is `version` in its
  `.purlin/config.json`, which `purlin:init --update` of the newer plugin wrote.
- `No test command is set in .purlin/config.json, so nothing ran.`, where it recognises several
  test tools, and under `--ci` and `--list` where it recognises one: then for each tool
  `Suggested for <name>: <run>` followed by what that tool needs added where it needs something,
  then `Suggested tests setting: <the entries as one JSON array on one line>` and
  `Write the entries this project uses under tests in .purlin/config.json, or run purlin:test --write-tests to write them all.`
  With one tool a run writes its entry, prints
  `Test command for <name>: <run>. Change it under tests in .purlin/config.json.` and goes on.
- `No test command is set and no test tool Purlin knows was found, so nothing ran. Write the command that runs the tests under tests in .purlin/config.json, then run purlin:test.`

A run names each rule where it reports the problem:

- `<feature> <RULE-N>: rule to fix. <file>::<test> fails. Run purlin:build <feature>.`, or
  `<file>::<test> and <n> more fail.` where more than one of its tests fails.
- `<feature> <RULE-N>: rule to write a test for. <PROOF-N>[, <PROOF-M>...] has no test. Run purlin:build <feature>.`,
  where some of the rule's proofs have no test.
- `<feature> <RULE-N>: rule to write a test for. Run purlin:build <feature>.`, where the rule
  has no proof and no test.
- `<feature> <ID>: test comment to correct. <file>:<line> names it, and no spec has it. Run purlin:build.`
  This one fails the run; `references/formats/marker_format.md`, "What is reported", gives each
  line a marker gets.
- `<model>: model not reached. <why>. Run purlin:test --all.`, where a model an AI proof names,
  or its grader, gave no answer. It is no failure of the rule.

`scripts/review/ai_audit.py --rule` names a rule no spec has:
`<feature> <RULE-N> is not a rule any spec has. Run purlin:status <feature> to see its rules.`

`scripts/mcp/purlin/wording.py [--project-root <dir>] [--file <path> ...]` is what `purlin:build`
runs to list the test comments to correct. It prints one line per comment, then
`<n> test comments to correct.`, `1 test comment to correct.` or `No test comment to correct.`,
and exits 0. A commit message line, `references/commit_conventions.md`, "Tests read", clears one whose
test still shows the proof.

`scripts/mcp/purlin/markers.py --near-misses [--project-root <dir>]` is what `purlin:build` runs
to find a marker comment that is nearly right. It prints one JSON array;
`references/formats/marker_format.md`, "Comments that are nearly a marker", gives its fields and
what counts as a near miss. A test run does not look for them.

`scripts/mcp/purlin/projects.py --owner <path>` and `--tree [--project-root <dir>]` are what
`purlin:build` and `purlin:spec` run to apply the boundary between projects;
`references/projects.md`, "The boundary stops work", gives what each prints.

## Path resolution

Every `references/`, `templates/`, `scripts/` and `agents/` path a skill or an agent names is
relative to the plugin root, `${CLAUDE_PLUGIN_ROOT}`: `references/purlin_commands.md` means
`${CLAUDE_PLUGIN_ROOT}/references/purlin_commands.md`. The paths are written bare because the
reader is the agent, which resolves them once.

Every Purlin script a skill runs is started as
`sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/<path>" <args>`,
which finds Python 3 the way the plugin's server does, `py -3` on Windows included.

Everything else is relative to the project folder, the nearest folder at or above the files you
work on that holds `.purlin/config.json`: `specs/`, `.purlin/`, and the project's own source and
test files. A consumer project carries no `references/`, no `scripts/` and no
`templates/` of its own, so the two roots never collide over one path.

## Pending migrations

When the status carries the line `→ Run: purlin:init --update`, stop before doing the skill's
work, say so, and ask whether to run `purlin:init --update` now. A person who asked for the update
has answered: `skills/init/SKILL.md`, "Updating a project". A spec written against a
layout the installed plugin does not read is written against an answer it drops.

On a project 0.9.5 set up, `purlin:init --update` names one migration per line with its id, what
it does and the files it counted, ends with `→ Run: purlin:init --update`, and asks before
applying each one, unless `--yes` is given. On any other project it names each file setup writes that is missing, and
`.purlin/config.json` where its `version` is not this release's, and asks before restoring each
one, unless `--yes` is given. On either it writes `.claude/rules/purlin.md` without asking, once a migration is applied on
the first, and says so in one line. A file there that Purlin did not write, or that was edited
since, is moved to `.claude/rules/purlin-kept.md` first, and setup does the same. Restoring the
settings file writes this release's `version` and keeps `name`, `tests`, `runs` and `base`.
