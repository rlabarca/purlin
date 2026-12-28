# Feature: evidence

> Description: The fingerprint says what a feature's evidence was taken over:
>   its own rule and proof lines, the files its `> Scope:` names, or for an
>   anchor every tracked file but Purlin's records, and the files that carry
>   its proof markers, each read from the working tree. The reader
>   loads a feature's two evidence files, one per source, and says which
>   sections are current against a fingerprint taken now, which parts are out
>   of date, which audit entry answers a rule, which section is the newest,
>   and what a section's result is for each proof. It names the operating
>   system it runs on. The reader never writes.
> Scope: scripts/mcp/purlin/fingerprint.py, scripts/mcp/purlin/evidence.py
> Stack: python/stdlib, hashlib, json, subprocess (list-only)
> Highest-Rule: 49
> Highest-Proof: 116

## Rules

- RULE-1: A fingerprint is three 64-character sha256 hex strings named `spec`, `code` and `tests`, beside its `version` (RULE-48)
- RULE-2: The `spec` part covers the spec's own rule and proof lines alone: editing a rule's text changes `spec` and no other part, and editing `> Description:` changes no part
- RULE-34: The `code` part covers the tracked files the `> Scope:` entries reach, read from the working tree: an entry naming a file reaches that file, one naming a directory every tracked file under it, and one holding `*`, `?` or `[` is a glob; editing a file reached, committed or not, changes `code` and no other part
- RULE-5: A scope entry that reaches no tracked file, because the path does not exist or the glob matches nothing, is listed as unmatched, and the fingerprint is still taken
- RULE-6: A spec with no `> Scope:` line is reported incomplete with the reason `no > Scope: line`, and its fingerprint is still taken, with a `code` part that is the sha256 of the empty string
- RULE-7: The `tests` part covers every tracked test file, one a suite of the `tests` setting names, carrying a marker for the feature; editing such a file changes `tests` and no other part; a marker for another feature is not counted, and neither is any key of the settings file, the `tests` setting included
- RULE-8: An untracked file changes no part of the fingerprint; an untracked file under the feature's scope or in the directory of one of its marker files is listed as untracked, and a file git ignores is not listed
- RULE-30: An anchor's `code` part covers every file git tracks but the records Purlin writes and the settings file `.purlin/config.json`, so an edit to any other tracked file changes it and an edit to the settings file or an untracked file does not
- RULE-31: Writing Purlin's records, the evidence under `.purlin/evidence/`, the evidence package and its sign-offs, leaves an anchor's `code` part as it was
- RULE-32: An anchor's `code` part is taken the same on Windows, where git writes each text file out with CRLF, as the blob ids the commit holds
- RULE-11: The reader loads `.purlin/evidence/local/<feature>.json` and `.purlin/evidence/ci/<feature>.json`; a source with no file reads as no evidence and adds no warning
- RULE-35: An evidence file that is not valid JSON, is not a JSON object, carries a `schema` other than `purlin-evidence/2`, or whose `source` disagrees with the folder it sits in is ignored with exactly one warning naming its path, what is wrong and how to write it again
- RULE-14: Each of the keys `windows`, `macos` and `linux` under `platforms` is one section, so a file holding two operating systems gives two sections; sections are listed `local` first, then in that operating system order, and any other key is skipped
- RULE-15: A section is current when its stored `spec`, `code` and `tests` hashes all equal a fingerprint taken now; otherwise it is out of date and the reader names each part that differs, all three where the section stores no fingerprint
- RULE-16: The audit entry for a rule is the one either source holds, a current one before one out of date and then the later `at`; it is current while its `rule_hash`, `proof_hash`, `test_hash` and `code_hash` all equal the ones asked for, whatever its `commit`, and otherwise names each part that differs, `rule`, `proof`, `test` or `code`
- RULE-17: The newest section is the one with the latest `at` across both sources, and there is none when neither file holds a section
- RULE-18: Reading evidence writes nothing: the evidence folder holds the same files with the same bytes after a load as before it
- RULE-20: A section's result for a proof is the worst of the entries it lists against that proof: `fail` where one failed, else `not run` where one reads `missing` or `not run`, else `pass`, so a proof has passed only when every test tied to it ran and passed
- RULE-27: The machine the reader runs on is `windows` on Windows, `macos` on macOS, and `linux` on any other system
- RULE-36: The `spec` part covers the models a proof's `@ai` tag names, its `runs=` and the grader its `@graded` tag names: a proof's line ends `@ai(<models>)`, the models joined by `,` with `runs=<n>` after them where the proof sets it, then `@graded(<grader>)` where it names one, so naming another model, another `runs=` or another grader changes `spec` and no other part
- RULE-37: The `runs` setting of `.purlin/config.json` is in no part of a fingerprint, so changing it leaves every section current, one with no `version` included
- RULE-38: A model's entry under a proof's `models` reads `failed` where one of its runs reads `fail`; else `not run` where one of its runs reads `not run` or it holds fewer runs than are asked for now; else `passed`
- RULE-39: Read against the runs asked for now, a proof entry that holds `models` gives `fail` where one model reads `failed`, else `not run` where one reads `not run` or the entry names no model, else `pass`, whatever `result` it stores
- RULE-40: A feature's `code` part leaves out the files in every descendant project's folder, so a commit there leaves it as it was; an anchor's `code` part covers every descendant's files too, less Purlin's records under `.purlin/evidence/` and `.purlin/runtime/` at any depth
- RULE-41: A `> Scope:` entry written from the git top folder, `/<path>`, adds the files there that lie in no project, or in this project's or an ancestor's own files, to the `code` part, so a commit changing one puts the feature's evidence out of date
- RULE-42: An untracked file in a descendant project's folder is none of the parent's untracked files, and selects none of its features
- RULE-43: In a project with children an anchor's fingerprint also holds `parts`: `.` for the project's own files, every tracked file but Purlin's records and the settings file outside the children's folders, and one part per direct child's folder, its own descendants included, keyed by its path from the project folder; its `code` is the sha256 over `<folder> <part>` for each part; a project with no project below holds no `parts`, and its anchors' `code` is taken as before
- RULE-44: A child's part over a folder in which git sees no change outside Purlin's records reads `tree:` and a sha256 over the folder's git trees at HEAD, those records left out at any depth; a commit in that child changes that part and no other, and a commit writing only records in it changes none
- RULE-45: A child's part over a folder in which git sees a change, staged or not, is hashed file by file from the working tree, a bare sha256, so it never equals a `tree:` part a section recorded
- RULE-46: A section whose fingerprint differs from one taken now in children's parts alone is out of date in those children: the reader names each by its name, and the rule's passed cell reads `out of date` with the one reason `out of date in <name>`, `<name> and <name>` for two; where the project's own part `.` differs it reads `code changed since <sha7>` as before
- RULE-47: The reader keeps a section's `reports` list and returns it with the section
- RULE-48: A fingerprint taken now holds `version` 2; a stored fingerprint with no `version`, one Purlin 0.10.4 or earlier wrote, is compared with a `tests` part that also covers the `tests` setting as 0.10.4 hashed it, so a section 0.10.4 wrote reads as it read before the upgrade
- RULE-49: A proof entry holding a `fingerprint` of its own, one kept from a section taken over another fingerprint, is read against the fingerprint taken now apart from its section: where they differ the entry's result is out of date and its section's other entries are read as before


