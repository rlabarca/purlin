# Feature: listing

> Description: `purlin:test --list`, what a run would start, starting nothing. An agent reads it
>   to know which tests its change put out of date, and a project whose tests run on other
>   machines reads it as data. It is the run's own selection, made by the run's own code. With
>   `--against <ref>` the answer comes from the files the branch changed instead of from recorded
>   results, so a checkout with no evidence can ask it too.
> Scope: scripts/run/listing.py, scripts/run/purlin_run.py
> Stack: python/stdlib (json, posixpath), git (diff, ls-files, merge-base)
> Highest-Rule: 15
> Highest-Proof: 33

## Rules

- RULE-1: `--list` lists the features the same command line without `--list` would run, and no other: with no feature named, with features named, and with `--all`
- RULE-2: Each listed feature is one line, `<feature>: <reason>. <PROOF-N>[, <PROOF-M>...] in <file>[, <file>...].`, its reason in the words the run gives, each path from the git top folder, a proof's tags after it as `@slow`, `@ai` or `@env(<os>)`, and over 10 proofs of the same files as the first 10 `and <n> more`
- RULE-3: The last line counts what is listed and says that nothing was run: `Listed <n> of <m> features: <p> proofs in <f> test files. Nothing was run. Run <command> to run them.`, and with nothing listed `Listed 0 of <m> features. Nothing was run.`
- RULE-4: `--list` starts no test, no AI proof and no audit
- RULE-5: `--list` writes nothing: no file of the project changes, none under `.purlin/` is made, and no dashboard is built, in this project and in each below it
- RULE-6: A slow proof the run would leave out is not listed as a proof that starts; the line a run prints for it, `Left out <n> slow proofs: ...`, names it
- RULE-7: `--json` prints one JSON object and nothing else on stdout: `against`, `features`, each with `project`, `name`, `reason`, `proofs` and `left_out`, and `files`, the test files of the listed `proofs`, sorted, each once; a proof is `id`, `tags` and `tests`, each test its `file` and `name`; every path is from the git top folder
- RULE-8: `--list --against <ref>` lists a feature where its spec file, a file under its `> Scope:` or a test file carrying one of its markers differs between the merge base of `HEAD` and `<ref>` and the working tree, uncommitted and untracked files included, and no other feature
- RULE-9: With `--against` an anchor, which covers the whole project, is listed where any file of the project or of a project below it differs, Purlin's own records and the project's settings file apart
- RULE-10: `--list --against` reads no evidence, takes no fingerprint and starts no `git blame`, `git log` or `git hash-object` and no network call
- RULE-11: `--against` with no ref compares with the branch this checkout's work joins; where the checkout knows none it prints one line saying there is no branch to compare with, and exits 0
- RULE-12: `--against` with a ref this clone does not have, or with no merge base, prints the line `purlin:status --links --against` prints for it and exits 1
- RULE-13: `--list --all-projects` answers for each project below, deepest first, then for this one, in one call, each feature of a project below named `<project>:<feature>`; with `--against` every project is compared with one merge base
- RULE-14: `--list` exits 0 whether or not anything is listed; where `purlin:test` would stop before any test it prints that line and exits 1; with `--json` such a line goes to stderr and no object is printed
- RULE-15: `--list` beside `--audit`, `--ci`, `--clean`, `--commit`, `--write-tests`, `--settle`, `--sound` or `--from-report`, `--against` beside `--all` or `--feature`, and `--json` or `--against` without `--list`, exit 2 naming the two

## Proof

