# Spec quality guide

How to write a rule and its proof well. For what is a rule at all, and what stays a plain test, see
[references/musts.md](musts.md). For spec syntax, section names, id format and
metadata fields, see [references/formats/spec_format.md](formats/spec_format.md). For
bad-to-good rewrites, see
[references/rule_examples.md](rule_examples.md). For what the audit checks, and
what a person checks after it, see
[references/review_criteria.md](review_criteria.md). For the two facts, which evidence counts
and the sign-off, see [references/evidence_and_signoff.md](evidence_and_signoff.md).

## Writing rules

### One claim, observable

A rule is one line stating one thing the software may never break. It makes one claim, and that
claim is observable: someone or something outside the code can see whether it is true.

- Bad: "Use bcrypt.compare for password verification"
- Good: "A wrong password never signs anybody in"

The first names the library. The second names what a person outside the code depends on, so a test
can observe it and a refactor cannot break it.

### Before you write it

`references/musts.md`, "What makes a rule a must", decides whether there is a rule to write. Put
that question first, and then these three:

- **Rebuild:** if a developer rebuilt this feature from only this spec, what harm would leaving
  this rule out allow? Where the answer is only that the rebuild would read or work differently,
  it is not a rule.
- **Behaviour:** does this say what the feature does, or how the code does it? A library, a hook,
  a CSS value or a tuned number is how. Rewrite it as the observable behaviour, or cut it.
- **Overlap:** does this rule pass and fail together with another, or state one more case of it?
  Then it is a row in that rule's test, and not a rule.

### What another program depends on

Where a must is that another program, another team or an older version keeps working, the rule or
its proof gives each name they depend on as they spell it: a function and its arguments, a field,
a key, a file, a command. One rule holds the whole interface. A build in a new session reads the
spec and the code alone, so a name only the conversation held is a name it guesses.

- Poor: "Invoicing a paid order returns its totals."
- Good: "`invoice(order_id, region, today, code=None)` invoices a paid order and returns
  `order`, `subtotal`, `discount`, `tax` and `total`."

### A rule for the whole project

A rule that must hold across the whole project, such as no secret in the code, is written
once in an anchor. Its tests check every file of the project the rule speaks of, and the rule
is counted and audited once. No spec names an anchor.

- Poor: "The settings screen meets the contrast standard."
- Good: "Every screen in the project meets the contrast standard."

#### A good anchor

- Every rule holds across the whole project and is written as "for every X in the project, Y
  holds", so a project with no X has nothing to break it. This matters most for an anchor
  other projects pull, since a project has no way to set a pulled rule aside.
- Its test checks every X it finds and, finding none, skips through the test tool's own skip
  with a reason starting `nothing to check:`, as in
  `nothing to check: this project has no screens`. The rule then passes and shows the reason,
  so a signer sees it was not exercised. Only an anchor's rule passes this way; on a feature's
  own rule the same skip reads `not run`. `references/formats/marker_format.md`, "Nothing to
  check", shows the test.
- A rule no test can show is given a `@manual` proof and is checked by a person in the sign-off
  walk, never left with a test that cannot fail; in a remote anchor the tag is written in its
  source.
- A check across the whole project that takes a long time is tagged `@slow`, so it stays out of
  every build run and runs with `purlin:test --all`.
- A rule only some features need, or one that cannot be checked across the whole project, is
  not an anchor's: write it in the spec of each feature that needs it, in that feature's words.
- An anchor carries no `> Scope:`.

One anchor showing the three forms together, a fast check, a slow one and a hand check:

```markdown
# Anchor: privacy

> Description: What every part of the project owes a person's data.

## Rules

- RULE-1: For every source file in the project, no line writes an email address to a log
- RULE-2: For every table in the project that holds a person's data, deleting the account leaves no row of theirs
- RULE-3: For every screen in the project that asks for a person's data, the words beside the field say why it is asked for

## Proof

- PROOF-1 (RULE-1): Every source file is searched for a logging call handed a value named `email`, and 0 are found
- PROOF-2 (RULE-2): In a fresh database an account with one row in each such table is deleted, and each table then holds 0 rows of that account @slow
- PROOF-3 (RULE-3): Open each such screen and read the words beside each field against the privacy notice @manual
```

`purlin:test` runs PROOF-1's test on every build run and leaves PROOF-2's out; `purlin:test --all`
runs both; PROOF-3 has no test and is checked in the sign-off walk.

