# Working together

For a team where more than one person decides what the software must do: product, developers
and QA.

Product, QA and developers improve the specs together. Everyone works in Claude Code on a
checkout of the repository.

```mermaid
flowchart LR
    S["<b>purlin:spec</b><br>anyone writes rules and proofs"] --> B["<b>purlin:build</b><br>code and tests"]
    B --> T["<b>purlin:test</b><br>Tests: met, or what fails"]
    T --> P["Push and pull"]
    P --> D["<b>purlin:drift</b><br>what changed"]
    D --> S
    T --> G(["<b>purlin:sign</b><br>once everybody is done"])
```

## Purlin has no roles

Whoever knows the answer edits the spec. Every change to a spec is a commit, so git says who
wrote each line. The evidence package carries those names.

## Nothing is signed while the work goes on

Each person works on their own branch. The status and the dashboard show the state, and
`Left to do` lists only work. A person signs once everybody is done.
[sign-off.md](sign-off.md) is that walk.

## Each person has a few commands

| Who | What you do | With |
|---|---|---|
| Product | Describe a feature in plain language: a sentence, a ticket or a list of acceptance criteria. Purlin records what must never break as rules with their proofs, and names each in its reply. | `purlin:spec` |
| QA | Write and review the proofs. A proof says in plain language how a rule is shown. The test arrives on the next build. | `purlin:spec` |
| Developer | Build to the rules, run the tests, check the tests would catch a bug. | `purlin:build`, `purlin:test`, `purlin:audit` |
| Whoever signs | Look at each hand check and sign the evidence package. You run no tests. | `purlin:sign` |

Name the command when you change a spec:

```
purlin:spec login: it should also reject an expired token
```

A request typed without the command may not reach it, and the agent may then edit the file by
hand.

Before a sign-off the developer runs and commits every test: `purlin:test --all --commit`, or
`purlin:test --clean --commit` for a version meant for release.
Anyone may sign, the developer included.

## After every pull, `purlin:drift` says what changed

```
Since your last pull, 0 seconds ago (b9f91d5..1af085f, 2 commits).
2 rules added: export RULE-1; login RULE-4.
1 rule changed: login RULE-2.
```

Run it after you pull, merge, rebase or check out someone else's branch. It has one view, the
same for everyone. It writes nothing and fetches nothing.

It names:

- rules added, changed and removed;
- proofs added, moved, or reworded, with the words that changed;
- a test comment whose proof was reworded after the test last changed;
- a rule or proof number two branches both took;
- a remote anchor behind its source.

`--since <N>` reads the last N commits. `--since <YYYY-MM-DD>` reads every commit since that
date. [drift_criteria.md](../references/drift_criteria.md) has every line it prints.

## Three things can collide, and each has one answer

QA reading one version of a rule while a developer builds the next is normal. Two people can
run tests at once without disturbing each other, in one checkout or in several.

| What collides | What you do |
|---|---|
| Two branches both commit one feature's evidence, and the merge conflicts under `.purlin/evidence/` | Take either side, then run `purlin:test --commit`. The file is written again. |
| Two branches took the same rule or proof number | Nothing by hand, most of the time. The number moves on the branch that has not merged; the next section shows when. |
| A proof was reworded after its test was last changed | `Left to do` counts a test not read against its reworded proof. Run `purlin:build`. |

## Two branches keep their numbers apart

```mermaid
flowchart LR
    N["<b>Write a rule</b><br>purlin:spec fetches and<br>claims the next number"] --> C["<b>Commit the spec</b><br>a number already taken<br>moves on your branch"]
    C --> P["<b>Pull request</b><br>the link check fails<br>on a number still taken"]
    P --> M(["<b>Merge</b><br>each number names one line"])
```

- **A new number is above every branch's.** `purlin:spec` first fetches the remote your work joins,
  for 10 seconds at most and at most once in 5 minutes. It reads every branch your clone holds and
  claims the number for your checkout, so no other checkout of the clone gets it. Asked again
  before the rule is written, it gives the same number. A claim ends once a branch holds the
  number, or after 14 days.
- **A number another branch took moves before your commit.** Your status names it:
  `login RULE-9: number taken on origin/main. Run purlin:spec login.` The next commit of a spec
  by `purlin:spec`, `purlin:build` or `purlin:test --commit` moves your branch's number, with your
  branch's test comments. The other branch has nothing to resolve. Where both branches wrote the same proof line
  for that rule, yours takes a number of its own, so each rule keeps a proof and a test.
- **Any other line that cites the number is yours to change.** The move names up to 20 of them:
  `docs/guide.md:3 names login PROOF-4, which is not changed. If it means the line that moves, change it to PROOF-5.`
- **A pull request check catches the rest:**
  `python3 <purlin>/scripts/run/purlin_status.py --links --against`.
  [monorepos.md](monorepos.md#big-repositories) says what it reads.

It stops and asks where both sides changed the same line. The limit: two people who have not pushed
can still take one number, and so can a clone that could not fetch. The status or the check then names it.

While a number is written twice, the rule it touches reads `failed`, and `Left to do` reads
`1 spec to repair: purlin:spec`. A line git left from a merge conflict fails every rule of its
spec.

**Say where your work joins, if it is not the default branch.** Purlin compares your numbers with
the default branch of `origin`, or with your own `main` in a repository with no remote. Where your
work joins another, name it in `.purlin/config.json`:

```json
"base": "origin/integration"
```

The status, `purlin:drift` and `--against` with no branch named then compare with that one.

## A remote anchor is changed at its source

Your copy is never edited in your project. A change is a pull request against the repository
that owns the anchor, and `purlin:anchor sync` brings it back once it merges.

## More than one checkout

Each checkout of a repository, a worktree included, has its own results, its own status and
its own dashboard. Until the work is merged, checkouts of one clone share only the numbers
`purlin:spec` claimed. After you merge, run `purlin:status` in the main checkout to bring its
status and dashboard up to date.

## Several teams, one repository

Where each team owns a component, each component can be a project of its own, with its own
specs, evidence and sign-off. A team works in its own folder and signs at its own pace. Purlin
stops at the edge of a project and names the project that owns the code beyond it. The root
holds the rules every team follows. [monorepos.md](monorepos.md) covers the setup.

## Next

- Writing the rules themselves: [specs-and-anchors.md](specs-and-anchors.md)
- What a run writes and which results count: [running-and-evidence.md](running-and-evidence.md)
- The sign-off: [sign-off.md](sign-off.md)
