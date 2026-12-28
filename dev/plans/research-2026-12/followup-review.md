Reviewed at `e322b846b`, running `git archive` copies of both branches in throwaway repositories. I did not run the test suite.

## (a) Earlier findings

**Intake, collisions and links**

| # | Finding | Now | How checked |
|---|---|---|---|
| 1 | Hook corrupts commit | Fixed | `commit -am` and a linked worktree: commits intact |
| 2 | Stale report passes | **Partly** | Original scenario refused; see B1 |
| 3 | `origin/main` hard-coded | **Partly** | No remote exits 0; see B4 |
| 4 | Markers left behind | **Partly** | Both original scenarios move them; see B2 |
| 5 | Squash-merged number taken | Fixed | Ran |
| 6 | Dirty run becomes clean | Fixed | Proof read `not run`; `--all` reran it |
| 7 | `--all` slow | Fixed | 0.24 s on Purlin with nothing to move; not timed with moves |
| 8 | `timeout` missing on macOS | Fixed | `--next` fetches itself; see B5 |
| 9 | `worktree prune` | Fixed | Read |
| 10 | Truncated report skipped | Fixed | Named, exit 1 |
| 11 | Old duplicate moved | Fixed | Ran |
| 12 | Valid reports rejected | Fixed | Read |
| 13, 14 | Links cost; docs contradiction | Fixed | Read |

**Status**

| # | Finding | Now | How checked |
|---|---|---|---|
| 1 | CRLF mismatch | Fixed | `2 of 2`, stays current |
| 2 | Changed command carried | Fixed at `--all` | It reran and read `0 of 2`; see B7 |
| 3 | `trustctime` | Fixed | Ran |
| 4–8 | Blame, GPG, index, schema, temp file | Fixed | Read |

## (b) New or remaining defects

**B1. HIGH, CONFIRMED: a stale report can still end in `Tests: met` and the offer to sign.** `intake.py:230,264`
- **Copied file:** a report with no timestamp uses the file's mtime. Tests pass, the code is broken and committed, then the report is copied or downloaded. It records 2 passes, and `--all --commit` carries them.
- **Zone-less UTC time:** on a New York machine, a report 2 h older than the breaking commit was recorded because its file was new. The docs admit the zone skew, but not the mtime case.
- **Discarded edit:** a report taken over an uncommitted fix that is then discarded is recorded clean. This is not documented.
- **Fix:** refuse a report with no timestamp, use the earlier zone reading, and have `--all` rerun sections that carry `reports`.

**B2. HIGH, CONFIRMED: the "proof left without its rule" advice makes a test count for the wrong rule.** `renumber.py:147`
- Both branches add `RULE-3` with different text and the same `PROOF-3` line. The message says "Give the proof a new number".
- I did that. The rerun exited 0 with "0 test comments", leaving the test on `PROOF-3`.
- After the merge, `--links` reports no problem, and the other branch's untested `RULE-3` reads as passing on my test.
- **Fix:** move the proof and this branch's comments automatically, or name each comment to change.

**B3. HIGH, CONFIRMED: the age check refuses honest reports, and one message leads into the refusal.** `intake.py:116,459`
- `DIRTY_ONE` says "Commit them and run this again". Doing so is refused, because the report now predates the commit.
- A README-only commit, `--amend -m` and a merge commit also refuse it. `code_commit` reads the whole repository, so by reading, a commit in one of 18 projects refuses reports for the other 17. That is R2's wasted run.
- **Fix:** compare per feature, using the newest commit touching its fingerprint files. Change the text to "Commit them, run the tests again, then record".

**B4. HIGH, CONFIRMED: the step before every spec commit stops ordinary small repositories.** `collisions.py:93`
- It exits 1 where a remote is added but nothing is pushed, the default branch is `trunk`, or the remote is not named `origin`. The skill then says **Stop and ask**.
- The suggested `git fetch` helped in none of the three.
- **Fix:** exit 0 where no default branch can be determined. Fail only for an explicit ref or a set `base`.

**B5. MEDIUM, CONFIRMED: `--next` fetches the wrong remote.** `renumber.py:1183`
- With `base: upstream/main` and `origin` a fork, it returned `RULE-3` although `upstream/main` already held it.
- With an unreachable remote, every spec edit waits 10.2 s, silently.
- **Fix:** fetch the remote that `base` names. Skip the fetch where one just failed or the refs are fresh.

