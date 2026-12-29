# Evidence and sign-off

Purlin keeps two things: the evidence of what the tests saw, and the sign-off a person adds over
it. Everything else it prints is information. This page is the one home of the two facts, of
which evidence counts for a sign-off, of when a sign-off counts and of what `signed/<version>`
means. A skill, a doc or a script that needs one of them links here rather than restating it.

Purlin creates evidence and enforces no policy: it does not decide who may sign, and nothing in
it stops a commit, a push or a merge.

## The two facts

Every surface shows the same two facts: the status's opening lines, the dashboard's first two boxes and
the evidence package.

```
Purlin status: examplelab, plugin <version>
Tests: not met
Sign-off: signed 0.1.0, 4 commits since
```

**The tests** read `met` when every rule passes its tests on the committed evidence, and
`not met` while any kind of work that blocks is left, as the table under "What is left to do"
marks. A rule checked by hand alone reads `checked at sign-off`, is counted under no kind of
work and never stops the tests reading `met`.

**The sign-off** reads one of three things, for the newest version whose sign-off counts, found
by its `signed/*` tag on `HEAD` or an ancestor of it, or by its sign-off files where this
checkout holds no such tag:

| It reads | When |
|----------|------|
| `signed 0.1.0 at a1b2c3d` | the tag's commit is this code: every commit since it changes only Purlin's own records under `.purlin/evidence/` and `.purlin/runtime/` |
| `signed 0.1.0, 4 commits since` | the code has changed since the tag, by that many commits; for one, `1 commit since` |
| `not signed` | no version has a sign-off that counts |

Neither fact is a bar a rule clears, and no setting changes what either means. Any project may
run `purlin:sign` whenever it chooses.

**Over the project's folder.** "The code has changed" means a commit changed a file in the
project's folder, the folders of the projects below it included, other than Purlin's records
under `.purlin/evidence/` and `.purlin/runtime/` at any depth. A change to `.purlin/config.json`,
any key of it, is a change to the code. So is a commit changing a file a shared scope entry of
the project, `/<path>` in a spec's `> Scope:`, reaches, though the file lies outside the folder.
Any other commit that changes only files outside the folder, a sibling project's among them, is
no commit since, and is not counted.

**Every rule has two cells.** The passed cell says whether every test tied to the rule ran and
passed, and the strong cell says what the audit found; `references/glossary.md` lists the words
each can read. A rule that passes with a proof a model grades reads `graded`, not `passed`, and
counts as passing everywhere. The passed cell lists one platform per system a current section
covers, and reads `partial` where two of them disagree. Nothing waits on the strong cell.

## What is left to do

The terminal, the dashboard and the evidence package say what is left the same way, with the
summary and `Left to do`:

```
40 rules. 35 pass their tests. The audit found 30 of 35 rules strong (85%): 30 strong, 2 weak, 3 spot-checked.
Left to do:
  3 rules to fix: purlin:build
  2 rules to write a test for: purlin:build
  2 rules to strengthen: purlin:build
```

**The summary** is `<N> rules. <p> pass their tests.`, where `p` counts the rules whose passed
cell reads `passed` or `graded`. Where one reads `graded` the sentence says how many:
`40 rules. 40 pass their tests, 6 of them graded by an AI.`, or `1 of them graded by an AI.`
Where a rule that passes holds a proof with a pass bar it adds `, 2 of them at a pass bar.`
Where a rule's passed cell reads `checked at sign-off`,
` 1 is checked at sign-off.` follows, or ` <h> are checked at sign-off.` for more than one:
`10 rules. 9 pass their tests. 1 is checked at sign-off.` Where the audit has read a
rule that passes, ` The audit found <s> of <a> rules strong (<n>%): <s> strong` follows, `a`
counting the rules that pass their tests, have a tested proof and are not an anchor's, read by
the audit or not, then
`, <n> weak`, `, <n> spot-checked`, `, <n> out of date` and `, <n> not audited`, each only where
it is not zero. Those counts take in an anchor's rules. Where `a` counts no rule, the part is
` The audit found <counts>.`, as `The audit found 8 spot-checked.` A rule is counted once, under
the spec that owns it.

**`Left to do`** lists only work. It gives each rule at most one kind, the first that applies, in
this order. A line carries a count and a command and names no rule; a run names each rule where it
reports the problem. A kind at zero is left out, and the first line is the next step.

