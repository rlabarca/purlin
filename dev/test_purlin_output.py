"""How Purlin's programs run: on Python 3.9, and with their output cut short.

One test per proof of `specs/instructions/purlin_output.md`. Setup, a test run
and the status run on Python 3.9: every file under `scripts/` parses as 3.9,
and a test run and the status are run under a Python 3.9 in a scratch project,
skipped where the machine has none.
"""

import ast
import json
import os
import shutil
import subprocess
import sys
import tokenize

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import suites  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


def tracked_files(root, folders):
    """Every file git tracks under `folders`, as paths relative to `root`."""
    listed = subprocess.run(['git', 'ls-files', '-z', '--', *folders],
                            cwd=root, capture_output=True)
    if listed.returncode == 0:
        return [rel for rel in listed.stdout.decode('utf-8').split('\0')
                if rel]
    # A copy of the project with no git in it: every file under the folders.
    found = []
    for folder in folders:
        for where, names, files in os.walk(os.path.join(root, folder)):
            names[:] = [name for name in names if name != '__pycache__']
            found += [os.path.relpath(os.path.join(where, name),
                                      root).replace(os.sep, '/')
                      for name in files]
    return sorted(found)


# --- Python 3.9 ------------------------------------------------------------

SCAFFOLD = os.path.join(ROOT, 'scripts', 'init', 'scaffold.py')
RUN_SCRIPT = os.path.join(ROOT, 'scripts', 'run', 'purlin_run.py')
SERVER = os.path.join(ROOT, 'scripts', 'mcp', 'purlin', 'server.py')


def python_files_that_do_not_parse_as_39(root, rels):
    """`<path>: <error>` for each Python file of `rels` that Python 3.9's
    grammar does not accept."""
    found = []
    for rel in rels:
        if not rel.endswith('.py'):
            continue
        with open(os.path.join(root, rel), encoding='utf-8') as handle:
            source = handle.read()
        try:
            ast.parse(source, filename=rel, feature_version=(3, 9))
        except SyntaxError as error:
            found.append('%s: %s' % (rel, error.msg))
    return found


def f_strings_later_than_39(root, rels):
    """`<path>:<line>` for each f-string of the Python files `rels` that
    holds, inside a replacement field, a string in the f-string's own quote:
    Python 3.12 reads it and 3.9 rejects it, and `ast.parse` cannot tell.
    Read with this Python's own tokenizer; `[]` where it is older than 3.12
    and gives an f-string as one token."""
    opening = getattr(tokenize, 'FSTRING_START', None)
    if opening is None:
        return []
    found = []
    for rel in rels:
        if not rel.endswith('.py'):
            continue
        outer = []
        with open(os.path.join(root, rel), 'rb') as handle:
            for token in tokenize.tokenize(handle.readline):
                if token.type not in (opening, tokenize.STRING,
                                      tokenize.FSTRING_END):
                    continue
                if token.type == tokenize.FSTRING_END:
                    outer.pop()
                    continue
                quote = token.string.lstrip('rRbBfFuU')
                quote = quote[:3] if quote[:3] in ('"""', "'''") else quote[:1]
                if any(quote == held or (len(held) == 1 and quote[0] == held)
                       for held in outer):
                    found.append('%s:%d' % (rel, token.start[0]))
                if token.type == opening:
                    outer.append(quote)
    return found


