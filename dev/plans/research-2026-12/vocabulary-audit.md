I read `references/glossary.md`, `writing_style.md`, `purlin_commands.md` and `evidence_format.md` in full, and most of `evidence_and_signoff.md`. I covered the rest by search. No checkout file changed. `ref/` means `references/`, `EF` means `ref/formats/evidence_format.md`.

One correction to the brief: `purlin:test --list --against` does not list what is out of date. It "reads no result" (`ref/purlin_commands.md:68`), so it also lists changed features that were already retested.

## A. Ten most harmful ambiguities

1. **The branch compared with has five names.**
   - "target" and "default branch" (`ref/drift_criteria.md:138`), "branch this checkout's work joins" (`purlin_commands.md:77`), `base`, and `<ref>`.
   - `drift_criteria.md:112` makes "default branch" also mean a non-default one.
   - Fix: **base branch**.
2. **"Root" has two meanings.**
   - "A project with no parent" (`glossary.md:111`), but `project_root` "is the project folder" (`drift_criteria.md:239`), even a child's.
   - Fix: write "project folder" in prose and the 4 messages; keep the flag.
3. **The glossary allows two words for one thing.**
   - `glossary.md:38` lists "marker, test comment". The link check prints `1886 markers` (`docs/monorepos.md:839`); the status prints `test comment to correct`.
   - Fix: **marker** only.
4. **`Tests: met` is defined wrongly.**
   - `glossary.md:62`: "`met` when every rule passes". But a test comment to correct "makes the tests read `not met`" (`skills/test/SKILL.md:106`).
   - Fix: add "and no blocking work is left".
5. **`--all` means opposite things.**
   - `purlin:test --all` carries unchanged results forward. `purlin:audit --all` reads "every passing rule again" (`purlin_commands.md:290`).
   - Fix: see D.
6. **Carried, kept and "kept from" overlap.**
   - The evidence marks both `carried`. The status prints `kept from` (`scripts/run/purlin_status.py:219`); the dashboard prints `Carried from` (`scripts/report/src/rule.js:224`).
   - `glossary.md:53` says a carried result "counts like any other", but one with its own older fingerprint reads out of date (`EF:539`).
   - Fix: "carried" for results, "kept" for files.
7. **"Run" has three meanings.**
   - The glossary says a model run "is not a run" (`:23`). The `runs` setting, and `runs` under a model, count model runs; the package's top-level `runs` holds groups of results.
   - Fix: always write "model run"; define the keys.
8. **"Output" has two meanings.**
   - What the AI produced (`glossary.md:24`), or either a test report or an AI output (`package_format.md:291`).
   - Fix: "AI output" and "kept file".
9. **"Fingerprint" and "command" each have several meanings.**
   - Fingerprint: three hashes per section, or one over the package. Command: a Purlin command, a test command, or a hash field.
   - Fix: "package fingerprint", "test command", "command hash".
10. **"Claim" and "taken" each have several meanings.**
    - Claim: what a rule says (`spec_quality_guide.md:15`), a reserved number, or the AI's statement.
    - Taken: a result was produced, or a number is used elsewhere.
    - Fix: **reserve** a number; results are "recorded"; "taken" is for numbers only.

## B. Proposed term list

"G" means defined in the glossary today, "G*" means defined but needs a rewrite.

| Term | Definition | Do not use | Today |
|---|---|---|---|
| spec | One Markdown file of rules and proofs | requirements file | G |
| feature | What one spec describes, named by its file | component | G |
| anchor | A spec whose rules cover the whole project | policy | G* |
| remote anchor | A pinned copy of another repository's anchor | imported anchor | G |
| inherited anchor | An ancestor project's anchor, shown read-only | root anchor | G |
| pin | The source commit a remote anchor copies | | missing |
| scope | The files a feature's code lives in | | G |
| rule | One line saying what must be true | requirement, claim | G |
| proof | One line saying how a rule is shown | test, check | G |
| case | One situation a proof names | | missing |
| test | A project test carrying a marker | proof | G |
| marker | The comment tying a test to a proof or rule | test comment | G* |
| hand check | A `@manual` proof, checked by a person | manual proof | G* |
| slow proof | A proof only `--all` or `--clean` starts | | G* |
| AI proof | A proof about what an AI does | | G |
| model run | One start of an AI proof's test on one model | run | G |
| AI output | What the AI produced in one model run | output | G* |
| grader | The model that judges an AI output | judge | G |
| suite | One entry of the `tests` setting | arm | G |
| test command | The command a suite runs | command | missing |
| command hash | The evidence field recording how tests were run | command | missing |
| test tool | The program that runs tests, such as pytest | framework | missing |
| test report | The results file a suite writes | report | G* |
| run | One execution of the suites by Purlin | | G* |
| project's own run | The project's `--ci` run on another system | remote run | missing |
| hand-off | The full committed run before a sign-off | | G |
| result | What one test showed for one proof | record | missing |
| evidence | The committed files holding results and audit findings | results, records | G* |
| section | One system's part of an evidence file | platform | G |
| source | The evidence folder, `local` or `ci` | | G |
| system | Windows, macOS or Linux/Unix | platform, OS | G |
| fingerprint | Hashes of the spec, code and tests a section covers | | G* |
| current | Matching the spec, code and tests now | fresh | G* |
| out of date | Not current | stale | G |
| carried | A result an earlier run recorded, written again by a later one | kept from | G* |
| recorded from a report | A result read from a build's report | | G* |
| the two facts | The tests and the sign-off | | G |
| met | Every rule passes and no blocking work is left | passed | G* |
| cell | One of a rule's two answers | status | G |
| passed | The cell for test results | | G |
| strong | The cell, and best word, for audit results | | G |
| spot-checked | Nothing found, no planted bug caught | | G |
| weak | The audit has a finding | | G |
| Left to do | The status's list of remaining work | | G |
| audit | Purlin's check of what tests are worth | review | G |
| spot test | A model-free check of a test's text | plain check | G* |
| planted bug | One deliberate change a test should catch | mutant | G |
| finding | One audit statement that makes a rule weak | | G |
| settle | Decide a finding with a test run | | G |
| evidence package | One file describing a version for signing | | G |
| package fingerprint | The hash a sign-off signs over | | missing |
| sign-off | One person's signed file over a package | approval | G |
| signature | The cryptographic signature on a commit | sign-off | missing |
| signed tag | `signed/<version>`, written by the first sign-off | tag | G* |
| version | The project version being signed | Purlin version | G |
| project | A folder with `.purlin/config.json`, less nested ones | component | G |
| project folder | That folder | project root | missing |
| parent, child | The nearest project above; one directly below | nested, sub-project | G |
| root | A project with no parent | project folder | G |
| settings | `.purlin/config.json` | config | G |
| dashboard | The page `purlin-report.html` | board, report | missing |
| checkout | One working copy, worktrees included | | G |
| base branch | The branch this work merges into | target, joins | missing |
| default branch | The remote's own default branch | base | missing |
| merge base | The last commit shared with the base branch | base | missing |
| reserved number | A number `--next` holds for one checkout | claimed | missing |
| taken / retired | Used, or used then removed, on the base branch | collision | missing |
| listed | Named by `--list`, with nothing started | selected | missing |

