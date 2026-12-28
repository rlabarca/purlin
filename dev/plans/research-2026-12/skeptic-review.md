**Verdict:** Purlin is relevant, but not as a spec-driven development tool. Its checking half fits where the field is going. Its authoring half carries the costs critics describe, and nothing shows it beats plain Claude Code.

I worked from the 0.11.0 checkout. I read several papers only as abstracts or partial text, marked † in the sources.

## 1. The strongest arguments against, applied to Purlin

**Specs assume you learn nothing while building.** Kent Beck says most SDD descriptions put the whole specification before implementation. Fowler agrees that the learning loop is essential (January 2026, opinion).
- **Partly lands.** One rule can be added at a time and rules change freely. But `purlin:build` works from proofs that already exist, and rewording one rule puts that whole spec out of date.

**Specs rot into a second, drifting copy of the system.** Eisele wants a short change brief that expires, leaving code, schemas and tests (August 2026, opinion). In a study of 266 repositories, 81.5% of spec files had one recorded commit, though the authors say this cannot measure decay.
- **Partly lands.** The fingerprint catches changes a prose spec would miss.
- It covers only files named in `> Scope:`, which is optional. Code outside it goes stale silently.
- It shows that something changed, not whether the rule is still right.

**You review markdown instead of code.** Böckeler found spec-kit's files repetitive and said she would rather review code (October 2025, hands-on opinion). Thoughtworks now reportedly lists AI documentation sprawl under Caution.
- **Lands hard on Purlin's own use.** Its repository holds about 149,000 words of specs, with 1,025 rules and 2,266 proofs, for about 38,000 lines of non-test script code.
- The median rule is 43 words and the longest is 179. The docs' example rules run about ten.

**There is no evidence that specs reduce defects.** A study of 88,052 pull requests found no significant reduction (October 2026). Its "specs" were mostly ticket links, so SDD tools remain untested.
- **Lands as a burden of proof.** Purlin's cost trial compares Purlin with Purlin, with no arm without it.
- Its audit of itself found 136 real test gaps and no defect in the code.

**Agents satisfy visible tests without doing the job.** In SpecBench, every frontier agent saturated the visible tests. The gap to held-out tests grew 28 points per tenfold increase in code size (May 2026, evidence).
- **Lands, and matters most.** One session can write the code and the tests with every proof in view.
- The audit catches weak tests. It does not catch code fitted to the listed cases, or features that fail in combination.

**Correct behavior cannot be fully specified.** Osmani says you can't write a test for behavior you haven't thought to specify (March 2026, opinion).
- **Lands on everyone.** Purlin admits it does not compare approved requirements with its rules. `Tests: met` can still read as more than it means.

## 2. The next 12 to 24 months

**What the sources support**
- **Longer runs.** METR puts 50% time horizons near 40 hours, doubling about every 3.6 months, with wide uncertainty. Judgment still lags.
- **Verification becomes the constraint.** Anthropic's compiler experiment needed a "nearly perfect" verifier. DX finds organizations with 80% or more AI-authored code wait about twice as long for first review; that is a correlation.
- **Test strength goes mainstream.** Thoughtworks moved mutation testing to Adopt in November 2026. In one study, 80.2% of agent-written test patches had weak or no explicit checks.
- **Light specs survive.** OpenSpec moved to Trial, with a warning about upkeep.
- **Regulators ask for review and traceability.** An FDA letter faulted AI-generated specifications used without quality-unit approval. Canada's OSFI wants AI-generated code validated before production. EU Annex 22 was not final in anything I found.

**Bets that get stronger:** the audit, results that expire, evidence outside the chat, and results per model for prompts.

**Bets that get weaker:**
- Hand-tended rule numbering and per-feature ceremony.
- Claude Code exclusivity.
- Specs as steering, since better models need less of it.
- One planted bug per proof, since agents can now run mutation testing in their own loop.

Formal verification is improving on benchmarks. I found no sign it will displace ordinary tests in business software in this window.

## 3. What Purlin is for

Purlin is a ledger. It ties a sentence a non-programmer can judge to a test, records what that test saw and on which code, and withdraws the claim when the code changes. Then it tries to embarrass the test. The durable part is that chain: claim, check, result, expiry and a challenge to the check. The fashion is the "spec-driven development" label and the idea that every feature deserves a numbered spec. A skeptic should treat it as acceptance tests with provenance, not as a way to program in English.

## 4. Changes, ranked

