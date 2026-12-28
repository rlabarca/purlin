Specs drag KODA down mainly through merges, size and rules that never needed to be rules. They paid at contracts, limits and regressions. Nothing here shows they reduce defects overall. No checkout was changed.

## 1. Literature

I read the ESEM paper's text by targeted search and most other pages through a page extractor. The Radar's OpenSpec and instruction-bloat entries and the traceability experiment are the thinnest reads.

| Source | Kind | Finding |
|---|---|---|
| [ESEM](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ESEM.2026.84), Oct 2026 | Measured | 88,052 pull requests, no defect reduction. 97.5% of its "specs" were ticket or document references; 24 pull requests had a filled requirements section. |
| [SDD as practiced](https://arxiv.org/html/2608.25202), Nov 2026 | Measured, plus 21 interviews | Median repository: 19 specs of 673 words. It says commit counts cannot show decay. Most users skip specs for small fixes and prototypes. |
| [SpecBench](https://arxiv.org/html/2605.21384), Sep 2026 | Measured | Agents pass visible tests and miss held-out ones. |
| [Agent test patches](https://arxiv.org/html/2606.18168v1), Jun 2026 | Measured | 80.2% have weak or no explicit checks. |
| [Agent config files](https://arxiv.org/html/2606.09090), Jun 2026 | Measured | 23% of 356 repositories hold a stale reference, but only 64% of sampled hits were genuine. |
| [AGENTS.md evaluation](https://arxiv.org/html/2602.11988), 2026 | Measured | No significant gain in success; cost up about 20%. |
| [Config file size](https://arxiv.org/abs/2605.10039), May 2026 | Measured | File size had no detectable effect on compliance. |
| [IFScale](https://arxiv.org/abs/2507.11538), Jul 2025 | Measured | Best models followed 68% of 500 simultaneous instructions. |
| [Contradictory docs](https://developer.microsoft.com/blog/do-inconsistent-docs-hurt-ai-coding-agents/), Nov 2026 | Measured, small | One stale page raised median tokens 38%. |
| [Traceability experiment](https://dl.gi.de/items/690677a5-bbad-45af-8843-2380ea5ee92f/full), 2015 | Measured | 71 subjects: 24% faster, 50% more correct with links. |
| [Böckeler](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html) Oct 2025, [Eisele](https://www.oreilly.com/radar/when-ai-writes-the-code-specifications-need-an-exit-strategy/) Aug 2026, [Osmani](https://addyosmani.com/blog/comprehension-debt/) Mar 2026 | Opinion | Specs are repetitive, should expire, and cannot be complete. |
| Radar: [OpenSpec](https://www.thoughtworks.com/radar/tools/openspec), [instruction bloat](https://www.thoughtworks.com/radar/techniques/agent-instruction-bloat), Nov 2026 | Opinion | Trial, with an upkeep warning; Caution. |

**Corrections to the skeptic's review**
- SpecBench's 28 points is the 90th-percentile gap, not the average, and the fit is loose (R² 0.21).
- The Caution entry I could confirm is instruction bloat. Documentation sprawl appears as a warning inside OpenSpec.

I found no 2025-2026 study of requirements volume against defects, or of traceability cost in regulated software.

## 2. Measurements

| | KODA (41 days) | Purlin |
|---|---|---|
| Specs / rules / proofs | 363 / 4,308 / 6,659 | 48 / 1,025 / 2,266 |
| Spec words | 675,872 | 149,082 |
| Words per code line / test line | 2.0 / 2.9 | 3.8 / 3.2 |
| Rules per spec, median / largest | 12 or fewer / 234 | about 15 / 80 |
| Words per rule, median | 62 | 42 |
| Rules over 60 words | 51% | 24% |
| Commits touching a spec | 2,839 | 1,269 |
| ...with no code change | 34% | 50% |
| ...with a Claude trailer | 93% | 99% |
| Rules added / removed / reworded | 4,793 / 466 / 3,525 | 3,086 / 2,061 / 4,364 |
| Proofs per rule: 5 or more | 117 rules | 52 rules |
| Rules with a near twin (60% shared words) | 15 | 27 |
| Rules quoting 3+ words found verbatim in code or config | 411 (10%) | 232 (23%) |
| Rules with no live test | 186 (4%) | 0 |
| Specs with committed evidence | 55 | 47 |

- **Largest specs:** in KODA, `control_app` (45,239 words), `unitree_adapter` (40,152) and `control_gateway` (26,598). In Purlin, `run_script` (13,544).
- **Purlin's word ratio is inflated,** because much of its product is prose.
- **Numbering gaps mislead in KODA.** Split specs copied the old `Highest-Rule`, so I counted removals from history.

## 3. Five findings on drag

**1. Specs are a major merge hotspot.** I replayed KODA's 2,713 merges. Of those, 500 conflict, 216 of them in a spec, and 120 in specs alone. In up to 100 of the 408 merges where both sides changed one spec, both had given the same new number to different text.

**2. Conflict rate rises with spec size, under parallel work.**

| Rules in spec (KODA) | Conflicts per 100 changes |
|---|---|
| 0-10 | 0.8 |
| 11-25 | 2.7 |
| 26-50 | 4.7 |
| 51-100 | 7.3 |
| over 100 | 10.3 |

Purlin's own specs of 51-100 rules show 0.3. Size alone is therefore not the cause; busy files also tend to be big.

**3. Specs regrow after pruning.** Purlin's weight pass on 1 October cut 698 rules to 408, by its commit message. By my count it stood at 433 that day and 1,025 now. Words per code line went from 2.8 to 3.8. KODA adds ten rules for each one it removes.

**4. Many KODA rules fail KODA's own test for a rule.** Its rule N360 keeps specs for safety, privacy, contracts, bring-up and data capture. I classified 40 random rules by hand: 22 were mechanism, tooling or layout (55%, roughly 40-69%). This was one reader, working from truncated text.

**5. The evidence ledger is unused in KODA.** Its newest committed record is dated 3 December and nearly all date from 21-22 November; 9,136 non-merge commits followed. KODA relies on its own build gate.

**Cost to an agent.** Changing one behaviour in `control_app` means 63,042 tokens for the spec (estimated with an OpenAI tokenizer). With the build skill, agent file and `CLAUDE.md` it is about 74,000. With every reference the build skill names, it is roughly 115,000, over half of a 200,000-token window.

## 4. Where specs paid

- **Protocol and state:** `specs/robot_interface/body_status.md` PROOF-18 failed on main, and the sim's reset code was fixed (`5c87ab743`).
- **Interface behaviour:** `specs/control/control_app.md` PROOF-140 failed on iPad, and `AppShell.svelte` was fixed (`c899a7611`).
- **Agent behaviour:** `specs/near_robot/executive_runner.md` PROOF-106 went red after another branch landed, and the runner was fixed (`1bd1d8f23`).
- **Shared data:** `specs/memory/memory_memory.md` RULE-108 makes an older release refuse a newer store. The KODA agent says it protected real data; I confirmed the rule, not the incident.

**Broader signals**
- 126 of 307 KODA specs with a usable scope had a later fix commit touching both their code and a marked test. For 108, at least one such fix left the spec text alone. In Purlin it was 30 of 47, and 22.
- Of 139 commits that look like build-gate fixes, 67 changed code and 49 changed only tests or specs. A red gate was often a stale statement rather than a defect.
- Marked tests are 71% of KODA's Python tests and 73% of those that failed in a recorded job. **A marker did not make a test more likely to catch something.**

**Against the KODA agent's testimony**

| Its claim | Repository |
|---|---|
| Collisions hurt most | Supported |
| Rules are mostly added | Supported |
| A 440-rule spec | Wrong: `navigation` holds 107 rules; 440 is its highest number |
| Agents read it by section | It has only two, Rules and Proof, so they must be searching |
| No rule covered RULE-87 combined with the collision monitor | Partly wrong: RULE-87 names the monitor and requires the stop. It sets no limit on duration. |
| Behaviour rules remain | About 32 quote something he says, by a loose search; none in my sample of 40 |
| Rules restate config | 478 name a numeric config key; 192 of those also state a number |

## 5. Where specs stop being useful

These are proposals to test. Only the first has a measured gradient behind it.

1. A spec above about 50 rules, edited by parallel branches, conflicts at least nine times as often per change as one of 10 or fewer.
2. A rule over 60 words usually makes several claims and should split or shrink.
3. A rule whose quoted text appears verbatim in the code restates it, unless another program or team reads that text.
4. A rule about layout, wording, simulator looks or report tools belongs in a plain test or screenshot check.
5. A rule naming a config key and its value goes stale when the value is tuned.
6. A rule with no live test is only prose.
7. A rule unchanged through 20 or more commits in its scope needs a look: 1,331 of 3,107 in KODA. It may be stable or stale.

**Kinds that kept their value:** safety limits, privacy and permissions, contracts between components, shared data formats, and deliberate limits an agent would otherwise tune away. Neither codebase let me test money rules.

## 6. Options

| Option | Cost | Support |
|---|---|---|
| Collision-proof ids, or one file per rule | Format change and migration | Strong: finding 1 |
| Drop or derive the `Highest-` lines | Small; needs another guard against reuse | Moderate: they conflict in 126 merges but are the sole cause in 15 |
| Warn on spec size and rule length | Small; may cause splits that only move text | Moderate |
| Ask "core, mechanism, behaviour or config?" before a rule is added | One more step per rule | Moderate: KODA's table and my sample |
| Report rules with no live test and rules quoting code | Small; false alarms on real contracts | Moderate |
| Give agents one rule and its neighbours, not the whole spec | Medium; may miss contradictions | Moderate on cost, none on quality |
| Expiry or periodic review of rules | Human time | Weak: opinion, plus Purlin's regrowth |
| Trial with and without specs | Highest | It would fill the largest gap |

## 7. Questions for you

1. Is a spec a permanent record of the system, or a list of what must never break?
2. Should Purlin refuse a rule, or only advise?
3. If KODA gets value without committed evidence, is the ledger only for people who must show someone else?
4. Which matters more in a large project: stable ids for briefs, or prose a person reads?
5. What did Purlin lose when it cut 698 rules to 408? If nothing, why did they return?
6. Would you accept an unmarked test as the right home for most mechanism?

## 8. What I could not measure

- **Defects prevented, or time spent.** There is no arm without specs. The KODA agent's 10-20% bookkeeping estimate is testimony.
- **Whether a rule is still true.** I measured change, not correctness, and did not recompute fingerprints.
- **Regressions against planned red tests.** Job failures mix both, and I matched only Python tests that still exist.
- **Conflicts hidden by rebases.** My count is a floor; replays also cannot show how each was resolved.
- **Scope accuracy.** 37 KODA specs name paths that no longer exist, and broad scopes inflate the later-commit counts.
- **Long-term decay.** KODA is 41 days old.
- **Traceability completeness against defects.** I could not open Rempel and Mäder (2017), the closest study.