| Kind | When it applies | The line | Command | Stops the tests being met |
|------|-----------------|----------|---------|---------------------------|
| `to_repair` | the rule's own number, or the number of a proof naming it, is written twice, so that rule reads `failed`; or its spec holds a line left from a merge conflict, or carries an `@ai` or `@graded` tag that names no model, a model's name that cannot be read or a `@graded` with no `@ai` (`references/formats/spec_format.md`, "The AI tags"), so every rule of it reads `failed`; the line counts specs, one written twice included whatever its rules read | `<n> specs to repair` | `purlin:spec` | yes |
| `to_move` | this branch added a number that the branch it joins took or retired (`references/drift_criteria.md`, "Numbers another branch took"); the line counts numbers. The status offers no sign-off while one is left | `<n> numbers to move` | `purlin:spec` | no |
| `no_proof` | the rule's tests pass and no proof line names it | `<n> rules to write a proof for` | `purlin:spec` | no |
| `to_correct` | a comment above a test names nothing a spec has, names a rule that has proofs, or names a proof whose old wording another proof now holds; the line counts comments | `<n> test comments to correct` | `purlin:build` | yes |
| `to_correct` | the proof of a test was reworded after the test was last changed; the line counts tests. It clears once the test changes or a commit says it was read (`references/commit_conventions.md`, "Tests read") | `<n> tests not read against their reworded proofs` | `purlin:build` | yes |
| `to_fix` | the passed cell reads `failed` or `partial` | `<n> rules to fix` | `purlin:build` | yes |
| `no_test` | the passed cell reads `no test`: a proof of the rule has no test, or the rule has no proof and no test, with the reason `no proof written` | `<n> rules to write a test for` | `purlin:build` | yes |
| `to_test` | the passed cell reads `not run` or `out of date`, and this machine can run it | `<n> rules to test` | `purlin:test` | yes |
| `to_run_slow` | a proof tagged `@slow` reads `not run`: no run that starts its test has answered for the spec, code and tests as they stand; the line counts proofs, and a rule that waits for such proofs alone is counted here and not under `to_test`. An AI proof, one tagged `@ai`, is a slow proof, and one no run has tried on any model is counted here | `<n> slow proofs to run` | `purlin:test --all` | yes |
| `to_test_model` | an AI proof a run has tried holds no counting result on a model its tag names: no entry for the model, a model run that is `not run`, or fewer model runs than are asked now; one line per model, a rule counted on each model it waits for | `<n> rules to test on <model>` | `purlin:test --all` | yes |
| `to_test_remote` | the passed cell reads `not run` for a system this machine is not | `<n> rules to test on <systems>` | `run purlin:test on <systems>` | yes |
| `to_commit` | a feature's results are written and not committed, once no other work stops the tests being met; the line counts features | `<n> features whose results are not committed` | `purlin:test --commit` | yes |
| `to_strengthen` | the strong cell reads `weak` | `<n> rules to strengthen` | `purlin:build` | no |

A hand check adds no kind: a person looks at it in the sign-off walk. A count of 1 reads
`1 spec to repair`, `1 rule to fix`, `1 test comment to correct`,
`1 feature whose results are not committed`, `1 rule to test on claude-opus-5-5`, and so on. The systems read `Linux/Unix`, `macOS`
and `Windows`, in that order, joined by `, ` and ` and `.

`run purlin:test on <systems>` is an instruction, not a command line: no command takes a system.
It is met by `purlin:test` on a machine of that system, or by the project's own run there
("A run on another system", below).

**When the tests are met, no number is left to move and this code is not signed**, the status ends on one line:
`Every rule passes its tests on the committed evidence. Optional: sign this version with purlin:sign`.
A sign-off is optional. Nothing waits on it, and a project that never signs still reads
`Tests: met`.

**Where `purlin:sign` would refuse those results as they stand**, that line names the run to
make first. For a result not recorded on this version of the code, one whose section names a
commit after which a commit changes a file outside Purlin's records under `.purlin/evidence/` and
`.purlin/runtime/`, it reads
`Every rule passes its tests on the committed evidence. Before a sign-off, run purlin:test --all --commit: a sign-off counts only results recorded on this version of the code.`
For a result from a project's own run on another system the command reads
`purlin:test on <systems>`. After the run named, the line says why instead where the reason is
another:

