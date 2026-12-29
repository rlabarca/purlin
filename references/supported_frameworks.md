# Supported test frameworks

Purlin runs your project's own test command and reads the report it writes. A test is tied
to a proof by one comment above it, `purlin: <feature> PROOF-<n>`. `references/formats/marker_format.md` is the contract: the
marker, the `tests` setting, the four report formats and how a result is tied to its marker.

A new project's `tests` setting is empty. Its first test run detects the frameworks below,
runs nothing, and suggests an entry for every one it finds, in the order they are listed, with
the flag that writes the report already in each command. A framework that needs something
added before it can write that report gets one more line saying what. The run then asks before
it writes the setting and commits `.purlin/config.json`; any answer but yes, or no answer,
writes nothing. Where it detects none, `purlin:test` reads the project and proposes an entry.
`references/purlin_commands.md`, "Exit codes", has the lines the run prints.

On Windows the pytest entry's command starts `py -3 -m pytest` in place of
`python3 -m pytest`, and the rest of it is the same.

## What the first run detects, and what it needs

| Framework | Detected by | Needs added |
|-----------|-------------|-------------|
| pytest | `conftest.py` or `pytest.ini` at the root, `[tool.pytest` in `pyproject.toml`, or a file named `test_*.py` under `tests/` | nothing; `--junitxml` is pytest's own |
| vitest | `vitest` under `dependencies` or `devDependencies` in `package.json`, or a `vitest.config.*` file | nothing; the `junit` reporter is Vitest's own |
| jest | `jest` under `dependencies` or `devDependencies` in `package.json`, or a `jest.config.*` file | the package `jest-junit`: `yarn add --dev jest-junit` where the root holds `yarn.lock`, `pnpm add --save-dev jest-junit` where it holds `pnpm-lock.yaml`, and `npm install --save-dev jest-junit` otherwise |
| dotnet | a `*.csproj` referencing xUnit, NUnit, MSTest or the test SDK | nothing; the `trx` logger ships with `dotnet test` |
| go | `go.mod` at the root and a `*_test.go` file | nothing; `-json` is `go test`'s own |
| sql | a `test_*.sql`, `*_test.sql` or `*.test.sql` file | the `sqlite3` command; a test fails by raising an error, and another engine is a change to `run` |
| shell | a `*.test.sh` file | nothing |

Detection descends the tree, skipping dot directories, `node_modules`, `bin` and `obj`. It also
skips every folder named `fixtures`, `fixture`, `samples`, `sample`, `testdata`, `test_data` or
`test-data`, at any depth. A project kept there to test against is not a tool this project
uses, so the first test run names only the project's own. A project that carries several
frameworks is suggested an entry for each, one suite per entry under `tests`.

## The entry suggested

Each entry is written under `tests` in `.purlin/config.json`. `{report}` is where Purlin wants
the report, and `{files}` is replaced by the test files that carry a marker of the features a
run covers; `--all` covers every feature, so it hands over every marked file. A test file with no marker is never handed over, and a run with `--all` prints how many the `files` patterns match: `12 test files carry no marker and were not run.` In the jest entry `{files}` comes before `--reporters`, because
jest reads every word after that option as another reporter.

Each entry also lists every file in a folder named `tests` or `test`, and for vitest and jest
`__tests__`, whatever the file's name. A helper the tests share is then on the suite's list, and
the evidence package shows when it last changed. That ties no test and starts none: a helper with no
test of its own is not read for test comments. List a helper kept elsewhere by its own path. An entry
already written can be widened the same way: add `"**/tests/**"`,
or your own folder in its place, to its `files`.

One limit holds. Windows refuses a command line longer than 32,767 characters, and Linux one
argument longer than 131,072 bytes. So where a suite's command with its files would pass 30,000
characters, on any system, the suite is started with no file list and the run prints
`The <suite> suite has <n> test files, more than one command line holds, so it runs with no file list.`
The tool then finds its tests itself, from the project root. A project that keeps its test
settings in a subfolder must name them in the command for that case: for pytest, add
`-c <folder>/pyproject.toml`, or the folder's `pytest.ini`, to `run`.

### pytest

```json
{
  "name": "pytest",
  "run": "python3 -m pytest {files} --junitxml={report}",
  "report": ".purlin/runtime/reports/pytest.xml",
  "format": "junit",
  "files": [
    "**/test_*.py",
    "**/*_test.py",
    "**/tests/**",
    "**/test/**"
  ]
}
```

