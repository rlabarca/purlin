**Verdict.** Small project: neutral, slightly better, and safe. Huge project: better, once the collision output is fixed. I ran the candidate's code with its `VERSION` changed to 0.11.0 in a temp copy.

## Small project: neutral to slightly better

I built 25 rules with pytest using 0.10.0, then ran the candidate on them.

**Better**
1. Nothing had to be rerun. All 25 rules recorded by 0.10.0 stayed current before and after the update, with or without an anchor.
2. `--list` answers "would anything run?" in 0.5 s. `--from-report` recorded 26 proofs in 0.8 s, and a sign-off accepts them.
3. Repair works with a `trunk` default branch. A collision moved the rule, proof, test comment and `Highest-` lines in 0.45 s. It named the `NOTES.md` line that still cited the old number.

**Worse or riskier**
- **No remote means no collision repair, silently.**
  - The skills' `--all --against --yes` prints nothing and exits 0, even with a local `main`.
  - Two worktrees that both typed RULE-10 by hand got no warning. `"base": "main"` fixes it, but nothing suggests that.
  - Claims do work here: `--next` gave RULE-10 to one worktree and RULE-11 to the other.
- **A repository made with `git init` and `push -u` has no `origin/HEAD`.** `--against` finds no branch until the first fetch. `--next` fetches, so this usually heals itself.
- **`--against` with no branch has two exit codes:** `--list` exits 1, `--links` exits 0.
- **A dead remote costs 10.2 s** on the first `--next`, with no explanation. The next call took 0.17 s.
- **Status speed is unchanged at this size:** about 0.5 s on both versions.
- **More steps for the agent.** Each spec edit adds `--next` and the pre-commit repair, about 0.3 s and two tool calls. The agent file also asks for `projects.py --owner` before editing a file, even with one project. A rule that contradicts another now stops to ask.

## Huge project: better

I used the generated fixture: 16 projects, 3,400 rules, 5,300 proofs, 2,032 commits. Its evidence was recorded by 0.10.4.

| Command | 0.10.4 | Candidate |
|---|---|---|
| Root status, cold | 35.0 s | 18.4 s |
| Root status, warm | 3.5 s | 2.1 s |
| One child, after an edit | 2.9 s | 1.2 s |
| `--links --all-projects --against` | none | 2.1 s |
| `--list --against --json`, 2 files touched | none | 1.1 s, 12 KB |
| `--list --all --all-projects` | none | **26.5 s, also when repeated** |

**Better**
1. Two simultaneous `--next` calls got RULE-11 and RULE-12, in under 0.3 s. Ten more at once got ten distinct numbers.
2. Collisions show in the status and fail the link check before the merge.
3. A job runner can ask what changed, run it and hand the reports back.

**Worse or riskier**
- **Repair output grows with the number of branches, and most of it is wrong.**
  - With 100 local branches cut from the current trunk, one collision printed 108 lines (17 KB) and took 4.9 s.
  - 101 of those lines had this form: `agent-1 names login PROOF-10 ... move it to PROOF-11 on that branch.`
  - Those comments correctly name trunk's PROOF-10. An agent that obeys would break them. The 20-line limit does not cover these lines.
- **`purlin:test --commit` commits a colliding spec without repairing it.**
  - It committed the spec and evidence and ended on `Every rule passes its tests on the committed evidence`. The collision appeared only as a notice above that, never under `Left to do`.
  - Repairing afterwards put 10 results out of date, so the tests had to run again.
- **Repair does not fetch.** With a stale trunk it said `Nothing to renumber`. The status was silent too.
- **The merge still conflicts.** After a clean renumber, git still conflicted in the spec, source and test. The script then resolved the spec. "The other branch has nothing to resolve" is true of numbers only.
- **Every new worktree pays the cold cost:** 18 s at the root, 1.7 s in a child.

**The parallel day.** An agent makes a few more small calls per spec edit and saves the renumbering at the merge. These can still fail only at the merge:
- text conflicts
- evidence conflicts
- numbers from clones that have not pushed or fetched

