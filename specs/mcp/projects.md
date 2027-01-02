# Feature: projects

> Description: Where a project sits in its git checkout, and the projects nested in it. A
>   project is a folder holding `.purlin/config.json`, at the top of its checkout or in a
>   folder of a bigger one. Each project's files, changes and evidence are its own: a project
>   inside `sub/dir/` of a bigger repository gives the same evidence as the same project at the
>   top of its own checkout, and no walk of a project's files enters a project below it. A spec
>   name, a path and `--project` each reach the one project they name.
> Scope: scripts/mcp/purlin/projects.py, scripts/mcp/purlin/payload.py, scripts/mcp/purlin/fingerprint.py, scripts/mcp/purlin/signatures.py, scripts/mcp/purlin/status.py, scripts/run/purlin_run.py, scripts/run/evidence.py, scripts/review/sign.py, scripts/review/planted_bug.py, scripts/export/package.py, scripts/spec/renumber.py, scripts/init/update.py, scripts/init/scaffold.py, scripts/mcp/purlin/markers.py, scripts/mcp/purlin/frameworks.py, scripts/mcp/purlin/project.py, scripts/mcp/purlin/specs.py, scripts/review/plain_checks.py, scripts/run/purlin_status.py, scripts/mcp/purlin/nested.py
> Stack: python/stdlib (subprocess, json), git plumbing (rev-parse --show-prefix, <rev>:./<path>, --relative, -- .)
> Highest-Rule: 27
> Highest-Proof: 56

## Rules

- RULE-4: A project is a folder holding `.purlin/config.json`, tracked or untracked and not ignored, at any depth and outside Purlin's records; a file belongs to the nearest project at or above it in the same checkout, and a project is the child of the nearest one above it
- RULE-9: A project inside `sub/dir/` of a bigger repository has the fingerprints, selects the features, makes the commits and signs as it does at the top of its own checkout
- RULE-10: A project's uncommitted changes are those in its own folder, the folders below it included and Purlin's records under any `.purlin/evidence/` or `.purlin/runtime/` left out; a change beside the project in a bigger checkout is not one of its own
- RULE-14: `purlin:init --update` finds and removes the pre-push hook Purlin 0.9.5 installed where git keeps the checkout's hooks, from a project inside a folder of a bigger repository as from its top
- RULE-17: Every walk and listing of a project's own files leaves out each descendant's folder: the test files read from the disk and from git, the frameworks the first run detects, the code a project with no spec holds, the markers Purlin 0.9.5 wrote, the files the update rewrites, and the files the audit searches for a helper
- RULE-18: Two or more descendants carrying one name are warned of at their project, the warning naming each path and ending on changing `name` in one settings file, and a `name` that is not a name is not used as the project's label
- RULE-19: A spec name a project does not have is looked up among its descendants by file name alone: held by one, it names that project and says `<spec> is in the project <path>.`; held by two or more, it is refused naming each and the qualified form for each; `<name>:<spec>` and `<path>:<spec>` name the project outright
- RULE-20: A folder holding no `.purlin/config.json` with projects below it answers `No Purlin project here. <n> projects below: <paths>. Run purlin:init here to see them together.`, from the status script and from every tool, and nothing is read or written; a folder with no project below it answers as before
- RULE-21: `projects.py --owner <path>` prints one line, the path from the git top folder of the project that owns the path, `.` for the top folder itself, a tab and that project's label, and exits 0; a path no project owns prints `<path>: no Purlin project holds it.` and exits 1
- RULE-22: `projects.py --tree` prints one line per project from the project of the working folder, or of `--project-root`, down: that project first, then each project below it, a child after its parent and children by path, each line its label, a tab and its path from the git top folder, indented two spaces for each level below the first
- RULE-24: A child's key changes, and its parent builds its payload again, on each of: a commit changing the child's folder, an uncommitted edit in it, a second uncommitted edit to the same file, a change to its `.purlin/config.json`, a new tag of its own, a change to its specs on the branch its work joins, a change to a shared file its specs name, and another plugin version; a sibling's commit or tag leaves its key as it is
- RULE-25: The status of a child is reached from its root by naming the child's folder as `project_root` to the `sync_status` tool, or `--project <name>` or `--project <path>` to the status script, and reads as the status taken in the child's own folder; through the status script each command its lines name ends ` --project <name>`, the child's name, unless it names a project already
- RULE-26: `purlin_status.py --rules <spec>` prints the spec's rule lines alone, `- RULE-<n>: <text>` in the order written, routed as `--spec` is; in a child it also finds an anchor of a project above; a name found nowhere is said so and exits 1
- RULE-27: `--project <name|path>` naming no project below, given to the status script or to `sign.py`, prints the one line `<given>: no project below this one has that name or path. Run purlin:status to see the projects.`, writes nothing and exits 2, as the run and the drift script do

