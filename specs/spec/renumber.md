# Feature: renumber

> Description: The renumbering helper `purlin:spec` runs when a spec writes a number twice or a
>   test comment names a proof whose wording, since its test was last changed, moved to another
>   id. It first resolves a conflict git left in the spec where both sides only added lines, then
>   plans the edits to the spec and to the test comments of this checkout, the line not already
>   on the default branch moving, prints the plan, asks, and makes it only on a yes. It reads
>   this checkout alone, less the fetch `--next` and a bare `--against` make first, names comments on other branches, and each other line of the project that cites a number that
>   moves, without touching them, and commits nothing. With `--all` it plans every spec of the project in one run. With `--against <ref>`
>   the lines this branch added since the merge base with the ref move, whichever side of the
>   file they are on, to numbers above the highest either side has held; with no ref named it
>   compares with the branch this checkout's work joins. With `--next` it gives
>   the next free numbers of one spec over every branch this clone holds, as many of each kind as
>   asked, and claims them for the worktree, so two worktrees never get the same number.
> Scope: scripts/spec/renumber.py, scripts/mcp/purlin/collisions.py
> Stack: python/stdlib (argparse, re, subprocess), git
> Highest-Rule: 49
> Highest-Proof: 106

## Rules

- RULE-2: Of a number written twice, the line not on the default branch's copy moves to the next free number of its kind
- RULE-4: Without `--against`, a committed test comment naming the moved id ends on the line whose words it was written for, moving or staying as that line does, and one not committed is named in the plan and left as written
- RULE-9: A rule that moves takes with it each proof line naming it that is not on the default branch's copy, and where both sides wrote one proof in the same words this branch's takes a number of its own; a run answered yes makes the edits in the working tree and commits nothing
- RULE-11: A run without `--dry-run` prints the plan, then asks `Do it? [y/N] `: `y`, `yes` or `--yes` makes the edits, and any other answer, an empty one or the end of input changes no file and ends on `Nothing is changed.`
- RULE-13: A conflict git's record shows to only add rule, proof or `> Highest-` lines is resolved with every added rule and proof kept and the higher of two `> Highest-` lines; any other conflict is left as it is and named with its line and why
- RULE-14: `--all` plans every spec of the project in one plan and one question, and with `--yes` makes every edit, ending `Renumbered in <n> specs: <l> spec lines and <c> test comments. Nothing is committed.`
- RULE-15: With `--against <ref>`, of a number this branch and `<ref>` both took, the line this branch added since the merge base moves, wherever it stands in the file, and the line `<ref>` holds keeps the number; this branch's test comments move with its line, and `<ref>`'s stay
- RULE-18: A run exits 0 when nothing is left for a person, and 1 when a conflict is left, a test comment that is not committed is left as written, or the answer was not yes; a dry run that prints its plan exits 0
- RULE-19: `--against` with a ref this clone does not have prints `<ref>: not found. Run git fetch.`, and with no merge base prints `<ref>: no merge base in this clone. Fetch more history: git fetch --deepen 200.`; each changes nothing and exits 1
- RULE-21: `renumber.py <spec> --next` prints `<spec>: the next rule is RULE-<n> and the next proof is PROOF-<m>.`, each, less one this worktree was given before and has not written, one more than the highest number of its kind the spec holds or names in its `> Highest-` line in the working tree and on every branch this clone holds, local and fetched, and changes no file of the checkout
- RULE-23: `--against` with no ref named, in a checkout that knows no branch its work joins, asks nothing, changes nothing and exits 0; with `--yes` it prints nothing, and else `--against: no branch to compare with, so nothing was compared. To name one, set base in .purlin/config.json.`
- RULE-24: `--next` with `--rules <n>` and `--proofs <m>` gives that many numbers of each kind, 1 of a kind not counted and none of a kind counted 0, and prints `<spec>: the next rules are RULE-<a> to RULE-<b> and the next proofs are PROOF-<c> to PROOF-<d>.`, a comma between numbers that do not follow each other
- RULE-25: A number `--next` gave is claimed for the worktree that asked: `--next` on that spec in any other worktree of the clone never gives it, two run at the same moment included
- RULE-26: A claim ends once a branch of the clone holds that number in that spec, and 14 days after the number was given otherwise; a number only a working tree holds stays claimed
- RULE-36: `--next` first fetches, for at most 10 seconds, printing `<remote> was not reached, so numbers come from what this clone already holds.` where it is stopped then and nothing where it fails sooner, the remote of the branch this checkout's work joins, or else `origin`, or else the first remote; it fetches nothing in a clone with no remote, where that branch was updated in the last 5 minutes, and where a run fetched that remote or failed to in the last 5 minutes
- RULE-47: A spec whose file is not UTF-8 text or cannot be opened is named and never written, and the other specs are still renumbered
- RULE-48: No person is stopped for a merge conflict in which nothing is decided, and none is passed over where something is: a dry run says which of the two it is
- RULE-49: A test comment is never pointed away from the proof its test was written for, and resolving a merge conflict changes only a comment whose own number moves in that resolution