### vitest

```json
{
  "name": "vitest",
  "run": "npx vitest run --reporter=default --reporter=junit --outputFile.junit={report} {files}",
  "report": ".purlin/runtime/reports/vitest.xml",
  "format": "junit",
  "files": [
    "**/*.test.js",
    "**/*.test.jsx",
    "**/*.test.mjs",
    "**/*.test.cjs",
    "**/*.test.ts",
    "**/*.test.tsx",
    "**/*.spec.js",
    "**/*.spec.jsx",
    "**/*.spec.mjs",
    "**/*.spec.cjs",
    "**/*.spec.ts",
    "**/*.spec.tsx",
    "**/tests/**",
    "**/test/**",
    "**/__tests__/**"
  ]
}
```

### jest

```json
{
  "name": "jest",
  "run": "JEST_JUNIT_OUTPUT_FILE={report} JEST_JUNIT_ADD_FILE_ATTRIBUTE=true JEST_JUNIT_CLASSNAME='{classname}' JEST_JUNIT_TITLE='{title}' JEST_JUNIT_ANCESTOR_SEPARATOR=' > ' npx jest --ci {files} --reporters=default --reporters=jest-junit",
  "report": ".purlin/runtime/reports/jest.xml",
  "format": "junit",
  "files": [
    "**/*.test.js",
    "**/*.test.jsx",
    "**/*.test.mjs",
    "**/*.test.cjs",
    "**/*.test.ts",
    "**/*.test.tsx",
    "**/*.spec.js",
    "**/*.spec.jsx",
    "**/*.spec.mjs",
    "**/*.spec.cjs",
    "**/*.spec.ts",
    "**/*.spec.tsx",
    "**/tests/**",
    "**/test/**",
    "**/__tests__/**"
  ]
}
```

### dotnet

```json
{
  "name": "dotnet",
  "run": "dotnet test --logger trx --results-directory {report}",
  "report": ".purlin/runtime/reports/dotnet",
  "format": "trx",
  "files": [
    "**/*.cs",
    "**/tests/**",
    "**/test/**"
  ]
}
```

### go

```json
{
  "name": "go",
  "run": "go test -json ./...",
  "report": "-",
  "format": "gotest",
  "files": [
    "**/*_test.go",
    "**/tests/**",
    "**/test/**"
  ]
}
```

A subtest's result counts for the test that declares it, so `TestParse/empty` failing fails
`TestParse`. A test that panics reads `fail`, and a test in the same package that the panic
stopped before it started has no result and reads `not run`. This reading is checked against
the stream `go test -json` prints on Go 1.27.1.

### sql

```json
{
  "name": "sql",
  "run": "sqlite3 -bail :memory: < {files}",
  "report": null,
  "format": "exit",
  "files": [
    "**/test_*.sql",
    "**/*_test.sql",
    "**/*.test.sql",
    "**/tests/**",
    "**/test/**"
  ]
}
```

### shell

```json
{
  "name": "shell",
  "run": "bash {files}",
  "report": null,
  "format": "exit",
  "files": [
    "**/*.test.sh",
    "**/tests/**",
    "**/test/**"
  ]
}
```

An entry is yours to change once it is written: a different command, another report path,
narrower globs.

## Reports your build writes

`purlin:test --from-report <path>` records the reports your own build wrote, starting no test
(`references/purlin_commands.md`). The tie reads a report as a run does, so each tool's report
needs the settings below to tie. The `tests` setting is still needed: the suite whose `files`
patterns hold a test file gives the folder its report's names are read from, its `cwd`.

| Tool | What the build's command needs |
|------|--------------------------------|
| pytest | `--junitxml=<file>` and `-o junit_family=xunit1`. The default family writes no `file` on a case, so the case is found from its dotted class name, and under `--all-projects` two projects can both tie it; neither then records it |
| vitest | `--reporter=junit --outputFile.junit=<file>`; nothing more |
| jest | `jest-junit` as a reporter, with the four variables of the entry above: `JEST_JUNIT_ADD_FILE_ATTRIBUTE=true`, `JEST_JUNIT_CLASSNAME='{classname}'`, `JEST_JUNIT_TITLE='{title}'` and `JEST_JUNIT_ANCESTOR_SEPARATOR=' > '`. With `jest-junit`'s defaults no case ties |
| dotnet | `--logger trx --results-directory <folder>`; give the folder, or the `.trx` file |
| go | `go test -json ./... > <file>`; give the file |
| sql, shell | nothing: an `exit` suite writes no report, so its proofs keep the result `purlin:test` gave them |

