# Getting started

For a developer putting Purlin on a project. The example is a Python project that uses pytest.

## Purlin changes little in your project

- **A settings file.** `.purlin/config.json` holds your test command. Setup also writes a
  folder for evidence, an empty `specs/`, a few lines in `.gitignore`, and
  `.claude/rules/purlin.md`, which tells your agent the project has rules.
- **Your specs.** Markdown files you write, under `specs/`. Each holds the rules of one
  feature.
- **One comment per test.** `# purlin: cart PROOF-1` above the test. The test itself does not
  change.
- **Your test command.** Purlin runs your tests the way you already do. Nothing is installed in
  your test suite.
- **Your workflow.** You commit and push as before. Purlin commits only when you ask, and adds
  no git hook, no background job and no pipeline.

## Five steps take you from install to a first result

```mermaid
flowchart LR
    I["<b>Install</b><br>the plugin"] --> N["<b>purlin:init</b><br>sets the project up"]
    N --> S["<b>purlin:spec</b><br>writes the rules"]
    S --> B["<b>purlin:build</b><br>code and tests"]
    B --> T["<b>purlin:test</b><br>runs your tests"]
    T --> R(["3 rules. 3 pass their tests."])
```

**1. Install.** Purlin needs git, Python 3.9 or later, and
[Claude Code](https://docs.anthropic.com/en/docs/claude-code).

```bash
cd my-project
claude plugin marketplace add https://github.com/rlabarca/purlin.git --scope project
claude plugin install purlin@purlin --scope project
```

Start Claude Code in the project, or run `/reload-plugins` in a session that is already open.

**2. Set up.** Type `purlin:init`. It names each file it wrote and asks one thing:
`Commit the files setup wrote? [y/N]`. Answer yes.

**3. Ask for software.** Say what you want in your own words: a sentence, a ticket or a list of
criteria. Your agent runs `purlin:spec`, which records what must never break as rules, one line
each. The rest it tests with ordinary tests of your project, which Purlin leaves alone.

**4. It builds.** `purlin:build` writes the code and a test for each proof, with one comment above
each test naming the proof. Where a test you already have shows the proof, it adds the comment
there. It runs your own test command while it works, then commits the rules, the code and the
tests together.

**5. It proves the rules.** `purlin:test --commit` runs the tests that prove a rule. Setup set
your test command where it found your test tool. Where it could not, this first run sets it and
says so: `Test command for pytest: python3 -m pytest {files} --junitxml={report}`. To use another,
change `tests` in `.purlin/config.json`.
[supported_frameworks.md](../references/supported_frameworks.md) lists the test tools it
recognises.

It commits the results and ends on the status:

```text
Purlin status: shop, plugin 0.11.0
Tests: met
Sign-off: not signed

Spec  Rules  Proofs  Tests
───────────────────────────
cart  3      3       3 of 3
───────────────────────────

cart RULE-1: A discount never takes a total below zero             passed
cart RULE-2: The total is the sum of the lines, less the discount  passed
cart RULE-3: A customer uses a discount code once                  passed

3 rules. 3 pass their tests.
Every rule passes its tests on the committed evidence. Optional: sign this version with purlin:sign
```

**Read the rules.** The status shows each on one line, with whether its tests pass, so you check
what the project must hold without opening a file. Over 40 rules it shows one line instead, and
`purlin:status <name>` lists a spec's.

**Read the end of the reply.** It names each rule recorded or changed, and what was left as an
ordinary test. Those are judgment calls: say which to change.

In a project that already holds code, run `purlin:spec-from-code` once after step 2. It reads
the code and writes the specs that code already implies.

In a repository with several components, run `purlin:init` at the top folder, then
`purlin:init --project <folder>` for each component, from the same session. Each component
becomes a project of its own, and the top folder's status lists them together. Set up every
component before you write any spec: until then the top folder sees the components' code as its
own, so pass over the `→ Run: purlin:spec-from-code` line its setup ends on. Write each
component's specs with `purlin:spec-from-code --project <folder>`, and the top folder's own
specs only after.
[monorepos.md](monorepos.md#set-it-up) walks a new repository, one with code and one that is
already a project.

## Every run ends on what to do next

- **`Tests: met`** means every rule's tests pass on the committed evidence. Before
  `purlin:test --commit` it reads `not met`, because the results are not in git yet.
- **`Sign-off: not signed`** means nobody has signed this code. Signing is optional.
- **A failing test names its rule.** The run prints
  `cart RULE-2: rule to fix. tests/test_cart.py::test_sum fails. Run purlin:build cart.` and
  exits 1.
- **`Left to do` names the next command.** Its first line is the next step, such as
  `1 rule to fix: purlin:build`.
- **A change puts a result out of date.** Change `src/cart.py` and the rules of `cart` are out
  of date until `purlin:test` runs again.

Open `purlin-report.html` in a browser to see the same in a page.
[dashboard.md](dashboard.md) describes the page.

## Day to day, you run four commands

| Command | What it does |
|---|---|
| `purlin:drift` | says which rules and proofs your last pull changed |
| `purlin:spec <name>` | records what the software must never break, as rules with their proofs |
| `purlin:build <name>` | writes the code and the tests, or marks a test you already have |
| `purlin:test` | runs what changed; `purlin:test --all` covers every feature, slow tests included |

`purlin:test --commit` makes two commits under your own git identity: the work, then the
evidence. It never pushes. The push is yours.
[running-and-evidence.md](running-and-evidence.md) covers a run in full.

## The audit and the sign-off are optional

- **`purlin:audit`** asks whether your tests would catch a bug. It plants a small bug for each
  proof, in a copy of the project, and runs that proof's test. Nothing waits on it.
  [audit.md](audit.md) says what it checks and why.
- **`purlin:sign`** builds the evidence package for the version and takes one signature. A
  project that never signs keeps its evidence all the same. [sign-off.md](sign-off.md) walks
  through it.

## Where to go next

- The model in one page: [how-purlin-works.md](how-purlin-works.md).
- A team of product, developers and QA: [working-together.md](working-together.md).
- Every command: [purlin_commands.md](../references/purlin_commands.md).