**B6. MEDIUM, CONFIRMED: a bare `--against` with no remote hides real link problems.** `purlin_status.py:384,427`
- With a marker naming `PROOF-99`, `--links` exits 1 and `--links --against` exits 0. `purlin:status --against` prints no status at all.
- **Fix:** run the normal check and skip only the comparison.

**B7. MEDIUM, CONFIRMED: `--list` misreports a changed command.** `listing.py:181,331`
- `--list --all` says "its results are not all passes" when they all pass.
- `--list --against` lists nothing for the settings change, though `--all` reruns the feature.
- **Fix:** add a "test command changed" reason, and compare each feature's command with the merge base.

**B8. MEDIUM, CONFIRMED: `--list --against` misses a deleted test file.** `listing.py:352`
- `git rm tests/test_app.py` leaves the feature with no tests, yet 0 of 1 is listed. It is documented, but it is exactly the case that fails at the merge. `conftest.py` edits are also missed.
- **Fix:** read deleted files' markers from the merge base.

**B9. LOW, CONFIRMED: claims burn numbers with no way back.** `renumber.py:1065,1269`
- Asking twice gives `RULE-3`, then `RULE-4`. A mistyped `--rules 500` moves the next number to 504 for 14 days.
- **Fix:** let the same worktree get its own unused claim back.

**B10. LOW, CONFIRMED: `--list --against` exits 0 with an empty list where the remote's default branch is unknown.** `listing.py:475`
- `--links` and `renumber.py` exit 1 there. A CI job reading the JSON would run nothing.

**Tried and sound:**
- **Claims:** 8 parallel `--next` calls, a killed lock holder, a corrupt claims file and a read-only git folder.
- **Older-plugin guard:** malformed and pre-release versions.
- **Command hash:** a symlinked path.

## (c) R1: one project, no remote

| Step | `scale-three` | Follow-up |
|---|---|---|
| Status | 0.47 s | 0.48 s, same output |
| `--test` / `--clean` | 0.98 / 0.65 s | 1.00 / 0.66 s, same output |
| `--list` | Usage error, exit 2 | 2 lines, exit 0, 0.43 s |
| `--next` twice | `RULE-3`, `RULE-3`; 0.09 s | `RULE-3`, **`RULE-4`**; 0.12 s |
| `--all --against --yes` | Usage error, exit 2 | 1 line, exit 0, 0.11 s |
| `--all --against origin/main --yes` | Exit 1 | Exit 1 |
| Files | Evidence, runtime | Also `.git/purlin/numbers.json` and `.lock`; a `command` field in evidence |

- **New line:** the "no remote, nothing was compared" line now appears before every spec commit. It should be silent.
- **Large repositories:** with 40,000 files, status takes 1.01 s against 0.81 s, and 1.12 s against 0.79 s with `text=auto`.

## (d) R3 cuts

- **Three "no branch" messages:** `NO_REMOTE`, `NO_DEFAULT` and `NO_BRANCH`, with two exit codes. Keep one message and one rule.
- **`--against` has three meanings:** move numbers, filter old problems, or list changed features. For the last, `--list --changed` reads better.
- **`--no-fetch`:** drop it once the fetch is cheap. No skill uses it.
- **Status after a command change:** it says results must be "on this version of the code", though the code did not change. Say the test command changed.
- **"Nothing is recorded":** odd as the first line of a plain status. Move it to commands that record. "Update the plugin" gives no command.
- **`Run purlin:test with each name to run them`:** not a runnable command. Print the names.

## (e) Weak proofs

- **`report_intake` PROOF-28:** sets each file's mtime 1 s after the report was taken, so a copied or downloaded report (B1) is never tested.
- **`renumber` PROOF-77:** checks only the refusal. Nobody follows its advice (B2).
- **`listing` PROOF-2:** changes only a source file, so the wrong reason in B7 passes.
- **`links` PROOF-34:** asserts B6's hidden bad marker as correct behaviour.
- **`skill_spec` PROOF-67 and PROOF-68:** check text in the skill, not behaviour in a fresh or `trunk` repository.

## (f) Biggest remaining risks

1. A copied or downloaded report still turns broken code into evidence that `purlin:test --all` carries and offers for signing.
2. The age check refuses honest reports after any commit in the repository, so parallel projects rerun more tests, not fewer.
3. A small repository that is unpushed, or not on `main` or `master`, is stopped at every spec commit by a message whose first remedy does not work.