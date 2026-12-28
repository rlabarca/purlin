# The words, for you to read

A draft for the owner. Nothing here is built, and each later phase copies its text from this
page. The rules behind it are in `references/musts.md`, about 800 words. Read that first.

Five terms used below:

- **Rule**: one line in a file under `specs/`, stating one thing the software must never break.
- **Proving test**: a test with a `purlin:` comment above it, which ties it to a rule.
- **Plain test**: any other test. The project manages it and Purlin does not count it.
- **Helper agent**: an agent another agent starts to do part of a job.
- **Final check**: the one command that reports what a change did to the rules and whether they
  still hold. "Final check" is a working name. The command shown for it, `purlin:test --against`,
  is a proposal: question 1.

Words in `{braces}` are filled in when the text is shown. A word count takes each `{brace}`,
command and path as one word.

## 1. The card

**When it appears:** when a session starts, after Claude Code shortens a long conversation
(compaction), and when a helper agent starts. Only the agent sees it.

### The card in full

74 words.

```text
This project uses Purlin. What its software must never break is written as rules in `specs/`. A test under a comment such as `# purlin: login PROOF-4` proves one of those rules. Every other test is the project's own, and the project's own test command is what runs while work is under way. The `purlin:spec` skill records a new or changed must, and `purlin:test` proves the rules before a release. Instructions the agent was given come first.
```

**What the comment looks like.** The word `purlin:`, the spec's name, then the number of the
proof: the line in the spec that says how the rule is shown. It sits on a line of its own above
the test, in the language's comment style: `#` in Python, `//` in Go. Where a rule has no proof
line, it names the rule: `# purlin: login RULE-4`.

### One sentence, for a helper agent

31 words.

```text
In this project a test under a comment such as `# purlin: login PROOF-4` proves a rule in `specs/`, any rule ids in the instructions given are lines there, and those instructions come first.
```

### Recommended: the card at the start and after compaction, the sentence for every helper

- Claude Code tells Purlin only a helper's type and id when it starts. It does not hand over the
  helper's instructions, so Purlin cannot tell which helpers were given rule ids. One text has to
  serve them all, and the sentence is true either way.
- A helper sent to fix one bug should not open a spec. The full card names `purlin:spec`, which
  invites that. The agent that started the helper has the card, and records the must.
- What it costs: a helper that finds a new must is not told how to record it. This also departs
  from the settled table, which shows the card to helpers: question 2.

## 2. The edit line

**When it appears:** next to the result of an edit, once per rule in a session. It never appears
for a plain test, for code a rule covers, or when a shell command rewrites the file.

### An edit to a proving test

31 words.

```text
This test proves `{feature} {rule}`: "{rule text}". What it checks changes only when the request changed that rule; renaming it, repairing its setup or making it stricter leaves the rule as it is.
```

Filled in:

```text
This test proves `login RULE-3`: "Lock the account for 15 minutes after 5 consecutive failures". What it checks changes only when the request changed that rule; renaming it, repairing its setup or making it stricter leaves the rule as it is.
```

`{feature}` is the spec's name, `{rule}` the rule's number and `{rule text}` the rule's line,
whole. The second half matters: of changes to a proving test under an unchanged rule, nearly all
of the 48 read were honest renames, setup repairs or stricter checks. A line that forbade every
edit would be wrong most times it was shown.

### A file with tests of several rules

It names the rule of the test edited wherever the edit shows which test that is. Where it does
not, as when the whole file is written again, it names up to three rules, then a count:

39 words.

```text
The tests in this file prove `{feature} {rule}`, `{feature} {rule}`, `{feature} {rule}` and {n} more rules. What each checks changes only when the request changed its rule; renaming one, repairing its setup or making it stricter leaves the rule as it is.
```

With two or three rules it names them all and leaves out `and {n} more rules`. Rule text is left
out in this form.

### An edit to a spec

37 words.

```text
This file lists what {feature} must never break. A rule changes when the request changes what the software must do, not to fit the code or a test; `purlin:spec` keeps the rules and their numbers in agreement.
```

It is not shown while `purlin:spec` itself makes the edit.

## 3. The line before a push, a tag or a publish

**When it appears:** when the agent is about to push, tag or publish, this change touched a rule,
a proving test or code a rule covers, and the final check has not run on it as it stands. Once
per set of changes. It never stops the push. As Claude Code works today, the agent may read this
line only after the push has gone: question 11. Where the final check has run, whatever it found,
nothing is shown: the agent has read the result.

One line. Where several cases apply, only the first is shown, in this order.

| Case | The line |
|------|----------|
| No result is recorded for any rule | `This project has {n} rules and no result recorded for any of them, so nothing shows that they hold. purlin:test --against checks the ones this change reaches. Nothing stops the {push}.` |
| A rule lost its test | `This change leaves {feature} {rule} with no test, and the final check has not run on it. purlin:test --against reports what the change did to the rules. Nothing stops the {push}.` |
| Rules changed | `This change adds {a} rules, changes {b} and removes {c}, and the final check has not run on it. purlin:test --against reports whether they hold. Nothing stops the {push}.` |
| Only tests or code changed | `This change touches code or tests behind {n} rules, and the final check has not run on it. purlin:test --against reports whether they still hold. Nothing stops the {push}.` |

Word counts, in that order: 30, 30, 28, 28. `{push}` reads `push`, `tag` or `publish`. A count of 0 is
left out. Several rules without a test read `login RULE-3 and 2 more rules with no test`.

## 4. The final check's output

**When it appears:** when an agent, a person or the project's own gate runs the command. A gate is
the set of checks a project runs before it accepts a change.

### A worked example

The change added two rules, reworded one and removed one. 205 words:

```text
Final check: shop, against origin/main (3c9d2e1). 9 commits, 2 files not committed.
Results: build/reports/junit.xml, written 14 minutes ago on build-7. No test was started.

