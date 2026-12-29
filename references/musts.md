# Musts

What belongs in a spec, what stays a plain test, and what an agent does with both when the
software changes. This page is the one home of these criteria.

A spec lists what the software may never break. The code is the record of how it works.

## What makes a rule a must

A must is something that may never break. A line is one when breaking it would do at least one
of these:

- harm a user or their data;
- break something another program, another team or an older version depends on;
- make a result, a status or a sign-off read better than the truth;
- open a security hole.

If none applies, it is not a rule.

| A must | Not a must |
|--------|------------|
| Deleting an account removes every row of that person's data | The delete runs as one database call: how the code does it today |
| An export's first line reads `date,amount,currency`, which the accounts system reads | An export with 3 rows, where one with 2 is already checked: one more case |
| A payment the bank refused never shows as paid | The exact words of a message no program reads |
| A signed-out person cannot open an invoice | The list loads 25 rows at a time: a tuned number |

## One must, one rule, one test

One must is one rule, on one line, with one test. More cases of the same must are rows in that
test's table of cases, not more rules. The same must reached by another command, option or
spelling is one more row in the existing rule's test, never a new rule. Write a second rule only
for a second thing that must never break. Keep both short: the rule is the must in one sentence,
and its proof names the one case that decides it. A must only a person can judge has a hand check
in place of a test.

## Plain tests

A plain test is a test tied to no rule: it has no `purlin:` comment above it. The project
manages its plain tests. Purlin does not run, count or record them. One in the same file as a
test that proves a rule may start with it, and its result is ignored.

Keep a plain test only when all four answers are yes:

1. Does it name a wrong result that a user or another part of the software would see?
2. Did it fail before the change it was written for?
3. Does it run the real code, and not a fake written for the test?
4. Is it the only test that fails for this?

On any no, drop it, or make it a row in an existing table of cases.

Never keep a test that restates a constant or source text, one that only checks that a mock (a
stand-in for real code) was called, or one built on a hand-made fake where the real code could
run.

## Messages and fixes

- **A message's wording.** Each command has one saved-output test, which compares what it prints
  with a saved copy. The wording is never a rule unless a program or a signer depends on it.
- **A fix.** Where the bug broke what a recorded rule states, the case that reproduces it becomes a
  row of that rule's test or, where it cannot be a row, a second test under the same comment. Where
  no rule states it and it is a must, record the rule. Otherwise add a plain test that names the bug.

## When a request changes the software

| What happens | What the agent does |
|--------------|---------------------|
| The request conflicts with a rule | Change the rules so they agree with the request and with each other, build, and report which rules changed, which were removed and why. Stop and ask only where its main intent is unclear |
| The request has a consequence it does not spell out, such as how another command now tells two matches apart | Decide it, build it and name it under `Decided` in the closing report. Do not stop to ask |
| A plain test fails after a deliberate change | Repair it when what it claims still holds. Delete it when the change removed the claim. Say which. Ask only when the change was not meant to touch that behaviour |
| A behaviour is removed | Delete its tests in the same commit |
| A test that proves a rule is in the way | Leave what it checks alone unless the request changed the rule. Renaming it, repairing its setup or making it stricter is not a change to what it checks |

## The closing report

What is a must is a judgment call. The agent makes it, keeps working, and ends its reply with
this, leaving out a line that has nothing to name:

```
Rules added: <spec> RULE-N, <what must never break>.
Rules changed: <spec> RULE-N, <what changed, and why>.
Rules removed: <spec> RULE-N, <what it said, and why it went>.
Tests changed, rule unchanged: <spec> RULE-N, <what its test checked, and checks now>.
Left as plain tests: <what each checks>.
Decided: <what the request left open, and what you chose>.
These are judgment calls. Say which to change.
```

Where nothing was added, changed or removed, the first line is `No rule changed.` A person may
tell the agent to ask about each choice instead.
