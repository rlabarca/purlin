# Feature: listing

> Description: `purlin:test --list`, what a run would start, starting nothing. An agent reads it
>   to know which tests its change put out of date, and a project whose tests run on other
>   machines reads it as data. It is the run's own selection, made by the run's own code. With
>   `--against <ref>` the answer comes from the files the branch changed instead of from recorded
>   results, so a checkout with no evidence can ask it too.
> Scope: scripts/run/listing.py, scripts/run/purlin_run.py
> Stack: python/stdlib (json, posixpath), git (diff, ls-files, merge-base)
> Highest-Rule: 19
> Highest-Proof: 43

## Rules

- RULE-1: `--list` lists the features and proofs the same command line without `--list` would run, and no other: with no feature named, with features named, with `--all`, and with `--all-projects`
- RULE-5: `--list` writes nothing: no file of the project changes, none under `.purlin/` is made, and no dashboard is built, in this project and in each below it
- RULE-7: `--json` prints one JSON object and nothing else on stdout: `against`, `features`, each with `project`, `name`, `reason`, `proofs` and `left_out`, and `files`, the test files of the listed `proofs`, sorted, each once; a proof is `id`, `tags` and `tests`, each test its `file` and `name`; every path is from the git top folder
- RULE-8: `--list --against <ref>` lists a feature where its spec file, a file under its `> Scope:` or a test file carrying one of its markers differs between the merge base of `HEAD` and `<ref>` and the working tree, uncommitted and untracked files included; a file none of these names, such as a `conftest.py` or a helper outside the scope, is not seen, so a feature it breaks is not listed
- RULE-9: With `--against` an anchor, which covers the whole project, is listed where any file of the project or of a project below it differs, Purlin's own records, the project's settings file and `.claude/rules/purlin.md` apart
- RULE-11: `--against` with no ref compares with the branch this checkout's work joins; where the checkout knows none it prints one line saying there is no branch to compare with, prints no object under `--json`, and exits 1, since the comparison is the whole answer
- RULE-12: `--against` with a ref this clone does not have, or with no merge base, prints the line `purlin:status --links --against` prints for it and exits 1
- RULE-14: `--list` that could answer exits 0 whether or not anything is listed; where the project is not set up or has no test command it prints the line saying so and exits 1; with `--json` such a line goes to stderr and no object is printed
- RULE-15: `--list` beside `--audit`, `--ci`, `--clean`, `--commit`, `--write-tests`, `--settle`, `--sound` or `--from-report`, `--against` beside `--all` or `--feature`, and `--json` or `--against` without `--list`, exit 2 naming the two
- RULE-17: With `--against`, a feature whose tests the `tests` setting runs by another command than the setting of the merge base gives is listed with the reason `test command changed since <sha7>`, and no other feature is listed for a change to the settings file

## Proof

- PROOF-1 (RULE-1): After a run of the features `login` and `export`, `src/login.py` is edited; `--list` names `login` alone, and the `--test` that follows prints `Selected 1 of 2 features: login`
- PROOF-2 (RULE-1): In that checkout with an anchor `house` beside them, `--list --all` names `house` and `login`, and the `--test --all` that follows prints `Ran pytest on 2 features and reused the results of 1.`
- PROOF-3 (RULE-1): With nothing out of date, `--list --feature export` names `export` alone
- PROOF-4 (RULE-1): `--list --feature nope` exits 2 with `purlin: no spec named nope under specs/. Run purlin:status to see the specs this project has.`
- PROOF-5 (RULE-1): In a child project whose commit put its part of the root's anchor `house` out of date, `--list --all` names `house` with its tests in the root, and the `--test --all` that follows prints `Ran the tests of house, an anchor of the root`
- PROOF-11 (RULE-5): In a root with a child, with `--list`, `--list --all`, `--list --all-projects` and `--list --against main`, `git status --porcelain --ignored` and the bytes of every file outside `.git` are as before
- PROOF-13 (RULE-7): For the same `cart`, `--list --json` parses as one object whose one feature has `project`, `name` `cart`, the reason of the plain line, `proofs` holding PROOF-1 with no tag and its test's `file` and `name`, and `left_out` holding PROOF-2 with the tag `slow`
- PROOF-14 (RULE-7): With three features over three test files, one file carrying two features' markers, `files` equals the sorted set of every `file` under `features[].proofs[].tests[]`, each once
- PROOF-15 (RULE-7): Run in the project `services/billing` of a bigger repository, each `file` opens `services/billing/tests/`
- PROOF-16 (RULE-8): On a branch where `src/login.py` changed and was committed, `--list --against main` names `login` alone, its reason `code changed since <the merge base's first 7 characters>`
- PROOF-17 (RULE-8): On a branch that changed `README.md` alone, `--list --against main` lists nothing and exits 0
- PROOF-18 (RULE-8): On a branch with nothing committed, a new untracked `tests/test_extra.py` carrying `login PROOF-2` lists `login` with the reason `tests changed since <sha7>`
- PROOF-19 (RULE-8): An uncommitted edit to `specs/a/export.md` lists `export` with the reason `spec changed since <sha7>`
- PROOF-20 (RULE-8): A file the branch deleted under the glob `src/**/*.py` of a scope lists that feature, and one changed at `src/deep/b.py` lists no feature whose scope is `src/*.py`
- PROOF-21 (RULE-9): On a branch that changed `README.md` alone, a project with the anchor `house` lists `house`; on one that changed only `.purlin/config.json`, `.claude/rules/purlin.md` and files under `.purlin/evidence/`, it lists nothing
- PROOF-24 (RULE-11): In a clone whose `origin/main` is its default branch, `--list --against` answers what `--list --against origin/main` answers
- PROOF-25 (RULE-11): In a checkout with no remote, `--list --against` prints one line saying there is no branch to compare with and exits 1; with `--json` that line is on stderr and stdout is empty
- PROOF-26 (RULE-12): `--list --against origin/nope` prints `origin/nope: not found. Run git fetch.` and exits 1
- PROOF-29 (RULE-14): With no `.purlin/config.json`, `--list` prints `No .purlin/config.json here, so nothing ran. Run purlin:init to write it.` and exits 1; with `--json` that line is on stderr and stdout is empty
- PROOF-30 (RULE-14): With an empty `tests` setting, `--list` prints the suggested setting, asks no question, writes nothing and exits 1
- PROOF-31 (RULE-15): `--list --commit` exits 2 with `purlin: --list starts nothing and writes nothing; it cannot run with --commit.`
- PROOF-32 (RULE-15): `--list --against main --all` exits 2 with `purlin: --against lists what the branch changed; it cannot run with --all.`, and `--test --json` exits 2 with `purlin: --json goes with --list.`
- PROOF-36 (RULE-17): On a branch whose only change gives the pytest suite's `run` ` -v`, `--list --against main` lists every feature with the reason `test command changed since <sha7>`; on one that only renames the suite and adds a suite for other files, it lists nothing
- PROOF-39 (RULE-8): On a branch that changed only `tests/conftest.py`, outside every scope and carrying no marker, `--list --against main` lists nothing