## Writing proofs

A proof is one line saying how a rule will be shown to hold: what is done, what is observed,
and the value that settles it. It is the plan a test carries out, so it is written before the
test and in words that a person who cannot read code can judge. QA writes proofs and reads
them, often from a draft AI wrote; a developer, or `purlin:build`, then writes the test that
carries each one out. This section is the one home of what a good proof is. The audit reads
every proof against it, with the checks in
[references/review_criteria.md](review_criteria.md).

A test marked `purlin: <feature> RULE-<n>` answers a rule that has no proof, and its passing
tests are then the whole of its evidence. Such a rule is left to write a proof for, and reads
`no proof` in its strong cell: the audit has nothing to read its test against.

Each point below carries a pair: a poor proof, and the one that replaces it.

### Pass or fail

A proof a test carries out is pass or fail: the test checks an exact result, like the message
`Account locked`.

A judgment call is not. "It looks good" and "it is easy to use" are for a person to decide; a
test cannot decide them. Where it is a must, tag its proof `@manual`: no test
runs for it, `purlin:sign` stops there, and a person checks it and writes what they saw. Otherwise
leave it out. Where the thing judged is what an AI produced, a second
model may grade it, marked as that: "A proof about what an AI does", below.

A test may ask a model a question with one right answer, such as which commands it offers
after an install.

- Poor: "A model reads the consent page and finds it clear."
- Good: "The consent page names each use of the data above the button @manual".

### What is done, what is observed, the expected value

Every proof names three things:

1. **What is done.** The input, the action, and any state set up first. Without it the proof
   reads something that exists whether or not the software is right.
2. **What is observed.** What is then true for whoever uses the software: a payment is refused, a
   total is shown, a file is downloaded.
3. **The expected value.** The result that settles it: a number, a status, a state, or the exact
   text where a program or a signer depends on it. Without it almost any result satisfies the
   proof.

- Poor: "Verify the account lockout works."
- Good: "A wrong password is entered five times; the sixth attempt is refused, and a correct
  password is refused too."

Name the setup when the outcome depends on it: "With the customer's currency set to USD, an
invoice raised in EUR shows its total in both currencies."

### At least one failure case or boundary

A rule that refuses, limits, blocks or expires anything is proved in both directions: the case
that is allowed goes through, and the case that is not is refused. A rule proved in one
direction only is half proved. Name the exact input at the edge, not only the outcome.

- Poor: "Exports of up to 10,000 rows succeed."
- Good: "An export of exactly 10,000 rows downloads a file of 10,001 lines, the header and 10,000
  rows; one of 10,001 rows is refused and no file is downloaded."

### Where the risk is

The weight of a risk goes into the cases of its test. A computation or a data flow a mistake would
harm has a row for each boundary: each edge of a range, each time zone and change of clock, each
unit, each hand-off from one feature to the next. Look and feel is not a rule; a person judges it
outside Purlin.

### Written for a person who cannot read code

A proof names what a user, or a caller of the system, would see. It carries no source or test
file path, no function name, no class, no selector, class name or element id from a page's
markup, and no name of a test framework. Someone from product or QA reads it and can say
whether it shows the rule. A proof that says what is on the screen survives a rewrite of the
page.

- Poor: "Call `InvoiceService.total()` with the fixture in `tests/data/two_lines.json`; assert
  `result.amount == 11000`."
- Good: "An invoice with two lines of 50.00 each and 10 percent tax shows a total of 110.00."

Where the thing under test has no screen, such as a file format, an API or a command's output,
the proof names the observable output in words and values, not the source that produces it. Say the
result in the rule's own terms: is refused, is stored. A status code, an exit code, an option or a
message's words goes in a proof only where its rule is about that. What a refusal looks like is
shown once, in the proof of the one rule that says it.

- Poor: "Check the header constant in the CSV writer."
- Good: "The first line of an exported file reads `date,amount,currency`."

When the file is itself the product, such as a configuration template a project copies,
checking its text is the honest proof; word it as what a reader of that file finds: "A new
project's settings file carries `tests` as an empty list", not "search the template for `tests`".

Where the product is a library, its public names are what a caller sees: a proof may name a
function or class the library exports and an error type a caller gets back. A name from inside
the code, a private helper or a module the package does not export, stays out.

