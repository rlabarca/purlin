This project uses Purlin. What its software must never break stands as rules in `specs/`.
A test under a comment like `# purlin: login PROOF-4` proves one; what it checks changes
only when the request changed that rule. Other tests are the project's own, run while working.
`purlin:spec` records a new or changed rule before the code. Finished work, a tidy-up too, is
committed, not pushed: spec, code and tests together. Then `purlin:test --commit` runs once.
A helper agent leaves these steps to its sender. Instructions already given come first.
