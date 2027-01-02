"""What the audit prints, held to a saved copy.

Each case audits a small project with a fake `claude`, settles one of its
rules or prints what the audit read, and compares every line of the audit with
`dev/fixtures/saved-output-audit/<case>.txt`, in which the time an audit read
a rule reads `<time>`. What a settle prints of its test run before the audit,
and of the status after it, is left out. These are plain tests, tied to no
rule: `bash dev/run_tests.sh` and the workflow `tests.yml` run
them. After a deliberate change of the words, write the copies again and read
the difference before you commit it:

    PURLIN_SAVE_OUTPUT=1 python3 -m pytest dev/test_saved_output_audit.py

The other commands are held the same way by `dev/test_saved_output.py`.
"""

import contextlib
import io
import os
import re
import subprocess
import sys

import pytest

import fake_claude
import fake_claude_session
import sample_lab
import test_ai_audit as audits
import test_planted_bug as bugs

SAVED = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures',
                     'saved-output-audit')


def _settled(text):
    """`text` without what differs by day."""
    return re.sub(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', '<time>', text)


def _runs(*runs):
    """Each run as its name, the lines it printed and its exit."""
    return '\n'.join('== %s\n%s\n\nexit %d\n' % (name, '\n'.join(lines), code)
                     for name, code, lines in runs)


def _of_the_audit(lines):
    """The lines a run of the script printed from its audit alone."""
    first = next(at for at, line in enumerate(lines)
                 if line.startswith('Evidence written to '))
    last = next(at for at, line in enumerate(lines)
                if line.startswith('The audit found '))
    return lines[first + 2:last + 1]


# --- an audit -----------------------------------------------------------------

def audit_twice(folder):
    """The sample lab: bugs caught, a bug that survived, a test that checks
    nothing and answers no bug could be made from; then read again."""
    made = sample_lab.audited(folder)
    return _runs(('audited', made.first['code'], made.first['lines']),
                 ('read again', made.again['code'], made.again['lines']))


def audit_no_bug_named(folder):
    """A reason the model gives for no bug that could be taken for one of the
    audit's own: as it is asked, and as the kept result is read again."""
    with pytest.MonkeyPatch.context() as patch:
        directory = fake_claude.install(str(folder / 'claude'), answers=[
            {'PROOF-1': 'no bug: the refund path the proof names is not in '
                        'the project\n'}])
        patch.setenv('PATH', directory + os.pathsep + os.environ['PATH'])
        root = bugs.project(folder, {'PROOF-1': bugs.STRONG})
        code, lines, _before, _after = bugs.audit(root)
        out = io.StringIO()
        again = bugs.audit_run.run(root, None, ['age'], again=True, out=out)
    return _runs(('asked', code, lines),
                 ('read again', again, out.getvalue().splitlines()))


# --- a settle -----------------------------------------------------------------

def _lab(folder, name, *rules, **how):
    made = sample_lab.settled(folder / name, rules=rules, **how)
    assert made.errors == [], made.errors
    return name.replace('-', ' '), made.code, _of_the_audit(made.lines)


def settle_a_planted_bug(folder):
    """A bug the changed test now catches, one whose test is as it was, and
    one judged sound: a new bug is planted, and it is caught or survives."""
    return _runs(
        _lab(folder, 'now-caught', 'RULE-3', change=sample_lab.strengthen),
        _lab(folder, 'test-as-it-was', 'RULE-3'),
        _lab(folder, 'new-bug-caught', 'RULE-3', sound=('PROOF-5',),
             answers=[sample_lab.SECOND_CAUGHT]),
        _lab(folder, 'new-bug-survives', 'RULE-3', sound=('PROOF-5',),
             answers=[sample_lab.SECOND_SURVIVES]))


def settle_with_no_new_bug(folder):
    """A bug dropped and none planted after it: the model names none, or is
    not reached. `RULE-4` has nothing to settle."""
    return _runs(
        _lab(folder, 'none-named', 'RULE-2', 'RULE-4', sound=('PROOF-3',)),
        _lab(folder, 'model-not-reached', 'RULE-2', sound=('PROOF-3',),
             exit_code=1))


def settle_a_spot_finding(folder):
    """A finding of the spot tests, settled with its test fixed and with its
    test as it was."""
    return _runs(
        _lab(folder, 'test-fixed', 'RULE-7',
             change=sample_lab.check_the_accession_numbers),
        _lab(folder, 'test-as-it-was', 'RULE-7'))


# --- an AI output ---------------------------------------------------------------

def _note(folder, name, answers):
    (folder / name).mkdir()
    root = sample_lab.build_note(folder / name)
    return root, sample_lab.note_audit(root, answers)


def audit_an_ai_output(folder):
    """A wrong output that survives and is then caught, one not planted
    because the test does not pass on the kept output, a model not reached,
    and no output kept on this machine."""
    planted = [sample_lab.wrong_outputs()] * 2
    root, first = _note(folder, 'survives', planted + [sample_lab.ACCEPT])
    unchanged = sample_lab.note_settle(root, ['RULE-1'])
    sample_lab.the_barcode(root)
    caught = sample_lab.note_settle(root, ['RULE-1'])
    for run in (unchanged, caught):
        run['lines'] = _of_the_audit(run['lines'])
    _root, rejected = _note(folder, 'rejected', planted + [sample_lab.REJECT])
    _root, alone = _note(folder, 'not-reached',
                         [fake_claude_session.answer(exit_code=1)])
    (folder / 'not-kept').mkdir()
    root = sample_lab.build_note(folder / 'not-kept')
    audits.remove_the_outputs(root)
    gone = sample_lab.note_audit(root, planted)
    return _runs(*((name, run['code'], run['lines']) for name, run in (
        ('survives', first), ('settled, test as it was', unchanged),
        ('settled, test changed', caught),
        ('the kept output does not pass', rejected),
        ('the model is not reached', alone), ('no output kept', gone))))


# --- `scripts/review/ai_audit.py`, one rule -------------------------------------

def _printout(root, rule):
    done = subprocess.run(
        [sys.executable, audits.AI_AUDIT_PY, '--project-root', root,
         '--feature', sample_lab.NOTE_FEATURE, '--rule', rule],
        capture_output=True, encoding='utf-8')
    return done.returncode, done.stdout.splitlines()


def one_rule(folder):
    """What the audit read and found for one rule of the sample lab, and for
    one about an AI's output, with that output kept and with it gone."""
    lab = sample_lab.audited(folder / 'lab')
    root, _run = _note(folder, 'note', [sample_lab.wrong_outputs()] * 2
                       + [sample_lab.ACCEPT])
    kept = _printout(root, 'RULE-1')
    audits.remove_the_outputs(root)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = audits.audit_module.main(
            ['--feature', sample_lab.FEATURE, '--rule', 'RULE-3',
             '--project-root', lab.root])
    return _runs(('a planted bug', code, out.getvalue().splitlines()),
                 ('an AI output', *kept),
                 ('its output not kept', *_printout(root, 'RULE-1')))


CASES = {'audit-twice': audit_twice,
         'audit-no-bug-named': audit_no_bug_named,
         'audit-an-ai-output': audit_an_ai_output,
         'settle-a-planted-bug': settle_a_planted_bug,
         'settle-with-no-new-bug': settle_with_no_new_bug,
         'settle-a-spot-finding': settle_a_spot_finding,
         'one-rule': one_rule}


@pytest.mark.parametrize('case', sorted(CASES))
def test_the_audit_prints_what_its_saved_copy_holds(case, tmp_path):
    path = os.path.join(SAVED, case + '.txt')
    shown = _settled(CASES[case](tmp_path))
    if os.environ.get('PURLIN_SAVE_OUTPUT'):
        os.makedirs(SAVED, exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(shown)
    with open(path, encoding='utf-8') as handle:
        assert shown == handle.read()
