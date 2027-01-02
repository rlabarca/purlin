# Feature: status_speed

> Description: How fast the status is in a large repository, and what may make it fast. The
>   status reads every file's blob id from one read of git's index and hashes only the files
>   git reports changed or untracked, or would now write differently. It keeps the results of `git blame` under
>   `.purlin/runtime/cache/`, keyed by `HEAD`, path and blob id, and after `HEAD` moves forward
>   without a merge blames again only the files the move touched. The cache changes no output, the sign-off
>   never reads it, and `PURLIN_NO_CACHE=1` turns it off, along with a root's reuse of its
>   children's summaries. No time is a rule: what a status asks git for is, and it is what the
>   time of a large repository goes to.
> Scope: scripts/mcp/purlin/status.py, scripts/mcp/purlin/payload.py, scripts/mcp/purlin/fingerprint.py, scripts/mcp/purlin/wording.py, scripts/mcp/purlin/markers.py, scripts/mcp/purlin/nested.py, scripts/mcp/purlin/projects.py, scripts/mcp/purlin/signatures.py, scripts/mcp/purlin/cache.py
> Stack: python/stdlib (hashlib, json, subprocess list-only), git (ls-files -s, check-attr, cat-file, status, log, blame)
> Highest-Rule: 13
> Highest-Proof: 29

## Rules

- RULE-2: The fingerprint of every feature is the one Purlin 0.10.4 took for the same working tree, files with CRLF on Windows and files whose committed content git's line-ending settings, attributes or filters would now write differently included, but for the `tests` setting line its `tests` part no longer covers (`evidence` RULE-7); read as a section with no `version` is read, it equals 0.10.4's, so a section 0.10.4 wrote stays current after the upgrade; a status and the run before it take the same one
- RULE-3: A status runs `git ls-files -s` once per project, a project with a sign-off included, and `git hash-object` only on files git reports changed or untracked and files whose committed content git would now write differently
- RULE-4: The cache changes no answer: a status with it present prints exactly what a status with `PURLIN_NO_CACHE=1` prints, after any sequence of commits, reverts, merges, edits, checkouts, rebases, amends, `.gitattributes` changes and changes to how much history the clone holds, and where a cache file cannot be read or another build wrote it; and a sign-off never reads it
- RULE-11: With git told to trust less of what it knows of a file, `core.trustctime` `false` or `core.checkStat` `minimal`, an uncommitted edit to a scoped or marked test file that keeps the file's size and time still makes the feature's results out of date

## Proof

- PROOF-2 (RULE-2): For each feature of the sample lab, the login project, Purlin's own repository and the large fixture, the fingerprint's `spec` and `code` parts, and its `tests` part as a section with no `version` is compared with it, equal the golden capture's, which 0.10.4 took
- PROOF-3 (RULE-2): On Windows, with `core.autocrlf=true`, each feature's fingerprint equals the one taken on Linux at the same commit @env(windows)
- PROOF-4 (RULE-3): Run under a `PATH` whose `git` logs each subcommand, a status of a project signed `2.1.0` with one edited file reads its sign-off, logs `ls-files -s` once and `hash-object` with that one file alone
- PROOF-5 (RULE-4): Over a script of 40 steps on the sample lab (commit, edit a test, edit a spec, `checkout` another branch, `rebase`, `commit --amend` with the same content, add `* text eol=crlf` to `.gitattributes`, delete a test file), the status after each step with the cache equals the status without it
- PROOF-15 (RULE-4): A marker added in an untracked test file appears in the next status with the cache present
- PROOF-17 (RULE-2): A scoped file and its marked test are committed with CRLF, then `* text=auto` is written to `.gitattributes` and committed; after `--all --test --commit` the status reads `Tests: met` and no `out of date`, and the feature's `code` part equals the sha256 over the path and what `git hash-object` gives
- PROOF-18 (RULE-2): A scoped file is committed, then a clean filter that writes it in capitals is set for it and committed, and git reports nothing changed; the fingerprint a status takes equals the one a run takes
- PROOF-19 (RULE-2): A scoped file is checked out with CRLF under `eol=crlf`, then the line asking for it is taken out of `.gitattributes` and committed, and git reports nothing changed; the fingerprint a status takes equals the one a run takes
- PROOF-20 (RULE-11): With `core.trustctime` `false` and `core.checkStat` `minimal`, one character of a scoped file is replaced by another and its time is put back; the next status reads `Tests: not met`
- PROOF-21 (RULE-4): A proof is reworded after its test last changed, and a status names the test comment to correct; a commit changes the marked test, a second takes the change back, and the next status equals the one with `PURLIN_NO_CACHE=1`, which names none
- PROOF-22 (RULE-4): A branch changes the marked test and then rewords the proof, and a status names the test comment to correct; the main branch makes the same two changes in the other order and merges the branch with `--no-ff`; once the branch is moved forward to that merge, no file changed, the next status equals the one with `PURLIN_NO_CACHE=1`, which names none
- PROOF-23 (RULE-4): In a clone of depth 1 of a project whose proof was reworded after its test last changed, a status names no test comment to correct; after `git fetch --unshallow`, `HEAD` as it was, the next status names it
- PROOF-24 (RULE-4): `git replace --graft` gives `HEAD` no parent, so a test comment to correct is no longer named; the next status equals the one with `PURLIN_NO_CACHE=1`
