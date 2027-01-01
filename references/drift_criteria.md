> Criteria-Version: 16

# Drift criteria

What the `drift` tool measures, what its one view reports and from which git facts, and which
setting belongs to which command. The tool reports facts and judges nothing; the `purlin:drift`
skill prints the lines and names the next step.

## Where the range starts

Drift is for a person who has just brought someone else's changes into their checkout. The range
runs from where HEAD stood before the last git action that brought changes in, to HEAD.

The tool reads git's own log of HEAD, `git reflog show HEAD`, and takes the newest entry whose
action is one of these:

| Action | The entry git writes | Where the range starts |
|--------|----------------------|------------------------|
| pull | `pull: ...` | Where HEAD stood before the pull |
| merge | `merge <branch>: ...` | Where HEAD stood before the merge |
| merge with conflicts | `commit (merge): ...`, the commit that finishes a merge once its conflicts are resolved | Where HEAD stood before that commit |
| rebase | `rebase (finish): ...` | Where HEAD stood before the rebase's first step, `rebase (start)` |
| checkout | `checkout: moving from <a> to <b>`, where HEAD moved to another commit | The commit HEAD left |
| reset | `reset: moving to <ref>` | Where HEAD stood before the reset |
| clone | `clone: from <url>` | No commit before it: the last 20 commits |

A pull that rebases is logged as several steps, `pull --rebase (start)` to `pull --rebase
(finish)`, and is measured from before its first step, like a rebase. A checkout that leaves
HEAD at the commit it stood at, as `git checkout -b topic` does, brought nothing in: drift passes
over it to the entry before. With no such entry at all, the range is the last 20 commits. With
fewer than 20 commits, it is every commit.

`--since <N>` measures the last N commits and `--since <YYYY-MM-DD>` every commit made on or after
that date. Either overrides the log. Any other value is refused before git runs.

The view's first line names the range in words a person recognises:

```
Since your last pull, 14 hours ago (a1b2c3d..4f5e6a7, 9 commits).
```

**In a repository of several projects** (`references/projects.md`), the range is the same, and
drift reads only the project's own folder: its own `specs/`, and only the commits that changed a
file of its folder count, the folders of the projects below it left out. A commit that changed
only another project's files adds nothing. A project alone in its checkout reads every commit.

## The view

The report carries exactly two keys, `since` and `view`.

- `since` is the range: `action`, `commits`, `from`, `line`, `to` and `when`. `line` is the
  sentence that names the range.
- `view` carries exactly twelve keys. `lines` holds every sentence to print: first the one naming
  the range, then the rest in the order of the table below. The other eleven are the keys of the table, each
  holding the facts its lines were built from. A project with a project above it adds
  `anchors_inherited`, and one with a project below it adds `projects_changed`.

Lines the status already prints, such as the work left to do or the spec files not committed,
are not repeated here.

| Key | Line |
|-----|------|
| `merge_in_progress` | `MERGE_HEAD: merge in progress. The range above stops before it. Commit the merge, then run purlin:drift.` |
| `rules_added` | `3 rules added: login RULE-7, RULE-8; export RULE-2.` |
| `rules_changed` | `2 rules changed: login RULE-3, billing RULE-1.` |
| `rules_removed` | `1 rule removed: cart RULE-4.` |
| none of the three | `No rule was added, changed or removed since your last pull.` |
| `proofs_added` | `2 proofs added: sample_age PROOF-5, PROOF-6; stability PROOF-3.` |
| `proofs_changed` | `sample_age PROOF-1 (RULE-1): changed. "72 hours" became "96 hours".`, or `It was reworded.` where the change is too large to show |
| `proofs_moved` | `sample_age PROOF-4 moved to PROOF-6.` |
| `anchors_inherited` | `security: inherited anchor changed. 2 rules changed in the root. Read its rules again, then run purlin:test --all.`, one per anchor of a project above this one that the range changed, `Its proofs changed in <place>.` where no rule did |
| `projects_changed` | `dashboard: 3 rules changed. Run purlin:drift --project dashboard.`, one per direct child whose own rules the range added, changed or removed |
| `numbers_twice` | One of the four lines under "Numbers written twice, and the default branch" |
| `comments_changed` | `sample_age PROOF-4 (RULE-2): test comment to correct. "<old words>" became "<new words>" after tests/test_age.py:14 last changed (a1b2c3d). Run purlin:build sample_age.` |
| `default_branch` | `origin/main: last fetch. It was 3 days ago, and drift does not fetch. Run git fetch, then purlin:drift.`, printed only after a `numbers_twice` line |
| `anchors_behind` | One of the lines under "Anchors behind" |

