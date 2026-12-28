## Verdict

Migration is easy for a small project, easy to start and hard to finish for KODA, easy to moderate for a regulated project, and moderate to hard for Purlin itself. Nothing already signed is disturbed, and no project file has to change on the first day. The riskiest step is moving results out of git while `Tests: met` keeps its name; the edit note as planned would also flood KODA.

## How it works now

- **What a project holds:** `.purlin/config.json` (version and test commands), `specs/`, a marker comment above each proving test, tracked `.purlin/evidence/`, and a `.gitignore` block. Sign-offs add a package and a tag. No hooks ship today.
- **What "current" means:** a result counts while the hash of its spec, scoped code and marked test files is unchanged. Any edit to a spec's rules puts the whole spec out of date; almost any commit puts every anchor out of date.
- **What "met" needs:** no blocking work left, and uncommitted results block (`scripts/mcp/purlin/summary.py:112`).
- **What a sign-off needs:** results recorded on this exact code. `purlin:test --all --commit` re-records unchanged ones as `carried`.

## What each change touches

| Change | Touches | Seen without doing anything |
|---|---|---|
| Results local while working | Evidence format, `summary.py`, `payload.py`, about 10 specs, 4 docs | Yes |
| Notes | A hooks file, perhaps a setting | Yes, in every project with the plugin on |
| Changes from git | `drift.py`, status, audit, sign-off walk; signature format if the walk records it | Extra lines |
| Final-step command | New code over existing parts | No |
| `--trim`, new wording | Skills, agent file (which now forbid running the test framework directly), docs | Agents behave differently |

**Same name, new meaning**

1. **`Tests: met`.** Under today's rule, results kept local always read `not met`. Drop that rule and "on the committed evidence" becomes false.
2. **Ignoring today's evidence folder is a trap.** I tried it: the status still said "met … on the committed evidence", while a fresh clone read 0 of 36.
3. **`signed 0.1.0`** becomes `1 commit since` as soon as `purlin:init --update` changes the version stamp.
4. **Audit results** share the evidence file, so they go local too.

## The four projects

Agent times are estimates for me doing the work.

| Project | Difficulty | Agent time | Human decisions |
|---|---|---|---|
| Small, 12 specs | Easy | Minutes | 0 or 1 |
| KODA: start | Easy | Minutes of edits, plus a gate run (median 14 min) | 2 or 3 |
| KODA: full trim | Hard | 1 to 2 hours of writing; days with gates | About 2,400 cuts to accept |
| Regulated | Easy to moderate | Minutes, plus one hand-off run | 1, plus a longer first walk |
| Purlin | Moderate to hard | Several hours, plus test runs | Disputed cuts, one checkpoint |

**Small project.** I built one on 0.10.4 and read it with the candidate: still 36 of 36 and `met`. Nothing need be done.

**KODA**
- **Day one, no work:** the status reads 0 of 3,464 root rules passing, with 746 test comments to correct.
- **The useful part:** git already shows 217 proofs whose test changed under unchanged wording in 7 days (Python only).
- **Trim:** not needed to start. Do it one spec at a time, when a lane is already there.

**Regulated.** After I cut a signed rule, the old package still matched its fingerprint and its report was kept. The hand-off is the same. The signer sees more lines, one per rule changed since the last sign-off, so a trim makes one long list. Trim in its own version.

**Purlin.** About 600 to 700 of 1,025 rules would go. Another 1,180 tests, which prove only such rules, need sorting. The dashboard must be signed first.

## The KODA coordinator's points

- **A relative verdict does not exist yet, but its parts do.** `--list --against` names the features a branch changed, in 2.9 s on KODA. It gives no pass or fail, and a 10-file landing selected 24 specs with 396 rules.
- **"Newest commit that changed its code or test" is already how the status works,** by content. "Passed on this commit" should be dropped from the plan, except at a sign-off. Anchors need an exception, or KODA's 106 anchor rules are stale after every landing.
- **Several report paths work;** I merged two. Every report is stamped with this machine's name and system (`scripts/run/intake.py:938`), so KODA's second machine would be mislabelled.
- **A report taken before the commit is refused.** I reproduced this; it breaks the usual edit, test, commit order.
- **The flood is real.** In 7 days, 54% of KODA's committed file changes were to covered code, and the median covered file sits under specs holding 187 rules. Scope belongs to a spec, not a rule, so a code edit cannot name "the rule".
- **Not checked:** number allocation between worktrees. I could not reproduce 2,548 of 3,468.

**What the notes need before KODA trims**
1. Name a rule only when a marked test or a spec is edited: 21% of KODA's changes, and exact.
2. For code, give one line per spec per session, with a count and the test file, never the rules.
3. Keep the sub-agent card to facts that cannot conflict with a brief.
4. Add an off switch. Claude Code's `disableAllHooks` would also stop KODA's own five hooks. This reverses your "no setting" decision.

## What cannot be gentle

| Problem | Gentlest path |
|---|---|
| Mixed 0.10 and 0.11 teams. Released 0.10.4 has no newer-project guard. I watched its update set the stamp back to 0.10.4 | Everyone updates together; nobody runs `--update` until then |
| Evidence format, and probably signature format | Bump once; keep reading old files |
| Where local results go | `.purlin/runtime/`, which every setup already ignores. Read whichever is current |
| Hooks appearing in projects that did not ask | Say so in the release notes; hold code-edit notes back at first |
| Trimmed rule numbers | One-way: numbers are never reused. Commit spec and marker removal together, or the tests read `not met` |

## Staging

1. **0.11.0:** what is built, the wording, changes from git, notes on tests and specs, local results with an honest label such as "met on this machine, not committed".
2. **Next:** the relative final-step command, tried at KODA's gate; report age and machine fixes.
3. **Then:** code-edit notes, `--trim`, and Purlin's own cut.

This splits the single release you decided on. If you keep one, build in this order.

## Measured and inferred

**Measured:** the sample project, a KODA clone at local `7702f28c1`, and Purlin's code.

**Inferred:** effort, trim sizes (from earlier samples of 40 and 160 rules), and how agents react to notes. No hook was built. Hook facts come from part of Claude Code's documentation.
