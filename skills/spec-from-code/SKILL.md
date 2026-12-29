---
name: spec-from-code
description: Write the specs for a codebase that has none, from the code and the tests it already has
---

# purlin:spec-from-code

Read a codebase that has no specs and record what it must never break. This skill is optional: run
it once, on the way in. Afterwards every new rule comes from `purlin:spec`.

`${CLAUDE_PLUGIN_ROOT}/references/musts.md` says what is a rule and what stays a plain test. Apply it to everything the
code does: most of what a codebase does is not a must.

**Paths.** Every `references/` and `scripts/` path below is inside the plugin and is reached
through `${CLAUDE_PLUGIN_ROOT}`. A project carries none of them.

Where the status shows Projects: or Part of:, or with --project, read ${CLAUDE_PLUGIN_ROOT}/references/projects.md, "On every task".

A line marked **Stop and ask** is a question for the person: print it, end your turn, and act
only on their answer. Never answer it yourself.

**The honest limit.** Every rule is written from what its test expects, passing or not, and
no test is run first: a failing test keeps its rule failing until the code is fixed. Where no
test covers the code, the rule says what the code does, not what it should do, so every rule
this skill writes is a draft until a person reads it. Say so when you hand the result over.

## Before you start

Get the status with the tool `mcp__plugin_purlin_purlin__sync_status`, or, where the session does
not have it, with `scripts/run/purlin_status.py`: `${CLAUDE_PLUGIN_ROOT}/references/purlin_commands.md`, "The tools and
their scripts", says how to call either.

When the project has no `.purlin/config.json`, run `purlin:init` first. Run
`git branch --show-current`; when it prints nothing the checkout is on no branch, so make one
with `git switch -c <name>` before the first commit.

## Procedure

1. **Survey.** Walk the tree once. Note the entry points, the modules with real branching, the
   configuration surface, and the test files. Ignore generated code, vendored dependencies and
   build output.
2. **Propose a taxonomy.** Group the behaviour into features, one per coherent area, and print
   the list with a one-line description and the folder each would carry in `> Scope:`. Twenty
   to forty features is normal for a mid-sized service; two hundred means the grouping is too
   fine. An area with no must gets no spec.
3. **Let the person edit it.** Show the list. **Stop and ask** whether it is right. Merge,
   split and rename until they say it is. Everything after this point is mechanical, so this
   is the only step worth a conversation.
4. **Shared rules first.** Rules that hold across the whole project, it writes once in an
   anchor, with `purlin:anchor create <name>`. A rule that several features share and that
   does not hold everywhere is written in each of their specs.
5. **Write one spec at a time**, in that order, committing each spec with the comments it adds
   above existing tests, on its own, with the `spec(<name>):` prefix from
   `${CLAUDE_PLUGIN_ROOT}/references/commit_conventions.md`. After each commit write
   `.purlin/runtime/spec-from-code.json`,
   `{"features": [<the agreed list, in order>], "written": [<each feature committed so far>]}`;
   a session that finds it goes on with the first feature not in `written`.
6. **Report.** Print one line per feature: its rules, how many an existing test already shows and
   how many have no test. Then what you left as plain tests, one line per test file with what it
   checks, and the source files that got no rule. End on the closing report of
   `${CLAUDE_PLUGIN_ROOT}/references/musts.md`: each is a judgment call the person may overrule.

## What the rules look like

A spec this skill writes:

```markdown
# Feature: rate_limit

> Description: Per-client request limiting on the public API.
> Scope: src/middleware/

## Rules

- RULE-1: One client never gets more than 60 requests through in a rolling minute

## Proof

- PROOF-1 (RULE-1): One client sends 61 requests within a minute; the first 60 return 200 and the 61st returns 429
```

The shape is the one `skills/spec/SKILL.md`, "The shape", describes. Read
`${CLAUDE_PLUGIN_ROOT}/references/formats/spec_format.md` only for a form it does not show.

## Where the proofs come from

Read `${CLAUDE_PLUGIN_ROOT}/references/spec_quality_guide.md`, "Writing proofs", once, and write every proof to it. When a test
already shows what a proof asks, the proof says what that test shows, in the same words it
would use if no test existed, and never names the test. Then tie the two: add the marker comment
above that test, `purlin: <feature> PROOF-<n>`, in the file's own comment syntax, and write no
new test. Several tests may show one proof.

Every other test the project has stays as it is, a plain test. Delete none and write no rule for
one. `purlin:build` writes the test a rule still lacks.

When nothing tests it, write the proof as if the test existed. The rule then reads `no test`
in its passed cell and `purlin:build` writes the test on the next pass.

Do not invent a proof for a rule you could not state as an observable. Drop the rule instead
and note the behaviour in `> Description:`.

## Prompts, skills and agent definitions

Where the survey finds a prompt, a skill, an agent definition or a Claude project's
instructions, the product is what an AI does with it. For each, draft:

- rules that say what the AI must do or produce;
- proofs that each name a sample input and the exact thing to check in the output, as
  `${CLAUDE_PLUGIN_ROOT}/references/spec_quality_guide.md`, "A proof about what an AI does", says;
- the tag for each: `@ai(...)` for an exact check, `@ai(...) @graded(...)` where a second
  model grades it, `@manual` where a person must look.

List them with the taxonomy at step 3, and in that question
**Stop and ask** which model or models each is shown on, and which model grades a graded one.
Never pick a model yourself: the model is what is being validated.

Write no test for one: `purlin:build` does. Each such rule then reads `no test`.

As you hand over, say this in these words:
`A rule read from instructions says what they ask for, not what the AI does.`
Only its test, run with `purlin:test --all`, shows what the AI does.

## What not to do

- Do not write a rule for code no caller outside the project can reach: list its files among
  the files with no rule. A caller reaches what the package exports.
- Do not copy an implementation into a rule. "Uses a Redis sorted set" is not a claim about
  the software's behaviour; "rejects the 61st request in a minute" is.
- Do not write evidence or a sign-off. `purlin:test` and `purlin:audit` write the evidence,
  and `purlin:sign` builds the evidence package and signs it.

## When you are done

Report the counts, then name the first of these that applies:

1. Rules whose existing tests now carry their comments: `→ Run: purlin:test`, which suggests
   the test command and runs them.
2. Rules with no test at all: `→ Run: purlin:build <name>` on the feature with the most of
   them.
3. Every rule passes: ask whether to run `purlin:audit`, which says what the tests are worth. It
   runs only on a yes.
