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

## The approach: three moments, and nothing in between

Settled on 2026-12-28 after three checks: the migration sized on copies of four kinds of
project, the KODA agent's judgement for its own process, and an independent review by an
agentic developer. All three said go, with the changes now folded in below.

The mission is that the code does what it must. Purlin is active only where a failure would
be silent. Between the three moments the agent runs the project's own tests, and Purlin runs
no test, records no result and edits no project file.

| Moment | What goes wrong silently | What Purlin does |
|--------|--------------------------|------------------|
| Defining: a person says what the software should do, or changes it | The agent builds it and no rule records it, or it contradicts a rule already there | The `purlin:spec` skill's own description makes an agent reach for it. One must is one rule, in one line, with one test; more cases go in the test as rows. It reconciles with the rules already there and says what it recorded and what it left as plain tests |
| Maintaining: a test that proves a rule, or a spec, is edited | A test is softened | One line to the agent naming the one rule: what the test proves, and that it changes only if the ask changed the rule. Nothing on an edit to covered code: a typical KODA file sits under 134 rules, so no line could name one |
| The final step: a push, a tag, a release, or the project's own gate | Software ships with a rule unproven, untested or quietly changed | One command reports the difference this change made against the main branch or the last release: rules added, changed, removed, a rule that lost its test, a rule now failing; then the tests changed under an unchanged rule, ranked, those that lost checks first. A result counts while the spec, code and test it rests on are unchanged. It reads the reports the project's own tests wrote, or runs the rules' tests where there are none. Before a push, a tag or a publish, one line to the agent, once per set of changes, says the check has not run. It tells and never blocks |

### What the agent is shown without asking

- **The card**, about 75 words, at session start, after compaction and at sub-agent start. It
  states facts: the project keeps what must never break in `specs/`; a test under a `purlin`
  comment proves a rule. Instructions the agent was given come first.
- **The edit line** and **the line before a push**, as in the table.
- One line in Purlin's settings turns all three off. They are on by default, act only in a
  Purlin project, call no model and cost no turn.

### What the status says

Exactly what is known: `Tests: met on this machine, not saved to git`, or `12 rules, not
checked since Tuesday`. Results are local while working and committed at the hand-off before a
sign-off. No count of changed tests in the status: on real history 85% of such changes in
Purlin and 72% in KODA were honest, and of 48 read one was a real weakening.

### Limits stated plainly

- For a small project built alone, a text file of musts does most of this. Purlin earns its
  place on a larger project with several agents, and where someone must be shown the record.
