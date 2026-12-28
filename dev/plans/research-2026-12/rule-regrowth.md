The pruning lost very little, and the old rules did not come back. Of 363 rule ids cut, one returned. The other 633 rules added since are new text, and 351 of the 634 arrived within a week, before 0.10.0 shipped. On my labels, 54% of the rules that survived meet the owner's yardstick, against 23% of those added since.

I changed no checkout. I ran the deleted tests in temp copies.

## 1. What the pruning cut and why

- **The commit:** `b2cec9a34`, 1 October, recorded as decision 112 (`dev/plans/three-levels.md:1438`). I count 694 rules to 408 and 1,793 proofs to 823. The 433 figure is the end of that day (I get 434).
- **The reason:** the specs were "heavy for the product". A rule stayed only where it protects "the evidence, the sign-off, the collaboration, the audit's correctness, safety or security".
- **How it was done:** 363 ids were cut, 77 new rules written (many of them merges) and 68 reworded. Rule words fell only 30%, from 22,728 to 16,006.

A same-day review (`d0a204ca7`) classed 381 removals: the 363 ids and 18 dropped clauses.

| Class | Count | Example |
|---|---|---|
| Covered by a kept or later rule | 194 | `upstream` RULE-26, an exit code |
| Wording, cosmetic or repeat | 143 | `purlin_report` RULE-34, 13 pixel minimum |
| Moot by a later decision | 33 | `host` RULE-36, `--remote` |
| Protection nothing else held | 11 | `reports` RULE-2, a marker inside a string |

**Tests were deleted, not kept unmarked.** Of 858 Python tests whose every marker named a cut proof, 855 were gone by that evening and 3 had their markers moved.

## 2. What was lost

**No defect found that reached a release and that a cut rule described.** The fixes listed for 0.10.1, 0.10.2 and 0.10.4 (cp1252 git output, staged files swept into the update commit, projects in subfolders) match no cut rule I could find.

- **Text match:** one cut rule returned at 60% similarity or more, `reports` RULE-2, now RULE-38. The review had asked for it back.
- **Near miss:** the upgrade stripped the source of an anchor whose git address contained "figma". A dropped clause of `update` RULE-24 covered this. The bug predated the pruning and was fixed that evening (`59d6b6976`), before 0.10.0.
- **Visible drift:** the skills' line limits were cut, and the skills grew. `build` had a limit of 130 lines and now has 269; `audit` 105 and 183. A growth limit returned in December (`purlin_agent` RULE-28).
- **Replay:** I ran the 858 deleted tests against 0.10.0. 325 passed, 216 failed, 316 could not run and 1 skipped. The failures I read were changed interfaces, wording or decisions. I read messages, not each case.

## 3. Where the growth came from

Today's 1,025 rules are 391 survivors plus 634 new ones. Only 23 rules have been removed since the pruning, 17 of them in one commit.

| Release | Work | Rules |
|---|---|---|
| 0.10.0 (351) | AI proofs | 131 |
| | Audit, settling, warnings, reported results | 109 |
| | Upgrade from 0.9.5 | 41 |
| | Follow-up to the 1 October review | 28 |
| | Bug fixes, mostly one rule each | 24 |
| | Decisions 113 to 119 | 18 |
| 0.10.1 to 0.10.3 | Small changes | 15 |
| 0.10.4 | Nested projects (10 of them from fixes) | 128 |
| 0.11.0 (140) | Features | 80 |
| | Changes after the features, mostly answering reviews | 60 |

I assigned these by commit date and subject. Message wording cuts across them: 226 of 634 new rules (36%) quote a string of four or more words, against 82 of 391 survivors (21%).

| Spec | Then → now | Main cause |
|---|---|---|
| `ai_audit` | 16 → 65 | Settling a finding, AI proofs |
| `run_script` | 32 → 80 | Nested projects, carried results, AI proofs |
| `ai_helper` | 0 → 42 | New feature |
| `signatures` | 22 → 61 | Review findings, nested projects, AI proofs |
| `states` | 41 → 72 | One rule or more from nearly every feature |

## 4. The sample against the yardstick

160 rules, seed 20261228.

