"""What a test run prints, held to a saved copy.

Each case runs the tests of a small project and compares all the run prints
with `dev/fixtures/saved-output-run/<case>.txt`, in which the system's name
reads `<System>`, another system's `<Other system>`, a commit `<sha7>`, a time
`<time>`, the Python a suite starts `<python>`, the lines a test tool printed
`<what the tests printed>` and the project's folder `<folder>`. These are
plain tests, tied to no rule: `bash dev/run_tests.sh` and the workflow
`tests.yml` run them. After a deliberate change of the words, write the copies
again and read the difference before you commit it:

    PURLIN_SAVE_OUTPUT=1 python3 -m pytest dev/test_saved_output_run.py

The other commands are held the same way by `dev/test_saved_output.py` and
`dev/test_saved_output_audit.py`.
"""

import os
import re
import shutil

import pytest

import suites
import test_monorepo_runs as projects
import test_run_script as runs
from monorepo_project import Monorepo
from purlin import PURLIN_VERSION
from purlin import evidence as purlin_evidence
from run_project import _ai_plan, _project, _pytest_project, _run, _spec

SAVED = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures',
                     'saved-output-run')
STATUS_TABLE = 'Purlin status:'


def _settled(text, root):
    """`text` without what differs by machine, by day or by release."""
    for spelled in {str(root), os.path.realpath(str(root))}:
        text = text.replace(spelled, '<folder>')
    text = text.replace(suites.PYTHON, '<python>')
    for system, word in ((runs.HERE_OS, '<System>'),
                         (runs.OTHER_OS, '<Other system>')):
        text = text.replace(purlin_evidence.os_word(system), word)
    text = text.replace(PURLIN_VERSION, '<version>')
    text = re.sub(r'(--- pytest output .* ---\n)(?:.*\n)*?(--- end of pytest)',
                  r'\1<what the tests printed>\n\2', text)
    text = re.sub(r'\d{4}-\d\d-\d\d(T\d\d:\d\d:\d\dZ)?', '<time>', text)
    return re.sub(r'\b(?=[0-9a-f]*\d)[0-9a-f]{7}\b|(?<=since )[0-9a-f]{7}\b'
                  r'|(?<=at )[0-9a-f]{7}\b', '<sha7>', text)


def _before_the_status(output):
    """A run's own lines, above the status it ends on."""
    return output[:output.index(STATUS_TABLE)]


def _shown(*ran):
    """Each run as its name, what it printed and its exit."""
    return '\n'.join('== %s\n%s\n\nexit %d\n' % (name, output.strip('\n'), code)
                     for name, (code, output) in ran)


def _own(ran):
    """A run with the status it ends on left out."""
    code, output = ran
    return code, _before_the_status(output)


def _commit(root, message):
    runs._git(root, 'add', '-A')
    runs._git(root, 'commit', '-q', '-m', message)


# --- rules to fix and to write a test for -------------------------------------

def _tests(**checks):
    """A test file: each test named, its proof and what it asserts."""
    return '\n'.join('# purlin: feat PROOF-%s\ndef %s():\n    assert %s\n'
                     % (proof, name, check)
                     for name, (proof, check) in checks.items())


def rules_not_met(folder):
    """A rule one test fails, one two tests fail, one whose second proof has
    no test and one with no proof, with the status; then three rules of one
    kind in one spec, which take one line."""
    (folder / 'each').mkdir()
    root = _pytest_project(folder / 'each', body=_tests(
        test_one=(1, '1 == 2'), test_two=(2, '1 == 2'),
        test_two_again=(2, '1 == 3'), test_three=(3, 'True')))
    _spec(root, 'feat', rules=4, proofs=(
        ('PROOF-1', 'RULE-1', ''), ('PROOF-2', 'RULE-2', ''),
        ('PROOF-3', 'RULE-3', ''), ('PROOF-4', 'RULE-3', '')))
    (root / '.gitignore').write_text(suites.ignored(), encoding='utf-8')
    runs._git_repo(root)
    each = _run(root, '--all', '--test')
    (folder / 'folded').mkdir()
    root = _pytest_project(folder / 'folded', body=_tests(**{
        'test_%d' % n: (n, '1 == 2') for n in (1, 2, 3)}))
    _spec(root, 'feat', rules=3, proofs=tuple(
        ('PROOF-%d' % n, 'RULE-%d' % n, '') for n in (1, 2, 3)))
    return _shown(('one line for each rule', each),
                  ('three of a kind', _own(_run(root, '--all', '--test'))))


