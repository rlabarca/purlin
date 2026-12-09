RULE-3 of sample_intake is now **strong**.

**The problem:** the audit changed `age_hours` to round to the nearest hour instead of rounding down, and the PROOF-5 test still passed. That's because the test got its expected value by calling `age_hours()` itself, so it was comparing the code to itself.

**The fix** (`tests/test_intake.py:37`): the test now checks that a sample collected at 08:00 and received at 09:30 the next day is exactly `25` hours old, the number the proof gives. I renamed the test to match and removed the import it no longer needs. I didn't touch the code or the spec.

**Result:** the audit re-check put the same bug back in and the test now fails on it ("PROOF-5: the test now catches the bug it missed at src/intake.py:17"). All 8 rules pass their tests, and 2 of 8 are now strong.

**Commits:** `eff7be0 test(sample_intake): strengthen RULE-3` and `caa58ca purlin: evidence at eff7be0`. Neither is pushed.

**Next:** two other rules are still weak. Looking at the tests, the PROOF-7 test receives the sample at 07:00 (71 hours) when the proof says 08:00 (exactly 72), and the PROOF-11 test only prints the accession numbers without checking them. → Run: `purlin:build sample_intake`