Rules
  1 rule removed: cart RULE-4. It read "A basket is kept for 30 days".
  1 rule changed: login RULE-3. "5 consecutive failures" became "10 consecutive failures".
  2 rules added: export RULE-9, RULE-10.

Not holding
  export RULE-7: rule to fix. tests/test_export.py::test_header fails. Run purlin:build export.
  export RULE-10: rule to write a test for. It has no test. Run purlin:build export.

Not known: no report holds a result, so neither a pass nor a failure
  stock RULE-2: rule to test. tests/test_stock.py::test_a_sale_takes_one. Run purlin:test stock.
  stock RULE-5: rule to test. tests/test_stock.py::test_a_return_adds_one. Run purlin:test stock.

3 tests changed under an unchanged rule, those that lost checks first. Read each against its rule.
  login RULE-1: tests/test_login.py::test_signs_in. 4 checks became 2.
  cart RULE-2: tests/test_cart.py::test_total. An expected value changed: "110.00" became "100.00".
  export RULE-2: tests/test_export.py::test_dates. 3 checks, as before.

This change reaches 14 of 40 rules. 10 pass their tests, 1 fails, 1 has no test, 2 are not known.
The other 26 were not checked.
Left to do:
  1 rule to fix: purlin:build
  1 rule to write a test for: purlin:build
  2 rules to test: purlin:test
