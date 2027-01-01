"""What a command prints, held to a saved copy.

Each case runs a command on a small project and compares all it prints with
`dev/fixtures/saved-output/<case>.txt`, in which the system's name reads
`<System>`. These are plain tests, tied to no rule: `bash dev/run_tests.sh`
and the workflow `tests.yml` run them. After a deliberate change of the
words, write the copies again and read the difference before you commit it:

    PURLIN_SAVE_OUTPUT=1 python3 -m pytest dev/test_saved_output.py

The two examples of the status skill are held the same way, the skill's own
page being the saved copy: what a reader is shown is what the script prints.
"""

import datetime
import json
import os
import re
import subprocess
import sys

import pytest

from mcp_project import (GRADER, OPUS, PROJECT_ROOT, SONNET, Project,
                         _ai_entry, _commit_tests, _entry, _git,
                         _marked_tests, _model, _write, ai_spec,
                         purlin_evidence, spec_with_a_hand_check)
from skill_checks import read, skill_path, under_heading

SAVED = os.path.join(PROJECT_ROOT, 'dev', 'fixtures', 'saved-output')
STATUS_PY = os.path.join(PROJECT_ROOT, 'scripts', 'run', 'purlin_status.py')


def printed(made, *args):
    """What the status script prints for the project `made`."""
    done = subprocess.run(
        [sys.executable, STATUS_PY, '--project-root', made.root] + list(args),
        capture_output=True, encoding='utf-8', cwd=made.root,
        stdin=subprocess.DEVNULL, timeout=180)
    assert done.returncode == 0, done.stdout + done.stderr
    system = purlin_evidence.os_word(purlin_evidence.host_os())
    return done.stdout.replace(system, '<System>')


# --- `purlin:status <name>`, one spec's page ----------------------------------

# One rule for each thing the page can say of a rule.
RULES = (
    ('A known user with the right password is signed in', ''),
    ('A wrong password signs nobody in, whatever the letter case of the '
     'address, and whether or not the account it names is there', ''),
    ('The page names the address it was given', None),
    ('The reset mail is readable on a phone', ' @manual'),
    ('The reply names the wait', ' @ai(%s, %s)' % (OPUS, SONNET)),
    ('The reply blames nobody',
     ' @ai(%s, runs=24, pass=18) @graded(%s)' % (OPUS, GRADER)),
    ('The reply gives no other address', ' @ai(%s, runs=24, pass=18)' % OPUS),
    ('An account locks after 5 wrong passwords', ''),
    ('A locked account opens again after 15 minutes', ''))


def a_feature():
    made = Project(spec=(
        '# Feature: login\n\n> Scope: src/login.py\n\n## Rules\n\n'
        + ''.join('- RULE-%d: %s\n' % (number, rule)
                  for number, (rule, _tag) in enumerate(RULES, 1))
        + '\n## Proof\n\n'
        + ''.join('- PROOF-%d (RULE-%d): Case %d is as the rule says%s\n'
                  % (number, number, number, tag)
                  for number, (_rule, tag) in enumerate(RULES, 1)
                  if tag is not None)))
    _write(os.path.join(made.root, 'tests', 'test_login.py'),
           _marked_tests('PROOF-1', 'PROOF-2', 'RULE-3', 'PROOF-5', 'PROOF-6',
                         'PROOF-7', 'PROOF-9')
           + '# purlin: login PROOF-1\ndef test_proof_1_again():\n    pass\n')
    _git(made.root, 'add', '-A')
    _git(made.root, 'commit', '-q', '-m', 'test(login): marked tests')
    made.evidence([
        _entry('PROOF-1', 'RULE-1'),
        dict(_entry('PROOF-1', 'RULE-1'), test_name='test_proof_1_again'),
        _entry('PROOF-2', 'RULE-2', status='fail'),
        _entry('RULE-3', 'RULE-3'),
        _ai_entry('PROOF-5', 'RULE-5', _model(OPUS, 'pass', 'pass', 'pass'),
                  status='not run'),
        _ai_entry('PROOF-6', 'RULE-6',
                  _model(OPUS, *['pass'] * 19 + ['fail'] * 5, bar=18,
                         grader=GRADER)),
        _ai_entry('PROOF-7', 'RULE-7',
                  _model(OPUS, *['pass'] * 16 + ['fail'] * 8, bar=18)),
        _entry('PROOF-9', 'RULE-9', status='fail')])
    # The tool's words are kept for PROOF-2's test and not for PROOF-9's.
    _hold(made, 'PROOF-2', reported={
        'cases': [{'name': 'test_proof_2', 'class': 'tests.test_login',
                   'outcome': 'fail', 'duration': 0.01,
                   'text': 'AssertionError: signed in as %s\nsecond line'
                           % ('ada' * 80)}],
        'report': {'file': '.purlin/runtime/reports/pytest.xml',
                   'sha256': 'a' * 64}})
    made.audit('RULE-1')
    for entry_id, days in (('PROOF-1', 3), ('RULE-3', 0)):
        taken = (datetime.datetime.now(datetime.timezone.utc)
                 - datetime.timedelta(days=days))
        _hold(made, entry_id, carried={
            'commit': 'a1b2c3d4' * 5,
            'at': taken.strftime('%Y-%m-%dT%H:%M:%SZ'),
            'machine': 'dana-laptop', 'email': 'dana@example.com'})
    return made


