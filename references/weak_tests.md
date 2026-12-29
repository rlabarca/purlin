# Weak tests

What an agent does with a rule the audit found `weak`, one finding at a time. The status shows each
finding under the rule. What a settle does, and each line it prints, is in
`references/review_criteria.md`, "Settling a finding".

**`<file>::<test>: ...` is a finding of the spot tests.** Fix the test as the finding says, then
run `purlin:audit <feature> RULE-N --settle`.

**`PROOF-N: the test still passes when <file>:<line> reads "<line>"` is a planted bug that
survived.** The line under it, `PROOF-N: the AI says this breaks: <case>`, is the model's claim of
which case breaks. Auditing again does not clear it.

1. Read the proof, its test and the two lines of the finding.
2. Write the assertion the proof names, for the proof's own case: the exact value, line or absence
   it gives. Write it in the test's own body: the settle is refused where a helper, a fixture or
   another test alone changed. Never change the code under test for a finding, and never narrow or
   reword a rule or a proof to make one go away.
3. Where the test already asserts what the proof names for the proof's own case, leave it as it
   is. Say which line of the test asserts which words of the proof, and settle that proof with
   `--sound PROOF-N`: the recorded judgment that the test was sound already. Never pass it for a
   test you did not read against its proof, and never to get past a refusal.
4. Where the proof names too little to write that assertion, stop for that proof and change
   nothing: say so, propose a sharper proof sentence, and send the person to `purlin:spec`.
5. Run `purlin:test <feature>`, then `purlin:audit <feature> RULE-N --settle`, with
   `--sound PROOF-N` for each proof step 3 left alone. A rule with a slow proof needs no
   `purlin:test --all` first.
6. Report each line the settle printed, and the word the rule then reads. One that still
   reads `weak` has a finding left: start again with it.

**An AI proof** is strengthened the same way, and its finding names a file of the output, as in
`PROOF-4: the test still passes when reply.md:12 reads "Refund approved."`: write the assertion
the proof names, then settle. Say first that the settle starts the test on each model again and
takes minutes. For a graded proof the finding says the grader accepted a wrong output: where the
proof names an exact value the test does not assert, assert it; otherwise stop as step 4 says.
