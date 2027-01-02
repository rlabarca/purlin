"""What `purlin:sign` prints, held to a saved copy.

Each case signs a small project, or a tree of them, and compares every line
of the walk, each question with the answer typed after it, with
`dev/fixtures/saved-output-signoff/<case>.txt`, in which a commit reads
`<sha7>`, the end of a key `<key>` and the system this machine runs
`<system>`. These are plain tests,
tied to no rule: `bash dev/run_tests.sh` and the workflow `tests.yml` run
them. After a deliberate change of the words, write the copies again and read
the difference before you commit it:

    PURLIN_SAVE_OUTPUT=1 python3 -m pytest dev/test_saved_output_signoff.py

The other commands are held the same way by `dev/test_saved_output.py` and
`dev/test_saved_output_audit.py`.
"""

import contextlib
import io
import os
import re
import shutil

import pytest

import test_sign_projects as trees
import test_signatures as signing
from purlin.evidence import host_os, os_word
from sign_project import Tree, _Out, ai_runs, git, name_the_models

SAVED = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures',
                     'saved-output-signoff')


def _settled(text):
    """`text` without what differs by commit, by key and by machine."""
    text = re.sub(r'\b[0-9a-f]{7}\b', '<sha7>', text)
    return re.sub(r'(ending \.\.\.)\S{4}', r'\1<key>', text)


def _runs(*runs):
    """Each run as its name, the lines it printed and its exit."""
    return '\n'.join('== %s\n%s\n\nexit %d\n' % (name, text.rstrip('\n'), code)
                     for name, (code, text) in runs)


def _walk(root, *answers):
    """The walk as a terminal shows it, each answer typed after its
    question. `(exit, text)`."""
    left, out = list(answers), _Out()

    def ask(_kind, _key, prompt):
        answer = left.pop(0)
        out.write(prompt + answer + '\n')
        return answer

    code = signing.sign_module.walk(root, None, ask=ask, out=out)
    assert left == [], 'the walk ended before it asked for %r' % left
    return code, out.text()


def _show(root):
    out = _Out()
    return signing.sign_module.show(root, None, out=out), out.text()


def _second(made):
    """Pat, who signs after Jane, on a machine that keeps no output."""
    shutil.rmtree(os.path.join(made.root, '.purlin', 'runtime'),
                  ignore_errors=True)
    signing.key(made.root, email='pat@acme.com', name='Pat', file='pat')
    return made.root


# --- the walk -------------------------------------------------------------------

def two_signers(folder):
    """A rule the audit found weak, a proof settled with its test unchanged,
    AI proofs on two models, one of them graded, and six of their seven
    outputs kept: the first signer opens the list, the second does not."""
    made = signing.ai_ready(weak=('RULE-1',), settled=('RULE-2',), keep=6)
    try:
        return _runs(
            ('the first signer', _walk(made.root, 'list', 'go on', 'y')),
            ('the second signer', _walk(_second(made), 'go on', 'y')))
    finally:
        made.close()


def nothing_to_read(folder):
    """Every rule strong and no AI proof: the walk asks one question. Signed
    once more on a detached `HEAD`, where no branch is named."""
    made = signing.ready(strong=('RULE-1', 'RULE-2'))
    try:
        first = _walk(made.root, 'y')
        git(made.root, 'checkout', '-q', '--detach')
        return _runs(('on a branch', first),
                     ('on a detached HEAD', _walk(_second(made), 'y')))
    finally:
        made.close()


def what_to_read(folder):
    """The question before the list, for each thing the list can hold alone,
    and one AI proof run once."""
    runs = []
    for name, how in (('one weak rule', {'settled': (), 'weak': ('RULE-1',)}),
                      ('one settled proof', {'settled': ('RULE-1',)}),
                      ('two settled proofs',
                       {'settled': ('RULE-1', 'RULE-2')})):
        made = signing.judged(**how)
        try:
            runs.append((name, _walk(made.root, 'list', 'go on', 'n')))
        finally:
            made.close()
    made = signing.ready(spec=signing.SPEC.replace(
        'verify 401 and the body "denied"\n',
        'verify 401 and the body "denied" @ai(claude-opus-5-5, runs=1)\n'))
    try:
        name_the_models(made, 'PROOF-2',
                        [ai_runs(made, 'PROOF-2', signing.OPUS, 1)])
        signing.commit_all(made)
        runs.append(('one AI proof run once', _show(made.root)))
    finally:
        made.close()
    return _runs(*runs)


def a_hand_check(folder):
    """The stop at a hand check: passed with a note, then shown to the next
    signer with that note."""
    made = signing.ready(spec=signing.MANUAL_SPEC,
                         test_file=signing.MANUAL_TEST_FILE, weak=('RULE-1',))
    try:
        return _runs(
            ('walked', _walk(made.root, 'go on', 'pass', 'the tube is red',
                             'y')),
            ('shown to the next signer', _show(_second(made))))
    finally:
        made.close()


# --- a project below --------------------------------------------------------------

def _system(text):
    return text.replace(os_word(host_os()), '<system>')


def a_project_below(folder):
    """A root walked with the projects below it: shown, then signed one by
    one; then shown with the code of one changed since."""
    made = Tree()
    try:
        shown = _show(made.root)
        signed = _walk(made.root, 'yes', 'y', 'yes', 'y', 'yes', 'y', 'y')
        made.change_code('beta')
        return _system(_runs(('shown', shown), ('signed', signed),
                             ('the code of beta changed', _show(made.root))))
    finally:
        made.close()


def a_project_below_refused(folder):
    """A project below whose results are of older code: what the root's walk,
    its answers file and `--project` each say, every command naming it."""
    made = Tree()
    try:
        made.change_code('alpha')
        shown = _show(made.root)
        walked = _walk(made.root, 'yes', 'y', 'yes')
        out = _Out()
        answered = signing.sign_module.walk_with_answers(
            made.root, trees._answers(made, ('alpha',)), out=out)
        return _system(_runs(('shown', shown), ('walked', walked),
                             ('with the answers', (answered, out.text())),
                             ('with --project alpha',
                              _project(made, 'alpha'))))
    finally:
        made.close()


def _project(made, name):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = trees.sign_module.main(['--show', '--project-root', made.root,
                                       '--project', name])
    return code, out.getvalue()


CASES = {'two-signers': two_signers,
         'nothing-to-read': nothing_to_read,
         'what-to-read': what_to_read,
         'a-hand-check': a_hand_check,
         'a-project-below': a_project_below,
         'a-project-below-refused': a_project_below_refused}


@pytest.mark.parametrize('case', sorted(CASES))
def test_a_sign_off_prints_what_its_saved_copy_holds(case, tmp_path):
    path = os.path.join(SAVED, case + '.txt')
    shown = _settled(CASES[case](tmp_path))
    if os.environ.get('PURLIN_SAVE_OUTPUT'):
        os.makedirs(SAVED, exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(shown)
    with open(path, encoding='utf-8') as handle:
        assert shown == handle.read()
