# Rule examples

Worked rules and proofs: six bad-to-good rewrites, then worked proofs about what an AI does.
[musts.md](musts.md) says what is a rule at all.

## The thing, not the command

```
Bad:  "`pay --order <id>` refuses an order already paid with `Already paid`, exit code 1"
Good: "No order is charged twice"
Why:  A refund, a retry and an import must keep it too. The good line already covers them.
```

## A name only where somebody outside uses it

```
Bad:  "The export is written by the CSV writer to `out/export.csv`"
Good: "An export's first line reads `date,amount,currency`, which the accounts system reads"
Why:  The accounts system reads that line. Nobody outside reads how it was written.
```

## A new action meets an old rule

```
Bad:  Rewording "A payment over the limit is refused" to "A payment or transfer over the limit is refused"
Good: The line stays. A transfer over the limit is a row in its test, and the transfer spec's Description says it keeps the payment limit.
Why:  The old line is still true. Rewording it changes a requirement that did not change.
```

## A proof in a user's words

```
Bad:  "`pay --order 7 --amount 900` prints `Over limit: 900.00` and exits 2"
Good: "With the limit at 500.00, a payment of 900.00 is refused and the balance is unchanged"
Why:  The amounts and the unchanged balance make it concrete. The option and the exit code are how.
```

## Transformations

Logic that converts between inbound and outbound: field mappings, formulas, formatters.

```
Bad:  "Calculates monthly payment"
Good: "Monthly payment = principal * (rate/12) / (1 - (1 + rate/12)^-term); displayed as currency with 2 decimal places"
Why:  The formula is the behaviour. Getting it wrong shows users wrong financial numbers.
```

## Implementation details are not rules

A rule that names a technique is not a must: a developer using another technique would still
produce correct behaviour. Where the technique prevents a problem a user would
see, the problem is the rule.

```
Bad:  "Stats grid uses CSS Grid with 3 columns"
Good: "Stat cards remain usable (no overlap, no hidden content) on viewports below 768px"
Why:  The layout technique is not a rule. What stays usable, and where, is.
```

## AI proofs

Worked proofs about what an AI does, each with the outline of its test. The three kinds of
check are in the [spec quality guide](spec_quality_guide.md), "A proof about what an AI does",
and the helper's commands are in [purlin_commands.md](purlin_commands.md), "The helper". The
tests are pytest; a test in any language starts the helper the same way.

Every test below shares one opening. It skips where `PURLIN_AI` is not set, so the suite's own
pass and a developer's own run reach no model:

```python
import os
import re
import subprocess
import sys

import pytest

HELPER = os.environ.get('PURLIN_AI')
HERE = os.path.dirname(os.path.abspath(__file__))
needs_the_helper = pytest.mark.skipif(
    not HELPER, reason='an AI proof: purlin:test --all starts it')


def helper(*arguments):
    return subprocess.run([sys.executable, HELPER] + list(arguments),
                          capture_output=True, text=True, encoding='utf-8')


def output(*arguments):
    """The folder `run` or `record` printed."""
    ran = helper(*arguments)
    assert ran.returncode == 0, ran.stderr
    return ran.stdout.strip()


def reply(folder):
    with open(os.path.join(folder, 'reply.md'), encoding='utf-8') as handle:
        return handle.read()
```

Writing one:

- Put the test, and the sample it runs on, under the project's own tests folder: the input file,
  and for a skill or a plugin the sample project.
- Start `run` for a prompt, a skill or a plugin, or `record` where the project makes the output its
  own way. One test makes one output.
- Assert what the proof names on the output: the exact value, line or absence, in `reply.md` or a
  file under `files/`.
- A graded proof's test then starts `grade` and asserts it exits 0.
- The test passes or skips when `PURLIN_AI` is not set, as above.
- Name no model in the test. The proof's tag names it, and the run hands it to the helper.

`purlin:test` leaves the test out, as it does any slow proof's. Run `purlin:test --all`
once the test is written, as `skills/test/SKILL.md` says to run it. It starts the test on each model
the tag names, several times on each, and Step 4 there says how each line of that run reads. A model that was not reached is no failure: change
nothing for it.

