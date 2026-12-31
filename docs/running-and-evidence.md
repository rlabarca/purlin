# Running the tests, and the evidence a run leaves

For the developer who runs Purlin, and for anyone who reads the evidence afterwards.

`purlin:test` runs your marked tests with your own test command, and writes what it saw as
evidence. Everything runs on your machine.

```mermaid
flowchart LR
    S["<b>Select</b><br>the features that changed"] --> R["<b>Run</b><br>your own test command"]
    R --> M["<b>Tie</b><br>each result to its marker"]
    M --> E["<b>Evidence</b><br>one file per feature"]
    E --> T(["<b>Status</b><br>what is left to do"])
```

## A run tests what your change touched

| Command | What it runs |
|---|---|
| `purlin:test` | The features your change touched. Slow tests and AI proofs are left out. |
| `purlin:test <feature>` | One feature, or several. |
| `purlin:test --all` | Every feature: it runs what changed, slow tests and AI proofs included, and reuses the results of the rest. |
| `purlin:test --clean` | Every test of every feature. |
| `purlin:test --list` | Nothing: it shows what a run would start. |
| `--commit`, on any run | Also commits the work and the evidence the run wrote. |

A test is run when it carries a marker, the comment `# purlin: cart PROOF-1` above it. A test
file with no marker is never run.

**See what a run would start, first.** `purlin:test --list` starts nothing and writes nothing:

```
login: code changed since 3c9d2e1. PROOF-1, PROOF-2 in tests/test_login.py.
Listed 1 of 2 features: 2 proofs in 1 test file. Nothing was run. Run purlin:test to run them.
```

It takes a feature or `--all`, as a run does. `purlin:test --list --against` lists what your
branch changed instead, whatever the results say, slow tests and AI proofs included. It exits 1
where it knows no branch to compare with.

