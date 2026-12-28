# Changes to existing specs

Drafts of the rules and proofs the three changes add to specs that exist. Apply each through
`purlin:spec <name>`, which allocates the ids. The ids below are the next free ones at
`b0f401334`; `purlin:spec` takes the next free ones when it writes. A rule changed in place keeps
its id.

## `specs/spec/renumber.md` (change B)

Add `scripts/spec/renumber.py`'s new options. Its `> Description:` gains: "With `--all` it plans
every spec of the project in one run. With `--against <ref>` the lines this branch added since
the merge base with the ref move, whichever side of the file they are on, to numbers above the
highest either side has held."

- RULE-14: `--all` plans every spec of the project in one plan and one question, and with `--yes` makes every edit, ending `Renumbered in <n> specs: <l> spec lines and <c> test comments. Nothing is committed.`
- RULE-15: With `--against <ref>`, of a number this branch and `<ref>` both took, the line this branch added since the merge base moves, wherever it stands in the file, and the line `<ref>` holds keeps the number
- RULE-16: With `--against <ref>`, a moved line takes one more than the highest of this spec's `> Highest-` line, `<ref>`'s `> Highest-` line and every number either side's copy holds
- RULE-17: With `--against <ref>`, a number this branch added that `<ref>` has retired moves as RULE-16 says
- RULE-18: A run exits 0 when nothing is left for a person, and 1 when a conflict is left, a test comment that is not committed names a moved id, or the answer was no; a dry run exits 0
- RULE-19: `--against` fails as `links` RULE-15 says for a ref this clone lacks or a missing merge base

- PROOF-22 (RULE-14): Two specs each write one number twice; `renumber.py --all --yes` ends `Renumbered in 2 specs: 2 spec lines and 0 test comments. Nothing is committed.`
- PROOF-23 (RULE-14): `renumber.py --all --dry-run` over the same checkout prints both specs' plans and one `Nothing is changed: this is a dry run.`
- PROOF-24 (RULE-15): After `git merge main` into the branch, `main`'s `RULE-9: A` sits below the branch's `RULE-9: B`; `--against main --yes` moves `B` and leaves `A` as `RULE-9`
- PROOF-25 (RULE-15): The branch's marker naming `login RULE-9` committed for `B` moves with it, and `main`'s marker for `A` stays
- PROOF-26 (RULE-16): The branch holds `> Highest-Rule: 9` and `main` holds `> Highest-Rule: 12`; the moved line becomes `RULE-13` and the header reads 13
- PROOF-27 (RULE-17): `main` retired `RULE-9` with `> Highest-Rule: 9` and the branch added `RULE-9: B`; it becomes `RULE-10`
- PROOF-28 (RULE-18): A run that leaves a conflict exits 1; a run with nothing to do exits 0; a run answered `n` exits 1
- PROOF-29 (RULE-19): `--against origin/nope` prints `origin/nope: not found. Run git fetch.` and exits 1

- RULE-20: `--yes` with `--against <ref>` moves, without asking, only lines this branch added since the merge base, and still leaves a conflict where both sides changed one line, exiting 1 as RULE-18 says

- PROOF-30 (RULE-20): On a branch whose own `RULE-9` clashes with `main`'s, `--all --against main --yes` moves it with no prompt and ends `Renumbered in 1 spec: 1 spec line and 1 test comment. Nothing is committed.`
- PROOF-31 (RULE-20): A conflict where both sides reworded `RULE-2` is left and the run exits 1

**Skills (layers 1 and 3).** `skills/spec/SKILL.md`:

- "Ids": before allocating, run `git fetch` of the default branch quietly, with a short timeout
  and `GIT_TERMINAL_PROMPT=0`, skipped on any failure. A new number is one more than the highest
  in the working copy, the default branch's copy and the copy on every branch this clone has
  fetched (`git for-each-ref refs/remotes refs/heads`, then `git show <ref>:<spec>` where it
  exists).
- "Renumbering" and "When you are done": before its commit, run
  `renumber.py --all --against <default branch> --yes`, print its one line, and stop and ask
  only on a conflict it leaves.

`skills/build/SKILL.md`, "Committing": the same step before the commit. `specs/skills/skill_spec.md`
and `specs/skills/skill_build.md` gain one rule each that the skill names the step, with a proof
that reads the SKILL.md. Reading every fetched branch's copy can be slow with hundreds of
branches: phase 3 times it on the large fixture and, if needed, moves it into `renumber.py` as
one `git grep` over the refs, which step 5 of the renumber already does.

## `specs/mcp/specs.md` or the spec that owns the status's spec warnings (layer 2)

- RULE-new: On a branch, the status names each rule or proof number the branch added since its merge base with the default branch that the default branch holds with other text or has retired, as `links` RULE-12 and RULE-13 word it, with `Run purlin:spec <spec>.`; with no default branch or no merge base it names nothing and adds no warning
- RULE-new: The comparison reads git's objects alone, with no fetch and no network call