# --- a test comment to correct ------------------------------------------------

def comments_to_correct(folder):
    """A test the report names otherwise, a proof reworded after its test, and
    a marker Purlin 0.9.5 wrote, which the status names and the run does not."""
    root = _project(folder, tests=[{
        'name': 'vitest', 'run': 'cp canned.xml {report}',
        'report': '.purlin/runtime/reports/vitest.xml',
        'format': 'junit', 'files': ['tests/*.test.ts']}])
    _spec(root, 'feat')
    (root / 'tests').mkdir()
    (root / 'tests' / 'feat.test.ts').write_text(
        "// purlin: feat PROOF-1\nit('adds two numbers', () => {});\n",
        encoding='utf-8')
    (root / 'canned.xml').write_text(
        '<testsuites><testsuite name="x"><testcase '
        'classname="tests/feat.test.ts" name="adds  two numbers"/>'
        '</testsuite></testsuites>', encoding='utf-8')
    renamed = _run(root, '--all', '--test')
    (folder / 'reworded').mkdir()
    root = _pytest_project(folder / 'reworded', body=(
        '# purlin: feat PROOF-1\ndef test_ok():\n    assert True\n\n\n'
        'import pytest\n\n\n'
        '@pytest.mark.proof("feat", "PROOF-1b", "RULE-1")\n'
        'def test_more():\n    assert True\n'))
    _spec(root, 'feat')
    (root / '.gitignore').write_text(suites.ignored(), encoding='utf-8')
    runs._git_repo(root)
    spec = root / 'specs' / 'a' / 'feat.md'
    spec.write_text(spec.read_text(encoding='utf-8').replace(
        'observe thing', 'observe the thing'), encoding='utf-8')
    _commit(root, 'reword feat PROOF-1')
    return _shown(('the report names the test otherwise', _own(renamed)),
                  ('a proof reworded, and an old marker',
                   _run(root, '--all', '--test')))


# --- what a run chose ---------------------------------------------------------

def features_chosen(folder):
    """With no feature named: one that changed beside one that did not, one
    never run, a file git does not track, and nothing left to run."""
    root, _sha = runs._touched_project(folder)
    (root / 'src' / 'login.py').write_text('VALUE = 2\n', encoding='utf-8')
    changed = _own(_run(root, '--test'))
    (root / 'src' / 'invoice.py').write_text('VALUE = 1\n', encoding='utf-8')
    (root / 'tests' / 'test_invoice.py').write_text(
        '# purlin: invoice PROOF-1\ndef test_invoice():\n    assert True\n',
        encoding='utf-8')
    _spec(root, 'invoice', scope='src/invoice.py')
    _commit(root, 'invoice')
    never = _own(_run(root, '--test'))
    nothing = _own(_run(root, '--test'))
    (root / 'tests' / 'helper.py').write_text('KEY = 1\n', encoding='utf-8')
    return _shown(('one changed', changed), ('one never run', never),
                  ('nothing to run', nothing),
                  ('a file not tracked', _own(_run(root, '--test'))))


def wider_than_the_change(folder):
    """A bare run of twelve features where the change touches one, and what
    `--list` says of it."""
    root, _sha = runs._touched_project(
        folder, ['f%02d' % number for number in range(1, 13)])
    shutil.rmtree(str(root / '.purlin' / 'evidence' / 'local'))
    runs._git(root, 'commit', '-qam', 'chore: a machine with no evidence')
    (root / 'src' / 'f03.py').write_text('VALUE = 2\n', encoding='utf-8')
    return _shown(('listed', _run(root, '--list')),
                  ('run', _own(_run(root, '--test'))))


# --- results reused, and what is left uncommitted -----------------------------

def results_reused(folder):
    """`--all --commit` over one feature that changed and one that did not,
    then over none that did, where another system's results are reused too."""
    root, _sha = runs._touched_project(folder)
    (root / 'src' / 'login.py').write_text('VALUE = 2\n', encoding='utf-8')
    _commit(root, 'login returns 2')
    some = _own(_run(root, '--all', '--test', '--commit'))
    runs._other_system_section(root)
    runs._readme_commit(root)
    return _shown(('one changed', some),
                  ('none changed',
                   _own(_run(root, '--all', '--test', '--commit'))))


