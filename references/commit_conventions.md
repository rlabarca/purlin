# Commit conventions

Every commit Purlin makes, or asks you to make, uses one of these. There is no other prefix.

## Prefixes

| Prefix | When | Who commits it |
|--------|------|----------------|
| `spec(<name>):` | Creating or editing a spec or an anchor's local rules with no code changed; from `purlin:spec-from-code`, with the comments it adds above the project's existing tests | `purlin:spec` |
| `feat(<name>):` | Implementing a feature, with the changeset in the body | `purlin:build` |
| `fix(<name>):` | Fixing a bug | `purlin:build` |
| `test(<name>):` | Writing or changing tests without changing behaviour | `purlin:build` |
| `purlin: specs, tests and settings for <feature>[, <feature>...]`, or `for <n> features` over 5 | The specs of the features a run covered, the test files carrying their markers, and `.purlin/config.json`: the work the run's results describe. With no feature named, the settings file alone | `purlin:test --commit`, `purlin:audit --commit` |
| `purlin: evidence at <commit7>` | The evidence a run wrote, under `.purlin/evidence/` | `purlin:test --commit`, `purlin:audit --commit`, and a project's own run on another system |
| `sign(<version>): <signer email>` | One sign-off over a version's evidence package, signed; the first of a version carries the package too | `purlin:sign` |
| `anchor(<name>): create` | A new local anchor | `purlin:anchor create` |
| `anchor(<name>): sync (<sha>)` | Advancing a pin to that commit | You, after `purlin:anchor sync`, which changes the copy and commits nothing |
| `chore(update): migrate to <VERSION> (<ids>)` | Migrating a project to the installed plugin | `purlin:init --update` |
| `chore(update): restore <file>[, <file>...]`, `chore(update): update .purlin/config.json to <VERSION>`, `chore(update): update .claude/rules/purlin.md` | The files setup writes, restored to a project that lacked them; its version line, or the words its agent is told, brought up to date. One subject names each where one run did several | `purlin:init --update` |
| `chore(update): update <n> projects to <VERSION>` | What an update of several projects changed, each project's own subject on a line below | `purlin:init --update --all-projects` |
| `chore(init): set up Purlin` | The files setup wrote, once a person agrees or `--yes` is passed | `purlin:init` |
| `chore(init): split <folder> into project <name>` | A folder made into a project: its setup files, the specs and tests moved into it | `purlin:init --split <folder> --apply` |
| `chore:` | Project setup, config changes, renames, cleanup | Anyone |
| `docs:` | Documentation | Anyone |

