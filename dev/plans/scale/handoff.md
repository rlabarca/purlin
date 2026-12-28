# Handoff: Purlin at scale, three changes

Written 2026-12-26. Nothing is built. `main` is at `b0f401334`, version 0.10.4, clean, signed
(`signed/0.10.4`, `signed/dashboard/0.10.4`).

## Read first, in this order

1. `CLAUDE.md` at the root, and `agents/purlin.md`. They bind everything below.
2. [plan.md](plan.md), whole. The table "What must not break" is the acceptance bar; "Elegance,
   simplicity and developer UX" says what was rejected, so do not reintroduce it.
3. [specs/](specs/): `report_intake.md`, `links.md` and `status_speed.md` are new specs;
   `changes_to_existing_specs.md` holds the rules for specs that exist.
4. `references/writing_style.md`. Every message you add follows "A warning's shape".

## What the deep dive found, in short

The plan's design already reflects these; they are here so you do not rediscover them.

- **Intake.** `reports.read_report`, `tie`, `marker_results`, `hold_ai_results`, `build_sections`
  and `write_sections` are reusable as they are. The seam is the suite loop in
  `scripts/run/purlin_run.py` around `run_suite` (about lines 2128 to 2147): build the suite results
  from the given files instead of running. Do not reuse `run_suite`'s command path or
  `clear_report`, which deletes a report. `marker_results` writes `not run` for a marked test
  of a suite that ran but has no case, and `write_section` replaces a system's section whole:
  intake must instead update only the proofs the reports hold and carry the rest
  (`evidence.carry_section`), as plan.md section A says.
  jest-junit's defaults do not tie (see `frameworks.py` around line 49 for the settings Purlin
  sets). pytest's default junit has no `file` attribute.
- **Renumber.** `scripts/spec/renumber.py` already resolves add-only conflicts and moves
  markers. Which side moves comes from `drift.numbers_twice` (`drift.py` around line 824), by
  the default branch's copy; the next number from `drift._next_free` (around line 787), local
  only. `--against` replaces both decisions with the merge base and the ref. The skills'
  "Ids" section (`skills/spec/SKILL.md`) already reads `origin/main`'s copy when allocating;
  layer 1 widens it to every fetched branch. Layers 2 and 3 are in plan.md section B.
- **Settings.** `setting_changed` and the `tests-setting` line of the fingerprint
  (`fingerprint.py` around line 578) go with C4; the reader keeps the old rule for sections
  with no fingerprint `version`.
- **Status.** No profiling exists. The likely costs: `wording.stale_comments` blames every
  marked test file on every status; `payload._read_evidence` calls `fingerprint()` with no
  cache; `expand_scope` runs three times per feature; markers are scanned twice;
  `setting_changed` and `_pin_lines` run twice per project, the latter with a network call per
  remote anchor source. Measure first in phase 0; do not optimise what you have not timed.
- **Policy.** `scaffold` RULE-24 and `update` RULE-9: Purlin installs no hook. Keep them.
- **Contracts.** The payload is schema 21 and the dashboard refuses any other. The package must be
  byte-identical across clones. The sign-off re-derives everything in a fresh worktree.

## How to work

- Branch `scale-three` from `main`. Do not push; the owner pushes.
- Drive every change through Purlin's own skills, reading each `skills/<name>/SKILL.md` and
  following it: `purlin:spec` for every file under `specs/` (the drafts are input, and its
  "Stop and ask" steps go to the owner), `purlin:build` for code and marked tests, `purlin:test`
  to record, `purlin:audit` for the new proofs.
- Tests need a venv with pytest and playwright. Run the root suite with `bash dev/run_tests.sh`
  and the dashboard's from `scripts/report/`. A partial run of a feature's tests can overwrite
  its evidence: run each feature's tests together.
- Format references change in the same commit as the code that changes the format, with the
  bump (CLAUDE.md, "Format reference versioning").
- No em-dashes and no en-dashes as punctuation, anywhere, docs and messages included.
- Do not name the user's repository or company in anything committed: `dev/` ships.

## Phases

The table is in [plan.md](plan.md), "Phases". Stop and report to the owner:

- at the end of phase 0, with the baseline timings and the targets, for approval;
- when a phase's profile or result contradicts an owner decision in plan.md section 5;
- at the end of each phase after that, with the suite counts and what changed.

If a phase finds the plan wrong, stop and say so with a proposal. Do not work around the plan
silently.

## Done means

- Every rule of the three new specs and every added rule passes on macOS, and on Windows through
  `python3 dev/windows_run.py` for the `@env(windows)` proofs.
- The audit finds every new proof strong, or the owner has settled each that is not.
- The golden 0.10.4 captures still match where `status_speed` RULE-1 says they must.
- The walkthroughs in plan.md have been run and their output recorded.
- Docs, references, skills, `RELEASE_NOTES.md` and `docs/upgrading.md` are updated as plan.md
  section 3 lists, and `bash dev/bump_version.sh --check` is clean.
- A report to the owner in `dev/plans/scale/report.md`, in the shape of
  `dev/plans/monorepo-15-report.md`: the owner's commands first, then what was built per phase,
  the numbers, and anything left.