| Why | How the line ends |
|-----|-------------------|
| another command of the `tests` setting now runs the tests | `the test command changed since these results were taken.` |
| a report gave a result and its environment is not recorded in full | `a sign-off counts no result from a report whose time, machine or person is not recorded.` |
| it was taken while files were changed and not committed | `a sign-off counts only results taken with nothing uncommitted.` |

## Which evidence counts

**The evidence is one file per feature per source.** `purlin:test` runs the marked tests and
writes this system's section of `.purlin/evidence/local/<feature>.json`. `purlin:audit` runs the
tests and writes the same section plus what the audit found, under `audit`, into the same file.
Neither commits unless you add `--commit`, which makes two commits under your own identity: first
the specs, the marked tests and the settings the results describe, then the evidence, naming the
first (`references/commit_conventions.md`). Neither ever pushes. A run on another system writes
its own section under `.purlin/evidence/ci/` and commits it with `--commit`. A teammate reads
the files on the git host without running anything.

**The folder is the source.** A file's own `source` field must say the same word as the folder it
sits in, and a file where the two disagree is ignored with one warning naming it. Both sources
count: `ci`, written by a project's own run on another system, and `local`, written by
`purlin:test` and `purlin:audit` on anyone's machine.

**A result counts wherever it ran, and records where.** Each section names the commit of the code
it describes, who ran it, as git's email, and the machine, which is the host's name under both
sources.

**For the status**, a section counts while its fingerprint, over the spec, the code the spec's
`> Scope:` covers and the tests, is the one taken now. A pass that is not current makes the passed
cell read `out of date`, naming what changed, and the next run clears it. An anchor's code is
every file of the project but Purlin's own records under `.purlin/evidence/`, so any other change
to the project makes its results out of date. In a project with children an anchor's code is
taken part by part, one part per child's folder: a commit in one child makes the cell read
`out of date in <name>`, and that child's `purlin:test --all` proves its part again
(`references/projects.md`, "Anchors across projects").

**Code no spec covers.** Once a file of code that no spec's `> Scope:` reaches has changed since a
result was taken, the result reads `out of date` and no run carries it: such a file could break any
feature. One line of the status names the file. `references/formats/evidence_format.md`, "Code no
spec covers", says which files count.

**A settings edit ends no result.** A change to `.purlin/config.json`, a test command in its `tests`
setting included, leaves every result current: a result goes out of date only when its spec, its
code, its tests or code no spec covers change. A sign-off asks more. It never rests on results an older command produced:
where the command that runs a feature's tests has changed, such as `DB=postgres pytest` for
`DB=sqlite pytest`, `purlin:test --all` runs that feature again and `purlin:sign` refuses the old
result. Renaming a suite, reordering its keys or adding a suite for other tests changes no command.
The limit: a script the command calls, or a variable set outside the setting, is not read. Run
`purlin:test --clean` after changing one. A section written by Purlin 0.10.4 is compared as 0.10.4
compared it, so the upgrade puts no result out of date.

**For a sign-off**, a result counts only when it is recorded on this exact version of the code: its
section is current, the run saw no uncommitted change, the feature's tests are still run by the
command that took it, where a report gave it the evidence names its whole environment, and every
commit from the section's commit to `HEAD` changes only Purlin's records under `.purlin/evidence/` and
`.purlin/runtime/`, or `.purlin/config.json`, which ends no result. A change to `.purlin/config.json` still puts a sign-off itself out of date, as "The two
facts" says. A result from a run on another system counts on the same terms. Where one does not,
`purlin:sign` refuses and names the run that records it: `purlin:test --all --commit` for this
machine's results, and `purlin:test on <System>` for another system's, the same instruction as in
`Left to do`. A project tested in part is refused, so a tag always covers the whole project.

**`purlin:test --all --commit` runs what changed and carries the rest forward.** It runs each
feature whose spec, code or tests changed since its results were taken, each feature whose tests are
now run by another command, each feature whose results are not all passes, each one with a result from
a report that holds no time of its own, and every anchor. Every other feature it carries forward: its results are recorded again on this commit, each marked
`carried` with the commit, the time, the machine and the person of the run that took it, and none of
its tests run. A result from another system is carried the same way, from whichever machine took it,
and so is a slow proof's. A carried result counts for a sign-off like one taken now, and the
evidence, the package, the status, the dashboard and the sign-off walk say which commit it was taken
at. `purlin:test --clean` runs every test and carries nothing. A plain `purlin:test` that leaves a
slow proof's test out carries its result the same way while nothing its spec covers and no command
that runs it changed. `references/formats/evidence_format.md`, "Carried forward", gives the test a
section must meet.

