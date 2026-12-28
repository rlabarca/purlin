# Musts: the direction discussed on 2026-12-28

A record of a discussion, not a plan. Nothing here is built. 0.11.0 is paused for it.

## What a spec is for

- A spec lists what may never break. The code is the permanent record of the system.
- Agents do the work. An engineer or PM gives asks piece by piece; the agents keep the musts
  consistent as the asks change. QA reviews musts and signs off where the work is regulated.
- People rarely read specs. The value is trusting agents to build, with a record of what the
  software must do that is not violated.
- The same tool serves a GxP audit and lighter work. What differs is how much confidence a
  project asks for.

## The test every design is held to

Purlin adds value with little overhead, and agents use it naturally: the agent does what it
would do anyway, and Purlin's part happens without the agent or the engineer naming it. KODA is
the case to design for: a large project built by agents with nobody watching closely, which
kept the specs and markers and stopped running Purlin's tests, with no one noticing.

## The approach: guide at the moment, detect from git, prove on demand

The mission is that the code does what it must. Four things have to hold: the musts are
recorded, each has a test that proves it, that test passes on the code that ships, and nobody
quietly weakens a must or its test. Purlin is active only where a failure would be silent.

| Layer | What it does | What it costs |
|-------|--------------|---------------|
| Guide at the moment | A card of about 80 words when a session starts or resumes after compaction, and when a sub-agent starts. One line when an agent edits code a rule covers (the rules, and where their tests are), a test that proves a rule, or a spec (what it proves; change it only if the ask changed the rule) | No model call, no test run, no extra turn. Nothing outside a Purlin project. Ships with the plugin and changes no project file |
| Detect from git | Rules with no test; rules added, changed or removed; a test changed under an unchanged rule. Shown in the status, drift, the audit's selection and the sign-off walk | A read of files and git. Nothing stored |
| Prove on demand | `purlin:test` at a build gate, a hand-off or on request; a report the project already writes is read then. The audit and the sign-off for those who want more | Chosen by the project |

### The three moments Purlin acts at

| Moment | What goes wrong silently | What Purlin does |
|--------|--------------------------|------------------|
| Defining: a person says what the software should do, or changes it | The agent builds it and no rule records it, or it contradicts a rule already there | The card and the `purlin:spec` skill's own description make the agent reach for `purlin:spec` first. It applies the must criteria, reconciles with the rules already there and says what it recorded. On the first edit of code no rule covers, once a session, one line asks whether the ask adds something that must never break |
| Maintaining: code a rule covers, a test that proves one, or a spec is edited | A test is softened, or the tests that guard the code are not run | One line naming the rule, where its tests are, and that the test changes only if the ask changed the rule |
| The final step: a push, a tag, a release, or the project's own gate | Software ships with a rule unproven, untested or quietly changed | One command gives the verdict with an exit code: every rule has a test, each passed on this commit, and what changed since the last sign-off. It reads the reports the project's own final tests wrote, or runs the rules' tests where there are none. A project puts that command in its own final step. Where there is no such step, one line before a push, a tag or a publish says what is unproven, once per state, and never blocks |

While an agent works, Purlin runs no test, records no result and edits no project file. The
agent runs the project's own tests. No note fires when a turn ends: it would cost a turn at every
stop, and what it would ask for is already computed from git. No setting turns the notes on or
off: they act in a Purlin project and nowhere else, and Claude Code's own switch stops them.

Checked in Claude Code's documentation on 2026-12-28: a sub-agent does not inherit the Purlin
agent file; after compaction earlier instructions survive as a summary; a plugin's notes fire
inside sub-agents and need no project file; a note on an edit does not fire when a shell command
rewrites the file, which the git layer still catches.

## Decisions

