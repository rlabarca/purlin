"""Proofs of `links`: `purlin:status --links`, the static check of the links
between specs and tests."""

import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
import time

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
for _path in (DEV, os.path.join(ROOT, 'scripts', 'mcp')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import large_project  # noqa: E402
import monorepo_project  # noqa: E402
import projects_project  # noqa: E402
import test_status_speed  # noqa: E402

STATUS_SCRIPT = projects_project.STATUS_SCRIPT
# A problem's line: what it is about, then its kind.
KINDS = re.compile(r'^[\w-]+(?: [A-Z]+-\d+)?: (spec to repair|scope reaches '
                   r'into another project|test comment to correct)\. ')
SPEC = 'specs/auth/login.md'
TESTS = 'tests/test_login.py'


def links(root, *more, env=None):
    """`(lines, exit code)` of `purlin_status.py --links` at `root`."""
    done = subprocess.run(
        [sys.executable, STATUS_SCRIPT, '--project-root', root, '--links']
        + list(more), capture_output=True, text=True, encoding='utf-8',
        cwd=root, env=env)
    return done.stdout.splitlines(), done.returncode


def status_lines(root):
    return projects_project.status_text(root).splitlines()


def read(root, rel):
    with open(os.path.join(root, *rel.split('/')), encoding='utf-8') as handle:
        return handle.read()


def write(root, rel, text):
    projects_project.write(root, rel, text)


@pytest.fixture
def login():
    scratch = tempfile.mkdtemp(prefix='purlin-links-')
    try:
        yield projects_project.login(os.path.join(scratch,
                                                  projects_project.NAME))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


BAD_MARKER = ('\n# purlin: login PROOF-99\n'
              'def test_proof_99():\n'
              '    pass\n')


# purlin: links PROOF-1
def test_a_project_with_no_problem_says_so_and_exits_0(login):
    lines, code = links(login)
    assert lines == ['Links: no problems in 1 spec and 2 markers.']
    assert code == 0


# purlin: links PROOF-2
def test_each_problem_is_a_line_and_the_count_ends_it(login):
    write(login, TESTS, read(login, TESTS) + BAD_MARKER)
    spec = read(login, SPEC)
    write(login, SPEC, spec.replace(
        '- RULE-2: Invalid credentials',
        '- RULE-2: Invalid credentials return 401\n'
        '- RULE-2: Invalid credentials'))
    lines, code = links(login)
    assert len(lines) == 3, lines
    assert lines[-1] == 'Links: 2 problems in 1 spec and 3 markers.'
    assert code == 1


# purlin: links PROOF-3
def test_a_proof_with_no_test_is_counted_and_fails_nothing(login):
    write(login, TESTS, projects_project.LOGIN_TESTS.split('\n\n')[0] + '\n')
    lines, code = links(login)
    assert lines == ['1 proof has no test yet. Run purlin:status to see it.',
                     'Links: no problems in 1 spec and 1 marker.']
    assert code == 0


# purlin: links PROOF-4
def test_a_marker_naming_no_proof_reads_the_runs_line(login):
    write(login, TESTS, read(login, TESTS) + BAD_MARKER)
    lines, _code = links(login)
    assert lines[0] == ('login PROOF-99: test comment to correct. '
                        'tests/test_login.py:9 names it, and no spec has '
                        'it. Run purlin:build.')
    run = projects_project.run(login, '--feature', 'login', '--test')
    assert lines[0] in run.stdout + run.stderr


# purlin: links PROOF-5
def test_a_misspelt_spec_and_a_rule_with_proofs_read_the_runs_lines(login):
    write(login, TESTS, read(login, TESTS)
          + '\n# purlin: logn PROOF-1\ndef test_logn():\n    pass\n'
          + '\n# purlin: login RULE-1\ndef test_rule():\n    pass\n')
    lines, code = links(login)
    assert lines[0] == ('logn PROOF-1: test comment to correct. '
                        'tests/test_login.py:9 names it, and no spec has '
                        'it. Run purlin:build.')
    assert lines[1].startswith('login RULE-1: test comment to correct. '
                               'tests/test_login.py:13 names the rule')
    run = projects_project.run(login, '--feature', 'login', '--test')
    for line in lines[:2]:
        assert line in run.stdout + run.stderr
    assert code == 1


@pytest.fixture
def billing():
    """A root with one child, `billing`, whose spec is `invoice`."""
    repo = monorepo_project.Monorepo(projects=[''])
    try:
        repo.add_project('billing', 'billing', 'invoice')
        repo.commit('chore: billing')
        yield repo
    finally:
        repo.close()


# purlin: links PROOF-6
def test_a_marker_naming_a_childs_spec_says_whose_it_is(billing):
    billing.write('', 'tests/test_x.py',
                  'import os\n\n# purlin: invoice PROOF-1\n'
                  'def test_x():\n    pass\n')
    lines, code = links(billing.top)
    want = ('invoice PROOF-1: test comment to correct. invoice is a spec of '
            'the project at billing; its tests belong there. Run '
            'purlin:build.')
    assert want in lines, lines
    assert code == 1
    run = projects_project.run(billing.top, '--all', '--test')
    assert want in run.stdout + run.stderr


# purlin: links PROOF-7
def test_a_number_twice_and_conflict_lines_read_the_status_lines(login):
    spec = read(login, SPEC)
    write(login, SPEC, spec.replace(
        '- RULE-2: Invalid credentials',
        '- RULE-4: One\n- RULE-4: Two\n<<<<<<< HEAD\n'
        '- RULE-2: Invalid credentials'))
    lines, code = links(login)
    problems = lines[:-1]
    assert len(problems) == 2, lines
    shown = status_lines(login)
    for line in problems:
        assert line in shown, (line, shown)
        assert line.endswith('Run purlin:spec login.')
    assert code == 1


# purlin: links PROOF-8
def test_a_scope_reaching_into_a_child_reads_the_status_line(billing):
    spec_path = 'specs/flows/integration.md'
    text = read(billing.top, spec_path)
    billing.write('', spec_path, text.replace('> Scope: src/**',
                                              '> Scope: billing/src/**'))
    lines, code = links(billing.top)
    reach = [line for line in lines
             if 'scope reaches into another project' in line]
    assert len(reach) == 1, lines
    assert reach[0] in status_lines(billing.top)
    assert code == 1


# purlin: links PROOF-9
@pytest.mark.skipif(os.name == 'nt', reason='the logging git is a sh script')
def test_no_history_hashing_or_network_is_asked_of_git(login):
    folder = tempfile.mkdtemp(prefix='purlin-git-')
    try:
        fake = os.path.join(folder, 'git')
        with open(fake, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(test_status_speed.LOGGING_GIT)
        os.chmod(fake, 0o755)
        log = os.path.join(folder, 'log')
        env = dict(os.environ,
                   PATH=folder + os.pathsep + os.environ['PATH'],
                   PURLIN_GIT_LOG=log, REAL_GIT=shutil.which('git'))
        lines, code = links(login, env=env)
        assert code == 0, lines
        with open(log, encoding='utf-8') as handle:
            asked = [test_status_speed._subcommand(line[4:].split())[:1]
                     for line in handle.read().splitlines()
                     if line.startswith('git ')]
        for word in ('blame', 'log', 'fetch', 'ls-remote', 'hash-object'):
            assert [word] not in asked, (word, asked)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


# purlin: links PROOF-10
def test_an_evidence_file_that_cannot_be_read_is_not_warned_of(login):
    write(login, '.purlin/evidence/local/login.json', '{ not json')
    lines, code = links(login)
    assert lines == ['Links: no problems in 1 spec and 2 markers.']
    assert code == 0


def _porcelain(root):
    return subprocess.run(['git', 'status', '--porcelain', '--ignored'],
                          cwd=root, capture_output=True, text=True).stdout


# purlin: links PROOF-11
def test_the_check_writes_nothing(login):
    before = _porcelain(login)
    links(login)
    assert _porcelain(login) == before


# purlin: links PROOF-12
def test_purlins_own_root_and_dashboard_are_each_checked():
    lines, code = links(ROOT, '--all-projects')
    assert lines[-3].startswith('purlin: no problems in '), lines
    assert lines[-2].startswith('dashboard: no problems in '), lines
    assert lines[-1] == 'Links: no problems in 2 projects.'
    assert code == 0


# purlin: links PROOF-13
def test_an_untracked_spec_is_read(login):
    write(login, 'specs/auth/logout.md',
          '# Feature: logout\n\n> Scope: src/login.py\n\n## Rules\n\n'
          '- RULE-1: Signing out ends the session\n\n## Proof\n\n'
          '- PROOF-1 (RULE-1): Sign out; the session is gone\n')
    lines, code = links(login)
    assert lines == ['1 proof has no test yet. Run purlin:status to see it.',
                     'Links: no problems in 2 specs and 2 markers.']
    assert code == 0


# purlin: links PROOF-23
def test_a_project_set_up_by_0_9_5_reads_the_update_line(login):
    path = os.path.join(login, '.purlin', 'config.json')
    with open(path, encoding='utf-8') as handle:
        config = json.load(handle)
    del config['tests']
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(config, handle)
    lines, code = links(login)
    assert lines == ['This project was set up by an older Purlin and not '
                     'upgraded, so nothing was checked. Run purlin:init '
                     '--update.']
    assert code == 1


# purlin: links PROOF-24
@pytest.mark.skipif(os.name != 'nt', reason='the path separator of Windows')
def test_a_windows_path_is_printed_with_slashes(login):
    write(login, TESTS, read(login, TESTS) + BAD_MARKER)
    lines, _code = links(login)
    assert 'tests/test_login.py:9' in lines[0]
    assert '\\' not in lines[0]


# purlin: links PROOF-25
def test_a_number_twice_reads_the_same_in_the_status(login):
    spec = read(login, SPEC)
    write(login, SPEC, spec.replace(
        '- RULE-2: Invalid credentials',
        '- RULE-2: Invalid credentials return 401\n'
        '- RULE-2: Invalid credentials'))
    lines, _code = links(login)
    assert lines[0].startswith('login RULE-2: ')
    assert lines[0].endswith('It is written twice, and the second is read. '
                             'Run purlin:spec login.')
    assert lines[0] in status_lines(login)


# purlin: links PROOF-26
def test_on_the_large_fixture_the_check_names_what_the_status_names():
    scratch = tempfile.mkdtemp(prefix='purlin-links-large-')
    try:
        top = large_project.build(os.path.join(scratch, 'large'), 0.1)
        child = os.path.join(top, 'services', 'billing')
        specs = sorted(os.listdir(os.path.join(child, 'specs')))
        folder = os.path.join(child, 'specs', specs[0])
        spec_rel = 'specs/%s/%s' % (specs[0], sorted(os.listdir(folder))[0])
        text = read(child, spec_rel)
        first_rule = next(line for line in text.splitlines()
                          if line.startswith('- RULE-'))
        write(child, spec_rel, text.replace(first_rule,
                                            first_rule + '\n' + first_rule))
        tests = sorted(os.listdir(os.path.join(child, 'tests')))
        test_rel = 'tests/' + next(name for name in tests
                                   if name.endswith('.py'))
        write(child, test_rel, read(child, test_rel)
              + '\n# purlin: nothing_here PROOF-1\ndef test_nothing():\n'
              '    pass\n')
        root_spec = next(
            os.path.join(dirpath, name)
            for dirpath, _dirs, names in os.walk(os.path.join(top, 'specs'))
            for name in sorted(names) if name.endswith('.md')
            and '> Scope:' in read(dirpath, name))
        rel = os.path.relpath(root_spec, top).replace(os.sep, '/')
        text = read(top, rel)
        scope = next(line for line in text.splitlines()
                     if line.startswith('> Scope:'))
        write(top, rel, text.replace(scope,
                                     scope + ', services/billing/src/**'))
        found, code = links(top, '--all-projects')
        assert code == 1
        problems = [line for line in found if KINDS.match(line)]
        expected = set()
        for folder in (top, child):
            expected.update(line for line in status_lines(folder)
                            if KINDS.match(line)
                            and 'test comment to correct' not in line)
        run = projects_project.run(child, '--all', '--test')
        expected.update(line for line in (run.stdout + run.stderr
                                          ).splitlines()
                        if KINDS.match(line) and 'nothing_here' in line)
        assert set(problems) == expected, (problems, expected)
        assert len(problems) == 3, problems
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


# ---------------------------------------------------------------------------
# --against: what this branch added beside what another branch holds
# ---------------------------------------------------------------------------

def git(root, *args):
    done = subprocess.run(['git'] + list(args), cwd=root, capture_output=True,
                          text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout


def commit(root, message):
    git(root, 'add', '-A')
    git(root, 'commit', '-q', '-m', message)


def add_rule(root, number, text, spec=SPEC, name='login'):
    """Write `- RULE-<number>: <text>` into the spec, its `> Highest-Rule:`
    raised, and a proof of it."""
    body = read(root, spec)
    body = body.replace('\n\n## Proof', '\n- RULE-%d: %s\n\n## Proof'
                        % (number, text))
    write(root, spec, body)


@pytest.fixture
def branched(login):
    """`login` on `main`, and the branch `feature` made from it, checked
    out."""
    git(login, 'checkout', '-q', '-b', 'feature')
    return login


def _on_main(root, change, message='spec(login): main'):
    git(root, 'checkout', '-q', 'main')
    change()
    commit(root, message)
    git(root, 'checkout', '-q', 'feature')


# purlin: links PROOF-14
def test_a_rule_number_main_took_with_other_text_is_named(branched):
    _on_main(branched, lambda: add_rule(branched, 9, 'A'))
    add_rule(branched, 9, 'B')
    commit(branched, 'spec(login): feature')
    lines, code = links(branched, '--against', 'main')
    assert 'login RULE-9: number taken on main. Run purlin:spec login.' \
        in lines, lines
    assert code == 1


def _add_proof(root, number, text):
    body = read(root, SPEC)
    write(root, SPEC, body.rstrip('\n') + '\n- PROOF-%d (RULE-1): %s\n'
          % (number, text))


# purlin: links PROOF-15
def test_a_proof_number_main_took_with_other_text_is_named(branched):
    _on_main(branched, lambda: _add_proof(branched, 14, 'A'))
    _add_proof(branched, 14, 'B')
    commit(branched, 'spec(login): feature')
    lines, code = links(branched, '--against', 'main')
    assert 'login PROOF-14: number taken on main. Run purlin:spec login.' \
        in lines, lines
    assert code == 1


# purlin: links PROOF-16
def test_a_number_main_did_not_take_is_not_named(branched):
    add_rule(branched, 9, 'B')
    commit(branched, 'spec(login): feature')
    lines, _code = links(branched, '--against', 'main')
    assert not [line for line in lines if 'number' in line], lines


# purlin: links PROOF-17
def test_a_number_main_used_and_removed_is_retired(branched):
    def used_and_removed():
        add_rule(branched, 9, 'A')
        commit(branched, 'spec(login): RULE-9')
        body = read(branched, SPEC).replace('- RULE-9: A\n', '')
        body = body.replace('> Scope: src/login.py',
                            '> Scope: src/login.py\n> Highest-Rule: 9')
        write(branched, SPEC, body)
    _on_main(branched, used_and_removed, 'spec(login): retire RULE-9')
    add_rule(branched, 9, 'B')
    commit(branched, 'spec(login): feature')
    lines, code = links(branched, '--against', 'main')
    assert 'login RULE-9: number retired on main. Run purlin:spec login.' \
        in lines, lines
    assert code == 1


def _highest(root, number):
    write(root, SPEC, read(root, SPEC).replace(
        '> Scope: src/login.py',
        '> Scope: src/login.py\n> Highest-Rule: %d' % number))


# purlin: links PROOF-46
def test_a_number_main_passed_over_is_not_retired(branched):
    def past_nine():
        add_rule(branched, 10, 'A')
        _highest(branched, 10)
    _on_main(branched, past_nine)
    add_rule(branched, 9, 'B')
    commit(branched, 'spec(login): feature')
    lines, code = links(branched, '--against', 'main')
    assert not [line for line in lines if 'number' in line], lines
    assert code == 0


# purlin: links PROOF-47
def test_a_number_retired_before_the_branch_began_is_retired(login):
    before = read(login, SPEC)
    add_rule(login, 9, 'Old')
    commit(login, 'spec(login): RULE-9')
    write(login, SPEC, before)
    _highest(login, 9)
    commit(login, 'spec(login): retire RULE-9')
    git(login, 'checkout', '-q', '-b', 'feature')
    _on_main(login, lambda: add_rule(login, 10, 'A'))
    add_rule(login, 9, 'B')
    commit(login, 'spec(login): feature')
    lines, code = links(login, '--against', 'main')
    assert 'login RULE-9: number retired on main. Run purlin:spec login.' \
        in lines, lines
    assert code == 1


# purlin: links PROOF-18
def test_the_same_number_with_the_same_text_is_no_collision(branched):
    _on_main(branched, lambda: add_rule(branched, 9, 'Same'))
    add_rule(branched, 9, 'Same')
    commit(branched, 'spec(login): feature')
    lines, code = links(branched, '--against', 'main')
    assert not [line for line in lines if 'number' in line], lines
    assert code == 0


# purlin: links PROOF-19
def test_a_ref_this_clone_lacks_is_said_so(login):
    lines, code = links(login, '--against', 'origin/nope')
    assert lines == ['origin/nope: not found. Run git fetch.']
    assert code == 1


# purlin: links PROOF-19
def test_a_ref_this_clone_lacks_is_said_so_by_the_plain_status_too(login):
    done = subprocess.run(
        [sys.executable, STATUS_SCRIPT, '--project-root', login,
         '--against', 'origin/nope'], capture_output=True, text=True,
        encoding='utf-8', cwd=login)
    assert done.stdout.splitlines() == ['origin/nope: not found. Run git fetch.']
    assert done.returncode == 1


# purlin: links PROOF-20
def test_a_shallow_clone_with_no_merge_base_is_said_so(login):
    for index in range(3):
        write(login, 'src/login.py', 'def login():\n    return %d\n' % index)
        commit(login, 'chore: %d' % index)
    git(login, 'checkout', '-q', '-b', 'feature', 'HEAD~3')
    write(login, 'src/other.py', 'x = 1\n')
    commit(login, 'chore: feature')
    scratch = tempfile.mkdtemp(prefix='purlin-shallow-')
    try:
        clone = os.path.join(scratch, 'clone')
        git(scratch, 'clone', '-q', '--depth', '1', '--no-single-branch',
            'file://' + login, clone)
        git(clone, 'checkout', '-q', 'feature')
        lines, code = links(clone, '--against', 'origin/main')
        assert lines == ['origin/main: no merge base in this clone. Fetch '
                         'more history: git fetch --deepen 200.']
        assert code == 1
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


# purlin: links PROOF-21
def test_a_ref_fetched_days_ago_is_said_so(login):
    scratch = tempfile.mkdtemp(prefix='purlin-fetched-')
    try:
        clone = os.path.join(scratch, 'clone')
        git(scratch, 'clone', '-q', 'file://' + login, clone)
        git(clone, 'checkout', '-q', '-b', 'feature')
        three_days = int(time.time()) - 3 * 86400 - 60
        env = dict(os.environ, GIT_COMMITTER_DATE='%d +0000' % three_days)
        sha = git(clone, 'rev-parse', 'origin/main').strip()
        subprocess.run(['git', 'update-ref', '--create-reflog', '-m',
                        'fetch', 'refs/remotes/origin/main', sha],
                       cwd=clone, env=env, check=True)
        fetch_head = os.path.join(clone, '.git', 'FETCH_HEAD')
        with open(fetch_head, 'w', encoding='utf-8') as handle:
            handle.write("%s\t\tbranch 'main' of %s\n" % (sha, login))
        os.utime(fetch_head, (three_days, three_days))
        lines, _code = links(clone, '--against', 'origin/main')
        assert lines[0] == 'origin/main was fetched 3 days ago.', lines
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


# purlin: links PROOF-22
def test_a_spec_both_branches_added_is_compared_number_by_number(branched):
    export = 'specs/app/export.md'

    def written(text):
        write(branched, export, '# Feature: export\n\n> Scope: src/login.py'
              '\n\n## Rules\n\n- RULE-1: %s\n\n## Proof\n\n'
              '- PROOF-1 (RULE-1): Export; it is there\n' % text)
    _on_main(branched, lambda: written('A'))
    written('B')
    commit(branched, 'spec(export): feature')
    lines, _code = links(branched, '--against', 'main')
    assert 'export RULE-1: number taken on main. Run purlin:spec export.' \
        in lines, lines


def _bad_marker(root, proof, above=''):
    write(root, TESTS, read(root, TESTS) + above
          + '\n# purlin: login %s\ndef test_%s():\n    pass\n'
          % (proof, proof.lower().replace('-', '_')))


# purlin: links PROOF-27
def test_a_problem_main_already_held_is_counted_not_named(branched):
    git(branched, 'checkout', '-q', 'main')
    _bad_marker(branched, 'PROOF-99')
    commit(branched, 'test(login): bad')
    git(branched, 'branch', '-f', 'feature', 'main')
    git(branched, 'checkout', '-q', 'feature')
    _bad_marker(branched, 'PROOF-98')
    commit(branched, 'test(login): bad again')
    lines, code = links(branched, '--against', 'main')
    assert [line for line in lines if 'PROOF-99' in line] == []
    assert any('PROOF-98' in line for line in lines), lines
    assert lines[-2:] == [
        '1 problem was already on main. Run purlin:status --links to see it.',
        'Links: 1 problem in 1 spec and 4 markers.']
    assert code == 1


def _three_on_main(root):
    git(root, 'checkout', '-q', 'main')
    for proof in ('PROOF-97', 'PROOF-98', 'PROOF-99'):
        _bad_marker(root, proof)
    commit(root, 'test(login): three bad')
    git(root, 'branch', '-f', 'feature', 'main')
    git(root, 'checkout', '-q', 'feature')


# purlin: links PROOF-28
def test_a_branch_adding_nothing_wrong_passes_over_an_old_backlog(branched):
    _three_on_main(branched)
    write(branched, 'src/login.py', 'def login():\n    return 201\n')
    commit(branched, 'feat(login): 201')
    lines, code = links(branched, '--against', 'main')
    assert code == 0, lines
    assert lines[-2] == ('3 problems were already on main. Run purlin:status '
                         '--links to see them.')


# purlin: links PROOF-29
def test_a_problem_moved_down_the_file_still_counts_as_held(branched):
    _three_on_main(branched)
    body = read(branched, TESTS)
    write(branched, TESTS, '\n' * 10 + body)
    commit(branched, 'test(login): ten lines above')
    lines, code = links(branched, '--against', 'main')
    assert code == 0, lines
    assert lines[-2].startswith('3 problems were already on main.')


# purlin: links PROOF-30
def test_a_fixed_problem_leaves_the_others_counted(branched):
    _three_on_main(branched)
    write(branched, TESTS, read(branched, TESTS).replace(
        '# purlin: login PROOF-97\n', ''))
    commit(branched, 'test(login): one fixed')
    lines, code = links(branched, '--against', 'main')
    assert code == 0, lines
    assert lines[-2] == ('2 problems were already on main. Run purlin:status '
                         '--links to see them.')


# ---------------------------------------------------------------------------
# A bare --against, and --against over every project
# ---------------------------------------------------------------------------

def set_base(root, ref):
    config = json.loads(read(root, '.purlin/config.json'))
    write(root, '.purlin/config.json',
          json.dumps(dict(config, base=ref), indent=2) + '\n')


def plain(root, *more):
    """`(lines, exit code)` of `purlin_status.py` with no `--links`."""
    done = subprocess.run(
        [sys.executable, STATUS_SCRIPT, '--project-root', root] + list(more),
        capture_output=True, text=True, encoding='utf-8', cwd=root)
    return done.stdout.splitlines(), done.returncode


def _took_nine(login, scratch, branch):
    """A clone of `login` on `feature`, which added `RULE-9: B`, while
    `branch` of its origin, fetched, added `RULE-9: A`."""
    clone = os.path.join(scratch, 'clone')
    git(scratch, 'clone', '-q', 'file://' + login, clone)
    git(clone, 'config', 'user.name', 'Quinn')
    git(clone, 'config', 'user.email', 'quinn.qa@example.com')
    git(clone, 'config', 'commit.gpgsign', 'false')
    git(clone, 'checkout', '-q', '-b', 'feature')
    add_rule(clone, 9, 'B')
    commit(clone, 'spec(login): feature')
    if branch != 'main':
        git(login, 'checkout', '-q', '-b', branch)
    add_rule(login, 9, 'A')
    commit(login, 'spec(login): %s' % branch)
    git(clone, 'fetch', '-q')
    return clone


# purlin: links PROOF-31
def test_a_bare_against_takes_the_default_branch(login, tmp_path):
    clone = _took_nine(login, str(tmp_path), 'main')
    lines, code = links(clone, '--against')
    assert 'login RULE-9: number taken on origin/main. Run purlin:spec ' \
        'login.' in lines, lines
    assert code == 1


# purlin: links PROOF-32
def test_a_bare_against_takes_the_base_the_settings_name(login, tmp_path):
    clone = _took_nine(login, str(tmp_path), 'integration')
    named = ('login RULE-9: number taken on origin/integration. Run '
             'purlin:spec login.')
    assert named not in links(clone, '--against')[0]
    set_base(clone, 'origin/integration')
    lines, code = links(clone, '--against')
    assert named in lines and code == 1, lines
    assert named in plain(clone, '--against')[0]


# purlin: links PROOF-33
def test_a_base_this_clone_lacks_is_said_so(login):
    set_base(login, 'origin/nope')
    said = (['origin/nope: not found. Run git fetch.'], 1)
    assert links(login, '--against') == said
    assert plain(login, '--against') == said


NO_BRANCH = ('--against: no branch to compare with, so nothing was compared. '
             'To name one, set base in .purlin/config.json.')


# purlin: links PROOF-34
def test_with_no_remote_a_bare_against_still_checks_the_links(login):
    write(login, TESTS, read(login, TESTS) + BAD_MARKER)
    for words in ([], ['--all-projects']):
        lines, code = links(login, *words)
        assert code == 1 and 'login PROOF-99' in lines[0], lines
        assert links(login, '--against', *words) == ([NO_BRANCH] + lines, 1)
    lines, code = plain(login)
    assert code == 0 and lines[0].startswith('Purlin status: '), lines
    assert plain(login, '--against') == ([NO_BRANCH] + lines, 0)


# purlin: links PROOF-35
def test_a_remote_never_fetched_fails_no_clean_check(login):
    git(login, 'remote', 'add', 'origin', 'https://example.com/login.git')
    assert links(login, '--against') == (
        [NO_BRANCH, 'Links: no problems in 1 spec and 2 markers.'], 0)


def _logged(root, tmp_path, *more):
    """`(lines, exit code, git subcommands)` of `links` under a git that
    logs each command."""
    fake = str(tmp_path / 'git')
    with open(fake, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(test_status_speed.LOGGING_GIT)
    os.chmod(fake, 0o755)
    log = str(tmp_path / 'log')
    env = dict(os.environ,
               PATH=str(tmp_path) + os.pathsep + os.environ['PATH'],
               PURLIN_GIT_LOG=log, REAL_GIT=shutil.which('git'))
    lines, code = links(root, *more, env=env)
    with open(log, encoding='utf-8') as handle:
        return lines, code, [
            test_status_speed._subcommand(line[4:].split())[0]
            for line in handle.read().splitlines() if line.startswith('git ')]


def _bad_invoice(repo, proof):
    path = 'tests/test_invoice.py'
    repo.write('billing', path, read(repo.path('billing'), path)
               + '\n\n# purlin: invoice %s\ndef test_%s():\n    pass\n'
               % (proof, proof.lower().replace('-', '_')))


# purlin: links PROOF-36
def test_every_project_is_read_against_one_merge_base(billing):
    billing.write('', 'tests/test_x.py',
                  '# purlin: nothing PROOF-1\ndef test_x():\n    pass\n')
    _bad_invoice(billing, 'PROOF-99')
    billing.commit('test: two bad')
    git(billing.top, 'checkout', '-q', '-b', 'feature')
    _bad_invoice(billing, 'PROOF-98')
    billing.commit('test: one more')
    lines, code = links(billing.top, '--all-projects', '--against', 'main')
    assert len(lines) == 5, lines
    assert lines[0].startswith('invoice PROOF-98: test comment to correct.')
    assert lines[1] == ('2 problems were already on main. Run purlin:status '
                        '--links --all-projects to see them.')
    assert ': no problems in ' in lines[2], lines
    assert lines[3:] == ['billing: 1 problem in 1 spec and 4 markers.',
                         'Links: 1 problem in 2 projects.']
    assert code == 1


# purlin: links PROOF-37
def test_a_number_taken_in_a_child_is_named_from_the_root(billing):
    invoice = 'specs/core/invoice.md'
    git(billing.top, 'checkout', '-q', '-b', 'feature')
    child = billing.path('billing')
    _on_main(billing.top, lambda: add_rule(child, 9, 'A', invoice))
    add_rule(child, 9, 'B', invoice)
    billing.commit('spec(invoice): feature')
    lines, code = links(billing.top, '--all-projects', '--against', 'main')
    assert 'invoice RULE-9: number taken on main. Run purlin:spec invoice.' \
        in lines, lines
    assert code == 1


# purlin: links PROOF-38
@pytest.mark.skipif(os.name == 'nt', reason='the logging git is a sh script')
def test_one_merge_base_is_asked_for_and_read_once(billing, tmp_path):
    _bad_invoice(billing, 'PROOF-99')
    billing.commit('test: one bad')
    git(billing.top, 'checkout', '-q', '-b', 'feature')
    lines, code, words = _logged(billing.top, tmp_path, '--all-projects',
                                 '--against', 'main')
    assert code == 0, lines
    assert words.count('merge-base') == words.count('read-tree') == 1, words
    assert not {'worktree', 'blame', 'log', 'fetch', 'ls-remote',
                'hash-object'} & set(words), words


# purlin: links PROOF-39
def test_a_project_this_branch_adds_is_checked_whole(billing):
    git(billing.top, 'checkout', '-q', '-b', 'feature')
    billing.add_project('shop', 'shop', 'cart')
    billing.write('shop', 'tests/test_y.py',
                  '# purlin: cart PROOF-99\ndef test_y():\n    pass\n')
    billing.commit('chore: shop')
    lines, code = links(billing.top, '--all-projects', '--against', 'main')
    assert lines[0].startswith('cart PROOF-99: test comment to correct.')
    assert lines[-1] == 'Links: 1 problem in 3 projects.'
    assert code == 1


# ---------------------------------------------------------------------------
# --against in a git hook, and what it leaves behind
# ---------------------------------------------------------------------------

def _hook(root, *more):
    """A `pre-commit` hook running `--links --against main` in `root`, with
    what it printed kept in `.git/hook.txt`."""
    path = os.path.join(root, '.git', 'hooks', 'pre-commit')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    words = [sys.executable, STATUS_SCRIPT, '--links', '--against', 'main']
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write('#!/bin/sh\n%s\n' % ' '.join(
            '"%s"' % word.replace('\\', '/') for word in words + list(more)))
    os.chmod(path, 0o755)


def _bad_on_main(root):
    """`feature`, checked out, whose `main` holds one marker naming nothing,
    so the merge base is read."""
    git(root, 'checkout', '-q', 'main')
    _bad_marker(root, 'PROOF-99')
    commit(root, 'test(login): bad')
    git(root, 'checkout', '-q', '-B', 'feature')


def _committed(root, *args):
    """What the commit `git commit <args>` makes says it changed, as
    `git show --name-status` gives it."""
    done = subprocess.run(['git', 'commit', '-q'] + list(args), cwd=root,
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    assert 'Links: no problems in ' in done.stdout + done.stderr, done
    return git(root, 'show', '--name-status', '--format=').split()


# purlin: links PROOF-40
def test_a_commit_of_every_change_under_the_hook_holds_those_alone(login):
    _bad_on_main(login)
    write(login, 'code.py', 'x = 1\n')
    commit(login, 'feat: code')
    _hook(login)
    write(login, 'src/login.py', 'def login():\n    return 202\n')
    assert _committed(login, '-a', '-m', 'feat: 202') == ['M', 'src/login.py']
    assert 'code.py' in git(login, 'ls-files').split()
    assert git(login, 'status', '--porcelain') == ''


# purlin: links PROOF-41
def test_a_commit_in_a_linked_worktree_holds_what_was_staged(login, tmp_path):
    _bad_on_main(login)
    _hook(login)
    linked = str(tmp_path / 'linked')
    git(login, 'worktree', 'add', '-q', linked, '-b', 'linked')
    write(linked, 'new.py', 'x = 1\n')
    git(linked, 'add', 'new.py')
    assert _committed(linked, '-m', 'feat: new') == ['A', 'new.py']
    assert git(linked, 'status', '--porcelain') == ''


# purlin: links PROOF-42
def test_a_child_is_read_in_a_linked_worktrees_hook(billing, tmp_path):
    invoice = 'specs/core/invoice.md'
    linked = str(tmp_path / 'linked')
    git(billing.top, 'worktree', 'add', '-q', linked, '-b', 'linked')
    add_rule(billing.path('billing'), 9, 'A', invoice)
    billing.commit('spec(invoice): main')
    _hook(billing.top, '--all-projects')
    add_rule(os.path.join(linked, 'billing'), 9, 'B', invoice)
    git(linked, 'add', '-A')
    done = subprocess.run(['git', 'commit', '-q', '-m', 'spec(invoice): 9'],
                          cwd=linked, capture_output=True, text=True)
    assert done.returncode != 0, done
    assert 'invoice RULE-9: number taken on main. Run purlin:spec invoice.' \
        in (done.stdout + done.stderr).splitlines(), done


def _bytes_under(root):
    held = {}
    for folder, _dirs, files in os.walk(root):
        for name in files:
            path = os.path.join(folder, name)
            with open(path, 'rb') as handle:
                held[os.path.relpath(path, root)] = handle.read()
        held[os.path.relpath(folder, root) + os.sep] = None
    return held


# purlin: links PROOF-43
def test_the_check_against_a_branch_writes_nothing(login, tmp_path):
    _bad_on_main(login)
    other, away = str(tmp_path / 'other'), str(tmp_path / 'away')
    git(login, 'worktree', 'add', '-q', other, '-b', 'other')
    os.rename(other, away)
    source = os.path.join(login, 'src', 'login.py')
    os.utime(source, (time.time() + 60, time.time() + 60))
    before = _bytes_under(login)
    lines, code = links(login, '--against', 'main')
    assert code == 0 and '1 problem was already on main.' in lines[-2], lines
    assert _bytes_under(login) == before
    os.rename(away, other)
    assert git(other, 'rev-parse', '--abbrev-ref', 'HEAD').strip() == 'other'


# purlin: links PROOF-44
@pytest.mark.skipif(os.name == 'nt', reason='the logging git is a sh script')
def test_with_no_problem_the_merge_base_is_not_read(branched, tmp_path):
    lines, code, words = _logged(branched, tmp_path, '--against', 'main')
    assert code == 0, lines
    assert 'merge-base' in words
    assert not {'read-tree', 'cat-file', 'worktree'} & set(words), words


# purlin: links PROOF-45
def test_a_merge_base_that_cannot_be_read_is_said_so(login):
    _bad_on_main(login)
    sha = git(login, 'rev-parse', 'main:' + TESTS).strip()
    path = os.path.join(login, '.git', 'objects', sha[:2], sha[2:])
    os.chmod(path, 0o644)
    os.remove(path)
    lines, code = links(login, '--against', 'main')
    assert lines[0] == (
        'main: merge base not read. The problems named here may be older '
        'than this branch. Run git fsck to see what is missing.'), lines
    assert lines[1].startswith('login PROOF-99: test comment to correct.')
    assert lines[2:] == ['Links: 1 problem in 1 spec and 3 markers.']
    assert code == 1