**A result recorded from a report counts, and the signer is told it is one.** `purlin:test
--from-report <path> [<path> ...]` and `scripts/run/purlin_run.py --ci --from-report <path>`
read the reports the project's own build already wrote, JUnit XML, TRX or `go test -json`, and
start no test. The first writes a section of `local/`, the second one of `ci/`, and both count
for the status and for a sign-off. Every path of one call is read together, so reports of
several suites, machines or systems make one record.

**A report may come from another machine.** After its path, `--machine <name>` and `--system <os>`
say where it ran, and each system gets a section of its own. Without them it is recorded as run
here, and where the report names another host the run says so:
`<path>: it names the host <host>. Its results are recorded as run on <machine>, <system>. Name another with --machine and --system.`
Some tools write another word there, so it is not followed. A report of another system needs both.

For a sign-off the evidence must name the whole environment the result was taken in:

| What | Where the evidence holds it |
|------|-----------------------------|
| when the tests ran, as the report itself says | the entry's `from_report` |
| the report's path and sha256 | the section's `reports`, and the entry's `reported.report` |
| the commit | the section's `commit`, `HEAD` of the checkout |
| the machine and the system | the entry's `from_report`, the section's `machine`, and the system it sits under |
| who recorded it | the section's `email` and `runner` |
| whether files were changed and not committed | the section's `dirty`; a sign-off refuses a true one |

Where any of these is missing `purlin:sign` refuses, naming it:
`No sign-off: these results were recorded from a report with no time of its own: <feature> on <System>. Run purlin:test --all --commit, then purlin:sign.`
`purlin:test --all` carries no such result: it runs those tests here, and leaves one under `ci/` as
it was. So a tool that writes no time in its report gives results for the status alone.

**What the signer is shown.** The walk opens with a line of its own for such results:
`Taken from a report, not from a run by Purlin: recorded by <who> on <machine> at <time> on <sha7>, its tests run at <time>: <n> rules on <System>.`
The evidence package marks each such test with `from_report`, names its report and sha256, and
commits the report with the package where the signing machine keeps it.

**What stays the signer's judgment.** Purlin records where a report was read and what it says. It
cannot tell whether a person wrote the report by hand, and it does not decide whether the machine
named is one the project trusts: nothing stops `--ci` being run on a laptop. The signer decides
both from the lines above.

A proof whose tests the reports hold takes their result. Every other proof keeps the result the
section held, marked `carried`, and reads `out of date` once its spec, code or tests change. A
result taken with changes not committed is not kept beside one recorded with none: it reads
`not run`. An AI proof is never taken from a report. A change no commit holds, outside the report
files given, records the section with `dirty` true, and a sign-off refuses it as it refuses any
such result.

**A report of other code is refused.** A report says when its tests began: the `timestamp` of JUnit,
the `Times` of TRX, the `Time` of `go test -json`. For each feature the run compares the feature's
spec, the files under its `> Scope:` and its marked test files:

| The report | It is refused for a feature when |
|------------|----------------------------------|
| was taken in this checkout | one of those files was written on this disk after it. When the files were committed does not matter: tests run first and committed after stand, and a report of the branch you were on before does not |
| was given its commit, `--on-commit <commit>` | one of those files holds something else in that commit |
| comes from another machine, or from before this checkout was made | a commit since it changed one of those files. Nothing else here can say more, and the run prints that it cannot: `<path>: this checkout does not show which code it ran on. ...` |

The run names the report, the feature and what changed, says what to run and exits 1. A build that
checks out, tests and records passes. A checkout of another branch and back writes the files that
differ again, so a report from before it is refused: run the tests again, or name its commit.

A time with no zone is read as the earlier of this machine's time and UTC, so a report may be
refused wrongly by the machine's distance from UTC and is never taken to be newer than it is. A
report with no time is read by when its file was last modified.

This stops a stale report and no more. It does not catch:

- a report written by hand;
- a report from another machine, given no `--on-commit`, of code no commit here shows; or one taken
  in the same second as a file was written;
