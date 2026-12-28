# Feature: report_intake

> Description: Records evidence from the test reports a project's own build already wrote,
>   without starting a test. `purlin:test --from-report` writes this machine's section of
>   `local/`, and `purlin_run.py --ci --from-report` writes `ci/`. It reads JUnit XML, TRX and
>   `go test -json` reports, ties each case to its marked test with the tie a run uses, and
>   updates the proofs whose tests the reports hold; every other proof keeps its result while
>   that result is current. It runs in the checkout the build ran in, against `HEAD`, and records
>   changes that are not committed as `purlin:test` does.
> Scope: scripts/run/intake.py, scripts/run/purlin_run.py, scripts/run/reports.py
> Stack: python/stdlib (xml.etree, json, hashlib, subprocess list-only), git
> Highest-Rule: 15
> Highest-Proof: 24

## Rules

- RULE-1: A run with `--from-report` starts no test command, no AI proof and no audit, and leaves every report file it is given byte for byte as it was
- RULE-2: Each path given is a report file or a folder of report files; its format is read from its content: an XML file whose root is `testsuites` or `testsuite` is JUnit, one whose root is `TestRun` is TRX, and a file of JSON lines carrying `Action` is `go test -json`
- RULE-3: A path that does not exist or holds no report of those three formats stops the run before anything is written, with `<path>: report not read. <why>. Run purlin:test to run the tests instead.`, and exit 1
- RULE-4: Each case is tied to a marked test of this project with the tie a run uses, the `cwd` lead taken from the suite whose `files` patterns hold that test file; a case that ties to no marked test is ignored
- RULE-5: A proof whose tests all have a case in the reports takes the result they give; a proof with no case in the reports keeps the entry this system's section holds, carried as a result is carried today, while the feature's fingerprint is the one that entry was taken at, and otherwise reads `out of date`
- RULE-6: A feature with a proof updated and a proof kept prints `<feature>: <u> proofs updated, <k> kept from <sha7>.` once, and a feature with no proof in the reports is left byte for byte as it was
- RULE-7: A recorded feature's proofs read as a run reads them: a passing case passes, a failing or erroring case fails, and a skipped case is missing unless its reason starts `nothing to check:`
- RULE-8: An `@ai` proof is never recorded from a report: its entry is the one the newest current section holds, else `not run`
- RULE-9: In a project with children, an anchor is not recorded from reports, and the run prints `<anchor>: not recorded. An anchor of a project with children is proven in parts. Run purlin:test --all.`
- RULE-10: The section a recorded feature gets names `HEAD` as its commit, this host as its machine and system, the checkout's git email as its runner, and carries `reports`: each report file read, as its path from the project folder and its sha256
- RULE-11: A run whose tree has a change that is not committed, outside Purlin's records and the report paths it was given, records with `dirty` true and prints `<n> files are not committed, first <path>. A sign-off does not take these results. Commit them and run this again.`, `1 file is not committed` for one; the report paths alone leave `dirty` false
- RULE-12: A report in which no case ties to a marked test prints `<path>: 0 of <n> cases tie to a marked test. Check its test tool's report settings in references/supported_frameworks.md.` and the run goes on
- RULE-13: With `--all-projects` each project ties only the cases of its own test files; a case two projects both tie counts in neither and is named `<case>: tied in <a> and <b>. Neither records it.`
- RULE-14: `--commit` commits the evidence alone under `purlin: evidence at <sha7>`, never a report file, and never pushes
- RULE-15: The run prints `Updated <p> proofs of <r> features from <n> reports.` before the status, ends on the status, and exits 1 only where a report was not read or a recorded test failed

## Proof

