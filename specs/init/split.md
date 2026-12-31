# Feature: split

> Description: `purlin:init --split <folder>`, which makes a folder of a project into a child
>   project in one commit. It sets the child up as `purlin:init` does, moves each spec whose
>   scope lies wholly inside the folder into the child's `specs/` with its scope rewritten from
>   the child's folder, leaves the marked tests inside the folder where they are, lists the
>   marked tests outside it that cite a moved spec and moves the ones `--move-tests` names, and
>   writes the child's `tests` setting from the parent's. It shows all of this as a dry run
>   unless `--apply` is given, and it carries no evidence across.
> Scope: scripts/init/split.py
> Stack: python3 (stdlib only, 3.9 floor), git
> Highest-Rule: 15
> Highest-Proof: 29

## Rules

- RULE-1: Without `--apply` the split is a dry run: it prints the plan, every move as `<from> → <to>`, and changes no file, no index entry and no commit
- RULE-2: With `--apply` the split makes exactly one commit, `chore(init): split <folder> into project <name>`, holding every change it made, and leaves the working tree clean
- RULE-3: The child is set up as `purlin:init` sets a project up: `<folder>/.purlin/config.json` holds `name`, the folder's own name, `version`, the plugin's `VERSION` file, and `tests`; and the child has its `.gitignore` block, `.purlin/evidence/README.md` and `specs/`
- RULE-4: Each spec whose every `> Scope:` entry lies inside the folder moves once to `<folder>/specs/<its category>/<its file>`, each entry rewritten as a path from the child's folder, and every other line of the spec unchanged
- RULE-5: A spec whose scope lies both inside and outside the folder is listed with its entries outside and not moved; with `--include <spec>` it moves, each entry outside written as a shared path `/<path from the git top folder>`
- RULE-6: A spec whose scope reaches into another project is refused and named, and is not moved even with `--include`
- RULE-7: Anchors, specs with no `> Scope:` line and specs whose scope lies wholly outside the folder stay where they are, byte for byte
- RULE-8: Marked test files inside the folder stay in place, so they move with it; one citing a spec that stays behind is named with that spec
- RULE-9: Marked test files outside the folder that cite a moved spec are listed with the specs they cite, then `move these into <folder>, or keep them as root integration tests`; with `--move-tests <glob>` the ones it matches move into `<folder>/tests/` with their content unchanged, and the others stay
- RULE-10: The child's `tests` setting is built from the parent's entries, each `files` glob rewritten from the child's folder and an entry matching no test of the child dropped; it carries `cwd`, the parent's path from the git top folder, where the parent's folder holds a workspace test configuration
- RULE-11: No evidence moves, and the output of an applied split ends on `Run purlin:test --all --project <name>.`
- RULE-12: The split refuses, exits 1 and changes nothing for a folder outside the project, the project's own folder or one holding it, a folder that is already a project or lies in one, and a working tree with uncommitted changes
- RULE-13: An applied split refuses, exits 1 and changes nothing where a move would land on a file that is already there, where two test files would land on one path, or where the folder holds a tracked `purlin-report.html`, which the child's dashboard would overwrite
- RULE-14: With `--name <name>` the child is named `<name>`, not after its folder: its config's `name`, the commit subject and the last line printed all carry it; a name `.purlin/config.json` cannot hold, one not opening on a letter or a digit or holding a character other than letters, digits, `.`, `_` and `-`, exits 2 and changes nothing
- RULE-15: Where the project split is itself a child, one with a parent project or a `name` in its settings, the commit subject, and the `Committed <sha7>, <subject>.` line, open on its name and `: `

## Proof

