# Feature: covering

> Description: `purlin:status --covering`, one line per rule that already covers some files or a
>   named spec, and nothing else. An agent about to record a rule reads it to find one to widen,
>   in place of a whole status or the spec files.
> Scope: scripts/mcp/purlin/covering.py
> Stack: python/stdlib
> Highest-Rule: 5
> Highest-Proof: 6

## Rules

- RULE-1: Every rule of each spec whose scope covers a path given is printed, whether the path exists yet or not, and no rule of any other feature
- RULE-2: Every rule of each anchor that applies to the path or spec given is printed too, those of the projects above included
- RULE-3: Each rule is one line, `<feature> RULE-<n>: <its sentence>`, no proof and no cell is printed, and the last line gives the count
- RULE-4: In a repository of several projects, a path or a spec is answered from the project that holds it, and a feature of another project carries that project's name
- RULE-5: With thousands of rules in one project the answer takes less than 2 seconds, and it writes nothing

## Proof

- PROOF-1 (RULE-1): In a project of four specs whose scopes are `src/login.py`, `src/`, `src/**/*.sql` and `docs`, the features printed for `src/login.py`, `src/new/x.sql`, which is not there, `src`, `./docs/a.md` and `srcs/a.py` are `login` and `all`, `all` and `sql`, those three, `docs`, and none, and `login docs/a.md` prints `login` and `docs`
- PROOF-2 (RULE-2): In the example monorepo, asked in `components/a` for its own `src/alpha.py`, the lines hold every rule of `alpha` and of the root's anchor `security`; asked for a path no spec covers they hold `security` alone
- PROOF-3 (RULE-3): Asked for `src/login.py` in the project of PROOF-1 with an anchor of one rule, the output is exactly the line of `all`, `login RULE-1: <text>`, `login RULE-2: <text>`, the anchor's line and `4 rules cover src/login.py: 3 from 2 specs and 1 from 1 anchor.`, and exits 0
- PROOF-4 (RULE-3): In a project with no anchor, a path nothing covers prints `No rule covers docs/a.md.` alone and exits 0
- PROOF-5 (RULE-4): Asked at the root of the example monorepo for `components/a/src/alpha.py`, and for the spec `alpha`, each rule of `alpha` opens `a:alpha RULE-` and none of the root's features is named; asked in `components/a` for a file of the root that `alpha`'s scope names from the git top folder, `alpha` is printed
- PROOF-6 (RULE-5): A project of 400 specs of 10 rules each answers for one file with that file's 10 rules in under 2 seconds, and `git status --porcelain --ignored` reads as before
