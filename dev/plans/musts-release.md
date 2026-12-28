# Plan: 0.11.0, specs are musts

Status: proposed on 2026-12-28, third version, not approved. Nothing is pushed until the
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

One release, proven in order. Each phase ends at a checkpoint: a report to the owner, who may
redirect. Phase 3 is a trial on real projects, and its result decides whether the rest goes
ahead as written. Design, build and review lanes run on Opus; labelling and small edits on
Sonnet; none on Fable.

| # | Phase | What it produces | The checkpoint shows |
|---|-------|------------------|----------------------|
| 0 | Land what is built | The two finished branches merged; one full test pass; the golden check | The counts, and what the merge changed |
| 1 | The words | `references/musts.md`: what makes a rule a must, one must in one line, the question for a plain test and the three never kept, what a fix adds, an ask that conflicts with a rule, a failing plain test, the closing report. The card, the edit line, the line before a push and the status wording, word for word. The `purlin:spec` description | All of it, to read. Every later phase follows it |
| 2 | The final check | One command reporting the difference against the main branch or the last release, then the ranked list of tests changed under an unchanged rule. Results count by content, local while working, committed at the hand-off. Reports the project already writes are read, with the age check corrected and the machine named. The status says exactly what is known | The command on Purlin; its time |
| 3 | The trial | The final check in a copy of KODA's gate reading its real reports, and on a small project from first ask to hand-off | What it reported, what was noise, what the KODA agent says of it. The owner decides whether phases 4 to 11 stand |
| 4 | What the agent is shown | The card at session start, after compaction and at sub-agent start; the edit line on a test that proves a rule or a spec; the line before a push, a tag or a publish; one setting that turns them off | Each fired in a real session and in a sub-agent; the time each takes on Purlin and on a copy of KODA |
| 5 | The instructions and every markdown file | Each line of the agent file, the 11 skills, the references, `CLAUDE.md` and the templates mapped to the behaviour it provides, then rewritten around musts with each behaviour kept. The build skill says to run the project's own tests. `purlin:spec-from-code` applies the criteria and shows what became rules and what was left as plain tests. `purlin:spec <feature> --trim` | Words before and after per file; contradictions found; behaviours dropped on purpose; the skills' own proofs passing before and after |
| 6 | Purlin cut back | Every spec trimmed with phase 5's mode. Tests of cut rules sorted by the plain-test question: kept, folded into a table, moved to one saved-output test per command, or deleted | Rules, proofs, tests and suite time before and after; each cut a second reader disputed |
| 7 | Windows and Mac | Each remaining rule's test judged for whether it could run differently on each system; those tagged; the tagged tests run on GitHub's Windows runner. Phase 4's messages are among them | The tagged list with the reason for each; the Windows result. The run pushes a temporary branch, so the checkpoint before it asks for that |
| 8 | Anchors that carry tests | A design only | The design, and the choice to build it now, later or not |
| 9 | The docs | The README and every page under `docs/` read against the new model and rewritten, short and visual, leading with what the software must do; pages merged or dropped where they repeat. The glossary as the one list, with the word not to use beside each term and a test that holds it. `--next` to `--reserve`, `purlin:audit --all` to `--again`, `--arm-timeout` to `--suite-timeout`, old names accepted. A page for a project coming from 0.10, saying a team updates together | The README and each page, with what was merged or dropped |
| 10 | Elegance and simplicity | A reviewer whose only task is to remove: every command, flag, setting, message, status line and reference is kept only if it earns its place | The counts before and after; what was removed; what the reviewer wanted removed and why it stayed |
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
- A message to the agent on an edit to code a rule covers, or when a turn ends.
