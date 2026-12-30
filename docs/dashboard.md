# The dashboard

The dashboard shows where every rule stands, so you do not have to read a spec file. It is one
HTML file. It needs no server, no build step and no network.

## Open `purlin-report.html` anywhere

It sits at the project root. `purlin:status --open` opens it in your default browser, or in the
browser pane of the Claude Code desktop app; the status names it on its fourth line,
`Dashboard: purlin-report.html (purlin:status --open opens it)`. The page holds its own
data, so it needs no other file beside it: it opens the same from disk, in a browser pane that
takes a snapshot of a local file, such as the one in the Claude Code desktop app, as an email
attachment, or published as an artifact.

```mermaid
flowchart LR
    C["<b>A command</b><br>purlin:status, purlin:test,<br>purlin:audit or purlin:sign"] -->|each writes, data inside| B["<b>The board</b><br>purlin-report.html"]
    B -->|press a rule| R["<b>One rule</b><br>its proofs and tests"]
```

- **The page shows the last command.** Nothing writes the page in the background. An edit you
  make shows up after the next of those four commands, once you reload the page.
- **Each checkout has its own page.** Git ignores it.
- **With no data, the page names the command that writes it.**
- **A copy you send carries what the board shows.** That includes rule text, test names, the
  audit's findings with the lines of code around each planted bug, and the email address of
  each person who signed.

## The top bar states the two facts

```
main at a1b2c3d, written 06:42 EDT
```

The header line is the branch, the commit the command ran on, and the time in your own
timezone. Beside it are two boxes:

| Box | What it reads |
|---|---|
| `Tests` | `met` where every rule's tests pass on the committed evidence, `not met` otherwise. `, 27 reused` follows where 27 results come from earlier runs |
| `Sign-off` | `signed 0.1.0 at a1b2c3d`, in green; `signed 0.1.0, 4 commits since`, in amber; or `not signed` |

## The board counts the rules and lists every spec

![The board: the header line naming the branch and commit, the Tests and Sign-off boxes, the count boxes, the notices, the Anchors section, and the specs under their categories](images/dashboard-board.png)

**Count boxes.** A box is green once its count is complete, and amber until then.

| Box | What it counts |
|---|---|
| `No proof` | the rules no proof line names |
| `Passing` | the rules that pass their tests, with the project's total beneath, as `11 RULES TOTAL`, and how many of them an AI graded |
| `Failing` | the rules whose tests failed, in red; it is there only while one fails |
| `Strong` | the rules the audit found strong; it is there once an audit has run |

**Notices.** Below the boxes, one per line, are the warnings and the lines of information the
status prints in the terminal. One more says when the working tree has uncommitted changes.
A model that gave no answer stays listed, as `model not reached`, until a run reaches it.

**Columns.** A column the project does not reach is absent.

| Column | It reads | Meaning |
|---|---|---|
| `Spec` | `invoice` | the feature's name, or an anchor's |
| `Rules` | `16` | how many rules the spec has |
| `Proofs` | `5 · 1 no test` | how many proofs the spec holds, then how many have no test |
| `Tests` | `3 of 4 · 1 partial` | how many rules passed, then how many are `by hand`, `partial` or `failing` |
| `Strong` | `2 of 4` | how many rules the audit found strong, of those that pass their tests |

Each cell reads the same characters as the status table in the terminal. Hover over a cell for
when it ran, who ran it and on which operating system.

**Rows.** Anchors have a section of their own, headed `ANCHORS`. The other specs are grouped by
category under a band, such as `▼ BILLING 2 specs 4 of 5 rules pass`. A spec with a failing
rule is listed first. Press a band to fold it. Press a spec to see its
rules, one line each with its state. A long rule ends on an ellipsis: press it to read it whole.

## One rule shows why it reads what it reads

Press a rule to open its screen. `Back to the board` returns.

![The screen for one rule: Back to the board, the rule's text, the Tests and Strong rows with the boxes for each operating system, the Audit panel, and each proof with its tests](images/dashboard-rule.png)

- **The `Tests` and `Strong` rows.** Each carries its word as a badge, then its reasons, such
  as `Windows: no run yet` or `code changed since 9f8e7d6`.
- **One box per operating system.** `Lin`, `Mac` or `Win`: green where the rule passed, red
  where it failed.
- **The Audit panel.** What the audit found, each finding in the audit's own sentence, the
  model's explanation, and each planted bug the tests missed, with the lines before and after
  it.
- **The proofs.** Each shows its words, its result, its tags and its tests, as
  `tests/test_login.py :: test_no_cookie`.
- **An AI proof shows each model.** One line per model, as `graded 3 of 3 on claude-opus-5-5`,
  with the grader and its reason for each run it read. A rule that passes with a graded proof
  reads `graded`. [graded-by-ai.md](graded-by-ai.md) says what that means.

A hand check, a `@manual` proof, shows the result and the note of the newest sign-off that holds one:

```
pass at the sign-off of 0.1.0 by quinn.qa@example.com, 4 commits since: the tube is red
```

## A root shows its projects

In a repository with several projects, the root's page has a `Projects` section between the
notices and the anchors. Each row is one child: its path, its `Tests` and `Sign-off`, how many
of its rules pass and its next step. Press a row to open that child's own page, whose top bar
reads `Part of <parent>` and links back. A child with no page yet reads
`no dashboard yet: run purlin:status --project <name>`, and a child set up by another version of
Purlin shows `→ purlin:init --update --project <name>`.

![The root board of a repository holding three projects: the Projects section lists billing, search and auth, each with its path, its Tests and Sign-off badges, its rules passing and its next step, above the Anchors and Specs sections](images/dashboard-projects.png)

[monorepos.md](monorepos.md#reading-the-root) has the whole picture.

## It reads on any screen, in both themes

The page reads on every screen from 390 to 1500 pixels wide, and never scrolls sideways. It
opens dark. The button at the top right switches between dark and light, and the page keeps
your choice.

## Next

- [running-and-evidence.md](running-and-evidence.md): what writes the data this page shows.
- [sign-off.md](sign-off.md): the sign-off the `Sign-off` box names.
- [working-together.md](working-together.md): one page per checkout.
