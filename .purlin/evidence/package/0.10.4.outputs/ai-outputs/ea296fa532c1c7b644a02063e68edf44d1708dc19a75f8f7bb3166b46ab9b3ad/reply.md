I ran the audit on `sample_intake`. All 8 rules pass their tests, but the audit found only 4 of 8 strong (50%): RULE-1, -5, -6 and -8 are strong, and RULE-2, -3, -4 and -7 are weak.

```
sample_intake RULE-2   weak
  PROOF-3: the test still passes when src/intake.py:52 reads "self.received[barcode] = dict(record, status='expired')"
  PROOF-3: the AI says this breaks: a sample with the barcode LC-12345678 is handed in; the proof says it is stored with the status accepted; the changed code stores it with the status expired while returning accepted
sample_intake RULE-3   weak
  PROOF-5: the test still passes when src/intake.py:17 reads "return int(seconds // 3600) + 1"
  PROOF-5: the AI says this breaks: ... collected 2026-03-01T08:00, received 2026-03-02T09:30; the proof says 25; the changed code gives 26
sample_intake RULE-4   weak
  PROOF-7: the test still passes when src/intake.py:40 reads "if age >= MAX_AGE_HOURS:"
  PROOF-7: the AI says this breaks: a sample received exactly 72 hours after collection; the proof says accepted; the changed code gives expired
sample_intake RULE-7   weak
  tests/test_intake.py::test_accession_numbers_count_up: the test checks nothing.
  PROOF-11: the test still passes when src/intake.py:49 reads "accession = '%s-%d-%04d' % (site, received.year, number)"
  PROOF-11: the AI says this breaks: two BOS samples in 2026; the proof says BOS-2026-00001 / -00002; the changed code gives BOS-2026-0001 / -0002
The audit found 4 of 8 rules strong (50%): 4 strong, 4 weak.
```

What each weak rule's tests miss:
- **RULE-2:** the test checks what the call returns but not what is stored for the sample.
- **RULE-3:** the test doesn't catch an off-by-one in the age in hours.
- **RULE-4:** nothing tests a sample received exactly at the 72-hour limit.
- **RULE-7:** `test_accession_numbers_count_up` has no real check in it, and the test for the accession number doesn't check its padding.

The audit wrote its results to `.purlin/evidence/local/sample_intake.json` and committed nothing. Status says the tests are "not met" for one reason: the test results aren't committed yet.

→ Run: `purlin:build sample_intake` to strengthen the four weak tests. Then settle each rule with `purlin:audit sample_intake RULE-N --settle`. To commit the test results, run `purlin:test --commit`.