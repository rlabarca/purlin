The audit of `sample_intake` is done: **4 of its 8 rules read strong (50%)** and 4 read weak. All 8 rules pass their tests.

```
sample_intake RULE-1   strong
sample_intake RULE-2   weak
  PROOF-3: the test still passes when src/intake.py:52 reads "self.received[barcode] = dict(record, status='received')"
  PROOF-3: the AI says this breaks: a sample with the barcode LC-12345678 is handed in; the proof says it is stored with the status accepted; the changed code stores it with the status received while returning accepted
sample_intake RULE-3   weak
  PROOF-5: the test still passes when src/intake.py:17 reads "return round(seconds / 3600)"
  PROOF-5: the AI says this breaks: a sample collected at 2026-03-01T08:00 and received at 2026-03-02T09:30; the proof says 25 hours; the changed code gives 26
sample_intake RULE-4   weak
  PROOF-7: the test still passes when src/intake.py:40 reads "if age >= MAX_AGE_HOURS:"
  PROOF-7: the AI says this breaks: a sample collected at 2026-03-01T08:00 received at 2026-03-04T08:00, exactly 72 hours later; the proof says accepted; the changed code gives expired
sample_intake RULE-5   strong
sample_intake RULE-6   strong
sample_intake RULE-7   weak
  tests/test_intake.py::test_accession_numbers_count_up: the test checks nothing.
  PROOF-11: the test still passes when src/intake.py:49 reads "accession = '%s-%d-%04d' % (site, received.year, number)"
  PROOF-11: the AI says this breaks: two samples from BOS received in 2026; the proof says BOS-2026-00001 and BOS-2026-00002; the changed code gives BOS-2026-0001 and BOS-2026-0002
sample_intake RULE-8   strong
The audit found 4 of 8 rules strong (50%): 4 strong, 4 weak.
```

What the weak rules have in common:
- **RULE-2:** the test checks the value the function returns, but never checks the record it stores.
- **RULE-3:** the test never uses a time that falls partway through an hour, so it can't tell rounding from cutting off the fraction.
- **RULE-4:** the test never tries a sample exactly 72 hours old.
- **RULE-7:** `test_accession_numbers_count_up` asserts nothing at all, so it can't catch a number padded to 4 digits instead of 5.

The results were written to `.purlin/evidence/local/sample_intake.json`. Nothing was committed. The status line says "Tests: not met" because this feature's test results aren't committed yet.

→ Run: `purlin:build sample_intake` to strengthen the 4 weak tests. It then settles each rule with `purlin:audit sample_intake RULE-N --settle`.

After that, `purlin:test --commit` will commit the results.