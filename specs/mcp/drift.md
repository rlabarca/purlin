# Feature: drift

> Description: What changed since your last pull, in one view. Drift reads git's
>   own log of HEAD for the last action that brought changes in, and reports
>   what changed between where HEAD stood before it and HEAD: rules added,
>   changed and removed, each test comment whose proof's wording changed after
>   its test was last changed, and each anchor behind its source, checked
>   without pulling. In a repository of several projects it reads the
>   project's own specs. It reads only this checkout, changes nothing and
>   judges nothing.
> Scope: scripts/mcp/purlin/drift.py, scripts/mcp/purlin/wording.py, scripts/run/purlin_drift.py
> Stack: python/stdlib, json, re, subprocess (list-only)
> Highest-Rule: 53
> Highest-Proof: 107

## Rules

- RULE-1: A `since` argument is accepted only as a commit count of digits or a `YYYY-MM-DD` date; any other value is refused with the error `rejected since` and a reason naming both accepted forms, and no subprocess starts
- RULE-2: With no `since`, the range runs from where HEAD stood before the newest entry of git's log of HEAD whose action is a pull, a merge, a merge committed after its conflicts were resolved, a finished rebase, a checkout or a reset, to HEAD; a pull or a rebase that git logged as several steps is measured from where HEAD stood before its first step, and a checkout that leaves HEAD at the commit it stood at starts no range
- RULE-6: The view compares, for each spec file the range changed, the spec's rule ids and texts at the start of the range with those at HEAD, matching a spec by its name wherever its file lies, and prints `<n> rules added: `, `<n> rules changed: ` and `<n> rules removed: ` lines naming each feature and its rule ids, or, when there is none, `No rule was added, changed or removed` followed by the range, as in `No rule was added, changed or removed since your last pull.`
- RULE-10: The view names every remote anchor that is not current, by its own spec name and with the command that fixes it: one whose source has moved past its pin is `behind` with the source's 7-character sha, one naming a source and no pin is `unpinned`, one whose source cannot be read is `error` with the reason, and one still at its pin is not named at all
- RULE-11: A `> Source:` value is refused before any process starts when it begins with `-`, names an `ext::` or an `fd::` transport, or carries a NUL byte or a newline, and the refusal names which of those it was
- RULE-20: The view reports an anchor whose `> Source:` names no repository, words or a file on disk, as `error` with the line that names `purlin:spec`, and no process is handed the source
- RULE-33: The view names each test comment whose proof's wording changed after its test was last changed, where the range changed that proof or that test's file, by the words that changed
- RULE-41: Drift changes nothing: it writes no file, leaves HEAD and the working tree as they were, fetches nothing from the remote, and checks an anchor's source without pulling it, so the anchor's file, its pin and this checkout's git objects stay as they were
- RULE-47: In a project that has another project above or below it in its checkout, drift reads only the specs of its own folder, and the range counts only the commits that changed a file of its own folder, the folders of the projects below it left out, so a commit that changed only another project's files is neither counted nor read for a rule

## Proof