## Proof

- PROOF-1 (RULE-1): In a git repository where `login` covers the committed file `src/login.py`, the fingerprint of `login` carries exactly the three parts `code`, `spec` and `tests`, each 64 lowercase hex characters, and `version` 2
- PROOF-71 (RULE-1): On Windows, with `core.autocrlf` set to `true`, `login` covers the committed file `src/login.py`; its fingerprint carries the three parts `code`, `spec` and `tests`, and `code` equals the one taken of the same commit with `core.autocrlf` set to `false` @env(windows)
- PROOF-2 (RULE-2): The rule `Valid credentials return 200` of `login` is reworded to `Valid credentials return 201`; the fingerprint of `login` differs from the one taken before in `spec` alone
- PROOF-33 (RULE-2): The `> Description:` of `login` is rewritten from `What it does.` to `Something else entirely.`; all three parts of the fingerprint of `login` equal the ones taken before
- PROOF-32 (RULE-34): `login` covers the committed file `src/login.py`, which is then edited and not committed; the fingerprint of `login` taken after the edit differs from the one taken before in `code` and in no other part
- PROOF-7 (RULE-34): `login` covers the folder `src`, which holds the tracked file `src/deep/token.py` one folder down; editing `src/deep/token.py` changes the fingerprint in `code` alone
- PROOF-8 (RULE-34): `login` covers the glob `src/**/*.py`, and the tracked file `src/deep/token.py`, one folder down, is edited; the fingerprint of `login` differs from the one taken before in `code` alone
- PROOF-9 (RULE-5): In a project where `src/gone.py` does not exist and no `.rs` file is tracked, the scope entries `src/login.py`, `src/gone.py` and `lib/*.rs` reach exactly `src/login.py`, and the entries listed as unmatched are exactly `src/gone.py` then `lib/*.rs`
- PROOF-41 (RULE-5): The `> Scope:` of `login` names `src/login.py`, `src/gone.py`, which does not exist, and `lib/*.rs`, which matches no tracked file; its fingerprint is taken with no error, its `code` part equals that of a `login` whose scope names `src/login.py` alone, and `login` is not reported incomplete
- PROOF-10 (RULE-6): `login` has no `> Scope:` line; it is reported incomplete with the reason `no > Scope: line`, and its fingerprint is taken with no error: `code` is `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`, the sha256 of the empty string, and `spec` and `tests` are 64 characters each
- PROOF-11 (RULE-7): The committed file `tests/test_login.py`, named by a suite of the `tests` setting, carries `# purlin: login PROOF-1` above its test; editing it changes the fingerprint of `login` in `tests` alone
- PROOF-43 (RULE-7): The committed file `tests/test_other.py`, named by a suite of the `tests` setting, carries a marker for `billing` and none for `login`; rewriting it leaves the fingerprint of `login` as it was
- PROOF-88 (RULE-7): A `local` section of `login` stores the fingerprint taken now; the `run` command of the `tests` setting in `.purlin/config.json` is then changed to another of the same length; checked against a fingerprint taken again, the section reads current, its three parts as they were
- PROOF-89 (RULE-7): A `local` section of `login` stores the fingerprint taken now; the `version` in `.purlin/config.json` is then changed from `0.10.0` to `0.10.1`; checked against a fingerprint taken again, the section reads current
- PROOF-13 (RULE-8): `login` covers `src` and its marker file is `tests/test_login.py`; `src/new_token.py` and `tests/helper.py` are written and not added to git, and the fingerprint of `login` equals the one taken before
- PROOF-46 (RULE-8): `login` covers `src` and its marker file is `tests/test_login.py`; `src/new_token.py`, `tests/helper.py` and `docs/notes.md` are written and not added to git; the files listed as untracked are exactly `src/new_token.py` and `tests/helper.py`
- PROOF-47 (RULE-8): `login` covers `src`, `.gitignore` lists `src/*.log`, and `src/debug.log` and `src/new_token.py` are written and not added to git; the one file listed as untracked is `src/new_token.py`
- PROOF-78 (RULE-30): The anchor `security` stands beside `login`, which covers `src/login.py`; `docs/guide.md`, a tracked file no `> Scope:` names, is edited and not committed; the fingerprint of `security` differs from the one taken before in `code` alone
- PROOF-79 (RULE-30): Beside the anchor `security`, `docs/draft.md` is written and not added to git; all three parts of the fingerprint of `security` are as they were
- PROOF-90 (RULE-30): Beside the anchor `security`, the `version` in `.purlin/config.json` is changed from `0.10.0` to `0.10.1` and nothing else; all three parts of the fingerprint of `security` are as they were
- PROOF-91 (RULE-30): Beside the anchor `security`, the `run` command of the `tests` setting in `.purlin/config.json` is changed; all three parts of the fingerprint of `security` are as they were
- PROOF-80 (RULE-31): A new evidence file `.purlin/evidence/local/login.json` is written and committed; the fingerprint of the anchor `security` is the same as before
- PROOF-82 (RULE-31): A sign-off file `.purlin/evidence/package/1.0.0.signoffs/jane.json` is written and committed; the fingerprint of the anchor `security` is the same as before
- PROOF-83 (RULE-31): An evidence package `.purlin/evidence/package/1.0.0.json` is written and committed; the fingerprint of the anchor `security` is the same as before
- PROOF-84 (RULE-32): In a checkout with `core.autocrlf` set to `true`, whose text files git writes out with CRLF, the anchor `security`'s `code` part equals the sha256 over each tracked file's path and the blob id the commit holds for it, the records and the settings file aside @env(windows)
- PROOF-17 (RULE-11): Only `.purlin/evidence/ci/login.json` is written; loading the evidence of `login` reads the `ci` file, reads no `local` file, gives the paths `.purlin/evidence/local/login.json` and `.purlin/evidence/ci/login.json`, and gives no warning
- PROOF-18 (RULE-35): `.purlin/evidence/local/login.json` holds `{not json`; loading the evidence of `login` reads no `local` file and gives exactly one warning, `.purlin/evidence/local/login.json: evidence file ignored. It is not valid JSON. Run purlin:test login.`
- PROOF-52 (RULE-35): `.purlin/evidence/local/login.json` is well formed and its `schema` reads `purlin-evidence/1`; loading the evidence of `login` reads no `local` file and gives exactly one warning, `.purlin/evidence/local/login.json: evidence file ignored. It carries the schema "purlin-evidence/1", not purlin-evidence/2. Run purlin:test login.`
- PROOF-19 (RULE-35): `.purlin/evidence/ci/login.json` is written with its `source` reading `local`; loading the evidence of `login` reads no `ci` file and gives exactly one warning, `.purlin/evidence/ci/login.json: evidence file ignored. It names the source "local". Start the run that wrote it again.`
- PROOF-20 (RULE-14): The `local` file of `login` holds sections under `linux`, `macos` and `solaris`, and the `ci` file one under `windows`; the sections listed are exactly `local` `macos`, `local` `linux` and `ci` `windows`, in that order, and none is listed for `solaris`
- PROOF-21 (RULE-15): A `local` `macos` section of `login` stores the fingerprint of `login` taken now; checked against a fingerprint taken again, it reads current, with no part out of date
- PROOF-55 (RULE-15): A `local` `macos` section of `login` stores the fingerprint taken now, and `src/login.py` is then edited; checked against a fingerprint taken again, it reads out of date on exactly `code`
- PROOF-57 (RULE-15): A `local` `macos` section of `login` stores no fingerprint; checked against a fingerprint taken now, it reads out of date on `spec`, `code` and `tests`
- PROOF-22 (RULE-16): The `local` file holds an audit entry for RULE-1 with the hashes `r`, `p`, `t` and `c`, whose commit is not the repository's HEAD; asked for RULE-1 with `r`, `p`, `t` and `c`, the reader returns it, naming the source `local` and carrying that commit
- PROOF-58 (RULE-16): The `local` file holds an audit entry for RULE-1 with the hashes `r`, `p`, `t` and `c`; asked for RULE-1 with `r`, `p`, `t2` and `c`, the reader returns the entry as out of date on exactly `test`
- PROOF-86 (RULE-16): Both files hold an entry for RULE-1 with the hashes `r`, `p`, `t` and `c`: `local` reads `strong` at `2026-09-01T00:00:00Z` and `ci` reads `weak` at `2026-09-02T00:00:00Z`; asked for RULE-1 with those hashes, the reader returns the `weak` entry, naming the source `ci`; with the two times exchanged it returns the `strong` entry, naming `local`
- PROOF-87 (RULE-16): The `local` file holds an audit entry for RULE-1 with the hashes `r`, `p`, `t` and `c`; asked for RULE-1 with `r`, `p`, `t` and `c2`, the reader returns the entry as out of date on exactly `code`
- PROOF-63 (RULE-17): The `local` file of `login` holds a `macos` section dated `2026-09-01T00:00:00Z`, and the `ci` file a `linux` section dated `2026-09-03T00:00:00Z`; the newest section is `ci` `linux`
- PROOF-23 (RULE-17): Neither evidence file of `login` exists; the reader gives no newest section
- PROOF-24 (RULE-18): The `local` file of `login` holds a section and an audit entry, and the `ci` file holds `{not json`; the evidence is loaded, its sections are checked against a fingerprint taken now, and an audit entry and the newest section are asked for; afterwards `.purlin/evidence/` holds the same files with the same bytes, none added and none removed
- PROOF-28 (RULE-20): A section lists `PROOF-1` twice, `pass` with one test and `missing` with another; the reader gives `PROOF-1` the result `not run`
- PROOF-29 (RULE-20): A section lists `PROOF-1` twice, `missing` with one test and `fail` with another; the reader gives `PROOF-1` the result `fail`
- PROOF-25 (RULE-27): On a system that names itself `freebsd14`, the reader gives the machine it runs on as `linux`
- PROOF-75 (RULE-27): On Windows, with nothing simulated, the reader gives the machine it runs on as `windows` @env(windows)
- PROOF-92 (RULE-36): The proof of `login` ends `@ai(model-a)`; it is changed to end `@ai(model-a, model-b)`, and the fingerprint of `login` differs from the one taken before in `spec` alone
- PROOF-93 (RULE-36): The proof of `login` ends `@ai(model-a)`; it is changed to end `@ai(model-a, runs=5)`, and the fingerprint of `login` differs from the one taken before in `spec` alone
- PROOF-94 (RULE-36): The proof of `login` ends `@ai(model-a) @graded(grader-a)`; it is changed to end `@ai(model-a) @graded(grader-b)`, and the fingerprint of `login` differs from the one taken before in `spec` alone
- PROOF-95 (RULE-36): The line the `spec` part reads for the proof `POST /login; verify 200 @ai(model-a, model-b, runs=5) @graded(grader-a)` is `specs/auth/login.md PROOF-1 RULE-1 POST /login; verify 200 @slow @ai(model-a,model-b,runs=5) @graded(grader-a)`, and for the proof `POST /login; verify 200` it is `specs/auth/login.md PROOF-1 RULE-1 POST /login; verify 200`
- PROOF-96 (RULE-37): The settings hold `runs` `3` and are committed; `runs` is changed to `5`, and all three parts of the fingerprint of `login` equal the ones taken before
- PROOF-97 (RULE-37): A `local` section of `login` for this system names the commit whose settings hold `runs` `3` and stores the fingerprint taken there; `runs` is changed to `5`, and the section reads current, as does the same section stored with no `version` and its `tests` part as 0.10.4 took it
- PROOF-98 (RULE-38): Asked for `3` runs, a model holding the runs `pass`, `fail`, `pass` reads `failed`, one holding `pass`, `not run` reads `not run`, one holding `pass`, `pass` reads `not run`, and one holding `pass`, `pass`, `pass` reads `passed`
- PROOF-99 (RULE-38): A model holding the runs `pass`, `pass`, `pass` reads `passed` asked for `3` runs and `not run` asked for `5`
- PROOF-100 (RULE-39): A section lists `PROOF-1` with `result` `pass` and one model holding three runs that each read `pass`; read with `3` runs asked for `PROOF-1`, the reader gives `PROOF-1` the result `pass`, and read with `5` it gives `not run`
- PROOF-101 (RULE-39): A section lists `PROOF-1` with `result` `pass` and two models, the first holding three runs that read `pass`, the second the runs `pass`, `fail`, `pass`; read with `3` runs asked for `PROOF-1`, the reader gives `PROOF-1` the result `fail`
- PROOF-102 (RULE-40): A root feature scoped to `**/*.py` reaches no file under `components/`, and a commit changing `components/b/sub/src/gamma.py` leaves its `code` part as it was
- PROOF-103 (RULE-40): The root anchor's files hold `components/b/sub/src/gamma.py` and no file under a `.purlin/evidence/`; a commit changing `components/a/.purlin/evidence/local/alpha.json` leaves its `code` part as it was, and an edit to `components/a/src/alpha.py` changes it
- PROOF-104 (RULE-41): `components/a`'s feature `alpha` is scoped to `src/alpha.py, /libs/common/**`; a commit changing `libs/common/util.py` at the top changes its `code` part
- PROOF-105 (RULE-42): With a root feature scoped to `**/*.py`, an untracked `components/a/src/new.py` makes the root hold no untracked file and lists none for the feature, and an untracked `src/new.py` at the root is listed under its scope
- PROOF-106 (RULE-43): At the root of a repository of four projects `security`'s fingerprint holds `parts` keyed `.`, `components/a` and `components/b`, and its `code` equals the sha256 over those three lines; a project of one folder with an anchor holds no `parts`, and its anchor's `code` equals `fingerprint.project_hash`
- PROOF-107 (RULE-44): A commit changing `components/a/src/alpha.py` changes the part `components/a` and leaves `.` and `components/b` as they were; a commit adding `components/b/sub/.purlin/evidence/local/x.json` changes no part
- PROOF-108 (RULE-44): The part `components/b` of a clean tree reads `tree:` and 64 hex characters, and a commit changing `components/b/sub/src/gamma.py` changes it
- PROOF-109 (RULE-45): An uncommitted edit to `components/a/src/alpha.py` makes the part `components/a` a bare 64-character sha256; with the edit undone it equals the `tree:` part recorded before, and committing an edit gives a `tree:` part unlike the one recorded with the edit uncommitted
- PROOF-110 (RULE-46): After `--all --test --commit` at the root, a commit in `components/a` makes the root's `security` RULE-1 passed cell read `out of date` with the reasons exactly `out of date in a`, and a commit in `components/b` as well makes it `out of date in a and b`
- PROOF-111 (RULE-46): An edit committed to `src/integration.py` at the root makes the same cell read `out of date` with the reason `code changed since <sha7>`
- PROOF-112 (RULE-47): A section holding `reports` with one entry, `{"path": "out/core.xml", "sha256": "<64 hex>"}`, is read back with that entry
- PROOF-113 (RULE-48): The fingerprint of `login` taken now holds `version` 2; a section storing the same fingerprint without `version`, its `tests` the sha256 of the marker lines and the line `tests-setting <sha256 of the setting>`, reads current, and one storing the new `tests` part without `version` reads out of date on exactly `tests`
- PROOF-114 (RULE-48): Purlin's own tree at the commit 0.10.4 was signed at, its evidence written by 0.10.4 with no `version`, gives the status and the dashboard data 0.10.4's golden capture holds, but for the `carried_at` time of each kept result, 516 rules passing
- PROOF-115 (RULE-48): A `local` section of `login` written by 0.10.4, with no `version`; the `run` command of the `tests` setting is changed; the section reads out of date on `tests` until a run writes a section with `version` 2, after which a second change to `run` leaves it current
- PROOF-116 (RULE-49): A current `local` section of `login` lists `PROOF-1` passed and `PROOF-2` passed holding a `fingerprint` whose `code` differs from the one taken now; checked, `PROOF-1` reads from a current section and `PROOF-2` from one out of date on `code` alone
