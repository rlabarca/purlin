# Feature: split

> Description: `purlin:init --split <folder>`, which makes a folder of a project into a child
>   project in one commit. It moves each spec whose scope lies wholly inside the folder into the
>   child's `specs/` with its scope rewritten from the child's folder, lists the marked tests
>   outside the folder that cite a moved spec and moves the ones `--move-tests` names. It shows
>   all of this as a dry run unless `--apply` is given, and it carries no evidence across.
> Scope: scripts/init/split.py
> Stack: python3 (stdlib only, 3.9 floor), git
> Highest-Rule: 15
> Highest-Proof: 29

## Rules

- RULE-1: Without `--apply` the split is a dry run: it prints the plan, every move as `<from> → <to>`, and changes no file, no index entry and no commit
- RULE-2: With `--apply` the split makes exactly one commit, `chore(init): split <folder> into project <name>`, holding every change it made, and leaves the working tree clean
- RULE-4: Each spec whose every `> Scope:` entry lies inside the folder moves once to `<folder>/specs/<its category>/<its file>`, each entry rewritten as a path from the child's folder; one whose scope also reaches outside the folder moves only where `--include` names it, and never where it reaches another project; every other spec, and every other line of a spec that moves, stays as it was
- RULE-9: Marked test files outside the folder that cite a moved spec are listed with the specs they cite, then `move these into <folder>, or keep them as root integration tests`; with `--move-tests <glob>` the ones it matches move into `<folder>/tests/` with their content unchanged, and the others stay
- RULE-11: No evidence moves, and the output of an applied split ends on `Run purlin:test --all --project <name>.`
- RULE-12: The split refuses, exits 1 and changes nothing for a folder outside the project, the project's own folder or one holding it, a folder that is already a project or lies in one, a working tree with uncommitted changes, and a split that would overwrite a file

## Proof

- PROOF-1 (RULE-1): A project with one spec scoped inside `components/vision` and one marked test outside it is split without `--apply`; it exits 0, prints `specs/vision/detect.md → components/vision/specs/vision/detect.md`, and afterwards `git status --porcelain` is empty, HEAD is the same commit and every file reads as before
- PROOF-2 (RULE-1): The same project is split without `--apply` but with `--move-tests 'tests/*.py'`; it prints `tests/test_detect.py → components/vision/tests/test_detect.py` and moves nothing
- PROOF-3 (RULE-2): That project is split with `--apply`; HEAD has advanced by exactly one commit, its subject is `chore(init): split components/vision into project vision`, its parent is the commit before, and `git status --porcelain` is empty
- PROOF-4 (RULE-2): The one commit's changed paths are exactly the child's `.purlin/config.json`, `.gitignore`, `.purlin/evidence/README.md` and the moved spec at both its old and new path; a split refused for a dirty tree adds no commit
- PROOF-7 (RULE-4): A spec scoped `components/vision/src/detect.py, components/vision/lib/**` is split with `--apply`; it is at `components/vision/specs/vision/detect.md`, not at `specs/vision/detect.md`, its scope reads `src/detect.py, lib/**`, and every line but the scope line equals the old file's
- PROOF-8 (RULE-4): Two specs scoped inside the folder, one in `specs/vision/` and one in `specs/a/b/`, are split; each is at its category path under the child's `specs/`, each file name appears once in the tree, and neither is left in the parent's `specs/`
- PROOF-9 (RULE-4): A spec scoped `components/vision/` alone is split; its scope then reads `**`, and a spec scoped `components/visionary/x.py` is not moved
- PROOF-16 (RULE-9): A marked test outside the folder citing the moved spec `detect` is listed as `tests/test_detect.py: detect`, followed by `  move these into components/vision, or keep them as root integration tests`; a marked test citing only a spec that stays is not listed
- PROOF-17 (RULE-9): Split with `--apply --move-tests 'tests/test_detect*.py'`, the file is at `components/vision/tests/test_detect.py` with the same bytes, git records it as a rename, and `tests/test_other.py`, which also cites `detect` and does not match, is still at its path
- PROOF-20 (RULE-11): A project with `.purlin/evidence/local/detect.json` committed is split with `--apply`; the file is still at that path with the same bytes, the child has no `local/` evidence, the last line printed is `Run purlin:test --all --project vision.`, and the one before says the results of the specs that moved stay and that the next run removes them
- PROOF-21 (RULE-12): Split with `--apply` of `../elsewhere`, of `.` and of `components/vision` where it already holds `.purlin/config.json` each exits 1, names the reason, and leaves HEAD and every file as before
- PROOF-22 (RULE-12): Split with `--apply` of `components/vision` while `src/main.py` holds an uncommitted edit exits 1, prints `uncommitted changes`, and leaves HEAD, the index and every file as before
- PROOF-23 (RULE-12): Split of `components/b/sub`, where `components/b` holds `.purlin/config.json`, exits 1 and names `components/b` as the project it lies in
