# Monorepo support (#15): morning report

Branch `monorepo-15`, not pushed. Version 0.10.4. The plan is
`~/.claude/plans/look-at-the-newest-drifting-sundae.md`.

## Your commands

1. `purlin:sign` at the root. It asks `Sign dashboard (scripts/report) first?`. Answer yes, and it signs
   `dashboard` (tag `signed/dashboard/0.10.4`), then the root (tag `signed/0.10.4`).
2. `git push origin monorepo-15 signed/dashboard/0.10.4 signed/0.10.4`, then merge and close #15.

## What was built, per layer

| Layer | What |
|---|---|
| 0 Setup | Branch, venv, and golden 0.10.3 captures in `dev/fixtures/golden-0.10.3/` (sample lab and an mcp fixture). |
| 1 Subfolder correctness | `scripts/mcp/purlin/projects.py`: the git prefix, `REV:./path`, prefix strip and `-- .` scoping. Every top-folder-relative git call was fixed in fingerprint, signatures, drift, wording, sign, renumber, package, payload, purlin_run, status, scaffold and update. |
| 2 Boundary | Discovery by `.purlin/config.json` at any depth, parent and owner, and pruning in every walk. Root anchors are fingerprinted per part (`tree:<sha>` over a clean subtree). Also: the scope-into-child warning, `/shared/**` scope, the child-anchor marker reason, the `name` key with a duplicate warning, spec routing and `<name>:<spec>`, suite `cwd` and `{project}`, and `purlin:init --split` (`scripts/init/split.py`). |
| 3 Dogfood | `scripts/report/` is the child project `dashboard`, with its own specs, tests (167), evidence and VERSION. The shipped page moved to `scripts/report/dist/purlin-report.html`. |
| 4 Status and payload | Schema 21 adds `projects`, `parent` and `inherited` (each omitted when empty). The `Projects:` line and table, `Part of:`, the folded inherited anchors, `--rules`, folding over 5 children, the empty-root status and the no-project-here line. The `summary.json` cache is keyed by tree, porcelain, config, tags and plugin. |
| 5 Dashboard | The Projects section with links to child pages, the `Part of` link and the inherited rows, in both themes. |
| 6 Runs | `--project`, and `--all-projects` with compact output. Child commit subjects carry `<name>: `. A child's `--all` re-proves stale inherited anchor parts using `PURLIN_PARTS`. |
| 7 Sign | `signed/<name>/<version>` with own-prefix filtering, the root package's `projects[]`, the strict refusal, the child-first walk, and `--check` over the tree. |
| 8 Other skills | Drift (relative range, inherited anchor changed, per-child lines), init (nested line, `name`, hook path, `--update --all-projects`), anchor, spec, build and spec-from-code boundaries. |
| 9 Docs | `references/projects.md` (the one home) and `docs/monorepos.md` (10 sections, real outputs, a "Purlin itself" section, and the Projects screenshot). Each SKILL.md gains one cue line (at most 40 words of growth). Formats bumped: spec 26, marker 7, evidence 20, signature 19, package 20. Glossary, commands, sign-off, commit conventions, drift criteria, CLAUDE.md and RELEASE_NOTES 0.10.4 are updated. |

## Numbers

- Root suite: 1751 passed. Dashboard child suite: 167 passed. The 176 monorepo tests pass after the
  audit fixes.
