# Feature: covering

> Description: `purlin:status --covering`, one line per rule that already covers some files or a
>   named spec, and nothing else. An agent about to record a rule reads it to find one to widen,
>   in place of a whole status or the spec files.
> Scope: scripts/mcp/purlin/covering.py
> Stack: python/stdlib
> Highest-Rule: 5
> Highest-Proof: 6

## Rules

- RULE-1: For a path or a spec given, every rule of each spec that covers it, and of each anchor that applies to it, those of the projects above included, is printed, read from the project that holds it, whether the path exists yet or not, and no rule of any other feature

## Proof

- PROOF-1 (RULE-1): In a project of four specs whose scopes are `src/login.py`, `src/`, `src/**/*.sql` and `docs`, the features printed for `src/login.py`, `src/new/x.sql`, which is not there, `src`, `./docs/a.md` and `srcs/a.py` are `login` and `all`, `all` and `sql`, those three, `docs`, and none, and `login docs/a.md` prints `login` and `docs`
