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
pre-push summary; `purlin:init --remove`; `purlin:spec --trim`; the docs rewrite.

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

## The direction, and the plan (2026-12-30, agreed with the owner)

Purlin becomes two small things: guidance while agents work, and a gate after. What lasts is a
short list of musts a person owns, a proof tied to each, and a signature. The rest shrinks or
goes, with one release of warning before anything is removed.

### 0.11.0: ship what is built, add almost nothing

| Part | 0.11.0 |
|------|--------|
| `purlin:init` | Writes the test command and the 90 words; the update needs no yes and uses the loaded plugin |
| `purlin:spec` | Few musts, said of results and not of code; old rules left as written |
| `purlin:spec-from-code` | The same guidance |
| `purlin:build` | A new case is a row under the existing proof |
| `purlin:test` | Says when results were reused; no new change detection |
| `purlin:audit` | Informative only |
| `purlin:status` | Shows the one line of each must; says when results were reused |
| Dashboard | Shows the reused count |
| `purlin:drift`, `purlin:anchor`, nested projects | Unchanged |
| `purlin:sign` and the package | The four evidence gaps closed |
| Parallel agents | The PR #16 work and its follow-up, to be proven on KODA |
| Release notes | Name the direction and what is being wound down |

Steps left: the one line of each must in the status; the release notes; an independent review
and its fixes; full sweep and the Windows run; then, on the owner's word, push and brief KODA.

### 0.12.0, tentative: separate the two moments

| Part | 0.12.0 |
|------|--------|
| While working | Agents run their own tests; Purlin's run is not in the loop |
| `purlin:test` | The gate: one full run on committed code is the only evidence; at the end of the ask on a small project, at the merge in CI on a large one. Skipping tests is opt-in for slow suites; the update keeps an existing project's behaviour |
| `purlin:spec`, `purlin:build` | Shorter again, folding toward the 90 words |
| `purlin:spec-from-code`, `purlin:audit` | Optional helpers, not steps |
| `purlin:status` | Smaller: the musts, met or not, signed or not |
| Dashboard, `purlin:drift` | Frozen |
| `purlin:sign` | Signs only a full run |
| Options | Fewer flags and settings than 0.11.0 |

KODA's trial of 0.11.0 decides whether the gate at the merge works at scale. Later: the must
format, the tie to a proof and the signed record work from any agent or CI without the plugin.

## KODA's trial (started 2026-12-31): hold the branch still at `88052d6c8` until it reports

Pushed as `release-0.11`. KODA updated on its branch `purlin-011-trial` with no question (464 s,
19 commits); lanes run from a restarted main session with the test copy loaded. Baseline on
KODA, same commit: status 79 s under 0.10.4, 58 s under 0.11.0; no regression in what is read.

To fix after the trial, in one batch:
1. After a finished update the status still says `Run: purlin:init --update`; the only notice is
   `@ai(...): tag not read` in 4 specs.
2. "Purlin left these for you" lists a test file for a comment that only contains `proofs-llm-vision`.
3. A project whose own checks govern `.claude/rules/` cannot place the 90 words: let it say where,
   or allow `paths:` frontmatter.
4. "never push" in the 90 words against lanes that push their own branch.
5. The reason shown for results 0.10.4 recorded says `tests changed since <sha>` where the
   `tests` setting is the cause.
6. `→ purlin:init --update --project <name>` repeats on every project row.
7. Consider ignoring path-only rewording in the reworded-proof check (about 65 of KODA's 651).
8. The update made 19 commits on 18 projects: one for the root, one per child each changing one
   version line and worded `restore .purlin/config.json`, one for the project's own pins. Make it
   one commit for a monorepo, and say "update", not "restore", for a version line.

## Ready for KODA, on the owner's word (2026-12-30)

Head `1fa491b7b` plus this note. Since the stop: each must's line in `purlin:status` (every rule
up to 40, above that `purlin:status <name>`); release notes with the direction; an independent
review (`purlin-wt/briefs/review-r11/findings.txt`) and its seven fixes: results name the commit
the tests started on, a report's commit is stored and counts as fresh only on this code, one
lock per project with an atomic write. Formats: evidence 26, package 23.
Full sweep 2,333 passed, 17 skipped, 0 failed; dashboard 174; golden `same`.

