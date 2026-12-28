# Feature: links

> Description: `purlin:status --links`, a static check of the links between specs and tests,
>   fit for a push hook or a pull request check. It takes no fingerprint, reads no evidence and
>   walks no history, and it reuses the checks the status already makes, in the status's own
>   words. With `--against <ref>` it also names each rule or proof number this branch added that
>   the ref holds with other text or has retired, which is the collision a later merge would
>   hit; a bare `--against` takes the branch the project's work joins. Purlin installs no hook: a project adds the command to its own hook or check.
> Scope: scripts/mcp/purlin/links.py, scripts/run/purlin_status.py, scripts/mcp/purlin/markers.py, scripts/mcp/purlin/collisions.py
> Stack: python/stdlib, git (ls-files, show, merge-base)
> Highest-Rule: 24
> Highest-Proof: 47

## Rules

- RULE-1: `--links` prints one line per problem in the warning shape and then `Links: <n> problems in <s> specs and <m> markers.`, or `Links: no problems in <s> specs and <m> markers.`, each count in the singular where it is 1, and exits 1 when there is any problem and 0 otherwise
- RULE-2: A proof no marked test names is not a problem: `--links` prints one line counting them, `<k> proofs have no test yet. Run purlin:status to see them.`, or `1 proof has no test yet. Run purlin:status to see it.`, and it changes no exit
- RULE-3: A marker naming a spec, a rule or a proof the project does not have, or naming a rule that has proofs, is named in the line a test run prints for it
- RULE-4: A marker naming a spec of a project below this one reads `<spec> <id>: test comment to correct. <spec> is a spec of the project at <path>; its tests belong there. Run purlin:build.`, from `--links` and from a test run
- RULE-5: A rule or proof number written twice, lines left from a merge conflict and an unnumbered rule or proof line are each named in the line the status prints for it
- RULE-6: A scope entry reaching into another project is named in the line the status prints for it
- RULE-7: `--links` reads no evidence, takes no fingerprint and starts no `git blame`, `git log`, `git hash-object` or network call
- RULE-8: `--links` writes nothing, with `--against` too: no file of the working tree or of the git folder changes, no worktree is added or pruned, and no dashboard is built
- RULE-9: `--links` with `--all-projects` checks each project and ends on one line per project and `Links: <n> problems in <p> projects.`, or `Links: no problems in <p> projects.`
- RULE-10: `--links` checks the working tree, untracked spec and test files included
- RULE-11: `--links --against <ref>` names each rule or proof number added on this branch since the merge base with `<ref>` that `<ref>` holds with other text: `<spec> RULE-N: number taken on <ref>. Run purlin:spec <spec>.`
- RULE-12: A number added on this branch that `<ref>` once held and removed is named `<spec> RULE-N: number retired on <ref>. Run purlin:spec <spec>.`; a number `<ref>`'s `> Highest-` line passed over and `<ref>` never held is not named
- RULE-13: A number both sides added with the same text is no collision and is not named
- RULE-14: `--against` with a ref this clone does not have prints `<ref>: not found. Run git fetch.`, and with no merge base prints `<ref>: no merge base in this clone. Fetch more history: git fetch --deepen 200.`; each exits 1
- RULE-15: `--against` prints `<ref> was fetched <age> ago.` first when the ref's last fetch is more than 1 day old
- RULE-16: A spec added on this branch and also on `<ref>` under the same name is compared number by number as RULE-11 says
- RULE-17: With `--against <ref>`, a problem the merge base with `<ref>` already held is not printed and changes no exit; the run prints `<k> problems were already on <ref>. Run purlin:status --links to see them.` before the summary line, whose count is of this branch's problems alone
- RULE-18: A problem counts as already held when the merge base's specs and test files give the same line, the path and the spec named and the ids the same, wherever its line number now is
- RULE-19: A bare `--against`, with no ref after it, compares with the branch the project's work joins, the `base` setting or else the default branch, from `--links` and from the plain status alike
- RULE-20: Where this checkout knows no branch the project's work joins, as with no remote, nothing fetched, or a default branch git did not record and not named `main` or `master`, a bare `--against` prints `--against: no branch to compare with, so nothing was compared. To name one, set base in .purlin/config.json.` first, then what the same command prints without `--against`, and exits as that does
- RULE-22: `--links --against` with `--all-projects` checks each project against one merge base, that of the project it runs in, read once: it names each problem and each number this branch added in any of them, counts what the merge base held in all of them on one line, `<k> problems were already on <ref>. Run purlin:status --links --all-projects to see them.`, and ends as RULE-9 says
- RULE-23: Run by a git hook, `--links --against` leaves the commit being made as it was staged, in the main checkout and in a linked worktree, and reads each project of a linked worktree as it does outside the hook
- RULE-24: `--links --against` reads the merge base only where this checkout has a problem to compare; where the merge base cannot be read, it prints `<ref>: merge base not read. The problems named here may be older than this branch. Run git fsck to see what is missing.` first, names every problem and exits 1

