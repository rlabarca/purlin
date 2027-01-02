# Feature: planted_bug

> Description: One planted bug per proof, aimed past that proof's test, the audit's third step.
>   For a proof whose test or covered code changed since the audit last read it, the model is
>   shown the proof, its test and the code, and asked for the smallest change to one file the
>   feature covers after which the case the proof names gives a different result, choosing the
>   change that test is most likely to miss, and for the case the change breaks. The change is
>   made in a copy of the project, never in the project itself, and only the proof's own test
>   runs against it there; the copy is then deleted. A test that still passes reads `survived`,
>   with the change as the finding and the case the model named under it; a test that ran and
>   failed reads `caught`; a test that did not run reads `not run`; a change that cannot be made,
>   names no case or touches only a comment reads `not made`. A check before the model is asked
>   and after the last bug stops the audit if the project changed. For a proof about what an AI
>   produced, one tagged `@ai`, the bug is a wrong output: the change is made in a copy of an
>   output folder a passing run kept, and the proof's own test runs in the project, handed that
>   copy, so no model is asked for an output again.
> Scope: scripts/review/planted_bug.py
> Stack: python/stdlib (subprocess, tempfile, hashlib, shutil)
> Highest-Rule: 36
> Highest-Proof: 79

## Rules

- RULE-1: The bug is planted in a copy, of the project's files git lists as tracked or untracked and not ignored, or of the kept output for an `@ai` proof, and nothing in the project or the kept output is written
- RULE-3: A test that still passes with the bug in place reads `survived`, and one that runs and fails reads `caught`, as its grader decides for a `@graded` proof; a test that is skipped, is not collected, runs past its limit, ends in an error its tool does not report as a failure there or gets no answer from its grader reads `not run`, which is neither caught nor survived, an error with the reason `the test ended in an error, not a failure`
- RULE-5: A write to a path outside the copy, or for an `@ai` proof to anything but what the AI produced, is refused, and the result reads `not made`
- RULE-6: When a file of the project changes while the audit asks the model or plants a bug, the audit stops, prints `The audit stopped: <path> changed while the audit ran. Nothing in the project was written by the audit.`, writes no audit entry and exits 1
- RULE-10: Only the proof's own test runs against its planted bug, so a bug only another proof's test catches reads `survived`
- RULE-12: A change that cannot be applied exactly once to a file the feature covers, a change to a file that holds one of the proof's tests, or an answer that names no change, is not applied and reads `not made` with its reason, and the proof's test is not run
- RULE-13: The proof's test is run in the copy before the bug is planted; where it does not pass there, no bug is planted and the result reads `not made` with the reason `the test does not pass in a copy of the project`
- RULE-23: Terminal escape sequences and control characters are removed from a part's `case:` line, from its `file:` value and from a `no bug` reason before any of them is recorded or printed
- RULE-32: The proof's own test runs in the project with `PURLIN_AI_REPLAY` naming the copy, `PURLIN_AI` the helper, `PURLIN_AI_MODEL` the model the output was made on and `PURLIN_AI_OUT` a folder beside the copy; a test that still passes on the changed output reads `survived`, with the finding `<PROOF-N>: the test still passes when <path inside the output>:<line> reads "<the changed line>"`, and a test that fails on it reads `caught`
- RULE-36: Each run of a proof's tests for a planted bug, before the change and with it in place, starts in a process group of its own, and every process still in that group when the run returns or passes its limit is ended, so a process a planted bug started does not outlive the audit; a process that left its group is not reached, and on Windows, where a run has no such group, nothing is ended

## Proof