- a report of tests that ran over an uncommitted change since undone: nothing in the checkout
  shows the change was there.

A project that needs the tests themselves to have run here runs them with `purlin:test`.
`references/formats/evidence_format.md`, "Recorded from reports", holds the fields.

The developer's hand-off is therefore run and commit: `purlin:test --all --commit` here, the
project's own run for any other system whose results changed, then the commit of the results
that come back. For a version meant for release it is `purlin:test --clean --commit`.

**An AI proof counts per model.** A proof tagged `@ai(<model>, ...)` is run several times on
each model it names, and passes when every model run on every model passed, or, under a pass
bar, when at least that many passed on each model
(`references/formats/evidence_format.md`, "The models of an AI proof"). A complete result, pass
or fail, counts until the spec, the code or the tests change; `purlin:test --clean` alone takes
it again, and the earlier result stays in the evidence. The tests are not `met`
while a model it names has no counting result. A model that gave no answer reads `not run`,
never `failed`. `purlin:sign` refuses while one has no counting result on the commit to sign:
`No sign-off: these results are not recorded on this version of the code, <sha7>: <feature> on <model>. Run purlin:test --all --commit, then purlin:sign.`

**An anchor's rule with nothing to check passes, and says so.** Where every test tied to a proof
of an anchor skipped with a reason starting `nothing to check:`, the rule reads `passed`, and the
status, the dashboard and the evidence package show the reason, as in
`security_no_dangerous_patterns RULE-3: nothing to check here. It passes: this project has no screens.`
On a feature's own rule the same skip reads `not run`, its reason kept.

## A run on another system

**Purlin runs the tests where you are.** It starts no run on another machine, drives no pipeline
and adds no file for a git host to a project. A project needs a run somewhere else for one
reason: a proof in `specs/` is tagged `@env` for a system the machines at hand are not.

**Which machine proves which proof.** An untagged proof is proven by `purlin:test` on any
machine. A proof tagged `@env(<system>)` is proven only by a run on that system: `purlin:test`
on a person's machine of that system, or the project's own run there.

**The project's own run** is a file for its git host, written for that project and kept in it,
usually by the agent on request. Whatever the git host, it does five things:

1. It runs on the system the proofs are tagged for, on a full checkout of the commit to prove.
2. It installs what the project's tests need, and fetches Purlin at the version
   `.purlin/config.json` names.
3. It sets a git name and email, then runs
   `python3 <purlin>/scripts/run/purlin_run.py --ci --commit`. That run starts only the tests of
   the proofs tagged for its system, writes that system's section of
   `.purlin/evidence/ci/<feature>.json` for each feature it covered, and commits those files
   alone as `purlin: evidence at <sha7>`. It exits 1 only when one of those tests failed or
   could not run.
4. It pushes that commit to the branch it ran on, after a failed run as after a passing one, in
   a way that starts no further run.
5. Where it covers two systems, their jobs run one after the other, each on the branch as the
   one before left it.

How a run starts is the project's choice: by hand from a desk, on a push, on a schedule. The
results come back with `git pull`, and count on the same terms as any other result (above).

Where the project's build on that system already runs the marked tests, step 3 can record the
reports it wrote instead of running the tests again:
`python3 <purlin>/scripts/run/purlin_run.py --ci --from-report <report folder> --commit`, after
the tests. Its section then lists every proof whose tests the reports hold, not only the proofs
tagged for that system.

## When a sign-off counts

**Signing is logged, not policed.** Purlin keeps a record you can prove and trace: where the
tests ran, what the signer was shown, and who signed the package. It does not decide who may
sign; any role may, and several people may sign one version. The document control system decides who was
entitled.

**The evidence package** is one data file, `.purlin/evidence/package/<version>.json`, which
`purlin:sign` builds from the committed evidence. `references/formats/package_format.md` gives
every field and, under "The file name", where the version is read from;
`purlin:sign --version <version>` names it instead. `purlin:sign --check <file>` checks a
package against its fingerprint and needs no key.

**The outputs.** The first sign-off of a version commits, with the package, each test report
and each folder of what an AI produced that the signing machine still keeps
(`references/formats/package_format.md`, "Outputs"). One taken on another machine, or removed
since, is not there to commit: the package still names it, the sign-off's overview says how many
are kept, and no sign-off is refused for one. To keep every report of a release, sign on the
machine that ran `purlin:test --clean --commit`.