- PROOF-1 (RULE-1): In the sample lab, a pytest junit report written by hand is given with `--from-report`; a `tests` entry whose `run` writes a file `ran.txt` never creates it, and the report's sha256 is the same after the run
- PROOF-2 (RULE-2): A folder holding one JUnit file, one TRX file and one `go test -json` file is given; each case of each is tied, and the evidence holds a result from each format
- PROOF-3 (RULE-3): `--from-report missing.xml` prints `missing.xml: report not read. It does not exist. Run purlin:test to run the tests instead.`, exits 1, and every file under `.purlin/evidence/` reads as before
- PROOF-4 (RULE-3): A `README.md` given as a report prints `README.md: report not read. It is not JUnit XML, TRX or go test -json output. Run purlin:test to run the tests instead.` and exits 1
- PROOF-5 (RULE-4): A child project's suite has `cwd: ".."` and its report names `child/tests/test_a.py`; the case ties to `tests/test_a.py` of the child and its proof is recorded
- PROOF-6 (RULE-5): `login`'s 3 proofs passed at `abc1234`; with no code changed, a report holding the tests of `PROOF-1` and `PROOF-2`, `PROOF-2` failing, leaves `PROOF-1` passed, `PROOF-2` failed and `PROOF-3` passed, carried from `abc1234`
- PROOF-7 (RULE-5): The same after an edit to a file in `login`'s scope is committed: `PROOF-1` and `PROOF-2` take the report's results and `PROOF-3` reads `out of date`
- PROOF-8 (RULE-6): The run of PROOF-6 prints `login: 2 proofs updated, 1 kept from abc1234.`; a feature none of whose tests are in the report has its evidence file byte for byte as before
- PROOF-9 (RULE-7): A report with one passing, one failing and one skipped case for `login` makes `PROOF-1` pass, `PROOF-2` fail and `PROOF-3` missing; a case skipped with `nothing to check: no files` leaves its proof neither missing nor failed
- PROOF-10 (RULE-8): A current section holds `PROOF-5`, an `@ai` proof, passed on `claude-opus-5-5`; after a run whose report passes that test, the new section holds the same entry for `PROOF-5`; with no current section it reads `not run`
- PROOF-11 (RULE-9): At Purlin's own root, a report that passes `security_no_dangerous_patterns`'s tests prints that anchor's `not recorded` line, and its evidence is unchanged
- PROOF-12 (RULE-10): After a recorded run at commit `abc1234`, the section's `commit` names it, `machine` is `platform.node()`, the system is this host's, and `reports` lists `out/core.xml` with the sha256 of that file
- PROOF-13 (RULE-10): The status after a recorded run reads `passed` for the recorded rules, exactly as after `purlin:test` with the same results
- PROOF-14 (RULE-11): With `src/a.py` edited and not committed, the run prints `1 file is not committed, first src/a.py. A sign-off does not take these results. Commit them and run this again.`, records the results with `dirty` true, and `purlin:sign --show` refuses them
- PROOF-15 (RULE-11): With the report `out/core.xml` untracked and nothing else changed, the run records and the section's `dirty` is false
- PROOF-16 (RULE-12): A jest-junit report written with its default settings prints `out/jest.xml: 0 of 4 cases tie to a marked test. Check its test tool's report settings in references/supported_frameworks.md.`
- PROOF-17 (RULE-12): The same tests reported with the four `JEST_JUNIT_*` settings `supported_frameworks.md` names tie and are recorded
- PROOF-18 (RULE-13): Two children each hold `tests/test_api.py` with `test_get`, and pytest's default junit names the case `tests.test_api` / `test_get`; the run prints `tests.test_api::test_get: tied in alpha and beta. Neither records it.`
- PROOF-19 (RULE-13): The same report with `junit_family=xunit1` carries `file`, and each child records its own case
- PROOF-20 (RULE-14): `--ci --from-report out/ --commit` makes one commit, `purlin: evidence at <sha7>`, touching only files under `.purlin/evidence/ci/`, and `git log origin/main..` is what it was plus that commit
- PROOF-21 (RULE-15): A run over 2 reports holding the tests of 9 proofs of 3 features prints `Updated 9 proofs of 3 features from 2 reports.`, ends on the status and exits 0
- PROOF-22 (RULE-15): The same run with one recorded test failing exits 1
- PROOF-23 (RULE-5): A vitest report, a go report and a dotnet TRX report of the fixtures in `dev/fixtures/` each record their feature with the results a `purlin:test` run of the same tests writes @slow
- PROOF-24 (RULE-10): A section recorded from reports goes into the evidence package and `purlin:sign --check` accepts it, the package naming the `reports` it was read from