- The last hand-off (`--all --test --commit --all-projects`) passed 799 of 812 rules on macOS. The
  other 13 are Windows proofs whose tests changed in the audit fixes, and `dev/windows_run.py`
  re-proves them (see the session's last message for its result).
- `purlin:test --all --all-projects --commit` at the root: 812 of 812 rules pass. The dashboard
  passes 59 of 59.
- `dev/windows_run.py`: green.
- `bash dev/bump_version.sh --check`: clean.
- Status at the root: `Tests: met`, `Projects: 1 · 1 met · 0 signed`.
- `purlin:sign --show` at the root asks `Sign dashboard (scripts/report) first?` and shows the dashboard's walk
  first.

## Risk-based audit

The first pass audited projects, split, specs, signatures, package, run_script and evidence. It read
220 of 249 rules strong (88%). The 17 weak monorepo rules were strengthened, each checked by
applying the planted bug by hand and seeing the test fail, then re-audited. Round 2 read 14 of 17
strong, round 3 read 16 of 17 and round 4 read the last one strong: **all 17 are strong**. The
audited features now read 92% strong. Only tests changed; no product code did, and no proof was
weakened.

| Risk | Rule | First pass | After |
|---|---|---|---|
| 1 Single-project users broken | projects RULE-7 (golden) | weak: the capture was never read | strong (round 2) |
| 2 Subfolder misreads | projects RULE-8, RULE-9 | RULE-8 weak, RULE-9 strong | strong |
| 3 False `signed` | signatures RULE-154, RULE-156 | weak | strong |
| 4 Root signs over an unsigned child | package RULE-56 | weak (PROOF-128) | strong |
| 5 Stale pass reads current | package RULE-57, projects RULE-10 | RULE-57 weak, RULE-10 strong | strong |
| 6 Cache serves old state | projects RULE-23, RULE-24 | strong | strong |
| 7 Anchor part reads current | evidence (parts, `tree:<sha>`) | 29 of 30 strong; RULE-32 spot-checked (a Windows-only proof) | unchanged |
| 8 Root walks into a child | projects RULE-16, RULE-17 | RULE-16 weak, RULE-17 strong | strong |
| 9 Scope boundary | specs RULE-23 | weak | strong (round 2) |
| 10 Split loses work | split RULE-2, 11, 12 | weak | strong |
| 11 Suite runs in the wrong place | run_script RULE-134, 135 (and RULE-140, fan-out output) | RULE-134, 140 weak | strong (RULE-140 in round 3) |
| 12 Wrong project acted on | projects RULE-19 | strong | strong |

**PROOF-128 (package RULE-56).** In round 1 the planted bug narrowed `RECORDS_DIR` to
`.purlin/evidence/package/`. That cannot change the outcome, because `projects.is_record` already
treats any path under `.purlin/evidence/` or `.purlin/runtime/` as records. The test was still
tightened to assert the evidence-only commit and an empty refusal, and round 2's planted bug was
caught.

**Config edits now stale (decided in the morning).** A commit to `.purlin/config.json` now puts
a sign-off and its results out of date, in a child and in a single project alike. Only
`.purlin/evidence/` and `.purlin/runtime/` count as records. A run, and the board's `dirty` flag,
read an uncommitted config edit as a change. New proofs: package PROOF-133 and 134,
evidence_writer PROOF-115, projects PROOF-52. RELEASE_NOTES tells single-project users upgrading
from 0.10.3 to run `purlin:test --all --commit` before their next sign-off, because
`init --update` stamps `version` in the config.

**Older weak rules, reported and not chased:**
- package RULE-26, 29
- run_script RULE-11, 58, 63, 83, 106, 107, 115
- signatures RULE-110
- specs RULE-22

These predate #15.

## Simulated versus run

- Run for real: every proof, the dashboard Playwright proofs in both themes, the AI proofs of
  `skill_build`/`skill_audit` (3 runs each on claude-opus-5-5), the Windows run on GitHub Actions,
  and the split of `scripts/report/` with `purlin:init --split`.
- Simulated in fixtures only: deep trees (grandchildren), 6 or more children (folding), workspace
  `cwd` with `{project}` (pytest only, not pnpm, Cargo or Gradle), sparse checkouts, and renamed
  child folders.

## Fixed after the morning questions

- `purlin:init`'s commit in a child, and `--split`'s commit in a child, open on `<name>: `
  (scaffold RULE-87, split RULE-15).
- The sign-first question reads `Sign dashboard (scripts/report) first? yes / no`, or the path once
  where a child has no name (signatures PROOF-333).
- A child that is met and not signed at its code shows `purlin:sign --project <name>` in `Next`,
  in the CLI and on the board (states PROOF-360). A command-only next line on the board is set in
  Courier New (dashboard PROOF-331).
- Dashboard PROOF-328 fetches the commit it needs on a shallow clone, or skips with a reason where
  it cannot.
- `purlin_output`'s scope names the root's own script folders instead of `scripts/**`.
- `purlin:init --project <path|name>` sets up a child from a session at the root, the same as
  running in its folder (scaffold RULE-88, 89). `docs/monorepos.md` "Set it up" walks three
  cases with real output: a new repository, a repository with code adding Purlin, and a
  single project splitting, plus adding a component later.
- A root with no spec of its own and projects below it ends a run on its status and exits 0,
  where it used to exit 1 on `No specs found` (run_script RULE-147).
- `purlin:init --project components/c1` creates a missing component folder inside the
  checkout and sets it up. Paths with `..`, `.purlin` or `.git`, or outside the checkout, are
  refused (scaffold RULE-88, 89, PROOF-189, 190).
- A child with no spec shows its spec step in `Next` (`purlin:spec <name> --project c1`, or
  `purlin:spec-from-code --project c1` where it holds code), not the sign command (states
  PROOF-361).
- `dev/build_report.py` refreshes the boards with their data instead of copying the empty page
  over the root's board (dashboard RULE-2).
- The last audit round was limited to `package`, which holds the config staleness rule. The
  other features' morning changes rest on their proofs and the hand-off, with no planted bug.

## Final check (three fresh reviews)

- **Fixed, correctness:** a child with a shared `/lib/...` scope kept `signed ... at <sha>` after
  the shared file changed, and the root accepted it (package RULE-59). `init --project` now
  applies its path checks to existing folders (`../other`, `.purlin`, links outside).
- **Fixed, routing:** `purlin:test <name>:<spec>`, or a spec held by one child, runs in that
  child, as the docs said. An unknown `--project` exits 2 with one message everywhere.
- **Fixed, output:** in the root's sign walk, a child's version and refusal lines name the child
  and carry `--project`, and `--answers` takes a version per child. A root with no rules ends
  on its children's work, not "Optional: sign". Commands named by a run through `--project`
  carry `--project`, and an `--all-projects` question names its project.
- **Docs:** setup order (components before any spec), `--project` for agent-run skills, the
  setup question and `--yes`, a named root signs as a child, VERSION before the test run.

## Known leftovers

- A child with `/shared/**` scope entries always misses the `summary.json` cache. The result is
  correct but slow.
- A `summary.json` written before the `Next` change shows the old `next` until that child changes.
  This checkout holds none.
- Not fixed (chosen): the `--split` dry run does not warn that a straddling spec's outside
  entry will be dropped; sign walk prints zero co-author lines and one push line per tag; a run
  with no test tool installed reads as evidence missing (older than #15).