**In a child project**, one with a parent project or a `name` in its `.purlin/config.json`,
every subject Purlin writes opens on the project's name and `: `: `dashboard: purlin: evidence at
a1b2c3d`, `dashboard: chore(update): restore .gitignore`, `dashboard: chore(init): set up Purlin`,
`dashboard: sign(0.10.4): <email>`. A split made in a child opens on that child's name. A root's
subjects carry no name (`references/projects.md`, "Commits and tags in a child").

## Examples

```
spec(auth_login): rules for single sign-on and the lockout window
purlin: specs, tests and settings for auth_login, checkout
purlin: evidence at a1b2c3d
sign(1.2.0): quinn.qa@example.com
anchor(security_baseline): sync (abc1234)
chore(update): migrate to 0.10.0 (markers, plugins)
```

## The two commits of a run

`purlin:test` and `purlin:audit` write the evidence and commit none of it. With `--commit` they
make two commits in one step, the work and then the results that describe it. Both are yours,
made under your own git identity, and neither is pushed for you.
`references/formats/evidence_format.md`, "The two commits", gives the lines the run prints.

**The first commit** holds whichever of these changed: each spec of the features the run
covered, the test files carrying their markers, and `.purlin/config.json`.

- With nothing to commit there is no first commit.
- Over 5 features the subject counts them, `purlin: specs, tests and settings for 54 features`,
  and the body lists them, one per line.
- A run that selected nothing to run still makes it. It holds every spec, every test file
  carrying a marker and `.purlin/config.json` that changed, and its subject names each feature
  whose spec or marked tests it holds. Where it holds only the settings, the subject is
  `purlin: specs, tests and settings`.

**The second commit** holds the evidence and nothing else:

- the files under `.purlin/evidence/local/`;
- each file under `.purlin/evidence/ci/` in which the run reused a section;
- any evidence file the run removed because its feature has no spec, each feature named in the
  message below the subject;
- in a child, under `--all`, the evidence file of each anchor it inherits whose part over the
  child the run proved again, in the folder of the project that owns the anchor.

`<commit7>` is the first seven characters of the first commit, or of HEAD when there was nothing
to commit. It names the commit of the code the results describe, not the evidence commit itself.
Each section of the evidence records that same commit. Where another commit came in while the tests
ran, both name HEAD when the run started.

Never fold the evidence into a `feat(...)` commit. The evidence must be able to say which commit
the tests ran against.

A run on another system with `--commit` makes the second commit alone:

- It holds that run's files under `.purlin/evidence/ci/` and any evidence file the run removed,
  and nothing else.
- Its subject is the same, and `<commit7>` names HEAD when the run started.
- It is made under the git identity its checkout sets.
- The run itself pushes nothing.

No run writes a sign-off, so an evidence commit never carries one.

## The sign-off commit

`sign(<version>): <signer email>` is signed, always: one commit per sign-off, made by
`purlin:sign` with your git identity. The first sign-off of a version carries the evidence
package, the outputs kept with it and the sign-off; a later one adds its own file and nothing
else. The first also writes the signed tag `signed/<version>` on its commit, `signed/<name>/<version>`
in a child project.
`references/evidence_and_signoff.md` says when a sign-off counts ("When a sign-off counts") and
gives the tag's message and meaning ("What `signed/<version>` means").

## The build commit body

`purlin:build` puts the changeset in the body: what it built, where, and why. This is the
developer's review artefact and it stays in git history.

```
feat(auth_login): implement RULE-1, RULE-2, RULE-3

Changeset:
RULE-1 → src/auth.py:34         Sanitize the input before the query
RULE-2 → src/auth.py:71         Sliding window, 60 requests per minute
RULE-3 → src/auth.py:102        Lock the account after five failed attempts
         tests/test_auth.py:12  3 proofs, covering RULE-1, RULE-2 and RULE-3

Decisions:
  - Middleware rather than inline validation: reusable across routes
  - 60 per minute is hardcoded; the rule says "rate limit" with no number

Review:
  → src/auth.py:45  The pattern match on the query string is security-sensitive
```

| Section | What it holds | When to leave it out |
|---------|---------------|----------------------|
| Changeset | Rule to file and line, for every rule the commit addresses | Never |
| Decisions | Choices the agent made between alternatives | When every rule had one obvious implementation |
| Review | What the developer should look at hardest | When nothing needs a second pass |

## Tests read

```
Tests read: login PROOF-4, PROOF-7
```

This line, starting a line of a commit message, says its author read the test of each proof named
against the proof as that commit words it, and the test still shows it. It clears the test not read
against its reworded proof, and the test stays as it is. One line per spec; in a child project the
spec carries the project's name, `billing:login`. Rewording the proof again asks again.

## General rules

- Keep the scope inside the parentheses equal to the feature name, one feature per commit where
  you can.
- A finished piece of work is committed without being asked for, a tidy-up that changes no rule
  included. The spec, the code and the tests of one change go in one commit, under the prefix of
  the code. Nothing is pushed. Do not commit after each failed test iteration.
- A project that requires trailers of its own adds them on top of these prefixes; nothing here
  replaces them.
- In a child project every subject opens with the child's name, `<name>: `, before the prefix
  above: `dashboard: purlin: evidence at a1b2c3d`. A root's subjects carry none
  (`references/projects.md`, "Commits and tags in a child").
