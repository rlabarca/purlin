# Purlin in regulated work

Purlin does not make software compliant. It makes software more tested, and it keeps the
evidence.

**Use it beside a validated document control system, such as Veeva.** Purlin produces the
evidence. That system approves it, signs it and keeps it.

## More of your software is tested, on every build

AI writes code and tests quickly. Purlin holds both to rules people wrote.

```mermaid
flowchart LR
    R["<b>Requirement</b>"] --> U["<b>Rule</b><br>product writes it"]
    U --> P["<b>Proof</b><br>QA writes the test case"]
    P --> T["<b>Test</b><br>AI or a developer writes it"]
    T --> E["<b>Result</b><br>every build"]
    E --> K(["<b>Evidence package</b><br>a person signs it"])
```

- **QA defines quality before the code exists.** A proof is a test case in plain words, with
  its exact expected result: "With the limit at 500.00, a payment of 900.00 is refused and the
  balance is unchanged." QA writes it beside product, in the same file as the rule.
- **The proofs steer the build.** The AI writes the code and the tests to the proofs. Quality
  is set at the start. It is not inspected in at the end.
- **Automated is the default.** Each proof gets a test that runs on every build. A check by
  hand is the exception, tagged `@manual`. It records a result, pass, fail or not done, and only
  a pass is signed.
- **More cases cost one sentence each.** QA names the case in plain words. It becomes a
  row in that rule's test, and the approved rule and proof stay as written.
- **Nothing passes quietly.** A rule with no test is listed. A result stops counting when its
  rule, proof, test or code changes.
- **The tests are spot-checked.** The [audit](audit.md) plants one small bug for each proof
  and checks that its test fails. That shows the test can fail. It does not show the test
  catches every fault.

Purlin does not measure how much more is tested. It makes each of these the ordinary way to
work.

## The evidence is one file, per version

`purlin:sign` builds the evidence package from the committed results and a person signs it.

| For each rule, the package holds | |
|---|---|
| The requirement | the rule in its own words, with your requirement number if you wrote one into it |
| The test case | each proof, with its expected result |
| The test | its file and name |
| The execution | pass or fail, the commit, the time, the machine, the operating system, who ran it, and what the test tool reported. A run lists every commit its results came from and how many came from each |
| The source, for a result your build's report gave | that it came from a report and not from a run by Purlin, when its tests ran, and the report's path and sha256 |
| The model, for an AI proof | each model named, every model run on it, and for a graded one the grader and its reason |
| The strength of the test | what the audit found, and the bug a test missed |
| The authors | who wrote and last changed each rule, proof and test, and any co-author git names on those commits, such as an AI. Each test has two last changes: its own lines, and any file your `tests` setting lists for its suite. The setting Purlin suggests for a new project lists every file in the tests folder, so a change to a shared helper shows; add `"helpers": ["**/tests/**"]` to an older setting for the same |
| The sign-off | who signed, when, with which key, what they were shown, the result and the note of each hand check |

The package carries a fingerprint, so anyone can check a copy is unchanged:
`purlin:sign --check <file>`. [The sign-off](sign-off.md) walks through it.

## When the product is a prompt or a skill

A rule can say what an AI must do with a prompt or a skill. Its proof names the models it is
shown on, and its test runs several times on each.
[Testing a prompt or a skill](testing-ai.md) walks one from rule to evidence.

- **The model is part of what was validated.** A result on one model says nothing about
  another. The package names each model, by the name the proof gives it.
- **A new model is a change.** Name it in the proof and the results end. The test runs again
  on every model.
- **Graded results are marked.** A proof [graded by an AI](graded-by-ai.md) reads `graded`,
  never `passed`, in the status, the package and the sign-off. A person may require a hand
  check on top: a second proof tagged `@manual`.
- **The kept output is what was observed.** Each model run keeps what the AI was given and what it
  produced, in one folder named by its sha256. A sign-off is optional; the first one of a
  version commits the folders with the package.
- **The audit tests the check.** It plants a wrong output and sees whether the test, or the
  grader, rejects it. It does not show the prompt is a good one.

## Your document control system holds the record

Purlin works in git, where the team builds. The record that counts lives in the system your
company has validated for it.

```mermaid
flowchart LR
    A["<b>Document control</b><br>approved requirements"] --> B["<b>Purlin, in git</b><br>rules, tests, results"]
    B --> C(["<b>Evidence package</b><br>one file per version"])
    C --> D["<b>Document control</b><br>approval, signature, retention"]
```

| When | In your document control system |
|---|---|
| Before the work | The approved requirements. Write each one's number into its rule. |
| Before the tests count | Approval of the test cases: review the proofs there, or as a required review when they are merged. |
| When a test fails on a version meant for release | The deviation, raised and closed by your procedure. |
| After `purlin:sign` | The evidence package and its sign-offs, filed as the verification record. |
| At approval | The electronic signature, by a person that system has authenticated. |
| From then on | Retention, access control and the audit trail. |

## What a validation reader looks for, and where it is

