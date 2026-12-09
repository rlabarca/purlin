RULE-3 of `sample_intake` now reads **strong**.

**The problem:** the PROOF-5 test compared the record's age with what `age_hours()` returned for the same two times. That just checked the code against itself. When the audit swapped in a bug that rounds the age to the nearest hour instead of down (26 instead of 25), the test still passed.

**The fix:** in `tests/test_intake.py:37`, the test now checks that the age is exactly `25`, the number the proof gives for `2026-03-01T08:00` to `2026-03-02T09:30`. I renamed it `test_age_of_25_and_a_half_hours_is_25` and removed the `age_hours` import it no longer uses. I didn't touch the code under test or the spec.

**Results:**
- All 12 tests pass.
- Re-running the audit check on RULE-3 printed `PROOF-5: the test now catches the bug it missed at src/intake.py:17.`
- The project now has 2 of 8 rules strong (was 1).

**Committed:** `9a1b126 test(sample_intake): strengthen RULE-3`, which contains only the test file. The new test results under `.purlin/evidence/` are written but not committed yet, because they go in a separate commit from the code.

**Still to do:**
- Commit those results: `→ Run: purlin:test --commit`
- RULE-1 and RULE-5 are still fine but not proven strong. Two other rules still read **weak** and need the same kind of fix: `→ Run: purlin:build sample_intake`