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
    payload = golden_project.comparable(now['payload'])
    if 'payload_sha256' in then:
        text = golden_project.payload_text(payload)
        return golden_project._sha(text) == then['payload_sha256']
    return payload == then['payload']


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
    # The capture reads each fingerprint as a section with no `version` is
    # compared with it (`golden_project._fingerprints`).
    found, kept = captured[case]
    assert sorted(found) == sorted(kept)
    for key in found:
        assert found[key]['fingerprints'] == kept[key]['fingerprints'], key
        for name, then in kept[key]['fingerprints'].items():
            assert 'version' not in then, (key, name)


# purlin: status_speed PROOF-3
@pytest.mark.skipif(os.name != 'nt', reason='CRLF checkouts are a Windows case')
@pytest.mark.parametrize('case', ['sample_lab', 'login'])
def test_a_crlf_checkout_on_windows_takes_the_fingerprints_of_linux(case):
    # The captures were taken from LF checkouts. Checked out again with
    # core.autocrlf=true, every file carries CRLF, and each fingerprint is
    # still the one the capture holds.
    top, scratch = golden_project.built(case)
    try:
        subprocess.run(['git', 'config', 'core.autocrlf', 'true'], cwd=top,
                       check=True)
        subprocess.run(['git', 'rm', '-q', '-r', '--cached', '.'], cwd=top,
                       check=True)
        subprocess.run(['git', 'reset', '-q', '--hard'], cwd=top, check=True)
        crlf = [name for base, dirs, names in os.walk(top)
                if '.git' not in base.split(os.sep) for name in names
                if b'\r\n' in open(os.path.join(base, name), 'rb').read()]
        assert crlf, 'the checkout holds no CRLF file'
        found = golden_project.capture(top, scratch)
    finally:
        golden_project.close(case, top, scratch)
    kept = golden_project.golden(case)
    assert sorted(found) == sorted(kept)
    for key in found:
        assert found[key]['fingerprints'] == kept[key]['fingerprints'], key


# purlin: evidence PROOF-114
def test_the_0_10_4_evidence_of_purlin_reads_as_0_10_4_read_it(captured):
    # Purlin's tree at the commit 0.10.4 was signed at holds the evidence
    # 0.10.4 wrote, no section of it with a `version`; read by this code,
    # the status and the dashboard data are the ones 0.10.4 gave, but for
    # the carried_at time of each kept result.
    found, kept = captured['purlin']
    assert sorted(found) == sorted(kept)
    for key in found:
        assert found[key]['status'] == kept[key]['status'], key
        assert _payload_matches(found[key], kept[key]), key
    assert '516 pass their tests' in kept['root']['status']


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


def without_age(value):
    # `carried_at`, when a carried result was taken, came after 0.10.4.
    if isinstance(value, dict):
        return {key: without_age(item) for key, item in value.items()
                if key != 'carried_at'}
    if isinstance(value, list):
        return [without_age(item) for item in value]
    return value


print(json.dumps(without_age(data), indent=2, sort_keys=True))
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
        # `_taken` leaves out the version and the payload's `carried_at`,
        # which this code adds.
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


# ---------------------------------------------------------------------------
# The cache
# ---------------------------------------------------------------------------

def _status(root, cached=True):
    env = dict(os.environ)
    env.pop('PURLIN_NO_CACHE', None)
    if not cached:
        env['PURLIN_NO_CACHE'] = '1'
    return subprocess.run([sys.executable, STATUS_SCRIPT, '--project-root',
                           root], capture_output=True, text=True,
                          encoding='utf-8', cwd=root, env=env).stdout


def _commit(root, message, *more):
    subprocess.run(['git', 'add', '-A'], cwd=root, check=True)
    subprocess.run(['git', '-c', 'user.email=dana.dev@example.com', '-c',
                    'user.name=Dana', 'commit', '-q', '--allow-empty', '-m',
                    message] + list(more), cwd=root, check=True)


def _write(root, rel, text):
    path = os.path.join(root, *rel.split('/'))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)


def _replace(root, rel, old, new):
    path = os.path.join(root, *rel.split('/'))
    with open(path, encoding='utf-8') as handle:
        text = handle.read()
    assert old in text, (rel, old)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text.replace(old, new, 1))


