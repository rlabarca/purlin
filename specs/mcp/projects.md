# Feature: projects

> Description: Where a project sits in its git checkout, and the projects nested in it. A
>   project is a folder holding `.purlin/config.json`, at the top of its checkout or in a
>   folder of a bigger one. Git names many paths from its top folder, so every git call that
>   reads a path goes through these helpers, which name it from the project folder instead. A
>   project built inside `sub/dir/` of a bigger repository reads exactly as the same project
>   built at the top of its own: the same status, the same evidence fingerprints, the same
>   answers about whether its tests are met and whether it is signed. A project with no
>   project below it reads exactly as it did on Purlin 0.10.3.
> Scope: scripts/mcp/purlin/projects.py, scripts/mcp/purlin/payload.py, scripts/mcp/purlin/fingerprint.py, scripts/mcp/purlin/signatures.py, scripts/mcp/purlin/drift.py, scripts/mcp/purlin/wording.py, scripts/mcp/purlin/status.py, scripts/run/purlin_run.py, scripts/run/evidence.py, scripts/review/sign.py, scripts/review/planted_bug.py, scripts/export/package.py, scripts/spec/renumber.py, scripts/init/update.py, scripts/init/scaffold.py
> Stack: python/stdlib (subprocess, json), git plumbing (rev-parse --show-prefix, <rev>:./<path>, --relative, -- .)
> Highest-Rule: 14
> Highest-Proof: 20

## Rules

- RULE-1: The git prefix of a project folder is its path from the git top folder ending in `/`, and empty at the top folder
- RULE-2: A file of the project at a commit is named `<rev>:./<path>`, so git reads the project's own file and not the file at that path from the git top folder
- RULE-3: Paths from the git top folder become paths from the project folder, and a path outside the project folder is dropped
- RULE-4: The projects below a folder are the folders holding `.purlin/config.json`, tracked or untracked and not ignored, at any depth; its children are those with no project between them and the folder
- RULE-5: A project's parent is the nearest folder above it, inside the same git top folder, holding `.purlin/config.json`, and the owner of a path is the nearest project folder at or above it
- RULE-6: A project's label is its config's `name`, else the name its manifest gives, else its path from the git top folder
- RULE-7: A project with no project below it gives the status text and the dashboard data, less `schema_version`, that Purlin 0.10.3 gave, with only the values that differ from one build to the next written as placeholders
- RULE-8: The same project built inside `sub/dir/` of a bigger repository gives the same status text and dashboard data as built at the top of its own checkout
- RULE-9: The same project built inside `sub/dir/` of a bigger repository gives each feature the same evidence fingerprint as built at the top of its own checkout
- RULE-10: A project's uncommitted changes are those in its own folder, the folders below it included and Purlin's records under any `.purlin/evidence/` or `.purlin/runtime/` left out; a change beside the project in a bigger checkout is not one of its own
- RULE-11: A test run with `--commit` inside `sub/dir/` of a bigger repository makes the same commits, prints the same lines and leaves the same status as at the top of its own checkout, and a change to a scoped file selects the same features
- RULE-12: A project inside `sub/dir/` of a bigger repository signs: the sign-off walk commits the package and the sign-off in the project's own `.purlin/evidence/package/`, the package checks against its fingerprint, and the status reads the version signed
- RULE-13: The drift of a project inside `sub/dir/` of a bigger repository names the same rules changed as the same project at the top of its own checkout
- RULE-14: `purlin:init --update` finds and removes the pre-push hook Purlin 0.9.5 installed where git keeps the checkout's hooks, from a project inside a folder of a bigger repository as from its top

## Proof

- PROOF-1 (RULE-1): A project at `sub/dir/` of a checkout has the git prefix `sub/dir/`, and a project at the top of its checkout has the prefix `` (empty)
- PROOF-2 (RULE-2): A checkout holds `specs/a.md` reading `top` at its top folder and `sub/dir/specs/a.md` reading `project`; reading `specs/a.md` at HEAD from the project `sub/dir` by its `<rev>:./<path>` name gives `project`
- PROOF-3 (RULE-3): From the project `sub/dir`, the paths `sub/dir/src/a.py`, `other/b.py` and `sub/dirt/c.py` become exactly `src/a.py`
- PROOF-4 (RULE-4): A root holds projects at `components/a`, `components/b` and, untracked, `components/b/sub`, and an ignored folder `build/c` holding `.purlin/config.json`; its projects below are exactly those three and its children exactly `components/a` and `components/b`
- PROOF-5 (RULE-5): In that tree the parent of `components/b/sub` is `components/b`, the root has no parent, and the owner of `components/b/src/x.py` is `components/b`
- PROOF-6 (RULE-5): A project at the top of a checkout that sits in a folder holding `.purlin/config.json` outside that checkout has no parent
- PROOF-7 (RULE-6): A project whose config names `dashboard` is labelled `dashboard`; one with no name and a `package.json` naming `web-app` is labelled `web-app`; one with neither at `components/a` is labelled `components/a`
- PROOF-8 (RULE-7): The sample lab, its tests run once, gives the status text and dashboard data kept in `dev/fixtures/golden-0.10.3/sample_lab/`
- PROOF-9 (RULE-7): The `login` project with one proof passing, one failing and `RULE-1` audited strong gives the status text and dashboard data kept in `dev/fixtures/golden-0.10.3/login/`
- PROOF-10 (RULE-8): The sample lab and the `login` project, each built inside `sub/dir/` of a repository holding other files, give the status text and dashboard data kept for them in `dev/fixtures/golden-0.10.3/`
- PROOF-11 (RULE-9): The `login` project built inside `sub/dir/` of a bigger repository and at the top of its own checkout gives `login` the same fingerprint in both
- PROOF-12 (RULE-10): The sample lab inside `sub/dir/` of a repository, with a file beside it at the top changed and not committed, reads not dirty, and its next test run records no uncommitted changes
- PROOF-13 (RULE-10): The same sample lab with `src/intake.py` changed and not committed reads dirty
- PROOF-14 (RULE-11): The sample lab run with `--all --commit` inside `sub/dir/` of a bigger repository makes one commit, `purlin: evidence at <sha7>`, holding `.purlin/evidence/local/sample_intake.json` alone, prints the same lines and leaves the same status text as at the top of its own checkout
- PROOF-15 (RULE-11): After that, a change to `src/intake.py` selects `sample_intake` for the next test run with no feature named, inside `sub/dir/` as at the top
- PROOF-16 (RULE-12): The `login` project, its two rules passing and audited strong and its version `2.1.0`, inside `sub/dir/` of a bigger repository is signed by the walk answered yes; the walk exits 0, HEAD holds `sub/dir/.purlin/evidence/package/2.1.0.json`, the tag `signed/2.1.0` is written, the package checks, and the status text is the one the same project signed at the top of its own checkout reads
- PROOF-17 (RULE-13): The `login` project inside `sub/dir/` of a bigger repository, one commit then rewording `RULE-2`, has drift over the last commit naming `login RULE-2` changed, the same lines as at the top of its own checkout
- PROOF-18 (RULE-14): A project inside `sub/dir/` of a repository whose `.git/hooks/pre-push` is the hook Purlin 0.9.5 installed lists the `hooks` migration naming `.git/hooks/pre-push`, and the update with `--yes` removes that file
- PROOF-19 (RULE-3): From a project at the top of its checkout, the paths `src/a.py` and `other/b.py` are kept as they are
- PROOF-20 (RULE-10): The sample lab inside `sub/dir/` with a file under a folder `nested/.purlin/evidence/` changed and not committed reads not dirty