## Proof

- PROOF-1 (RULE-1): The `login` project, one spec and two markers, prints `Links: no problems in 1 spec and 2 markers.` and exits 0
- PROOF-2 (RULE-1): The `login` project with one more marker naming `login PROOF-99` and its spec writing `RULE-2` twice prints two lines, then `Links: 2 problems in 1 spec and 3 markers.`, and exits 1
- PROOF-3 (RULE-2): With the marker of `login` PROOF-2 removed and nothing else wrong, `--links` prints `1 proof has no test yet. Run purlin:status to see it.` and `Links: no problems in 1 spec and 1 marker.`, and exits 0
- PROOF-4 (RULE-3): A marker at `tests/test_login.py:9` naming `login PROOF-99` reads `login PROOF-99: test comment to correct. tests/test_login.py:9 names it, and no spec has it. Run purlin:build.`
- PROOF-5 (RULE-3): A marker naming the spec `logn` reads the same line, naming `logn PROOF-1`, and a marker naming `login RULE-1`, which has a proof, reads the line a test run prints for it
- PROOF-6 (RULE-4): In a root with a child `billing`, a root test at `tests/test_x.py:3` marked `invoice PROOF-1`, a spec of `billing`, reads `invoice PROOF-1: test comment to correct. invoice is a spec of the project at billing; its tests belong there. Run purlin:build.` from `--links` and from `purlin:test`
- PROOF-7 (RULE-5): A spec writing `RULE-4` twice and a spec holding `<<<<<<<` are each named in the line the status prints for it
- PROOF-8 (RULE-6): A scope entry `billing/src/**` at the root is named in the line the status prints for it
- PROOF-9 (RULE-7): Run under a `PATH` whose `git` logs each subcommand, `--links` logs no `blame`, `log`, `fetch`, `ls-remote` or `hash-object`
- PROOF-10 (RULE-7): With `.purlin/evidence/` holding a file that is not valid JSON, `--links` prints no evidence warning
- PROOF-11 (RULE-8): After `--links`, `git status --porcelain --ignored` lists the same files as before
- PROOF-12 (RULE-9): At Purlin's own root, `--links --all-projects` prints a line for the root and one for `dashboard`, then `Links: no problems in 2 projects.`
- PROOF-13 (RULE-10): A new untracked spec with a proof no test names is counted in the line of proofs with no test
- PROOF-14 (RULE-11): `main` adds `login RULE-9: A` after the branch point and the branch adds `login RULE-9: B`; on the branch, `--links --against main` prints `login RULE-9: number taken on main. Run purlin:spec login.`
- PROOF-15 (RULE-11): The same with `PROOF-14` prints the line for `login PROOF-14`
- PROOF-16 (RULE-11): The branch adds `login RULE-9` and `main` adds nothing; `--links --against main` names nothing
- PROOF-17 (RULE-12): `main` adds `login RULE-9`, then deletes it, leaving `> Highest-Rule: 9`; the branch adds `login RULE-9: B`, and the line reads `login RULE-9: number retired on main. Run purlin:spec login.`
- PROOF-18 (RULE-13): Both sides add `login RULE-9` with the same text; nothing is named
- PROOF-19 (RULE-14): `--against origin/nope` prints `origin/nope: not found. Run git fetch.` and exits 1
- PROOF-20 (RULE-14): In a clone made with `--depth 1` of a branch whose merge base is older, `--against origin/main` prints `origin/main: no merge base in this clone. Fetch more history: git fetch --deepen 200.` and exits 1
- PROOF-21 (RULE-15): With `FETCH_HEAD` and the ref's reflog dated 3 days ago, the first line reads `origin/main was fetched 3 days ago.`
- PROOF-22 (RULE-16): Both branches add `specs/app/export.md`, one with `RULE-1: A` and the other with `RULE-1: B`; `--against main` prints `export RULE-1: number taken on main. Run purlin:spec export.`
- PROOF-23 (RULE-1): A project whose `.purlin/config.json` carries no `tests` key, as Purlin 0.9.5 wrote it, prints `This project was set up by an older Purlin and not upgraded, so nothing was checked. Run purlin:init --update.` and exits 1
- PROOF-24 (RULE-1): On Windows, a marker in `tests\test_login.py` naming `login PROOF-99` is printed with the path `tests/test_login.py:9` @env(windows)
- PROOF-25 (RULE-5): A spec writing one number twice is named by `--links` and by `purlin:status` in the same line
- PROOF-26 (RULE-5): On the large fixture from `dev/large_project.py` with one number written twice, one marker naming nothing and one scope entry reaching into a child, `--links` names exactly the problems of these kinds the status and a test run name @slow
- PROOF-27 (RULE-17): `main` holds a marker naming `login PROOF-99`; the branch adds a marker naming `login PROOF-98`; `--links --against main` prints the line for `PROOF-98` alone, `1 problem was already on main. Run purlin:status --links to see it.` and `Links: 1 problem in 1 spec and 4 markers.`, and exits 1
- PROOF-28 (RULE-17): The branch adds nothing wrong to a checkout whose `main` holds 3 problems; `--links --against main` exits 0
- PROOF-29 (RULE-18): The branch adds 10 lines above the old bad marker in its test file; the problem still counts as already on `main`
- PROOF-30 (RULE-17): The branch fixes one of `main`'s 3 problems; the count line reads `2 problems were already on main. Run purlin:status --links to see them.`
- PROOF-31 (RULE-19): In a clone of the `login` project, `origin/main` adds `RULE-9: A` and the branch adds `RULE-9: B`; `--links --against` with no ref prints `login RULE-9: number taken on origin/main. Run purlin:spec login.` and exits 1
- PROOF-32 (RULE-19): With `"base": "origin/integration"` in the settings, `origin/integration` adding `RULE-9: A` and `origin/main` nothing, `--links --against` and the plain status with `--against` each print `login RULE-9: number taken on origin/integration. Run purlin:spec login.`
- PROOF-33 (RULE-14): With `"base": "origin/nope"` in the settings, a bare `--against` prints only `origin/nope: not found. Run git fetch.` and exits 1, with `--links` and without
- PROOF-34 (RULE-20): The `login` project with no remote, holding a marker that names `login PROOF-99`: `--links --against` and `--links --all-projects --against` each print the line of RULE-20, then what they print without `--against`, that marker's line included, and exit 1; `--against` alone prints it, then the plain status, and exits 0
- PROOF-35 (RULE-20): The `login` project, nothing wrong in it, with a remote `origin` never fetched: `--links --against` prints the line of RULE-20, then `Links: no problems in 1 spec and 2 markers.`, and exits 0
- PROOF-36 (RULE-22): `main` holds one bad marker in the root and one in its child `billing`, and the branch adds one naming `invoice PROOF-98` in `billing`; `--links --all-projects --against main` prints that line, `2 problems were already on main. Run purlin:status --links --all-projects to see them.`, one line for the root, `billing: 1 problem in 1 spec and 4 markers.` and `Links: 1 problem in 2 projects.`, and exits 1
- PROOF-37 (RULE-22): `main` and the branch each add `invoice RULE-9` with other text in `billing`; from the root, `--links --all-projects --against main` prints `invoice RULE-9: number taken on main. Run purlin:spec invoice.` and exits 1
- PROOF-38 (RULE-22): Run under a `PATH` whose `git` logs each subcommand, `--links --all-projects --against main` over the root and `billing` whose child holds a bad marker, logs one `merge-base`, one `read-tree`, and no `worktree`, `blame`, `log`, `fetch`, `ls-remote` or `hash-object`
- PROOF-39 (RULE-22): The branch adds the project `shop`, which `main` does not have, holding a marker that names no proof; `--links --all-projects --against main` prints the line for that marker and exits 1
- PROOF-40 (RULE-23): The branch adds `code.py`, and `pre-commit` runs `--links --against main` over a marker that names no proof on `main`; `git commit -a` of an edit to `src/login.py` changes `src/login.py` alone, and `code.py` is still tracked
- PROOF-41 (RULE-23): In a linked worktree with that hook, a new staged file `new.py` is committed; the commit adds `new.py` and changes nothing else
- PROOF-42 (RULE-23): In a linked worktree, where `main` and the branch each took `invoice RULE-9` in the child `billing`, the commit whose `pre-commit` runs `--links --all-projects --against main` is stopped with `invoice RULE-9: number taken on main. Run purlin:spec invoice.`
- PROOF-43 (RULE-8): With a problem already on `main`, a file touched since the last commit and a second worktree whose folder is away, `--links --against main` leaves every file under the working tree and under `.git` byte for byte as it was, and that worktree works again once its folder is back
- PROOF-44 (RULE-24): Over a branch with no problem, a `git` that logs each subcommand logs no `read-tree` and no `cat-file` for `--links --against main`
- PROOF-45 (RULE-24): With the merge base's copy of the marked test file missing from the clone, `--links --against main` over 1 old bad marker prints the merge base not read line of RULE-24 first, then the marker's line and `Links: 1 problem in 1 spec and 3 markers.`, and exits 1
- PROOF-46 (RULE-12): `main` adds `login RULE-10` with `> Highest-Rule: 10` and never a `RULE-9`, and the branch adds `login RULE-9: B`; `--links --against main` names no number and exits 0
- PROOF-47 (RULE-12): `main` held `login RULE-9` and removed it, leaving `> Highest-Rule: 9`, before the branch began; `main` then changes the spec again and the branch adds `login RULE-9: B`; the line reads `login RULE-9: number retired on main. Run purlin:spec login.`
