# Feature: renumber

> Description: The renumbering helper `purlin:spec` runs when a spec writes a number twice or a
>   test comment names a proof whose wording, since its test was last changed, moved to another
>   id. It first resolves a conflict git left in the spec where both sides only added lines, then
>   plans the edits to the spec and to the test comments of this checkout, the line not already
>   on the default branch moving, prints the plan, asks, and makes it only on a yes. It reads
>   this checkout alone, less the fetch `--next` makes first, names comments on other branches, and each other line of the project that cites a number that
>   moves, without touching them, and commits nothing. With `--all` it plans every spec of the project in one run. With `--against <ref>`
>   the lines this branch added since the merge base with the ref move, whichever side of the
>   file they are on, to numbers above the highest either side has held; with no ref named it
>   compares with the branch this checkout's work joins. With `--next` it gives
>   the next free numbers of one spec over every branch this clone holds, as many of each kind as
>   asked, and claims them for the worktree, so two worktrees never get the same number.
> Scope: scripts/spec/renumber.py, scripts/mcp/purlin/collisions.py
> Stack: python/stdlib (argparse, re, subprocess), git
> Highest-Rule: 42
> Highest-Proof: 94

## Rules

- RULE-1: A dry run prints the plan and changes no file, ending on `Nothing is changed: this is a dry run.`
- RULE-2: Of a number written twice, the line not on the default branch's copy moves to the next free number of its kind
- RULE-3: Where neither line is on the default branch's copy, or this checkout has no default branch, the later line in the file moves
- RULE-4: Without `--against`, a committed test comment naming the moved id moves with it when it was written while the id read the moving line's text, and stays when it was written for the other line's text
- RULE-5: Without `--against`, a test comment naming the moved id that is not committed is named in the plan and left as written
- RULE-6: Without `--against`, a test comment whose proof's wording changed after its test was last changed moves to the id of the same spec that now holds the wording the proof had at that change
- RULE-7: The spec's `> Highest-Rule:` or `> Highest-Proof:` line is raised to the new number
- RULE-8: A comment on another branch that names the moved id is named with that branch, the file and the line where that branch wrote it for the line that moves, and no other is: not one that a commit of this checkout's history or of the branch compared with last wrote, and not one of a branch whose copy of the spec holds another line under that id; no other branch is changed
- RULE-9: A rule that moves takes with it each proof line naming it that is not on the default branch's copy, and a run answered yes makes the edits in the working tree and commits nothing
- RULE-11: A run without `--dry-run` prints the plan, then asks `Do it? [y/N] `: `y`, `yes` or `--yes` makes the edits, and any other answer, an empty one or the end of input changes no file and ends on `Nothing is changed.`
- RULE-12: A conflict git left in the spec, whose two sides only add rule lines, proof lines or `> Highest-` lines, is resolved in the same plan and the same run, before the renumbering: both sides' lines are kept, a line both sides hold once, and of two `> Highest-` lines of one kind the higher stays
- RULE-13: A conflict in which a side changes or removes a line of the version both sides started from, or holds any other kind of line, or for which git holds no such version, is left as it is and named with its line and why
- RULE-14: `--all` plans every spec of the project in one plan and one question, and with `--yes` makes every edit, ending `Renumbered in <n> specs: <l> spec lines and <c> test comments. Nothing is committed.`
- RULE-15: With `--against <ref>`, of a number this branch and `<ref>` both took, the line this branch added since the merge base moves, wherever it stands in the file, and the line `<ref>` holds keeps the number
- RULE-16: With `--against <ref>`, a moved line takes one more than the highest of this spec's `> Highest-` line, `<ref>`'s `> Highest-` line, every number either side's copy holds and every number claimed in this spec
- RULE-17: With `--against <ref>`, a number this branch added that `<ref>` has retired moves as RULE-16 says
- RULE-18: A run exits 0 when nothing is left for a person, and 1 when a conflict is left, a test comment is left as RULE-5 says, or the answer was not yes; a dry run that prints its plan exits 0
- RULE-19: `--against` with a ref this clone does not have prints `<ref>: not found. Run git fetch.`, and with no merge base prints `<ref>: no merge base in this clone. Fetch more history: git fetch --deepen 200.`; each changes nothing and exits 1
- RULE-20: `--yes` with `--against <ref>` moves, without asking, only lines this branch added since the merge base, so a number the merge base or `<ref>` itself writes twice stays, and still leaves a conflict where both sides changed one line, exiting 1 as RULE-18 says
- RULE-21: `renumber.py <spec> --next` prints `<spec>: the next rule is RULE-<n> and the next proof is PROOF-<m>.`, each, less one RULE-40 gives back, one more than the highest number of its kind the spec holds or names in its `> Highest-` line in the working tree and on every branch this clone holds, local and fetched, and changes no file of the checkout
- RULE-22: `--against` with no ref named compares with the branch this checkout's work joins, the one the status compares with
- RULE-23: `--against` with no ref named, in a checkout that knows no branch its work joins, asks nothing, changes nothing and exits 0; with `--yes` it prints nothing, and else `--against: no branch to compare with, so nothing was compared. To name one, set base in .purlin/config.json.`
- RULE-24: `--next` with `--rules <n>` and `--proofs <m>` gives that many numbers of each kind, 1 of a kind not counted and none of a kind counted 0, and prints `<spec>: the next rules are RULE-<a> to RULE-<b> and the next proofs are PROOF-<c> to PROOF-<d>.`, a comma between numbers that do not follow each other
- RULE-25: A number `--next` gave is claimed for the worktree that asked: `--next` on that spec in any other worktree of the clone never gives it, two run at the same moment included
- RULE-26: A claim ends once a branch of the clone holds that number in that spec, and 14 days after the number was given otherwise; a number only a working tree holds stays claimed
- RULE-27: `--next` keeps its claims in the clone's git folder, so git lists nothing new in any worktree, an ignored file included
- RULE-28: Claims that cannot be read count as none and are written again, and where claims cannot be kept, as outside a git repository, `--next` answers without them; neither prints a further line
- RULE-29: Two projects of one repository that each hold a spec of one name have claims of their own
- RULE-30: A plan that moves a number names each tracked line of the project that cites the old number by its full name, `<spec> RULE-N` or `<spec> PROOF-N`, and is no test comment the plan has read, with the file, the line and the new number, and does not change that line
- RULE-31: In the spec whose number moves, a line whose words name the old number alone, or a proof line that names the moved rule and stays as it is, is named the same way, less a line the copy on the default branch, or on the ref of `--against`, also holds
- RULE-32: A plan names at most 20 lines that name a moved number and stay, those of RULE-30 and RULE-31 and then those of RULE-8, and then prints one line counting the rest
- RULE-33: Such lines change neither the question, the edits nor the exit code of a run
- RULE-34: With `--against <ref>`, a test comment naming a number that moves moves with it, committed or not and whatever the proof read when the comment was written, unless a commit `<ref>` holds last wrote it: that one names `<ref>`'s line and stays
- RULE-35: With `--against <ref>`, a run compares only the specs this branch changed since the merge base, and starts no `git blame` where no number moves
- RULE-36: `--next` first fetches, for at most 10 seconds and saying nothing where that fails, the remote of the branch this checkout's work joins, or else `origin`, or else the first remote; it fetches nothing in a clone with no remote, where that branch was updated in the last 5 minutes, and where a `--next` fetched that remote or failed to in the last 5 minutes
- RULE-37: A line that moves takes a number above every number claimed in its spec, and once the edits are made that number is claimed in turn
- RULE-39: Where a rule moves and a proof line naming it is one `<ref>`, or the default branch, holds word for word, this branch's proof takes a number of its own, names the moved rule and takes this branch's test comments with it; in a spec already merged, where one line stands for both sides, the proof is added below that line where a test comment of this branch names it
- RULE-40: `--next` first gives back, lowest first, the numbers its worktree claims in that spec and has not written there, then new ones, and ends the worktree's claims past the count asked for; a kind counted 0 keeps its claims
- RULE-41: Without `--against`, the branch a line is compared with is the one drift compares with: the `base` setting, or else the default branch
- RULE-42: A plan starts no more git programs where the clone holds 30 more branches, none with a comment naming a moved number of its own, than where it holds none

