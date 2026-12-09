I ran the audit on sample_intake. All 8 rules pass their tests, but only 4 have strong tests (50%). RULE-1, RULE-5, RULE-6 and RULE-8 are strong; RULE-2, RULE-3, RULE-4 and RULE-7 are weak.

**What makes the four rules weak.** In each case the audit put a small bug into a copy of the code and the test still passed:

- **RULE-2 (PROOF-3):** if `src/intake.py:52` reads `return record`, a sample with barcode LC-12345678 comes back marked "accepted" but is never stored. The test checks the returned record, not whether it was saved.
- **RULE-3 (PROOF-5):** if `src/intake.py:17` rounds the hours (`round(seconds / 3600)`), a sample taken 2026-03-01T08:00 and received 2026-03-02T09:30 gets an age of 26 hours instead of 25.
- **RULE-4 (PROOF-7):** if `src/intake.py:40` uses `>=` instead of `>`, a sample received exactly 72 hours after collection reads "expired" instead of "accepted". The test doesn't cover that boundary.
- **RULE-7:**
  - `tests/test_intake.py::test_accession_numbers_count_up` checks nothing.
  - PROOF-11: if `src/intake.py:49` pads the number to 4 digits instead of 5, accession numbers come out as `BOS-2026-0001` instead of `BOS-2026-00001`.

The audit wrote its results to `.purlin/evidence/local/sample_intake.json`. Nothing was committed or pushed.

→ Run: `purlin:build sample_intake` to strengthen the weak tests. After that, `purlin:audit sample_intake RULE-N --settle` re-checks each fixed rule. Separately, `purlin:test --commit` commits this feature's test results, which aren't committed yet.