## The upgrade from 0.10.0

- **Small:** one command, under 1.5 s, one commit.
- **Huge:** `--update --yes --all-projects` took 55 s and made 16 commits.

What the notes miss or leave scattered:
1. **"Evidence stays current" is false for root anchors over child projects.** After the update both anchors read out of date, 3 rules to test. The cause is Purlin's own edit to each child's `config.json`.
2. **The update makes an existing sign-off stale.** `signed 0.1.0` became `1 commit since`. This is stated only under 0.10.4, not under 0.11.0's "Nothing is required". In a huge project that means signing every project again. On the small project, `--test --all --commit` carried everything in about 1 s with no test rerun.
3. **Mixed versions fight.** A 0.10.0 plugin tells its user to run `--update`, which rewrites `version` to 0.10.0 and commits it. It also reads specs retested by the candidate as `0 of 9`. The notes say old plugins lack a check, not that they undo the upgrade.
4. **`docs/upgrading.md` has no section for 0.10.0.** It opens for 0.9.5 users, then jumps to 0.10.4.

Folders set up separately under 0.10.0 became root and child with no edits. That also cleared nine false "comment to correct" lines.

## Surface and token cost

| | Count | Items |
|---|---|---|
| Must learn, small | 1 | everyone updates the plugin together |
| Must learn, huge | about 6 | parent and child, `--project`, `--all-projects`, `base`, child sign-off order, the `--links --against` check |
| Only when it applies | about 12 | `--from-report`, `--list`, `--json`, `--split` and its options, `cwd`, `{project}`, `/` scopes, collision lines, moved-number lines, older-plugin line |
| Never sees | the rest | claims, fetch record, caches, format versions |

| Words | 0.10.0 | 0.10.4 | Candidate |
|---|---|---|---|
| Agent file | 1,516 | 1,724 | 1,724 |
| spec | 2,295 | 2,313 | 2,353 |
| build | 2,625 | 2,643 | 2,664 |
| test | 2,551 | 2,571 | 2,609 |
| status | 1,708 | 1,918 | 1,944 |
| drift | 734 | 769 | 795 |
| init | 1,596 | 1,636 | 1,665 |
| sign | 3,009 | 3,048 | 3,084 |
| audit | 2,052 | 2,072 | 2,072 |
| anchor | 1,018 | 1,038 | 1,038 |
| spec-from-code | 1,327 | 1,345 | 1,345 |
| `purlin_commands.md` | 4,446 | 5,031 | 6,438 |
| `projects.md` | 0 | 5,555 | 6,129 |

Skill growth is small, about 3% in total. The real cost is `projects.md`: nearly every skill tells the agent to read all 6,129 words in any nested project.

## Five changes before shipping, ranked

1. **Fix the other-branch lines.** Skip a branch whose comment is trunk's own line, and cap the rest.
2. **Repair, or refuse, in `purlin:test --commit`** when a number collides, and count collisions under `Left to do`.
3. **Stop the upgrade from putting root anchors out of date**, or say so. Put "sign-offs become stale; run `--test --all --commit`" in the 0.11.0 upgrade section.
4. **Handle no remote.** Fall back to local `main` or `master`, or print one line suggesting `base`.
5. **Write a "From 0.10.0" section** that warns about mixed plugin versions. Split a one-page agent summary out of `projects.md`.

Small repair: in `agents/purlin.md`, the nested-projects text was inserted mid-paragraph, so "It returns the two facts" no longer refers to the status.

## Not tested

- **Skill behaviour in live sessions.** I ran the scripts and read the skill text, so step counts come from the text.
- **A real 0.10.0 huge project.** The large fixture came from 0.10.4.
- **Large-scale sign-offs, `--ci`, Windows, and TRX, Go or jest reports.** I signed one small version and tried pytest reports only.
- **The audit and AI proofs.** They start model sessions.

All three worktrees and the temp folder are removed. No existing checkout was changed.