## Proof

- PROOF-2 (RULE-2): After a merge, `login` writes `PROOF-4` twice, the branch's `B` on line 13 above `origin/main`'s `A` on line 14, with `> Highest-Proof: 4`; the plan reads `login: PROOF-4 at line 13 becomes PROOF-5: "B".`
- PROOF-5 (RULE-4): After the merge of PROOF-2, a comment naming `login PROOF-4` committed on the branch while `PROOF-4` read `B` is planned as `tests/test_b.py:1 names login PROOF-4 and moves to PROOF-5.`, and after the run names `PROOF-5`
- PROOF-6 (RULE-4): After the merge of PROOF-2, a comment naming `login PROOF-4` committed on `origin/main` while `PROOF-4` read `A` is named in no line of the plan, and after the run still names `PROOF-4`
- PROOF-11 (RULE-9): After a merge, `login` writes `RULE-2` twice, the branch's with its proof `PROOF-3` and `origin/main`'s with `PROOF-2`; the plan reads `login: PROOF-3 at line 16 now names RULE-3.` and names no line for `PROOF-2`, which after the run still names `RULE-2`
- PROOF-12 (RULE-9): After the merge of PROOF-2, a run with `--yes` ends `Renumbered in login: 1 spec line and 1 test comment. Nothing is committed.`; HEAD names the commit it named before, and git lists the spec and `tests/test_b.py` as changed and not committed
- PROOF-15 (RULE-11): After the merge of PROOF-2, a run with neither `--dry-run` nor `--yes` and nothing to answer from prints the plan, then `Do it? [y/N] `, ends `Nothing is changed.`, exits 1, and the spec and every test file read byte for byte as before
- PROOF-16 (RULE-11): After the merge of PROOF-2, a run answered `y` on its input ends `Renumbered in login: 1 spec line and 1 test comment. Nothing is committed.`
- PROOF-20 (RULE-13): `main` rewords `RULE-2` to `A2` and the branch to `B2`, and the merge stops on that line at line 18; the plan prints `login: the conflict at line 18 is left: both sides changed RULE-2. Resolve it by hand, then run purlin:spec login again.`, and after a run with `--yes` those lines read as before
- PROOF-21 (RULE-13): A conflict at line 3 of `login` holds a `> Description:` line on each side; the plan prints `login: the conflict at line 3 is left: it holds a line that is not a rule, a proof or a > Highest- line. Resolve it by hand, then run purlin:spec login again.`
- PROOF-22 (RULE-14): In a checkout with no remote, `login` writes `PROOF-2` twice and `signup` writes `RULE-2` twice; `renumber.py --all --yes` ends `Renumbered in 2 specs: 2 spec lines and 0 test comments. Nothing is committed.`
- PROOF-23 (RULE-14): `renumber.py --all --dry-run` over the same checkout prints a plan line for each spec and one `Nothing is changed: this is a dry run.`
- PROOF-24 (RULE-15): After `git merge main` into the branch stops on `login`, `main`'s `RULE-9: A` sits below the branch's `RULE-9: B` once the conflict is resolved; `--against main --yes` makes the branch's line `RULE-10: B` and leaves `RULE-9: A`
- PROOF-25 (RULE-15): The branch's committed marker naming `login RULE-9`, written for `B`, moves to `RULE-10`, and `main`'s marker for `A` still names `RULE-9`
- PROOF-28 (RULE-18): A run that leaves a conflict both sides changed exits 1, and a run over a spec with nothing to renumber prints `login: nothing to renumber.` and exits 0
- PROOF-29 (RULE-19): `--against origin/nope` prints `origin/nope: not found. Run git fetch.`, changes no file and exits 1
- PROOF-32 (RULE-21): `login`'s highest rule and proof are `RULE-8` and `PROOF-8`, as both `> Highest-` lines say; a fetched branch `origin/feature` adds `RULE-9` and `PROOF-14`; `renumber.py login --next` prints `login: the next rule is RULE-10 and the next proof is PROOF-15.` and changes no file of the checkout
- PROOF-33 (RULE-21): In a clone with no remote and no other branch, the same spec gives `login: the next rule is RULE-9 and the next proof is PROOF-9.`
- PROOF-35 (RULE-23): In a checkout with no remote, `renumber.py --all --against --yes` prints nothing, exits 0, and every file reads as before
- PROOF-36 (RULE-23): In a checkout with no remote whose `login` writes `PROOF-2` twice, `renumber.py login --against`, with neither `--yes` nor anything to answer from, prints `--against: no branch to compare with, so nothing was compared. To name one, set base in .purlin/config.json.` alone, exits 0 and leaves the spec as it was
- PROOF-37 (RULE-24): `login`'s highest rule and proof are `RULE-8` and `PROOF-8`; `renumber.py login --next --rules 3 --proofs 5` prints `login: the next rules are RULE-9 to RULE-11 and the next proofs are PROOF-9 to PROOF-13.`
- PROOF-38 (RULE-24): On the same spec, `renumber.py login --next --rules 0 --proofs 2` prints `login: the next proofs are PROOF-9 to PROOF-10.`, and a plain `--next` after it gives `RULE-9`
- PROOF-39 (RULE-24): Each of `login --rules 2` without `--next`, `login --next --rules 0 --proofs 0` and `login --next --rules -1` exits 2, and a plain `--next` after them still gives `RULE-9` and `PROOF-9`
- PROOF-40 (RULE-25): In one worktree of a clone `--next` gives `RULE-9` and `PROOF-9`, and nothing is written or committed; in a second worktree `--next` prints `login: the next rule is RULE-10 and the next proof is PROOF-10.`
- PROOF-41 (RULE-25): In 8 worktrees of one clone, 8 runs of `--next --rules 2 --proofs 3`, one in each, are started at the same moment; the 16 rule numbers they print are `RULE-9` to `RULE-24` and the 24 proof numbers `PROOF-9` to `PROOF-32`, each given once
- PROOF-42 (RULE-25): On Windows, the same 8 runs at the same moment in 8 worktrees give `RULE-9` to `RULE-24` and `PROOF-9` to `PROOF-32`, each once @env(windows)
- PROOF-43 (RULE-26): `RULE-9` is taken with `--next` and committed on a branch, `--next` is run for a proof alone, and that branch is then deleted; `--next` gives `RULE-9` again
- PROOF-44 (RULE-26): One worktree takes `RULE-9`, writes it into its spec without committing it, and asks for one more proof; `--next` in a second worktree gives `RULE-10`
- PROOF-45 (RULE-26): One worktree claimed `RULE-9` 14 days less one hour ago and no branch holds it; `--next` in a second worktree gives `RULE-10`
- PROOF-46 (RULE-26): One worktree claimed `RULE-9` 14 days and one hour ago and no branch holds it; `--next` in a second worktree gives `RULE-9`
- PROOF-69 (RULE-36): A clone last updated `origin/main` 6 minutes ago, and a branch of its remote has since added `RULE-9`; `renumber.py login --next` gives `RULE-10`
- PROOF-70 (RULE-36): The clone of PROOF-69 updated `origin/main` 1 minute ago; `--next` starts no `git fetch` and gives `RULE-9`
- PROOF-71 (RULE-36): In a clone whose remote is a folder that is gone, `--next` prints `login: the next rule is RULE-9 and the next proof is PROOF-9.` alone, nothing else on either output, and exits 0
- PROOF-72 (RULE-36): In a clone whose remote takes the connection and never answers, `--next` prints `origin was not reached, so numbers come from what this clone already holds.` and then `login: the next rule is RULE-9 and the next proof is PROOF-9.` within 25 seconds and exits 0
- PROOF-76 (RULE-23): In a clone whose remote was never fetched, and in one that fetched only the branch `trunk`, with no default branch recorded, from a remote that is gone since, `renumber.py --all --against --yes` prints nothing, exits 0, and every file reads as before
- PROOF-81 (RULE-36): The settings hold `"base": "upstream/main"`, `upstream` has gained `RULE-9` since the last fetch and `origin` has not; `--next` gives `RULE-10`
- PROOF-82 (RULE-36): In a clone whose remote takes the connection and never answers, a `--next` right after one that waited prints its numbers alone in under 5 seconds and starts no `git fetch`
- PROOF-83 (RULE-36): In a clone whose last update is 6 minutes old and whose remote has nothing new, `--next` starts one `git fetch`, and a second `--next` starts none
- PROOF-104 (RULE-47): `login` writes `PROOF-4` twice beside `latin`, saved in Latin-1; `--all --yes` moves `login`'s, prints `latin: spec to repair. Its file is not UTF-8 text.`, leaves the bytes of `latin` as they were and exits 1
- PROOF-105 (RULE-48): Two branches each add a proof under a number of its own, `> Highest-Proof:` 9 and 10; the line before the dry run's last reads `No need to ask: both sides are kept and no number moves.`; where both add `RULE-9` it reads `Ask first: a number or a test comment moves.`, and where both reword `RULE-2`, or one conflict of two is so, `Ask first: a conflict is left.`
- PROOF-106 (RULE-49): An earlier merge moved `PROOF-9` and `PROOF-10` and their test comments up one and left the tests as they were; two branches then each add a proof under a number of its own, and resolving that conflict with `--yes` leaves the test file as it was; once merged, the plan reads `login: nothing to renumber.`; a comment whose proof was reworded and its words given to `PROOF-11` also stays in the resolution, and moves in the run after it