- PROOF-1 (RULE-1): After a run of the features `login` and `export`, `src/login.py` is edited; `--list` names `login` alone, and the `--test` that follows prints `Selected 1 of 2 features: login`
- PROOF-2 (RULE-1): In that checkout with an anchor `house` beside them, `--list --all` names `house` and `login`, and the `--test --all` that follows prints `Ran pytest on 2 features and carried 1 forward.`
- PROOF-3 (RULE-1): With nothing out of date, `--list --feature export` names `export` alone
- PROOF-4 (RULE-1): `--list --feature nope` exits 2 with `purlin: no spec named nope under specs/. Run purlin:status to see the specs this project has.`
- PROOF-5 (RULE-1): In a child project whose commit put its part of the root's anchor `house` out of date, `--list --all` names `house` with its tests in the root, and the `--test --all` that follows prints `Ran the tests of house, an anchor of the root`
- PROOF-6 (RULE-2): After `src/login.py` changes, the line reads `login: code changed since <sha7>. PROOF-1, PROOF-2 in tests/test_login.py.`, `<sha7>` the commit its evidence names
- PROOF-7 (RULE-2): A feature that was never run and has one test, for its slow proof, reads `<feature>: no run on <System> yet. PROOF-2 @slow in tests/test_cart.py.` under `--list --all`
- PROOF-33 (RULE-2): A feature with 12 proofs in `tests/test_big.py` names PROOF-1 to PROOF-10, then `and 2 more in tests/test_big.py.`
- PROOF-8 (RULE-3): With `login` of 2 proofs in one test file out of date beside `export`, the last line reads `Listed 1 of 2 features: 2 proofs in 1 test file. Nothing was run. Run purlin:test to run them.`
- PROOF-9 (RULE-3): With nothing out of date, `--list` prints the line a run prints, opening `Nothing to run:`, then `Listed 0 of 2 features. Nothing was run.`, and exits 0
- PROOF-10 (RULE-4): In a project whose suite's command writes `ran.txt` and whose spec holds an AI proof, `--list --all` lists the AI proof and creates no `ran.txt`, and the AI proof's test is never started
- PROOF-11 (RULE-5): In a root with a child, with `--list`, `--list --all`, `--list --all-projects` and `--list --against main`, `git status --porcelain --ignored` and the bytes of every file outside `.git` are as before
- PROOF-12 (RULE-6): `cart`, never run, has PROOF-1 and a slow PROOF-2, each with a test; `--list` reads `PROOF-1 in tests/test_cart.py.` on its line and prints `Left out 1 slow proof: cart PROOF-2. purlin:test --all runs it when it is due.`
- PROOF-13 (RULE-7): For the same `cart`, `--list --json` parses as one object whose one feature has `project`, `name` `cart`, the reason of the plain line, `proofs` holding PROOF-1 with no tag and its test's `file` and `name`, and `left_out` holding PROOF-2 with the tag `slow`
- PROOF-14 (RULE-7): With three features over three test files, one file carrying two features' markers, `files` equals the sorted set of every `file` under `features[].proofs[].tests[]`, each once
- PROOF-15 (RULE-7): Run in the project `services/billing` of a bigger repository, each `file` opens `services/billing/tests/`
- PROOF-16 (RULE-8): On a branch where `src/login.py` changed and was committed, `--list --against main` names `login` alone, its reason `code changed since <the merge base's first 7 characters>`
- PROOF-17 (RULE-8): On a branch that changed `README.md` alone, `--list --against main` lists nothing and exits 0
- PROOF-18 (RULE-8): On a branch with nothing committed, a new untracked `tests/test_extra.py` carrying `login PROOF-2` lists `login` with the reason `tests changed since <sha7>`
- PROOF-19 (RULE-8): An uncommitted edit to `specs/a/export.md` lists `export` with the reason `spec changed since <sha7>`
- PROOF-20 (RULE-8): A file the branch deleted under the glob `src/**/*.py` of a scope lists that feature, and one changed at `src/deep/b.py` lists no feature whose scope is `src/*.py`
- PROOF-21 (RULE-9): On a branch that changed `README.md` alone, a project with the anchor `house` lists `house`; on one that changed only `.purlin/config.json` and files under `.purlin/evidence/`, it lists nothing
- PROOF-22 (RULE-10): Under a `PATH` whose `git` logs each subcommand, `--list --against main` logs no `blame`, `log`, `fetch`, `ls-remote` or `hash-object`
- PROOF-23 (RULE-10): With `.purlin/evidence/local/login.json` holding text that is not JSON, `--list --against main` answers as it does with the file taken away
- PROOF-24 (RULE-11): In a clone whose `origin/main` is its default branch, `--list --against` answers what `--list --against origin/main` answers
- PROOF-25 (RULE-11): In a checkout with no remote, `--list --against` prints `No branch to compare with: this checkout knows no default branch. Nothing was listed. Run purlin:test --list --against <ref>.` and exits 0
- PROOF-26 (RULE-12): `--list --against origin/nope` prints `origin/nope: not found. Run git fetch.` and exits 1
- PROOF-27 (RULE-13): At a root with the projects `a` and `b`, with a file of `b`'s feature `beta` changed on the branch, `--list --all-projects --against main` names `b:beta`, its paths opening with `b`'s folder, and the root's anchor, which covers that file, and nothing else
- PROOF-28 (RULE-13): For those projects, never run, `--list --all-projects` names the features of `a` and `b` before the root's, and its last line counts the features of all three
- PROOF-29 (RULE-14): With no `.purlin/config.json`, `--list` prints `No .purlin/config.json here, so nothing ran. Run purlin:init to write it.` and exits 1; with `--json` that line is on stderr and stdout is empty
- PROOF-30 (RULE-14): With an empty `tests` setting, `--list` prints the suggested setting, asks no question, writes nothing and exits 1
- PROOF-31 (RULE-15): `--list --commit` exits 2 with `purlin: --list starts nothing and writes nothing; it cannot run with --commit.`
- PROOF-32 (RULE-15): `--list --against main --all` exits 2 with `purlin: --against lists what the branch changed; it cannot run with --all.`, and `--test --json` exits 2 with `purlin: --json goes with --list.`
