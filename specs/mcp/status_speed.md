# Feature: status_speed

> Description: How fast the status is in a large repository, and what may make it fast. The
>   status reads every file's blob id from one read of git's index and hashes only the files
>   git reports changed or untracked, or would now write differently. It keeps the results of `git blame` under
>   `.purlin/runtime/cache/`, keyed by `HEAD`, path and blob id, and after `HEAD` moves forward
>   without a merge blames again only the files the move touched. The cache changes no output, the sign-off
>   never reads it, and `PURLIN_NO_CACHE=1` turns it off, along with a root's reuse of its
>   children's summaries. No time is a rule: the times are measured and reported with each
>   change.
> Scope: scripts/mcp/purlin/status.py, scripts/mcp/purlin/payload.py, scripts/mcp/purlin/fingerprint.py, scripts/mcp/purlin/wording.py, scripts/mcp/purlin/markers.py, scripts/mcp/purlin/nested.py, scripts/mcp/purlin/projects.py, scripts/mcp/purlin/signatures.py, scripts/mcp/purlin/cache.py
> Stack: python/stdlib (hashlib, json, subprocess list-only), git (ls-files -s, check-attr, cat-file, status, log, blame)
> Highest-Rule: 13
> Highest-Proof: 29

## Rules

- RULE-1: The status prints and returns, as text and as the dashboard's data, exactly what Purlin 0.10.4 printed and returned for the same checkout, but for each rule's own line in the text and what this version says of results reused from earlier runs, their count and when each was taken, where no spec writes a number twice, the `tests` setting has not changed since the evidence was written and `.claude/rules/purlin.md` stands as setup writes it
- RULE-2: The fingerprint of every feature is the one Purlin 0.10.4 took for the same working tree, files with CRLF on Windows and files whose committed content git's line-ending settings, attributes or filters would now write differently included, but for the `tests` setting line its `tests` part no longer covers (`evidence` RULE-7); read as a section with no `version` is read, it equals 0.10.4's, so a section 0.10.4 wrote stays current after the upgrade; a status and the run before it take the same one
- RULE-3: A status runs `git ls-files -s` once per project, a project with a sign-off included, and `git hash-object` only on files git reports changed or untracked and files whose committed content git would now write differently
- RULE-4: A status with the cache present prints exactly what a status with `PURLIN_NO_CACHE=1` prints, after any sequence of commits, reverts, merges, edits, checkouts, rebases, amends, `.gitattributes` changes and changes to how much history the clone holds
- RULE-5: The cache lives under `.purlin/runtime/cache/`, which git ignores; deleting it changes no output
- RULE-6: The evidence package and `purlin:sign` never read `.purlin/runtime/cache/`, and a package built with the cache present is byte for byte the package built without it
- RULE-7: After `HEAD` moves forward over commits with one parent each, a status blames again only the test files one of those commits or the working tree changed
- RULE-8: In a checkout with no uncommitted change, and no file RULE-3 hashes, a second status with nothing changed since the first runs no `git blame` and no `git hash-object`
- RULE-9: A cache file that cannot be read, or was written by another Purlin version or by a build of the same version that keeps something else in it, is ignored and written again, with no warning; so is a child's `.purlin/runtime/summary.json`
- RULE-10: With `PURLIN_NO_CACHE=1` a root builds every child's payload and reads no child's `.purlin/runtime/summary.json`
- RULE-11: With git told to trust less of what it knows of a file, `core.trustctime` `false` or `core.checkStat` `minimal`, an uncommitted edit to a scoped or marked test file that keeps the file's size and time still makes the feature's results out of date
- RULE-12: A status writes each cache file under a name no other status uses and then moves it into place, so two statuses at once leave a whole file and nothing beside it
- RULE-13: A status asks git what it would now write only for the files a spec's scope or a marked test names, all of them at once, and never for the other files of the tree; a `.gitattributes` added since the last status, committed or not, is read by the next

## Proof