### A merge in progress

`merge_in_progress` is true where `git rev-parse -q --verify MERGE_HEAD` answers: a merge
stopped on conflicts and is not committed. Its line is then the view's second, right after the
one naming the range. The range reads git's log of HEAD, which holds the merge only once it is
committed.

### Rules and proofs

Every spec file the range changed is read at both ends with `git show <sha>:<path>`, and its map
of rule id to rule text at the start is compared with the one at HEAD. A spec is matched by its
name wherever its file lies, so a spec that moved folder and kept its rules changed nothing.

The proof lines follow the rule lines, and read the same two ends of each spec file. A proof
**moved** when its text at the range's start is, unchanged, under another id of the same spec at
HEAD, an id that did not hold that text at the start. An id whose text differs between the two
ends is **changed**, and one absent at the start and not a move is **added**. Texts are quoted
whole, without their tags. A proof removed is not listed. A number a spec writes twice at either
end is named as written twice, below, and never as added, changed or moved.

### Numbers written twice, and the default branch

Drift reads only this checkout: it never fetches, pulls or reaches the host. It reads every spec
of the checkout for a number written twice, compared with the spec on the default branch.

**The default branch** is the one git recorded as `refs/remotes/origin/HEAD`, else the first of
`origin/main` and `origin/master` that exists, else none. In a clone that holds none of these and
whose one remote has another name, that remote stands for `origin`. Where no remote names one, as
in a repository with no remote, it is your clone's own `main`, or its `master` where it has no
`main`, unless you are on that branch: there, there is nothing to compare with. **Its age** is now less
the time of the newest entry of that ref's own log,
`git reflog show -1 --date=unix refs/remotes/<ref>`, else less the time `FETCH_HEAD` was
written, else unknown. It reads
`under a minute`, then whole minutes, hours or days, rounded down. Unknown reads
`origin/main: last fetch. None is on record, and drift does not fetch. Run git fetch, then purlin:drift.`

**A project whose work joins another branch** names it in its settings, as
`"base": "origin/integration"`, and what this page says of the default branch then holds for that
one. A project that sets no `base` takes that of the nearest project above it that does. Where this
clone lacks the ref, a number written twice reads as with no default branch, and drift's last line
on it is `origin/integration: not found. Run git fetch.`

**A number written twice.** The line whose text equals that id's text on the default branch
keeps the number; the other moves to the next free number, one above the spec's
`> Highest-Rule:` or `> Highest-Proof:` and above every number of that kind the spec holds.
Where one spec writes several numbers twice, each takes the next number after the one before.
`purlin:spec` makes the edit, and moves the test comments, when you say yes to its plan.

**A proof that follows a moved rule.** An entry for a rule holds `follows`, each proof naming
that rule that is not on the default branch's copy, with its line. For each, drift prints one
line after the entry's own: `login: PROOF-3 will name RULE-3.`

| Case | Line |
|------|------|
| One line is on the default branch | `sample_age PROOF-4: number written twice. The line on origin/main keeps it. Renumber the other to PROOF-7 and move its test comments with it. It reads "<its first 8 words>".` |
| Neither line is on the default branch | `sample_age PROOF-7: number written twice. Neither line is on origin/main, and the first there keeps it. Renumber the other to PROOF-8 and move its test comments with it.` |
| The default branch writes it twice too | `sample_age PROOF-4: number written twice. origin/main itself writes it twice. Renumber the second to PROOF-7 and move its test comments with it. It reads "<its first 8 words>".` |
| No default branch | `sample_age PROOF-4: number written twice. No default branch here says which line keeps it. Renumber the one not yet merged to PROOF-7 and move its test comments with it.` |

### Numbers another branch took