Regulated teams work to rules such as FDA 21 CFR Part 11, GAMP 5 and the FDA's guidance on
Computer Software Assurance. **Purlin claims compliance with none of them.** It supplies
records that your own process can use.

| A reader looks for | Purlin's evidence | In your document control system |
|---|---|---|
| A requirement that can be traced | the rule and its id | the approved requirements document |
| A test case with an expected result | the proof | approval of test cases before they run |
| A record of execution | each result, with where, when and who | |
| Trace from requirement to result | the package lists rule, proof, test and result together | the trace matrix in your format |
| A reason to trust the tests | the audit's planted bugs | your judgment of risk |
| Review and approval | the sign-off, as a signed commit | the electronic signature that counts |
| A record that cannot change quietly | the fingerprint, the signed commit, the signed tag | retention, access control, the audit trail |

## Where Purlin stops

- **It is not a quality system.** It controls no documents and approves nothing.
- **A sign-off is not an electronic signature under Part 11.** It is a signed git commit: it
  shows which key signed which package. Your document control system carries the approval that
  counts.
- **Git can be rewritten.** The fingerprint shows a changed package. The copy filed in your
  document control system is the record.
- **Nothing is approved before a test runs.** Review the proofs when they are merged, or in
  your own system. Purlin records who wrote and last changed each one.
- **Purlin records who signed. It does not decide who may.**
- **Purlin is a tool.** Assess it as you would any tool your process relies on.
- **It cannot prove your code is correct.** It shows which rules have tests, that the tests
  pass, and that they catch a planted bug.

## What your procedures decide

- **How you qualify Purlin.** State what you use it for, pin its version, and control its
  updates, as for any tool your process relies on.
- **What risk asks for.** Purlin treats every rule alike. Your risk assessment says which
  requirements need more than these tests.
- **What kind of testing this is.** These are a developer's tests on a developer's machine.
  They are not acceptance testing in a qualified environment.
- **Who reviews the tests.** The same AI session can write the code and its tests. Decide who
  reads them.
- **That every requirement has a rule.** Purlin does not compare your approved requirements
  with its rules.
- **The run you release on.** A full run carries forward results for code that did not
  change. For a version meant for release, run every test: `purlin:test --clean --commit`.
- **Which versions of your tools a record must name.** Purlin records the operating system and its
  own version for each run. It does not record the versions of your language or test tool. The test
  tool's report, which Purlin keeps with the package, usually carries them.
- **Which models.** A proof passes on the models it names and says nothing about any other.
  Decide which models a requirement must be shown on.
- **How many runs.** Three passes of three show the behaviour held three times. They do not
  show it always holds. Set `runs` for the project, or `runs=<n>` in a proof.
- **Whether a graded result is enough.** A grade is an AI's opinion against one sentence.
  Decide which requirements need a hand check as well, or in its place.
- **Who reads the outputs.** Purlin keeps each output and shows the signer each grade. It
  does not read them for you.
- **Whether a build's report is enough.** Purlin records who read a report, where and when. It
  cannot tell one written by hand. Decide which machines may record one, or run every test with
  Purlin.
- **What was observed.** The evidence keeps what the test tool reported for each test: its
  outcome, how long it took, and the whole failure text where it failed. For a signed version
  the tool's report file is committed with the package. Sign on the machine that ran the
  release run, since the report is kept there.

## The workflow, step by step

Each step has a part in Purlin and a part in your document control system.

| Step | In Purlin | In your document control system |
|---|---|---|
| 1. Requirements | | Approve the requirements. Each has a number. |
| 2. Rules and test cases | Product and QA write a rule for each requirement, with its number in it, and the proofs: `purlin:spec`. A proof about a prompt or a skill names its models, and its grader where one grades. | Approve the test cases, or require a review when they are merged. The models are named in them. |
| 3. Build | The AI writes the code and the tests to the proofs: `purlin:build`. A person reads the tests. | |
| 4. Test, every build | `purlin:test` runs what changed and says what is left to do. | |
| 5. Check the tests | `purlin:audit` plants a bug for each proof. Strengthen what it finds weak. | |
| 6. A failure on a release version | Fix it and run again. The earlier result is in git. | Raise the deviation and close it. |
| 7. The release run | `purlin:test --clean --commit` runs every test on the version to release, each AI proof on every model it names. | |
| 8. Sign-off | A person reads the evidence and signs it: `purlin:sign`. The walk names each model and each graded proof. This is an engineering sign-off. | |
| 9. Approval | | File the evidence package and its sign-offs. Approve and sign there. |
| 10. A change | Change the rule or the code. Its results stop counting until the tests run again. | Approve the change to the requirement. |
| 11. A new model | Name it in the proof's tag. The results end, and the test runs again on every model. | Approve the change, as for any other. |

**Three habits make the evidence hold up:**

- Write the requirement's number into its rule, so the package traces to it.
- Never reword a rule or a proof to make a test pass. Change the requirement first.
- Release on a `--clean` run, from a commit with nothing uncommitted.
