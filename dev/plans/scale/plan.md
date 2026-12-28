# Purlin at scale: three changes

Status: planned, not started. Owner decisions settled 2026-12-26 (section 5). Written 2026-12-26 against `main` at `b0f401334`, version 0.10.4.
The handoff for the agent that builds it is [handoff.md](handoff.md). The spec drafts are in
[specs/](specs/).

## Why

A Purlin user built a large repository with it: 16 Purlin projects (a root and 15 children),
about 3,430 rules, 5,310 proofs, 1,300 marked test files and 3.9 MB of specs, with many
branches in flight at once. Their own review found three costs that Purlin causes and that
smaller projects never see:

1. **The evidence goes stale.** Their build gate already runs the marked tests as plain pytest
   suites. `purlin:test` would run them a second time, so nobody runs it. The evidence was
   three weeks old and the status read `3421 rules. 0 pass their tests`.
2. **Rule numbers collide.** Parallel branches take the same `RULE-n`, and the `> Highest-`
   lines conflict on every parallel addition. The team wrote a renumbering tool of their own
   and made 93 commits that only renumbered.
3. **The status is too slow for an agent.** `purlin_status.py` took 116 s, and one edit to a
   test command made every result out of date. There is no fast check of the links between
   proofs and markers that a push hook could run.

The three changes below remove those costs. **Each must leave every other kind of project
working as it does today**: a small single project, a nested project, Purlin itself, Windows,
AI proofs, regulated sign-off.

## The three changes, as designed after the deep dive

| | Change | New surface | Format change |
|---|---|---|---|
| A | Record results from the reports a build already wrote | `--from-report <path> ...` on `purlin:test` and `purlin_run.py --ci` | evidence 20 to 21, marker 7 to 8 |
| B | Rule numbers agents never think about: allocated safely, clashes shown in the status and fixed on the branch | `--against <ref>` on the status and `--links`; `renumber.py --all --against <ref>`, run by the skills | none |
| C | Fast status, a link check fit for a push hook, and settings edits that outdate nothing | `purlin:status --links`; the status itself is faster | evidence 21 (shared with A) |

The design changed in three places after reading the code. Each change is recorded under
"Elegance and simplicity" with what was rejected and why.

### A. Record results from the build's own reports

`purlin:test --from-report <path> [<path> ...]` and `purlin_run.py --ci --from-report <path>
[...]` read JUnit XML, TRX or `go test -json` reports that the project's own build wrote, tie
each case to its marked test with the tie a run already uses, and write the evidence. They
start no test.

The deep dive showed that today's tie depends on three things only the run knows: the files it
handed `{files}`, a report written fresh for this checkout, and a scan of the same tree.
The design keeps all three true instead of guessing:

- **Same checkout, same machine, now.** It runs in the checkout the build ran in, after the
  tests. The section's `commit` is `HEAD`, its machine and system are this host's, and the
  fingerprint is taken from this working tree. There is no `--at <sha>`: recording a report
  against a commit it did not run on would let a sign-off accept a result for code it never
  saw.
- **Each proof keeps its latest result** (owner, 2026-12-26). A report updates the proofs
  whose tests it holds. Every other proof keeps the result it had while that result is still
  current, and reads `out of date` once its spec, code or tests change, as any result does.
  Nothing waits for a whole feature. Today a run replaces this system's section whole and
  writes `not run` for a marked test the run did not cover, so intake writes the section by
  merging: the existing carry-forward (`evidence.carry_section`, the `carried` block) is the
  mechanism for the proofs the report does not hold, and the deep dive's two risks, passes
  turned into `missing` and results lost to a whole-section replace, do not arise.
- **Nothing new to configure.** The format is read from the file's content. The suite whose
  `files` patterns hold a tied file supplies its `cwd`, as a run does.
- **Uncommitted changes are recorded, not refused** (owner, 2026-12-26). Builds often touch
  tracked files. Intake does what `purlin:test` does: it records the results with `dirty`
  true, and the sign-off refuses such results as it does today. The report files given are
  left out of the dirty check.
- **A kept result shows its age.** Where a proof's result was carried from an earlier run,
  `purlin:status <spec>` shows `kept from <sha7>, <n> days`, from the section's own `at`.
- **Provenance.** The section records `reports`, each path and its sha256, so a reader can
  tell a result read from a report from one Purlin ran. Both count the same for the status and
  for the sign-off.