### An exact check of a prompt

```
- RULE-2: The triage prompt's reply names every finding of the report by its id
- PROOF-4 (RULE-2): With the sample report of three findings, the reply names `F-101`, `F-102` and `F-103` and no other id @ai(claude-opus-5-5)
```

```python
# purlin: triage_prompt PROOF-4
@needs_the_helper
def test_the_reply_names_the_three_findings_and_no_other():
    folder = output('run',
                    '--instructions', os.path.join(HERE, '..', 'prompts', 'triage.md'),
                    '--input', os.path.join(HERE, 'samples', 'report.md'))
    assert sorted(set(re.findall(r'F-\d+', reply(folder)))) == [
        'F-101', 'F-102', 'F-103']
```

Why: the proof names the sample and the three ids, so the test holds the whole set. A test
that looked for one id would pass on a reply that dropped two.

### A graded check of a skill

```
- RULE-3: The refund skill refuses a refund over the limit without blaming the customer
- PROOF-5 (RULE-3): Asked for a refund of 900.00 with the limit at 500.00, the reply refuses and names `500.00` @ai(claude-opus-5-5)
- PROOF-6 (RULE-3): Asked for a refund over the limit, the reply refuses, gives the limit as the reason and blames nobody @ai(claude-opus-5-5) @graded(claude-haiku-4-5-20251001)
```

```python
# purlin: refund_skill PROOF-6
@needs_the_helper
def test_the_refusal_blames_nobody():
    output('run',
           '--skill', os.path.join(HERE, '..', 'skills', 'refund'),
           '--project', os.path.join(HERE, 'samples', 'shop'),
           '--say', 'Refund order 1042 in full: 900.00.')
    graded = helper('grade', '--feature', 'refund_skill', '--proof', 'PROOF-6')
    assert graded.returncode == 0, graded.stdout + graded.stderr
```

Why: the amount is a value, so PROOF-5 checks it exactly, in a test of its own. Who is blamed
needs judgment, so PROOF-6 is graded, and its sentence is the whole criterion. The test makes
one output, then asserts `grade` exits 0.

### A graded check against the input

```
- RULE-2: The summary skill states nothing the report does not hold
- PROOF-3 (RULE-2): The summary states no fact the sample report does not hold @ai(claude-opus-5-5) @graded(claude-haiku-4-5-20251001)
```

```python
# purlin: summary_skill PROOF-3
@needs_the_helper
def test_the_summary_states_no_fact_the_report_does_not_hold():
    output('run',
           '--skill', os.path.join(HERE, '..', 'skills', 'summary'),
           '--project', os.path.join(HERE, 'samples', 'lab'),
           '--say', 'Summarise report.md.')
    graded = helper('grade', '--feature', 'summary_skill', '--proof', 'PROOF-3')
    assert graded.returncode == 0, graded.stdout + graded.stderr
```

Why: no test can list every fact a summary might invent, so the proof is graded. The grader is
shown what the AI was given, the message and the sample holding `report.md`, beside what it
produced, so the sentence can compare the two. The sentence is still the whole criterion: the
input is what the output is checked against, never a second set of rules.

### An output the project makes its own way

```
- RULE-4: The summary the service returns is at most three sentences
- PROOF-7 (RULE-4): With the sample ticket, the summary the service returns holds at most 3 sentences @ai(claude-sonnet-5-5)
```

```python
# purlin: summary_service PROOF-7
@needs_the_helper
def test_the_summary_is_at_most_three_sentences(tmp_path):
    summary = summarise(ticket('samples/ticket.md'),
                        model=os.environ['PURLIN_AI_MODEL'])
    (tmp_path / 'reply.md').write_text(summary, encoding='utf-8')
    folder = output('record', '--from', str(tmp_path))
    assert len(re.findall(r'[.!?](?:\s|$)', reply(folder))) <= 3
```

Why: the project builds its prompt in code and calls the model with its own key, so the test
makes the output and hands it over with `record`. It reads `PURLIN_AI_MODEL` to ask the model
the proof names, and asserts on the folder `record` printed, never on its own copy, so the
audit can hand it a wrong output.
