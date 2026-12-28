Findings from review of the "faster status" slice of `/Users/richlabarca/LocalCode/purlin-wt/pr16`, most severe first. CONFIRMED means I reproduced it in throwaway repos using the PR's scripts and 0.10.4's. The PR checkout is unmodified.

## Findings

**1. HIGH, CONFIRMED: status and run fingerprint the same clean file differently, so evidence can never become current.** `fingerprint.py:113-140` (`blob_ids`), `:180` (`_clean_index`)
- **Defect:** inside a status snapshot, `blob_ids` returns the index blob id. Outside one, where the run writes its fingerprint, it uses `git hash-object`, which applies clean filters. The comment "that is what `hash-object` would answer" is false for files that were never normalized.
- **Scenario:** `src/app.py` is committed with CRLF, then `* text=auto` is added to `.gitattributes`, or `core.autocrlf=true` is set. `git status` is clean.
  - `--all --test --commit` passes, then prints `0 of 2` and `out of date: code changed since <the commit just run>`. Every re-run repeats this.
  - 0.10.4 reads `2 of 2`.
  - 0.10.4 evidence also goes out of date on upgrade, which breaks RULE-1 and RULE-2.
- **Who is hit:** any repo with un-renormalized CRLF files. By reading, any other clean filter whose output differs from the index blob would do the same.
- **Fix:** use one answer in both contexts. Take the index id only where the file's `git ls-files --eol` and attributes show no conversion or filter, and hash the rest. Add this case as a proof.

**2. HIGH, CONFIRMED (documented design, but unsound): a run command that no longer runs the tests still reads "met", and the hand-off never runs it.** `fingerprint.py:709` (`tests_hash`), `:903` (`carry_plan`)
- **Scenario:** `run` changes to `pytest -k nothing_matches` and is committed.
  - Status reads `Tests: met`.
  - `--all --test --commit` prints `Ran nothing on 0 features and carried 1 forward`, commits fresh evidence and offers `purlin:sign`.
  - `--test --feature app` shows both proofs as `evidence missing`.
- **Other cases it hides:** a new interpreter, a dropped `--strict` or `-W error`, a changed `cwd`, a different environment file.
- **Exception:** anchors always run, so a project with an anchor is partly protected.
- **Current mitigation:** one sentence in `evidence_format.md`, and the 0.10.4 notice is removed.
- **Fix:** store the settings hash beside the fingerprint. Keep cells current if you wish, but make `carry_plan` refuse to carry when the hash differs, and print one status line.

**3. MEDIUM, CONFIRMED: status can read "met" over changed code when git's stat check misses the edit.** `fingerprint.py:113-140`
- **Scenario:** `core.trustctime=false` and `core.checkStat=minimal`, then a same-size edit with its mtime preserved (`return 1` to `return 9`). The new status says `Tests: met`; 0.10.4 says `not met`. A bare run does select the feature, so status and run disagree.
- **Limits:** this needs non-default git settings. 0.10.4 already had the exposure for anchors, and the PR extends it to features.
- **Fix:** hash directly when either setting is on, or state the limit in RULE-2.

**4. MEDIUM, CONFIRMED: the blame cache returns wrong blame after a forward move, breaking RULE-4.** `cache.py:166-188`
- `_touched` compares the two endpoint trees, not the history between them. I got three cached/uncached differences:
  - **Change and revert between two statuses:** the cache keeps a false "test comment to correct" warning.
  - **`merge --no-ff` of a branch with the same test change cherry-picked:** the same false warning.
  - **`git fetch --unshallow` with the same `HEAD`:** the cache hides a real "test comment to correct" warning.
- This affects warnings and `Left to do`, not whether evidence is current.
- **Fix:** collect touched paths with `git log -m --name-only before..HEAD`, drop everything when the range has a merge, and add the `shallow` file and replace refs to the key.

**5. MEDIUM, read only: a cached sign-off keeps counting after its GPG key stops verifying.** `cache.py:246`, `signatures.py:201`
- The key is `HEAD`, tags and package index entries. `_all_count` covers "may count later" but not the reverse. If a GPG key is revoked or removed, `git verify-commit` fails, yet status still reads `signed` until `HEAD` or a tag moves.
- SSH signatures are unaffected, because `check-novalidate` reads no keyring. `gpg` is not installed here, so I could not run it.
- **Fix:** do not cache non-SSH verdicts.

**6. LOW, CONFIRMED: RULE-3 is false once a sign-off exists.** `cache.py:251`
- `_signoff_key` runs a second `git ls-files -s`. I logged both calls with a `.signoffs` folder committed.
- **Fix:** take those entries from `fingerprint._index`.

**7. LOW, read only: the cache's version guard does not separate this code from 0.10.4.** `cache.py:74`, `nested.py` `cache_key`
- `VERSION` is still `0.10.4` at the PR head, so child summaries written by real 0.10.4 are reused by this code until the bump.
- **Fix:** key on a cache schema number too.

**8. LOW, read only: a fixed `.tmp` name for cache writes.** `cache.py:85`
- Two statuses in one worktree can write the same temporary file. Twelve rounds of six parallel statuses produced no corruption, and unparsable JSON is ignored.
- **Fix:** use `tempfile.mkstemp` in the same folder.

## Tests weaker than their proof sentence

- **PROOF-5:** status runs after every single step, so no multi-commit move is tested. That is why finding 4 passes. It has no merge or shallow case.
- **PROOF-7:** the sentence says `purlin:sign --show`, but the test calls `package.build`. It corrupts only `blame.json`, never `signoffs.json`, the file that matters for a sign-off.
- **PROOF-3:** it covers only files already LF in the index, so it cannot see finding 1.
- **PROOF-4:** "`ls-files -s` once" is asserted on one fixture. It misses finding 6, so that fixture evidently never reaches the sign-off cache.
- **PROOF-306 (states):** it adds only a harmless ` -v`, never a command that stops running tests.

## Looked for and found sound

- **Number written twice:** I tried a proof doubled across two rules, a doubled rule, and a doubled proof naming a third rule. Only the touched rules read `failed`, on both lines' rules. Others read `out of date` through the normal spec change.
- **0.10.4 comparison:** a section without `version` needs the legacy `tests` hash. Removing `version` from a new section makes it out of date where a `tests` setting exists.
- **Index edge cases (by reading):** assume-unchanged, skip-worktree, unmerged, symlink and submodule entries go to hashing for feature fingerprints. Intent-to-add files are reported modified by git.
- **Parallel worktrees:** the cache is per worktree, under each project root.
- **Growth:** `blame.json` keeps only current files and `signoffs.json` one key.
- **Small repos:** 35 git calls against 41 before; eight statuses took 3.1-3.2 s against 3.6-3.9 s. One small ignored cache file and no new warning.