- PROOF-1 (RULE-1): The text and the payload JSON of the status of the sample lab, the login project and the large fixture, apart from each rule's own line in the text and what this code says of results reused from earlier runs and of a changed `tests` part of a section 0.10.4 wrote, equal the golden captures from 0.10.4 in `dev/fixtures/golden-0.10.4/`
- PROOF-2 (RULE-2): For each feature of the sample lab, the login project, Purlin's own repository and the large fixture, the fingerprint's `spec` and `code` parts, and its `tests` part as a section with no `version` is compared with it, equal the golden capture's, which 0.10.4 took
- PROOF-3 (RULE-2): On Windows, with `core.autocrlf=true`, each feature's fingerprint equals the one taken on Linux at the same commit @env(windows)
- PROOF-4 (RULE-3): Run under a `PATH` whose `git` logs each subcommand, a status of a project signed `2.1.0` with one edited file reads its sign-off, logs `ls-files -s` once and `hash-object` with that one file alone
- PROOF-5 (RULE-4): Over a script of 40 steps on the sample lab (commit, edit a test, edit a spec, `checkout` another branch, `rebase`, `commit --amend` with the same content, add `* text eol=crlf` to `.gitattributes`, delete a test file), the status after each step with the cache equals the status without it
- PROOF-6 (RULE-5): `git check-ignore .purlin/runtime/cache/blame.json` succeeds in a project `purlin:init` set up, and removing the folder leaves the next status's text as it was
- PROOF-7 (RULE-6): In a project signed once, whose cache files hold wrong blame results and a sign-off that does not count, `purlin:sign --show` prints what it prints with no cache, and the package built is byte for byte the same
- PROOF-8 (RULE-7): After a status, a commit that changes one of 20 marked test files, then a status logs `blame` for that file alone
- PROOF-9 (RULE-7): After a status, `git checkout` of an unrelated branch, then a status blames every marked test file again
- PROOF-10 (RULE-8): In the sample lab with nothing uncommitted, after one status, a second status under a `git` that logs each subcommand logs no `blame` and no `hash-object`
- PROOF-11 (RULE-9): A cache file holding `{` is ignored, the status matches the uncached one, and the file is written again
- PROOF-12 (RULE-9): A cache file whose `version` names another Purlin version is ignored
- PROOF-13 (RULE-1): The MCP tool `sync_status` returns the same text as the script for the same checkout
- PROOF-14 (RULE-1): Purlin's own repository at the commit the golden captures name, with `.claude/rules/purlin.md` put in it, its status taken with the code of `signed/0.10.4` and with this code, each as a plugin of the version the project is stamped with, reads the same text and payload, root and dashboard, apart from what this code says of results reused from earlier runs and of a changed `tests` part of a section 0.10.4 wrote
- PROOF-15 (RULE-4): A marker added in an untracked test file appears in the next status with the cache present
- PROOF-16 (RULE-10): In the repository of `dev/monorepo_project.py`, after each child's status, a root status with `PURLIN_NO_CACHE=1` builds the payload of both children
- PROOF-17 (RULE-2): A scoped file and its marked test are committed with CRLF, then `* text=auto` is written to `.gitattributes` and committed; after `--all --test --commit` the status reads `Tests: met` and no `out of date`, and the feature's `code` part equals the sha256 over the path and what `git hash-object` gives
- PROOF-18 (RULE-2): A scoped file is committed, then a clean filter that writes it in capitals is set for it and committed, and git reports nothing changed; the fingerprint a status takes equals the one a run takes
- PROOF-19 (RULE-2): A scoped file is checked out with CRLF under `eol=crlf`, then the line asking for it is taken out of `.gitattributes` and committed, and git reports nothing changed; the fingerprint a status takes equals the one a run takes
- PROOF-20 (RULE-11): With `core.trustctime` `false` and `core.checkStat` `minimal`, one character of a scoped file is replaced by another and its time is put back; the next status reads `Tests: not met`
- PROOF-21 (RULE-4): A proof is reworded after its test last changed, and a status names the test comment to correct; a commit changes the marked test, a second takes the change back, and the next status equals the one with `PURLIN_NO_CACHE=1`, which names none
- PROOF-22 (RULE-4): A branch changes the marked test and then rewords the proof, and a status names the test comment to correct; the main branch makes the same two changes in the other order and merges the branch with `--no-ff`; once the branch is moved forward to that merge, no file changed, the next status equals the one with `PURLIN_NO_CACHE=1`, which names none
- PROOF-23 (RULE-4): In a clone of depth 1 of a project whose proof was reworded after its test last changed, a status names no test comment to correct; after `git fetch --unshallow`, `HEAD` as it was, the next status names it
- PROOF-24 (RULE-4): `git replace --graft` gives `HEAD` no parent, so a test comment to correct is no longer named; the next status equals the one with `PURLIN_NO_CACHE=1`
- PROOF-25 (RULE-9): A cache file of this Purlin version that holds wrong blame results and no `schema` is ignored, and the file is written again with one
- PROOF-26 (RULE-9): A child's summary of this Purlin version, whose key holds no `schema` and whose `met` is changed, is not read: the root's row for the child reads as before
- PROOF-27 (RULE-12): While one status is held between writing its cache file and moving it, a second writes the same cache file whole; both finish, the file reads as JSON and the folder holds no other file
- PROOF-28 (RULE-13): In a project whose `.gitattributes` holds `* text=auto`, with 2 specs scoped to a file each and 30 other files, a status under a `PATH` whose `git` logs each command runs `check-attr` once, given the 2 scoped files and the 2 marked test files alone
- PROOF-29 (RULE-13): In a project with no `.gitattributes`, whose scoped file was committed with CRLF, a status and a run take one fingerprint; `* text=auto` is then written to an uncommitted `.gitattributes`, and the two take one fingerprint again, another than before; both hold too where the list of files is long enough that git is first looked at for any attributes file