def _append(root, rel, text):
    with open(os.path.join(root, *rel.split('/')), 'a', encoding='utf-8',
              newline='\n') as handle:
        handle.write(text)


CACHE = os.path.join('.purlin', 'runtime', 'cache')


def _blamed(calls):
    """The paths each logged `git blame` named."""
    return [words[-1] for words, _ in calls if words[:1] == ['blame']]


def _steps(root):
    """40 changes to the sample lab, one at a time: commits, edits of a test
    and of the spec, a checkout of another branch, a rebase, an amend with
    the same content, a `.gitattributes` asking for CRLF, a test file
    deleted."""
    spec = 'specs/intake/sample_intake.md'
    test = 'tests/test_intake.py'
    branch = subprocess.run(['git', 'rev-parse', '--abbrev-ref', 'HEAD'],
                            cwd=root, capture_output=True,
                            text=True).stdout.strip()

    def git(*args):
        subprocess.run(['git', '-c', 'user.email=dana.dev@example.com', '-c',
                        'user.name=Dana'] + list(args), cwd=root, check=True,
                       capture_output=True)

    one = [
        lambda: _append(root, test, '\n# a note\n'),
        lambda: _commit(root, 'test: a note'),
        lambda: _append(root, spec, '\n'),
        lambda: _commit(root, 'spec: a blank line'),
        lambda: git('checkout', '-q', '-b', 'side', 'HEAD~2'),
        lambda: _write(root, 'tests/test_side.py',
                       '# purlin: sample_intake PROOF-2\n'
                       'def test_side():\n    assert True\n'),
        lambda: _commit(root, 'test: on the side'),
        lambda: git('checkout', '-q', branch),
        lambda: git('rebase', '-q', 'side'),
        lambda: git('commit', '-q', '--amend', '--no-edit'),
        lambda: _write(root, '.gitattributes', '* text eol=crlf\n'),
        lambda: _commit(root, 'chore: crlf'),
        lambda: _write(root, 'tests/test_extra.py',
                       '# purlin: sample_intake PROOF-1\n'
                       'def test_extra():\n    assert True\n'),
        lambda: _commit(root, 'test: an extra file'),
        lambda: os.remove(os.path.join(root, 'tests', 'test_extra.py')),
        lambda: _commit(root, 'test: the extra file goes'),
        lambda: git('branch', '-q', '-D', 'side'),
        lambda: os.remove(os.path.join(root, '.gitattributes')),
        lambda: _commit(root, 'chore: no crlf'),
        lambda: git('commit', '-q', '--amend', '-m', 'chore: no crlf again'),
    ]
    def reword():
        _replace(root, spec, 'it is refused with `barcode is required`',
                 'it is refused with the words `barcode is required`')

    def show_it():
        _replace(root, test, 'def test_an_empty_barcode_is_refused():\n',
                 'def test_an_empty_barcode_is_refused():\n'
                 '    # refused with the words\n')

    return one + [
        reword,
        lambda: _commit(root, 'spec: PROOF-1 reworded'),
        show_it,
        lambda: _commit(root, 'test: PROOF-1 shows the words'),
    ] + [
        lambda: git('reset', '-q', '--hard', 'HEAD~1'),
        lambda: _append(root, test, '\n# again\n'),
        lambda: git('stash', 'push', '-q', '-m', 'purlin-speed-step'),
        lambda: git('stash', 'pop', '-q'),
        lambda: _commit(root, 'test: again'),
        lambda: git('checkout', '-q', 'HEAD~1'),
        lambda: git('checkout', '-q', branch),
        lambda: _append(root, spec, '\n'),
        lambda: git('checkout', '-q', '--', spec),
        lambda: _write(root, '.gitattributes', '*.py text eol=crlf\n'),
        lambda: _commit(root, 'chore: crlf for python'),
        lambda: os.remove(os.path.join(root, *test.split('/'))),
        lambda: _commit(root, 'test: the tests go'),
        lambda: git('revert', '--no-edit', 'HEAD'),
        lambda: git('commit', '-q', '--amend', '--no-edit'),
        lambda: _commit(root, 'chore: last'),
    ]


