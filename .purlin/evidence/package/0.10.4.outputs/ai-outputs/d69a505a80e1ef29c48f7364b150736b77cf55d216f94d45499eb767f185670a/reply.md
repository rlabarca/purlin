I'm stopping here without changing anything, because the proof behind RULE-3 doesn't give a number the test could check.

**What the audit found.** RULE-3 reads `weak`. The audit changed `src/intake.py:17` to `return int(round(seconds / 3600))`, so ages round to the nearest hour instead of down, and the test still passed. Its own note says why: "the proof names no age".

**Why the test can't catch that.** `test_age_is_whole_hours` (`tests/test_intake.py:37`) compares `record['age_hours']` with `age_hours(collected, received)`, the same function it is meant to test. Whatever that function returns, the test agrees with it.

**Why I'm not just fixing the test.** The fix is to check a fixed number, such as `== 25` for 08:00 to 09:30 the next day. But PROOF-5 only says "A sample received the day after it was collected has its age in whole hours." It gives no times and no expected age, and says nothing about rounding down. Purlin's build steps say not to assert a value the proof doesn't name. When a proof is too vague, the step is to sharpen it through `purlin:spec`.

**Suggested wording for PROOF-5:**

> - PROOF-5 (RULE-3): A sample collected at `2026-03-01T08:00` is received at `2026-03-02T09:30`, 25 and a half hours later; its age is `25` hours

The times match what the test already uses, and the half hour checks the "rounded down" part of the rule. Once that's in the spec, I'll change the test to `assert record['age_hours'] == 25`, then run `purlin:test sample_intake` and `purlin:audit sample_intake RULE-3 --settle`. Rounding to the nearest hour would then give 26 and fail the test.

→ Run: `purlin:spec sample_intake` with the wording above (or tell me to go ahead), then `purlin:build sample_intake`.