# Plan: 0.11.0, specs are musts

Status: proposed on 2026-12-28, second version, not approved. Nothing is pushed until the
owner says. The decisions are in `research-2026-12/musts-direction.md`, the measurements beside it.

## What the release is

A spec lists what may never break. Purlin acts at three moments: when a person defines what
the software must do, when a rule, its test or the code it covers is touched, and at the
project's final step. Between them the agent runs the project's own tests and Purlin runs
nothing. It guides at those moments, detects from git what changed, and proves on demand. Small and large projects, informal and regulated,
use the same three layers and differ only in how often they ask for proof.

It also carries what is built: the fixes to PR #16, the `base` setting, `purlin:test --list`,
number reservations, AI proofs with a pass bar, and the fixes from the upgrade test.

## The phases

Each ends at a checkpoint: a report to the owner, who may redirect. Design, build and review
lanes run on Opus; labelling and small edits on Sonnet; none on Fable.

| # | Phase | What it produces | The checkpoint shows |
|---|-------|------------------|----------------------|
| 0 | Land what is built | The two parked branches merged; one full test pass; the golden check | The counts, and what the merge changed |
| 1 | The words | `references/musts.md`: what makes a rule a must, the question for a plain test and the three never kept, what a fix adds, an ask that conflicts with a rule, a failing plain test, the closing report. The card and the one-line notes for each of the three moments, word for word, and the `purlin:spec` skill's description that makes an agent reach for it when a person says what the software must do | The reference, the card and the notes, to read. Every later phase follows them |
| 2 | Guide at the moment | The plugin's notes: the card at session start, after compaction and at sub-agent start; the line on an edit to code a rule covers, a test that proves a rule, or a spec; once a session, the line on the first edit of code no rule covers; before a push, a tag or a publish, the line saying what is unproven. Under 100 ms an edit on KODA's size, no model call, silent outside a Purlin project | Each note fired in a real session and in a sub-agent; the time per edit on Purlin and on a copy of KODA |
| 3 | Detect from git | Rules with no test; rules added, changed, removed; a test changed under an unchanged rule; since the last sign-off or a named commit. In the status, drift, the audit's selection and the sign-off walk | The output on Purlin and on a copy of KODA; the time it adds to a status |
| 4 | Prove on demand | Results kept local while working and committed at the hand-off; the status says which it shows. A report the project already writes is read at a gate or on request, with the age check corrected and the machine named. The build skill says to run the project's own tests. One command for a project's final step, with an exit code: every rule has a test, each passed on this commit, what changed since the last sign-off | A copy of KODA's gate reading its own reports; a small project from first ask to hand-off |
| 5 | The instructions and every markdown file | Each line of the agent file, the 11 skills, the references, `CLAUDE.md` and the templates mapped to the behaviour it provides, then rewritten around musts with each behaviour kept. `purlin:spec-from-code` applies the criteria and shows what became rules and what was left as plain tests. `purlin:spec <feature> --trim` | Words before and after per file; contradictions found; behaviours dropped on purpose; the skills' own proofs passing before and after |
| 6 | Purlin cut back | Every spec trimmed with phase 5's mode. Tests of cut rules sorted by the plain-test question: kept, folded into a table, moved to one saved-output test per command, or deleted | Rules, proofs, tests and suite time before and after; each cut a second reader disputed |
| 7 | Windows and Mac | Each remaining rule's test judged for whether it could run differently on each system; those tagged; the tagged tests run on GitHub's Windows runner. The notes of phase 2 are among them | The tagged list with the reason for each; the Windows result. The run pushes a temporary branch, so the checkpoint before it asks for that |
| 8 | Anchors that carry tests | A design only | The design, and the choice to build it now, later or not |
| 9 | The docs | The README and every page under `docs/` read against the new model and rewritten, short and visual, leading with what the software must do; pages merged or dropped where they repeat. The glossary as the one list, with the word not to use beside each term and a test that holds it. `--next` to `--reserve`, `purlin:audit --all` to `--again`, `--arm-timeout` to `--suite-timeout`, old names accepted. A page for a project coming from 0.10 | The README and each page, with what was merged or dropped |
| 10 | Elegance and simplicity | A reviewer whose only task is to remove: every command, flag, setting, note, status line and reference is kept only if it earns its place | The counts before and after; what was removed; what the reviewer wanted removed and why it stayed |
| 11 | Proving it | The full test pass; AI proofs on the real model; an independent critical review; the upgrade tried on a small project and a copy of KODA. The natural-use trial: an agent given a run of asks in a sample project, in one long session with sub-agents, with Purlin never named, then the rules and tests it left are read | The review's findings and what was done about each; the trial's result. Then the owner decides on the push, the evidence and the sign-off |

## How behaviour is kept safe in phase 5

1. Before any edit, list each behaviour a line provides, from the line and from the proofs of
   `purlin_agent`, `skill_*` and the docs specs.
2. Edit; never start a file from nothing.
3. Each behaviour is still stated once, or named at the checkpoint as dropped on purpose.
4. The AI proofs of `skill_build` and `skill_audit` run on the real model after the edit.

## What no phase may do

- Change a file format without its reference, its version line and the docs in the same commit.
- Cite a path under `dev/` or this repository's `specs/` from a skill, the agent file or a reference.
- Force anything on a project that upgrades, or edit a project's own test settings.
- Add a setting, a command or a note where an existing one can carry the work.

## Not in this release

- An id that two branches cannot both take. Looked at after KODA upgrades.
- A check the builder cannot read at all. Phase 8 covers the lighter form.
- A trial with and without specs.
