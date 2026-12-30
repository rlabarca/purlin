# 0.11.0, the focused scope

Decided with the owner on 2026-12-29, after a night of wider work showed the scope had grown
past what the evidence supports. This file wins over `musts-release.md` and over the decisions
table in `research-2026-12/musts-direction.md` wherever they differ. Branch `release-0.11`,
worktree `/Users/richlabarca/LocalCode/purlin-wt/release`, started at `773e244ff`: PR #16, the
follow-up agreed with KODA, the upgrade fixes and `references/musts.md`. The wider work stays on
`scale-followup` (and `r3-fixes`), untouched, as the source to lift from.

## The four goals

1. **Evidence.** Close the gaps the regulated trial found that are inside what Purlin claims
   (`docs/regulated.md`: it supplies evidence, it is not a compliance system).
2. **Large projects.** Parallel agents on a huge project use Purlin at much lower cost.
3. **Rules that matter.** Agents record what must never break and nothing else, so specs stop
   exploding. Words only: what Purlin tells the agent.
4. **The status never says more than it knows.** Faults found in the released version.

Across all four: an agent loads fewer words than under 0.10.4 for the three common jobs
(record a rule and build it; fix a bug; finish and look at the status), held by a test.

## In

| Goal | What | Lifted from |
|------|------|-------------|
| 1 | A hand check records pass, fail or not done, and only a pass is signed | `regulated-fixes` `95b51416c` |
| 1 | The run summary lists every commit its results came from | same |
| 1 | A test's author record gives when its own file last changed and when any file the project lists for that suite in its `tests` setting last changed. No language-specific code: the owner's rule | new, in place of the Python-only lookup |
| 1 | `docs/sign-off.md` and `docs/regulated.md` agree: `--clean` for a release run; the docs say which versions Purlin records and which it does not | same |
| 2 | Report intake: tests run then committed are accepted; a report from another branch is refused; an older pass cannot replace a newer failure | `local-results`, `review-fixes` |
| 2 | Two runs at once cannot take each other's result | `review-fixes` |
| 3 | Skills, agent file and quality guide follow `references/musts.md`; the lines that push rules in are gone; a reference is loaded only when needed | `musts-skills`, `coherence-fixes`, `trial-fixes`, `r2-fixes`, `r3-fixes` |
| 3 | `.claude/rules/purlin.md` (90 words) written by setup and update; a person's own file is kept aside; the file is left out of fingerprints | `musts-skills`, `review-fixes`, `anchor-fixes` |
| 3 | New: a compact lookup, which rules cover these files, one line each | new |
| 3 | New: the words-loaded test | new |
| 3 | A reworded proof whose test still passes is cleared by `Tests read: <feature> PROOF-N` in a commit message; a sign-off still refuses until then | `r3-fixes` `4fd2d576a` |
| 4 | The fingerprint is taken before the suites start | `review-fixes` |
| 4 | A child project's run never replaces the root's result | `anchor-fixes` |
| 4 | A spec that cannot be read is reported, never skipped | `scale-followup` `16ad2067d` |
| 4 | A result is current only for the files as they are on disk | `trial-fixes`, if it lifts without the local-results change; else stated as a limit |
| | The Windows-tagged run and the pull request check | `scale-followup` `9c279c7ea..d043d8232` |

Rules stay in the two-line form 0.10 reads: `RULE-N` and `PROOF-N (RULE-N)`.

## Waiting, on `scale-followup`

The one-line rule and `one_line.py`; results kept off git; the status opening with what changed
and the `--check` gate; anchors that carry tests; allowed signers, the signing statement, the
role report, the rebuild of a signed package, changes since the last signed version; the
pre-push summary; `purlin:init --remove`; `purlin:spec --trim`; the docs rewrite; cutting
Purlin's own rules (`/Users/richlabarca/LocalCode/purlin-wt/cutlist`).

## After the first trial round on this branch (2026-12-29)

Records: `/Users/richlabarca/LocalCode/purlin-wt/trials-r11`, branches `trial/r11-*` of
`purlin-fixtures`. Passed the owner's bar. Eight asks: 8 rules (Sonnet) and 10 (Opus) against 39.
Decided by the owner after it:

| What | Decision |
|------|----------|
| Setup writes how to run the tests | In: a fresh project recorded no result in 24 asks. Lift from `trial-fixes` `d6930db00` |
| "Update this project" | The request is the yes; the update goes ahead and says what it changed |
| A break in code no rule's scope names | Built, then taken out: it fired in 0 of 12 asks and the holes it left were others. The status says how many results were reused, and `purlin:test --clean` runs every test |
| The `--covering` lookup | Named in the 90 words, then tried again; it comes out if reading does not fall |
| Tidy as you go | Out: tried side by side, the agent never acted on it |

## What counts as good enough to show KODA

No false pass and no test that proves a rule weakened. Rules the agent should not have written
are counted and reported each round, and do not block.

## Order

1. Goals 4 and 2, then the full tests.
2. Goal 3, the lookup and the words test.
3. Goal 1.
4. One trial round with the false-pass probes (fresh and upgraded projects, method and scripts
   in `/Users/richlabarca/LocalCode/purlin-wt/trials-r3`). Stop there: nothing is pushed and
   KODA is not briefed until the owner says so.