A number this branch and another both added is written twice only once they merge, so drift does
not see it before. The status does, comparing this branch with a target, the default branch
above unless `--against <ref>` names another. Like drift it reads only this checkout and never
fetches. `Left to do` counts the numbers it names, `1 number to move: purlin:spec`
(`references/evidence_and_signoff.md`).

A number counts as added on this branch where the merge base of `HEAD` and the target does not
hold it. Only the specs both sides changed since the merge base are read. Such a number is a
collision where the target holds it with other text, `taken`, or where the target's copy no
longer holds it, its `> Highest-` line of that kind is at or above it and its history held it,
`retired`. A number the target only passed over, as where another branch claimed a higher one, is
free. A number both sides added with the same text is none, and neither is one the target has held, since the
merge base, with a text this branch has held under it: a rule squash-merged and then reworded on
either side is one rule. On the default branch itself, or with no default
branch, the plain status names nothing.

A bare `--against`, with no ref after it, takes the target the plain status takes.

| Case | Line |
|------|------|
| The target holds the number with other text | `login RULE-9: number taken on origin/main. Run purlin:spec login.` |
| The target used the number and removed it | `login RULE-9: number retired on origin/main. Run purlin:spec login.` |
| `--against`, or `base`, names a ref this clone lacks | `origin/release: not found. Run git fetch.` |
| A bare `--against` where this checkout knows no target | `--against: no branch to compare with, so nothing was compared. To name one, set base in .purlin/config.json.`, and the rest of the command as with no `--against` |
| No merge base in this clone, as in a shallow one | `origin/main: no merge base in this clone. Fetch more history: git fetch --deepen 200.` |

The plain status prints the first two among its warnings, and the third for a `base`.
`purlin:status --links --against` prints them too, and exits 1 on any. The repair is
`scripts/spec/renumber.py --all --against --yes`, which `purlin:spec` and `purlin:build`
run before a commit holding a spec, and `purlin:test --commit` and `purlin:audit --commit` make
before they start a test, in the features they run. With no ref named it first fetches the
target's remote, for 10 seconds at most and at most every 5 minutes, unless this branch changed no
spec. Each number this branch added that the target took or
retired moves above the highest either side has held, with this branch's test comments,
committed or not, and nothing on the target moves. Where a number moves, the plan names each other
tracked line that cites it, such as `login RULE-9` in a guide, and leaves that line to you.
Where both sides wrote the same proof line for a rule that moves, the target's keeps the number
and this branch's takes a new one, with this branch's test comments, so each rule keeps a proof
and a test of its own. With no target known, that command prints nothing and exits 0.

`<spec> --next` prints the next free numbers over every branch this clone holds and claims them
for this worktree, so no other worktree of the clone gets them, until a branch holds them or for
14 days. Asked again before they are written, it gives the same ones back and ends the claims past
the count asked for. It first fetches the remote of the branch this checkout's work joins, unless
that branch was updated, or a fetch tried, in the last 5 minutes. The limit: a clone that could not fetch can still
take a number a pushed branch took, and the status or a pull request check running `--links
--against` names it.

### Test comments to correct

A test comment is named where its proof's wording, at the commit that last changed the test,
differs from its wording now, and where the range changed that proof or that test's file. A
test is last changed at the newest commit `git blame` names for the lines below its comment down
to the test's last line, or for any line of its file when the file is run whole. A test with a
line not yet committed is never named, and the line clears once the test itself changes or a later commit
says the test was read (`references/commit_conventions.md`, "Tests read"). The check is `scripts/mcp/purlin/wording.py`'s, the same the status and every test run make.

The line ends `Move the comment to PROOF-6, which holds the old wording.` in place of the build,
where a proof of the same spec now holds the old wording exactly. A comment written later than its
test, while its proof read as it reads now, is not named then: a renumbering moved it with its proof.

## Anchors behind

For every anchor carrying a `> Source:`, drift runs one cached `git ls-remote` against that
source and compares its `> Pinned:` sha. It reads the source's head and pulls nothing: the
anchor's file, its pin and this checkout's git objects stay as they were. A source that begins with `-`, names an `ext::` or an
`fd::` transport, or carries a NUL byte or a newline is refused before any process starts. A
source that names no repository, a description in words or a file on disk, is reported without
one: no process is handed it. An anchor with no `> Source:` is a local anchor and is not checked.