def python_39():
    """The command that starts a Python 3.9 on this machine, or None."""
    candidates = [['python3.9'], ['/usr/bin/python3'], ['python3']]
    if os.name == 'nt':
        candidates.insert(0, ['py', '-3.9'])
    for command in candidates:
        if not os.path.isabs(command[0]) and not shutil.which(command[0]):
            continue
        if os.path.isabs(command[0]) and not os.path.isfile(command[0]):
            continue
        try:
            asked = subprocess.run(
                command + ['-c', 'import sys; print(sys.version_info[:2])'],
                capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            continue
        if asked.returncode == 0 and asked.stdout.strip() == '(3, 9)':
            return command
    return None


def needs_python_39():
    command = python_39()
    if command is None:
        pytest.skip('no Python 3.9 on this machine')
    return command


def clean_environment():
    """This process's environment, less what would point a Purlin program
    at another project or plugin, with git told to sign nothing."""
    env = dict(os.environ)
    for name in ('CLAUDE_PLUGIN_ROOT', 'PURLIN_PROJECT_ROOT'):
        env.pop(name, None)
    env.update({'GIT_CONFIG_COUNT': '1',
                'GIT_CONFIG_KEY_0': 'commit.gpgsign',
                'GIT_CONFIG_VALUE_0': 'false'})
    return env


def git(root, *args):
    return subprocess.run(['git', *args], cwd=str(root), capture_output=True,
                          text=True, check=True, env=clean_environment())


def new_repository(tmp_path):
    """A git repository holding one module and its one marked test."""
    root = tmp_path / 'scratch-project'
    (root / 'src').mkdir(parents=True)
    (root / 'tests').mkdir()
    git(root, '-c', 'init.defaultBranch=main', 'init', '-q', '.')
    git(root, 'config', 'user.name', 'Purlin Test')
    git(root, 'config', 'user.email', 'test@example.com')
    (root / 'src' / 'app.py').write_text(
        'def add(a, b):\n    return a + b\n', encoding='utf-8')
    (root / 'tests' / 'test_app.py').write_text(
        'import os\nimport sys\n\n'
        'sys.path.insert(0, os.path.join(os.path.dirname(__file__), '
        "'..', 'src'))\n"
        'from app import add  # noqa: E402\n\n\n'
        '# purlin: app PROOF-1\n'
        'def test_one_and_two_make_three():\n'
        '    assert add(1, 2) == 3\n', encoding='utf-8')
    return root


def run(command, root, stdin=None):
    """`command` from `root`, its input `stdin` or nothing."""
    return subprocess.run(
        command, cwd=str(root), input=stdin if stdin is not None else '',
        capture_output=True, text=True, encoding='utf-8',
        env=clean_environment(), timeout=600)


def set_up(python, root):
    return run(python + [SCAFFOLD, '--project-root', str(root), '--yes'],
               root)


def give_it_a_spec(root):
    """The spec of the one feature and the project's own test command, the
    pytest this session runs, all committed."""
    (root / 'specs' / 'app').mkdir(parents=True, exist_ok=True)
    (root / 'specs' / 'app' / 'app.md').write_text(
        '# Feature: app\n\n> Scope: src/app.py\n\n## Rules\n\n'
        '- RULE-1: Adding one and two gives three\n\n## Proof\n\n'
        '- PROOF-1 (RULE-1): One plus two reads 3\n', encoding='utf-8')
    config_path = root / '.purlin' / 'config.json'
    config = json.loads(config_path.read_text(encoding='utf-8'))
    config['tests'] = [suites.pytest_suite()]
    config_path.write_text(json.dumps(config, indent=2) + '\n',
                           encoding='utf-8')
    git(root, 'add', '-A')
    git(root, 'commit', '-q', '-m', 'the feature and its spec')


def a_test_run(python, root, *flags):
    return run(python + [RUN_SCRIPT, '--project-root', str(root), '--test',
                         '--all', *flags], root)


def status(python, root):
    """The status, asked of Purlin's server as the agent asks it, then the
    server's input closed."""
    requests = [
        {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}},
        {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
         'params': {'name': 'sync_status',
                    'arguments': {'project_root': str(root)}}}]
    return run(python + [SERVER], root,
               stdin=''.join(json.dumps(r) + '\n' for r in requests))


def status_text(done):
    """The text of the server's answer to the status call."""
    answers = [json.loads(line) for line in done.stdout.splitlines() if line]
    answer = next(a for a in answers if a.get('id') == 2)
    return answer['result']['content'][0]['text']


# Python 3.9 was released without these; `match` alone is enough to show
# the check reads the grammar and not just the words.
LATER_THAN_39 = ('match command:\n    case "go":\n        pass\n')