- PROOF-1 (RULE-1): A project with one spec scoped inside `components/vision` and one marked test outside it is split without `--apply`; it exits 0, prints `specs/vision/detect.md → components/vision/specs/vision/detect.md`, and afterwards `git status --porcelain` is empty, HEAD is the same commit and every file reads as before
- PROOF-2 (RULE-1): The same project is split without `--apply` but with `--move-tests 'tests/*.py'`; it prints `tests/test_detect.py → components/vision/tests/test_detect.py` and moves nothing
- PROOF-3 (RULE-2): That project is split with `--apply`; HEAD has advanced by exactly one commit, its subject is `chore(init): split components/vision into project vision`, its parent is the commit before, and `git status --porcelain` is empty
- PROOF-4 (RULE-2): The one commit's changed paths are exactly the child's `.purlin/config.json`, `.gitignore`, `.purlin/evidence/README.md` and the moved spec at both its old and new path; a split refused for a dirty tree adds no commit
- PROOF-5 (RULE-3): After the applied split, `components/vision/.purlin/config.json` holds exactly the keys `name`, `version` and `tests`, `name` is `vision` and `version` is the plugin's `VERSION` file, and the child's `.purlin/evidence/README.md` is byte for byte `templates/evidence-readme.md`
- PROOF-6 (RULE-3): After the applied split, `components/vision/.gitignore` holds `.purlin/runtime/` and `components/vision/specs/` is a folder, and the purlin status of the child lists the moved spec as one of its own
- PROOF-7 (RULE-4): A spec scoped `components/vision/src/detect.py, components/vision/lib/**` is split with `--apply`; it is at `components/vision/specs/vision/detect.md`, not at `specs/vision/detect.md`, its scope reads `src/detect.py, lib/**`, and every line but the scope line equals the old file's
- PROOF-8 (RULE-4): Two specs scoped inside the folder, one in `specs/vision/` and one in `specs/a/b/`, are split; each is at its category path under the child's `specs/`, each file name appears once in the tree, and neither is left in the parent's `specs/`
- PROOF-9 (RULE-4): A spec scoped `components/vision/` alone is split; its scope then reads `**`, and a spec scoped `components/visionary/x.py` is not moved
- PROOF-10 (RULE-5): A spec scoped `components/vision/src/frames.py, libs/common/**` is split without `--include`; the output names it with `libs/common/**` outside, and after `--apply` it is still at `specs/vision/frames.md`, byte for byte
- PROOF-11 (RULE-5): The same spec split with `--apply --include frames` is at `components/vision/specs/vision/frames.md` with the scope `src/frames.py, /libs/common/**`
- PROOF-12 (RULE-6): A spec scoped `components/vision/src/a.py, components/other/x.py`, where `components/other` holds `.purlin/config.json`, is split with `--apply --include` naming it; the output names `components/other` as the owner and the spec stays at its path byte for byte
- PROOF-13 (RULE-7): After an applied split, an anchor under `specs/_anchors/`, a spec with no `> Scope:` line and a spec scoped `src/main.py` each read byte for byte as before, at their old paths
- PROOF-14 (RULE-8): A marked test inside the folder citing a moved spec is still at its path with the same content after the split, and the dry run names it under the tests that move with the folder
- PROOF-15 (RULE-8): A marked test inside the folder citing a spec that stays behind is named with that spec in the dry run
- PROOF-16 (RULE-9): A marked test outside the folder citing the moved spec `detect` is listed as `tests/test_detect.py: detect`, followed by `  move these into components/vision, or keep them as root integration tests`; a marked test citing only a spec that stays is not listed
- PROOF-17 (RULE-9): Split with `--apply --move-tests 'tests/test_detect*.py'`, the file is at `components/vision/tests/test_detect.py` with the same bytes, git records it as a rename, and `tests/test_other.py`, which also cites `detect` and does not match, is still at its path
- PROOF-18 (RULE-10): A parent whose `tests` holds a pytest entry with `files` `tests/test_*.py` and a shell entry with `files` `scripts/*.test.sh` is split with `--move-tests` of its one pytest test; the child's `tests` holds the pytest entry alone, with `files` `tests/test_*.py`, its `run` unchanged, and no `cwd`
- PROOF-19 (RULE-10): A parent entry with `files` `components/vision/test/*_test.py` becomes `test/*_test.py` in the child, and with a `pytest.ini` at the parent's folder the child's entry carries `cwd` `.`
- PROOF-20 (RULE-11): A project with `.purlin/evidence/local/detect.json` committed is split with `--apply`; the file is still at that path with the same bytes, the child has no `local/` evidence, the last line printed is `Run purlin:test --all --project vision.`, and the one before says the results of the specs that moved stay and that the next run removes them
- PROOF-21 (RULE-12): Split with `--apply` of `../elsewhere`, of `.` and of `components/vision` where it already holds `.purlin/config.json` each exits 1, names the reason, and leaves HEAD and every file as before
- PROOF-22 (RULE-12): Split with `--apply` of `components/vision` while `src/main.py` holds an uncommitted edit exits 1, prints `uncommitted changes`, and leaves HEAD, the index and every file as before
- PROOF-23 (RULE-12): Split of `components/b/sub`, where `components/b` holds `.purlin/config.json`, exits 1 and names `components/b` as the project it lies in
- PROOF-24 (RULE-13): Split with `--apply --move-tests 'tests/**'` where `tests/a/test_x.py` and `tests/b/test_x.py` both cite the moved spec exits 1, names `tests/test_x.py` under the child as wanted twice, and leaves HEAD and every file as before
- PROOF-25 (RULE-13): Split of `components/vision` holding a committed `purlin-report.html`: the dry run lists it under `These stop --apply:`, and with `--apply` it exits 1, names the file, and leaves HEAD and every file as before
- PROOF-26 (RULE-13): Split with `--apply` where `components/vision/specs/vision/detect.md` is already committed exits 1, names that path as already there, and leaves `specs/vision/detect.md` and HEAD as before
- PROOF-27 (RULE-14): Split with `--apply --name eyes`; `components/vision/.purlin/config.json` holds `name` `eyes`, the commit subject is `chore(init): split components/vision into project eyes`, and the last line printed is `Run purlin:test --all --project eyes.`
- PROOF-28 (RULE-14): Split with `--apply --name 'bad/name'` exits 2, names `bad/name`, and leaves HEAD and every file as before
- PROOF-29 (RULE-15): The project's settings carry `"name": "app"` and are committed; split with `--apply`, the commit subject is `app: chore(init): split components/vision into project vision` and the output holds a line `Committed <sha7>, app: chore(init): split components/vision into project vision.`
