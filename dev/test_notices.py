"""The parts of a warning in the dashboard's data: what it is about, its kind,
the rest of the line and the line whole.

The one shape of a warning in the terminal, a proof shown by the words that
changed and the lines of one kind folded into one are held by the saved copies
`status-warnings` and `status-reworded-proofs` of `dev/test_saved_output.py`.
Each test here is a plain test.
"""

import os
import subprocess

from mcp_project import Project, _git, _write
# `mcp_project` puts `scripts/mcp` on the path.
from purlin import notices

KEYS_SPEC = (
    '# Feature: login\n\n> Scope: src/login.py\n\n## Rules\n\n'
    '- RULE-1: The package holds the keys the rule names and no other\n\n'
    '## Proof\n\n'
    '- PROOF-1 (RULE-1): The package holds exactly the sixteen keys the '
    'rule names\n')
KEYS_TEST = ('# purlin: login PROOF-1\n'
             'def test_keys():\n'
             '    assert True\n')


def _commit(root, message):
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', message)


def _reworded_project():
    """`login`, whose PROOF-1 says `sixteen` when its test is committed and
    `seventeen` one commit later. `(project, sha7 of the test's commit)`."""
    made = Project(spec=None)
    made.spec(KEYS_SPEC)
    _write(os.path.join(made.root, 'src', 'login.py'), 'KEYS = 17\n')
    _write(os.path.join(made.root, 'tests', 'test_login.py'), KEYS_TEST)
    _commit(made.root, 'feat(login): the keys and their test')
    sha7 = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=made.root,
                          capture_output=True, text=True).stdout[:7]
    made.spec(KEYS_SPEC.replace('sixteen', 'seventeen'))
    _commit(made.root, 'spec(login): seventeen keys')
    return made, sha7


def _reworded_line(sha7):
    return ('login PROOF-1 (RULE-1): test comment to correct. "sixteen" '
            'became "seventeen" after tests/test_login.py:1 last changed '
            '(%s). Run purlin:build login.' % sha7)


class TestTheDashboardsData:

    def test_the_payload_carries_the_line_in_its_parts(self):
        made, sha7 = _reworded_project()
        try:
            data = made.payload()
        finally:
            made.close()
        line = _reworded_line(sha7)
        assert data['notices'] == [{
            'tone': 'warn', 'kind': 'to_correct',
            'label': 'test comment to correct',
            'about': 'login PROOF-1 (RULE-1)', 'feature': 'login',
            'rule': 'RULE-1',
            'rest': '"sixteen" became "seventeen" after tests/test_login.py:1 '
                    'last changed (%s). Run purlin:build login.' % sha7,
            'text': line}], data['notices']

    def test_a_line_with_no_kind_is_carried_whole(self):
        assert notices.entries(['A line of some other sort.'], 'warn') == [{
            'tone': 'warn', 'kind': None, 'label': None, 'about': None,
            'feature': None, 'rule': None,
            'rest': 'A line of some other sort.',
            'text': 'A line of some other sort.'}]
