This project uses Purlin. Rules in `specs/` say what must never break. Before reading specs,
`purlin:status --covering <file>` lists its rules. A test under `# purlin: login PROOF-4`
proves one; its checks change only when the request changed that rule. Run other tests while
working. `purlin:spec` records new or changed rules first. Commit finished work, tidy-ups too:
spec, code, tests together. Purlin never pushes. Then, if tests execute on this machine,
`purlin:test <feature> --commit` once; else say so. Helpers commit; their sender runs
`purlin:test`, unless told otherwise. Earlier instructions win.
