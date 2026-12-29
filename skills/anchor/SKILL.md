---
name: anchor
description: Write rules that hold across the whole project as an anchor, pull an anchor from another repository, and keep its pin current
---

# purlin:anchor

An anchor is a set of rules for the whole project: a security policy, an API contract, a brand
rule. Its tests check the whole project, and each of its rules is counted and audited
once. No spec names an anchor. Each rule is written to hold across the project, as "for every
X in the project, Y holds", so a project with no X has nothing to break it;
`${CLAUDE_PLUGIN_ROOT}/references/spec_quality_guide.md` says how.

**Paths.** Every `references/` and `scripts/` path below is inside the plugin and is reached
through `${CLAUDE_PLUGIN_ROOT}`. A project carries none of them. For the format, read
`${CLAUDE_PLUGIN_ROOT}/references/formats/anchor_format.md`; it is not restated here. Pass `project_root` on every
Purlin tool call: the project folder, the nearest folder at or above the files you work on that holds `.purlin/config.json`.

Where the status shows Projects: or Part of:, or with --project, read ${CLAUDE_PLUGIN_ROOT}/references/projects.md, "On every task".

A line marked **Stop and ask** is a question for the person: print it, end your turn, and act
only on their answer. Never answer it yourself.

## One repository is the default

Most projects need nothing but `specs/_anchors/`. Product, a developer or QA changes a file in
that folder like any other spec, and nothing is pinned or synced. Reach for an anchor
repository only when two or more projects must share the same rules, and say so plainly when
someone asks: a second repository is a cost, and one project does not need it.

## create

```bash
purlin:anchor create <name>
```

Writes `specs/_anchors/<name>.md` with the same two sections every spec uses. The folder
`specs/_anchors/` is created with the first anchor, written here or brought in by `add`. Give it a
`> Description:` and, when it helps the reader, a `> Type:`. An anchor carries no `> Scope:`: its
rules cover the whole project and its tests check the whole project. A rule that cannot be
checked across the whole project is not an anchor's: write it in the spec of each feature that
needs it, with `purlin:spec <feature>`. Rules and proofs follow the grammar in
`${CLAUDE_PLUGIN_ROOT}/references/formats/spec_format.md`.

1. Write what was asked and no more: one rule when one is asked for.
2. Draft each rule and its proofs to `${CLAUDE_PLUGIN_ROOT}/references/spec_quality_guide.md`, "A good anchor". A
   proof a test cannot settle is tagged `@manual` or is not written.
3. Print each rule with its proofs under it. **Stop and ask** whether to change any. Change
   what the person asks and print them again.
4. On their yes, write the file and check it, as `purlin:spec` checks a saved spec.
5. Commit it with the `anchor(<name>): create` prefix.

`${CLAUDE_PLUGIN_ROOT}/references/spec_quality_guide.md`, "A good anchor", is the checklist for an anchor's rules and
proofs: the skip with a reason starting `nothing to check:` where a test finds nothing to check
in this project, which `purlin:status` then prints, the `@slow` tag for a long whole-project
check and the `@manual` tag among them.

`${CLAUDE_PLUGIN_ROOT}/references/commit_conventions.md` holds the prefix.

## add

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/anchor/upstream.py" add <git-url> --path <file> [--name <name>]
```

Fetches the anchor from another repository and writes the local copy under
`specs/_anchors/`, with two tracking lines the author's own file does not carry. An anchor
brought in this way is a remote anchor: its copy is pinned to one version of its source.

The copy takes its name from the file. `--name <name>` gives it another, in the characters a
spec's name may hold, which `${CLAUDE_PLUGIN_ROOT}/references/formats/spec_format.md` lists. A name an anchor in the
project already holds is refused, with nothing written, and the refusal names `purlin:anchor sync <name>`. `--path` names a file inside the source: a path that
is absolute or holds `..` is refused.

```markdown
> Source: https://github.com/acme/policies.git specs/no_eval.md
> Pinned: abc1234def5678
```

**A pin is always a commit, never a branch.** A branch moves, and an anchor whose rules
changed under a project with no diff to read is exactly what pinning exists to prevent.

The file is a spec in Purlin's format that holds at least one rule, kept in a git repository.
Any other source, a text file, a description in words or a file with no rule, is refused and
nothing is written; the refusal names `purlin:anchor create <name>`, which writes the rules in
this project instead.

## sync

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/purlin_python.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/anchor/upstream.py" sync [<name> | --all] [--check] [--json]
```

`--check` reports without writing, one line per anchor: `security_baseline: anchor pin behind.
The pin abc1234 is behind its source, now 9f8e7d6. Run purlin:anchor sync security_baseline.`
It exits 1 when a
pin is behind and 2 when a source could not be read. `purlin:drift` and `purlin:status` run the
same check and say an anchor is behind its source; neither pulls. Only `purlin:anchor sync`
pulls.

Without `--check`, sync rewrites the local copy, advances the pin and prints what moved:
`security_baseline: RULE-3 changed, RULE-6 added. Pin advanced from abc1234 to 9f8e7d6. Commit
it as anchor(security_baseline): sync (9f8e7d6), then run purlin:test.` It commits nothing:
commit the copy in one commit with the `anchor(<name>):` prefix, so the diff shows exactly
which rules moved.

## Changing a remote anchor's rule

**Never edit a remote anchor's rule in place.** The next sync overwrites it and the change is
lost with no trace. A change to the rule is a pull request against the source repository, made
in a checkout of it; once it merges, `sync` brings it here. The remote anchor's copy stays
untouched.

`${CLAUDE_PLUGIN_ROOT}/references/formats/anchor_format.md`, "Editing a remote anchor", says where a rule goes that
belongs only to this project. A pulled rule that fails here is a problem to raise with its
authors: the project has no way to set a pulled rule aside.

## When you are done

Name the next step from the state:

- Anchor created: `→ Run: purlin:build <name>`, which writes tests that check the whole project
- Anchor added or synced, rules changed: `→ Run: purlin:test`, whose `Left to do` names the
  rules the change left to test or fix.
- Pin current and nothing moved: say so in one line, `→ Run: purlin:status`
- Anchor refused, its source not a spec: `→ Run: purlin:anchor create <name>`
