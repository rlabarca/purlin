"""Proofs of `status_speed`: what may make the status fast, and that it
changes nothing a status prints, returns or fingerprints."""

import json
import os
import shutil
import subprocess
import sys
import tempfile

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
for _path in (DEV, os.path.join(ROOT, 'scripts', 'mcp')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import golden_project  # noqa: E402
import mcp_project  # noqa: E402
import projects_project  # noqa: E402
from purlin import PURLIN_VERSION  # noqa: E402

STATUS_SCRIPT = projects_project.STATUS_SCRIPT


@pytest.fixture(scope='module')
def captured():
    """`{case: (found, kept)}`: each golden case built once for the module
    and captured with this code, beside the capture kept from 0.10.4."""
    found = {}
    for case in golden_project.CASES:
        top, scratch = golden_project.built(case)
        try:
            found[case] = (golden_project.capture(top, scratch),
                           golden_project.golden(case))
        finally:
            golden_project.close(case, top, scratch)
    return found


def _payload_matches(now, then):
    if 'payload_sha256' in then:
        text = golden_project.payload_text(now['payload'])
        return golden_project._sha(text) == then['payload_sha256']
    return now['payload'] == then['payload']


# purlin: status_speed PROOF-1
@pytest.mark.parametrize('case', ['sample_lab', 'login', 'large'])
def test_the_status_text_and_payload_equal_the_0_10_4_captures(captured,
                                                               case):
    found, kept = captured[case]
    assert sorted(found) == sorted(kept)
    for key in found:
        assert found[key]['status'] == kept[key]['status'], key
        assert _payload_matches(found[key], kept[key]), key


# purlin: status_speed PROOF-2
@pytest.mark.parametrize('case', golden_project.CASES)
def test_every_fingerprint_equals_the_0_10_4_capture(captured, case):
    found, kept = captured[case]
    assert sorted(found) == sorted(kept)
    for key in found:
        assert found[key]['fingerprints'] == kept[key]['fingerprints'], key


# ---------------------------------------------------------------------------
# Git, counted
# ---------------------------------------------------------------------------

LOGGING_GIT = '''#!/bin/sh
# Each git command, its arguments on one line, and what a hash-object was
# given on its standard input after it.
log="$PURLIN_GIT_LOG"
printf 'git %s\\n' "$*" >> "$log"
case " $* " in
  *" hash-object "*"--stdin-paths"*)
    input=$(cat)
    printf '%s\\n' "$input" | sed 's/^/stdin /' >> "$log"
    printf '%s\\n' "$input" | exec "$REAL_GIT" "$@"
    ;;
esac
exec "$REAL_GIT" "$@"
'''


def _subcommand(words):
    """The git subcommand of one logged command and its arguments, the
    options before it (`-c x`, `-C dir`) left out."""
    words = list(words)
    while words and words[0].startswith('-'):
        option = words.pop(0)
        if option in ('-c', '-C') and words:
            words.pop(0)
    return words


def _logged_status(root):
    """`(text, [(subcommand words, stdin lines)])` of one status of `root`
    under a git that logs each command."""
    folder = tempfile.mkdtemp(prefix='purlin-git-')
    try:
        fake = os.path.join(folder, 'git')
        with open(fake, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(LOGGING_GIT)
        os.chmod(fake, 0o755)
        log = os.path.join(folder, 'log')
        env = dict(os.environ, PATH=folder + os.pathsep + os.environ['PATH'],
                   PURLIN_GIT_LOG=log, REAL_GIT=shutil.which('git'))
        done = subprocess.run([sys.executable, STATUS_SCRIPT,
                               '--project-root', root],
                              capture_output=True, text=True,
                              encoding='utf-8', cwd=root, env=env)
        calls = []
        with open(log, encoding='utf-8') as handle:
            for line in handle.read().splitlines():
                if line.startswith('git '):
                    calls.append((_subcommand(line[4:].split()), []))
                elif line.startswith('stdin ') and calls:
                    calls[-1][1].append(line[len('stdin '):])
        return done.stdout, calls
    finally:
        shutil.rmtree(folder, ignore_errors=True)


@pytest.fixture
def lab():
    scratch = tempfile.mkdtemp(prefix='purlin-speed-')
    try:
        root = projects_project.lab(os.path.join(scratch,
                                                 projects_project.NAME))
        subprocess.run(['git', 'add', '-A'], cwd=root, check=True)
        subprocess.run(['git', '-c', 'user.email=dana.dev@example.com',
                        '-c', 'user.name=Dana', 'commit', '-q', '-m',
                        'purlin: evidence'], cwd=root, check=True)
        yield root
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


# purlin: status_speed PROOF-4
@pytest.mark.skipif(os.name == 'nt', reason='the logging git is a sh script')
def test_one_index_read_and_one_hash_for_the_one_edited_file(lab):
    path = os.path.join(lab, 'src', 'intake.py')
    with open(path, encoding='utf-8') as handle:
        source = handle.read()
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(source + '\n# edited\n')
    text, calls = _logged_status(lab)
    assert text.startswith('Purlin status: '), text
    index_reads = [words for words, _ in calls
                   if words[:1] == ['ls-files'] and '-s' in words]
    assert len(index_reads) == 1, index_reads
    hashed = [stdin for words, stdin in calls if words[:1] == ['hash-object']]
    assert hashed, calls
    assert all(lines == ['src/intake.py'] for lines in hashed), hashed


# purlin: status_speed PROOF-13
def test_the_tool_returns_the_scripts_text(lab):
    script = projects_project.status_text(lab)
    responses, _stderr = mcp_project._rpc(lab, {
        'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
        'params': {'name': 'sync_status',
                   'arguments': {'project_root': lab}}})
    tool = responses[0]['result']['content'][0]['text']
    assert tool.rstrip('\n') == script.rstrip('\n')
    assert tool.startswith('Purlin status: ')


# ---------------------------------------------------------------------------
# Purlin's own repository, beside 0.10.4's own code
# ---------------------------------------------------------------------------

SIGNED = 'signed/0.10.4'


def _git(cwd, *args):
    return subprocess.run(['git'] + list(args), cwd=cwd, check=True,
                          capture_output=True, text=True).stdout


def _version_of(code):
    with open(os.path.join(code, 'VERSION'), encoding='utf-8') as handle:
        return handle.read().strip()


def _stamp(checkout, version):
    """Stamp the root and the dashboard of `checkout` at `version`, and
    drop what an earlier status kept, so each code builds every payload."""
    for folder in (checkout, os.path.join(checkout, 'scripts', 'report')):
        path = os.path.join(folder, '.purlin', 'config.json')
        with open(path, encoding='utf-8') as handle:
            config = json.load(handle)
        config['version'] = version
        with open(path, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(json.dumps(config, indent=2) + '\n')
        shutil.rmtree(os.path.join(folder, '.purlin', 'runtime'),
                      ignore_errors=True)


PAYLOAD = '''
import json, sys
sys.path.insert(0, sys.argv[1])
from purlin import payload
data = payload.build_payload(sys.argv[2])
data.pop('schema_version', None)
data.pop('generated_at', None)
print(json.dumps(data, indent=2, sort_keys=True))
'''


def _taken(code, checkout, names):
    """`{project: (text, payload)}` for the root and the dashboard of
    `checkout`, taken with the code at `code`, stamped at its version,
    that version and `code` written as placeholders."""
    version = _version_of(code)
    _stamp(checkout, version)
    pairs = names + [(code, '<code>'), (version, '<version>')]
    found = {}
    for key, folder in (('root', checkout),
                        ('dashboard', os.path.join(checkout, 'scripts',
                                                   'report'))):
        text = subprocess.run(
            [sys.executable, os.path.join(code, 'scripts', 'run',
                                          'purlin_status.py'),
             '--project-root', folder], capture_output=True, text=True,
            encoding='utf-8', cwd=folder).stdout
        data = subprocess.run(
            [sys.executable, '-c', PAYLOAD, os.path.join(code, 'scripts',
                                                         'mcp'), folder],
            capture_output=True, text=True, encoding='utf-8',
            cwd=folder).stdout
        found[key] = (projects_project.normalise(text, pairs),
                      projects_project.normalise(data, pairs))
    return found


# purlin: status_speed PROOF-14
def test_purlins_own_status_reads_as_0_10_4s_code_reads_it():
    scratch = tempfile.mkdtemp(prefix='purlin-beside-')
    old = os.path.join(scratch, 'old')
    checkout = os.path.join(scratch, 'checkout')
    try:
        _git(ROOT, 'worktree', 'add', '-q', '--detach', old, SIGNED)
        _git(ROOT, 'worktree', 'add', '-q', '--detach', checkout,
             golden_project.PURLIN_REF)
        names = golden_project._volatile(checkout, scratch)
        then = _taken(old, checkout, names)
        now = _taken(ROOT, checkout, names)
        assert then['root'][0].startswith('Purlin status: ')
        assert 'Projects:' in then['root'][0]
        assert now == then
    finally:
        for folder in (old, checkout):
            subprocess.run(['git', 'worktree', 'remove', '--force', folder],
                           cwd=ROOT, capture_output=True)
        shutil.rmtree(scratch, ignore_errors=True)
