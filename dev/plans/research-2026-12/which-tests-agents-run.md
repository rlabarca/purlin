# When agents run purlin:test and when the project's own tests

## Recommendation

The project's own test command is the only one an agent runs while it works. That command also writes a test report, and Purlin reads any new report before it answers a question, or once at the project's build gate if it has one. `purlin:test` stays for what a report cannot cover: slow proofs, AI proofs, leftovers and the hand-off before a sign-off.

This is C, with E for the rest. It needs three changes to Purlin before it works unattended.

## What agents do when left alone

2,534 KODA transcripts, 27 November to 28 December. Earlier ones are gone.

| KODA | Count |
|---|---|
| pytest / job tool / vitest and Playwright commands | 14,598 / 1,246 / 1,689 |
| `purlin_run.py --test` commands | 7, in 2 sessions |
| `purlin:test` skill calls | 0 |
| Sessions whose first test command was the project's own | 1,984 of 1,986 |
| Sessions that edited code or tests with the edit tools | 582 |
| ...that recorded no evidence | 580 |
| ...that ran no test after the last edit | 69 (12%) |

So the feared half, an agent that only runs `purlin:test`, does not occur. Nearly every session tests, and almost none records.

**Why KODA stopped.** Until 22 November its `CLAUDE.md` said to run `purlin:test --all` before every push. Commit `730e7846c` removed that line that evening and added "no sweeps just to refresh evidence". The last evidence commit of a whole run was that morning; five later commits touched evidence files. The coordinator saw no decision to stop, but the repository holds one. The build, merge and pre-push scripts never mention Purlin. Its other claims agree with what I found.

Purlin's own transcripts, one week only, show the same: 127 pytest commands and 5 Purlin runs, though `skills/build/SKILL.md:163` says "Never run the test framework directly".

## What Purlin does today

- A run hands the suite only the files carrying markers of the selected features (`purlin_run.py:1624`). It selects those whose spec, code or tests changed.
- Purlin's 1,875 recorded tests add up to 39 minutes of test time.
- `--from-report` records from JUnit, TRX or Go reports and starts no test.
- No hook ships. Decision 51 removed the test plugins, and decision 50 says nothing of Purlin runs unless Purlin was run. This design keeps the second and bends the first by one line of test settings.

## Trying C on KODA's real reports

In a throwaway clone I gave today's Purlin three reports from one KODA gate commit, made on two machines. **It started no test, and rules passing went from 0 to 920 of 3,468, in 44 seconds.** The status alone takes 27 of those. KODA's job tool already writes these reports, in the form Purlin wants.

Two of the three first tied nothing, because KODA runs those suites from the component's folder and its settings do not say so. I corrected the paths in my copies.

| KODA's obstacle | Today | Missing |
|---|---|---|
| Two machines, separate checkouts | One intake takes all the reports | It labelled Linux results as macOS |
| Partial runs | Works: a result holds while spec, code and tests are unchanged | Nothing |
| Lane commit differs from the landed one | Works if read at the gate on the integration commit | Nothing at the gate |
| Commits and conflicts | Lanes write nothing | One commit per landing is too heavy: 34,000 lines for this one. Commit only at a release |

**The smallest missing piece for KODA** is naming each report's machine and system. The rest is settings and one line in its gate.

**The missing piece for everyone else** is the age check. Agents edit, test, then commit. I reproduced both faults in a small sample:
- A report read after the commit is refused, because the commit is newer than the report.
- A report from one branch was accepted on another whose code was broken.

Both go if Purlin compares when the covered files last changed, not when they were committed. That fix is my design and is untested.

## Options

| | Small project | Own gate (KODA) | Regulated | Slow or AI tests |
|---|---|---|---|---|
| A. Two commands, by instruction | Forgotten | Already failed | Works if watched | Marked tests run twice |
| B. `purlin:test` runs plain tests too | Works if remembered | Bypasses the job tool | Works | Slow |
| **C. Read the project's reports** | Natural | Natural, once per landing | Good; the signer is told | Covers ordinary tests only |
| D. Hook on stop or commit | Natural, hidden | In the way | Adds little | Too slow |
| E. Only at chosen moments | Stale between | Needs C at the gate | Fits the hand-off | Best for these |