### B. Rule numbers that agents never have to think about

Purlin already has the repair: `scripts/spec/renumber.py`, run by `purlin:spec`. It resolves
add-only conflicts, moves the side not on the default branch, moves committed markers and
raises the `> Highest-` lines. The large repository still needed its own tool because the
repair works on one spec per run, only through an agent, after a stop to ask; decides which
side moves by the default branch's copy, so merging `main` into a feature branch can move
`main`'s line; picks the next number from this checkout alone, so a third branch collides
again; and runs only after git has stopped, while hosted merges never stop locally at all.

The design (owner, 2026-12-26) works inside the commands an agent already runs, in three
layers, with a check in CI behind them:

1. **A safe number when the rule is written.** Before it allocates, `purlin:spec` runs
   `git fetch` of the default branch, quietly and with a short timeout, skipped offline. A new
   rule or proof then takes one more than the highest number this spec has held in the working
   copy, on the default branch, and on every branch this clone has fetched. The skill's "Ids"
   section already reads `origin/main`; this widens it to every fetched branch. Most
   collisions never happen.
2. **A collision shows in the normal status.** On a branch, the status compares each number the
   branch added since its merge base with the default branch against that branch's copy, and
   names a collision in the warning shape: `login RULE-9: number taken on origin/main. Run
   purlin:spec login.` No flag. `--against <ref>` names another target.
3. **The branch's own collisions are fixed without a question.** When `purlin:spec` or
   `purlin:build` commits, it runs `renumber.py --all --against <default branch> --yes`: only
   lines this branch added move, above the highest number either side has held, with this
   branch's committed markers, and one line says what moved. There is nothing to decide, so it
   does not ask. It still stops and asks where both sides changed the same existing line.

**The backstop.** The pull request check runs
`purlin_status.py --links --against origin/<target>` and fails on a collision that got through.

After the branch is repaired and has merged its target in, the hosted merge has nothing to
resolve, and a branch that merges later repairs itself the same way, so collisions converge
instead of chaining. `> Highest-Rule:` and `> Highest-Proof:` stay; the spec format does not
change. The limit, stated in the docs: a clone that has not fetched lately can still pick a
number a pushed branch took; layer 2 or the backstop then names it.

### C. Fast status and a link check

- **C1, no repeated work.** One `held` scope around the whole of `sync_status`; each scope
  entry expanded once per feature; the fingerprint cache passed to `_read_evidence`; markers
  scanned once; `_pin_lines`, the online check of pulled anchors, once per status (D10).
  `setting_changed` goes with C4. The output is byte for
  byte what it was.
- **C2, fingerprints from one index read.** One `git ls-files -s` gives every clean file's blob
  id; only modified and untracked files are hashed. This gives the same hash as today's
  `hash-object` by construction, because a clean file's blob id is what `hash-object` returns.
- **C3, the blame cache.** `wording.stale_comments` runs `git blame` on every marked test file
  on every status. Its result is cached under `.purlin/runtime/cache/` keyed by `HEAD`, path and
  blob id. After a fast-forward of `HEAD` only the paths the diff touches are blamed again. The
  sign-off never reads the cache. `PURLIN_NO_CACHE=1` turns it off.
- **C4, a settings edit outdates nothing** (owner, 2026-12-26, option c). The fingerprint's
  `tests` part covers the marked test files alone, no longer the `tests` setting of
  `.purlin/config.json`. A result goes out of date only when its spec, its code or its tests
  change, and the sign-off reads it the same way: an edit to `.purlin/config.json` no longer
  ends results. The notice `.purlin/config.json: tests setting changed. Every result is out of
  date.` and `setting_changed`, which ran twice per status, go. A section written by 0.10.4 is
  still compared with the 0.10.4 rule, so the upgrade outdates nothing. The limit, stated in
  the docs: a command change that changes what the same test means, such as
  `DB=postgres pytest` for `DB=sqlite pytest`, keeps the old pass; run `purlin:test --clean`
  after one.
