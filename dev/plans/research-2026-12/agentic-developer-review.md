# Independent review: should Purlin go the "musts" direction?

## Verdict

**Go, with named changes.** Fewer rules, git detection and a verdict command are right. The edit note, the "test changed under an unchanged rule" list and the verdict's baseline do not work as written.

I checked both repositories' git history, KODA's transcripts and Claude Code's hook documentation. Lines marked (reasoned) are judgment.

## What I measured

**The edit note cannot say what the plan promises.** In KODA, 68% of code files fall under some spec's scope. The median covered file carries 134 rules from 7 specs. In Purlin it is 55 rules from 3 specs.

The KODA coordinator says it would fire constantly. Half right: notes would fire on up to 85% of tool edits (I counted every test file), but the median session would see two. Shell edits trigger none. Content is the bigger fault: a pointer to 134 rules is no pointer.

**The softened-test signal is mostly noise.** I compared each Python test's body with its rule's text, commit by commit.

| | Purlin since 1 October | KODA, last week |
|---|---|---|
| Marked-test changes, one per marker | 1,361 | 612 |
| ...with the rule unchanged | 1,159 (85%) | 439 (72%) |
| Commits changing a marked test that would be flagged | 234 of 260 | 197 of 271 |
| Flagged changes that also have fewer assertions | 66 | 33 |

I read 24 flagged changes from each. Nearly all were honest: renames, fixtures, stronger assertions, deliberate changes. One real mismatch, in KODA: `4c1922b4c` dropped the "never said in the quiet" check while RULE-19 of `speaking` still required it. The spec was reworded later: a deliberate cut recorded late.

So the signal is real but rare. One KODA week gives a net list of 226 tests, or 19 with fewer assertions. That filter misses loosened values and changed helpers.

## 1. Would I install it?

**Small solo project: not yet.** In hour one I would like the marker and resent the reading. Recording one must loads the spec skill (2,353 words), which points to a 5,187-word guide. By week one I would ignore the card. By month one I would rely only on the list of musts, which a text file can hold. (reasoned)

**Large multi-agent project: yes, for two things:** the rule differences at a landing and the gate verdict. I would switch the edit note off on day one. (reasoned)

## 2. The three moments

**Defining: right place, wrong wording for sub-agents.** A worker handed one bug should not open a spec. I agree with KODA: a brief that names rules wins, and a worker reports a possible must to its orchestrator. Claude Code's documentation says to write injected text as facts, because command-like text can trigger its prompt-injection defenses.

**Maintaining: right idea, wrong trigger.** Fire when a marked test is edited, naming that one rule in full. Covered code should trigger nothing until a file carries a handful of rules.

**Final step: strongest, but underspecified.** "Since the last sign-off" means nothing to a project that never signs. "Passed on this commit" fails under partial runs. By the project's own trial, 2,548 of KODA's 3,468 rules would be unproven on day one, and a permanently red verdict is ignored.

## 3. Each piece

| Piece | Mark | Reason |
|---|---|---|
| Card | Change | Facts, not orders; separate sub-agent text |
| Note on a marked test or spec | Keep | One rule, once per session |
| Note on covered code | Cut | 134 rules per file |
| Once-a-session backstop | Cut | Fires on the first uncovered file, whatever the ask |
| Pre-push note | Change | Only what this push changed; silent otherwise |
| Git change list | Keep | Rules added, changed, removed, or left without a test |
| Softened-test list | Change | Rank it: fewer assertions, skips and deletions first |
| Verdict command | Change | Relative by default; whole project on request |
| `--trim` | Keep | On request, one spec at a time |
| Results local until hand-off | Keep | Removes commit noise; CI must read reports or run tests |
| Plain tests left to the project | Keep | Already how agents work |

**Missing:** a one-line way to add a must without loading the guide. **Delete first:** the covered-code note.

## 4. Does it still do the mission?

**Not by default.** For a project that never signs and has no gate, nothing establishes that the musts hold. That is acceptable if Purlin says so: "12 musts, not checked since Tuesday" is honest, while silence reads as fine. With the verdict in a gate, the mission is met as far as the tests are good. The plugin should never block; the project's gate should.

## 5. Against 30 lines of my own

Mine is an `invariants.md`, a `contract` test tag, CODEOWNERS on that folder and a CI job. It gives most of the value, and with branch protection it can require a review, which Purlin will not.

It cannot easily name the must that lost its last test, show the net change in musts across hundreds of commits, or carry the same record into a sign-off.

Those matter at KODA's size and in regulated work. (reasoned)

## 6. The judgment underneath

**Agents over-record.** The project's own sample found 23% of rules added since the October pruning met its yardstick, against 54% of survivors. The spec skill still says "at least three rules out" of one sentence. Until that line goes, no card will help.

**Too many musts** is fixable, but teaches everyone to skip the list. **A missed must** is silent, and ends trust. The closing report is the main catch, and with nobody watching, nobody reads it. (reasoned)

An agent allowed to reword a must for an ask can also reword one to get unstuck. Put removed and reworded musts first in the gate output.

## 7. Published context

| Source | Kind | What I read | Bearing |
|---|---|---|---|
| [AGENTS.md evaluation](https://arxiv.org/abs/2602.11988) | Measured | Abstract, by extractor | No general gain, over 20% more cost: keep the card tiny |
| [TDAD](https://arxiv.org/html/2603.17973v2) | Measured, small open models, no significance test | Page, by extractor | Naming the affected tests cut regressions from 6.08% to 1.82%; generic test-first advice raised them to 9.94% |
| [ImpossibleBench](https://arxiv.org/abs/2510.20270) and [EvilGenie](https://arxiv.org/pdf/2511.21654) | Measured | Search summary only | Test tampering is real and varies widely by model and setup |
| [Claude Code hooks](https://code.claude.com/docs/en/hooks.md) | Vendor reference | Relevant passages | Facts, not commands |
| [Böckeler](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html) | Experience report | Page, by extractor | Heavy flows; agents skip instructions |
| [Rulestack](https://dev.to/rulestack/your-claudemd-says-always-run-tests-hooks-are-how-you-actually-mean-it-1o9f) | Opinion | Page, by extractor | Reminders fade; gates do not |

These favor short instructions and hard gates. The direction mostly matches; the edit note does not. I found no independent measurement of notes injected on edits.

## 8. Three changes, and the likeliest failure

1. **Make the verdict relative.** Compare with main or the last release: musts added, changed, removed or newly unproven. Count a pass on the newest commit that changed the rule's code or test. Build this first.
2. **Cut the covered-code note.** Keep the one on a marked test, and rank the softened-test list.
3. **Make recording a must cost one line.** Remove the instructions that multiply rules before adding any that restrain them.

Of the plan's 12 phases, ship these first, try them at KODA's gate, and let that decide the rest.

**Likeliest failure in the field:** the rules regrow, every signal fires on everything, and agents and owners stop reading. Purlin then stays installed and unread.