A **sign-off** is one file per signer per version,
`.purlin/evidence/package/<version>.signoffs/<signer-slug>.json`, added in a signed commit by
`purlin:sign` (`references/formats/signature_format.md`). It carries the package's fingerprint,
what the walk showed, and each hand check's result and note. It records no judgment of the
package: no approve or reject answer and no stated meaning of the signature.

A sign-off counts when three things are true:

- **The last commit that touched its file carries a signature, and that signature verifies over
  the commit.** The signature is the commit's `gpgsig` header, `gpgsig-sha256` in a SHA-256
  repository. An SSH signature is checked with `ssh-keygen -Y check-novalidate -n git`, which
  reads the key the signature carries: it needs no list of allowed signers, and a key deleted
  since still verifies. Any other signature verifies when `git verify-commit` exits 0. The key
  is checked against no list, and neither it nor the commit's author is compared with the
  signer.
- **Its `package_hash` equals the fingerprint computed over the package `HEAD` holds for that
  version.** The fingerprint is computed from the package's content; the `fingerprint` field
  the file stores is not taken on trust. A package changed after it was signed no longer
  matches, so every sign-off of it stops counting, and a later sign-off is refused with
  `No sign-off: .purlin/evidence/package/<version>.json does not match its fingerprint: <why>. Restore it as it was signed, or name a new version: purlin:sign --version <version>.`
- **It records no result but `pass` for a hand check.** A sign-off Purlin 0.10 made records none
  and still counts.

| What is read | The reason it does not count |
|---|---|
| The last commit touching the file carries no signature header, or the file is not tracked | `the commit that added it is not signed` |
| That commit carries a signature that does not verify | `the signature on the commit that added it does not verify` |
| `package_hash` is not the fingerprint computed over the committed package, or that package does not match its own fingerprint | `it signs another evidence package than the one committed` |
| A note's `result` is not `pass` | `it records <result> for the hand check <feature> <RULE-N>` |

A sign-off is read as `HEAD` holds it: the files are listed and read from `HEAD`'s tree. A file
git does not track is no sign-off, and an edit that is not committed is not read. A note is
shown only from a sign-off that counts.

**Where the status reads `signed`.** It reads `signed <version>` only where a sign-off of that
version counts, and one of two things holds:

- `signed/<version>` is on `HEAD` or an ancestor of it and names a commit that holds the package
  for that version.
- This checkout holds no tag `signed/<version>`, as after a pull, which fetches no tags, and
  `HEAD` holds the version's package. The sign-off is then read at the commit that added the
  oldest sign-off that counts, and the status adds one line:
  `signed/<version>: tag not in this checkout. The sign-off at <sha7> is read from its files. Run git fetch --tags, or purlin:sign if no one wrote the tag.`

The newest such version answers. A tag that names no such commit is passed over, with one
warning, so an older version whose sign-off counts still answers, and the status reads
`not signed` only where no version is left:

| The tag | The warning |
|---|---|
| names a commit that holds no package for its version, as a tag written by hand does | `signed/<version>: tag with no sign-off. Its commit holds no evidence package for <version>. Run git tag -d signed/<version>.` |
| names a commit that holds the package, and no sign-off of it counts | `signed/<version>: tag with no sign-off. No sign-off counts: <the reason above, or HEAD holds none>. Run purlin:sign --version <version>.` |

`purlin:sign` refuses to sign a version whose tag was written by hand until the tag is deleted.

**What binds what.** The package is checkable alone, by its fingerprint. The sign-off file is
not: it carries no hash of itself and no signature inside it. It names the package's
fingerprint, and the signed commit that added it binds the sign-off, the package and the code.
A receiving system takes the signed commit as the record.

**The sign-off walk.** `purlin:sign` refuses, and writes nothing, where a result does not
count for a sign-off ("Which evidence counts"), a rule has no test or does not pass, a file or
the evidence is changed and not committed, or the version's tag or the branch's copy on the host
stands elsewhere. `references/purlin_commands.md`, "Exit codes", lists every refusal.