- **Agent instructions:** A needs about 40 words and a second run; B about 15; C about 50; D none; E about 15.
- **What the engineer must know:** nothing under C or D.
- **B** also reverses the owner's decision that Purlin does not run plain tests.
- **F. A small hook** that saves each report as a test command ends. Add it only if reports overwriting each other proves a real loss.

## Published evidence

| Source | Kind | Finding | Read |
|---|---|---|---|
| [AGENTS.md evaluation](https://arxiv.org/html/2602.11988) | Measured | Agents use a tool almost only if the file names it; cost rises about 20% | Page, by extractor |
| [Claude Code best practices](https://code.claude.com/docs/en/best-practices.md) | Vendor guidance | Instructions are followed "nearly every time"; exceptionless rules belong in a hook; keep hooks few | Searched text |
| [Claude Code hooks](https://code.claude.com/docs/en/hooks.md) | Vendor reference | A Stop hook can send the agent back, up to 8 times in a row; plugins may ship hooks | Most of page, by extractor |
| [agents.md](https://agents.md/) | Convention | Agents run the checks you list | By extractor |
| [Aider](https://aider.chat/docs/usage/lint-test.html) | Vendor docs | One test command, run after each edit | By extractor |
| [Trunk](https://docs.trunk.io/flaky-tests/get-started/frameworks/pytest.md), [Allure](https://allurereport.org/docs/pytest/) | Vendor docs | Add an option to the normal pytest command and read its output | By extractor |

I found no study measuring how often agents claim tests they never ran, or comparing hooks with instructions.

## What Purlin must build

1. Read new reports at the start of `purlin:status`, `purlin:test`, `purlin:drift` and `purlin:sign`.
2. Replace the age check as above.
3. Accept a machine and system for a report from elsewhere.
4. Have `purlin:init` offer the one setting that makes the test tool write its report.
5. Replace line 163 of the build skill, and the matching lines in `agents/purlin.md`, with:

> Run the project's own tests for what you changed, with its own command. A test with a `purlin:` comment above it proves something that must never break: if it fails, fix the code, and change the test only when the ask changed that rule.

## What KODA gets

Its own tests already catch the breakage; markers did not make a test likelier to catch something. Purlin adds:
- the list of what must never break;
- which musts have no test: 355 rules at the root today;
- after each landing, which musts passed and on what code;
- from git, with no run at all, which musts changed and which tests were softened. That list is decided but not built.

If nobody will read those, recording adds nothing for KODA, and the specs and git comparison are enough.

## Upgrading from 0.10

Nothing breaks; `purlin:test` works as before. A small project answers one question and gains one settings line. KODA corrects its suite folders and adds one gate line. The clone also listed 753 test comments to correct, which exist whatever you choose.

## Measured and guessed

**Measured:** the transcripts, the date KODA's instruction went, the intake trial and both faults.

**Guessed:** that agents elsewhere behave like KODA's, that one report file per suite loses little (KODA sessions that test run a median of 5 test commands), and that somebody looks at the status.

**Limits:** commands were counted by pattern, with about a dozen of each main kind checked by eye. Many KODA edits go through shell commands, so 582 is a floor. I did not check that each edited file had a marked test.

## Questions for the owner

1. May setup add one report line to a project's own test settings? Without it, C needs a hook or a second command.
2. Should evidence be committed only at a release or sign-off? I recommend yes. `Tests: met` needs committed evidence today, so that wording would need a look.

## Appendix: files and scripts

- Instructions: `agents/purlin.md:42-54`, `skills/build/SKILL.md:157-175`, `skills/test/SKILL.md:62-86`, `skills/status/SKILL.md`.
- Runner: `scripts/run/purlin_run.py:869` (run_suite), `:1624` (marked_files), `:1647` (unmarked_line).
- Intake: `scripts/run/intake.py:475` (commits_after), `:624` (older_than_files), `:938` (system taken from this host); `specs/run/report_intake.md` RULE-5, RULE-10, RULE-16.
- KODA: `tools/job.py:714-717` (sets PYTEST_ADDOPTS to write the xunit1 report), `.claude/rules/build.md:37`, `.claude/rules/testing.md:24`, `.claude/agents/koda-builder.md:14`.
- Jobs used: 20261228-151835-8568, -bc5a (studio), -c3d1 (legion), commit c300d539b.
- Scripts here: `scan.py` (streams transcripts), `an.py` (counts), `val.py` (sample), `s.sh` (the two faults). The clone and the sample project were removed.