Not done: the Windows run. Run 52818674235 sat queued 93 minutes, the Linux job too, and was
cancelled: no runner was given, so look at the account's Actions limits, then rerun
`python3 dev/windows_run.py`. The lock's `msvcrt` path has never run on Windows; `evidence_writer`
PROOF-135 and PROOF-138 are the Windows-tagged tests that reach it.

## Purlin's own rules, reviewed (2027-01-02)

1,110 rules to 515, in eleven groups by "Reviewing the rules a project has" in
`references/spec_quality_guide.md`, each group approved by the owner (`purlin-wt/cutlist-r11`).

| What | Decision |
|------|----------|
| Wording and layout | To saved-output tests |
| How the code works, and process | To ordinary tests, or nothing |
| A further case | A row under the kept rule's proof |
| Kept against the first list | Where the rule it folds into said the opposite, or losing it could let the status, the evidence or an audit say something untrue, or lose a result |
| Operating systems | A rule is the same on every system. A proof names one only where that system could change the answer. Whether the software runs there in general is the project's own CI |
| Rewording | 69 kept rules now say what their tests check. `package` RULE-77, no claim of compliance, is a rule of its own again |

A large project hit a renumber fault: resolving a conflict moved test comments whose proofs had
not moved. Fixed in `347e7da09`; 0.10.4 has it.

## Where the branch stands (2027-01-02)

Head `5c6a42997` plus this note. Full sweep 2,116 passed, 20 skipped, 0 failed; dashboard 163. Windows run
53247736855 succeeded at `4451c6d89`.

Unproven: the `needs_windows` step of `.github/workflows/tests.yml` has never run; the
real-session proofs, `skill_sign` PROOF-71 among them, are not run; Purlin's own release
evidence is not recorded.

## Where the branch stood (2026-12-30, stopped by the owner; nothing pushed, KODA not briefed)

Head `03691e9bf`. Full sweep 2,319 passed, 17 skipped, 0 failed; dashboard 173; golden `same`.
Trial records: `purlin-wt/trials-r11`, `trials-r12`, `trials-r13`; the design behind the rule
wording: `purlin-wt/briefs/outcomes-not-code.md`.

Decided after the second and third trials:

| What | Decision |
|------|----------|
| Results reused from earlier runs | The status says so: `Tests: met` alone means committed code and every test run for it; otherwise `met, N results reused from earlier runs`, under `not met` too. Strict on purpose: a run with any file uncommitted counts as reused |
| Detecting more kinds of change | Stopped. The uncovered-code check and the `helpers` setting are removed; the limits are stated once in `docs/running-and-evidence.md`. Add no detection without the owner |
| A report from another machine | Must name `--on-commit`; its age is no longer guessed |
| Old rules | Left as written. A new command that must keep one adds a row to that rule's test, and its `> Description:` says what it keeps |
| A rule's words | Change only when the request makes the line untrue |
| New rules | Said of the thing protected; a name appears only where a person types it or a program reads it |
| Proofs | Sample data and the result; an exit code or a message's words only where the rule is about that |
| `--covering` | Stays, named in the 90 words; reading fell on the upgraded project only |

Ask 13 ("move an appointment") on the upgraded project: old rule lines reworded 16 to 19, now 0
in four runs; rules added 2, 5, 1, 3 against a target of 2.

Open, in order:
1. The move path's quieter musts get no test case in most runs (the log only added to,
   back-to-back times, a cancelled slot reused). Measure on KODA before changing wording.
2. No independent review of this branch yet.
3. The update's use of the loaded plugin is not retried in a live session.
4. Before Purlin's own release evidence: `skill_build` PROOF-55 and PROOF-56 and the other
   real-session proofs are out of date; `tests.yml` has never run on GitHub; the deck source
   still shows the old lockout example and "carries the rest forward".
5. Then, on the owner's word only: push the branch, brief KODA with what to measure (rules added
   per request, old rules edited, how often `reused` shows, collisions between lanes).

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
