# Which untracked tests are worth having

## Answer

KODA's untracked tests are mostly sound, and they grew in step with the code rather than exploding. The three-kinds proposal is too narrow: it would delete about 2,500 of KODA's 2,984 unmarked Python tests, including 24 of the 31 that caught a regression in recorded jobs. A better control is one question asked of each test, a few named kinds to refuse, and a visible count and time budget.

## 1. KODA's tests

11,993 tests at local HEAD 7702f28c1 (94 commits behind origin): 10,338 Python (71% marked) and 1,655 TypeScript (39% marked). Five C++ test files are not counted. A further 752 brain-replay cases, 127 scenarios and 65 runner cases are data files, outside the marker count.

| Kind (Python) | Tests | Marked | Regressions caught | Edited, no related code change | Share of test time |
|---|---|---|---|---|---|
| In-process unit | 6,474 | 69% | 42 | 84 | 38% |
| Process, HTTP, ROS | 1,644 | 80% | 21 | 23 | 27% |
| Simulator | 557 | 54% | 7 | 8 | 4% |
| Recorded data | 534 | 59% | 7 | 7 | 5% |
| Structural, completeness | 461 | 84% | 13 | 19 | 3% |
| Slow or machine-only | 319 | 95% | 3 | 1 | 12% (162 of 319 timed) |
| Contract | 231 | 85% | 2 | 5 | 7% |
| Randomised | 70 | 76% | 1 | 2 | 3% |
| Timing | 48 | 90% | 3 | 0 | 1% |

TypeScript: 573 end-to-end tests (62% marked) and 1,082 others (26%). No real snapshot tests in Python.

Column 4 counts incidents (a pair of commits); one incident can appear in several rows. Column 5 counts tests.

### Method for catches

- Source: 8,816 job records with per-test results in `runs/jobs/`, 11 to 28 December. Nothing earlier is recorded per test.
- A catch: the test had passed on an ancestor commit, failed on commit A, and passed on a descendant B at most 40 commits later. The test, its file and its helpers did not change, and related product code did. Never both passing and failing on one commit. Jobs with over 40 failures are excluded.
- Result: 81 distinct incidents, 169 tests.
- I read the commits behind 40 random catch episodes (seed 5): about 29 clear regressions, 5 a limit or registration check doing its job, 6 unclear. So treat 81 as roughly 60 to 70 real ones.
- "Edited, no related code change": same path, but the test body changed and related code did not. Of 20 read (seed 11), about 14 followed a deliberate change, 4 corrected a wrong test and 2 were unclear.
- Undercount: catches fixed before a job ran, and catches fixed in a commit that also edited the test file.
- Kinds were assigned by a script. In 160 tests read by hand, about 14 were in the wrong kind.

### Marked against unmarked

1.9% of marked and 1.0% of unmarked tests caught a regression. Marked tests are run more often (they fill the core gate), so this does not show that marking helps. 14 of the 81 incidents were caught only by unmarked tests.

### Ten plain tests KODA would miss

| Test | Protects | Why not a must |
|---|---|---|
| `components/gateway/tests/test_policy_matrix.py:253` | Every web route has an access rule. Red on 15 commits, the most of the checks I counted | The must is the access policy; this finds gaps in it |
| `components/gateway/tests/test_memory_store.py:370` | Every memory read is classified for privacy | Same |
| `components/executive/tests/test_brain_replay.py:580` | Every new contract name has a replay case. Red on 9 commits | Upkeep of test data |
| `tests/skills/test_spot.py:327` | The fast route search equals the slow one, cell for cell | Vanishes with the optimisation |
| `components/unitree_adapter/sim/tests/test_logic.py:57` | Leg inverse kinematics undoes forward kinematics | Internal mathematics |
| `components/gateway/tests/test_view_fit.py:86` | A field the test doubles had and the real object lacked (UAT 45) | One bug's cause |
| `components/near_host/tests/test_intent.py:101` | The warm-up request is one the decoder accepts; it once blocked readiness | One bug's cause |
| `tests/memory/test_save_gate.py:39` | When a sighting is worth keeping | Tuned thresholds |
| `components/sim/tests/test_slam_worlds.py:122` | Simulated people do not walk through walls. Caught a regression | Test equipment |
| `components/executive/tests/test_brain_transport.py:110` | Which model errors mean "plan used up" | A table that follows a vendor's wording |

