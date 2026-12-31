---
name: build
description: Write the code and the marked tests for a spec's rules, fix a failing rule, strengthen a weak test, and commit the changeset
---

# purlin:build

Write the code and the tests that prove its rules, run the project's own tests while you work, and
commit the result with a body that says which rule each change serves.

**Paths.** Every `references/` and `scripts/` path below is inside the plugin and is reached
through `${CLAUDE_PLUGIN_ROOT}`. A project carries none of them.

Where the status shows Projects: or Part of:, or with --project, read ${CLAUDE_PLUGIN_ROOT}/references/projects.md, "On every task".

A line marked **Stop and ask** is a question for the person: print it, end your turn, and act
only on their answer. Never answer it yourself.

## Choosing what to build

```bash
purlin:build [<name>]
```

With a name, read that spec: no status is needed first. With no name, take the state from the
status. Get the status with the tool `mcp__plugin_purlin_purlin__sync_status`, or, where the session does
not have it, with `scripts/run/purlin_status.py`: `${CLAUDE_PLUGIN_ROOT}/references/purlin_commands.md`, "The tools and
their scripts", says how to call either.

| What the state says | What you do |
|---------------------|-------------|
| One spec has rules with no passing test | Build it. Say which and why, then start |
| Several do | List them with their unproved rule counts and ask which |
| None do | Say the specs are all proved and point at `purlin:spec` for the next requirement |
| There are no specs at all | Point at `purlin:spec`, or `purlin:spec-from-code` when the tree already has code |

## Loading the rules

Read the feature spec, `> Scope:` and `> Stack:` included, and no other to find what exists:
`purlin:status --covering <file>` lists the rules covering a file. Every anchor's rules hold across the
whole project, so code you write keeps them too. `> Scope:` is where
the code belongs: a change outside it puts no result of the feature out of date.

A request that says what the software must do, with no rule for it yet, goes to `purlin:spec`
first, and so does a rule that contradicts another or that no test could settle. A number written
twice in a spec moves as `purlin:spec`'s "Renumbering" says.

## Writing the code and the tests

Write the smallest change that satisfies the rules, then, for each proof with no test:

1. **Look first for a test that already shows it**: the same input, the same observable, the same
   expected value. Read the test against the proof as it is worded now, and add the marker above
   it. A test that shows part of it is not that test.
2. **Otherwise write one ordinary test** in the project's own framework, in the folder and the
   style its other tests use, with the marker above it.

A new case of a rule that has a test, such as a new command that must keep it, is a row in that
test's table under the comment it has. The rule and its proof stay as written.

The marker is one comment, in the language's own comment syntax, on the line above the test:

```python
# purlin: login PROOF-1
def test_a_wrong_password_never_signs_in():
    assert authenticate("user@test.com", "wrong") == 401
```

It names the feature and the proof, or, for a rule with no proof, the rule:
`purlin: login RULE-2`. A test may carry several markers, one line each, and decorators may sit
between marker and test. Read `${CLAUDE_PLUGIN_ROOT}/references/formats/marker_format.md` only for a case not shown here.
The test sits where a suite of the `tests` setting in `.purlin/config.json` reaches it; a marker in
a file no suite names is never read.

A test asserts the observable the proof names, against the real behaviour. A test that asserts
a stub returns what the stub was told to return is worse than no test: it reports a rule as
proved when nothing was proved. Never weaken a marked test to get past a failure: fix the code.

Any other test you write is a plain test, with no marker. `${CLAUDE_PLUGIN_ROOT}/references/musts.md` is the one home of
which plain tests to keep, what a fix adds, when what a marked test checks may change, and what to
do with a test that fails after a deliberate change or whose behaviour is removed.

## The test of an AI proof

Where a rule's proof is tagged `@ai(...)`, read `${CLAUDE_PLUGIN_ROOT}/references/rule_examples.md`, "AI proofs", before
you write its test: it says what the test starts, what it asserts and how it is run.

## A test comment to correct