## Proof

- PROOF-4 (RULE-4): A root holds projects at `components/a`, `components/b` and, untracked, `components/b/sub`, and an ignored folder `build/c` holding `.purlin/config.json`; its projects below are exactly those three and its children exactly `components/a` and `components/b`
- PROOF-11 (RULE-9): The `login` project built inside `sub/dir/` of a bigger repository and at the top of its own checkout gives `login` the same fingerprint in both
- PROOF-12 (RULE-10): The sample lab inside `sub/dir/` of a repository, with a file beside it at the top changed and not committed, reads not dirty, and its next test run records no uncommitted changes
- PROOF-13 (RULE-10): The same sample lab with `src/intake.py` changed and not committed reads dirty
- PROOF-18 (RULE-14): A project inside `sub/dir/` of a repository whose `.git/hooks/pre-push` is the hook Purlin 0.9.5 installed lists the `hooks` migration naming `.git/hooks/pre-push`, and the update with `--yes` removes that file
- PROOF-20 (RULE-10): The sample lab inside `sub/dir/` with a file under a folder `nested/.purlin/evidence/` changed and not committed reads not dirty
- PROOF-21 (RULE-4, RULE-17): A root whose suite matches `**/tests/test_*.py` has the children `components/a` and `components/b`; its markers are read from `tests/test_integration.py` and `tests/test_security.py` alone, its status warns of no test comment, and a commit changing `components/a/src/alpha.py` leaves the root feature's fingerprint as it was
- PROOF-25 (RULE-17): The root's suite matches `**/tests/test_*.py` and `components/a` holds an untracked `tests/test_new.py`; the root's test files read from the disk are exactly `tests/test_integration.py` and `tests/test_security.py`
- PROOF-26 (RULE-17): The root's test files read from git are exactly `tests/test_integration.py` and `tests/test_security.py`, and with no suite set they hold no path under `components/`
- PROOF-27 (RULE-17): `components/a` holds a Go test and `components/b` a `.test.sh` script, and the root a `go.mod`; the root detects neither Go nor shell, and once the root holds a Go test of its own it detects Go
- PROOF-28 (RULE-17): A root with no spec and no code of its own over a child holding Python names `purlin:spec <name>` as its next step, and once the root holds `tools/x.py` it names `purlin:spec-from-code`
- PROOF-29 (RULE-17): `components/a` commits a test carrying a 0.9.5 proof mark the update leaves; the root names no 0.9.5 marker, and `components/a` names that test
- PROOF-30 (RULE-17): `components/a` holds a test file, a `conftest.py` naming the 0.9.5 plugin and a 0.9.5 proof file under its specs; the update at the root lists none of them and lists the root's own `conftest.py` and tests, and the update at `components/a` lists its proof file
- PROOF-31 (RULE-17): `components/a` holds `tests/helpers.py` defining `check` with an assertion; the audit at the root lists no file under `components/` and finds no helper that asserts, and once the root holds the same helper it finds it
- PROOF-32 (RULE-18): `components/b`'s settings name it `a`, as `components/a`'s do; the root's status warns exactly `a: project name used twice. components/a and components/b both carry it. Change "name" in one .purlin/config.json.`, and with the names apart it warns of none
- PROOF-33 (RULE-18): `components/a`'s settings carry the name `a b/c`; it is labelled `components/a`
- PROOF-34 (RULE-19): At the root, `gamma` names `components/b/sub`, `integration` the root and `nothing` the root; `purlin_status.py --spec gamma` at the root prints `gamma is in the project components/b/sub.` and then `specs/core/gamma.md: 2 rules`
- PROOF-35 (RULE-19): `components/a` and `components/b` both hold a spec `beta`; at the root `purlin_status.py --spec beta` prints exactly `beta: spec name in several projects. components/a and components/b each have one. Name it as a:beta or b:beta.` and nothing else, and exits 1
- PROOF-36 (RULE-19): With `beta` in both, `a:beta` and `components/a:beta` name `components/a` at the root, `sub:gamma` names `components/b/sub` at `components/b`, and `nowhere:beta` is refused with `nowhere: no project below this one has that name or path. Run purlin:status to see the projects.`
- PROOF-37 (RULE-20): The root's settings file is deleted; the status script at the root prints exactly `No Purlin project here. 2 projects below: components/a, components/b. Run purlin:init here to see them together.` and exits 1, `sync_status` answers the same line, and no dashboard page is written
- PROOF-38 (RULE-20): An empty folder with no project below it is refused with `No Purlin project root at <folder>: .purlin/config.json is not there. Run purlin:init.`
- PROOF-39 (RULE-21): In the repository of four projects, `projects.py --owner components/b/sub/src/gamma.py` run at the top prints exactly `components/b/sub<TAB>sub`, `--owner components/b/src` prints `components/b<TAB>b`, and `--owner src/integration.py` prints `.<TAB>` and the top folder's own name
- PROOF-40 (RULE-21): `projects.py --owner <a folder outside any checkout>` prints `<that folder>: no Purlin project holds it.` and exits 1
- PROOF-41 (RULE-22): `projects.py --tree` run in `components/b/src` prints exactly `b<TAB>components/b` and `  sub<TAB>components/b/sub`
- PROOF-42 (RULE-22): `projects.py --tree --project-root <top>` prints the top folder's line, then `  a<TAB>components/a`, `  b<TAB>components/b` and `    sub<TAB>components/b/sub`, in that order
- PROOF-44 (RULE-24): After a commit changing `components/a/src/alpha.py`, `a`'s `tree` changes and the root's status builds `a` again and reuses `b`; after a commit in `components/b` alone, `a`'s key stays as it was
- PROOF-45 (RULE-24): An uncommitted edit to `components/a/src/alpha.py` changes `a`'s `porcelain_sha` and the root builds `a` again; a second, different, uncommitted edit to the same file changes it again and the root builds `a` again
- PROOF-46 (RULE-24): A change to `components/a/.purlin/config.json` changes `a`'s `config_sha` and the root builds `a` again
- PROOF-47 (RULE-24): The tag `signed/a/1.0.0` changes `a`'s `tags_sha` and the root builds `a` again, and leaves `b`'s key as it was; `signed/b/1.0.0` leaves `a`'s key as it was
- PROOF-48 (RULE-24): Another plugin version changes `a`'s `plugin`, and the root's status builds `components/a`, `components/b` and `components/b/sub` again
- PROOF-50 (RULE-25): The MCP server started at the root answers `sync_status` with `project_root` naming `components/a` with a status opening `Purlin status: a, plugin <version>` and holding `Part of: the root`, the text `sync_status` gives at `components/a`; `purlin_status.py --project a` and `--project components/a` at the root print what it prints at `components/a` with ` --project a` after each command, as `Dashboard: purlin-report.html (purlin:status --open --project a opens it)`, and no command without it
- PROOF-51 (RULE-26): `purlin_status.py --rules security` in `components/a` prints exactly `- RULE-1: No source file holds the word password` and exits 0; `--rules gamma` at the root prints exactly gamma's two rule lines; `--rules nothing` prints `nothing: no spec of this checkout has that name. Run purlin:status to see its specs.` and exits 1
- PROOF-52 (RULE-10): The sample lab inside `sub/dir/` with its `.purlin/config.json` changed and not committed reads dirty, and its next test run records an uncommitted change
- PROOF-53 (RULE-27): `purlin_status.py --project nowhere` at the root of the four-project repository prints exactly `nowhere: no project below this one has that name or path. Run purlin:status to see the projects.` and exits 2
- PROOF-54 (RULE-27): `sign.py --show --project nowhere` at that root prints that same line to stderr, exits 2 and leaves `git status --porcelain` empty
- PROOF-56 (RULE-24): On `feature`, whose `components/a` added `RULE-3: B` to `alpha`, `main` then gives `RULE-3` to `A` in `components/a` alone; `a`'s `base_specs` changes, `b`'s key stays as it was, and the root's row for `a` reads `1 number to move: purlin:spec --project a`