Otherwise it names who ran the tests, where and when, every commit the results were taken at
where they are more than one, with how many came from each, and each model the AI proofs ran on, then
shows an overview; `references/formats/signature_format.md` gives each line it prints, under
`shown`. Where a rule reads weak, a proof was settled with its test unchanged, or a proof is
graded, it asks once whether to open a list, as
`To read before you sign: 1 weak, 1 proof graded by an AI. list / go on: `: the weak rules'
findings, the settled proofs, then each graded proof's model runs with the grader and its
reason. The overview itself names each proof at a pass bar with the model runs that failed and the
true pass rates its count fits, the results a later one replaced on the same inputs, and whether
each grader was checked against a person. A graded proof adds no stop. The walk stops only at hand checks. The signer answers each with
`pass`, `fail` or `not done`, and after a pass may type what they saw; an empty line is recorded as
`no note`. A version with a hand check that is no pass is not signed: the walk ends there, naming
the check, with nothing written. What the audit found never blocks
the sign-off, whatever its word. The first sign-off of a version is one signed commit carrying
the package and the sign-off; a later one adds its own file alone.

**A hand check** is read from the sign-offs that count:

| The rule | Passed cell | Strong cell |
|----------|-------------|-------------|
| every proof `@manual`, no sign-off has noted it | `checked at sign-off`, with the reason `no sign-off has checked it yet` | `checked at sign-off` |
| every proof `@manual`, noted by a sign-off that counts, on the wording as it is | `passed`, with the note's line as its reason | `checked at sign-off`, with the note's line |
| every proof `@manual`, noted, and the rule or the proof reworded since | `checked at sign-off`, with `the rule's wording changed since its last note` or `the proof's wording changed since its last note`, then the note's line | the same |
| a `@manual` proof beside tested proofs | as its tests make it | `checked at sign-off`, with the same reasons, unless the audit reads `weak`, `spot-checked` or `out of date` |

The note's line names the result, the version it was signed at and how many commits have come
since, as in `pass at the sign-off of 0.1.0 by quinn.qa@example.com, 4 commits since: the tube is red`.
A note Purlin 0.10 wrote has no result, and its line reads
`noted at the sign-off of 0.1.0 by quinn.qa@example.com, 4 commits since, before hand checks had a result: the tube is red`.
The rule shows it there and in its stop of the next walk, under `The rule's wording changed
since this note.` where it was reworded; the reader judges whether it still holds. A note is
compared with the wording through the package of the version it was signed at.

## What `signed/<version>` means

This is the one definition of the tag. Every other page points here.

**In a child project** the tag is `signed/<name>/<version>`, and each project reads as its own
only the `signed/` tags whose rest after its own prefix holds no `/`
(`references/projects.md`, "Commits and tags in a child"). Everything below holds of it as of
`signed/<version>`.

**A project with projects below it** is signed only over signed children: `purlin:sign` refuses
while a direct child is not signed at its code, never signed or changed by a commit since,
`No sign-off: the project at <path> is not signed at this code. Run purlin:sign --project <name>.`,
and its package records each direct child's sign-off under `projects`. The rule holds at every
depth, so the root's tag covers every project in the tree, each signed at the code it was signed
over.

**`signed/<version>`** is written by the first counting sign-off of a version, as a signed tag
(`git tag -s`), on that sign-off's commit. It means that at the commit the package describes
every spec could be counted, every rule's tests passed on committed results taken on that exact
version of the code, and at least one person signed the package. The tag binds the signing alone:
it says what was signed and by whom, and makes no claim about who was entitled to sign. A later
sign-off adds its file after the tag, and the tag does not move. Where git cannot write the tag,
the next `purlin:sign` writes it on the signed commit and adds no second sign-off.

Its message names the version and the commit the package describes:

```
Signed <version>.

Commit: <full sha>
```

No tag is written over one that is already there; code that changed after `signed/<version>` is
signed under a new version. Nothing is pushed: the sign-off prints
`Tagged signed/<version> at <sha7>.`, then
`Push the branch and the tag: git push origin <branch> signed/<version>`, and a person pushes.

## What stands behind an instruction

`.purlin/config.json` is a file in the repository, and an agent can edit it. Every NEVER in
`agents/purlin.md`, the rule that an agent does not push among them, is an instruction to the
agent and not a mechanism that stops it. What stands behind a sign-off runs outside the agent's
turn: `purlin:sign` builds the package only from committed results recorded on this version of
the code, and a sign-off counts only in a signed commit over the committed package's fingerprint.