A test comment names a proof. When the proof's wording changed after the test was last changed,
`Left to do` counts it, `<n> tests not read against their reworded proofs`. List them:

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/mcp/purlin/wording.py" --project-root .
```

Add `--file <path>` for each test file to narrow it. It prints one line per comment, then the
count, `<n> test comments to correct.` or `No test comment to correct.` A line names the proof
and its rule, the words that changed, and the test's file, line and last commit:

```
login PROOF-4 (RULE-2): test comment to correct. "sixteen" became "seventeen" after tests/test_login.py:1 last changed (3c9d2e1). Run purlin:build login.
```

The line shows the words that changed, not the proof: read the proof in the spec. For each,
read the test against the proof as it reads now. Where the test does not show it, fix
the test: the starting situation, the action and each value the proof names are what the test
sets up, does and asserts. Where it already does, leave the test alone and put the line
`Tests read: login PROOF-4` in the message of the commit that rewords the proof, or the next one. A line ending `Move the comment to PROOF-6, which holds the old wording.` is a
comment to move, as `purlin:spec`'s "Renumbering" says.

## Repairing a comment that is nearly a marker

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/mcp/purlin/markers.py" --near-misses --project-root .
```

It prints one JSON list of the comments that are nearly markers, each with its `file`, `line`,
`text`, `fix` and `why`. Show each `fix` beside its `why`, ask, and make the edits accepted.

## Running them

While you work, run the project's own tests for what you changed, with the project's own command,
as its documents and scripts give it. Purlin has no part in that.

`purlin:test --commit` proves the rules and commits the results: run it once, when the work is
committed. It ties each result to the marker above its test and names every marker it could not tie, by
file and line: fix each. Where no test command is set it sets one and says so, so never edit `.purlin/config.json` by hand. It
leaves the test of a proof tagged `@slow` to `purlin:test --all`, and names the proofs tagged for
another operating system: `skills/test/SKILL.md`, Step 5 says what to do then. Never write evidence
or a sign-off by hand.

## Strengthening a weak rule

A rule the audit found `weak` is left to do as a rule to strengthen, and the status carries each
finding. Before you change its test, read `${CLAUDE_PLUGIN_ROOT}/references/weak_tests.md`: it says what each finding
asks for and how `purlin:audit <feature> RULE-N --settle` clears it. Never change the code under test, a rule or a proof for a finding.

## Committing

One commit per build, with the `feat(<name>):` prefix and the changeset body described in
`${CLAUDE_PLUGIN_ROOT}/references/commit_conventions.md`. The body has three sections, which open with `Changeset:`,
`Decisions:` and `Review:`: a `RULE-N → file:line` line for every rule the build addressed; the
judgment calls you made between real alternatives; and the places a developer should look hardest.
Omit Decisions when every rule had one obvious implementation, and omit Review when nothing
needs a second pair of eyes. Changeset is never omitted. `${CLAUDE_PLUGIN_ROOT}/references/commit_conventions.md`
carries the exact rendering; follow it rather than inventing one.

Before you commit, compare the files you created, changed or deleted for the feature with its
`> Scope:`: add each new file no entry covers, remove each entry whose file you deleted, and
rewrite the line. The spec, the code and the tests go in that one commit.

Before the commit, repair the numbers this branch added that the branch it joins took, as
`skills/spec/SKILL.md`, "Before a commit", says.

## When you are done

Once the piece of work is finished, a tidy-up included, commit it, then run
`purlin:test <feature> --commit` once, naming those you touched: it records the results, commits them and ends on the status. Work that changed no code, test
or spec needs neither. Do the next step where that is yours to do: a rule to fix, a test to write,
a comment to correct. Then end your reply with the closing report of
`${CLAUDE_PLUGIN_ROOT}/references/musts.md` and the step left for the person:

- Every rule passes: nothing is left to do, so print no `→ Run:` line
- A rule to strengthen: `→ Run: purlin:build <feature>`
- A proof that needs another operating system: name it
- A person wants to sign: `→ Run: purlin:test --all --commit`
