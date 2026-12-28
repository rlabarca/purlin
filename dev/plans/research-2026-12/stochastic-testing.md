## Stochastic proofs in Purlin: research and design review

I read the checkout and changed nothing. I took Purlin's behaviour from its specs and docs, and read code only in `scripts/ai/purlin_ai.py`. The probabilities are my own binomial arithmetic and assume independent runs. Bracketed numbers refer to section 6.

**Fix now, whatever you decide.** `docs/audit.md` and `docs/audit-research.md` cite Norman, Rivera and Hughes (2606.19544). arXiv withdrew it on 3 November 2026 for not meeting its "research content quality standards". [1]

**Your project's case.** Scores of 2, 5 and 4 of 8 fit one unchanging rate (exact test, p = 0.46). Pooled, they are 11 of 24, a plausible rate of 28% to 65%. A bar of 18 of 24 would fail that behaviour about 99 times in 100. It is unreliable, and a bar would say so rather than excuse it.

### 1. Consensus and disagreements

**Largely agreed**
- Run several trials in clean environments, and expect regression evals near 100%. [2, opinion]
- Temperature 0 does not remove variation: 1,000 identical requests gave 80 different outputs. [3, measured]
- Agent benchmark scores moved 2.2 to 6.0 points between identical runs. [4, measured]
- Grade what the agent produced, not its path. [2, opinion]
- Use pass/fail, one criterion per judge, checked against human labels. [2, 5, 6, opinion]
- Changing a judge's version shifts its severity: five of five contrasts. [7, measured, preprint]

**Disputed**
- **Fixed bar or own history.** Claude Code, promptfoo and Pydantic ship thresholds, all defaulting to 100%. [8, 9, 10] One replay of 39,093 CI runs favours comparing with the base branch: false alarms fell from 16% to 0.3%. [11, measured, vendor blog]
- **How many trials.** Advice ranges from 3 to 5 [12] to about 100 for detecting a 10-point drop. [13, single-author preprint]
- **Early stopping.** UK AISI reports 57% to 97% fewer trials. [14, measured]
- **Same-model judges.** Husain and Shankar call them usually fine. [5] One study attributes about 90% of measured self-preference to judge uncertainty. [15, measured]
- **Judge panels.** Nine judges were worth about two independent votes. [16, measured, preprint]

**Not found**
- An agreed CI pass rate.
- Google guidance on statistical reruns.
- METR's number of runs per task.
- A final EU Annex 22.
- Regulator rules written specifically for an LLM judge of software tests.

### 2. Does Purlin's philosophy hold?

| Position | Verdict | Reason |
|---|---|---|
| Every run must pass | Holds as the default | It matches the tools' defaults [8, 9, 10], but some behaviours need a declared bar. |
| Three runs | Holds with a change | Three of three passes a 70%-reliable behaviour 34% of the time. It is a smoke check. |
| Per-model results | Holds | Never pool models. |
| One sentence, reads `graded` | Holds with a change | The design is sound, but nothing records whether the grader agrees with people. |
| Outputs kept by sha256 | Holds with a change | Folders stay on one machine until a sign-off. Failed outputs matter as much as passing ones. |
| The audit plants a wrong output | Holds with a change | One grading of one output is a single draw from a variable grader. |
| Results carried while unchanged | Holds with a change | A provider or the `claude` program can change behind an unchanged fingerprint. |
| **A failed model runs again under `--all`** | **Out of step** | This is retry until green. |

On that last row, RULE-131 carries only passing models. A failed one reruns on identical inputs and its section is replaced. A 70% behaviour passes 18 of 24 on 39% of first attempts, but 77% within three. LaunchDarkly's guidance forbids rerunning to change a gate result. [17, opinion]

### 3. Design

**Tag**

```
@ai(claude-opus-5-5, runs=24, pass=18)
```

- Use a count, not a percentage, so nothing is rounded.
- `pass=` requires `runs=` in the same tag. Otherwise a settings change would move the bar.
- There is no project-wide bar. With no `pass=`, every run must pass, as today.
- `pass=` of zero, or above `runs=`, is a spec to repair.
- The bar applies to each model separately and joins the fingerprint, so lowering it forces new runs.
- By the documented format, an older Purlin should reject the tag, so it fails closed.
- *Risk:* people lower bars to get green. Drift and the sign-off should show every bar change.