| Condition | Line |
|-----------|------|
| The pin equals the source head | Nothing |
| The pin is behind | `<name>: anchor pin behind. The pin <old7> is behind its source, now <new7>. Run purlin:anchor sync <name>.` |
| A `> Source:` with no `> Pinned:` | `<name>: anchor with no pin. It names a source and no pin. Run purlin:anchor sync <name>.` |
| The source is refused | `<name>: anchor source refused. Its > Source: line <why>. Run purlin:spec <name>.`, where `<why>` is `begins with "-"`, `names an ext:: transport`, `names an fd:: transport`, `contains a NUL byte` or `contains a newline` |
| The source cannot be read | `<name>: anchor source not read. Reading it gave "<the error's first sentence, cut at 80 characters>". Check its > Source: line, then run purlin:anchor sync <name>.` |
| The source names no repository: words, or a file on disk | `<name>: anchor source not a spec. <source> is not a spec in Purlin's format kept in a git repository. Run purlin:spec <name> to take out its > Source: and > Pinned: lines.` |

Drift never advances a pin on its own; only `purlin:anchor sync` pulls. A change that came from
somewhere else gets read before it is adopted.

## Config field ownership

`.purlin/config.json` holds five settings, and which command owns each.

| Field | Written by | Read by | Default |
|-------|-----------|---------|---------|
| `version` | `purlin:init`, `purlin:init --update` | `purlin:init --update`, which compares it with the plugin's `VERSION` file to find an upgrade | From the plugin's `VERSION` file |
| `tests` | `purlin:init`, for each test tool named or the one detected; else `purlin:test`, at the first run; you, through the `purlin_config` tool or by hand | `scripts/run/purlin_run.py`, which runs each suite's own command and reads its report; the fingerprint, which reads markers only from the files a suite names | `[]` in the template; see `references/formats/marker_format.md` |
| `name` | `purlin:init` in a project nested in another, as the folder's name; you, through the `purlin_config` tool or by hand | The tag, the commit subjects, the parent's table and `<name>:<spec>`; see `references/projects.md`, "A project's name" | Not set: the name is read from the project's own files |
| `runs` | You, through the `purlin_config` tool or by hand, where the project wants another count than 3. Setup writes none | `scripts/run/purlin_run.py`, for how many times the test of an AI proof runs on each model its `@ai(...)` names. A proof's own `runs=` wins over it; see `references/formats/spec_format.md`, "The AI tags" | Not set, which reads as 3. `templates/config.json` does not carry it |
| `base` | You, through the `purlin_config` tool or by hand, where the project's work joins another branch than the default one. Setup writes none | The status, drift, a bare `--against` and the renumbering, for the branch they compare numbers with; see "Numbers written twice, and the default branch" | Not set, which reads as the `base` of the nearest project above that sets one, else the default branch. `templates/config.json` does not carry it |

`purlin:init` writes the settings, and `purlin:test` writes `tests` where it is empty, saying so. The `purlin_config` tool writes `name`, `tests`, `runs` or `base` when it is
asked to and refuses any other key, and every other command reads. With no `name`, the project's
name is read from the project's own files each time. Any
other key is not read, and the status names it with its fix. `runs` is a whole number from 1
up and `base` a branch as git names it; any other value is read as not set, and the status names
it. This table must name every field
`templates/config.json` carries: a field written into new projects but absent here has no owner
on this page.

## Project root ownership

No setting names the project root, because the root is what the reader of the settings had to
find first. Every Purlin tool call names it: `project_root` is the project folder, the nearest
folder at or above the files you work on that holds `.purlin/config.json`, and a call that
names none is refused with that fix, so one project's state is never read as another's. A script run on the command line takes
`--project-root`, and without it reads the working directory. A tool that finds no
`.purlin/config.json` at the root it was given says which folder it looked at and names the fix.
Purlin's own folder is refused as a project root; `references/purlin_commands.md`, "The tools
and their scripts", gives both lines.
