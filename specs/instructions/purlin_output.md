# Feature: purlin_output

> Description: Purlin's programs run where a user runs them: on Python 3.9, and where the
>   output is cut short.
> Scope: scripts/ai/**, scripts/anchor/**, scripts/export/**, scripts/init/**, scripts/mcp/**, scripts/review/**, scripts/run/**, scripts/spec/**, scripts/purlin_python.sh, templates/**
> Highest-Rule: 5
> Highest-Proof: 8

## Rules

- RULE-2: Setup, a test run and the status run on Python 3.9
- RULE-5: A run whose output nobody reads to the end still records its results

## Proof

- PROOF-2 (RULE-2): Every Python file under `scripts/` is read with the grammar of Python 3.9; each is accepted
- PROOF-4 (RULE-2): Under Python 3.9, a test run over every feature of a set-up project whose one proof has a passing test exits 0 and prints `Markers: 1 tied to a test, 0 not tied.`
- PROOF-5 (RULE-2): Under Python 3.9, Purlin's server is asked for the status of a set-up project with one spec, `app`; it answers with a table row for `app` and exits 0 once its input closes
- PROOF-8 (RULE-5): A test run's output goes to a program that closes it after one line; the run exits 0, writes no error and the evidence holds the result