1. **Run the missing experiment.** Compare plain Claude Code, Claude Code with test-first prompting, and Purlin. Use real repositories, multi-week changes and hidden acceptance tests. Report escaped defects, human minutes and tokens, and publish a null result.
2. **Add held-out proofs.** Let a person or a separate session write scenarios the builder cannot see, run them outside its workspace, and report visible and held-out results separately. Include scenarios that combine features.
3. **Move the product to the pull request.** Show one page: rules changed, proofs reworded alongside their tests, weak rules, and changed code no scope covers. Add an optional check that fails on `not met`; today `purlin_status.py` exits 0 either way.
4. **Make rules few and risk-based.** Cap rule length, warn on specs that restate code or printed text, and support retiring rules that no longer earn their place. Cut Purlin's own specs first, as the demonstration.
5. **Open the evidence layer.** The scripts are plain Python, so support other agents, import OpenSpec and Kiro requirements, accept Stryker, PIT and mutmut results, and export in-toto test-result attestations.

**Stop doing:**
- Leading with "spec-driven development". Lead with "evidence that AI-written code does what was asked".
- Presenting a 99% strong share as an achievement. It invites tuning tests to the auditor.
- Adding workflow surface, such as number claims and monorepo rules, ahead of proof that the core works.

## 5. Verdict

**Worth it today:**
- Small teams using Claude Code who must show someone else, requirement by requirement, what was tested. That includes GxP-adjacent and medical software teams with their own quality system.
- Teams shipping prompts or skills that need repeatable results per model.
- Long-lived rules where a silent regression is expensive: money, permissions, retention.

**Overhead:**
- Prototypes, solo projects and exploratory interface work.
- Teams with strong tests and CI, who could add mutation testing on changed code and get much of the audit's value.
- Mixed-agent organizations.

**Adoption is unproven.** The public repository shows 11 stars, 2 forks and no issues. I found no independent user report, though I did not search for one specifically.

**I would become more positive if** the experiment showed materially fewer escaped defects at equal human time, or if an outside quality team used a package in a real audit.

**I would become more negative if** held-out failures were as common with Purlin as without, if outside teams stopped updating rules within three months, or if coding platforms shipped expiring evidence themselves.

**What I could not find:** a controlled trial of SDD tools on long-lived codebases, regulator guidance specific to coding agents under IEC 62304 or ISO 26262, or FINRA or FCA statements on AI-written code.

## 6. Sources

**Evidence**
- [Specification artifacts do not reduce defects, ESEM](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ESEM.2026.84), Oct 2026 †
- [SDD as prescribed and as practiced](https://arxiv.org/html/2608.25202), Aug 2026, revised Nov †
- [SpecBench](https://arxiv.org/abs/2605.21384), May 2026, revised Sep †
- [Agent-authored test patches](https://arxiv.org/html/2606.18168v1), Jun 2026
- [METR capability update](https://metr.org/blog/2026-11-20-q4-2026-capability-update/), Nov 2026 †
- [DX review data](https://getdx.com/blog/code-review-bottleneck/), Dec 2026, vendor
- [Anthropic C compiler](https://www.anthropic.com/engineering/building-c-compiler), Feb 2026, vendor case study

**Opinion and practitioner judgment**
- [Fowler quoting Beck](https://martinfowler.com/fragments/2026-01-08.html), Jan 2026
- [Böckeler on Kiro, spec-kit and Tessl](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html), Oct 2025
- [Eisele, specs need an exit strategy](https://www.oreilly.com/radar/when-ai-writes-the-code-specifications-need-an-exit-strategy/), Aug 2026
- [Osmani, comprehension debt](https://addyosmani.com/blog/comprehension-debt/), Mar 2026
- Thoughtworks Radar: [mutation testing](https://www.thoughtworks.com/en-us/radar/techniques/mutation-testing) and [OpenSpec](https://www.thoughtworks.com/radar/tools/openspec), Nov 2026
- [Secondary summary of Radar 35](https://www.onext.es/en/insights/thoughtworks-radar-35-what-to-adopt-agents/), Nov 2026, the source for the Caution entry

**Regulatory**
- [DLA Piper on the FDA letter](https://www.dlapiper.com/en/insights/publications/2026/04/fda-warning-letter-highlights-risks-of-using-ai-in-drug-manufacturing), Apr 2026, secondary
- [OSFI bulletin](https://www.osfi-bsif.gc.ca/en/risks/technology-cyber-risk-management/technology-risk-bulletin/generative-agentic-artificial-intelligence-implications-technology-cyber-security-operational), Jul 2026
- [PharmTech on Annex 22](https://www.pharmtech.com/view/ai-pulse-check-annex-22-favors-static-models), Nov 2026

**Purlin:** `README.md`, `docs/`, `skills/build/SKILL.md`, `references/` and `specs/` under `/Users/richlabarca/LocalCode/purlin-wt/followup`. The spec counts are my own, taken from the tracked files of the root and dashboard projects. I changed no files.