# purlin: status_speed PROOF-5
def test_after_each_of_40_steps_the_cached_status_equals_the_uncached(lab):
    steps = _steps(lab)
    assert len(steps) == 40
    _status(lab)
    stale = []
    for number, step in enumerate(steps, 1):
        step()
        cached = _status(lab)
        assert cached.startswith('Purlin status: '), (number, cached)
        assert cached == _status(lab, cached=False), number
        stale.append('PROOF-1 (RULE-1): test comment to correct' in cached)
    # The reworded proof is named while its test is as it was, and no
    # longer once its test shows the new words: the battery reaches the
    # blame.
    assert stale[19:24] == [False, True, True, False, False], stale
    assert os.path.isfile(os.path.join(lab, CACHE, 'blame.json'))


@pytest.fixture
def initialised():
    scratch = tempfile.mkdtemp(prefix='purlin-init-')
    try:
        subprocess.run(['git', 'init', '-q', scratch], check=True)
        _write(scratch, 'src/app.py', 'def app():\n    return 1\n')
        _commit(scratch, 'chore: start')
        done = subprocess.run(
            [sys.executable, os.path.join(ROOT, 'scripts', 'init',
                                          'scaffold.py'),
             '--project-root', scratch, '--yes'], capture_output=True,
            encoding='utf-8', stdin=subprocess.DEVNULL, timeout=300)
        assert done.returncode == 0, done.stdout + done.stderr
        _write(scratch, 'specs/app/app.md',
               '# Feature: app\n\n> Scope: src/app.py\n\n## Rules\n\n'
               '- RULE-1: The app returns 1\n\n## Proof\n\n'
               '- PROOF-1 (RULE-1): Calling the app gives 1\n')
        _write(scratch, 'tests/test_app.py',
               '# purlin: app PROOF-1\ndef test_app():\n    assert 1 == 1\n')
        _commit(scratch, 'spec(app): the app')
        yield scratch
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


# purlin: status_speed PROOF-6
def test_the_cache_is_ignored_and_removing_it_changes_nothing(initialised):
    first = _status(initialised)
    assert first.startswith('Purlin status: '), first
    ignored = subprocess.run(['git', 'check-ignore',
                              '.purlin/runtime/cache/blame.json'],
                             cwd=initialised, capture_output=True)
    assert ignored.returncode == 0
    second = _status(initialised)
    shutil.rmtree(os.path.join(initialised, CACHE), ignore_errors=True)
    assert _status(initialised) == second


# purlin: status_speed PROOF-7
def test_the_package_is_the_same_with_a_wrong_cache(lab, monkeypatch):
    from purlin import cache
    from purlin import projects as purlin_projects
    sys.path.insert(0, os.path.join(ROOT, 'scripts', 'export'))
    import package as purlin_package
    _write(lab, 'VERSION', '0.1.0\n')
    _commit(lab, 'chore: version')
    clean = json.dumps(purlin_package.build(lab, '0.1.0'), sort_keys=True)
    _status(lab)
    path = os.path.join(lab, CACHE, 'blame.json')
    with open(path, encoding='utf-8') as handle:
        kept = json.load(handle)
    for entry in kept['data']['files'].values():
        entry['commits'] = [['0' * 40, 1, 'wrong@example.com']]
        entry['lines'] = [0] * len(entry['lines'])
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(kept, handle)
    opened = []
    monkeypatch.setattr(cache, 'load',
                        lambda *args: opened.append(args) or {})
    assert purlin_projects.in_snapshot() is False
    wrong = json.dumps(purlin_package.build(lab, '0.1.0'), sort_keys=True)
    assert wrong == clean
    assert opened == []


def _twenty(root):
    """A project with one spec of 21 proofs, the first 20 each with a marked
    test of its own file, all committed."""
    subprocess.run(['git', 'init', '-q', root], check=True)
    _write(root, '.purlin/config.json', json.dumps(
        {'version': PURLIN_VERSION,
         'tests': [{'name': 'pytest', 'run': 'pytest {files}',
                    'report': None, 'format': 'junit',
                    'files': ['tests/test_*.py']}]}))
    _write(root, '.gitignore', '.purlin/runtime/\n/purlin-report.html\n')
    rules = ''.join('- RULE-%d: Case %d holds\n' % (n, n) for n in range(1, 22))
    proofs = ''.join('- PROOF-%d (RULE-%d): Case %d gives %d\n' % (n, n, n, n)
                     for n in range(1, 22))
    _write(root, 'specs/app/cases.md',
           '# Feature: cases\n\n> Scope: src/cases.py\n\n## Rules\n\n'
           + rules + '\n## Proof\n\n' + proofs)
    _write(root, 'src/cases.py', 'def case(n):\n    return n\n')
    for n in range(1, 21):
        _write(root, 'tests/test_case_%02d.py' % n,
               '# purlin: cases PROOF-%d\ndef test_case_%d():\n'
               '    assert %d == %d\n' % (n, n, n, n))
    _commit(root, 'chore: twenty cases')
    return root