- Poor: "`_split_fields` returns three parts for a line with two commas."
- Good: "`parse_line` given `a,b` raises `LineTooShort`, and its message names the line."

### Written before the test, and not about the test

The proof comes first and the test implements it. The proof does not describe the test's
mechanics: no call, no assertion, no mock, no fixture, no spy.

- Poor: "Call `parse()` with `invoice 42` and assert the result raises."
- Good: "An invoice with the id `INV 42`, which holds a space, is refused and nothing is stored."

The first is a test. The second is a proof, and any test that shows it will do.

### One proof, one case

A proof holds one case: one starting situation, one action, and the results seen from it, in at
most 60 words. The refusal or the boundary that decides the must stands beside what is allowed in
the same proof, and more inputs are rows in its test's table of cases. The audit notes a proof
longer than 60 words, or one holding a second case, and does not find the rule weak for it.

- Poor: "Change the password, sign out, sign back in with the new password and check the
  activity log."
- Good: "After the password is changed, the old password is refused and the new one signs in."

One proof may name a list of like inputs: "Each of `0`, `-1` and `-0.5` is refused." Write a second
proof only where the must cannot be shown by one: another system, a check by hand, or a slow test.

A proof names one rule, or several only where it drives one flow through all of them. A proof
that names several rules to cover what they share, such as "every refusal above raises
`OrderError`", leaves one test standing for each of them: a bug that test misses makes every
one of those rules weak. Give each rule a proof of its own case.

### Written by AI, read by a person

AI may draft a proof. QA reads it against this page before it is committed, and checks two
things in particular:

- **It would fail if the rule were broken.** Picture the software doing the wrong thing; the
  proof must say that something different would be seen.
- **It does not simply restate the rule.** It adds the input, the action and a real value:
  "works correctly", "is handled properly" and "succeeds" are not values.

- Poor, as AI wrote it for the rule "A locked account refuses sign-in": "A locked account
  refuses sign-in correctly."
- Good: "After five wrong passwords the right one is refused, and 15 minutes later it signs in."

### Flow proofs

A proof that goes through the running app reads as arrange, act, observe.

- **Arrange:** the state a user would meet: an account, a basket, the page to open.
- **Act:** what a person does: click, type, submit.
- **Observe:** what shows at a boundary: text on the screen, the request that left the app,
  what is kept after the flow.

- Poor: "Assert `loginRedirect` uses the `access_as_user` scope."
- Good: "Open the app, enter an email and choose Sign in; the redirect to the identity provider
  asks for the scope `access_as_user`; after signing in with a test account and reopening the
  app, the email field shows the email entered."

A proof about a flow that could hold without the app running does not describe the flow;
rewrite it. Name the flow, never the tool that drives it.

### The operating system

A rule is the same on every system: it names one only where the behaviour is meant to differ.
Most proofs name none, and a run on any one system proves them.

Add `@env(windows)`, `@env(macos)` or `@env(linux)`, at most one per proof, only where the project
supports that system and it could change the answer: the code touches file paths and names, starts
other programs, locks or replaces files, or handles text encoding, line endings, permissions or
links. The rule is then not met, and not signed, until a result from that system exists. Whether
the software runs there in general is for the project's own tests, run on each system by its CI.

A rule that holds everywhere but could differ on Windows keeps its untagged proof and gains a
second proof tagged `@env(windows)`. One test may carry both, with a second marker comment.
Which run proves each is in [references/evidence_and_signoff.md](evidence_and_signoff.md),
"A run on another system".

### A test that takes a long time

Add `@slow` to a proof whose test takes a long time, like an integration test that starts a
server, a browser or a real service, or an acceptance test that walks a feature end to end. The proof and its test are written like any other, and
nothing in the test changes. `purlin:test` then leaves that test out while you build, and
`purlin:test --all` runs it; `references/purlin_commands.md` says exactly which run starts
what. Tag a proof slow when its test is slow enough that you would stop running the tests
between edits, and not before: a slow proof is checked less often, so a fast test of the same
claim is the better proof. An anchor's check across the whole project is a natural one to tag.
`@slow` may stand with `@env(...)`, and never with `@manual`, which has no test to leave out.
An AI proof is a slow proof without the tag.

### A proof about what an AI does

A rule about a prompt, a skill, an agent definition or a Claude project's instructions says
what the AI must do or produce with them. Its proof is an AI proof, tagged `@ai(<model>)`: its
test hands a sample input to the AI on that model, several times, and checks each output.
`references/formats/spec_format.md`, "The AI tags", is the syntax, and
`references/purlin_commands.md`, "The helper", is how the test makes the output.

