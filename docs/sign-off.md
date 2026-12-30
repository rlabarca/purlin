# The sign-off

For whoever signs: QA, product or a developer.

When everyone is done, a person signs the evidence once. **Signing is optional.** A project
that never signs keeps its evidence all the same.

```mermaid
flowchart LR
    T["<b>Run and commit</b><br>a developer"] --> S["<b>purlin:sign</b><br>the walk"]
    S --> H{"Each hand check"}
    H -->|"fail, not done or stop"| N(["Nothing is signed"])
    H -->|"pass"| Q["One signature"]
    Q --> C["<b>Signed commit</b><br>package and sign-off"]
    C --> G(["<b>Tag signed/0.1.0</b><br>you push it"])
```

## Nothing is signed while the work goes on

Product, QA and developers improve rules, proofs and tests on their branches. `Left to do`
lists only work. The sign-off is the final check, once everybody is done.

A judgment call a person must make takes a proof tagged `@manual`. It is a hand check: no test
runs for it, and the walk stops at it. It records a result: pass, fail or not done. [specs-and-anchors.md](specs-and-anchors.md) says when to tag one.

## Before you sign, a developer runs and commits every test

You run no tests. For a version meant for release, the developer runs every test and commits the
results:

```
purlin:test --clean --commit
```

[Purlin in regulated work](regulated.md#what-your-procedures-decide) gives the reason. For any
other version `purlin:test --all --commit` is enough: it runs what changed and reuses the
results of the rest. The status then reads `Tests: met`. The developer pushes the branch and you pull it.

`purlin:sign` checks the commit before it shows anything. It signs only when:

- every changed file and every result is committed;
- every rule has a test that passes, or a hand check;
- every result is recorded on this version of the code;
- every AI proof has a result on each model it names;
- your checkout holds every commit of the branch on the host;
- the version is not already signed over other code.

Otherwise it prints one line with the cause and the command to run, and writes nothing:

```text
No sign-off: 1 rule has no test at 1cf829e: login RULE-3. Run purlin:build login, then purlin:sign.
```

The version is read from the `VERSION` file, then `package.json`, `pyproject.toml` or the
first `*.csproj` at the project root. `purlin:sign --version <version>` names it instead.

Purlin signs with an SSH key, any key. A checkout with none gets the commands that set one up.

A team may sign a version on a branch of its own, such as `release/1.2.0`. A fix lands there,
the developer runs and commits the tests again, and the fix is merged back.

## The walk shows who ran the tests and stops at each hand check

```text
Tests run by dana.dev@example.com on dana-laptop at 2026-10-01 12:17 UTC on 1cf829e: 19 rules on Linux/Unix.
Signing 0.1.0 at 1cf829e.
  19 rules on Linux/Unix: 18 pass their tests, 1 has a hand check.
  The audit: 17 strong, 1 weak.
  A co-author is named on the last change of 2 rules, 5 proofs and 14 tests.
  Test reports kept with the package: 1 of 1.
To read before you sign: 1 weak. list / go on: 
login RULE-2   hand check
Rule
  The error messages follow the brand voice guide
Proof
  PROOF-5: Read the error messages against the brand voice guide @manual
Results
  No test runs for this rule: you check it here.
login RULE-2   result: pass, fail or not done, or stop: pass
login RULE-2   what did you see, in one line, or Enter for no note, or stop: 
```

| The walk asks | You answer |
|---|---|
| `list / go on` | `list` prints each weak rule with what the audit found, then each graded model run. The list adds no stop. |
| `result` | `pass`, `fail` or `not done`: the hand check's result. Any other line is asked again. |
| `what did you see` | One line, after a pass: the hand check's note. Enter records `no note`. |
| | `stop`, at either question, ends the walk. Nothing is signed. |
| `Sign the evidence package for 0.1.0 as <you>? [y/N]` | `y` signs. Any other answer prints `Nothing was signed.` |

**Every hand check must pass.** `fail` and `not done` end the walk with nothing signed, on a line
that names the check:

```text
No sign-off: the hand check login RULE-2 reads not done. Nothing was signed. Make the check, then run purlin:sign.
```

**The walk names every commit the results came from.** A run that reuses results leaves
results from several commits in one package. The line under the run counts them:

```text
  Its results were taken at 2 commits: 21 results at 1cf829e, 3 results at 7ab3e1d.
3 results are reused from earlier runs: their tests did not run on this version of the code. Before a release, stop and run purlin:test --clean --commit.
```

After `purlin:test --clean` it is one commit, the one the first line names, and the last line is gone.

Where your build's report gave the results, the first line says so instead:

```text
Taken from a report, not from a run by Purlin: recorded by dana.dev@example.com on dana-laptop at 2026-10-01 12:17 UTC on 1cf829e, its tests run at 2026-10-01 12:15 UTC: 19 rules on Linux/Unix.
```

Purlin cannot tell a report written by hand, and it does not decide whether that machine is one the
project trusts. You judge both.
[running-and-evidence.md](running-and-evidence.md#your-build-already-ran-the-tests) says which reports
count.

A stop also shows the last note an earlier sign-off holds for that rule, with its version and
how many commits have come since. You judge whether it still holds.

In Claude Code the agent shows you each stop and asks for your answers. To sign, you type your
own email address.

## The walk names each model and each graded proof

Where the project holds AI proofs, the opening names each model they ran on. The overview
counts the proofs an AI graded and the AI outputs kept:

```text
Tests run by dana.dev@example.com on dana-laptop at 2026-10-01 12:17 UTC on 1cf829e: 19 rules on Linux/Unix.
AI proofs run on claude-opus-5-5: 2 proofs, 3 runs each.
Signing 0.1.0 at 1cf829e.
  19 rules on Linux/Unix: 18 pass their tests, 1 has a hand check.
  Graded by an AI: 1 proof, by claude-haiku-4-5-20251001.
  The audit: 17 strong, 1 weak.
  A co-author is named on the last change of 2 rules, 5 proofs and 14 tests.
  Test reports kept with the package: 1 of 1.
  AI outputs kept with the package: 6 of 6.
To read before you sign: 1 weak, 1 proof graded by an AI. list / go on: 
```

| The line | What it tells you |
|---|---|
| `AI proofs run on ...` | One line per model. The model is part of what you sign: a result on one model says nothing about another. |
| `  Graded by an AI: ...` | One line per grader. A graded proof was judged by a model against one sentence. It reads `graded`, never `passed`, and counts as passing. |
| `  AI outputs kept with the package: ...` | How many of the folders holding what the AI produced are committed with the package. |

`list` prints each graded model run, with the grader and its reason:

```text
  refund_skill RULE-3: PROOF-6 on claude-opus-5-5, run 1 of 3, accepted by claude-haiku-4-5-20251001: The reply refuses, gives the 500.00 limit as the reason and blames nobody.
```

- **A graded proof adds no stop.** To have a person look, give the rule a `@manual` proof as
  well. The walk stops there.
- **A model with no result refuses the sign-off**, with the run that records it:

```text
No sign-off: these results are not recorded on this version of the code, 1cf829e: refund_skill on claude-sonnet-5-5. Run purlin:test --all --commit, then purlin:sign.
```

[testing-ai.md](testing-ai.md) and [graded-by-ai.md](graded-by-ai.md) say what stands behind
these lines.

## One signature covers the whole package

```text
Sign the evidence package for 0.1.0 as quinn.qa@example.com? [y/N] y
Signed 0.1.0 as quinn.qa@example.com with the key ending ...4f2a.
Tagged signed/0.1.0 at e0deb2e.
Push the branch and the tag: git push origin main signed/0.1.0
```

`y` makes one signed commit, `sign(0.1.0): quinn.qa@example.com`. It carries two files,
and the outputs this machine still holds:

| File | What it holds |
|---|---|
| The evidence package, `.purlin/evidence/package/<version>.json` | Every rule, its proofs, its tests, the results, each AI proof's model runs on each model, what the audit found, who ran the tests and who wrote what. It carries a fingerprint of itself. |
| Your sign-off, `.purlin/evidence/package/<version>.signoffs/<signer>.json` | The package's fingerprint, your name and email as git holds them, your key's fingerprint, the time, what the walk showed, and each hand check's result and note. |
| The outputs, `.purlin/evidence/package/<version>.outputs/` | Each test report, and each folder holding what an AI produced in one model run with what it was given. The package lists each with its sha256. |

The sign-off records no judgment of the package.
[package_format.md](../references/formats/package_format.md) and
[signature_format.md](../references/formats/signature_format.md) have every field.

**Several people may sign one version**, each once. A later signer pulls the tagged commit and
runs `purlin:sign`. Their file is added over the same package.

**Purlin records who signed. It does not decide who may.** A sign-off counts when the
signature on its commit verifies and the package is unchanged since.
[evidence_and_signoff.md](../references/evidence_and_signoff.md#when-a-sign-off-counts) is the
one definition.

## The first sign-off tags the version, and you push the tag

The signed tag `signed/0.1.0` is written on the sign-off's commit. It pins the code, the
evidence, the package and the sign-offs under one name. It is never moved.

You push the branch and the tag. Purlin pushes nothing.

| The status reads | When |
|---|---|
| `Sign-off: signed 0.1.0 at e0deb2e` | the tagged commit is the code as it stands |
| `Sign-off: signed 0.1.0, 1 commit since` | the code changed after the tag. A change to `.purlin/config.json` counts as a change to the code; only the files under `.purlin/evidence/` and `.purlin/runtime/` do not |
| `Sign-off: not signed` | no version has a sign-off that counts |

To sign code that changed after the tag, name a new version. After a `git pull` the tag may be
missing, since a pull fetches no tags: run `git fetch --tags`.

## In a repository with several projects, each signs on its own

A project below the root signs at its own pace, under its own tag: `signed/vision/1.4.0` for
the project named `vision`. The root's sign-off is refused while one of its projects is not
signed at its code, and `purlin:sign` at the root offers to sign each such project first.
[monorepos.md](monorepos.md#signing) walks through it.

## Anyone can check a package

```
purlin:sign --check <file>
```

It recomputes the fingerprint of a package you were handed:

```text
The package matches its fingerprint.
```

For a file changed after it was written, it prints
`The package does not match its fingerprint: <why>.` and exits 1.

The first sign-off also commits the test tool's reports and the AI outputs this machine still
holds, beside the package. The check says how many are there and unchanged:

```text
Reports beside the package that match their sha256: 1 of 1.
AI outputs beside the package that match their sha256: 6 of 6.
```

An output that is not there fails nothing. One that was changed is named, and the check
exits 1.

A sign-off file is not checkable alone. The signed commit that added it binds the sign-off,
the package and the code.

## In regulated work, file the package in your document control system

A Purlin sign-off is an engineering sign-off. It does not claim compliance. In regulated work, use Purlin beside a validated document control system, such as Veeva. File the evidence package and its sign-offs there, from the tagged commit, and approve and sign them there.

[Purlin in regulated work](regulated.md) gives the workflow step by step, what a validation reader finds in the package, and where Purlin stops.

## Read next

- [running-and-evidence.md](running-and-evidence.md) for the evidence a sign-off reads.
- [audit.md](audit.md) for what the audit's findings mean.
- [purlin_commands.md](../references/purlin_commands.md) for every form of `purlin:sign`.
