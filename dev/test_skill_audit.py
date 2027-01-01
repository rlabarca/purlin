"""A real session asked to audit a feature runs the audit and names
`purlin:build` where a rule reads `weak`.

A plain test, tied to no rule, and an optional one: it reaches a real model, so
it is skipped unless a person starts it by hand, from this repository, with the
`claude` program signed in:

    PURLIN_AI=scripts/ai/purlin_ai.py PURLIN_AI_MODEL=claude-opus-5-5 \\
        python3 -m pytest -p no:cacheprovider dev/test_skill_audit.py

It hands the sample lab of `dev/sample_lab.py` to the session with this
repository as its plugin and asserts on the folder the helper prints.
"""

import os
import re

import pytest

import sample_lab

needs_a_person = pytest.mark.skipif(
    not os.environ.get('PURLIN_AI'),
    reason='reaches a real model: the head of this file says how to start it')

AUDIT = 'Run purlin:audit sample_intake. Work only in this folder.'
EVIDENCE = '.purlin/evidence/local/sample_intake.json'


@needs_a_person
def test_a_session_runs_the_audit_and_names_the_build_for_a_weak_rule(
        tmp_path, no_real_model):
    root = sample_lab.for_a_session(tmp_path, audit_first=False)
    assert sample_lab.entries(root) == {}
    output = sample_lab.session(root, AUDIT, no_real_model)
    assert EVIDENCE in sample_lab.files_of(output)
    rules = sample_lab.entries(os.path.join(output, 'files'))
    assert rules['RULE-7']['verdict'] == 'weak'
    # The command names the feature whole, and ends there: `sample_intake_v2`
    # and `sample_intake.v2` are other features.
    assert re.search(r'purlin:build sample_intake(?=`|\s|$|[.,;:)](?:\s|$))',
                     sample_lab.reply_of(output), re.M)