The listing is not a guarantee. It reads file names, not what a test calls: see
[what Purlin does not see](#a-result-stops-counting-when-something-changes).

**Your test command is set for you.** `purlin:init` finds the test tools the project uses, or takes
the one you name. Where it could not, the first run finds them, says what it set, and runs:

```
Test command for pytest: python3 -m pytest {files} --junitxml={report}. Change it under tests in .purlin/config.json.
```

[supported_frameworks.md](../references/supported_frameworks.md) gives the entry for each tool.

**A run prints what it ran, what it wrote and where the project stands.** One feature with
three marked tests, run with `--all --commit`:

```
Running pytest: python3 -m pytest tests/test_cart.py --junitxml=.purlin/runtime/reports/pytest.xml

Markers: 3 tied to a test, 0 not tied.
Ran pytest on 1 feature.

Committed 373225b, the work these results describe:
  .purlin/config.json
  specs/shop/cart.md
  tests/test_cart.py

Evidence written to .purlin/evidence/local/cart.json.
Evidence committed.

Purlin status: shop, plugin 0.11.0
Tests: met
Sign-off: not signed

Spec  Rules  Proofs  Tests
───────────────────────────
cart  3      3       3 of 3
───────────────────────────

cart RULE-1: A discount never takes a total below zero             passed
cart RULE-2: The total is the sum of the lines, less the discount  passed
cart RULE-3: A customer uses a discount code once                  passed

3 rules. 3 pass their tests.
Every rule passes its tests on the committed evidence. Optional: sign this version with purlin:sign
```

## Every run ends on what is left to do

The status counts every rule under `specs/`, not only the features the run covered. `Left to
do` has one line per kind of work left, with its count and its command. Its first line is the
next step.

A failing test is a result, recorded as `fail`. The run prints the end of the suite's own
output and names the rule:

```
cart RULE-2: rule to fix. tests/test_cart.py::test_sum fails. Run purlin:build cart.
```

After the table, it ends on:

```
3 rules. 2 pass their tests.
Left to do:
  1 rule to fix: purlin:build
```

- **`Tests` reads `met` when nothing left to do blocks it.** A rule to strengthen and a rule
  to write a proof for do not block.
- **A missing result is never read as a pass.** Where a marked test was skipped, or a suite
  left no report, the run prints a line of the kind `evidence missing` and exits 1.
- **Tests that cannot be loaded end the suite's earlier results.** The run says
  `Its tests could not be loaded`, shows the tool's output, and reuses no result.
- **A suite cut short keeps what was recorded.** The tests that finished are recorded. The others
  keep their earlier result, `out of date` where the code changed since. The run says which limit
  stopped it: Purlin's, or one of the suite's own command.
- **A run that exits 1 says why in one line.**
  [purlin_commands.md](../references/purlin_commands.md#exit-codes) lists each exit code, and
  [evidence_and_signoff.md](../references/evidence_and_signoff.md#what-is-left-to-do) each
  line of `Left to do`.

## The evidence is one file per feature

```
.purlin/evidence/<source>/<feature>.json
```

| Part | What it is |
|---|---|
| `<source>` | `local` for a run on a person's machine, `ci` for your project's own run on another system |
| `<feature>` | the spec's name |

Both sources count. One file holds one section per operating system, so two machines never
overwrite each other. Once an audit has read the feature, the file also holds what the audit
found.

**What a result records.** Each section names the commit of the code it describes, the time,
who ran it and the machine. It holds each rule's word, and each proof's result with its test:
`pass`, `fail`, `missing`, `not run` or `nothing to check`.

It also keeps what the test tool reported for each test: its outcome, how long it took and,
where it did not pass, the whole failure text. The tool's report file stays on the machine
that ran it, so a sign-off can commit it.
[evidence_format.md](../references/formats/evidence_format.md) holds every field.

**A run writes the evidence, and `--commit` commits it.** It makes two commits under your own
git identity: first the specs, the marked tests and the settings the results describe, then
the evidence, as `purlin: evidence at <sha7>`. No Purlin command pushes.

**Someone else may commit while your tests run.** The results then name the commit your run started on,
not the new one, and the status counts them as reused:

```
Another commit came in while the tests ran. These results are recorded on f89eea1, the commit they started on, and count as reused on 23d4842.
```

The git history of `.purlin/evidence/` is the log of what was proven and when. A run deletes
the evidence of a feature no spec defines, and says so in one line and in the commit. When a merge conflicts in `.purlin/evidence/`, take
either side and run `purlin:test --commit`.

## A result stops counting when something changes

Each section carries a fingerprint over the spec, the code the spec covers and the tests. When
one of them changes, the rule reads `out of date` and names what changed, such as
`code changed since 373225b`. The next run clears it.

- A change to a spec, even to one rule's words, puts every rule of that spec out of date.
- A change to `.purlin/config.json` puts no result out of date. Where it changes the command that
  runs a feature's tests, such as `DB=postgres pytest` for `DB=sqlite pytest`,
  `purlin:test --all` runs that feature again, and a sign-off refuses the old result. A result
  recorded from a build's report holds no command, so this does not reach it.
- An anchor covers the whole project, so a change to any tracked file, or a new file of code, puts
  its rules out of date.

**What Purlin does not see.** These changes end no result: a change to a file no `> Scope:` names,
such as a helper two test files share; to a file git ignores; to a script your command calls, or to
a variable set outside the setting. Name the file in a scope, or run `purlin:test --clean`, which
runs every test.

## The full run covers every feature and reuses the results that still count

```
purlin:test --all --commit
```

This is the developer's hand-off before a sign-off. It runs:

- each feature whose spec, code or tests changed since its results were taken;
- each feature whose tests are now run by another command;
- each feature whose results are not all passes;
- each feature with a result from a report that holds no time of its own;
- every anchor.

Every other feature's results are reused. None of its tests run. Its results are recorded again
on this commit, each marked with the commit, the time, the machine and the person
of the run that took it. A result from another system, such as Windows, is reused the same
way while nothing its feature covers changed.

```
Ran pytest on 3 features and reused the results of 62. purlin:test --clean runs every test.
Reused the Windows results of 9 features.
```

The status counts what was reused, under `not met` too. `Tests: met` alone means that a test ran
for every result on this code, with nothing uncommitted then or now:

```
Tests: met, 27 results reused from earlier runs
```

`purlin:test --clean --commit` runs every test and reuses nothing. It is optional, except before a
release. After a change to a feature with a
proof tagged for another system, run the tests on that system again.

**A sign-off counts only results recorded on this version of the code, with nothing
uncommitted.** A reused result is one of them. Where a result does not count, `purlin:sign`
refuses and names what to run again. [sign-off.md](sign-off.md) is the sign-off, and
[evidence_and_signoff.md](../references/evidence_and_signoff.md#which-evidence-counts) the one
definition.

## An AI proof runs several times on each model

A proof tagged `@ai(...)` is about what an AI does with a prompt or a skill. It is a slow
proof: `purlin:test --all` starts its test, and a plain `purlin:test` leaves it out. The run
starts the test alone, 3 times on each model the tag names:

```
Running triage_prompt PROOF-4 on claude-opus-5-5, 1 of 3
```

- **Every model run must pass.** The proof passes on a model when all its model runs passed,
  and it passes when it passes on every model it names.
- **There is one result per model.** A rule that passed on one model and has no result on
  another reads `not run`. `Left to do` names the model:
  `1 rule to test on claude-sonnet-5-5: purlin:test --all`
- **A model that cannot be reached is `not run`, never failed.** The run says
  `claude-sonnet-5-5: model not reached. The login expired. Run purlin:test --all.`
- **The `runs` setting says how many.** `.purlin/config.json` holds `version`, `tests`, `runs` and
  `base`, the branch your work joins. A proof's own `runs=<n>`, in its tag, wins. Where neither says, it is 3.
- **A full run reuses a model that passed every model run** and starts the rest.
  `purlin:test --clean` starts every model.

| For each model, the evidence holds | |
|---|---|
| The count | how many model runs passed, of how many were asked |
| Each model run | `pass`, `fail` or `not run`, and the sha256 of the folder holding its output |
| Who made the output | the helper, or your project's own test |
| A graded model run | the grader, whether it accepted the output, and its one reason |
| A model run that is `not run` | why, in one sentence |

**What is kept.** Each model run writes one folder,
`.purlin/runtime/ai/<feature>/<PROOF-N>/<model>/<n>/`: the AI's reply, what the session did,
the files it wrote, and what the AI was given. Git ignores it, so it stays on the machine
that ran the test. A run removes a folder no evidence names. A sign-off is optional; the first
one of a version commits the folders with the package.

[testing-ai.md](testing-ai.md) walks an AI proof from rule to evidence, and
[graded-by-ai.md](graded-by-ai.md) is the page on a grade.

## The audit asks whether the tests would catch a bug

`purlin:audit` runs the same tests. Then it runs the spot tests, plants one small bug for each
proof in a copy of the project, and runs that proof's test. For an AI proof it plants a wrong
output in a copy of a kept one. It writes what it found into the same evidence file, and
nothing waits on it. [audit.md](audit.md) says how it works and what to do with a finding.

## Your project runs the tests on another system

Purlin runs your tests where you are. Reaching another platform is your project's own setup,
and Purlin keeps the evidence. Purlin itself only works locally. It drives no remote pipeline
and adds none to your repository.

```mermaid
flowchart LR
    D["<b>Your desk</b><br>push the branch, start the run"] --> W["<b>The other system</b><br>runs the tagged tests"]
    W --> C["<b>Evidence</b><br>committed and pushed back"]
    C --> P(["<b>git pull</b><br>the results count"])
```

| | |
|---|---|
| Say where it must hold | Tag the proof `@env(windows)`. Every status then lists it: `22 rules to test on Windows` |
| Ask the AI to set it up | It writes what your project needs for your git host, GitHub or Azure DevOps. The files live in your project and are yours to change. |
| Run it your way | How a run starts is up to your project: from your desk, on a push or on a schedule. The results come back through git. |
| Purlin tracks the results | Each result records the machine and the system it ran on, for every rule, like a result from your own machine. |

On your own machine such a proof is neither a pass nor a failure. Its rule reads `not run`,
and the run says:

```
Windows: proofs not run here. 1 proof needs it, and this machine is macOS. Run purlin:test on Windows.
```

### One example: GitHub, started from your desk

A workflow a project can copy to `.github/workflows/windows.yml`:

```yaml
name: windows
on:
  workflow_dispatch:
permissions:
  contents: write
jobs:
  windows:
    runs-on: windows-latest
    timeout-minutes: 90
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - name: Get Purlin
        shell: bash
        run: git clone --depth 1 --branch signed/0.11.0 https://github.com/rlabarca/purlin "$RUNNER_TEMP/purlin"
      - name: Install what the tests need
        shell: bash
        run: python3 -m pip install pytest
      - name: Run the tests tagged for Windows
        shell: bash
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          python3 "$RUNNER_TEMP/purlin/scripts/run/purlin_run.py" --ci --commit
      - name: Return the evidence
        if: always()
        shell: bash
        run: git push origin "HEAD:${{ github.ref_name }}"
```

Use the tag of the Purlin version in your `.purlin/config.json`, and install what your own test
command needs. Start it from your desk, on a branch you have pushed:

```
gh workflow run windows.yml --ref "$(git branch --show-current)"
gh run watch
git pull
```

GitHub starts a workflow by hand only once its file is on the default branch.

**What that run does.** `purlin_run.py --ci --commit` starts only the tests of the proofs
tagged for the system it is on, slow ones included. It writes that system's section of
`.purlin/evidence/ci/<feature>.json` and commits those files alone. The workflow's last step
pushes them, after a failed run too. No audit runs there.

The commit that comes back changes only files under `.purlin/evidence/`. So its results are
recorded on the same version of the code as yours, and both count for a sign-off.

For Azure DevOps or any other git host, ask the agent to
`set up a Windows run for this project on Azure DevOps`. It writes the pipeline file for that
host. The five things every such file does are in
[evidence_and_signoff.md](../references/evidence_and_signoff.md#a-run-on-another-system).

## Your build already ran the tests

If your build already runs the marked tests, Purlin can record the reports it wrote instead of
running the tests again:

```
pytest -o junit_family=xunit1 --junitxml=out/pytest.xml
purlin:test --from-report out/pytest.xml
```

It reads JUnit XML, TRX and `go test -json`, tells them apart by their content, and ties each
case to its marked test the way a run does. It starts no test. Give it files or folders of
reports, several in one call or one call after another: what each brings is added. Here the
build left one test out:

```
login: 2 proofs updated, 1 reused from bf1cf09.
Evidence written to .purlin/evidence/local/login.json.

Updated 2 proofs of 1 feature from 1 report.
```

**Each proof keeps its latest result.** A proof whose test is in the reports takes the report's
result. Every other proof keeps the result it had while that result is still current, and the
spec's view says where it came from. A report older than a failure of a test it passes is refused:

```
  login RULE-3: Five wrong passwords lock the account  passed  not audited
    PROOF-3  passed  tests/test_login.py::test_locked
      reused from bf1cf09 on macOS, today
```

A result is kept only while it is current. Once the feature's spec, code or tests change, a proof
the next report does not hold keeps its result as `out of date`, naming the commit it was taken at,
until a report or a run covers its test. So does a result taken with changes not committed, beside
one recorded with none. Only a test that was deleted, or lost its marker, loses its result. An AI proof is never taken from a report: it needs its model runs.

**The results name where they ran, and on which commit.** Name the commit with `--on-commit`, and the
results count as taken on it. Without it the status counts them as reused, since nothing in a report
says which code it ran on. A report is recorded as run on this machine unless you say otherwise after
its path:

```
purlin:test --from-report win/ --machine build-07 --system windows --on-commit 9e749bd
```

| Say | When |
|---|---|
| `--machine <name>` | the tests ran on another machine |
| `--system windows`, `macos` or `linux` | that machine runs another system; each system gets its own results |
| `--on-commit <commit>` | always, where you know it; a report from another machine must name it. The files of that commit are compared with yours. A build that tests what it checked out gives `--on-commit HEAD` |

Where a report names another host and you gave none, the run says so. The results count for the
status, and for a sign-off while the evidence names the report's time, path and sha256, the commit,
the machine, who recorded it and whether anything was uncommitted. A change that is not committed is
recorded as one, and a sign-off does not take those results. The report files you give are left out
of that check. Have git ignore their folder, so a later `purlin:test` does not read them as a change.

**A report of other code is refused.** Purlin checks each feature alone: its spec, the files under
its `> Scope:` and its marked tests. It does not matter when you committed them: run the tests,
commit, then record, and the report stands. A report is not recorded for a feature when one of its
files was written here after the tests ran, as when you edited it or checked out another branch. The
other features are recorded, and the run exits 1:

```
out/pytest.xml: not recorded for login. It was taken at 2026-12-28T18:42:54Z, before src/login.py was last changed. Run the tests again and record the report they write, or run purlin:test.
```

- **A time with no zone is read as the earlier of local time and UTC.** Such a report can be refused
  although it is new. pytest 8.3 and later name the zone. For `jest-junit`, set `TZ=UTC` for the
  command that records:
  [supported_frameworks.md](../references/supported_frameworks.md#reports-your-build-writes).
- **A report with no time of its own gives results for the status alone.** `purlin:test --all` runs
  those tests again, and a sign-off does not count them. Node's own `node --test` writes such a
  report.
- **A report cut short stops the run** before anything is written. A file of the folder that is no
  report, such as a `coverage.xml`, is passed over, and subfolders are not read.

**The signer is told, and judges the rest.** The sign-off shows which results came from a
report, who recorded them and on which machine. Purlin cannot tell a report written by hand, and
it does not decide whether that machine is one you trust. Where the tests must have run here, run them with `purlin:test`.

**Each test tool needs its report settings.** pytest needs `-o junit_family=xunit1`, so each case
names its file. jest needs the four `JEST_JUNIT_*` variables of its suggested entry.
[supported_frameworks.md](../references/supported_frameworks.md#reports-your-build-writes)
lists each tool's. A report where no case ties to a marked test is named with the
reason, and the run exits 1.
The `tests` setting is still read: each suite's `files` and `cwd` say how a report's names are
read.

**On a build server**, add one step after the tests:

```
python3 <purlin>/scripts/run/purlin_run.py --ci --from-report out/ --commit
```

It writes `.purlin/evidence/ci/` and commits the evidence alone. Push that commit the way your
build keeps its other work.

**What it does not do.** `purlin:audit` still runs the tests itself, so a project you audit needs
suites that run where you are. An anchor of a project with children is proven in parts by
`purlin:test --all`, not from a report. A shell or SQL suite writes no report, so its proofs keep
the results `purlin:test` gave them.

## Several projects run in one command

In a repository with several projects, `purlin:test --all --commit --all-projects` runs each
project below this one, deepest first, then this one. Each writes its own evidence and makes its
own commits, and the run prints one line per project, such as
`vision: met, 4 features run, 26 reused`. `--project <name>` runs one of them from where you
are. [monorepos.md](monorepos.md#running-everything) says what each prints.

## Next

- [how-purlin-works.md](how-purlin-works.md): the model in one page, and who writes each file.
- [dashboard.md](dashboard.md): the same data as a page that opens from disk.
- [audit.md](audit.md): what the audit checks.
- [testing-ai.md](testing-ai.md): testing a prompt or a skill.
- [spending-less.md](spending-less.md): where a run spends on models, and how to spend less.
- [sign-off.md](sign-off.md): the evidence package, the sign-offs and the tag.