class TestPython39:

    # purlin: purlin_output PROOF-2
    def test_every_python_file_under_scripts_parses_as_39(self, tmp_path):
        rels = tracked_files(ROOT, ('scripts',))
        assert sum(rel.endswith('.py') for rel in rels) > 20, rels
        assert python_files_that_do_not_parse_as_39(ROOT, rels) == [], (
            'a script does not parse as Python 3.9')
        # A file holding a `match` statement is named.
        (tmp_path / 'later.py').write_text(
            'command = "go"\n' + LATER_THAN_39, encoding='utf-8')
        found = python_files_that_do_not_parse_as_39(str(tmp_path),
                                                     ['later.py'])
        assert len(found) == 1 and found[0].startswith('later.py: '), found
        # An f-string that reuses its own quote inside a field, which 3.12
        # reads and 3.9 does not, is found too, and no script holds one.
        assert f_strings_later_than_39(ROOT, rels) == []
        (tmp_path / 'quoted.py').write_text(
            'row = {"error": "x"}\nline = f"{row["error"]}"\n',
            encoding='utf-8')
        if hasattr(tokenize, 'FSTRING_START'):
            assert f_strings_later_than_39(str(tmp_path), ['quoted.py']) == [
                'quoted.py:2']
        # Where the machine has a Python 3.9, its own compiler reads each
        # file: it refuses what a later Python's parser lets through under
        # a 3.9 setting, such as an assignment expression written without
        # parentheses as an index.
        python = python_39()
        if python is not None:
            (tmp_path / 'index.py').write_text(
                'row = [1]\nfirst = row[at := 0]\n', encoding='utf-8')
            reader = (
                'import sys\n'
                'for path in sys.argv[1:]:\n'
                '    with open(path, encoding="utf-8") as handle:\n'
                '        source = handle.read()\n'
                '    try:\n'
                '        compile(source, path, "exec")\n'
                '    except SyntaxError:\n'
                '        print(path)\n')
            scripts = [rel for rel in rels if rel.endswith('.py')]
            refused = subprocess.run(
                python + ['-c', reader, *scripts,
                          str(tmp_path / 'index.py')],
                cwd=ROOT, capture_output=True, text=True, timeout=300)
            assert refused.returncode == 0, refused.stderr
            assert refused.stdout.splitlines() == [
                str(tmp_path / 'index.py')], refused.stdout

    # purlin: purlin_output PROOF-4
    def test_a_test_run_runs_on_39(self, tmp_path):
        python = needs_python_39()
        root = new_repository(tmp_path)
        assert set_up(python, root).returncode == 0
        give_it_a_spec(root)
        done = a_test_run(python, root)
        assert done.returncode == 0, done.stdout + done.stderr
        assert 'Markers: 1 tied to a test, 0 not tied.' in done.stdout, \
            done.stdout

    # purlin: purlin_output PROOF-8
    @pytest.mark.skipif(os.name == 'nt', reason='no head here')
    def test_a_run_outlives_the_reader_of_its_output(self, tmp_path):
        root = new_repository(tmp_path)
        assert set_up([sys.executable], root).returncode == 0
        give_it_a_spec(root)
        done = subprocess.run(
            ['sh', '-c', '{ "$0" "$1" --test --all --project-root "$2"; '
             'echo "exit $?" >&2; } | head -1', sys.executable,
             os.path.join(ROOT, 'scripts', 'run', 'purlin_run.py'), str(root)],
            capture_output=True, encoding='utf-8')
        assert done.stderr == 'exit 0\n', done.stderr
        with open(os.path.join(str(root), '.purlin', 'evidence', 'local',
                               'app.json'), encoding='utf-8') as handle:
            section, = json.load(handle)['platforms'].values()
        assert section['rules']['RULE-1'], section

    # purlin: purlin_output PROOF-5
    def test_the_status_runs_on_39(self, tmp_path):
        python = needs_python_39()
        root = new_repository(tmp_path)
        assert set_up(python, root).returncode == 0
        give_it_a_spec(root)
        done = status(python, root)
        assert done.returncode == 0, done.stdout + done.stderr
        text = status_text(done)
        # The whole row: one rule, one proof, and no rule passing yet.
        assert 'app   1      1       0 of 1' in text.splitlines(), text