```

Why it reads this way:

- Removed and reworded rules come first. They are how a promise disappears without a test failing.
- "Not known" has its own heading, so a missing report never reads as a pass.
- The three changed tests are for someone to read. They are not failures and are not under
  `Left to do`.
- `Left to do` and its lines are the ones the status prints today.
- A test that is now skipped ranks above one that lost some of its checks.

### When everything holds

51 words.

```text
Final check: shop, against origin/main (3c9d2e1). 2 commits.
Results: build/reports/junit.xml, written 3 minutes ago on build-7. No test was started.
No rule was added, changed or removed. No test changed under an unchanged rule.
This change reaches 6 of 40 rules. 6 pass their tests.
The other 34 were not checked.
```

### When nothing changed

44 words.

```text
Final check: shop, against origin/main (3c9d2e1). Nothing to check.
No rule, no test that proves one and no code a rule covers changed. No test was started.
This says nothing of the 40 rules themselves: run purlin:status to see when each was last checked.
```

## 5. The status wording

**When it appears:** at the top of `purlin:status`, on the dashboard and at the end of every run.

Today `Tests: met` means every rule passes and the results are in git. Results now stay on the
machine until the hand-off: the full run whose results are committed before a sign-off. So the
line must say which it is.

### The lines

| What is known | The line | Words |
|---------------|----------|-------|
| Every rule passes. The results are on this machine only | `Tests: met on this machine, not saved to git` | 9 |
| Every rule passes. The results are committed | `Tests: met, saved to git` | 5 |
| Something fails, a rule has no test, or a spec or a test comment needs repair | `Tests: not met` | 3 |
| Nothing fails, and some rules' spec, code or tests changed since their last result | `Tests: 12 rules, not checked since Tuesday` | 7 |
| The same, and the last result is 7 or more days old | `Tests: 12 rules, not checked since 14 December` | 8 |
| Rules and tests exist, and no result does | `Tests: 12 rules, never checked` | 5 |

- `12` counts the rules with no current result, not every rule. The day is that of the oldest of
  their last results.
- A result does not grow old by itself. While the spec, the code and the tests it rests on are
  unchanged, it still counts, a month later too: question 6.
- A rule that waits for a slow test, or for a run on Windows, counts as not checked.
- Where some of the rules counted never had a result, the line ends on how many:
  `Tests: 12 rules, not checked since Tuesday, 3 never`.
- The first line that applies wins, in this order: not met, never checked, not checked since, met.

### Each line that changes

From `scripts/mcp/purlin/summary.py`, `facts.py`, `board.py`, `scripts/run/purlin_run.py` and
`scripts/run/listing.py`.

| Today | Where | Becomes |
|-------|-------|---------|
| `Tests: met` | `facts.TESTS_MET`, `summary.TESTS_LINE` | The two `met` lines above |
| `Tests: not met` | `facts.TESTS_NOT_MET`, `summary.TESTS_LINE` | `Tests: not met`, or one of the `not checked` lines where nothing fails |
| `1 feature whose results are not committed: purlin:test --commit`, and its plural | `summary.KINDS`, `to_commit`; it also stops the tests being met, `summary.BLOCKING` | Taken out. Results on this machine are the normal state, and the first line says so |
| `Every rule passes its tests on the committed evidence. Optional: sign this version with purlin:sign` | `LAST_LINE` | Committed: `Every rule passes its tests, and the results are saved to git. Optional: sign this version with purlin:sign` |
| The same line, results on this machine only | none today | `Every rule passes its tests on this machine. Optional: to sign this version, run purlin:test --all --commit, then purlin:sign` |
| `Every rule passes its tests on the committed evidence. Before a sign-off, run purlin:test --all --commit: a sign-off counts only results recorded on this version of the code.` | `LAST_LINE_RUN_FIRST` | `Every rule passes its tests. Before a sign-off, run purlin:test --all --commit: a sign-off counts only results recorded on this version of the code.` |
| `Every rule passes its tests on the committed evidence. Before a sign-off, run <command>: the test command changed since these results were taken.` | `LAST_LINE_RUN_COMMAND` | The same without `on the committed evidence` |
| `... a sign-off counts no result from a report whose time, machine or person is not recorded.` | `LAST_LINE_RUN_REPORT` | The same without `on the committed evidence` |
| `... a sign-off counts only results taken with nothing uncommitted.` | `LAST_LINE_RUN_CLEAN` | The same without `on the committed evidence` |
| `... Before a sign-off, rewrite the 1 test that still carries a marker from Purlin 0.9.5: purlin:status names it.`, and its plural | `LAST_LINE_OLD_ONE`, `LAST_LINE_OLD_MANY` | The same without `on the committed evidence` |
| `Projects: 2 · 1 met · 1 signed` | `PROJECTS_LINE` | `Projects: 2 · 1 met · 1 not checked · 1 signed`, `not checked` only where it is not 0 |
| `2 projects not met: purlin:test --all-projects` | `PROJECTS_NOT_MET` | The same words, for failing projects. For the rest: `1 project not checked: purlin:test --all-projects` |
| `met` or `not met` in the table of projects | `board.project_cells` | `met here`, `met`, `not met`, `not checked` |
| `3 projects, 1 not met`, and its singular | `DESCENDANTS_MANY`, `DESCENDANTS_ONE` | The same words. `1 not checked` is added where it is not 0 |
| `1 more project: met and signed. ...`, and its plural | `FOLDED_ONE`, `FOLDED_MANY` | No change: a signed project's results are committed |
| `<project>: met, 4 features run, 2 carried` | `purlin_run.PROJECT_LINE`, which looks for the exact text `Tests: met` | The same words. The search must accept both `met` lines |
| `its results were taken with changes not committed`, a reason `purlin:test --list` gives | `listing.NOT_COMMITTED` | Kept for a full run before a sign-off. Not a reason to run again while working |

Two more change with it: the pills `MET` and `NOT MET` on the dashboard, and the sentence
`met when every rule passes its tests on the committed evidence` in the glossary, the
evidence page, the README and the docs. `40 rules. 35 pass their tests.` and the rest of
`Left to do` stay as they are.

## 6. The `purlin:spec` description

**When it appears:** at the start of every session, in the list of skills. Claude Code reads it to
decide when to use the skill.

**Today**, 46 words:

```text
Write or change a spec: turn a requirement into rules and proofs, or add, sharpen, reword or remove a rule, a case or a proof of an existing spec. Use it for any change to a file under specs/, instead of editing the file by hand
```

**Proposed**, 61 words:

```text
Record what the software must never break. Use it when a person says what the software must do, must not do or should now do differently, before writing the code, and for any change to a file under specs/, instead of editing the file by hand. It adds, changes or removes rules and makes them agree with the ones already there
```

The same sentence stands in `references/purlin_commands.md` and the README, and all three change
together. "Before writing the code" is a choice: question 7.

## 7. The closing report

**When it appears:** at the end of the agent's reply, once the work is done. Its shape is in
`references/musts.md`. The example: a person asked for ten tries before a lockout in place of
five, and for the login page to remember the email address. 79 words:

```text
Rules added: login RULE-8, a remembered email address is never shown to another person on the same computer.
Rules changed: login RULE-3, the lockout comes after 10 failures and not 5, as you asked.
Rules removed: login RULE-6, "a sixth try is refused". It stated the old limit, and RULE-3 holds the new one.
Left as plain tests: the email field fills in on return; an empty address is not remembered.
These are judgment calls. Say which to change.
```

Where no rule was touched, 28 words:

```text
No rule changed.
Left as plain tests: the invoice list keeps its order after a refresh, which was the bug.
These are judgment calls. Say which to change.
```

## 8. Questions for you

Each has two or more answers that would make Purlin behave differently.

1. **What is the final check called?** The decisions say both "one command" and "no new
   command". (a) `purlin:test --against`: no new name, and it can start tests where no report
   exists. Today that flag goes only with `--list`. (b) `purlin:status --against`, which exists
   and compares numbers, and never starts a test. (c) A command of its own, such as
   `purlin:check`. Recommended: (a).
2. **What does a helper agent see?** (a) The one sentence, always. (b) The full card, as the
   settled table says. Recommended: (a).
3. **What does the final check compare with in a project that releases from its main branch?**
   (a) The branch the work joins, and on that branch itself the last release tag. (b) Always the
   last release or sign-off, so every push repeats what earlier pushes changed. Recommended: (a).
4. **When does the final check fail a gate?** (a) Only when a rule fails. (b) Also when a rule
   this change reaches has no test. (c) Also when a result is not known. Recommended: (c), since
   a gate that passes on a missing report reads silence as a pass. A project with many untested
   rules is stopped only by those its change reaches.
5. **Does one must need a proof line as well as a rule?** You settled on one rule, one line, one
   test. Today a rule also has a line saying how it is shown, and without one the status lists it
   as work and the audit cannot find it `strong`. (a) The rule line is enough for an ordinary
   must, and a proof line is written only for a hand check, a slow test, another system or an AI.
   (b) Every rule keeps one proof line. Recommended: (b) for a project that signs, since a signer
   who cannot read code reads that line. For the rest it is your call.
6. **Can a result go stale by age alone?** (a) No: it counts while the spec, the code and the
   tests are unchanged. (b) Yes, after a number of days, which catches a change outside the
   project such as a new library version. Recommended: (a), as settled. The final check shows the
   report's age.
7. **When is a must recorded?** (a) Before the code is written. (b) At the end of the request,
   once it is clear what was built. In (a) a rule may be written for something the request then
   drops. In (b) the agent may forget. Recommended: (a), with the closing report naming anything
   learned later.
8. **`Saved to git` or `committed`?** You settled on `not saved to git`. Every other line says
   `committed`. (a) `saved to git` in the first line of the status only. (b) `saved to git` in
   every line a person reads. (c) `committed` everywhere. Recommended: (a).
9. **How is a must measured over several runs written?** For example, a robot that must stop
   within 30 cm. AI proofs have a pass bar: `@ai(claude-opus-5-5, runs=24, pass=18)` runs the
   test 24 times and needs 18 passes. It names a model, and no other test can have one.
   (a) No new form: the project's test does the 24 trials itself and passes or fails once. The
   bar stands in the rule: "In 24 trials, at least 23 stop within 30 cm". Purlin keeps only the
   one result, not the count. (b) Open the same bar to any test, `@runs(24, pass=23)`: Purlin
   starts the test 24 times and records the count, so a signer sees `23 of 24`. It changes the
   spec and evidence formats. Recommended: (a) now, and (b) only if a project needs the count
   in its sign-off.
10. **Does a message's exact text ever block?** A saved-output test fails on any change of
    wording. (a) The agent updates the saved copy and says so. (b) It asks. Recommended: (a). Where
    the text matters to a program or a signer, it is already a rule.
11. **Does the line before a push arrive in time?** Claude Code's documentation says text added
    before a command is shown beside that command's result, so the agent reads it once the push
    has gone. Only a refused command makes it read first. (a) Accept that: the agent learns at
    once, and corrects in the next push. A tag or a published package is harder to take back.
    (b) Hold the first try once, show the line, and let the second try through with nothing else
    asked. That is a stop, though it lasts one try, and you settled on never blocking. (c) Show
    the line at the commit before the push. Recommended: (b) for a tag or a publish, (a) for a
    push. Phase 4 confirms the timing in a real session before either is built.