- PROOF-new: On `feature`, which added `login RULE-9` while `origin/main` added its own, `purlin:status` prints `login RULE-9: number taken on origin/main. Run purlin:spec login.`
- PROOF-new: In a clone with no remote, the status prints no such line and no warning
- PROOF-new: Run under a `PATH` whose `git` logs each subcommand, the status logs no `fetch`

## `specs/mcp/summary.md` or the spec that owns `purlin:status <spec>` (carried results)

- RULE-new: In one spec's view, a proof whose result was carried from an earlier run shows `kept from <sha7>, <n> days`, `today` for the same day, from the carried section's `at`

- PROOF-new: A proof carried from `abc1234`, recorded 3 days ago, shows `kept from abc1234, 3 days`

## `specs/mcp/states.md` (owner decision D4)

Change RULE-102 in place, keeping its id:

- RULE-102: A rule reads `failed` while its own number, or the number of a proof naming it, is written twice in the spec, with the reason `<id> is written twice in the spec`; every rule of a spec holding a line left from a merge conflict reads `failed`, with the reason `the spec holds a line left from a merge conflict`

Change PROOF-248 and add one:

- PROOF-248 (RULE-102): `login`, whose tests pass, writes `PROOF-2` twice, and both copies name `RULE-1`; `RULE-1` reads `failed` with the one reason `PROOF-2 is written twice in the spec`, and `RULE-2` reads `passed`
- PROOF-362 (RULE-102): `login` holds `<<<<<<<`; both its rules read `failed` with the reason `the spec holds a line left from a merge conflict`

`run_script` RULE-87 stays: a run still exits 1 while any spec writes a number twice.

## `specs/mcp/evidence.md` (changes A and C4, owner decision D3)

- RULE-47: The `tests` part covers the tracked test files carrying a marker for the feature alone; an edit to the `tests` setting of `.purlin/config.json` changes no part of any fingerprint
- RULE-48: A section that carries no fingerprint `version` was taken by Purlin 0.10.4 or earlier and is compared with a `tests` part that also covers the whole `tests` setting, so its evidence is current after the upgrade where nothing else changed
- RULE-49: The reader keeps a section's `reports` list and returns it with the section

- PROOF-112 (RULE-47): After `purlin:test`, editing the `run` of the only suite in `.purlin/config.json` leaves every feature's three parts the same, and the status reads as before
- PROOF-113 (RULE-47): Editing a marked test file changes its feature's `tests` part
- PROOF-114 (RULE-48): The 0.10.4 evidence of the sample lab in `dev/fixtures/golden-0.10.4/` reads `passed` for every rule it passed after the upgrade, with no file changed
- PROOF-115 (RULE-48): The same evidence, after an edit to the `tests` setting, reads `out of date` until a run writes a section with `version`, after which a second edit to the setting outdates nothing
- PROOF-116 (RULE-49): A section holding `reports` with one entry is read back with that entry

`specs/run/run_script.md` RULE-110 and its proofs (the `tests setting changed` line) are deleted,
and the status's `SETTING_CHANGED` notice with them; `purlin:spec` removes them.

## `specs/run/evidence_writer.md` (change A)

- RULE-41: A section recorded from reports carries `reports`, a list of objects with `path` and `sha256`, and a section a run wrote carries none
- RULE-42: A `ci/` section recorded from reports lists every proof of the feature, not only those tagged `@env`, each taken from the reports or carried as `report_intake` RULE-5 says
- RULE-43: Each section written after this change carries the fingerprint `version` 2

- PROOF-116 (RULE-41): After `--from-report out/core.xml`, the section's `reports` is `[{"path": "out/core.xml", "sha256": "<the file's sha256>"}]`; after `purlin:test`, the key is absent
- PROOF-117 (RULE-42): After `--ci --from-report`, the `ci/` section of `login` lists its 3 untagged proofs
- PROOF-118 (RULE-43): A section written by `purlin:test` carries `"fingerprint": {..., "version": 2}`

## `specs/run/run_script.md` (change A)

Change RULE-98 in place: the command line also accepts `--from-report <path>` one or more times
with `--test` or `--ci`, and refuses it with `--audit`, `--all`, `--clean`, `--settle` or a
feature name, each refusal naming the flag.

- PROOF-398 (RULE-98): `--audit --from-report out/` prints `--from-report records reports; it cannot run with --audit.` and exits 2

## `specs/review/signatures.md` or the spec that owns `facts.records_only_since` (owner decision D3)

Where the sign-off holds that every commit after a section's commit changes only records, an edit
to `.purlin/config.json` counts as records. Write it as one rule and two proofs after reading the
owning spec: one where an edit to a suite's `run` after the evidence commit leaves the project
signable with every rule passed, one where an edit to a scoped file does not.

## The docs specs

`specs/instructions/purlin_docs.md` and `purlin_agent.md` check the docs and the skills. Read them
in phase 6: a new command flag must be in `references/purlin_commands.md`, and a doc page's
sections may be counted.
