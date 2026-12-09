I looked at RULE-3's audit finding. I've stopped before changing anything, because the proof itself doesn't give a value to test against.

**The problem.** The audit replaced the hour calculation in `src/intake.py:17` with one that rounds to the nearest hour, and the test still passed. The test for PROOF-5 (`tests/test_intake.py:37`) is circular: it gets its expected age by calling `age_hours()`, the function it's supposed to be checking. So it can't fail.

**Why I haven't fixed the test.** The obvious fix is to assert the age is `25`, since the test's sample spans 08:00 to 09:30 the next day, 25.5 hours. But PROOF-5 only says the sample "has its age in whole hours". It names no number, so `25` would be a value I invented rather than one the spec states. The build rules say to stop here rather than guess, and not to reword the proof myself.

**Proposed new wording for PROOF-5:**

> PROOF-5 (RULE-3): A sample collected at `2026-03-01T08:00` is received at `2026-03-02T09:30`, 25 and a half hours later; its age is `25` hours

This makes rounding down testable: rounding to nearest would give 26. Once the spec has it, the test change is one line: `assert record['age_hours'] == 25` instead of comparing against `age_hours(...)`.

Nothing has been edited or committed.

**Do you accept that wording for PROOF-5?** If so, I'll update the spec through `purlin:spec sample_intake`, then fix the test, re-run the tests and settle the audit finding.