- **C5, `purlin:status --links`.** A static check with no fingerprint, no evidence and no
  history, reusing the checks that exist: a proof with no marked test, a marker naming no spec
  or no proof, a marker in this project naming a spec of another project, a number written
  twice, lines left from a merge conflict, an unnumbered rule line, a scope reaching into
  another project. One line per problem in the warning shape, then
  `Links: 3 problems in 42 specs and 1683 markers.`, exit 1 on any. A proof with no test yet
  is not a problem, since a spec comes before its code: one line counts them and the exit is
  unchanged. With `--against <ref>` only problems the branch added fail; the ones the merge
  base already held are one count line, so an old backlog never blocks a push. Purlin installs
  no hook:
  `scaffold` RULE-24 stands, and the docs show the one line to add to a project's own hook
  or CI.

## Phases

Each phase ends green: `bash dev/run_tests.sh`, the dashboard's suite, and
`purlin_run.py --test --commit` for the features it touched. Commit at the end of each phase
with the prefixes in `references/commit_conventions.md`.

| Phase | Work | Done when |
|---|---|---|
| 0 | Branch `scale-three`, venv. A generator `dev/large_project.py` for a repository of the large shape (16 projects, 3,400 rules, 5,300 proofs, 1,300 test files, 2,000 commits). Baseline timings of status cold, warm and after one edit, with a profile of where the time goes. Golden payload captures from 0.10.4 for the sample lab, the mcp fixture, Purlin itself and the large fixture | Timings and profile recorded in this file and reported to the owner |
| 1 | C1 and C2 | Golden payloads byte-identical; timings improved |
| 2 | C5, spec `links` | Timed on both; no history, network or evidence read |
| 3 | B, spec `links` RULE-11 onward and the `renumber` additions | The three collision walkthroughs below pass |
| 4 | A, spec `report_intake` and the evidence additions | The intake walkthroughs below pass, on pytest, vitest, jest, go and dotnet reports |
| 5 | C3 and C4, the `status_speed` spec and the evidence additions | Cached and uncached status equal over the change battery; a 0.10.4 evidence file still current after the upgrade; a `tests` setting edit outdates nothing |
| 6 | Docs, references, skills, release notes, the upgrade guide | The doc checks pass (`purlin_docs`, `purlin_agent`, `purlin_output`) |
| 7 | Adopter pass, audit, Windows | Every new proof strong or settled by the owner; `dev/windows_run.py` green |

Release, version bump to 0.11.0 and sign-off are the owner's, after phase 7.

Phase order: C1 and C2 first, because every later phase runs the status and they change no
behaviour. C5 before B, because B's check is a mode of C5. A before C4, because both bump the
evidence format and should share one bump. C3 and C4 last, because they carry the most risk
of a stale "passed".

## 1. Deep dive: what must not break

Every row is a case Purlin is used for today. The phase that could break it owns the proof
that it does not.