@pytest.fixture
def twenty():
    scratch = tempfile.mkdtemp(prefix='purlin-twenty-')
    try:
        yield _twenty(os.path.join(scratch, 'cases'))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


# purlin: status_speed PROOF-8
@pytest.mark.skipif(os.name == 'nt', reason='the logging git is a sh script')
def test_after_a_commit_only_the_changed_test_file_is_blamed(twenty):
    _status(twenty)
    _append(twenty, 'tests/test_case_07.py', '\n# changed\n')
    _commit(twenty, 'test: case 7 changes')
    _text, calls = _logged_status(twenty)
    assert _blamed(calls) == ['tests/test_case_07.py']


# purlin: status_speed PROOF-9
@pytest.mark.skipif(os.name == 'nt', reason='the logging git is a sh script')
def test_after_a_checkout_of_another_branch_every_file_is_blamed(twenty):
    subprocess.run(['git', 'checkout', '-q', '-b', 'other'], cwd=twenty,
                   check=True)
    _write(twenty, 'NOTES', 'other\n')
    _commit(twenty, 'chore: notes')
    subprocess.run(['git', 'checkout', '-q', '-'], cwd=twenty, check=True)
    _write(twenty, 'README', 'main\n')
    _commit(twenty, 'chore: readme')
    _status(twenty)
    subprocess.run(['git', 'checkout', '-q', 'other'], cwd=twenty,
                   check=True)
    _text, calls = _logged_status(twenty)
    assert sorted(_blamed(calls)) == ['tests/test_case_%02d.py' % n
                                      for n in range(1, 21)]


# purlin: status_speed PROOF-10
@pytest.mark.skipif(os.name == 'nt', reason='the logging git is a sh script')
def test_a_second_status_runs_no_blame_and_no_hash(lab):
    _status(lab)
    assert subprocess.run(['git', 'status', '--porcelain'], cwd=lab,
                          capture_output=True, text=True).stdout == ''
    _text, calls = _logged_status(lab)
    assert [words for words, _ in calls
            if words[:1] in (['blame'], ['hash-object'])] == []


# purlin: status_speed PROOF-11
def test_a_cache_file_that_cannot_be_read_is_written_again(lab):
    uncached = _status(lab, cached=False)
    os.makedirs(os.path.join(lab, CACHE), exist_ok=True)
    path = os.path.join(lab, CACHE, 'blame.json')
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write('{')
    found = _status(lab)
    assert found == uncached
    assert 'cache' not in found
    with open(path, encoding='utf-8') as handle:
        assert json.load(handle)['version'] == PURLIN_VERSION


# purlin: status_speed PROOF-12
def test_a_cache_of_another_version_is_ignored(lab):
    _status(lab)
    path = os.path.join(lab, CACHE, 'blame.json')
    with open(path, encoding='utf-8') as handle:
        kept = json.load(handle)
    for entry in kept['data']['files'].values():
        entry['commits'] = [['0' * 40, 1, 'wrong@example.com']]
        entry['lines'] = [0] * len(entry['lines'])
    kept['version'] = '0.0.1'
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(kept, handle)
    assert _status(lab) == _status(lab, cached=False)
    with open(path, encoding='utf-8') as handle:
        assert json.load(handle)['version'] == PURLIN_VERSION


# purlin: status_speed PROOF-15
def test_a_marker_in_an_untracked_test_file_shows_at_once(twenty):
    before = _status(twenty)
    _write(twenty, 'tests/test_case_21.py',
           '# purlin: cases PROOF-21\ndef test_case_21():\n'
           '    assert 21 == 21\n')
    after = _status(twenty)
    assert after != before
    assert after == _status(twenty, cached=False)
    assert 'cases  21     21 · 1 no test  0 of 21' in before.splitlines()
    assert 'cases  21     21      0 of 21' in after.splitlines()