The first two are close to musts. A reviewer could reasonably track them.

### Why they are unmarked

KODA's rule N360 (`.claude/rules/components.md`) sends core outcomes to a rule, mechanism to "a plain unit test beside the code, or a runner metric", behaviour to guidance plus a replay case, and household values to configuration. "Deleting a rule deletes its proof; a mechanism test stays without its marker."

### Explosion

| | 20 Nov | 28 Nov | 14 Dec | 28 Dec |
|---|---|---|---|---|
| Tests | 1,655 | 4,915 | 8,686 | 11,942 |
| Test lines per code line | 0.62 | 0.79 | 0.73 | 0.74 |
| Tests per 100 code lines | 3.1 | 3.6 | 3.7 | 3.9 |

By area, test lines per code line inside the component's own folder: control 1.31, hearing 1.18, gateway 0.92, executive 0.82, tools 0.39, simulator 0.36. Navigation, perception and memory keep most tests in the root `tests/` folder, so their own ratios mean nothing.

Of 5,585 test names present on 6 December, 929 (17%) were gone by 28 December, renames included.

Quality, 160 tests, seed 20261228, read by hand (bodies cut at 16 lines):

- No assertion: 0. Only checks that a mock was called: 0. (Whole suite, by script: 34 with no visible check, most of which check through a helper; 0 mock-only.)
- Mainly restates a constant, a command line or source text: 5 (3%).
- Near-copy of a neighbour (70% shared token triples, numbers blanked): 3 (2%); at 60%, 10 (6%). Whole suite, identical body apart from constants: 40 (0.4%).
- 969 tests are parametrized.

### Cost

- Latest recorded times add up to 170 minutes of test time (9,980 tests). The slowest 1% take 37% of it, the slowest 10% take 79%. Marked tests take 150 of the 170 minutes.
- Gate 1 takes a median of 14 minutes over 157 builds; it runs suites in parallel.
- Selection: a 5-minute core always runs, plus the suites a change touches; whole suites run nightly; the gateway suite also uses a recorded test-to-file map. An agent runs only the test files it changed, once.
- Red tests on main are fixed the same day or quarantined for at most 21 days with an owner. Ten entries now. Safety, privacy and contract tests may not be quarantined.

### The coordinator's testimony

| Claim | Check |
|---|---|
| Registration checks go red often and are worth having | Supported: the route, dependency, API-file, restart-plan and replay-case checks were red on 9 to 15 commits each |
| Replay cases are noisy | Supported in part: 1 to about 11 cases flagged per recent build. I did not verify the byte-identical requests |
| Gates take 6 to 29 minutes | Supported: 5.9 to 27.7 over the last 25 |
| Agents repair by changing the input | Supported by one commit, `58003250e` |
| 14 reds from one fake | Not found in the job records |
| Four fixes failed on simulator rounds; a live session failed 4 of 4 | Not verified |

## 2. Purlin's tests

| | Root | Dashboard |
|---|---|---|
| Prove at least one MUST rule | 1,036 | 42 |
| Prove only other rules | 1,057 | 123 |
| Unmarked | 22 | 2 |

612 further tests in `.purlin/evidence` are copies and are excluded.

Of 80 root tests that prove no MUST (seed 20261228, one reader):

| Verdict | Count |
|---|---|
| Worth keeping as its own plain test | 25 (31%, 95% interval about 21 to 41%) |
| Fold into a parametrized table | 26 |
| Fold into a saved-output test | 24 |
| Drop | 5 |

So deleting all the tests of the cut rules would lose about 330 worth keeping and about 340 cases worth a table row. Examples to keep: `dev/test_states.py` "the status text and the dashboard data carry one answer"; `dev/test_planted_bug.py` "the copy is removed when the test runs past its limit"; `dev/test_init_update.py` "a name and runs are settings the update keeps"; `dev/test_init_scaffold.py` "a folder outside the project is refused". The last two may be misfiled musts.

## 3. Published evidence

