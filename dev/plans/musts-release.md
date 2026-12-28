# Plan: 0.11.0, specs are musts

Status: proposed on 2026-12-28, not approved. Nothing is pushed until the owner says.
The decisions behind it are in `research-2026-12/musts-direction.md`; the measurements in
that folder.

## What the release is

One release that holds what is already built and the change in what a spec is for.

- **Already built on `scale-followup`:** the fixes to PR #16, the `base` setting,
  `purlin:test --list`, number reservations, the report age check, the older-plugin guard.
- **Built on two parked branches:** AI proofs with a pass bar (`followup-c`), six fixes from
  the upgrade test (`followup-b`).
- **New:** a spec lists what may never break; an agent keeps the musts consistent as asks
  change and says what it did; everything else is a plain test or no test.

## The phases

Each phase ends at a checkpoint: a report to the owner, who may redirect. Design, build and
review lanes run on Opus; labelling and small edits on Sonnet. No lane runs on Fable.

| # | Phase | What it produces | The checkpoint shows |
|---|-------|------------------|----------------------|
| 0 | Land what is built | Both parked branches merged; one full test pass and the golden check | The pass counts; anything the merge changed |
| 1 | The one reference | `references/musts.md`: what makes a rule a must, the question for a plain test and the three never kept, what a fix adds, what happens when an ask conflicts with a must, what happens to a failing plain test, and the closing report. Glossary entries for each new term | The file itself, to read; it is the contract every later phase follows |
| 2 | The instructions | Every line of the agent file, the 11 skills and the references mapped to the behaviour it provides; then edited around musts with each behaviour kept, duplicates and contradictions removed. The lines that push rule counts up are replaced by a pointer to the reference | Words before and after per file; each contradiction found; each behaviour dropped on purpose; the skills' own proofs passing before and after |
| 3 | The computed list | From git, since the last sign-off or a named commit: each rule added, changed or removed, once, with its commit message; each rule whose test changed while the rule did not. A count line in the status, the list in `purlin:drift`, those tests in the audit's default selection, the list in the sign-off walk. One status line for plain tests: passed, failed, time. The release figures | The output on Purlin itself and on a copy of KODA; the time it adds to a status |
| 4 | Sorting an existing spec | A mode of `purlin:spec` that sorts one spec's rules by the reference, proposes the cuts and what happens to each test, and applies them after a yes | It run on two of Purlin's specs, with the proposal it made |
| 5 | Purlin cut back | Every spec sorted with phase 4. Tests of cut rules sorted by the plain-test question: kept, folded into a table, moved to one saved-output test per command, or deleted | Rules, proofs, tests and suite time before and after; every cut a second reader disputed |
| 6 | Anchors that carry tests | A design only: how an anchor brings its tests, where they run, what the builder may and may not change, what the format change costs existing anchors | The design, and the choice to build it now, later or not |
| 7 | Words and message | The glossary as the one list with a word not to use beside each term and a test that holds it; `--next` to `--reserve`, `purlin:audit --all` to `--again`, `--arm-timeout` to `--suite-timeout`, the old names still accepted; the README and docs lead with what the software must do and the evidence that it does; a page for a project coming from 0.10 | The README and the changed docs |
| 8 | Proving it | Full test pass, golden check, Windows proofs, AI proofs on the real model; an independent review; the upgrade tried on a small project and on a copy of KODA | The review's findings and what was done about each; then the owner decides on the push, the evidence and the sign-off |

## How behaviour is kept safe in phase 2

1. Before any edit, list each behaviour an instruction provides, from the instruction itself
   and from the proofs of `purlin_agent`, `skill_*` and the docs specs.
2. Edit; never start a file from nothing.
3. Each listed behaviour is either still stated once, or named in the checkpoint as dropped
   on purpose with the reason.
4. The AI proofs of `skill_build` and `skill_audit` run on the real model after the edit.

## What a phase must not do

- Change a file format without its reference, its version line and the docs in the same commit.
- Cite a path under `dev/` or this repository's `specs/` from a skill, the agent file or a reference.
- Force anything on a project that upgrades. Old flag names keep working; old specs keep reading.

## Not in this release

- An id that two branches cannot both take. Looked at after KODA upgrades.
- A check the builder cannot read at all. Phase 6 covers the lighter form.
- A trial with and without specs.