def _hold(made, entry_id, **fields):
    """Add `fields` to what `login`'s evidence holds for one proof or rule."""
    path = os.path.join(made.root, '.purlin', 'evidence', 'local',
                        'login.json')
    with open(path, encoding='utf-8') as handle:
        data = json.load(handle)
    for section in data['platforms'].values():
        for entry in section['proofs']:
            if entry['id'] == entry_id:
                entry.update(fields)
    _write(path, json.dumps(data, indent=2, sort_keys=True))


def an_anchor():
    made = Project(spec=None)
    made.spec('# Anchor: security\n\n## Rules\n\n- RULE-1: No eval anywhere\n'
              '\n## Proof\n\n- PROOF-1 (RULE-1): A search for eval( finds '
              'none\n', name='security', category='_anchors')
    return made


def the_skills_example():
    """`RULE-1` passed and strong, `RULE-2` with no test, and `RULE-3` a hand
    check."""
    made = Project(spec=spec_with_a_hand_check(3))
    _commit_tests(made, 'PROOF-1')
    made.evidence([_entry('PROOF-1', 'RULE-1')])
    made.audit('RULE-1')
    return made


def the_skills_ai_example():
    """An AI proof on two models: passed on the first, not run on the
    second."""
    made = Project(spec=ai_spec('@ai(%s, %s)' % (OPUS, SONNET)))
    _commit_tests(made, 'PROOF-1', 'PROOF-2')
    made.evidence([_entry('PROOF-1', 'RULE-1'),
                   _ai_entry('PROOF-2', 'RULE-2',
                             _model(OPUS, 'pass', 'pass', 'pass'),
                             status='not run')])
    return made


def _page(build, name='login'):
    made = build()
    try:
        return printed(made, '--spec', name)
    finally:
        made.close()


CASES = {'status-spec-feature': lambda: _page(a_feature),
         'status-spec-anchor': lambda: _page(an_anchor, 'security')}


@pytest.mark.parametrize('case', sorted(CASES))
def test_a_command_prints_what_its_saved_copy_holds(case):
    path = os.path.join(SAVED, case + '.txt')
    shown = CASES[case]()
    if os.environ.get('PURLIN_SAVE_OUTPUT'):
        _write(path, shown)
    with open(path, encoding='utf-8') as handle:
        assert shown == handle.read()


@pytest.mark.parametrize('at, build', [(0, the_skills_example),
                                       (1, the_skills_ai_example)])
def test_the_status_skills_examples_are_what_the_script_prints(at, build):
    blocks = re.findall(
        r'^```(\w*)\n(.*?)^```',
        under_heading(read(skill_path('status')), 'With a name'), re.M | re.S)
    examples = [body for language, body in blocks if not language]
    assert examples[at] == _page(build)