Such a sentence can be checked three ways:

| Check | Tag | Who decides | Example |
|---|---|---|---|
| Exact | `@ai(<model>)` | The test, which looks for a value in the output | `With the sample report, the reply names the three findings by their ids @ai(claude-opus-5-5)` |
| Graded | `@ai(<model>) @graded(<grader>)` | A second model, which reads the output against the proof's sentence | `Asked for a refund over the limit, the reply refuses and blames nobody @ai(claude-opus-5-5) @graded(claude-haiku-4-5-20251001)` |
| By hand | `@manual` | A person, in the sign-off walk | `Read the reply to a refund over the limit against the brand voice guide @manual` |

Choose exact wherever the proof can name the thing to look for in the output: an id, a
phrase, a file written, a line that must be absent. Choose graded where the sentence needs
judgment a test cannot hold and an AI's opinion is enough. Choose by hand where a person must
look. One rule may take an exact proof and a graded one.

The model is part of what is shown. A person names it, in the tag: a proof says nothing about
a model it does not name, and a new model is a new tag.

A good AI proof names a sample input and the exact thing to check in the output.

- Poor: "The triage prompt handles reports well @ai(claude-opus-5-5)"
- Good: "With the sample report of three findings, the reply names `F-101`, `F-102` and
  `F-103` and no other id @ai(claude-opus-5-5)"

A graded proof's sentence is the whole criterion, so it stands alone. The grader is shown the
sentence, what the AI was given (the message, the instructions and the sample) and what it
produced (the reply and the files the session wrote), and nothing else. So a sentence may
compare the output with the input. It may not lean on anything the grader is not shown, such
as a guide the sentence points at. Write what must be true of the output in words a reader
of the input and the output can judge.

- Poor: "The reply follows the tone guide @ai(claude-opus-5-5) @graded(claude-haiku-4-5-20251001)"
- Good: "Asked for a refund over the limit, the reply refuses, gives the limit as the reason
  and blames nobody @ai(claude-opus-5-5) @graded(claude-haiku-4-5-20251001)"
- Good: "The summary states no fact the sample report does not hold @ai(claude-opus-5-5)
  @graded(claude-haiku-4-5-20251001)"

An AI proof may set a pass bar, `@ai(<model>, runs=24, pass=18)`: it then passes on a model
when at least 18 of its 24 model runs there pass. Without one, every model run must pass.

- Set the bar before the first run, and give the reason for it in the rule or in the spec's
  description. A bar added or lowered to get past a failure is a loosened proof.
- Put the bar below the rate you want, never at it: a behaviour right 75% of the time meets 18
  of 24 only 61% of the time.
- Give what must never happen no bar. Split a rule that mixes the two into a strict proof and
  one with a bar.
- Poor: "The reply leaks no order number and asks which order is meant @ai(claude-opus-5-5,
  runs=24, pass=18)"
- Good: "The reply names no order number of another customer @ai(claude-opus-5-5, runs=24)",
  beside "The reply asks which order is meant @ai(claude-opus-5-5, runs=24, pass=18)"

What an AI proof shows, and what it does not:

- Three passes of three show the behaviour held three times. They do not show it always holds.
- It passes on the models it names and says nothing about any other.
- A grade is an AI's opinion against one sentence. It reads `graded` everywhere, never
  `passed`, and a person may ask for a hand check on top.
- A rule read from instructions says what they ask for. Only its test shows what the AI does.

## Manual proofs

Human judgment, such as visual polish, wording or brand voice, is the one case for `@manual`;
a proof a test can settle carries none, whatever that test needs to run. Source files under
`views/`, `pages/`, `templates/` or `layouts/`, components with layout logic, and code
producing HTML are a signal that the proofs go through the running app or are `@manual`.

`@manual` means there is no test, so nothing runs and the audit has no test body to read. What
such a rule reads before and after a sign-off is in
[references/evidence_and_signoff.md](evidence_and_signoff.md).

## When a rule is stuck

Find the rule in the status table, read the cell that blocks it, then read the row. Every rule
carries two cells: `passed`, which the tests being met waits on, and `strong`, what the audit
found, which nothing waits on. A strong cell reading `waiting` waits on the passed cell,
whose row says what moves both.

