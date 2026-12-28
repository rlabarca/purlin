# Feature: report_intake

> Description: Records evidence from the test reports a project's own build already wrote,
>   without starting a test. `purlin:test --from-report` writes this machine's section of
>   `local/`, and `purlin_run.py --ci --from-report` writes `ci/`. It reads JUnit XML, TRX and
>   `go test -json` reports, ties each case to its marked test with the tie a run uses, and
>   updates the proofs whose tests the reports hold; every other proof keeps its result while
>   that result is current. It runs in the checkout the build ran in, against `HEAD`, and records
>   changes that are not committed as `purlin:test` does. A report older than the code is refused,
>   which stops a stale report and no more: nothing in a report file proves who wrote it.
> Scope: scripts/run/intake.py, scripts/run/purlin_run.py, scripts/run/reports.py, scripts/run/evidence.py
> Stack: python/stdlib (xml.etree, json, hashlib, subprocess list-only), git
> Highest-Rule: 19
> Highest-Proof: 41

## Rules

- RULE-1: A run with `--from-report` starts no test command, no AI proof and no audit, and leaves every report file it is given byte for byte as it was
- RULE-2: Each path given is a report file, or a folder whose own files are read and whose subfolders are not, named from the working folder; its format is read from its content: an XML file whose root is `testsuites` or `testsuite` is JUnit, one whose root is `TestRun` is TRX, and a file with a line of JSON carrying `Action` is `go test -json`, its lines that are not JSON passed over; UTF-8 and UTF-16 are both read
- RULE-3: A path that does not exist or holds no report of those three formats stops the run before anything is written, with `<path>: report not read. <why> Run purlin:test to run the tests instead.`, and exit 1; so does each `.xml`, `.trx`, `.json` or `.jsonl` file of a folder given that cannot be parsed, a report cut short among them, and any `go test -json` stream whose last line is cut short, each named on its own line; a file of the folder that parses and is no report is passed over with no line
- RULE-4: Each case is tied to a marked test of this project with the tie a run uses, its names read from the `cwd` of the suite whose `files` patterns hold that test file; a case that ties to no marked test is ignored, and so is a marker naming a feature no spec has
- RULE-5: A proof whose tests have a case in the reports takes the result they give; a proof with no case in the reports keeps the entry this system's section holds, marked carried as a slow proof's result is; where that section was taken over another fingerprint than the one taken now, the entry keeps that fingerprint too and its result reads `out of date`, as any result does once its spec, code or tests change
- RULE-6: A feature with a proof updated and a proof kept prints `<feature>: <u> proofs updated, <k> kept from <sha7>.` once, and a feature with no proof in the reports is left byte for byte as it was
- RULE-7: A recorded feature's proofs read as a run reads them: a passing case passes, a failing or erroring case fails, and a skipped case is missing unless its reason starts `nothing to check:`
- RULE-8: An `@ai` proof is never recorded from a report: its entry is the one this system's section holds over the fingerprint taken now, else `not run`
- RULE-9: In a project with children, an anchor is not recorded from reports, and the run prints `<anchor>: not recorded. An anchor of a project with children is proven in parts. Run purlin:test --all.`
- RULE-10: The section a recorded feature gets names `HEAD` as its commit, this host as its machine and system, the checkout's git email as its runner, and carries `reports`: each report file read, as its path from the project folder and its sha256
- RULE-11: A run whose tree has a change that is not committed, outside Purlin's records and the report files it was given, records with `dirty` true and prints `<n> files are not committed, first <path>. A sign-off does not take these results. Commit them and run this again.`, `1 file is not committed` for one; the report files alone leave `dirty` false
- RULE-12: A report in which no case ties to a marked test prints `<path>: 0 of <n> cases tie to a marked test. Check its test tool's report settings in references/supported_frameworks.md.` and the run goes on
- RULE-13: With `--all-projects` each project ties only the cases of its own test files, a path from the folder the run started in read from the project's own folder; a case two projects both tie counts in neither and is named `<case>: tied in <a> and <b>. Neither records it.`
- RULE-14: `--commit` commits the evidence alone under `purlin: evidence at <sha7>`, never a report file, and never pushes
- RULE-15: The run prints `Updated <p> proofs of <r> features from <n> reports.` before the status, ends on the status, and exits 1 only where a report was not read or not recorded for its age, or a recorded test failed
- RULE-16: A report is not recorded where it was taken in a second earlier than the committer time of the newest commit that changes a file outside Purlin's records; one line names it, or the first of several `and <n> more`, with the commit: `<path>: not recorded. It was taken at <time>, before commit <sha7> of <time>. Run the tests again and record the report they write, or run purlin:test.`
- RULE-17: When a report was taken is the earliest `timestamp` of its JUnit suites, the earlier of `start` and `creation` in a TRX file's `Times`, the first `Time` of a `go test -json` stream, and the file's own modification time where it carries none or one before 1980; a time with no zone is read as local and as UTC, and the later of the two that is not after the file's modification time counts
- RULE-18: A report is not recorded for a feature where a tracked file of the feature's fingerprint, its spec, a file under its `> Scope:` or a marked test file, differs from `HEAD` and was last modified in a later second than the report was taken; one line per feature names the report and that file, and every other feature takes the report's results
- RULE-19: A result a run took with changes not committed is never kept in a section recorded with nothing uncommitted: its proof reads `not run`