**Evidence, per model**
- Add `bar`, beside the existing `passed`, `of` and per-run results.
- Add the model id the provider reported, for the tested model and the grader. Today only the tag's name is kept.
- Add the `claude` program version, a sha256 of the grader's instructions, and a separate sha256 of `input/`. Today one hash covers input and output together.
- Add tokens and duration, not money.
- Add `earlier`: every completed set on the same fingerprint, with its count, time and commit.
- *Risk:* larger files and a format version bump.

**Status and sign-off**

```
PROOF-4  passed  19 of 24, bar 18, on claude-opus-5-5
PROOF-4  failed  16 of 24, bar 18, on claude-opus-5-5
40 rules. 40 pass their tests, 2 of them at a pass bar.
```

- Keep the words `passed` and `graded`, but never print them without the count and bar.
- The sign-off lists each barred proof: `5 of 24 runs failed. Runs like these fit a true rate from 60% to 91%. Earlier on the same inputs: 16 of 24.`
- *Risk:* signers read "bar 18 of 24" as "75% reliable". The range prevents that.

**Regression or noise**
- Purlin should hold the bar, the counts, the range and the last signed count (`was 23 of 24 at 1afe9c7`). Only the bar decides.
- Significance tests, sequential stopping, trends and judge calibration stay outside, reading the evidence files.
- With 24 runs, a fall from 21 to 14 is borderline significant (p = 0.049). A fall from 21 to 15 is not.
- *Risk:* a slow decline above the bar still passes. The earlier count makes it visible.

**Carrying and rerunning**
- Carry a complete result, **pass or fail**, while spec, prompt, inputs, tests, model, grader and bar are unchanged.
- Rerun on any change, on a missing run, or on `--clean`. A `--clean` rerun keeps the earlier set on record.
- A changed reported model id or program version should read as due again.
- *Risk:* one unlucky set stays red until something changes or someone reruns openly. That is the intended cost.

**Flaky on purpose or by accident**
- Only `@ai` takes a bar. An ordinary test never does.
- A test `error`, such as a setup crash, should not use up the bar's allowance. It makes the set incomplete.
- A session that hits 1800 seconds currently reads "model not reached". It may be the skill looping, so report timeouts separately.

**The audit at a 75% pass rate**
- The planted wrong output tests the check, not the prompt, so the pass rate does not matter. An exact check must catch it every time.
- For a graded proof, ask the grader three times and require three rejections.
- Real failed outputs are free extra probes. Replay one and expect failure.
- Do not plant bugs in the prompt itself. That costs a full set of runs per bug.

**Cost**
- AI proofs already wait for `--all`, and unchanged results carry.
- Print the number of model runs before starting.
- A small project keeps three strict runs, prefers exact checks, and sets a bar only where failures are tolerable.
- Stopping once the bar is decided gives the same verdict. It saves up to 25% on a good behaviour, but loses the full count. Leave it for later.

### 4. Documentation edits

- **`docs/testing-ai.md`**
  - Add "When some runs may fail", with this table for a bar of 18 of 24:

    | True rate | Chance of passing |
    |---|---|
    | 50% | 1% |
    | 60% | 10% |
    | 75% | 61% |
    | 90% | 99% |

  - Say that the bar sits below the rate you want, never at it.
  - Replace "every model run must pass" with "unless the tag sets a bar".
  - State the rerun rule and what the fingerprint cannot see.
- **`docs/graded-by-ai.md`**
  - Add "Check the grader against a person": label passing and failing outputs, and count both kinds of mistake. Practitioners suggest 100 to 200 labels per failure mode. [5]
  - Say that a new grader version is a new instrument.
- **`references/spec_quality_guide.md`**
  - Keep "never change `runs` to get past it", and add `pass`.
  - Set the bar before the first run, with a reason.
  - Refuse a bar on safety, privacy, permission or "never" rules.
  - Split a mixed rule into a strict proof and a barred one.