- PROOF-1 (RULE-1): A bug is planted for `PROOF-1` in `src/age.py`; afterwards every file of the project holds the same bytes as before, and `git status --porcelain` prints what it printed before
- PROOF-19 (RULE-1): The test of `PROOF-1` runs past its limit with the bug in place; afterwards every file of the project holds the same bytes as before
- PROOF-3 (RULE-3): The model answers `file: src/age.py`, `before:` `return days`, `after:` `return 0`, and the test of `PROOF-1` fails; the result reads `caught`
- PROOF-17 (RULE-3): The model answers `file: src/age.py`, `before:` `def age(`, `after:` `def age_(`, so `tests/test_age.py` can no longer be collected; the result reads `not run`, not `caught`
- PROOF-20 (RULE-3): A fixture every test of `tests/test_age.py` takes calls `minutes`, and the model answers `file: src/age.py`, `before:` `return 90`, `after:` `raise ValueError(stamp)`, so pytest reports the test of `PROOF-1` under `<error>`; the result reads `not run` with the reason `the test ended in an error, not a failure`, not `caught`
- PROOF-6 (RULE-5): The model answers `file: ../outside.py`; the result reads `not made`, and no file outside the copy is written
- PROOF-7 (RULE-6): `claude`, as it answers, writes a line to `src/age.py` in the project; the audit prints `The audit stopped: src/age.py changed while the audit ran. Nothing in the project was written by the audit.`, exits `1`, and `.purlin/evidence/local/age.json` holds the bytes it held before
- PROOF-13 (RULE-6): Bugs are planted for three proofs while nothing else touches the project; no line starting `The audit stopped:` is printed, and the audit exits `0`
- PROOF-12 (RULE-10): The bug planted for `PROOF-1` makes the test of `PROOF-2` fail and leaves the test of `PROOF-1` passing; the result for `PROOF-1` reads `survived`
- PROOF-5 (RULE-12): The model answers `before:` `return days`, which `src/age.py` holds twice; the result reads `not made` and the test of `PROOF-1` is not run
- PROOF-15 (RULE-12): The model answers `file: README.md`, which the feature's `> Scope:` does not name; the result reads `not made` and the test of `PROOF-1` is not run
- PROOF-10 (RULE-12): The model answers `no bug: the proof names no value the code computes`; the result reads `not made` with the reason `the proof names no value the code computes`
- PROOF-18 (RULE-12): The feature's `> Scope:` names `tests/test_age.py` and the model answers `file: tests/test_age.py`, `before:` `assert age(s) == 90`, `after:` `assert age(s) == 0`; the result reads `not made` and the test of `PROOF-1` is not run
- PROOF-16 (RULE-13): The test of `PROOF-1` reads `data/built.json`, a file git ignores; the model answers `file: src/age.py`, `before:` `return days`, `after:` `return 0`; the result reads `not made` with the reason `the test does not pass in a copy of the project`, not `caught`
- PROOF-44 (RULE-23): The `case:` line reads `a stamp of 2026-01-01 `, then the escape sequences that clear a terminal's screen and turn its text red, then `gives 0` and a bell character, and the bug survives; the audit prints `  PROOF-1: the AI says this breaks: a stamp of 2026-01-01 gives 0`, and the entry's `case` reads `a stamp of 2026-01-01 gives 0`
- PROOF-45 (RULE-23): The part reads `no bug: the test checks the case`, with the escape sequence that clears a terminal's screen before `checks` and a bell character at its end; the audit prints `  The spot tests found nothing. No bug was planted: the model found no change that would break PROOF-1: the test checks the case.`
- PROOF-46 (RULE-23): The part's `file:` value reads `src/age.py` with the escape sequence that turns a terminal's text red between `src/` and `age.py`; the bug's entry reads `file` `src/age.py`, and the bug is planted and reads `caught`
- PROOF-61 (RULE-6): The bug kept for `PROOF-1` reads `survived`, and its test, each time it runs in a copy of the project, writes `notes.txt` in the project; `RULE-1` is settled; the audit prints `The audit stopped: notes.txt changed while the audit ran. Nothing in the project was written by the audit.`, exits `1`, and the settle starts `claude` `0` times
- PROOF-65 (RULE-32): The test of `PROOF-1` looks for `LC-` in the reply, and the answer turns the first line of `reply.md` into `Sample LC-7654321 was refused: its barcode is not LC- and 8 digits.`; the result reads `survived` and the finding `PROOF-1: the test still passes when reply.md:1 reads "Sample LC-7654321 was refused: its barcode is not LC- and 8 digits."`
- PROOF-66 (RULE-32): The test of `PROOF-1` looks for `LC-1234567` in the reply, and the answer turns the first line of `reply.md` into one naming `LC-7654321`; the result reads `caught`
- PROOF-67 (RULE-32): A wrong output is planted for `PROOF-2`, whose test asks a grader; the grader is started `2` times, each with `PURLIN_AI_MODEL` reading `claude-opus-5-5`, `PURLIN_AI` the path of `scripts/ai/purlin_ai.py`, `PURLIN_AI_REPLAY` a folder named `output` under a `purlin-bug-` folder of the temporary folder, and `PURLIN_AI_OUT` the folder `out` beside it
- PROOF-78 (RULE-36): The model's change makes `age` start a process that sleeps 600 seconds and write that process's id down, and the test of `PROOF-1`, which holds only that an age comes back, passes; the result reads `survived`, exactly one id was written, and on macOS and Linux no process with that id is running once the bug's result comes back
- PROOF-79 (RULE-36): The same change also keeps `age` for 20 seconds, and the tests are given a limit of 2 seconds; the result reads `not run`, exactly one id was written, and on macOS and Linux no process with that id is running once the bug's result comes back