## Proof

- PROOF-1 (RULE-1): In a project whose only suite's `run` writes a file `ran.txt`, a junit report written by hand is given with `--from-report`; `ran.txt` is never created, and the report's sha256 is the same after the run
- PROOF-2 (RULE-2): A folder `out` holding pytest's JUnit report of `login`, the captured `dotnet.trx` and the captured `go test -json` stream `report.json` of `dev/fixtures/reports/` is given to a project holding the three sets of tests; `login` `PROOF-1` passes from `out/core.xml`, `greeting` `PROOF-1` passes and `PROOF-2` fails from `out/dotnet.trx`, and `cart` `PROOF-1` passes and `PROOF-2` fails from `out/report.json`
- PROOF-3 (RULE-3): `--from-report missing.xml` prints `missing.xml: report not read. It does not exist. Run purlin:test to run the tests instead.`, exits 1, and every file under `.purlin/evidence/` reads as before
- PROOF-4 (RULE-3): A `README.md` given as a report prints `README.md: report not read. It is not JUnit XML, TRX or go test -json output. Run purlin:test to run the tests instead.` and exits 1
- PROOF-5 (RULE-4): A child project's suite has `cwd: "."`, the top of the checkout, and its report names `child/tests/test_a.py`; the case ties to `tests/test_a.py` of the child and its proof is recorded
- PROOF-6 (RULE-5): `login`'s 3 proofs passed at a commit `<c>`; with no code changed, a report holding the tests of `PROOF-1` and `PROOF-2`, `PROOF-2` failing, leaves `PROOF-1` passed, `PROOF-2` failed and `PROOF-3` passed, carried from `<c>`
- PROOF-7 (RULE-5): The same after an edit to a file in `login`'s scope is committed: `PROOF-1` and `PROOF-2` take the report's results, and the rule `PROOF-3` proves reads `out of date` with the reason `code changed since <c7>`
- PROOF-8 (RULE-6): The run of PROOF-6 prints `login: 2 proofs updated, 1 kept from <c7>.`, `<c7>` the first 7 characters of `<c>`; a feature none of whose tests are in the report has its evidence file byte for byte as before
- PROOF-9 (RULE-7): A report with one passing, one failing and one skipped case for `login` makes `PROOF-1` pass, `PROOF-2` fail and `PROOF-3` missing; a case skipped with `nothing to check: no files` makes its proof read `nothing to check`, neither missing nor failed
- PROOF-10 (RULE-8): `feat`'s `PROOF-2` is an `@ai(model-a, model-b)` proof; with no section, a report that passes its test leaves it `not run`; after a run passes it on both models, the same report leaves it `pass`, its `models` those of the run, each marked carried from that run
- PROOF-11 (RULE-9): In a root with a child, a report that passes the tests of the root's anchor `house_style` prints `house_style: not recorded. An anchor of a project with children is proven in parts. Run purlin:test --all.`, and its evidence is unchanged
- PROOF-12 (RULE-10): After a recorded run, the section's `commit` is `HEAD`, `machine` is `platform.node()`, it sits under this host's system, `runner` is the slug of the checkout's git email, and `reports` lists `out/core.xml` with the sha256 of that file
- PROOF-13 (RULE-10): The status after a recorded run of pytest's own junit report reads exactly as the status after `purlin:test` over the same tests
- PROOF-14 (RULE-11): With `src/login.py` edited and not committed, and pytest run after the edit, the run prints `1 file is not committed, first src/login.py. A sign-off does not take these results. Commit them and run this again.`, and records the results with `dirty` true
- PROOF-15 (RULE-11): With the report `out/core.xml` untracked and nothing else changed, the run records and the section's `dirty` is false
- PROOF-16 (RULE-12): The captured jest report of `dev/fixtures/reports/jest/` as jest-junit writes it with its default settings, its 6 cases with no `file`, each named by its outer titles and its own, prints `out/jest.xml: 0 of 6 cases tie to a marked test. Check its test tool's report settings in references/supported_frameworks.md.`
- PROOF-17 (RULE-12): The same report as the jest entry of `supported_frameworks.md` writes it, with `file` and the title alone, ties, and `login` `PROOF-1` passes
- PROOF-18 (RULE-13): Two children each hold `tests/test_api.py` with `test_get`, and pytest's default junit names the case `tests.test_api` / `test_get` with no `file`; the run prints `tests.test_api::test_get: tied in alpha and beta. Neither records it.`
- PROOF-19 (RULE-13): The same report written with `junit_family=xunit1` from the top folder carries `file` as `alpha/tests/test_api.py` and `beta/tests/test_api.py`, and each child records its own case
- PROOF-20 (RULE-14): `--ci --from-report out/ --commit` makes one commit, `purlin: evidence at <sha7>`, touching only files under `.purlin/evidence/ci/`
- PROOF-21 (RULE-15): A run over 2 reports holding the tests of 5 proofs of 2 features prints `Updated 5 proofs of 2 features from 2 reports.`, ends on the status and exits 0
- PROOF-22 (RULE-15): The same run with one recorded test failing exits 1
- PROOF-23 (RULE-7): The captured `dotnet.trx` and `vitest.xml` of `dev/fixtures/reports/`, each given to its own project, record what a `purlin:test` run whose suite copies the same report records: `greeting` `PROOF-1` and `PROOF-4` pass, `PROOF-2` and `PROOF-5` fail and `PROOF-3` is missing; `login` `PROOF-1`, `PROOF-2` and `PROOF-4` pass and `PROOF-3` is missing
- PROOF-24 (RULE-10): A section recorded from reports goes into the evidence package, each of its tests' `reported` naming the report file and its sha256
- PROOF-25 (RULE-16): pytest passes `login` and writes `out/core.xml`; `src/login.py` is then changed, `assert False` added to its test and both committed a minute later; the run prints `out/core.xml: not recorded. It was taken at <time>, before commit <sha7> of <time>. Run the tests again and record the report they write, or run purlin:test.`, exits 1 and writes no evidence
- PROOF-26 (RULE-16): With two such reports in `out/`, the one line opens `out/login.xml and 1 more: not recorded. They were taken before commit <sha7> of <time>.`
- PROOF-27 (RULE-16): Two reports taken after the last commit of code are recorded one after the other, each with `--commit`; the evidence commit the first run made refuses nothing, and both features are recorded
- PROOF-28 (RULE-17): The captured jest, vitest, dotnet and go reports of `dev/fixtures/reports/`, their time a naive one, one ending `Z` and two with an offset, are each refused under a commit dated a minute after they were taken and recorded under one dated in the same second, with the machine's zone set to New York, Tokyo and UTC
- PROOF-29 (RULE-17): A JUnit report with no `timestamp`, and one whose `timestamp` is `0001-01-01T00:00:00Z`, are each refused where the file was last modified a minute before the commit and recorded where it was modified after it
- PROOF-30 (RULE-18): One report passes `login` and `signup`; `src/login.py` is then edited and not committed; the run prints `out/core.xml: not recorded for login. It was taken at <time>, before src/login.py was last changed. Run the tests again and record the report they write, or run purlin:test.`, records `signup`, leaves `login` with no evidence and exits 1
- PROOF-31 (RULE-18): With nothing uncommitted, every file of the checkout modified after the report was taken, as a second job's checkout leaves them, refuses nothing
- PROOF-32 (RULE-19): `purlin:test` passes `login`'s 3 proofs while `notes.txt` is edited and not committed; the edit is undone and a report of `PROOF-1`'s test is recorded; the section's `dirty` is false, `PROOF-2` and `PROOF-3` read `not run`, and the status counts 2 rules to test
- PROOF-33 (RULE-3): A folder holds a passing report of `PROOF-1` and `b.xml`, a report of `PROOF-2` failing cut off half way; the run prints `out/b.xml: report not read. It is XML that cannot be parsed, as a report cut short is. Run purlin:test to run the tests instead.`, exits 1, and the evidence of an earlier passing run reads as before
- PROOF-34 (RULE-3): A folder holds a report beside `coverage.xml`, a well-formed file of another kind, `results.json`, an object over several lines, `events.jsonl`, lines of JSON with no `Action`, and `notes.txt`; the report is recorded, the exit code is 0 and no line names another file as not read; `coverage.xml` given by name still stops the run
- PROOF-35 (RULE-2): A folder given holds `core.xml` and a subfolder `old` with a report cut short; the run records `core.xml` alone and exits 0
- PROOF-36 (RULE-2): The captured `go test -json` stream with the line `FAIL	example.com/shop/tax [build failed]` in its middle records `cart` as the stream without it does
- PROOF-37 (RULE-3): That stream cut off part way through its last line prints `out/report.json: report not read. Its last line is cut short. Run purlin:test to run the tests instead.` and exits 1
- PROOF-38 (RULE-2): pytest's report written again as UTF-16, and the captured `go test -json` stream written as UTF-16, as PowerShell's `>` writes it, record what the UTF-8 files record
- PROOF-39 (RULE-4): The captured go project, its `tax` tests marked and its one spec `cart`, records `cart` from the stream, writes nothing for `tax` and prints no traceback
- PROOF-40 (RULE-10): Given the project's folder through a symbolic link, the section lists the report as `out/core.xml`
- PROOF-41 (RULE-3): A folder's `empty.xml` of no bytes and `half.json`, `{"a":`, each print `<path>: report not read. It is not JUnit XML, TRX or go test -json output. Run purlin:test to run the tests instead.`, and the run exits 1