| Label | All | Survivors (67) | Added since (93) |
|---|---|---|---|
| MUST | 57 (36%, 95% interval 29-43%) | 36 (54%, 42-65%) | 21 (23%, 15-32%) |
| MECHANISM | 40 (25%) | 15 | 25 |
| WORDING | 37 (23%) | 10 | 27 |
| CASE | 22 (14%) | 5 | 17 |
| OTHER | 4 (2%) | 1 | 3 |

At that share, roughly 300 to 440 current rules are MUST.

- **MUST:** `evidence` 15, `package` 3, `signatures` 136, `server` 37, `split` 13
- **MECHANISM:** `ai_audit` 47, `projects` 24, `status_speed` 13, `drift` 42, `scaffold` 84
- **WORDING:** `listing` 3, `purlin_report` 91, `states` 134, `signatures` 143, `run_script` 109
- **CASE:** `planted_bug` 30, `renumber` 3, `links` 10, `package` 58, `run_script` 88
- **OTHER** (only four, checks on Purlin's own files): `purlin_agent` 21, 22, 23; `purlin_version` 14

## 5. The instructions that cause regrowth

**Pushing rules in:**
- `skills/spec/SKILL.md:61`: "One rule per criterion". Line 71: "One sentence in, at least three rules out".
- `references/spec_quality_guide.md:63-64`: "the rule count scales with the feature: there is no target." Lines 66-79 then list boundaries to cover, including "each distinct error response".
- `spec_quality_guide.md:83-89`: each name the input gives, including "a status or a message", goes in "word for word"; "Write a rule for each that none does." Added in 0.10.3, so it does not explain the October growth.
- `spec_quality_guide.md:190`: "The exact message, number, status or text that settles it."
- `spec_quality_guide.md:261-262`: "A refusal or a boundary is a case of its own, so it is a proof of its own."
- `agents/purlin.md:42`: "Run `purlin:spec` when a rule is missing or wrong."

I found no instruction that says every fix, finding or message needs a rule. The history shows that habit anyway.

**Holding rules back:**
- `spec_quality_guide.md:26-31`: the rebuild test, ending "it is not a rule. Cut it."
- `spec_quality_guide.md:38-39`: merge rules that always pass or fail together.
- `spec_quality_guide.md:172`: "not everything needs a rule."
- `skills/spec-from-code/SKILL.md:136`: no rule for code no outside caller can reach.

**Why these do not hold:**
- The rebuild test asks whether a rebuild would get something wrong. Exact message text always passes that test.
- `purlin:spec` only points to the guide. It has no step that applies the test or reviews existing rules for removal.
- Decision 112's criterion was never written into a skill or reference.

## 6. What it costs

- **Commits:** since the pruning, 292 of 1,143 non-merge commits touch a spec. 136 of those (47%) change no code; 74 touch only specs.
- **Tests:** WORDING and CASE rules carry 36% of the sample's proofs and about 44% of its recorded test time. The time share is noisy.
- **Wording changes:** 118 commits edit a spec, a test and a doc or skill together. By subject line, about 16 are mainly a wording change. That undercounts, since later work splits these edits across commits.

## 7. What would make a pruning hold

| Option | Cost |
|---|---|
| Put the "may never break" question in `purlin:spec`, asked per rule | One more step per rule; relies on the agent's judgment |
| Allow plain unmarked tests for mechanism, wording and cases | Those tests leave the evidence and the audit |
| Keep message text in one unmarked snapshot test | Loses rule-by-rule tracing; contract text needs an exception |
| Turn a fix or finding into a proof or test first, a rule only if none covers it | Broader rules, so a failure says less |
| Require each new rule to name one it replaces, or a limit per spec | Merging can hide size: the pruning cut 41% of rules but 30% of words |
| Prune at each release | Recurring review time; without one of the above, regrowth repeats |

## 8. What I could not determine

- **Label reliability:** one reader, up to 330 characters per rule, and I could see which rules were new. A blind second reader could move the 54% and 23%.
- **Undetected losses:** I can show no known defect, not that none exists. 316 deleted tests could not run on 0.10.0.
- **The review's classes:** I used its counts and did not recheck all 381.
- **Whether new rules prevented defects:** nothing here compares work with and without them.