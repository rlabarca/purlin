"""What `purlin:test --list` and `--from-report` print, held to a saved copy.

Each case runs the command on a small project and compares every line with
`dev/fixtures/saved-output-records/<case>.txt`, in which the system's name
reads `<System>` and a commit `<sha7>`. The status a run ends on is left out.
These are plain tests, tied to no rule: `bash dev/run_tests.sh` and the
workflow `tests.yml` run them. After a deliberate change of the words, write
the copies again and read the difference before you commit it:

    PURLIN_SAVE_OUTPUT=1 python3 -m pytest dev/test_saved_output_records.py

The other commands are held the same way by `dev/test_saved_output.py`.
"""

import os
import re
import shutil
import subprocess
import sys

import pytest

import monorepo_project
import suites
import test_listing as listing
import test_report_intake as intake
from purlin import evidence as purlin_evidence

SAVED = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures',
                     'saved-output-records')
HOST = purlin_evidence.host_os()


def _settled(text, root):
    """`text` without what differs by commit or system."""
    for sha in listing.git(root, 'log', '--all', '--format=%h').split():
        text = re.sub(r'\b%s\w*' % sha[:7], '<sha7>', text)
    text = text.replace(purlin_evidence.os_word(HOST), '<System>')
    return text.replace('@env(%s)' % HOST, '@env(<system>)')


def _ran(root, name, *args):
    """One run of the script: its name, what it printed before the status it
    ends on, and its exit."""
    done = listing.run(root, *args)
    said = (done.stdout + done.stderr).split('\nPurlin status: ')[0]
    return '== %s\n%s\nexit %d\n' % (name, _settled(said, root),
                                     done.returncode)


# --- `--list` -------------------------------------------------------------------

def list_some(folder):
    """A feature whose code changed, one never run with a proof of each tag,
    and one of more than ten proofs in a file; the slow proof is left out of
    the first listing and named in the second."""
    root = listing.project(folder / 'project')
    listing.ran(root, '--all', '--commit')
    listing.write(root, 'src/login.py', 'VALUE = 2\n')
    listing.add(root, 'cart', proofs=3, tags={2: '@slow',
                                              3: '@env(%s)' % HOST})
    listing.add(root, 'big', proofs=12)
    listing.commit(root)
    return '\n'.join((_ran(root, 'list', '--list'),
                      _ran(root, 'list, all', '--list', '--all')))


def list_other_reasons(folder):
    """Spec, code and tests as the results saw them: results another command
    took, and results from a report that holds no time, which the run that
    follows takes again."""
    root = listing.project(folder / 'project')
    listing.write(root, '.gitignore', suites.ignored() + 'out/\n')
    listing.commit(root)
    listing.ran(root, '--all', '--commit')
    subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p',
                    'no:cacheprovider', 'tests/test_login.py',
                    '--junitxml=out/login.xml'], cwd=root,
                   capture_output=True, check=True)
    with open(os.path.join(root, 'out', 'login.xml'),
              encoding='utf-8') as handle:
        text = re.sub(r' timestamp="[^"]*"', '', handle.read())
    listing.write(root, 'out/login.xml', text)
    listing.ran(root, '--from-report', 'out/login.xml', '--commit')
    report = _ran(root, 'a report with no time', '--list', '--all')
    ran = [line for line in listing.ran(root, '--all', '--commit').splitlines()
           if line.startswith('Ran ')]
    listing.command(root, add=' -v')
    return '\n'.join((report, '== the run that follows\n%s\n' % '\n'.join(ran),
                      _ran(root, 'another test command', '--list', '--all')))


def list_nothing(folder):
    """Nothing out of date, as the list and as the run say it."""
    root = listing.project(folder / 'project')
    listing.ran(root, '--all', '--commit')
    return '\n'.join((_ran(root, 'list', '--list'),
                      '== the run\n%s\n' % listing.ran(root).splitlines()[0]))


def list_commands(folder):
    """The command of the last line: five features a branch changed, each
    named, and features of several projects."""
    names = ['a%d' % number for number in range(5)]
    root = listing.project(folder / 'project', names=names)
    for name in names:
        listing.write(root, 'src/%s.py' % name, 'VALUE = 2\n')
    shown = _ran(root, 'five features', '--list', '--against', 'main')
    mono = monorepo_project.Monorepo()
    try:
        for below, name in (('a', 'alpha'), ('b', 'beta')):
            mono.write('components/%s' % below, 'src/%s.py' % name,
                       'def one():\n    return 1\n')
        return shown + '\n' + _ran(mono.top, 'several projects', '--list',
                                   '--all-projects', '--against', 'main')
    finally:
        mono.close()


# --- `--from-report` --------------------------------------------------------------

def from_report_some(folder):
    """A report of two of `login`'s three tests, one failing, and a feature
    it holds no test of."""
    root, _commit = intake._recorded(folder, (('login', 3), ('signup', 2)))
    intake._pytest(root, 'out/core.xml', ['tests/test_login.py', '-k',
                                          'proof_1 or proof_2'], BREAK='2')
    return _ran(root, 'two of three', '--test', '--from-report',
                'out/core.xml')


def _jest_project(folder, report):
    """The captured jest project with a `login` spec of 4 proofs, and the
    report `out/jest.xml`: the captured one, or with `file` taken out and
    each name given its outer titles, as jest-junit writes by default."""
    root = folder / 'project'
    shutil.copytree(os.path.join(intake.FIXTURES, 'jest', 'tests'),
                    str(root / 'tests'))
    intake._write(root, 'specs/a/login.md', intake._spec('login', 4, 'src/'))
    intake._config(root, [{'name': 'jest', 'run': 'true', 'report': 'out.xml',
                           'format': 'junit', 'files': ['tests/*.test.*']}])
    intake._write(root, '.gitignore', '.purlin/runtime/\n')
    intake._checkout(root, intake.BEFORE_THE_CAPTURES)
    text = intake._bytes(os.path.join(intake.FIXTURES, 'jest',
                                      'jest.xml')).decode()
    if report == 'default':
        text = re.sub(r' file="[^"]*"', '', text)
        text = re.sub(r'classname="([^"]*)" name="([^"]*)"',
                      r'classname="\1 \2" name="\1 \2"', text)
    intake._write(root, 'out/jest.xml', text)
    return root


def from_report_no_tie(folder):
    """jest's report with its default settings, which name no test file, and
    the same tests reported with the settings Purlin gives."""
    shown = []
    for name, report in (('its default settings', 'default'),
                         ('the settings of supported_frameworks.md',
                          'purlin')):
        root = _jest_project(folder / report, report)
        shown.append(_ran(root, name, '--test', '--from-report',
                          'out/jest.xml'))
    return '\n'.join(shown)


CASES = {'list-some': list_some, 'list-other-reasons': list_other_reasons,
         'list-nothing': list_nothing, 'list-commands': list_commands,
         'from-report-some': from_report_some,
         'from-report-no-tie': from_report_no_tie}


@pytest.mark.parametrize('case', sorted(CASES))
def test_a_command_prints_what_its_saved_copy_holds(case, tmp_path):
    path = os.path.join(SAVED, case + '.txt')
    shown = CASES[case](tmp_path)
    if os.environ.get('PURLIN_SAVE_OUTPUT'):
        os.makedirs(SAVED, exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(shown)
    with open(path, encoding='utf-8') as handle:
        assert shown == handle.read()