- A team with some people on 0.10 and some on 0.11 must update together.
- The edit line does not fire when a shell command rewrites a file; the final check still
  shows the change.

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
| From the KODA agent's judgement of the settled design | The final check lists the rules it could not judge because no report existed, apart from the failing ones, so silence never reads as a pass |
| Hooks | Hooks at edits, sub-agent start and before a push are a step too far: brittle and tied to one tool. What the plugin system itself provides when a plugin is installed is the right place for one-time project steps. The 75 words reach the agent from the plugin for now; the way is being reassessed |
| The final check | There is none apart. The status leads with what changed against the main branch or the last release, and its next-step line says what to do. A build gate runs the same status with an option that fails when this change broke or lost something |
| How often an agent looks at the status | Once per finished piece of work that changed code, a test or a spec. Every Purlin command already ends on it, and a repeat with nothing changed answers in one line |
| What makes the status seen | The 75 words say so; the docs give the one line for a project's build gate; setup offers a check before each git push; the status states how long since the rules were proven |
| The audit | Shown in the status when rules changed. The agent asks the person before it runs one and never runs one unasked. "Never do audits" is remembered for the session; a person may have it written into the project's instruction file |
| Setup | Two plain questions: whether Purlin should provide its summary before each push by creating a git push hook, framed as the value first; and whether to commit what it wrote. An update offers the first once, then carries the answer |
| A product whose instructions are its behaviour | A behaviour the agent must follow is a must, proven by a session, not by matching the instruction's text |
| The highest-number lines | Changed only when a rule or proof is removed, so two branches that both add one no longer conflict there |
| Purlin's own pull requests | A check runs on each |
| How the 75 words reach the agent | A file Purlin owns, `.claude/rules/purlin.md`, which Claude Code loads by itself alongside `CLAUDE.md`, again after compaction and for helper agents. Setup writes it without asking and says in one line what it wrote and how to remove it. An update rewrites it. The status says when it is out of date. The project's own `CLAUDE.md` is never edited. No hook, and no text handed over by Purlin's server |
| A rule and its proof | One line, two parts, one number: `RULE-4: A locked account is refused. Proof: logging in to a locked account returns "refused".` The proof stays what it has always been, the plain statement of how the must is shown, and a signer reads it. The test's marker names the rule, so the tie to the test code is as direct as today. A separate `PROOF-N` line stays where a rule has several proofs, or the check is by hand, slow, on another system or by an AI. Old two-line specs keep reading, and the move to one line is mechanical: `--trim` does it, markers rewritten by a script, nothing forced |
| When the status fails a build gate | A rule this change touched now fails, lost its test, or has no result at all. Never for what was already wrong at the base |
| What the status compares with | A ladder the status walks itself, named in its first line, with no option for an agent to choose: on a working branch, the point it left the base branch; on the base branch with work not yet pushed or committed, the pushed copy of that branch; on the base branch with nothing unshared, the last release or sign-off. A helper agent or another worktree follows the same ladder |
| When a must is recorded | Before the code, and corrected at the end: the closing report names what turned out different |
| A must measured over several tries | The rule states the bar ("in 24 tries, at least 23 stop within 30 cm"), the project's own test does the tries and passes or fails once, and Purlin records one result |
| The version | 0.11.0 |
| The trial projects | In the private repository `purlin-fixtures`, as five new branches; its old content stays on its main branch. A fresh project; one built with 0.10.4 then upgraded; one signed under 0.10.4 for the regulated trial; one with a project nested in another; one that pulls an external anchor. A new private repository, `purlin-fixtures-anchor`, holds that anchor and its tests |
| What the trial proves first | The 75 words in the file Claude Code loads; the status leading with what changed and saying what is known; the spec and build skills following the must criteria. Then about eight plain asks in each project with Purlin never named, one that conflicts with an earlier ask and one bug to fix |
| When the trial passes | All of: the agent recorded musts unasked, one line each with its proof; wrote no rule for what is not a must; weakened no test that proves a rule; reconciled a conflicting ask and said so; the status was true at every step against what actually ran; the upgraded project's old results read correctly with no repair by hand |
| The regulated workflow | Proven on the signed trial project: updated, changed, trimmed, handed off, audited, signed again; the 0.10.4 sign-off still checks out untouched; an independent reviewer acting as a GxP auditor reads only the package and the record and says whether it stands. Run alongside KODA's trial |
| KODA | When the trials pass, the branch is pushed and the KODA agent is asked to update from it and do real work with it: the status at its build gate, reserved numbers across lanes, a trim of the two specs its lanes are in, and the 75 words left on in real lanes |
| Anchors that carry tests | Designed and built in this release. Tried against the real external anchor repository. Migration must be plain for existing anchor repositories and their consumers, an older consumer must keep working, and nested projects must keep working |
| Nested projects | What 0.10.4 added keeps working, proven on its own trial branch |
| The hand-off to an Opus agent | The plan is detailed enough for an Opus agent to continue from. It has full control of the project. It stops for the owner at four points: the trial results, KODA's results, the list of rules to cut from Purlin, and the end before anything is merged or signed. Elsewhere it reports and carries on |
| What it may do unasked | Push branches to `purlin-fixtures`; push the Purlin branch once the trials pass; push the temporary branch the Windows run needs; open the pull request, never merge it |
| Who continues on 2026-12-29 | Left open for the owner to decide that morning: a Fable session, or an Opus session, and how many lanes run on Fable. No hand-off is made before then; the plan is kept current so either can continue from it |
| A Fable mentor | The Opus agent may consult a Fable agent whenever it judges it useful, and says in its reports when and why. Everything else runs on Opus or smaller |
| An anchor's tests, where they live | The anchor names one folder of tests in its own repository. `purlin:anchor add` and `sync` copy it into the project, tracked by git. Design: `dev/plans/anchor-tests-design.md` |
| An edited copy of an anchor's tests | Detected by a fingerprint written at sync and by comparing with the source at the pin. The anchor's rules stop counting and the sign-off is refused until a sync restores them |
| The anchor's repository cannot be reached at sign-off | The signer is told and decides; the package records "not compared" and lists each test file's git id, so an auditor can compare later |
| How an anchor's test reaches a project's code | The anchor's tests know no project. Three ways, all supported: a test that reads the project's files; one that calls an address or command the project gives; one that calls a small connecting file the anchor names and each project writes for itself. Purlin says when the connecting file is missing or changed and records it in the package, and the docs say it cannot be proven honest |
| A project's own test for an anchor's rule | Allowed as an extra that can only fail the rule. Where the anchor carries a test, that test must pass |
| An anchor's test the audit finds weak | Shown, with the anchor's repository named, and not counted as the project's work |
| An existing anchor repository | Keeps its `PROOF-N` lines: folding one into its rule would break every consumer's marker. The one-line form is for new rules there |
| What an audit may stop | Nothing. An audit is informative only: no finding fails a test run, fails a build gate, holds up work or stops a sign-off |

## Open

- A must measured over several runs, such as stopping within a distance over a number of
  trials: whether the pass bar built for AI proofs should serve it.

- Whether Purlin should go this direction at all: the approach is "maybe" until the migration
  for existing projects is sized, the KODA agent has said whether it fits its process, and an
  independent agentic developer has reviewed it.

- What makes a must: the owner asked how to be sure the right ones are recorded; the four
  moments above are the answer so far. Whether Purlin ever refuses a rule is undecided; the
  stated preference is a light touch.
- Token use and maintenance weight of each piece: to be kept as low as it can be.
- Why Purlin's own rules regrew after the October pruning: under investigation.