- **Audit pages:** remove or replace the withdrawn citation.

### 5. Decisions for the owner

1. **After a proof misses its bar, may someone simply try again?** Recommend yes, but only by explicit request, with every attempt shown at sign-off. This is slower than today, but a pass means something.
2. **Should that also apply to today's all-must-pass proofs?** Recommend recording attempts for them now and leaving their rerun behaviour alone. Existing projects see no change, but part of the loophole stays.
3. **Should a tolerated failure be visible in the headline?** Recommend yes. The summary is longer, but no signer is surprised.
4. **May any rule tolerate failures?** Recommend that Purlin warns on "never" rules and lets your procedures decide. Refusing outright is safer but would misjudge some wording.
5. **Should ordinary tests that vary get a bar?** Recommend no. Some legitimate randomised tests must do their own counting, but broken tests cannot hide.
6. **Must a grader be checked against people before sign-off?** Recommend showing "not checked against a person" without blocking. Regulated teams can require it. Blocking is stronger, but small teams would drop graded proofs.
7. **Should old results expire?** Recommend showing their age and rerunning everything for a release. Automatic expiry catches silent model changes but costs runs.

**On regulated use.** The draft Annex 22 limits critical manufacturing use to static, deterministic models and wants acceptance criteria set before testing. [18] The FDA's August 2026 discussion paper reportedly applies adjudicator independence to an LLM adjudicator too. [19] I read both through secondary articles, so check the originals before quoting them.

### 6. Sources

1. [arXiv 2606.19544](https://arxiv.org/abs/2606.19544), withdrawn 3 Nov 2026
2. [Anthropic, Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents), 9 Jan 2026
3. [Thinking Machines, Defeating nondeterminism](https://thinkingmachines.ai/blog/defeating-nondeterminism-in-llm-inference/), 10 Sep 2025
4. [On Randomness in Agentic Evals](https://arxiv.org/html/2602.07150v2), Mar 2026
5. [Husain and Shankar, Evals FAQ](https://hamel.dev/blog/posts/evals-faq/), modified 28 Nov 2026
6. [Eugene Yan, Product evals](https://eugeneyan.com/writing/product-evals/), 23 Nov 2025
7. [LLM Judges as Raters](https://arxiv.org/abs/2608.29517), revised 15 Dec 2026
8. [Claude Code plugin evals](https://code.claude.com/docs/en/plugin-evals), undated
9. [promptfoo command line](https://promptfoo.dev/docs/usage/command-line), undated; its 100% default comes from a [third-party guide](https://devtoolhub.com/test-llm-prompts-in-github-actions/)
10. [Pydantic Evals with pytest](https://pydantic.dev/docs/ai/evals/how-to/pytest/), undated
11. [Garm, How noisy are LLM evals in CI](https://dev.to/garmdotcom/how-noisy-are-llm-evals-in-ci-16e9), 8 Dec 2026
12. [Braintrust, Nondeterminism](https://www.braintrust.dev/foundations/how-to-deal-with-nondeterminism), 2026, opinion
13. [AgentAssay](https://arxiv.org/html/2603.02601), 3 Mar 2026
14. [UK AISI, Optimal stopping](https://www.aisi.gov.uk/blog/optimal-stopping-spending-evaluation-compute-where-it-counts), 27 Aug 2026
15. [Are LLM Evaluators Really Narcissists?](https://arxiv.org/html/2601.22548v2), Feb 2026
16. [Nine Judges, Two Effective Votes](https://arxiv.org/abs/2605.29800), 28 May 2026
17. [LaunchDarkly, pass^k](https://launchdarkly.com/blog/measuring-agent-consistency-with-passk), 13 Nov 2026
18. [Pharmaceutical Technology on Annex 22](https://www.pharmtech.com/view/europe-tried-to-ban-generative-ai-from-critical-gmp-the-ban-may-not-survive-it-does-not-matter-), 13 Aug 2026, commentary
19. [Innolitics on the FDA paper](https://innolitics.com/articles/fda-generative-ai-medical-devices-discussion-paper/), 18 Aug 2026, commentary