## Proof

- PROOF-1 (RULE-1): In a checkout whose `login` writes `PROOF-4` twice, `renumber.py login --dry-run` prints its plan and ends `Nothing is changed: this is a dry run.`; the spec and every test file read byte for byte as before
- PROOF-2 (RULE-2): After a merge, `login` writes `PROOF-4` twice, the branch's `B` on line 13 above `origin/main`'s `A` on line 14, with `> Highest-Proof: 4`; the plan reads `login: PROOF-4 at line 13 becomes PROOF-5: "B".`
- PROOF-3 (RULE-3): `login` writes `PROOF-7` twice, `X` on line 13 then `Y` on line 14, and `origin/main` holds neither; the plan reads `login: PROOF-7 at line 14 becomes PROOF-8: "Y". Neither line is on origin/main, so the later one moves.`
- PROOF-4 (RULE-3): In a checkout with no remote, `login` writes `PROOF-4` twice, `A` on line 13 then `B` on line 14; the plan reads `login: PROOF-4 at line 14 becomes PROOF-5: "B". This checkout has no copy of a default branch, so the later one moves.`
- PROOF-5 (RULE-4): After the merge of PROOF-2, a comment naming `login PROOF-4` committed on the branch while `PROOF-4` read `B` is planned as `tests/test_b.py:1 names login PROOF-4 and moves to PROOF-5.`, and after the run names `PROOF-5`
- PROOF-6 (RULE-4): After the merge of PROOF-2, a comment naming `login PROOF-4` committed on `origin/main` while `PROOF-4` read `A` is named in no line of the plan, and after the run still names `PROOF-4`
- PROOF-7 (RULE-5): After the merge of PROOF-2, a test file not yet committed names `login PROOF-4`; the plan reads `tests/test_new.py:1 names login PROOF-4 and is not committed, so it is not changed: check which proof it means.`, and after the run the file still names `PROOF-4`
- PROOF-8 (RULE-6): A test marked `login PROOF-4` is committed while it reads `A`; a later commit rewords `PROOF-4` to `B` and writes `A` under `PROOF-6`; the plan reads `tests/test_login.py:1 names login PROOF-4 and moves to PROOF-6, where its old wording is now.`, and after the run the comment names `PROOF-6`
- PROOF-9 (RULE-7): After the merge of PROOF-2, the plan reads `login: > Highest-Proof: 4 becomes 5.`, and after the run the spec carries `> Highest-Proof: 5`
- PROOF-10 (RULE-8): After the merge of PROOF-2, `origin/qa/age-proofs`, not merged here, holds `B` as its `PROOF-4` and a comment naming `login PROOF-4`; the plan reads `origin/qa/age-proofs names login PROOF-4 at tests/test_qa.py:1, which this checkout does not change. If it means the line that moves, move it to PROOF-5 on that branch.`, and after the run that branch names the same commit
- PROOF-11 (RULE-9): After a merge, `login` writes `RULE-2` twice, the branch's with its proof `PROOF-3` and `origin/main`'s with `PROOF-2`; the plan reads `login: PROOF-3 at line 16 now names RULE-3.` and names no line for `PROOF-2`, which after the run still names `RULE-2`
- PROOF-12 (RULE-9): After the merge of PROOF-2, a run with `--yes` ends `Renumbered in login: 1 spec line and 1 test comment. Nothing is committed.`; HEAD names the commit it named before, and git lists the spec and `tests/test_b.py` as changed and not committed
- PROOF-15 (RULE-11): After the merge of PROOF-2, a run with neither `--dry-run` nor `--yes` and nothing to answer from prints the plan, then `Do it? [y/N] `, ends `Nothing is changed.`, exits 1, and the spec and every test file read byte for byte as before
- PROOF-16 (RULE-11): After the merge of PROOF-2, a run answered `y` on its input ends `Renumbered in login: 1 spec line and 1 test comment. Nothing is committed.`
- PROOF-17 (RULE-12): `main` and the branch `qa/login` each add a `RULE-9` line to `login`, `A` and `B`, and the merge stops on them at line 20; the dry run prints `login: the conflict at line 20 keeps both sides: 1 line from HEAD and 1 from qa/login.`, and after a run with `--yes` the spec holds no conflict line, `RULE-9: A` and `RULE-10: B`
- PROOF-18 (RULE-12): The same merge leaves `> Highest-Proof: 9` on `HEAD`'s side of a conflict at line 6 and `> Highest-Proof: 10` on the branch's; the dry run prints `login: the conflict at line 6 takes > Highest-Proof: 10, the higher of 9 and 10.` and, since the same plan renumbers, `login: > Highest-Proof: 10 becomes 11.`, and after a run with `--yes` the spec holds one `> Highest-Proof:` line, `> Highest-Proof: 11` at line 6
- PROOF-19 (RULE-12): A merge leaves one conflict in `login`, each side adding a proof under a number of its own; a run with `--yes` ends `Resolved 1 conflict in login. Nothing is committed.`, the spec holds both proofs and no conflict line, and git still lists the spec as not merged
- PROOF-20 (RULE-13): `main` rewords `RULE-2` to `A2` and the branch to `B2`, and the merge stops on that line at line 18; the plan prints `login: the conflict at line 18 is left: both sides changed RULE-2. Resolve it by hand, then run purlin:spec login again.`, and after a run with `--yes` those lines read as before
- PROOF-21 (RULE-13): A conflict at line 3 of `login` holds a `> Description:` line on each side; the plan prints `login: the conflict at line 3 is left: it holds a line that is not a rule, a proof or a > Highest- line. Resolve it by hand, then run purlin:spec login again.`
- PROOF-22 (RULE-14): In a checkout with no remote, `login` writes `PROOF-2` twice and `signup` writes `RULE-2` twice; `renumber.py --all --yes` ends `Renumbered in 2 specs: 2 spec lines and 0 test comments. Nothing is committed.`
- PROOF-23 (RULE-14): `renumber.py --all --dry-run` over the same checkout prints a plan line for each spec and one `Nothing is changed: this is a dry run.`
- PROOF-24 (RULE-15): After `git merge main` into the branch stops on `login`, `main`'s `RULE-9: A` sits below the branch's `RULE-9: B` once the conflict is resolved; `--against main --yes` makes the branch's line `RULE-10: B` and leaves `RULE-9: A`
- PROOF-25 (RULE-15): The branch's committed marker naming `login RULE-9`, written for `B`, moves to `RULE-10`, and `main`'s marker for `A` still names `RULE-9`
- PROOF-26 (RULE-16): The branch holds `> Highest-Rule: 9` with its own `RULE-9: B`, and `main` holds `RULE-9: A` and `> Highest-Rule: 12`; `--against main --yes` makes the branch's line `RULE-13: B` and its header `> Highest-Rule: 13`
- PROOF-27 (RULE-17): `main` added `RULE-9` and removed it, leaving `> Highest-Rule: 9`, and the branch added `RULE-9: B`; `--against main --yes` makes it `RULE-10: B`
- PROOF-28 (RULE-18): A run that leaves a conflict both sides changed exits 1, and a run over a spec with nothing to renumber prints `login: nothing to renumber.` and exits 0
- PROOF-29 (RULE-19): `--against origin/nope` prints `origin/nope: not found. Run git fetch.`, changes no file and exits 1
- PROOF-30 (RULE-20): On a branch whose own `login RULE-9: B` and its committed marker clash with `main`'s `RULE-9: A`, not yet merged, `--all --against main --yes` asks nothing, prints `login: RULE-9 at line 14 becomes RULE-10: "B". main holds RULE-9 with other text.` and ends `Renumbered in 1 spec: 1 spec line and 1 test comment. Nothing is committed.`
- PROOF-31 (RULE-20): A conflict in which both sides reworded `RULE-2` is left with `--all --against main --yes`, and the run exits 1
- PROOF-32 (RULE-21): `login`'s highest rule and proof are `RULE-8` and `PROOF-8`, as both `> Highest-` lines say; a fetched branch `origin/feature` adds `RULE-9` and `PROOF-14`; `renumber.py login --next` prints `login: the next rule is RULE-10 and the next proof is PROOF-15.` and changes no file of the checkout
- PROOF-33 (RULE-21): In a clone with no remote and no other branch, the same spec gives `login: the next rule is RULE-9 and the next proof is PROOF-9.`
- PROOF-34 (RULE-22): In a clone, `origin/main` holds `RULE-9: A` and the branch, made before that, holds `RULE-9: B`; `renumber.py --all --against --yes`, naming no ref, prints `login: RULE-9 at line 14 becomes RULE-10: "B". origin/main holds RULE-9 with other text.` and exits 0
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
- PROOF-47 (RULE-27): In a clone with two worktrees and an ignored file, `git status --porcelain --ignored` prints the same in each worktree before and after `--next` gives a number in one of them
- PROOF-48 (RULE-28): The claims file of a clone is overwritten with `{"specs`; `--next` prints `login: the next rule is RULE-9 and the next proof is PROOF-9.` alone and exits 0, and `--next` in a second worktree after it gives `RULE-10`
- PROOF-49 (RULE-28): In a project folder outside any git repository, `--next` run twice prints `login: the next rule is RULE-9 and the next proof is PROOF-9.` alone each time, and exits 0
- PROOF-50 (RULE-28): In a clone where a plain file stands in the place of the claims' folder, `--next` prints `login: the next rule is RULE-9 and the next proof is PROOF-9.` alone, nothing else on either output, and exits 0
- PROOF-51 (RULE-29): `apps/a` and `apps/b` of one repository each hold a `login` whose highest rule is `RULE-8`; `--next` gives `RULE-9` in `apps/a`, and in a second worktree `RULE-9` in `apps/b` and `RULE-10` in `apps/a`
- PROOF-52 (RULE-30): After the merge of PROOF-2, line 3 of the committed `docs/guide.md` reads `See login PROOF-4.`; the plan reads `docs/guide.md:3 names login PROOF-4, which is not changed. If it means the line that moves, change it to PROOF-5.`, and after a run with `--yes` the guide reads as before
- PROOF-53 (RULE-30): After the merge of PROOF-2, the committed `docs/guide.md` holds `login PROOF-40`, `my-login PROOF-4`, `signup PROOF-4` and a bare `PROOF-4`, each on a line of its own; the plan names no line of it
- PROOF-54 (RULE-30): After the merge of PROOF-2, a proof line of the spec `signup` reads `Opens as login PROOF-4 says`; the plan names that line of `specs/auth/signup.md`, by its number, with `PROOF-5`
- PROOF-55 (RULE-30): After the merge of PROOF-2, with no line citing `login PROOF-4` but the two committed test comments, one that moves and one written for the other line, no line of the plan ends `change it to PROOF-5.`
- PROOF-56 (RULE-30): A project below this one holds a `login` of its own, and its guide and that of a second project below, which holds none, each read `login PROOF-4`; after the merge of PROOF-2 the plan names the second guide and not the first
- PROOF-57 (RULE-31): After a merge that moves the branch's `RULE-2` to `RULE-3`, its proof on line 16 reads `PROOF-3 (RULE-2): As RULE-2 says`; the plan reads `specs/auth/login.md:16 names RULE-2, which is not changed. If it means the line that moves, change it to RULE-3.` and names no line for `origin/main`'s own proof of `RULE-2`
- PROOF-58 (RULE-31): In a checkout with no remote, `signup` writes `RULE-2` twice above one proof line, `PROOF-2 (RULE-2): Two`, on line 14; the plan reads `specs/auth/signup.md:14 names RULE-2, which is not changed. If it means the line that moves, change it to RULE-3.`
- PROOF-59 (RULE-32): After the merge of PROOF-2, with no other branch, 20 lines of a committed guide cite `login PROOF-4`; the plan names all 20 and counts none
- PROOF-60 (RULE-32): After the merge of PROOF-2, with no other branch, 23 lines of a committed guide cite `login PROOF-4`; the plan names the first 20 and then prints `3 more lines name a number that moves and are not changed. Search the project for each number above.`
- PROOF-61 (RULE-33): With the guide of PROOF-52, a run with `--yes` exits 0 and ends `Renumbered in login: 1 spec line and 1 test comment. Nothing is committed.`
- PROOF-62 (RULE-34): The branch's `login RULE-9: B` clashes with `main`'s `RULE-9: A`, and a test file not yet committed names `login RULE-9`; `--all --against main --yes` prints `tests/test_new.py:1 names login RULE-9 and moves to RULE-10.`, exits 0, and the file names `RULE-10`
- PROOF-63 (RULE-34): The branch commits `PROOF-9: B` with its test comment, rewords it to `B2` in a later commit, and `main` holds `PROOF-9: A`; `--all --against main --yes` exits 0 and the comment names `PROOF-10`
- PROOF-64 (RULE-34): A merge of `main` that keeps both `RULE-9: A` and the branch's `RULE-9: B` is committed; `--all --against main --yes` moves the branch's committed comment and one not committed to `RULE-10`, `main`'s comment still names `RULE-9`, and the run exits 0
- PROOF-65 (RULE-20): The merge base and `main` both hold a `signup` that writes `RULE-2` twice, and the branch adds `RULE-3` to it; `--all --against main --yes` prints `Nothing to renumber in 2 specs.`, exits 0 and leaves `signup` as it was
- PROOF-66 (RULE-20): The merge base holds `RULE-8: X`, `main` rewords it to `X2`, and the branch writes `RULE-8: Y` on the line above `RULE-8: X`; `--against main --yes` makes the branch's line `RULE-9: Y` and leaves `RULE-8: X`
- PROOF-67 (RULE-35): In a repository of 12 specs, each with a marked test, a branch changes no spec and `main` changes all 12; `--all --against main --yes` prints `Nothing to renumber in 12 specs.` and starts no `git blame` and no `git show`
- PROOF-68 (RULE-35): In the same repository a branch adds `RULE-2` to one spec, a number `main` does not hold; `--all --against main --yes` prints `Nothing to renumber in 12 specs.` and starts no `git blame`
- PROOF-69 (RULE-36): A clone last updated `origin/main` 6 minutes ago, and a branch of its remote has since added `RULE-9`; `renumber.py login --next` gives `RULE-10`
- PROOF-70 (RULE-36): The clone of PROOF-69 updated `origin/main` 1 minute ago; `--next` starts no `git fetch` and gives `RULE-9`
- PROOF-71 (RULE-36): In a clone whose remote is a folder that is gone, `--next` prints `login: the next rule is RULE-9 and the next proof is PROOF-9.` alone, nothing else on either output, and exits 0
- PROOF-72 (RULE-36): In a clone whose remote takes the connection and never answers, `--next` prints `login: the next rule is RULE-9 and the next proof is PROOF-9.` alone within 25 seconds and exits 0
- PROOF-73 (RULE-37): `--next --rules 2` in one worktree of a clone gives `RULE-9` and `RULE-10`; in a second worktree the branch's `RULE-9: B` clashes with `main`'s `RULE-9: A`, and `--against main --yes` makes it `RULE-11: B`
- PROOF-74 (RULE-37): After a run with `--against main --yes` moves the branch's `RULE-9: B` to `RULE-10` in one worktree, not committed, `--next` in a second worktree gives `RULE-11`
- PROOF-75 (RULE-37): After the same run with `--dry-run`, `--next` in a second worktree gives `RULE-10`
- PROOF-76 (RULE-23): In a clone whose remote was never fetched, and in one that fetched only the branch `trunk` with no default branch recorded, `renumber.py --all --against --yes` prints nothing, exits 0, and every file reads as before
- PROOF-77 (RULE-39): The branch's `RULE-9: B` and `main`'s `RULE-9: A` each have the line `PROOF-9 (RULE-9): Same` and a marked test of their own; `--all --against main --yes`, a commit, a merge of `main` and the same run again leave `RULE-9: A` with `PROOF-9` and `main`'s test, `RULE-10: B` with `PROOF-10` and the branch's test, and `purlin:status --links` names no problem
- PROOF-78 (RULE-39): The branch's `RULE-9: B` clashes with `main`'s, and a proof of the spec names `RULE-5`, which no line of either side holds; `--all --against main --yes` makes the branch's line `RULE-10: B`, leaves that proof as it was and exits 0
- PROOF-79 (RULE-39): Both sides of PROOF-77 are merged and committed before any run, so the spec holds `RULE-9` twice and `PROOF-9 (RULE-9): Same` once; `--all --against main --yes` leaves `PROOF-9` with `RULE-9: A` and `main`'s test, and adds `PROOF-10 (RULE-10): Same` below it, which the branch's test names
- PROOF-80 (RULE-39): Before the merge of PROOF-77, the plan reads `login: PROOF-9 at line 24 becomes PROOF-10 and names RULE-10: "Same". main holds the same line, which keeps PROOF-9.`
- PROOF-81 (RULE-36): The settings hold `"base": "upstream/main"`, `upstream` has gained `RULE-9` since the last fetch and `origin` has not; `--next` gives `RULE-10`
- PROOF-82 (RULE-36): In a clone whose remote takes the connection and never answers, a `--next` right after one that waited gives its line in under 5 seconds and starts no `git fetch`
- PROOF-83 (RULE-36): In a clone whose last update is 6 minutes old and whose remote has nothing new, `--next` starts one `git fetch`, and a second `--next` starts none
- PROOF-84 (RULE-40): `--next` run twice in one worktree, with nothing written between, prints `login: the next rule is RULE-9 and the next proof is PROOF-9.` both times
- PROOF-85 (RULE-40): After `--next --rules 500` in one worktree, `--next` there gives `RULE-9`, and `--next` in a second worktree gives `RULE-10`
- PROOF-86 (RULE-40): A worktree that claims `RULE-9` and `RULE-10` writes `RULE-9` into its spec; `--next` there gives `RULE-10`
- PROOF-87 (RULE-40): One worktree claims `RULE-9` and a second `RULE-10`; `--next --rules 3 --proofs 0` in the first prints `login: the next rules are RULE-9, RULE-11 to RULE-12.`
- PROOF-88 (RULE-41): The settings hold `"base": "origin/integration"`, which holds `PROOF-4: A`, and `origin/main` holds no `PROOF-4`; `login` writes `B` on line 13 above `A` on line 14, and the dry run without `--against` reads `login: PROOF-4 at line 13 becomes PROOF-5: "B".`
- PROOF-89 (RULE-32): 18 lines of a committed guide cite `login RULE-9`, which moves, and a branch cut from this one adds 5 test comments naming it; the plan names the 18 lines of the guide, then 2 of the comments, and then prints `3 more lines name a number that moves and are not changed. Search the project for each number above.`
- PROOF-90 (RULE-8): `main` holds `RULE-9: A` with a test comment naming it, and the branch `RULE-9: B`; of three branches cut from `main`, one adds nothing, one a file with no comment and one a comment naming `login RULE-9`; the plan against `main` names no branch
- PROOF-91 (RULE-8): A third branch holds `RULE-9: C` of its own and a comment naming `login RULE-9`; the plan that moves this branch's `RULE-9: B` names no branch
- PROOF-92 (RULE-8): A branch cut from this one after its `RULE-9: B` adds a comment naming `login RULE-9`; the plan against `main` reads `stacked names login RULE-9 at tests/test_more.py:1, which this checkout does not change. If it means the line that moves, move it to RULE-10 on that branch.` and names no other branch
- PROOF-93 (RULE-8): A branch was cut from this one while its `RULE-9` read `First` and adds a comment naming it, and this branch then rewords the rule to `B`; the plan against `main` names that comment
- PROOF-94 (RULE-42): In a clone where the branch's `RULE-9: B` clashes with `main`'s, the plan is read, 30 branches are cut from `main` with a commit each, and the plan is read again: it prints the same lines and starts the same git programs