**When the tests ran.** Each of these tools that writes a report writes the time its tests began,
with nothing to set. An older pytest writes it in local time and `jest-junit` in UTC, neither
naming the zone, so it is read as the earlier of the two, and away from UTC a report can be
refused for hours after a change it does follow. pytest 8.3 and later name the zone. For
`jest-junit`, set `TZ=UTC` for the command that records.
A tool not listed here may write no time, as Node's own `node --test
--test-reporter=junit` does; no setting of it adds one. Its results are recorded, and a sign-off
does not count them (`references/evidence_and_signoff.md`, "Which evidence counts"): `purlin:test --all` runs
those tests again. Or write the report with a tool that gives one.

A folder may hold other files: one that parses and is no report, such as a `coverage.xml`, is
passed over, and a report cut short stops the run. A folder's subfolders are not read. Record the reports
before you change the code they test: a report of other code is refused.
Have git ignore the folder: an untracked report makes a later `purlin:test` read as taken with
changes not committed.

A report none of whose cases ties prints
`<path>: 0 of <n> cases tie to a marked test. Check its test tool's report settings in references/supported_frameworks.md.`
and the run goes on.

## Leaving a slow test out

`purlin:test` with neither `--all` nor `--clean` never starts the test of a proof tagged
`@slow`; `references/purlin_commands.md` says which run starts what. Nothing is added to the
test or to your suite: Purlin adds the tool's own option to the command in the `tests`
setting, after the files it names, or at its end where it names none.

| Framework | How the test is left out |
|-----------|--------------------------|
| pytest | `--deselect <file>::<test>`, one per slow test. pytest reads it as the start of a name, so a slow test whose name is the start of another test's name in the same file, as `test_login` is of `test_login_locked`, is started |
| vitest, jest | `--testNamePattern`, with a pattern every title but the slow tests' matches. Both match a title in every file, so a slow test that shares its full title with a test that is not slow is started |
| dotnet | `--filter`, with `FullyQualifiedName!=<namespace>.<class>.<method>` for each slow test, joined by `&`. A test NUnit names row by row, under `[TestCase]` or `[TestCaseSource]`, cannot be named by one filter, so it is started. The filter compares names without regard to case, so a slow test named as another test but for case, as `ChecksOut` and `checksout`, is started |
| go | `-skip`, with the slow tests' names; needs Go 1.20. It matches a name in every package, so a slow test that shares its name with a test that is not slow in another package is started |
| sql, shell, any `exit` suite | the file is the test, and a slow file is not run |

Beside the cases in the table, a slow test is started all the same where the suite's command
is none of these tools', where the command already carries that option, and where it names no
`{files}` and pipes, chains or redirects. The run says so in one line, as in
`Started 1 slow test in the e2e suite: its command gives Purlin no way to leave one test out.`
Its result counts like any other.

The test of an AI proof, one tagged `@ai`, is left out the same way by every run,
`purlin:test --all` included. A run that starts AI proofs starts each one's test alone, after
the suites, once per model run on each model the proof names, with the other tests of its file left
out by the same option. Where the command gives no way to leave a test out, the suite's own
pass starts the AI proof's test too, with no model named: what it does there is no result of
the proof, and the suite's exit code still counts for the run.

A test left out by vitest or jest is in their report as skipped. A test with the same title in
a file that carries no test comment is left out with it.

## Any other framework

Any test runner that writes JUnit XML, the TRX `dotnet test` writes or the JSON stream
`go test -json` writes is read the same way: write its entry by hand, with its own command,
its report and its format. A runner that writes none of the three can still be used with
the format `exit`, where each test file is one test and passes when the command exits 0.

## Browser tests

A proof that drives a browser describes an observable flow (see `spec_quality_guide.md`,
"Flow proofs"), so any runner that can execute the flow and write one of the four report
formats serves: Playwright, Cypress, or a browser driven from a pytest, Jest or Vitest test.
The marker goes above that test like any other.
