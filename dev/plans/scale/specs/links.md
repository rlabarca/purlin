# Feature: links

> Description: `purlin:status --links`, a static check of the links between specs and tests,
>   fast enough for a push hook or a pull request check. It takes no fingerprint, reads no
>   evidence and walks no history, and it reuses the checks the status already makes. With
>   `--against <ref>` it also names each rule or proof number this branch added that the ref
>   holds with other text or has retired, which is the collision a later merge would hit.
>   Purlin installs no hook: a project adds the command to its own hook or check.
> Scope: scripts/mcp/purlin/links.py, scripts/run/purlin_status.py
> Stack: python/stdlib, git (ls-files, show, merge-base)
> Highest-Rule: 19
> Highest-Proof: 31

## Rules

- RULE-1: `--links` prints one line per problem in the warning shape and then `Links: <n> problems in <s> specs and <m> markers.`, or `Links: no problems in <s> specs and <m> markers.`, and exits 1 when there is any problem and 0 otherwise
- RULE-2: A proof no marked test names is not a problem: `--links` prints one line counting them, `<k> proofs have no test yet. Run purlin:status to see them.`, `1 proof has no test yet.` for one, and it changes no exit
- RULE-3: A marker naming a spec or a proof the project does not have is `<file>:<line>: test comment to correct. It names <spec> PROOF-N, which does not exist. Run purlin:build <spec>.`
- RULE-4: A marker in this project naming a spec that belongs to another project is `<file>:<line>: test comment to correct. <spec> belongs to <project>. Move the test there, or name a spec of this project.`
- RULE-5: A rule or proof number written twice, lines left from a merge conflict and an unnumbered rule or proof line are each named as the status names them, with `Run purlin:spec <spec>.`
- RULE-6: A scope entry reaching into another project is named as the status names it
- RULE-7: `--links` reads no evidence, takes no fingerprint and starts no `git blame`, `git log` or network call
- RULE-8: `--links` writes nothing: no file under `.purlin/` changes and no dashboard is built
- RULE-9: `--links` with `--all-projects` checks each project and ends on one line per project and `Links: <n> problems in <p> projects.`
- RULE-10: `--links` checks the working tree, untracked spec and test files included
- RULE-11: `--links` on the large fixture takes less than a tenth of the time of a status with no cache
- RULE-12: `--links --against <ref>` names each rule or proof number added on this branch since the merge base with `<ref>` that `<ref>` holds with other text: `<spec> RULE-N: number taken on <ref>. Run purlin:spec --renumber --against <ref>.`
- RULE-13: A number added on this branch that `<ref>` once held and removed, so that `<ref>`'s `> Highest-` line is at or above it, is named `<spec> RULE-N: number retired on <ref>. Run purlin:spec --renumber --against <ref>.`
- RULE-14: A number both sides added with the same text is no collision and is not named
- RULE-15: `--against` with a ref this clone does not have prints `<ref>: not found. Run git fetch.`, and with no merge base prints `<ref>: no merge base in this clone. Fetch more history: git fetch --deepen 200.`; each exits 1
- RULE-16: `--against` prints `<ref> was fetched <age> ago.` first when the ref's last fetch is more than 1 day old
- RULE-17: A spec added on this branch and also on `<ref>` under the same name is compared number by number as RULE-12 says
- RULE-18: With `--against <ref>`, a problem the merge base with `<ref>` already held is not printed and changes no exit; the run prints `<k> problems were already on <ref>. Run purlin:status --links to see them.` before the summary line, whose count is of this branch's problems alone
- RULE-19: A problem counts as already held when the merge base's specs and test files give the same line, the path and the spec named and the ids the same, wherever its line number now is

## Proof