- PROOF-1 (RULE-1): Drift is asked for the changes since `--output=/tmp/x`; the answer is the error `rejected since` with the reason `since must be a number of commits (digits only) or a YYYY-MM-DD date; refusing to pass "--output=/tmp/x" to git`, and no process was started
- PROOF-3 (RULE-2): A checkout pulls 2 new commits from a second repository, then commits once more on its own; the range runs from the commit it stood at before the pull to HEAD, 3 commits, and names the action `pull`
- PROOF-29 (RULE-2): A branch of 2 commits and `main` change the same line of one file, the merge stops on the conflict, and the file is resolved and the merge committed by hand; the range runs from `main` as it stood before the merge to HEAD, 3 commits, and names the action `merge`
- PROOF-86 (RULE-2): A pull brings in 2 commits, then `git checkout -b topic` makes a branch at HEAD; the range still runs from where HEAD stood before the pull, 2 commits, and names the action `pull`
- PROOF-12 (RULE-6): One pull brings in spec changes that add `RULE-3` to `login`, reword `RULE-1` of `login` and remove `RULE-2` of `cart`; after its first line the view reads exactly `1 rule added: login RULE-3.`, `1 rule changed: login RULE-1.` and `1 rule removed: cart RULE-2.`
- PROOF-38 (RULE-6): A pull brings in one change, a spec moved to another folder with its rules unchanged; after its first line the view reads exactly `No rule was added, changed or removed since your last pull.`
- PROOF-17 (RULE-10): An anchor is pinned to its source's first commit, and the source gains a second; the view holds one row for it, reading `behind` with the first 7 characters of the new commit's sha, and the line `external_anchor: anchor pin behind. The pin <first sha7> is behind its source, now <new sha7>. Run purlin:anchor sync external_anchor.`
- PROOF-19 (RULE-10): The anchor `policy` names the source `https://github.com/acme/p.git` and no pin; its row reads `unpinned` with no sha, the view reads `policy: anchor with no pin. It names a source and no pin. Run purlin:anchor sync policy.`, and no process is handed that source
- PROOF-40 (RULE-10): The anchor `policy` is pinned to a source path where no repository exists; its row reads `error` with no sha and, as its reason, git's own message for that path, which names the path and says more than the path, and the view reads `policy: anchor source not read. Reading it gave "<the reason's first sentence, cut at 80 characters>...". Check its > Source: line, then run purlin:anchor sync policy.`
- PROOF-20 (RULE-11): The anchor `policy` is pinned to the source `--upload-pack=/bin/echo`; its row reads `error` with the reason `begins with "-"`, the view reads `policy: anchor source refused. Its > Source: line begins with "-". Run purlin:spec policy.`, and no process is handed that source
- PROOF-42 (RULE-11): An anchor pinned to the source `ext::sh -c id` reads `error` with the reason `names an ext:: transport`, and no process is handed that source
- PROOF-44 (RULE-11): An anchor pinned to a source carrying a NUL byte, `/srv/anchors<NUL>.git`, reads `error` with the reason `contains a NUL byte`, and no process is handed that source
- PROOF-56 (RULE-20): The anchor `refunds` is pinned to the source `policy.txt`, a text file in the project; its row reads `error`, its line reads `refunds: anchor source not a spec. policy.txt is not a spec in Purlin's format kept in a git repository. Run purlin:spec refunds to take out its > Source: and > Pinned: lines.`, and no process is handed `policy.txt`
- PROOF-75 (RULE-33): A test marked `login PROOF-4` is committed while `PROOF-4` reads `A`, and a pull rewords it `B`; the view holds `login PROOF-4 (RULE-1): test comment to correct. It was reworded after tests/test_login.py:1 last changed (<sha7>). Run purlin:build login.`
- PROOF-76 (RULE-33): A test marked `login PROOF-4` is committed while `PROOF-4` reads `A`, and a pull rewords it `B` and puts `A` under `PROOF-6`; the comment's line ends `last changed (<sha7>). Move the comment to PROOF-6, which holds the old wording.`
- PROOF-66 (RULE-41): In a checkout that has just pulled a change to a spec and a source file, drift is asked for its report twice; HEAD, `git status --porcelain` and the bytes of every file outside `.git` read the same after as before
- PROOF-74 (RULE-41): Another clone pushes a commit to the bare repository this checkout was cloned from; after drift runs here, `origin/main` names the commit it named before
- PROOF-88 (RULE-41): An anchor is pinned to its source's first commit and the source gains a second; after the view names it `behind`, the anchor's file reads byte for byte as before, and this checkout holds no object of the source's second commit
- PROOF-93 (RULE-47): In the repository of four projects, one merged branch rewords `alpha` `RULE-1` in `components/a`, then `beta` `RULE-1` in `components/b`, then `gamma` `RULE-1` in `components/b/sub`; the drift of `components/a` reads `Since your last merge, <when> (<from>..<to>, 1 commit).` and then exactly `1 rule changed: alpha RULE-1.`, and no line names `beta` or `gamma`
- PROOF-94 (RULE-47): After that merge, the drift of `components/b` counts 1 commit and names `1 rule changed: beta RULE-1.`, and no rule line names `gamma`
- PROOF-95 (RULE-47): In the repository of four projects, `purlin_drift.py --since 1` at the root, after a commit rewording `integration` `RULE-1` and then a commit rewording `alpha` `RULE-2`, reads `The last commit (` and names `1 rule changed: integration RULE-1.`
