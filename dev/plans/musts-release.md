# Plan: 0.11.0, specs are musts

Status: proposed on 2026-12-28, fourth version, not approved. Nothing is pushed until the
owner says. The decisions are in `research-2026-12/musts-direction.md`, the measurements beside it.

## What the release is

A spec lists what may never break. The agent learns the project has rules from 75 words the plugin gives it,
reaches for `purlin:spec` when a person says what the software must do, runs the project's own
tests while it works, and looks at the status once per finished piece of work. The status
always leads with what changed and what is unproven. Proof is on demand, and an audit is run
only after the person says yes. Small and large projects, informal and regulated,
use the same three layers and differ only in how often they ask for proof.

It also carries what is built: the fixes to PR #16, the `base` setting, `purlin:test --list`,
number reservations, AI proofs with a pass bar, and the fixes from the upgrade test.

## The phases

One release, proven in order. Each phase ends at a checkpoint: a report to the owner, who may
redirect. Phase 3 is a trial on real projects, and its result decides whether the rest goes
ahead as written. Which model drives the work from 2026-12-29, and which models its lanes run on, is left
open for the owner to decide that morning: a Fable session, an Opus session with a Fable
mentor, or more Fable lanes. Until then lanes run on Opus, labelling and small edits on
Sonnet. Purlin ships no hook into the agent's tool.

| # | Phase | What it produces | The checkpoint shows |
|---|-------|------------------|----------------------|
| 0 | Land what is built (done) | The two finished branches merged; the full test pass; the golden check | 2,212 passed, 17 skipped; dashboard 170 passed; golden `same` |
| 1 | The words (drafted) | `references/musts.md`; `dev/plans/musts-words.md` with the 75 words, the status's lead, the status wording, the `purlin:spec` description and the closing report | All of it, to read |
| 2 | The status carries the answer | The status leads with what changed against the main branch or the last release: rules added, changed, removed, a rule that lost its test, a rule now failing, a rule not proven since it changed, and apart from those the rules it could not judge. The tests changed under an unchanged rule, ranked, in the detail. One option makes it fail for a build gate when this change broke or lost something. A repeat with nothing changed answers in one line. Results count by content, stay local while working and are committed at the hand-off; the status says exactly what is known. Reports the project already writes are read, with the age check corrected and the machine named. The two highest-number lines change only on a removal | The status on Purlin; its time, first run and repeat |
| 3 | The trial | The status in a copy of KODA's gate reading its real reports, and on a small project from first ask to hand-off | What it reported, what was noise, what the KODA agent says of it. The owner decides whether phases 4 to 11 stand |
| 4 | How the agent learns the project has rules | The 75 words in a file Purlin owns, `.claude/rules/purlin.md`, which Claude Code loads by itself, again after compaction and for helper agents. Setup writes it without asking and says in one line what it wrote and how to remove it; an update rewrites it; the status says when it is out of date. Setup redesigned in plain language with two questions: whether Purlin should give its summary before each push by creating a git push hook, framed by what it gives; and whether to commit. An update offers the first once and carries the answer | The words reaching a session, a compacted session and a helper; setup and update run on a new project and on a 0.10 one |
| 5 | The instructions and every markdown file | Each line of the agent file, the 11 skills, the references, `CLAUDE.md` and the templates mapped to the behaviour it provides, then rewritten around musts with each behaviour kept. The agent looks at the status once per finished piece of work, runs the project's own tests, and asks before an audit. `purlin:spec-from-code` applies the criteria and shows what became rules and what was left as plain tests. `purlin:spec <feature> --trim` | Words before and after per file; contradictions found; behaviours dropped on purpose; the skills' own proofs passing before and after |
| 6 | Purlin cut back | Every spec trimmed with phase 5's mode; a behaviour its instructions make an agent follow stays a must, proven by a session. Tests of cut rules sorted by the plain-test question: kept, folded into a table, moved to one saved-output test per command, or deleted. A check on Purlin's own pull requests | Rules, proofs, tests and suite time before and after; each cut a second reader disputed |
| 7 | Windows and Mac | Each remaining rule's test judged for whether it could run differently on each system; those tagged; the tagged tests run on GitHub's Windows runner | The tagged list with the reason for each; the Windows result. The run pushes a temporary branch, so the checkpoint before it asks for that |
| 8 | Anchors that carry tests | Built to `anchor-tests-design.md`: the anchor names a folder of tests; `add` and `sync` copy it into the project; an edited copy is detected and stops the rules counting; the connecting file is named, watched and recorded; the package shows source, pin and each test file's git id. A new private repository, `purlin-fixtures-anchor`, with three versions (rules only; tests added; a rule and its test changed). Existing anchor repositories and older consumers keep working | The trial in order: pull and run; break the code; edit the test, a helper and the fingerprint; move the pin; use 0.10.4; a nested child; Windows; sign, then a second reader verifies from the package and the anchor repository alone |
| 9 | The docs | The README and every page under `docs/` read against the new model and rewritten, short and visual, leading with what the software must do, and saying plainly what Purlin does not do: it does not replace a review or a live trial. The line a project adds to its own build gate. The glossary as the one list, with the word not to use beside each term and a test that holds it. `--next` to `--reserve`, `purlin:audit --all` to `--again`, `--arm-timeout` to `--suite-timeout`, old names accepted. A page for a project coming from 0.10, saying a team updates together | The README and each page, with what was merged or dropped |
| 10 | Elegance and simplicity | A reviewer whose only task is to remove: every command, flag, setting, status line and reference is kept only if it earns its place | The counts before and after; what was removed; what the reviewer wanted removed and why it stayed |
| 11 | Proving it | The full test pass; AI proofs on the real model; an independent critical review; the upgrade tried on a small project and a copy of KODA. The natural-use trial: an agent given a run of asks in a sample project, in one long session with helper agents, with Purlin never named, then the rules and tests it left are read | The review's findings and what was done about each; the trial's result. Then the owner decides on the push, the evidence and the sign-off |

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
- Let an audit finding stop anything: a test run, a build gate, a sign-off.

## Not in this release

- An id that two branches cannot both take. Looked at after KODA upgrades.
- A check the builder cannot read at all. Phase 8 builds the lighter form.
- A trial with and without specs.
- Any hook into the agent's tool: on an edit, at a helper's start, before a push or when a turn ends.
