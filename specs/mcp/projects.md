# Feature: projects

> Description: Where a project sits in its git checkout, and the projects nested in it. A
>   project is a folder holding `.purlin/config.json`, at the top of its checkout or in a
>   folder of a bigger one. Git names many paths from its top folder, so every git call that
>   reads a path goes through these helpers, which name it from the project folder instead. A
>   project built inside `sub/dir/` of a bigger repository reads exactly as the same project
>   built at the top of its own: the same status, the same evidence fingerprints, the same
>   answers about whether its tests are met and whether it is signed. A project with no
>   project below it reads exactly as it did on Purlin 0.10.3.
> Scope: scripts/mcp/purlin/projects.py, scripts/mcp/purlin/payload.py, scripts/mcp/purlin/fingerprint.py, scripts/mcp/purlin/signatures.py, scripts/mcp/purlin/drift.py, scripts/mcp/purlin/wording.py, scripts/mcp/purlin/status.py, scripts/run/purlin_run.py, scripts/run/evidence.py, scripts/review/sign.py, scripts/review/planted_bug.py, scripts/export/package.py, scripts/spec/renumber.py, scripts/init/update.py, scripts/init/scaffold.py, scripts/mcp/purlin/markers.py, scripts/mcp/purlin/frameworks.py, scripts/mcp/purlin/project.py, scripts/mcp/purlin/specs.py, scripts/review/plain_checks.py, scripts/run/purlin_status.py, scripts/mcp/purlin/nested.py
> Stack: python/stdlib (subprocess, json), git plumbing (rev-parse --show-prefix, <rev>:./<path>, --relative, -- .)
> Highest-Rule: 27
> Highest-Proof: 54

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
- RULE-15: A `.purlin/config.json` inside Purlin's records, under `.purlin/evidence/` or `.purlin/runtime/` at any depth, marks no project
- RULE-16: A folder that gains `.purlin/config.json` is a project below its parent on the next read, with nothing else written, and one that loses it is no project: its files are its parent's again
- RULE-17: Every walk and listing of a project's own files leaves out each descendant's folder: the test files read from the disk and from git, the frameworks the first run detects, the code a project with no spec holds, the markers Purlin 0.9.5 wrote, the files the update rewrites, and the files the audit searches for a helper
- RULE-18: Two or more descendants carrying one name are warned of at their project, the warning naming each path and ending on changing `name` in one settings file, and a `name` that is not a name is not used as the project's label
- RULE-19: A spec name a project does not have is looked up among its descendants by file name alone: held by one, it names that project and says `<spec> is in the project <path>.`; held by two or more, it is refused naming each and the qualified form for each; `<name>:<spec>` and `<path>:<spec>` name the project outright
- RULE-20: A folder holding no `.purlin/config.json` with projects below it answers `No Purlin project here. <n> projects below: <paths>. Run purlin:init here to see them together.`, from the status script and from every tool, and nothing is read or written; a folder with no project below it answers as before
- RULE-21: `projects.py --owner <path>` prints one line, the path from the git top folder of the project that owns the path, `.` for the top folder itself, a tab and that project's label, and exits 0; a path no project owns prints `<path>: no Purlin project holds it.` and exits 1
- RULE-22: `projects.py --tree` prints one line per project from the project of the working folder, or of `--project-root`, down: that project first, then each project below it, a child after its parent and children by path, each line its label, a tab and its path from the git top folder, indented two spaces for each level below the first
- RULE-23: A child's status writes `.purlin/runtime/summary.json`, holding its row's fields and `key`: `tree`, the folder's git tree at HEAD; `porcelain_sha`, the hash of its uncommitted changes, each path with the hash of what it holds now, runtime records left out; `config_sha`, the hash of its `.purlin/config.json`; `tags_sha`, the hash of its own `signed/<name>/*` tags with what each points at; and `plugin`, the plugin's version. A parent reads a child's row from that summary while its key equals the key taken now, and builds no payload for that child; a child whose specs name a shared path, `/<path>`, is built every time
- RULE-24: A child's key changes, and its parent builds its payload again, on each of: a commit changing the child's folder, an uncommitted edit in it, a second uncommitted edit to the same file, a change to its `.purlin/config.json`, a new tag of its own, and another plugin version; a sibling's commit or tag leaves its key as it is
- RULE-25: The status of a child is reached from its root by naming the child's folder as `project_root` to the `sync_status` tool, or `--project <name>` or `--project <path>` to the status script, and reads as the status taken in the child's own folder; through the status script each command its lines name ends ` --project <name>`, the child's name, unless it names a project already
- RULE-26: `purlin_status.py --rules <spec>` prints the spec's rule lines alone, `- RULE-<n>: <text>` in the order written, routed as `--spec` is; in a child it also finds an anchor of a project above; a name found nowhere is said so and exits 1
- RULE-27: `--project <name|path>` naming no project below, given to the status script or to `sign.py`, prints the one line `<given>: no project below this one has that name or path. Run purlin:status to see the projects.`, writes nothing and exits 2, as the run and the drift script do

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
- PROOF-21 (RULE-4, RULE-17): A root whose suite matches `**/tests/test_*.py` has the children `components/a` and `components/b`; its markers are read from `tests/test_integration.py` and `tests/test_security.py` alone, its status warns of no test comment, and a commit changing `components/a/src/alpha.py` leaves the root feature's fingerprint as it was
- PROOF-22 (RULE-16): `services/c` gains `.purlin/config.json`, a spec and a marked test, and nothing else changes; the root's children are then `components/a`, `components/b` and `services/c`, and the root reads no marker from `services/c`
- PROOF-23 (RULE-16): `components/a/.purlin/` is deleted and committed; the root's only child is `components/b`, the root reads `components/a/tests/test_alpha.py` as its own test file, a root scope of `**/*.py` reaches `components/a/src/alpha.py`, and the root anchor's fingerprint changes
- PROOF-24 (RULE-15): The root holds a settings file under `.purlin/evidence/package/` and `components/a` one under `.purlin/runtime/`; the projects below the root are exactly `components/a`, `components/b` and `components/b/sub`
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
- PROOF-43 (RULE-23): In the repository of `dev/monorepo_project.py`, after each child's status, `components/a/.purlin/runtime/summary.json` holds `key.tree` equal to `git rev-parse HEAD:components/a` and `key.plugin` the plugin's version; the root's status then builds a payload for the root alone and reuses both children's summaries, and its rows equal those of a status that built every child
- PROOF-44 (RULE-24): After a commit changing `components/a/src/alpha.py`, `a`'s `tree` changes and the root's status builds `a` again and reuses `b`; after a commit in `components/b` alone, `a`'s key stays as it was
- PROOF-45 (RULE-24): An uncommitted edit to `components/a/src/alpha.py` changes `a`'s `porcelain_sha` and the root builds `a` again; a second, different, uncommitted edit to the same file changes it again and the root builds `a` again
- PROOF-46 (RULE-24): A change to `components/a/.purlin/config.json` changes `a`'s `config_sha` and the root builds `a` again
- PROOF-47 (RULE-24): The tag `signed/a/1.0.0` changes `a`'s `tags_sha` and the root builds `a` again, and leaves `b`'s key as it was; `signed/b/1.0.0` leaves `a`'s key as it was
- PROOF-48 (RULE-24): Another plugin version changes `a`'s `plugin`, and the root's status builds `components/a`, `components/b` and `components/b/sub` again
- PROOF-49 (RULE-23): `components/a`'s spec naming the shared path `/libs/**` in its `> Scope:` has no key, and the root builds `a` on each status
- PROOF-50 (RULE-25): The MCP server started at the root answers `sync_status` with `project_root` naming `components/a` with a status opening `Purlin status: a, plugin <version>` and holding `Part of: the root`, the text `sync_status` gives at `components/a`; `purlin_status.py --project a` and `--project components/a` at the root print what it prints at `components/a` with ` --project a` after each command, as `Dashboard: purlin-report.html (purlin:status --open --project a opens it)`, and no command without it
- PROOF-51 (RULE-26): `purlin_status.py --rules security` in `components/a` prints exactly `- RULE-1: No source file holds the word password` and exits 0; `--rules gamma` at the root prints exactly gamma's two rule lines; `--rules nothing` prints `nothing: no spec of this checkout has that name. Run purlin:status to see its specs.` and exits 1
- PROOF-52 (RULE-10): The sample lab inside `sub/dir/` with its `.purlin/config.json` changed and not committed reads dirty, and its next test run records an uncommitted change
- PROOF-53 (RULE-27): `purlin_status.py --project nowhere` at the root of the four-project repository prints exactly `nowhere: no project below this one has that name or path. Run purlin:status to see the projects.` and exits 2
- PROOF-54 (RULE-27): `sign.py --show --project nowhere` at that root prints that same line to stderr, exits 2 and leaves `git status --porcelain` empty