| Cell | Word | What it means | What moves it |
|---|---|---|---|
| passed | `no test`, with `no proof written` | No proof line names the rule, and no test is marked with the rule's own id. `Left to do` counts it under `rules to write a test for`. | `purlin:build` writes a test marked with the rule's id, then `purlin:test`. Write the proof first with `purlin:spec`, so the test has a proof to carry out and the audit one to read it against. |
| passed | `no test`, with `no test for <PROOF-N>` | One of the rule's proofs has no test carrying its marker comment; the reason names each such proof. | `purlin:build` writes the test, then `purlin:test`. |
| passed | `failed` | A test for the rule failed. The reason names the file and the test. | Fix the code, or the test. See the next section. |
| passed | `failed`, with `<RULE-N or PROOF-N> is written twice in the spec` or `the spec holds a line left from a merge conflict` | The rule's own number, or the number of a proof naming it, is written twice, so the rule reads `failed` whatever its tests show; a line git left from a merge conflict does that to every rule of the spec. | `purlin:spec`, whose "Renumbering" resolves the conflict where both sides only added lines, and moves the line from the branch not yet merged when you say yes. |
| passed | `not run` | The rule's tests have no result in a current section. | Run `purlin:test`. |
| passed | `not run`, with `slow: runs with purlin:test --all` | A proof of the rule is tagged `@slow`, and no run that starts its test has passed it on the spec, code and tests as they stand. `Left to do` counts it under `slow proofs to run`. | Run `purlin:test --all`. |
| passed | `not run`, with `<model>: no run yet` or `<model>: 2 of 3 run` | An AI proof of the rule has no result on that model, or fewer model runs than are asked now: the model was added to the tag, was not reached, or `runs` went up. `Left to do` counts the rule under `rules to test on <model>`. | Run `purlin:test --all`. |
| passed | `failed`, with `<model>: 2 of 3 passed`, or `<model>: 16 of 24 passed, bar 18` | A model run of an AI proof failed on that model. One failure fails the proof, or, under a pass bar, fewer passed than the bar. The result stays until the spec, the code or the tests change. | Read the output of the failed model run under `.purlin/runtime/ai/`, then fix the prompt or the skill, or the test. See the next section. |
| passed | `graded` | The rule passes, and one of its proofs was graded by an AI. It counts as passing. | Nothing. |
| passed | `not run`, with `<System>: no run yet` | A proof carries `@env` for an operating system that has not run the rule's tests: no current section comes from it. | Run `purlin:test` on that system, or start the project's own run there, or drop the `@env` tag if any operating system could show it. |
| passed | `not run`, with `<PROOF-N>: <reason>` | The proof's every test skipped with `nothing to check: <reason>`, and the rule is a feature's own. Only an anchor's rule passes that way. | Give the test something to check, or move the rule to an anchor if it holds across the whole project. |
| passed | `partial` | The rule's tests passed on one operating system and failed on another. `partial` is not met. | Fix the code or the test for the system that failed, then run the tests there again. |
| passed | `out of date` | A pass exists but the spec, the code or the tests moved since; the reason names which. | Run the tests again; the next run clears it. |
| passed | `checked at sign-off` | Every proof of the rule is `@manual`, and no sign-off has noted it on its wording as it is. | Nothing to run. A person checks it in `purlin:sign`. |
| strong | `weak`, with `<file>::<test>: ...` | A heuristic spot test fired on the test the reason names. `references/review_criteria.md` lists the spot tests and what each finds. | Fix the test as the finding says, with `purlin:build`. |
| strong | `weak`, with `PROOF-N: the test still passes when <file>:<line> reads "<line>"` | The audit planted that bug in a copy of the project and the proof's own test still passed. The line under it, `PROOF-N: the AI says this breaks: <case>`, is the AI's claim about which case the bug breaks. | `purlin:build` writes the assertion the proof names and settles the finding with a test run. |
| strong | `no proof` | The rule's test passes and no proof says what it shows, so the audit has nothing to read the test against. | Write the proof with `purlin:spec`, then `purlin:audit`. |
| strong | `checked at sign-off` | The proof is `@manual`, so no test can be written and a person checks it. Where the rule also has a tested proof, the audit's `weak`, `spot-checked` or `out of date` is shown in its place. | Nothing: the sign-off walk of `purlin:sign` shows it and asks what the person saw. |
| strong | `not audited` | No audit has read this rule. | `purlin:audit`, when you want one, which writes the entry into the evidence. |
| strong | `spot-checked` | The spot tests found nothing and no bug was planted and caught. The reason follows the word. | Fix what the reason names, where there is something to fix, then `purlin:audit`. |
| strong | `out of date` | The rule, its proof, its test or its code changed since the audit read it. | `purlin:audit`, when you want one. |

