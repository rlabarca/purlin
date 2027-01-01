---
name: spec
description: Record what the software must never break. Use it when a person says what the software must do, must not do or should now do differently, before writing the code, and for any change to a file under specs/, instead of editing the file by hand. It adds, changes or removes rules and makes them agree with the ones already there
---

# purlin:spec

Record what the software must never break, as rules, before the code is written. A sentence in
chat, a product description, a ticket, pasted acceptance criteria and a screenshot all reach
this skill.

**Paths.** Every `references/` and `scripts/` path below is inside the plugin and is reached
through `${CLAUDE_PLUGIN_ROOT}`. A project carries none of them.

Where the status shows Projects: or Part of:, or with --project, read ${CLAUDE_PLUGIN_ROOT}/references/projects.md, "On every task".

A line marked **Stop and ask** is a question for the person: print it, end your turn, and act
only on their answer. Never answer it yourself.

Read `${CLAUDE_PLUGIN_ROOT}/references/musts.md` first: it says what is a rule, what stays a plain test, what to do
when a request conflicts with a rule, and how your reply ends. This page shows every form most
rules need. Read `${CLAUDE_PLUGIN_ROOT}/references/formats/spec_format.md` only for a form it does not show, and
`${CLAUDE_PLUGIN_ROOT}/references/spec_quality_guide.md` only for a proof about what an AI does, or one you cannot
word from "Proofs" below.

## Procedure

1. Read the input whole, an image included. Take no `purlin:status` first. Where more than one
   folder of the repository holds `.purlin/config.json`, read "On every task" now.
2. For each thing the input asks for, put the question of `${CLAUDE_PLUGIN_ROOT}/references/musts.md`,
   "What makes a rule a must". Most hold one or two, some none: then no spec changes. Only where a
   person asks to review or trim the rules already recorded, follow
   `${CLAUDE_PLUGIN_ROOT}/references/spec_quality_guide.md`, "Reviewing the rules a project has",
   in place of these steps.
3. Before you write a rule, list the rules that already cover the files the request touches, or
   will create:

   ```bash
   sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/run/purlin_status.py" --project-root . --covering <path> [<path>...]
   ```

   It prints one line per rule, in place of reading specs. Open a spec only to change it. Where a
   rule listed protects the same thing, leave its line as written, even where it names only the old
   command: the new case is a row in its test. Change a line only where the request makes it false.
   Only a must nothing records yet becomes a rule.
4. A new command's spec holds only what is new, restates or points at no other rule, and says in
   `> Description:` what it keeps. Name a new spec `specs/<category>/<name>.md`, one word or
   several joined by `-` or `_`.
5. Write the rules in "The shape" below, with ids as "Ids" says, then check the spec with the same
   script and `--spec <name>` in place of `--covering`. It prints each mistake first and exits 1.
   Fix each and run it again.

What is a must is your call, and the person overrules it from your closing report. Do not stop
for a yes, unless told to ask about each choice. **Stop and ask**, once, only where the
request's main intent is unclear, or a claim such as "fast" or "secure" has no number.

## The shape

```markdown
# Feature: login

> Description: Email and password sign-in with a lockout after repeated failures.
> Scope: src/auth/

## Rules

- RULE-1: A wrong password never signs anybody in
- RULE-2: An account locks for 15 minutes after 5 wrong passwords in a row

## Proof

- PROOF-1 (RULE-1): A known user with a wrong password is refused and gets no session
- PROOF-2 (RULE-2): After 5 wrong passwords the right one is refused, and 15 minutes later it signs in
```

A rule is one line, and so is its proof. Say the rule of the thing protected, not of one command,
even where older rules name one. Name a command, option, message, field or file only where a person
types it or a program reads it. The test's comment names the proof, `purlin: login PROOF-1`. A
second proof is for another system, a check by hand or a slow test.

Write `> Scope:` on every spec: the folder the behaviour lives in (`src/clinic/`), not single
files, even where older specs list them. A change in it reads `out of date`. Files not written yet
are normal: the status names them. `> Requires:` and `> Global:`, and a
`> Scope:` on an anchor, are not read: write a rule only some features need in each of their specs.

## Proofs

A proof names sample data, what is done and what is then true, such as "is refused and nothing is
stored", in words a person who cannot read code can judge. An option, an exit code or a message's
words go in only where the rule is about them.
`${CLAUDE_PLUGIN_ROOT}/references/spec_quality_guide.md`, "Writing proofs", is its one home. One
proof may name several rules when it drives a flow through all of them: `- PROOF-7 (RULE-2, RULE-3): ...`.

A tag stands at the end of the proof line, after the text:

