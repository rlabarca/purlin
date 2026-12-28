# Would the musts design improve Purlin's own development?

**Verdict.** Workflow improves, performance improves slightly, and chances of success stay about the same. Only 77 of the 182 rules added since 0.10.4 (42%) would have been musts, and I estimate 7 to 13% less output per build lane. In 50 known defects, no rule that would be cut had stopped one, but the new checks would not have stopped them either.

**Limit.** The transcripts cover only 28 December, 09:25 to 18:11, not two weeks: 33 files, six of them build lanes.

## 1. Work since `b0f401334` (measured)

Counted at `a681cb31a`, with `followup-b` and `followup-c` merged: 165 non-merge commits, 10 merges.

| Area | Commits | Lines added / removed |
|---|---|---|
| Tests, fixtures included | 59 | 19,269 / 548 |
| Code | 51 | 8,229 / 1,718 |
| Evidence | 6 | 8,722 / 7,576 |
| Specs | 60 | 1,059 / 385 |
| Instructions | 45 | 1,015 / 394 |
| Docs | 14 | 713 / 167 |

- **Specs:** 58 commits are spec-only, mostly from the spec-then-code convention. Seven only rename the example company. No subject names renumbering or merge repair.
- **Conflicts:** on replay, 6 of 10 merges conflict. Specs hold 12 of 22 conflict hunks; 5 are header-only `Highest-` hunks.
- **Labels:** 140 of the 182 rules had one. I labelled the other 42, 15 as MUST.

| Added | Must | Not must |
|---|---|---|
| Rules | 77 | 105 (58%) |
| Proofs | 195 | 219 (53%) |
| Rule and proof words | 10,362 | 11,954 (54%) |
| Python test functions | 199 | 225 |

An earlier, stricter sample put musts at 23% of new rules, so more may be avoidable.

## 2. Time and tokens

**Measured over six build lanes:** 942,000 output tokens, 1,039 tool calls. Shares are approximate, because mixed commands are split by line.

| Activity | Output | Calls |
|---|---|---|
| Writing code | 21.9% | 5.3% |
| Writing tests | 14.7% | 5.4% |
| Writing specs | 12.6% | 3.1% |
| Reading skills, references | 3.5% | 5.3% |
| Reading specs | 2.7% | 4.9% |
| Renumbering | 1.8% | 1.3% |
| `purlin_run.py` | 1.6% | 1.4% |
| Sweeps | 0.4% | 1.3% |

- **These lanes were already partly on the new design:** their briefs forbade `purlin:test` here and writing evidence. Since 1 October, 312 of 1,024 non-merge commits (30%) were evidence commits.
- **Sweeps:** eight `run_tests.sh --fast` runs finished, 41 to 48 minutes each.
- **Their 14 failures:** 6 golden-capture faults (one probable), 2 a missing .NET path, 3 instruction or doc text, 3 security tests. The security tests exposed two real defects.

**Estimated per lane:**
- **Removed:** 7% of output (non-must spec text), up to 13% with its tests and renumbering.
- **Kept:** code, must tests, most reading, the sweep.
- **Added:** a card of about 100 tokens against a mean context of 228,000. The final check is not built, so not timed.
- **Sweep:** non-must tests carry 53% of recorded test time, and an earlier sample found 31% of them worth keeping. The saving is at most about 17 minutes, and less where cases are folded.

## 3. Chances of success

I judged 50 defects alone: 6 released, 31 from the three reviews, 4 from the upgrade trial, and 9 from 15 random earlier `fix(` commits (seed 20261228; the other six were not behaviour defects or were duplicates).

| Before the defect | Must | Not must |
|---|---|---|
| A rule covered it | 9 | 4 |
| A rule asked for the faulty behaviour | 5 | 8 |
| No rule | 11 | 13 |

- **Final check and edit line:** I found none that either would clearly have caught. The tests passed, and I saw none that had been softened.
- **Plain test:** possible for most, if someone had thought of the case.
- **What tests did catch:** both real sweep defects fell under security rules labelled MUST.

The sample holds only escapes. Defects that non-must tests caught quietly are not counted, so "no protection lost" is inferred.

## 4. What gets worse

- **Instructions lose cover.** Only 2 of 42 `skill_*` rules and none of 13 `purlin_agent` rules are MUST, yet here a skill sentence is product behaviour.
- **AI proofs:** `skill_audit` RULE-34 is labelled MECHANISM, so its real-model proof would go. The two in `skill_build` stay.
- **Deleted tests:** 1,057 root tests prove only non-musts; about 330 are worth keeping.
- **Local results:** release steps and the Windows workflow still commit evidence. A new worktree would lack uncommitted results, AI ones included (inferred).
- **No gate:** neither workflow runs the suite on a pull request.
- **Dashboard:** it still signs first, so the final check must cover both projects.
- **Traceability:** a changed message shows in a saved-output diff, not against a rule.

## 5. Verdict for Purlin

| | Verdict | Number |
|---|---|---|
| Workflow | Better | 58% of new rules not written |
| Performance | Slightly better | 7 to 13% less output |
| Success | Same | 0 of 50 defects stopped by either design |

**Worst fit: the edit line.** The lanes changed specs (81 calls) and tests (90) only through shell commands, so it would never have fired.

**Changes to make:**
1. Compute the edit line from `git diff` after shell commands, or drop it.
2. Where instructions are the product, count a behaviour the agent must follow as a must, proven by a session, not matched text.
3. Keep an independent review before each release: it found 31 of the 50.
4. Add a pull request check that runs the final check on both projects.
5. Derive the `Highest-` lines.
6. Fix the golden capture first.
