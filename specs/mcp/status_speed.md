# Feature: status_speed

> Description: How fast the status is in a large repository, and what may make it fast. The
>   status reads every file's blob id from one read of git's index and hashes only the files
>   git reports changed or untracked. It keeps the results of `git blame` under
>   `.purlin/runtime/cache/`, keyed by `HEAD`, path and blob id, and after `HEAD` moves forward
>   blames again only the files the move touched. The cache changes no output, the sign-off
>   never reads it, and `PURLIN_NO_CACHE=1` turns it off, along with a root's reuse of its
>   children's summaries. No time is a rule: the times are measured and reported with each
>   change.
> Scope: scripts/mcp/purlin/status.py, scripts/mcp/purlin/payload.py, scripts/mcp/purlin/fingerprint.py, scripts/mcp/purlin/wording.py, scripts/mcp/purlin/markers.py, scripts/mcp/purlin/nested.py, scripts/mcp/purlin/projects.py, scripts/mcp/purlin/signatures.py, scripts/mcp/purlin/cache.py
> Stack: python/stdlib (hashlib, json, subprocess list-only), git (ls-files -s, status, diff, blame)
> Highest-Rule: 10
> Highest-Proof: 16

## Rules

- RULE-1: The status prints and returns, as text and as the dashboard's data, exactly what Purlin 0.10.4 printed and returned for the same checkout, but for the `carried_at` time the dashboard's data adds to a kept result, where no spec writes a number twice and the `tests` setting has not changed since the evidence was written
- RULE-2: The fingerprint of every feature is the one Purlin 0.10.4 took for the same working tree, files with CRLF on Windows included, but for the `tests` setting line its `tests` part no longer covers (`evidence` RULE-7); read as a section with no `version` is read, it equals 0.10.4's, so a section 0.10.4 wrote stays current after the upgrade
- RULE-3: A status runs `git ls-files -s` once per project, and `git hash-object` only on files git reports changed or untracked
- RULE-4: A status with the cache present prints exactly what a status with `PURLIN_NO_CACHE=1` prints, after any sequence of commits, edits, checkouts, rebases, amends and `.gitattributes` changes
- RULE-5: The cache lives under `.purlin/runtime/cache/`, which git ignores; deleting it changes no output
- RULE-6: The evidence package and `purlin:sign` never read `.purlin/runtime/cache/`, and a package built with the cache present is byte for byte the package built without it
- RULE-7: After `HEAD` moves forward, a status blames again only the test files the move or the working tree changed
- RULE-8: In a checkout with no uncommitted change, a second status with nothing changed since the first runs no `git blame` and no `git hash-object`
- RULE-9: A cache file that cannot be read, or was written by another Purlin version, is ignored and written again, with no warning
- RULE-10: With `PURLIN_NO_CACHE=1` a root builds every child's payload and reads no child's `.purlin/runtime/summary.json`

## Proof

- PROOF-1 (RULE-1): The text and the payload JSON of the status of the sample lab, the login project and the large fixture equal the golden captures from 0.10.4 in `dev/fixtures/golden-0.10.4/`
- PROOF-2 (RULE-2): For each feature of the sample lab, the login project, Purlin's own repository and the large fixture, the fingerprint's `spec` and `code` parts, and its `tests` part as a section with no `version` is compared with it, equal the golden capture's, which 0.10.4 took
- PROOF-3 (RULE-2): On Windows, with `core.autocrlf=true`, each feature's fingerprint equals the one taken on Linux at the same commit @env(windows)
- PROOF-4 (RULE-3): Run under a `PATH` whose `git` logs each subcommand, a status of the sample lab with one edited file logs `ls-files -s` once and `hash-object` with that one file alone
- PROOF-5 (RULE-4): Over a script of 40 steps on the sample lab (commit, edit a test, edit a spec, `checkout` another branch, `rebase`, `commit --amend` with the same content, add `* text eol=crlf` to `.gitattributes`, delete a test file), the status after each step with the cache equals the status without it
- PROOF-6 (RULE-5): `git check-ignore .purlin/runtime/cache/blame.json` succeeds in a project `purlin:init` set up, and removing the folder leaves the next status's text as it was
- PROOF-7 (RULE-6): With a cache file filled with wrong blame results, `purlin:sign --show` builds the same package bytes as with no cache
- PROOF-8 (RULE-7): After a status, a commit that changes one of 20 marked test files, then a status logs `blame` for that file alone
- PROOF-9 (RULE-7): After a status, `git checkout` of an unrelated branch, then a status blames every marked test file again
- PROOF-10 (RULE-8): In the sample lab with nothing uncommitted, after one status, a second status under a `git` that logs each subcommand logs no `blame` and no `hash-object`
- PROOF-11 (RULE-9): A cache file holding `{` is ignored, the status matches the uncached one, and the file is written again
- PROOF-12 (RULE-9): A cache file whose `version` names another Purlin version is ignored
- PROOF-13 (RULE-1): The MCP tool `sync_status` returns the same text as the script for the same checkout
- PROOF-14 (RULE-1): Purlin's own repository at the commit the golden captures name, its status taken with the code of `signed/0.10.4` and with this code, each with the project stamped at its own version, reads the same text and payload, root and dashboard, apart from the version and the payload's `carried_at`, which this code adds
- PROOF-15 (RULE-4): A marker added in an untracked test file appears in the next status with the cache present
- PROOF-16 (RULE-10): In the repository of `dev/monorepo_project.py`, after each child's status, a root status with `PURLIN_NO_CACHE=1` builds the payload of both children
