RULE-3 of `sample_intake` now reads **strong**.

**The problem:** The test for PROOF-5 got its expected value by calling `age_hours()`, the same code it was checking, so it could never fail. The audit proved this: it changed `src/intake.py:17` to round to the nearest hour, which gives 26 hours instead of 25, and the test still passed.

**The fix** (`tests/test_intake.py:41`): the test now checks for the value the proof names, `assert record['age_hours'] == 25`. I also removed the `age_hours` import, which nothing uses any more. The code under test and the spec are unchanged.

**Result:** All tests pass. Re-checking RULE-3 against that same change reported: *"PROOF-5: the test now catches the bug it missed at src/intake.py:17."* 2 of 8 rules are now strong, up from 1.

**Commits** (on `main`, not pushed):
- `3bd7277 test(sample_intake): assert the age PROOF-5 names, not the code's own answer`. I used the `test(...)` prefix instead of the build skill's usual `feat(...)` because only a test changed, and Purlin's commit conventions use `test(...)` for that.
- `4c7e0a6 purlin: evidence at 3bd7277`, the updated test results.

Two other rules are still weak. They're outside what you asked for, so I left them alone. → Run: `purlin:build sample_intake` if you want those done too.