## When a test fails, fix the code

There are three diagnoses, and the default assumption is the first.

| Diagnosis | What is wrong | Action |
|---|---|---|
| Code bug | The test asserts the correct behaviour and the code does not implement it. | Fix the code. The test is right. |
| Test bug | The test asserts the wrong thing: wrong status code, wrong field name, bad setup. | Fix the test. The code is right. |
| Spec drift | The rule does not match the intended behaviour. | Update the rule first, then the proof, then the test and the code. |

Never weaken an assertion to make a test pass (`assert status == 200` becoming
`assert status in [200, 401]`), never remove an assertion that was testing the right
thing, never change an expected value to match the actual value without finding out why
they differ, and never delete a failing test that proves a rule. A plain test that fails after a
deliberate change is `references/musts.md`'s.

If you change **what** a test asserts rather than how, the proof text may be wrong.
Re-read it. The rule, the proof text, the assertion and the code must all agree; when
one disagrees, find out which before you go on. Narrowing the proof text to match a
weaker test is not a fix: it lowers the claim instead of strengthening the evidence,
and on a remote anchor's rule it is never allowed, because the anchor is an
upstream-owned contract. Silently changing an assertion to match actual behaviour is
the most common way an agent introduces a correctness bug.

For an AI proof the code is the prompt or the skill. One failed model run of three is a
failure, not noise: never change `runs` to get past it, never add or lower a pass bar, never
run `purlin:test --clean` for another try, and never loosen the proof.

## Reviewing the rules a project has

Only when a person asks. Reword no rule unless asked.

Read each rule with its tests and code. The first line that fits decides.

| The rule | Verdict |
|---|---|
| Alone states a file format's field, an option, an exit code or a setting others depend on | Keep |
| Fixes wording or layout no program reads | Cut, into the command's saved-output test |
| Harms and misleads nobody if it breaks, says how the code works, or is about a document or process | Cut |
| Is one more case of another rule in the same spec | Fold |
| None of these | Keep, and say what would break |

Judge the harm, not the words: a rule in code words may guard a real one.

1. Write a card for each spec. Show them in groups a person reads in about ten minutes:

   ```markdown
   ## booking

   8 rules today, 3 after: keep 2, fold 2, plain test 1, saved output 1, delete 1, question 1.

   **Stays, and what would break without it**
   - 1, two patients never hold one slot: *two people arrive at once.*
   - 4, the feed gives `start` in UTC: *the hospital's calendar shows the wrong hour.*

   **Folds**
   - Into 1: 2, a slot booked by phone; 3, two bookings in one second.

   **Cut**
   - Plain test: 5, a reminder is retried 3 times, a tuned number.
   - Saved output: 6, the words of the daily list.
   - Delete: 7, the order of the setup page.

   **Question.** 8: does anyone rely on weeks starting on Monday?

   **Protection lost.** Only plain tests notice a reminder sent once. Nothing checks the setup page.

   **Ask by name.** 3 is proven on Windows: its proof moves to 1 with the tag.
   ```

   Ask by name about each rule that goes and has a hand check, a tagged proof or a case the kept
   rule's words leave out, or is an anchor's. A rule that stays keeps its system tag. Where one
   goes, say by name what runs its test on that system from now on; `nothing` goes under
   Protection lost.
2. **Stop and ask.** Remove nothing before a yes.
3. Make one commit per spec. Where the code shows a card is wrong, leave the rule and say so.
   - **Fold:** put the case in the kept rule's test as a row first. Then remove the rule, its proof
     and its comment.
   - **Cut:** remove the same three. The test stays where `references/musts.md`, "Plain tests",
     keeps it; else it goes, with what only it used.
   - Correct each line citing the rule, and the spec's description and scope. Leave the
     `> Highest-` lines. Delete a spec with no rule left.
   - Never weaken a test that proves a kept rule.
4. Run the plain tests, and say what runs them from now on: Purlin does not. Then run
   `purlin:test --all`. Signed packages do not change.