| Question | Decision |
|----------|----------|
| A new ask conflicts with a must | The agent reconciles the musts, builds, and reports which musts changed, which were removed and why. It stops only where the ask is ambiguous |
| Which tests cover musts | The marker is the line. A test with one proves a must and is tracked. A test without one is a plain test the code owns, and Purlin ignores it |
| A record of changes to musts | Nothing is stored. One command computes from git the net difference in musts since the last sign-off or a named commit: each must added, changed or removed, once, with the commit message that caused it |
| A test softened under an unchanged must | Named in that same list. The audit runs on those on request, and the agent names them when it offers the audit |
| Getting the right musts over time | The agent says at the end of each ask what it recorded as musts and what it left as plain tests; a bug no must caught may become a must; a must whose behaviour or test is gone is named until retired; a signer reviews the list and its net changes |
| Where the list shows | A count line in `purlin:status` when something changed, the full list in `purlin:drift`, the softened tests in `purlin:audit`'s default selection, and the list in the `purlin:sign` walk. No new command |
| A judgment call on what is a must | The agent decides, keeps moving, and says which items it recorded as musts and which it did not, as judgment calls. A person may tell it to ask on each such choice instead |
| Purlin's own specs | Cut back to musts, and delete the tests that go with the cut rules |
| The must criteria | One reference file holds them; the spec skill applies them |
| A bug no must caught | A must only where the harm test passes; otherwise a plain regression test naming the bug. The agent reports which |
| Message wording | One saved-output test per command. A rule only where a program or a signer depends on the exact text |
| A count at each release | Musts added and removed since the last release, computed from git |
| Agent instructions | A full audit of the agent file, the skills and the references for token use, clarity and contradiction. Restructured around musts by editing what exists, with every behaviour a line provides kept; no rewrite from nothing, no word budget |
| The release | One release holds everything: PR #16's fixes, the features built, stochastic AI proofs, the musts model, the pruning, the instruction audit, the vocabulary and the message |
| How it runs | One plan first, then phases with a checkpoint after each. Nothing is pushed until the owner says |
| Which plain tests an agent keeps | No list of kinds. One question per test: does it name a wrong result a user or another part would see; did it fail before the change; does it run the real code and not a fake written for the test; does no existing test already fail for it. Any no: drop it or fold it into a table. Never kept: a test that restates a constant or source text, one that only checks a mock was called, one on a hand-made fake where the real code could run |
| Holding plain tests down | One line in the status (plain tests passed, failed, time); figures at each release (added, removed, tests per 100 code lines, suite time); a row in a table of cases in place of a near-copy; a behaviour's tests deleted in the commit that removes it |
| A plain test fails after a deliberate change | Repair it when its claim still holds, delete it when the change removed the claim, and say which. Ask only when the change was not meant to touch that behaviour |
| The tests of Purlin's cut rules | Sorted by the same question: kept as plain tests, folded into tables, moved to saved-output tests, or deleted |
| The word | A rule states a must. `RULE-N` and every file stay as they are; the docs explain a rule as something the software must do |
| Existing projects | Nothing is forced on upgrade. On request, the agent sorts one spec's rules by the must criteria, proposes the cuts and what happens to each test, and applies them after a yes. A mode of the spec command |
| Numbering | The reservations as built. KODA's conflict rate is looked at after it upgrades; the id format changes later only if needed |
| Tests the builder cannot change | An anchor that carries its tests as well as its rules, owned outside the building agent's reach. Designed in this release's plan as an optional phase, decided at a checkpoint |
| The mode that sorts an existing spec | `purlin:spec <feature> --trim` |
| The term | Plain test: a test tied to no rule |
| Purlin and plain tests | The project manages them. Purlin does not run, count, record or show them, and no sign-off checks them. The earlier status line and release figures for plain tests are withdrawn |
| Windows and Mac | Find which of the remaining rules' tests could run differently on each system, tag those, and run only the tagged tests on GitHub's Windows runner |
| Specs written from existing code | `purlin:spec-from-code` applies the same must criteria, and ends by showing what it turned into rules and what it left as plain tests, as judgment calls the person may overrule |
| When results are committed | Local while working, in a folder git ignores. Committed at the hand-off before a sign-off. The status says which it is showing |
| Touching the project | Purlin is passive and opportunistic about how it gathers what it knows, and changes as little of the project as it can. The owner adds Purlin, has the agent write code, and the right rules and tests are kept alongside the project's own tests |
| Reaching the agent | A short line when something is wrong is liked. It has to hold through a long session that forgets, and for the sub-agents such a session starts |
| Firmness at the final step | Tell, never block. The note states what is unproven and the agent decides. The verdict command fails only where a project put it in its own gate |

## Open

- Whether Purlin should go this direction at all: the approach is "maybe" until the migration
  for existing projects is sized, the KODA agent has said whether it fits its process, and an
  independent agentic developer has reviewed it.

- What makes a must: the owner asked how to be sure the right ones are recorded; the four
  moments above are the answer so far. Whether Purlin ever refuses a rule is undecided; the
  stated preference is a light touch.
- Token use and maintenance weight of each piece: to be kept as low as it can be.
- Why Purlin's own rules regrew after the October pruning: under investigation.