| Source | Kind | Finding | Read |
|---|---|---|---|
| [Agent test patches](https://arxiv.org/html/2606.18168v1), Jun 2026 | Measured | 80.2% of 86,156 patches have weak or no explicit checks. It reads diffs by pattern. On new files, strong checks range from 18% (Codex) to 67% (Claude Code) | Full page, by extractor |
| [Beyond test presence](https://arxiv.org/abs/2607.12068), Jul 2026 | Measured | Weak checks: agents 14.6%, humans 11.9%. The gap is small | Abstract and parts |
| [Value of agent tests](https://arxiv.org/html/2602.07900v2), Apr 2026 | Measured | Prompting for more or fewer tests did not significantly change tasks solved. Fewer tests cut input tokens 33 to 49% on two models | Most of page |
| [Over-mocking](https://arxiv.org/html/2602.00409v1), Feb 2026 | Measured | 36% of agent test commits add mocks, 26% of others | Most of page |
| [TEBench](https://arxiv.org/html/2605.06125), May 2026 | Measured | Agents fix tests that fail but miss stale ones (F1 36%) | Page, by extractor |
| [SpecBench](https://arxiv.org/html/2605.21384), 2026 | Measured | Agents pass visible tests and miss held-out ones; the gap widens with code size, loosely (R² 0.21) | Page, by extractor |
| [Mutation and LLM tests](https://arxiv.org/abs/2607.22880), Oct 2026 | Measured | Mutation score tracks bug detection when the code is assumed correct, not when it is already buggy | Abstract, implications |
| [Critic loop](https://arxiv.org/abs/2607.23002), Jul 2026 | Measured, small | Naming surviving mutants to a model killed 78% of them, four subjects | Abstract |
| [Meta ACH](https://arxiv.org/abs/2501.12862), 2025 | Measured | Engineers accepted 73% of tests written to kill a named mutant | Abstract |
| [Agentic property tests](https://arxiv.org/abs/2510.09907), 2025 | Measured | 56% of the bug reports were valid | Abstract |
| [Test-driven agents](https://arxiv.org/abs/2603.17973), Mar 2026 | Measured, small models | Regressions 6.1% to 1.8% when told which tests a change affects; 9.9% when only told to do TDD | Search summary |
| [Test deletion](https://hifromajay.github.io/papers/msr25.pdf), 2025 | Measured, Java | 91.4% of deleted tests went because their code did; 7% were redundant | Abstract |
| [Böckeler, TDD in the loop](https://martinfowler.com/articles/exploring-gen-ai/tdd-in-the-agent-loop.html), 2026 | Experience, small | No clear quality gain from TDD, 3 to 8.5 times the tokens; prefers mutation testing | Page, by extractor |
| [Willison](https://simonwillison.net/guides/agentic-engineering-patterns/red-green-tdd/), Feb 2026 | Opinion | Use red/green; names no test to avoid | Page, by extractor |
| [Radar](https://www.thoughtworks.com/radar/techniques/mutation-testing), Nov 2026 | Opinion | Mutation testing at Adopt | Entry |
| [Google](https://testing.googleblog.com/2015/01/testing-on-toilet-change-detector-tests.html), 2015 | Opinion | Change-detector tests "provide negative value"; rewrite or delete | Full text |
| [Claude Code](https://code.claude.com/docs/en/best-practices.md) | Vendor guidance | Give a check to run; warns that chasing every review finding yields "tests for cases that can't happen" | Searched for test, mock |
| [Codex](https://learn.chatgpt.com/guides/best-practices) | Vendor guidance | Create tests "when needed"; does not say which | Page, by extractor |
| [Cursor](https://cursor.com/blog/agent-best-practices) | Vendor guidance | Test first, avoid mocks, do not let the agent edit the tests | Page, by extractor |

### What large projects tell agents

I searched the agent files of 29 open-source projects for test guidance. Five give a rule for what not to write:

- [opencode](https://github.com/sst/opencode/blob/HEAD/AGENTS.md): "Skip permanent unit tests by default; only add one when asked or clearly warranted (security/auth boundary, durable state, or public contract)." Verify with throwaway scripts. On a broken test, "update the test only when the contract intentionally changed, or ask to delete it if obsolete."
- [Next.js](https://github.com/vercel/next.js/blob/HEAD/AGENTS.md): "Avoid unit tests that map directly to the implementation, except for complicated algorithms." Temporary ones are not committed.
- [uv](https://github.com/astral-sh/uv/blob/HEAD/AGENTS.md): check first whether an existing test covers it; do not repeat tests for every flag spelling; prefer snapshots of command output.
- [Airflow](https://github.com/apache/airflow/blob/HEAD/AGENTS.md): every test must fail without the change; no tests for logic that was already there; parametrize similar inputs.
- [Bun](https://github.com/oven-sh/bun/blob/HEAD/CLAUDE.md): a test that passes on the old build is not valid; about 1 second a test.

This is practice, not proof: none publishes a measured result.

### Not found

No study of how agent-built suites grow over months, or what they cost to keep. Nothing usable from Aider, Addy Osmani or a primary Kent Beck text; his reports of agents deleting tests reached me second-hand.

## 4. Recommendations

### a. Which kinds to keep

| Option | For | Cost |
|---|---|---|
| 1. The three kinds | Smallest suite | In KODA, deletes about 2,500 tests; 11 of the 81 incidents were caught only by tests it would delete. This understates the loss, since many of KODA's marked tests prove mechanism too |
| 2. Three kinds plus four: a completeness check; an agreement check between two parts or two versions; one real end-to-end path per command; a table for logic with real branches | Keeps completeness checks, which caught about four times as many incidents per test as unit tests; near the practice at Next.js and uv. How much of KODA's unit-test catching it keeps is not measured | A few more kinds to explain |
| 3. No list, only the question in b | Lightest | More judgment, less consistent |

I favour 2, with b as the test. In every option refuse: a test that restates a constant, a prompt or source text; one that only checks a mock was called; one more variant that belongs in a table; one built on a hand-made fake where the real code could run.

Replay cases and simulator rounds belong in none of these. They are measurements with noise, so report them and do not let them block.

### b. The question

> Name the wrong result a user or another part would see if this failed. Did it fail without the change? Does it run the real code? Does no existing test already fail for it?

Four yeses keep it; any no drops it or folds it into a table. "Failed without the change" comes from Airflow, Bun and opencode. The rest rests on KODA's and Purlin's samples and has not been tried as an instruction.

### c. Holding growth down

| Option | Evidence | Cost |
|---|---|---|
| Print tests, tests per 100 code lines and suite time at each release | KODA's ratio was the signal that nothing had exploded | Very small |
| Time budget, applied to the slowest 1% | They take 37% of KODA's time | Small |
| Tables for variants | A third of Purlin's sample | A failing row says less |
| Mutation sampling of plain tests at a release | Good evidence as a measure when the code is correct | Minutes to hours; sample only |
| Delete tests with the code they cover | 91.4% of deletions in the Java study | None |

I would not set a cap on the count. Nothing I found supports a number.

### d. A plain test fails after a deliberate change

Repair it when its claim still holds, delete it when the change removed the claim, and name which in the commit. Ask only when the change was not meant to touch that behaviour. Asking each time is safest but slow; always repairing keeps dead tests alive. Agents also miss tests that go stale without failing, so removing a feature needs a search for its tests.

### e. Light tracking

One line, "plain tests: N pass, M fail, T minutes", with a red one stopping a sign-off as a warning or a refusal. That is the owner's choice. It costs no marker and stops deletion from going unseen: a drop in N shows. Completeness checks for access or privacy deserve a second look as musts.

### f. What could not be measured

- Defects prevented, or what KODA would have been without its tests.
- Anything before 11 December per test, and TypeScript catches.
- Whether the question in b changes what an agent writes. A trial of 20 changes with and without it would show.
- Regressions caught by replay, simulator rounds or the dog: they are not in the per-test records.
- Label reliability: one reader for every hand-read sample.

## Appendix: scripts

In the same folder: `inv.py` (inventory), `kind.py` (kinds), `jobs.py` and `ep.py` and `an.py` (catches), `cost.py` (time), `qual.py` and `sim.py` (duplicates), `samp.py` (the 160), `pj.py` (Purlin join and the 80). No checkout was changed and none of KODA's tests or builds were run.

Verdicts on the 80, by index printed by `pj.py`. Keep: 1, 2, 3, 8, 14, 17, 20, 22, 24, 31, 33, 34, 37, 42, 46, 48, 49, 54, 60, 61, 64, 70, 74, 75, 77. Table: 0, 7, 13, 15, 16, 21, 23, 25, 28, 32, 35, 36, 38, 39, 40, 43, 44, 45, 47, 51, 55, 62, 63, 66, 68, 72. Saved output: 4, 5, 6, 9, 10, 12, 18, 19, 27, 29, 41, 50, 53, 56, 57, 58, 59, 65, 67, 69, 71, 73, 76, 79. Drop: 11, 26, 30, 52, 78.
