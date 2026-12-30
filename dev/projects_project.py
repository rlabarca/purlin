"""The projects the tests of `specs/mcp/projects.md` build, and the golden captures.

A helper module, not a test file: it carries no marker and pytest collects
nothing from it.

Each builder writes one project into the folder `root` and, where `top` is
given, makes `top` the git top folder and `root` a folder inside it. With no
`top`, `root` is its own git top folder. So the same project can be built at
the top of its checkout and inside `sub/dir/` of a bigger repository, and the
two compared.

- `lab(root, top=None)` is the sample lab of `dev/sample_lab.py`, committed,
  with its tests run once so its evidence is on disk and not committed.
- `login(root, top=None)` is the `login` project of `dev/mcp_project.py`,
  its tests marked, one proof passing and one failing in a committed
  `local` section, `RULE-1` audited strong.

`capture(root)` gives `(status text, payload)` with every value that differs
from one build to the next written as a placeholder (`normalise`). The
operating system is written as a placeholder too, so the captures, taken
on macOS, compare on Windows and Linux. The
captures taken on Purlin 0.10.3 are kept in `dev/fixtures/golden-0.10.3/`;
`python3 dev/projects_project.py --write` writes them again from the code of
this checkout, which is only ever done on purpose.
"""

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
for _path in (DEV, os.path.join(ROOT, 'scripts', 'mcp')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import sample_lab  # noqa: E402
import suites  # noqa: E402
from purlin import PURLIN_VERSION  # noqa: E402
from purlin import board as purlin_board  # noqa: E402
from purlin import evidence as purlin_evidence  # noqa: E402
from purlin import fingerprint as purlin_fingerprint  # noqa: E402
from purlin import payload as purlin_payload  # noqa: E402
from purlin import states as purlin_states  # noqa: E402

GOLDEN = os.path.join(DEV, 'fixtures', 'golden-0.10.3')
STATUS_SCRIPT = os.path.join(ROOT, 'scripts', 'run', 'purlin_status.py')
RUN_SCRIPT = os.path.join(ROOT, 'scripts', 'run', 'purlin_run.py')
# The folder name every project here is built under, so the name Purlin reads
# off the folder is the same wherever it is built.
NAME = 'dir'
IDENTITY = ('-c', 'user.name=Quinn', '-c',
            'user.email=quinn.qa@example.com', '-c',
            'commit.gpgsign=false')
# A fixed commit time, so two builds hold the same history.
DATES = {'GIT_AUTHOR_DATE': '2026-09-13T12:00:00Z',
         'GIT_COMMITTER_DATE': '2026-09-13T12:00:00Z'}


def write(root, path, text):
    full = os.path.join(root, *path.split('/'))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w', encoding='utf-8') as handle:
        handle.write(text)


def git(root, *args):
    env = dict(os.environ, **DATES)
    done = subprocess.run(('git',) + IDENTITY + args, cwd=root, env=env,
                          capture_output=True, text=True, encoding='utf-8')
    assert done.returncode == 0, done.stderr
    return done.stdout


def _repository(root, top):
    """Make `top`, or `root` where there is no `top`, a git checkout, with
    files of another folder committed beside the project in a bigger one."""
    top = top or root
    os.makedirs(root, exist_ok=True)
    if not os.path.isdir(os.path.join(top, '.git')):
        git(top, 'init', '-q', '-b', 'main')
        write(root, suites.AGENT_RULES, suites.agent_rules())
        for name, value in (('user.name', 'Quinn'),
                            ('user.email', 'quinn.qa@example.com'),
                            ('commit.gpgsign', 'false')):
            git(top, 'config', name, value)
    if os.path.realpath(top) != os.path.realpath(root):
        write(top, 'README.md', 'A bigger repository.\n')
        write(top, 'other/tool.py', 'print("another folder")\n')
    return top


def _commit_all(root, message):
    git(root, 'add', '-A', '--', '.')
    git(root, 'commit', '-q', '-m', message)


def lab(root, top=None):
    """The sample lab at `root`, its tests run once. `root`."""
    top = _repository(root, top)
    write(root, 'specs/intake/sample_intake.md', sample_lab.SPEC)
    write(root, 'src/__init__.py', '')
    write(root, 'src/intake.py', sample_lab.SOURCE)
    write(root, 'tests/test_intake.py', sample_lab.TESTS)
    write(root, '.purlin/config.json', json.dumps(
        {'version': PURLIN_VERSION, 'tests': [suites.pytest_suite()]}))
    write(root, '.gitignore', '__pycache__/\n.purlin/runtime/\n')
    _commit_all(top, 'chore: the sample lab')
    run(root, '--all', '--test')
    return root


def run(root, *args):
    """`purlin_run.py` over the project at `root`; the finished process."""
    return subprocess.run(
        [sys.executable, RUN_SCRIPT, '--project-root', root] + list(args),
        capture_output=True, text=True, encoding='utf-8', cwd=root)


LOGIN_TESTS = (
    '# purlin: login PROOF-1\n'
    'def test_proof_1():\n'
    '    pass\n\n'
    '# purlin: login PROOF-2\n'
    'def test_proof_2():\n'
    '    pass\n')


def login(root, top=None):
    """The `login` project at `root` with a committed section. `root`."""
    import mcp_project
    top = _repository(root, top)
    write(root, '.purlin/config.json', json.dumps(
        {'version': PURLIN_VERSION,
         'tests': [{'name': 'pytest', 'run': 'pytest {files}',
                    'report': None, 'format': 'junit',
                    'files': ['tests/test_*.py']}]}))
    write(root, '.gitignore', '.purlin/runtime/\n/purlin-report.html\n')
    write(root, 'specs/auth/login.md', mcp_project.SPEC)
    write(root, 'src/login.py', 'def login():\n    return 200\n')
    write(root, 'tests/test_login.py', LOGIN_TESTS)
    _commit_all(top, 'chore: project under test')
    made = _At(root)
    made.evidence([mcp_project._entry('PROOF-1', 'RULE-1'),
                   mcp_project._entry('PROOF-2', 'RULE-2', status='fail')],
                  source='local', commit_it=False)
    made.audit('RULE-1')
    _commit_all(top, 'purlin: evidence at abc1234')
    return root


def _At(root):
    """`mcp_project.Project` over a folder already written."""
    import mcp_project
    made = mcp_project.Project.__new__(mcp_project.Project)
    made.root = root
    return made


# The status script, run as the plugin of another version: its arguments are
# the folder of the package, the version, then the script's own.
AS_VERSION = ('import runpy, sys; sys.path.insert(0, sys.argv.pop(1)); '
              'import purlin; purlin.PURLIN_VERSION = sys.argv.pop(1); '
              'sys.argv.pop(0); runpy.run_path(sys.argv[0], '
              'run_name="__main__")')


def status_text(root, version=None):
    """The status of `root`, or with `version` as a plugin of that version
    prints it."""
    start = [STATUS_SCRIPT] if version is None else [
        '-c', AS_VERSION, os.path.join(ROOT, 'scripts', 'mcp'), version,
        STATUS_SCRIPT]
    done = subprocess.run([sys.executable] + start + ['--project-root', root],
                          capture_output=True, text=True, encoding='utf-8',
                          cwd=root)
    return done.stdout


def capture(root):
    """`(status text, payload)` of the project at `root`, normalised, the
    operating system it ran on written as a placeholder (`os_neutral`)."""
    names = _volatile(root)
    host = purlin_evidence.host_os()
    text = os_neutral(normalise(status_text(root), names), host)
    data = purlin_payload.build_payload(root)
    data.pop('schema_version', None)
    return text, payload_os_neutral(json.loads(normalise(
        json.dumps(data, indent=2, sort_keys=True), names)), host)


def os_neutral(text, host):
    """`text` with the operating system `host` (`windows`, `macos` or
    `linux`) written as a placeholder: its key, quoted, as `"<os>"`, and
    the word a person reads for it as `<os word>`. So a capture taken on
    one system compares with one taken on another."""
    text = text.replace('"%s"' % host, '"<os>"')
    return text.replace(purlin_evidence.os_word(host), '<os word>')


def payload_os_neutral(data, host):
    """`os_neutral` over a payload, less its `os_words`, the fixed table of
    every system's words, which is kept as it is."""
    words = data.pop('os_words', None)
    data = json.loads(os_neutral(json.dumps(data, sort_keys=True), host))
    if words is not None:
        data['os_words'] = words
    return data


def fingerprints(root, *features):
    """`{feature: its fingerprint now}`."""
    return {name: purlin_fingerprint.fingerprint(root, name)
            for name in features}


def _volatile(root):
    """`[(text, placeholder)]` for the values that change between builds,
    longest first. The commits are those the checkout descends from: the
    first characters of a commit of another branch, made since the capture,
    may be found inside a hash the capture holds."""
    pairs = []
    for folder in {root, os.path.realpath(root)}:
        pairs.append((folder, '<root>'))
        pairs.append((json.dumps(folder)[1:-1], '<root>'))
    # The commits this checkout reaches, not every branch's: a worktree shares
    # its repository's, and among enough of them the 7 characters of one stand
    # inside a hash of the data by chance.
    shas = git(root, 'rev-list', 'HEAD').split()
    for sha in shas:
        pairs.append((sha, '<sha>'))
    for sha in shas:
        pairs.append((sha[:12], '<sha>'))
    for sha in shas:
        pairs.append((sha[:7], '<sha>'))
    pairs.append((PURLIN_VERSION, '<version>'))
    pairs.append((socket.gethostname(), '<machine>'))
    return pairs


_TIME = re.compile(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)?')
_SECONDS = re.compile(r'("(?:duration|seconds|elapsed)": )[0-9.e-]+')


def normalise(text, pairs):
    """`text` with each volatile value written as its placeholder."""
    for value, placeholder in pairs:
        if value:
            text = text.replace(value, placeholder)
    text = _TIME.sub('<time>', text)
    return _SECONDS.sub(r'\g<1>0', text)


CASES = {'sample_lab': lab, 'login': login}


# The rules' own lines below the table, or the line that stands for them:
# `board.rule_line`, then two spaces or more and the word of the passed cell.
_RULES = re.compile(
    r'\n(?:\n\S+ RULE-\d+: [^\n]*?  +(?:%s)$)+|^%s\n' % (
        '|'.join(purlin_states.PASSING
                 + ('checked at sign-off', 'failed', 'no test', 'not run',
                    'out of date', 'partial')),
        re.escape(purlin_board.EACH_RULE)), re.M)


def without_rule_lines(text):
    """A status's text without its rules' own lines, which the releases the
    captures were taken from did not print. Nothing else is taken out."""
    return _RULES.sub('', text)


def golden(case):
    """`(status text, payload)` kept for `case`."""
    folder = os.path.join(GOLDEN, case)
    with open(os.path.join(folder, 'status.txt'), encoding='utf-8') as handle:
        text = handle.read()
    with open(os.path.join(folder, 'payload.json'),
              encoding='utf-8') as handle:
        return text, json.load(handle)


def built(case, top=False):
    """Build `case` in a new temporary folder, under `sub/<NAME>` of a bigger
    repository with `top`. `(project root, the folder to remove)`."""
    scratch = tempfile.mkdtemp(prefix='purlin-projects-')
    if top:
        repository = os.path.join(scratch, 'repo')
        root = os.path.join(repository, 'sub', NAME)
        CASES[case](root, repository)
    else:
        root = os.path.join(scratch, NAME)
        CASES[case](root)
    return root, scratch


def _write_golden():
    for case in sorted(CASES):
        root, scratch = built(case)
        try:
            text, data = capture(root)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        folder = os.path.join(GOLDEN, case)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, 'status.txt'), 'w',
                  encoding='utf-8', newline='\n') as handle:
            handle.write(text)
        with open(os.path.join(folder, 'payload.json'), 'w',
                  encoding='utf-8', newline='\n') as handle:
            handle.write(json.dumps(data, indent=2, sort_keys=True) + '\n')
        print('wrote %s' % folder)


if __name__ == '__main__':
    if sys.argv[1:] != ['--write']:
        print('Usage: projects_project.py --write', file=sys.stderr)
        sys.exit(2)
    _write_golden()