| Tag | For |
|-----|-----|
| `@manual` | A must only a person can judge. It has no test: they check it in the walk of `purlin:sign` |
| `@slow` | A test too slow to run between edits |
| `@env(windows)`, `@env(macos)`, `@env(linux)` | A must that system could change, where the project supports it. A run there has to pass it |
| `@ai(<model>)` | What an AI does with a prompt, a skill, an agent definition or a project's instructions |
| `@graded(<model>)`, beside `@ai` | The same, where a second model reads the output against the proof |

```
- PROOF-9 (RULE-9): With the sample report, the reply names the three findings by their ids @ai(claude-opus-5-5)
- PROOF-10 (RULE-10): Asked for a refund over the limit, the reply refuses and blames nobody @ai(claude-opus-5-5) @graded(claude-haiku-4-5-20251001)
```

`${CLAUDE_PLUGIN_ROOT}/references/spec_quality_guide.md`, "A proof about what an AI does", sets the three kinds of
check side by side. Write an exact check where the proof can name the thing to look for in the
output. Where a sentence about what an AI does could be checked exactly, graded or by hand, **Stop
and ask** which. In the same question, ask which model or models each AI proof is shown on, and
which model grades a graded one. Where you may ask, never pick a model yourself: the model is what
is being validated. Where you may not ask, because the person said to ask nothing or nobody is
there to answer, name the model you are running on in each `@ai(...)` tag, pick a grader for a
graded proof, and say so as the first thing in your reply: `These proofs are shown on <model> and
graded by <grader>, which I chose. Change the tags if you validate on another model.`
Write `runs=<n>` or a pass bar, `pass=<k>`, only where the person asks for it.

## Ids

Take new numbers from every branch:

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/spec/renumber.py" <name> --next
```

Add `--rules <n> --proofs <m>` for the numbers you need, 0 for none; each is claimed for every
worktree of this clone. Ask once: until written, this worktree gets the same ones.

Write the highest number used into `> Highest-Rule:` and `> Highest-Proof:`, so no deleted
number is reused. In a spec that has neither line, both go after the last `>` line of the header:
`> Highest-Rule:` first, then `> Highest-Proof:`.

A deleted rule leaves its number vacant and every other rule keeps its number. Renumbering
by hand silently repoints every test comment naming the old id, so a number moves only as
"Renumbering" below says.

## After a merge conflict

Two branches that took the same number before either merged leave a spec with one id twice,
often inside a conflict git could not merge. The number already on the default branch keeps
it; the rule or proof from the branch not yet merged moves to the next free number.

Do not edit git's conflict lines yourself. The renumbering resolves them: where both sides
only added lines it keeps both sides, it takes the higher `> Highest-` line, and then it
renumbers. Run it as "Renumbering" says.

A conflict it prints as `is left` is one it will not decide, such as one line both sides
changed. Show the person both versions. **Stop and ask** which survives. Edit that conflict
alone, and run the renumbering again.

Then stage the spec and the test files and commit. Where a merge is in progress, that commit
finishes it. Tell the person whose line moved, so the test comments on their branch move with
it. A moved rule's audit is read again.

Two branches that advanced the same anchor pin resolve to the newer sha.

## Renumbering

Where `purlin:drift`, the status, `purlin:build` or this skill finds a number written twice, or a
test comment whose proof's old wording now stands under another id, run the dry run first:

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/spec/renumber.py" <name> --dry-run
```

It reads this checkout alone and changes nothing. Where it prints
`<name>: nothing to renumber.` alone, say so and ask nothing. Where it prints `No need to ask`,
run it with `--yes` without asking and say in one line what it did. Otherwise show every line it
prints and **Stop and ask**, exactly `Do it? [y/N]`. The lines name the spec line that moves to
the next free number, the side not already on the default branch; each proof line that follows a
moved rule; each test comment in this checkout that moves; the raised `> Highest-` line; and each
comment on another branch that names the moved id.

On yes, run it with `--yes`:

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/spec/renumber.py" <name> --yes
```

It makes the edits, commits nothing, and ends on `Renumbered in <name>: ...` or `Resolved <n>
conflicts in <name>. Nothing is committed.` On anything else, renumber nothing. Run without
`--yes` the script asks the same question itself and, with nobody at a terminal, changes
nothing.

## Before a commit

Before any commit holding a spec, here or in `purlin:build`, run:

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/spec/renumber.py" --all --against --yes
```

It moves each number the branch you merge into also took. Where it exits 1, show its output and
**Stop and ask**.

## When you are done

- Where the person asked for the software to change, a tidy-up included, go on with
  `purlin:build` before you commit. Your reply ends once, after the build.
- Where they asked for the spec alone, commit it as `spec(<name>):`
  (`${CLAUDE_PLUGIN_ROOT}/references/commit_conventions.md`), then end on the closing report of
  `${CLAUDE_PLUGIN_ROOT}/references/musts.md` and `Spec saved: <name>. Next: purlin:build <name>`.
