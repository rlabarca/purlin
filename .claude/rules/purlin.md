This project uses Purlin. Rules in `specs/` say what must never break. Before reading specs,
`purlin:status --covering <file>` lists the rules covering a file, one line each. A test under
`# purlin: login PROOF-4` proves one; its checks change only when the request changed that rule.
Other tests are yours, run while working. `purlin:spec` records a new or changed rule before the
code. Commit finished work, tidy-ups too, never push: spec, code and tests together. Then run
`purlin:test --commit` once. Helper agents leave this to their sender. Earlier instructions win.
