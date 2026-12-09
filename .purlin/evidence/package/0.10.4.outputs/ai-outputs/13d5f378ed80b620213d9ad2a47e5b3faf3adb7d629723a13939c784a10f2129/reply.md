I stopped before changing anything because RULE-3 can't be strengthened the way it's currently specified.

**The problem.** The audit planted a bug at `src/intake.py:17`, changing the age calculation to `return int(round(seconds / 3600))`, and the test still passed. The rule says ages are rounded down, so a sample received 25½ hours after collection should be 25 hours old. With the bug it comes out as 26. The test misses it because it takes its expected value from the code it's checking (`tests/test_intake.py:41`):

```python
assert record['age_hours'] == age_hours(collected, received)
```

The test can't simply be fixed. PROOF-5 says only that the sample "has its age in whole hours", without naming times or an expected age. The build skill says that when a proof names too little to write a real assertion, I have to stop, propose a sharper proof, and send it to `purlin:spec`. It doesn't let me make up a value for the test.

**Proposed new wording for PROOF-5:**

> - PROOF-5 (RULE-3): A sample collected at `2026-03-01T08:00` is received at `2026-03-02T09:45`, 25 hours 45 minutes later; its age is `25` hours

I picked 45 minutes past the hour rather than 30 because rounding to the nearest hour gives 26 for that time under any rounding method. That makes it a firm check that ages are rounded down.

**Once the spec is changed,** I'll make the test assert `record['age_hours'] == 25` for those times. Then I'll run `purlin:test sample_intake` and `purlin:audit sample_intake RULE-3 --settle`.

I also noticed two problems in tests outside RULE-3 that I left alone:
- **PROOF-7:** the test (`tests/test_intake.py:54`) uses a receipt time of `2026-03-04T07:00`, which is 71 hours. The proof says `08:00`, exactly 72 hours, so the test never checks the 72-hour boundary.
- **PROOF-11:** the test (`tests/test_intake.py:81`) prints the accession numbers but checks nothing, so it passes whatever the code produces.

These may be among the other two rules the audit marked weak.

→ Run: `purlin:spec sample_intake` to make PROOF-5's wording more specific, then `purlin:build sample_intake`