- PROOF-1 (RULE-1): The sample lab with no problem prints `Links: no problems in 6 specs and 41 markers.` and exits 0
- PROOF-2 (RULE-1): The sample lab with one marker naming `PROOF-99` and one spec writing `RULE-4` twice prints two lines, then `Links: 2 problems in 6 specs and 41 markers.`, and exits 1
- PROOF-3 (RULE-2): With `login` PROOF-3's marker removed and nothing else wrong, `--links` prints `1 proof has no test yet. Run purlin:status to see them.` and `Links: no problems in 6 specs and 40 markers.`, and exits 0
- PROOF-4 (RULE-3): A marker at `tests/test_login.py:12` naming `login PROOF-99` reads `tests/test_login.py:12: test comment to correct. It names login PROOF-99, which does not exist. Run purlin:build login.`
- PROOF-5 (RULE-3): A marker naming the spec `logn` reads the same shape, naming `logn`
- PROOF-6 (RULE-4): In a root with a child `billing`, a root test marked `invoice PROOF-1`, a spec of `billing`, reads `tests/test_x.py:3: test comment to correct. invoice belongs to billing. Move the test there, or name a spec of this project.`
- PROOF-7 (RULE-5): A spec writing `RULE-4` twice and a spec holding `<<<<<<<` are each named with `Run purlin:spec <spec>.`, the same reason the status gives
- PROOF-8 (RULE-6): A scope entry `billing/src/**` at the root is named `scope reaches into another project`, as the status names it
- PROOF-9 (RULE-7): Run under a `PATH` whose `git` logs each subcommand, `--links` logs no `blame`, `log`, `fetch`, `ls-remote` or `hash-object`
- PROOF-10 (RULE-7): With `.purlin/evidence/` holding a file that is not valid JSON, `--links` prints no evidence warning
- PROOF-11 (RULE-8): After `--links`, `git status --porcelain --ignored` lists the same files as before
- PROOF-12 (RULE-9): At Purlin's own root, `--links --all-projects` prints a line for `dashboard` and one for the root, then `Links: 0 problems in 2 projects.`
- PROOF-13 (RULE-10): A new untracked spec with a proof no test names is reported
- PROOF-14 (RULE-11): Timed on the large fixture from `dev/large_project.py`, `--links` takes under a tenth of an uncached status @slow
- PROOF-15 (RULE-12): `main` adds `login RULE-9: A` after the branch point and the branch adds `login RULE-9: B`; on the branch, `--links --against main` prints `login RULE-9: number taken on main. Run purlin:spec --renumber --against main.`
- PROOF-16 (RULE-12): The same with `PROOF-14` prints the line for `login PROOF-14`
- PROOF-17 (RULE-12): The branch adds `login RULE-9` and `main` adds nothing; `--links --against main` names nothing
- PROOF-18 (RULE-13): `main` adds `login RULE-9`, then deletes it, leaving `> Highest-Rule: 9`; the branch adds `login RULE-9: B`, and the line reads `login RULE-9: number retired on main. ...`
- PROOF-19 (RULE-14): Both sides add `login RULE-9` with the same text; nothing is named
- PROOF-20 (RULE-15): `--against origin/nope` prints `origin/nope: not found. Run git fetch.` and exits 1
- PROOF-21 (RULE-15): In a clone made with `--depth 1` of a branch whose merge base is older, `--against origin/main` prints the `no merge base` line and exits 1
- PROOF-22 (RULE-16): With `FETCH_HEAD` and the ref's reflog dated 3 days ago, the first line reads `origin/main was fetched 3 days ago.`
- PROOF-23 (RULE-17): Both branches add `specs/app/export.md`, each with `RULE-1: A` and `RULE-1: B`; `--against main` prints `export RULE-1: number taken on main. ...`
- PROOF-24 (RULE-1): A project set up with Purlin 0.9.5 and not upgraded prints the upgrade line `run_script` RULE-103 prints, and exits 1
- PROOF-25 (RULE-1): On Windows, a marker in `tests\test_login.py` naming `PROOF-99` is printed with the path `tests/test_login.py` @env(windows)
- PROOF-26 (RULE-5): A spec with one number written twice reported by `--links` and by `purlin:status` names the same spec and the same number
- PROOF-27 (RULE-5): Every problem `--links` reports on the large fixture is one the full status reports, and the reverse holds for these kinds @slow
- PROOF-28 (RULE-18): `main` holds a marker naming `login PROOF-99`; the branch adds a marker naming `login PROOF-98`; `--links --against main` prints the line for `PROOF-98` alone, `1 problem was already on main. Run purlin:status --links to see it.` and `Links: 1 problem in 6 specs and 42 markers.`, and exits 1
- PROOF-29 (RULE-18): The branch adds nothing wrong to a checkout whose `main` holds 3 problems; `--links --against main` exits 0
- PROOF-30 (RULE-19): The branch adds 10 lines above the old bad marker in its test file; the problem still counts as already on `main`
- PROOF-31 (RULE-18): The branch fixes one of `main`'s 3 problems; the count line reads `2 problems were already on main.`