## C. Glossary changes

- **Delete:** `platform`. Prose barely uses it; `platforms` stays a field name.
- **Merge:** `@manual` into hand check; `worktree` into checkout; `parent project` and `child project` into one row.
- **Rewrite:**
  - `carried`, `the tests`, `fingerprint` and `output`, as in A.
  - `current`: audit entries use it too.
  - `recorded from a report`: "Its section lists the reports" is untrue once a later run keeps the entry (`EF:169`).
  - `tag`: it also means proof tags.
- **Move:** the project table at `ref/projects.md:20` duplicates the glossary; link to it.

## D. Flags

`--against` is not in 0.10.4, so changing it now breaks no released user. It appears on 312 lines in 35 files.

| Option | Cost | Reads cold |
|---|---|---|
| Keep one flag, one meaning | Wording, plus one exit code | Well, like a diff |
| `--list --changed` | One command, its docs and tests | Poorly: plain `purlin:test` already runs "what changed" since the evidence |
| Rename all to `--base` | All 312 lines | Clearly, but close to "merge base" |

**Recommendation: keep it.** State it everywhere as "compared with the base branch, or the ref you name". Also make a missing base branch behave the same way: today `--list` exits 1, while `--links` and `renumber.py` exit 0.

Other flags:

- **`purlin:audit --all`**: rename to `--again`. Medium cost; it is already released, so keep the old name as an alias.
- **`--arm-timeout`**: rename to `--suite-timeout`. 29 lines, plus an alias. "Arm" is defined nowhere.
- **`renumber.py --next`**: rename to `--reserve`. 72 lines, unreleased. "Next" sounds read-only, but it writes a reservation.
- **`--links`**: keep. Describe it as "check specs and markers", since it also catches number clashes.
- **`--ci`**: keep. Define it as "record as the project's own run"; nothing checks where it runs.
- **`--clean`**: keep. State that it deletes nothing.
- **`--commit`, `--from-report`, `--all-projects`**: keep.

## E. Keeping it true

Nothing checks vocabulary today. The only glossary test checks that it names the settle command (`specs/instructions/purlin_agent.md:22`). The docs and output tests cover links, counts and emoji.

**Smallest mechanism:** add a "Not" column to the glossary and one test that reads it. The test would:

1. Fail on a banned word in docs, skills, references, the agent definition or printed strings, ignoring backticks and code blocks.
2. Fail on a glossary term nothing uses.
3. Fail on a flag or setting with no definition.

Ban only unambiguous words or phrases, with a short exception list. Do not try to detect unknown terms; that would make every doc edit painful.

It would have caught:

- "marker" and "test comment" side by side: 108 doc lines and 18 messages say "marker"
- "project root": 19 lines, 4 messages
- "work joins": about 27 lines
- "target": about 14 lines
- "kept from": 7 lines
- "stale": 3 lines

It would not catch one word with two meanings, or a wrong definition (A4, A5, A7). Those need review.

**Cost:** one rule, one test and one cleanup pass. After that, a new term costs one glossary row.

## F. Decisions for the owner

1. What do we call the branch your work merges into? **Base branch.**
2. Is the comment above a test a "marker" or a "test comment"? **Marker**: it is already the commoner word, and "test comment" could mean any comment.
3. Should comparing with that branch use the same flag on all three commands? **Yes, `--against`.**
4. With no base branch to compare with, should a check fail or pass with a notice? **Fail when `--against` was typed**, so a pull request check cannot pass without comparing. Purlin's own pre-commit renumbering should still pass.
5. Should "all" mean "cover everything, reuse what is unchanged" on every command? **Yes**, with `--again` for repeating an audit.
6. Rename `--next` before 0.11.0 ships? **Yes**; it is free only until release.
7. Should a banned word fail the tests? **Yes**, for a short list you approve.
8. May docs say "component" for a team's part of a repository? **Yes, in examples only**; the Purlin term is "project".