def still_not_committed(folder):
    """What `--commit` leaves: one file, then twelve."""
    root, _sha = runs._touched_project(folder, names=('login',))
    names = ['notes/n%02d.txt' % number for number in range(1, 13)]
    (root / 'notes').mkdir()
    for name in names:
        (root / name).write_text('one\n', encoding='utf-8')
    _commit(root, 'docs: the notes')
    shown = []
    for title, left in (('one file', names[:1]), ('twelve files', names)):
        for name in left:
            (root / name).write_text('two\n', encoding='utf-8')
        shown.append((title, _own(_run(root, '--all', '--test', '--commit'))))
    return _shown(*shown)


# --- the test files of a run --------------------------------------------------

def files_with_no_marker(folder):
    """Twelve test files with no marker, whose tests would fail, under `--all`
    and with a feature named; one; and a suite whose command names a folder,
    which runs them."""
    root = _pytest_project(folder)
    _spec(root, 'feat')
    plain = [root / 'tests' / ('test_plain_%02d.py' % number)
             for number in range(1, 13)]
    for path in plain:
        path.write_text('def test_plain():\n    assert False\n',
                        encoding='utf-8')
    twelve = _own(_run(root, '--all', '--test'))
    named = _own(_run(root, '--feature', 'feat', '--test'))
    for path in plain[1:]:
        path.unlink()
    one = _own(_run(root, '--all', '--test'))
    plain[0].write_text('def test_plain():\n    pass\n', encoding='utf-8')
    whole = suites.pytest_suite()
    whole['run'] = whole['run'].replace('{files}', 'tests')
    runs._config(root, tests=[whole])
    return _shown(('twelve', twelve), ('a feature named', named),
                  ('one', one), ('a suite started whole',
                                 _own(_run(root, '--all', '--test'))))


def one_command_per_file(folder):
    """A suite that runs its command once for each file, of two and of one."""
    root = _project(folder, tests=[suites.shell_suite()])
    _spec(root, 'feat')
    for name in ('a', 'b'):
        runs._script(root / ('%s.test.sh' % name),
                     '# purlin: feat PROOF-1\ntrue\n')
    two = _own(_run(root, '--all', '--test'))
    (root / 'b.test.sh').unlink()
    return _shown(('two files', two),
                  ('one file', _own(_run(root, '--all', '--test'))))


# --- an AI proof --------------------------------------------------------------

def ai_proof_kept(folder):
    """An AI proof that failed one run of three, and the next run over the
    same work, which keeps the failure and starts nothing."""
    root = runs._ai_checkout(folder, '@ai(model-a)', fail=['model-a 2'])
    failed = _own(_run(root, '--all', '--test'))
    _ai_plan(root)
    return _shown(('failed', failed),
                  ('kept', _own(_run(root, '--all', '--test'))))


# --- several projects ---------------------------------------------------------

def _ran(done):
    return done.returncode, done.stdout + done.stderr


def several_projects(folder):
    """Every project, with `b` not met and no test command set in `a`; then
    `b` alone, by its name and by a feature it has; and the log `a` keeps of
    the output the first run left out."""
    made = Monorepo(str(folder / 'repo'))
    try:
        made.write('components/b', 'src/beta.py', projects.FAILING)
        made.commit('feat: beta answers 3')
        projects._set_tests(made, 'components/a', [])
        made.commit('chore: a sets no test command')
        every = made.run('', '--all', '--test', '--commit', '--all-projects')
        named = made.run('', '--test', '--all', '--project', 'components/b')
        feature = made.run('', '--test', '--feature', 'beta')
        with open(made.path('components/a', '.purlin/runtime/run.log'),
                  encoding='utf-8') as handle:
            log = handle.read()
    finally:
        made.close()
    return _shown(('every project', _ran(every)),
                  ('one project', _ran(named)),
                  ('a feature of one below', _ran(feature)),
                  ('the log of a project met', (0, log)))


CASES = {'rules-not-met': rules_not_met,
         'comments-to-correct': comments_to_correct,
         'features-chosen': features_chosen,
         'wider-than-the-change': wider_than_the_change,
         'results-reused': results_reused,
         'still-not-committed': still_not_committed,
         'files-with-no-marker': files_with_no_marker,
         'one-command-per-file': one_command_per_file,
         'ai-proof-kept': ai_proof_kept,
         'several-projects': several_projects}


@pytest.mark.parametrize('case', sorted(CASES))
def test_a_run_prints_what_its_saved_copy_holds(case, tmp_path):
    path = os.path.join(SAVED, case + '.txt')
    shown = _settled(CASES[case](tmp_path), tmp_path)
    if os.environ.get('PURLIN_SAVE_OUTPUT'):
        os.makedirs(SAVED, exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(shown)
    with open(path, encoding='utf-8') as handle:
        assert shown == handle.read()