| Case | Risk | Guard |
|---|---|---|
| A small single project (one spec, vitest) | A new flag or message appears where none was | Nothing changes unless `--from-report`, `--links` or `--against` is passed. Golden payloads in phase 1. |
| Each test tool: pytest, vitest, jest, dotnet, go, sql, shell | Intake ties differently from a run | A reads reports with `reports.read_report` and `tie`, the code a run uses. An `exit` suite writes no report, so its proofs keep their results from `purlin:test`. jest-junit with its defaults does not tie: `supported_frameworks.md` names the settings, and a report where no case ties prints a line pointing there |
| pytest's default junit has no `file` attribute | Dotted class names resolve to the wrong file across projects | A case tied in two projects counts in neither and is named. The docs recommend `junit_family=xunit1` (adds `file`) for intake |
| Nested projects, `--all-projects`, root anchors with parts | A merged report ties a case to another project's file; an anchor's parts are not separable in a build's run | Each project ties only its own files. An anchor of a project with children is not recorded from reports and is named; `purlin:test --all` proves its parts as today |
| AI proofs (`@ai`, `@graded`) | A plain pytest run passes a test that only counts with model runs | `hold_ai_results` applies: an AI proof is never recorded from a report; it keeps its entry while current |
| `@manual`, `@slow`, `@env` | `@env` for another system filed as this host | Intake files the section under this host's system, the machine that ran the build. `@env` proofs for another system are written as a run writes them. A slow test the gate skipped keeps its result while current |
| Results kept per proof | A proof kept from an older run counts for code that changed since | A kept entry is carried only while the feature's fingerprint equals the one its result was taken at, the carry-forward rule that exists today |
| Sign-off and the evidence package | A result read from a report counts for code it did not run on | Same checkout and `HEAD` only; a dirty tree is recorded as `dirty` and the sign-off refuses it as today; `reports` provenance travels into the package (package format bump if the section is copied whole: check `package_format.md`) |
| Report files inside the project make the tree dirty | Sign-off refuses | The paths given to `--from-report` are left out of the dirty check, and nothing else is. A build that changed tracked files records `dirty` true, as `purlin:test` would |
| The skills renumber without asking | An agent's own lines move under it | Only lines the branch added since the merge base move; one line says what moved; a line both sides changed still stops and asks. A test comment not yet committed is named, not moved, as today |
| `purlin:spec` fetches | Offline, slow or credential-prompting remotes | Quiet, short timeout, `GIT_TERMINAL_PROMPT=0`, skipped on any failure, never fatal |
| The `ci/` folder's meaning | Its sections today list only `@env` proofs | Evidence format 21 says a `ci/` section holds what that run ran or read. The reader is unchanged: it already reads every proof a section lists |
| The dashboard, schema 21 | A changed payload | No payload key changes. If a run's detail shows `read from reports`, that is an optional key and the dashboard schema bumps with it in the dashboard project |
| The MCP `sync_status` text and the terminal table | Different output after C1 to C3 | Golden captures; cached equals uncached |
| Windows (CRLF, `\` paths, file locks) | C2's blob ids differ from `hash-object` where filters apply; a cache keyed on raw bytes misses an `autocrlf` change | C2 uses the index's blob id only for files git reports clean, which is the same value. The cache key includes the blob id, not bytes or mtimes. Phase 7 runs `dev/windows_run.py` |
| A shallow CI clone | `--against` needs the merge base | `--against` with no merge base prints `<ref>: no merge base in this clone. Fetch more history: git fetch --deepen 200.` and exits 1 |
| No remote, or `origin/HEAD` unset | Which side moves is guessed | `--against <ref>` names the ref, so nothing is guessed. Without it the renumber works as today |
| Rebase, cherry-pick | Markers added in uncommitted replays are not moved | Unchanged from today; the docs say to renumber after the rebase, when everything is committed |
| A remote anchor | Its source renumbers and consumers' markers drift | Unchanged; `purlin:anchor sync` and drift already name it |
| Purlin's own policy: no hooks | A push-hook feature installs one | Nothing is installed. `scaffold` RULE-24 and `update` RULE-9 stand |
| 0.9.5 projects not upgraded | New modes run on an old layout | Every new mode stops as runs do today (`run_script` RULE-103) |
| Evidence written by 0.10.4 | C4 changes the `tests` hash and outdates everything | A section without the new fingerprint version is compared with the 0.10.4 rule. Golden 0.10.4 evidence is current after the upgrade |
| A test command whose change alters what a test means | C4 keeps an old pass | Stated as a limit in `evidence_and_signoff.md` and `running-and-evidence.md`, with `purlin:test --clean` as the answer. `runs` and the other keys never were in the status fingerprint; the sign-off stops treating a `.purlin/config.json` edit as ending results, so the two agree |
| `PURLIN_NO_CACHE`, a deleted `.purlin/runtime/` | The cache is required for correctness | The cache is only a speed-up: deleting it changes no output |

## 2. Elegance, simplicity and developer UX

**What was rejected, and why.**

| Rejected | Why | Instead |
|---|---|---|
| Hash ids, `RULE-a3f9` | Every project pays in readability, citation and agent copying for a problem only parallel repositories have | Keep numbers; repair on the branch |
| A git merge driver | It sees one file, so it cannot move markers. Hosted merges never run it. Its path in `.git/config` goes stale on a plugin upgrade, and a crash silently drops the other side | Repair before the merge with `--against` |
| Dropping `> Highest-` lines | Deriving the highest number from history fails on shallow and squash-imported clones | Keep them; `--against` takes the higher of both sides |
| `--from-report --at <sha>` | Records a result for a commit it did not run on, which a sign-off would accept | Same checkout and `HEAD` only |
| Waiting for a feature's whole set of tests | Purlin records what passed; making a push build's results wait for the nightly run adds a rule to explain and a delay to every status | Each proof keeps its latest result; the merge uses carry-forward |
| Narrowing settings invalidation to one suite | More logic, a second rule for the sign-off, and the command rarely changes what a test proves | The settings leave the fingerprint (C4) |
| A third evidence folder | A new concept every reader, doc and sign-off must learn | `local/` and `ci/` keep their meaning: where the run happened |
| A persistent fingerprint cache | A wrong key gives a stale `passed` | C2 reads git's own index, which is already a content cache, and only blame results are cached |
| Evidence outside git | Committed evidence is what the sign-off and the package read | Intake makes the evidence cheap to keep current |
| Temporary ids on a branch, numbered by a bot after the merge | The bot commits to `main`, markers change after the merge, and results are recorded against another commit | Safe allocation, the status, and the skills' repair on the branch |
| Asking before moving the branch's own lines | Nothing to decide, and a question stalls an agent working alone | Move them, print one line; ask only where both sides changed one line |
| Installing a push hook | Purlin's rule is that it runs nothing at commit or push | A command the project adds to its own hook or CI |

**The UX bar every new output meets.**

- One flag per change. No new command name, no new config key.
- Every line is in the warning shape of `references/writing_style.md`, and names the command
  that fixes it.
- A mode that writes nothing says so. A mode that records nothing for a feature says why, in
  one line.
- Numbers exact: `Updated 212 proofs of 38 features from 3 reports.`
- The fast path is the default path. A developer who never passes a new flag sees only a
  faster status.

**The developer's day, after the change.**

- Build: `pytest ... --junitxml=out/core.xml`, then `purlin_run.py --ci --from-report out/`.
  The evidence is an ordinary file: it reaches git when the job's own script commits it
  (`--commit` is a shortcut), as for any file a build writes. A build that throws its
  working copy away loses it. The docs say so in one line; Purlin enforces nothing.
- Pull request check: `purlin_status.py --links --against origin/<target>`.
- Collisions: nothing to do. `purlin:spec` picks safe numbers, the status names any clash, and
  the skills fix the branch's own when they commit.
- An agent asks for the status as often as it likes.

## 3. Docs, references, release notes and migration

Each file below changes in the phase that changes its behaviour, never in a docs-only pass at the
end. Phase 6 checks the whole set against the code.

**Format references, bumped in the same commit as the code** (CLAUDE.md, "Format reference
versioning"):

| File | Bump | What |
|---|---|---|
| `references/formats/evidence_format.md` | 20 to 21 | `reports` on a section; a `ci/` section holds what its run ran or read; proofs carried within a section; the `tests` part without the setting, and the fingerprint `version` |
| `references/formats/marker_format.md` | 7 to 8 | Reading a report a build wrote: format detection, which proofs a report updates, the `cwd` lead |
| `references/formats/package_format.md` | check | Bump if the package copies sections whole and so carries `reports` |
| `references/formats/spec_format.md` | none | No change to the spec |

**References**: `purlin_commands.md` (the new flags, what each writes), `evidence_and_signoff.md`
(a result read from a report counts, and where it records; a settings edit ends no result, and its limit),
`supported_frameworks.md` (per tool, the report settings intake needs), `drift_criteria.md`
(collisions against a target), `projects.md` (intake and links across projects),
`glossary.md` (one term: "recorded from a report"), `review_criteria.md` (the audit still runs
tests itself, so a project audited needs runnable suites).

**Skills**: `skills/test/SKILL.md` (`--from-report`), `skills/spec/SKILL.md` (Renumbering with
`--all` and `--against`), `skills/status/SKILL.md` (`--links`), `skills/drift/SKILL.md` (point
at `--against`). Each stays within the one-home rule: the syntax lives in `purlin_commands.md`.

**Docs**: `docs/running-and-evidence.md` gains "Your build already ran the tests";
`docs/working-together.md` rewrites the collision row of "Three things can collide" (picked
safely, shown in the status, fixed on the branch by the skills, checked in CI);
`docs/monorepos.md` rewrites "Sparse checkouts and big repos" as "Big repositories", with
intake, links and the timings; `docs/upgrading.md` gains the 0.11.0 section below.

**RELEASE_NOTES.md**: a `v0.11.0` entry in the shape of `v0.10.4`: a summary paragraph,
"Your build's reports become evidence", "Number collisions repaired before the merge", "A fast
status and a link check", "Commands added", "Formats" (the table of bumps), and "Upgrading".

**Migration guidance for `docs/upgrading.md`:**

- **Nothing is required.** Run `purlin:init --update` as for any release. Evidence written by
  0.10.4 stays current; the status is faster and reads the same.
- **A settings edit no longer makes results out of date.** After changing a test command in a
  way that changes what a test checks, run `purlin:test --clean`.
- **A number written twice fails only its own rule** until `purlin:spec` renumbers it.
- **If your build already runs the marked tests**, add one step after them:
  `purlin_run.py --ci --from-report <report folder>`, and commit the evidence where your
  build keeps its work. For pytest set
  `junit_family=xunit1`; for jest set the four `JEST_JUNIT_*` variables
  `supported_frameworks.md` lists.
- **If you renumber by hand or with your own tool**, add
  `purlin_status.py --links --against origin/<target>` to your pull request check, and replace
  the tool with `purlin:spec --renumber --against origin/<target>`.
- **If you had a push hook of your own that checks ids**, replace its body with
  `purlin_status.py --links`.

## 4. Adopter pass

Walk each change as an agent and a developer adopting it, before calling a phase done.

**The large repository.**

- The gate runs only the `core` and `affected` suites. Their proofs update; every other proof
  keeps its result until its code or tests change.
- The gate runs on merge commits a pull request built, which are not on `main`. Evidence
  recorded there is kept only if that job commits it somewhere that is kept. The docs say so.
- 15 children: `--from-report` with `--all-projects` takes one report folder for all of them.
- 93 renumber commits become one `--against` repair per branch, at merge time.

**A small project.** Sees nothing new. The status is faster.

**Purlin itself.** Its own suites run through `purlin_run.py`, so intake is not needed. It
adopts `--links` in `dev/run_tests.sh` as a first step, which dogfoods C5.

**Friction to check during the build** (each gets an answer in the docs or a message):

1. A report path inside the project that git does not ignore. Answered: it is left out of the
   dirty check, and the message after recording suggests ignoring it.
2. A build that runs tests from the repository top for a child with no `cwd`. Answered by the
   `cwd` lead; if no case ties, the line names `cwd`.
3. `--against origin/main` with a stale fetch. The line prints the age of the ref, as drift
   does.
4. Intake when the tree is dirty from the build's own generated files. It records with
   `dirty` true and prints the first 5 paths and the count, naming that a sign-off will not
   take these results.

## Walkthroughs

Each is run by hand in a scratch repository at the end of its phase, with the output pasted
into the phase's commit message or this file. They are what the proofs prove, seen as a user
sees them.

**Collisions (phase 3).**

0. `feature` is pushed with `login RULE-9`. On `other`, after a fetch, `purlin:spec login`
   adds a rule and gives it `RULE-10`: no collision happens.
1. `main` and `feature` each add `login RULE-9` and a marked test. On `feature`,
   `purlin:status` names it with no flag; the next `purlin:build` commit moves `feature`'s rule
   to `RULE-10` with its marker and prints one line; `git merge main` then completes with no
   conflict in the spec.
2. The same, after `git merge main` already stopped on the spec: the renumber resolves the
   conflict and moves `feature`'s line, though it is the earlier line in the file.
3. Three branches each add `RULE-9`. The first merges; the second repairs against `main` and
   merges; the third repairs against `main` and takes `RULE-11`, with no second collision.

**Intake (phase 4).**

1. The sample lab: `pytest --junitxml=out/r.xml`, then `purlin:test --from-report out/r.xml`.
   The status equals the status after `purlin:test --all`.
2. The same with one test deselected: every other proof updates, and the deselected test's proof
   keeps its earlier result; after an edit to its code it reads `out of date`.
3. A nested fixture, report written from the top folder: `--all-projects --from-report out/`
   records each child.
4. vitest, jest (with and without the settings), go and dotnet fixtures.
5. A dirty tree: recorded with `dirty` true, and `purlin:sign --show` refuses those results.
6. `--ci --from-report out/ --commit`, then `purlin:sign --show`: the package names the
   reports.

## 5. Owner decisions

Settled with the owner on 2026-12-26; D14 to D20 on 2026-12-27, after phase 0.

| | Decision | Answer |
|---|---|---|
| D1 | Version | 0.11.0: new commands and format changes |
| D2 | What a report updates | Each proof keeps its latest result; a report updates the proofs it holds, the rest keep theirs while current |
| D3 | A `.purlin/config.json` edit | Outdates nothing, in the status and at the sign-off (C4, option c) |
| D4 | A number written twice | Only the rule it touches reads `failed`; conflict lines still fail the whole spec; a run still exits 1 |
| D5 | Speed | No fixed targets: as short as possible while keeping every Purlin result. Measure, profile, report each gain |
| D6 | Who commits the evidence | Not Purlin's concern: it is a file, committed when the project commits. One line in the docs for build servers |
| D7 | The plan files | Kept local, not committed, until the plan is final |
| D8 | A proof with no test in `--links` | Not a problem: counted on one line, no failure. Breakage fails: a marker naming nothing, a number twice, a marker on another project's spec, conflict lines |
| D9 | Old problems under `--links --against <ref>` | Only problems the branch added fail; the merge base's are one count line. Without `--against`, every problem fails |
| D10 | The online check of pulled anchors in the status | Kept in the status, run once per status instead of twice |
| D11 | Numbering | Three layers in the commands agents run: safe allocation after a fetch, clashes in the plain status, the branch's own clashes fixed without asking. `--links --against` is the CI backstop |
| D12 | Intake on a dirty tree | Recorded with `dirty` true, as `purlin:test` does; the sign-off refuses it |
| D13 | Carried results | Show their age: `kept from <sha7>, <n> days` |
| D14 | Repeated work found in phase 0 | Fix all three in C1: inherited anchors built once, sign-offs read once, and a child naming a shared path reused while the shared files are unchanged |
| D15 | The speed rules | `status_speed` RULE-8 and `links` RULE-11 report the times with no pass mark; `PURLIN_NO_CACHE` also turns off a root's reuse of its children's summaries |
| D16 | Checking Purlin itself after 0.11.0 | Run 0.10.4's code from a worktree of `signed/0.10.4` and the new code on the same checkout, and compare |
| D17 | The company domain in committed files | Remove it everywhere before committing the goldens: the dashboard spec, its tests and the dev fixtures |
| D18 | `status_speed` RULE-2 and C4 | Fingerprints match 0.10.4 except the `tests` setting line C4 removes; reword RULE-2 through purlin:spec at phase 5 |
| D19 | The sign-off check on every status | Kept between statuses in the phase 5 cache, dropped when HEAD or the tags change |
| D21 | Timing rules | None in any spec: `links` RULE-11 and `status_speed`'s timing are dropped; times are recorded here. `links` renumbered (fresh spec): the collision rules are RULE-11 to RULE-18, and the link check uses the status's own wording |
| D22 | `purlin_agent` RULE-28 | A skill's 40-word growth budget counts from 0.10.4 (`b0f401334`), not 0.10.3: the status skill had used all 40 |
| D20 | Between phases | Report at the end of each phase, then go on without waiting; stop only for spec questions or problems |

## 6. Timings

Filled in during phase 0 and at the end of phases 1, 2 and 5. There are no targets (D5): each
phase reports what it gained and where the time still goes.

Wall clock of `purlin_status.py`, one process per status, the median of 3, on an Apple M5 Max
with nothing else running, at `b0f401334`. Cold: every `.purlin/runtime/` and dashboard page
removed. Warm: the same status again. After one test file edit: one marked test file appended to,
not committed. The large fixture is `python3 dev/large_project.py OUT` at scale 1: 16 projects,
384 specs, 3,400 rules, 5,300 proofs, 1,300 marked test files, 3.9 MB of specs, 2,000 commits
before the setup and evidence commits. Its edit is in `services/billing`.

| | Cold | Warm, no change | After one test file edit | `--links` |
|---|---|---|---|---|
| Purlin itself, 0.10.4 | 14.2 s | 14.3 s | 14.2 s | n/a |
| Large fixture root, 0.10.4 | 31.4 s (45.1 s the first time, file cache cold) | 3.6 s | 6.0 s | n/a |
| Large fixture, one child (`services/billing`), 0.10.4 | 3.1 s | 3.1 s | 3.1 s | n/a |
| Purlin itself, phase 1 | 7.1 s | 5.1 s | 5.1 s | n/a |
| Large fixture root, phase 1 | 16.4 s | 2.3 s | 3.4 s | n/a |
| Large fixture, one child, phase 1 | 1.6 s | 1.6 s | 1.5 s | n/a |
| Phase 2, `--links` | | | | Purlin, both projects: 0.9 s; large fixture, all 16 projects: 1.3 s |

Phase 1 (C1, C2 and D14): one `git ls-files -s -v` and one `git ls-files -m` per checkout give
every clean file's blob id; each scope entry, the markers, each version's sign-offs, the pin check
and the settings check are read once per status, inside a new `projects.snapshot` scope around
`sync_status` and `build_payload` (narrower than `held`, which covers a whole run that commits
between statuses); an ancestor's anchors are read without blaming its test files; a child naming a
shared path is reused while the files it reaches are unchanged. Purlin itself is warm at 5.1 s
because the dashboard is no longer rebuilt. What remains is mostly `git blame` (C3, phase 5) and
the sign-off check of every signed version (`hand_notes` reads each version's sign-offs once,
and each verifies its commit's signature). The golden captures match for all four cases.
| After phase 2 | | | | |
| After phase 5 | | | | |

### Where the time goes at 0.10.4

From `cProfile` of one status per phase, with every subprocess timed. Shares are of the
status's wall time; they overlap, since one function calls another.

**What caches exist today.** A project's own payload is built on every status: nothing is
reused, so cold, warm and edited read the same for a project with no children. A root reuses
each child's `.purlin/runtime/summary.json` while the child's key holds (`nested.cache_key`),
which is why the large root's warm status is a ninth of its cold one. A child whose spec names a
shared path (`/<path>`) is never reused, so it is built on every status of its root.

**Large fixture root, cold (33.6 s profiled).** 3,853 subprocesses.

- Building the 15 children's payloads: 27.6 s (82%).
- `fingerprint`, 388 calls: 11.2 s (33%). Inside it `expand_scope` runs 1,152 times, three per
  feature, one `git ls-files` each: 10.2 s (30%); `blob_ids`, 776 `git hash-object` calls:
  6.9 s (21%).
- `wording.stale_comments`: 5.7 s (17%) of wall time for 1,389 `git blame` calls, 38.0 s of
  process time run in parallel.
- `incomplete_reason` and `not_written_lines`, a fourth and fifth `expand_scope` pass: 3.4 s each.
- `report_data.refresh` 1.6 s, `facts.records_only_since` 1.2 s, `specs.scan_specs` 1.2 s
  (66 calls), `markers.scan` 1.0 s (34 calls, twice per project), `setting_changed` 0.7 s
  (17 calls), `_pin_lines` 0.3 s (17 calls, 2 `git ls-remote` to a local bare repository).

**Large fixture root, warm (3.7 s).** 379 subprocesses. The root's own 24 specs: `fingerprint`
1.1 s, `stale_comments` 0.3 s; the 15 child keys 0.8 s; the inherited anchors' parts 0.4 s;
`_update_pending` 0.25 s.

**Large fixture, one child (3.7 s profiled).** 385 subprocesses, the same on every status.
`fingerprint` 1.0 s; `stale_comments` 0.7 s, run twice: once for the child and once for the
root, because the inherited anchors are built with a whole `_entries` pass over the root
(`payload.anchor_entries`, 0.8 s), which blames the root's 86 test files as well.

**Purlin itself (16.2 s profiled).** 903 subprocesses, 12.0 s of them. Every status is cold.

- The dashboard child is rebuilt on every status, its spec naming a shared path: 5.2 s (32%).
  Within it, the inherited anchors: a second whole `_entries` pass over the root, 3.4 s.
- Reading the sign-offs: `signatures.load_signoffs`, 13 calls, 4.1 s (26%), of which
  `hand_notes` makes 11 calls, 3.6 s. Each call reads every committed package again.
- `expand_scope`, 129 calls, 3.9 s (24%): Purlin's scopes are long lists.
- `stale_comments` 2.5 s (15%), 110 `git blame`; `fingerprint` 2.2 s; `markers.scan` 1.2 s
  (6 calls); `_update_pending`, the 0.9.5 migration check, 0.8 s.

### What this says about the plan

- C1 and C2 reach the largest cost on the large fixture: `expand_scope` and `blob_ids` are about
  half of a cold status. C3 reaches the `git blame` share, 15 to 18%.
- Three repeated costs the plan does not list: the inherited anchors built by a second whole
  `_entries` pass in every child; the sign-offs read 13 times per status in a signed project;
  and a child naming a shared path rebuilt on every status of its root.
- The large fixture does not reach the reported 116 s. Its test files are small and its children
  name no shared path. A repository whose children name shared paths pays the cold figure, 31 s
  here, on every status.
