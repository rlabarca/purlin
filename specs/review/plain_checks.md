# Feature: plain_checks

> Description: The heuristic spot tests, the audit's first step. They read each marked test as
>   text, without running it, and flag a test that cannot fail, as
>   `references/review_criteria.md`, "Heuristic spot tests", gives them: seven checks, each with
>   what it flags, what it does not flag and the finding it reports, naming the test's file and
>   name. Python is read by its syntax tree; JavaScript, TypeScript, C#, Go and shell by the
>   token reading the markers already use. A check a language cannot be read for is skipped and
>   named once. No model is called.
> Scope: scripts/review/plain_checks.py
> Stack: python/stdlib (ast, re)
> Highest-Rule: 11
> Highest-Proof: 37

## Rules

- RULE-1: A test whose body, and the helpers it calls in the same file, hold no assertion of its test framework reads `<file>::<test>: the test checks nothing.`; a test that calls a helper defined in another file, or that only expects an error, is not flagged
- RULE-10: A marked test whose source cannot be found is named once, as `<file>::<test>: its source was not found, so the spot tests did not read it.`

## Proof

- PROOF-1 (RULE-1): `tests/test_age.py` holds `test_age`, which calls `age("2026-01-01")` and asserts nothing; the finding is `tests/test_age.py::test_age: the test checks nothing.`
- PROOF-3 (RULE-1): `test_age` asserts nothing itself and calls `check_age()`, which `tests/test_age.py` imports from `tests/helpers.py`; nothing is found
- PROOF-4 (RULE-1): `test_bad_zone` holds only `with pytest.raises(ValueError): age("2026-01-01", zone="Mars")`; nothing is found
- PROOF-31 (RULE-10): The evidence names `test_renamed_away` for `PROOF-1`, which `tests/test_login.py` no longer holds; the audit prints `tests/test_login.py::test_renamed_away: its source was not found, so the spot tests did not read it.` exactly once
