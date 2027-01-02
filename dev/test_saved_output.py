"""What a command prints, held to a saved copy.

Each case runs a command on a small project and compares all it prints with
`dev/fixtures/saved-output/<case>.txt`, in which the system's name reads
`<System>`, a commit `<sha7>`, the project's folder `<folder>` and this
release `<version>`. These are plain tests, tied to no rule: `bash dev/run_tests.sh`
and the workflow `tests.yml` run them. After a deliberate change of the
words, write the copies again and read the difference before you commit it:

    PURLIN_SAVE_OUTPUT=1 python3 -m pytest dev/test_saved_output.py

The two examples of the status skill are held the same way, the skill's own
page being the saved copy: what a reader is shown is what the script prints.
"""

import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time

import pytest

import monorepo_project
import test_ai_helper as helper
import test_covering as covering
import test_drift as drifts
import test_init_scaffold as setup
import test_init_update as upgrade
import test_links as links
import test_renumber as renumber
import test_states as states
import test_summary as sums
import test_upstream as anchors
from mcp_project import (GRADER, OPUS, PROJECT_ROOT, SONNET, Project,
                         _ai_entry, _commit_tests, _entry, _git,
                         _marked_tests, _model, _write, ai_spec,
                         purlin_evidence, spec_with_a_hand_check)
from purlin import summary
from skill_checks import read, skill_path, under_heading

SAVED = os.path.join(PROJECT_ROOT, 'dev', 'fixtures', 'saved-output')
STATUS_PY = os.path.join(PROJECT_ROOT, 'scripts', 'run', 'purlin_status.py')


def made_status(made, *args):
    return subprocess.run(
        [sys.executable, STATUS_PY, '--project-root', made.root] + list(args),
        capture_output=True, encoding='utf-8', cwd=made.root,
        stdin=subprocess.DEVNULL, timeout=180)


def printed(made, *args):
    """What the status script prints for the project `made`."""
    done = made_status(made, *args)
    assert done.returncode == 0, done.stdout + done.stderr
    system = purlin_evidence.os_word(purlin_evidence.host_os())
    return done.stdout.replace(system, '<System>')


# --- `purlin:status <name>`, one spec's page ----------------------------------

# One rule for each thing the page can say of a rule.
RULES = (
    ('A known user with the right password is signed in', ''),
    ('A wrong password signs nobody in, whatever the letter case of the '
     'address, and whether or not the account it names is there', ''),
    ('The page names the address it was given', None),
    ('The reset mail is readable on a phone', ' @manual'),
    ('The reply names the wait', ' @ai(%s, %s)' % (OPUS, SONNET)),
    ('The reply blames nobody',
     ' @ai(%s, runs=24, pass=18) @graded(%s)' % (OPUS, GRADER)),
    ('The reply gives no other address', ' @ai(%s, runs=24, pass=18)' % OPUS),
    ('An account locks after 5 wrong passwords', ''),
    ('A locked account opens again after 15 minutes', ''),
    ('The reply offers a new password', ' @ai(%s, runs=5)' % OPUS),
    ('The reply is one sentence', ' @ai(%s)' % OPUS))


def a_feature():
    made = Project(spec=(
        '# Feature: login\n\n> Scope: src/login.py\n\n## Rules\n\n'
        + ''.join('- RULE-%d: %s\n' % (number, rule)
                  for number, (rule, _tag) in enumerate(RULES, 1))
        + '\n## Proof\n\n'
        + ''.join('- PROOF-%d (RULE-%d): Case %d is as the rule says%s\n'
                  % (number, number, number, tag)
                  for number, (_rule, tag) in enumerate(RULES, 1)
                  if tag is not None)))
    _write(os.path.join(made.root, 'tests', 'test_login.py'),
           _marked_tests('PROOF-1', 'PROOF-2', 'RULE-3', 'PROOF-5', 'PROOF-6',
                         'PROOF-7', 'PROOF-9', 'PROOF-10', 'PROOF-11')
           + '# purlin: login PROOF-1\ndef test_proof_1_again():\n    pass\n')
    _git(made.root, 'add', '-A')
    _git(made.root, 'commit', '-q', '-m', 'test(login): marked tests')
    # No model answered in the second run of `RULE-11`'s proof.
    unanswered = _model(OPUS, 'pass', 'fail', 'pass')
    for key in ('output', 'made'):
        del unanswered['runs'][1][key]
    made.evidence([
        _entry('PROOF-1', 'RULE-1'),
        dict(_entry('PROOF-1', 'RULE-1'), test_name='test_proof_1_again'),
        _entry('PROOF-2', 'RULE-2', status='fail'),
        _entry('RULE-3', 'RULE-3'),
        _ai_entry('PROOF-5', 'RULE-5', _model(OPUS, 'pass', 'pass', 'pass'),
                  status='not run'),
        _ai_entry('PROOF-6', 'RULE-6',
                  _model(OPUS, *['pass'] * 19 + ['fail'] * 5, bar=18,
                         grader=GRADER)),
        _ai_entry('PROOF-7', 'RULE-7',
                  _model(OPUS, *['pass'] * 16 + ['fail'] * 8, bar=18)),
        _entry('PROOF-9', 'RULE-9', status='fail'),
        # Three runs held where five are asked.
        _ai_entry('PROOF-10', 'RULE-10', _model(OPUS, 'pass', 'pass', 'pass'),
                  status='not run'),
        _ai_entry('PROOF-11', 'RULE-11', unanswered)])
    # The tool's words are kept for PROOF-2's test and not for PROOF-9's.
    _hold(made, 'PROOF-2', reported={
        'cases': [{'name': 'test_proof_2', 'class': 'tests.test_login',
                   'outcome': 'fail', 'duration': 0.01,
                   'text': 'AssertionError: signed in as %s\nsecond line'
                           % ('ada' * 80)}],
        'report': {'file': '.purlin/runtime/reports/pytest.xml',
                   'sha256': 'a' * 64}})
    made.audit('RULE-1')
    for entry_id, days in (('PROOF-1', 3), ('RULE-3', 0), ('PROOF-10', 1)):
        taken = (datetime.datetime.now(datetime.timezone.utc)
                 - datetime.timedelta(days=days))
        _hold(made, entry_id, carried={
            'commit': 'a1b2c3d4' * 5,
            'at': taken.strftime('%Y-%m-%dT%H:%M:%SZ'),
            'machine': 'dana-laptop', 'email': 'dana@example.com'})
    return made


def _hold(made, entry_id, **fields):
    """Add `fields` to what `login`'s evidence holds for one proof or rule."""
    path = os.path.join(made.root, '.purlin', 'evidence', 'local',
                        'login.json')
    with open(path, encoding='utf-8') as handle:
        data = json.load(handle)
    for section in data['platforms'].values():
        for entry in section['proofs']:
            if entry['id'] == entry_id:
                entry.update(fields)
    _write(path, json.dumps(data, indent=2, sort_keys=True))


def an_anchor():
    made = Project(spec=None)
    made.spec('# Anchor: security\n\n## Rules\n\n- RULE-1: No eval anywhere\n'
              '\n## Proof\n\n- PROOF-1 (RULE-1): A search for eval( finds '
              'none\n', name='security', category='_anchors')
    return made


def the_skills_example():
    """`RULE-1` passed and strong, `RULE-2` with no test, and `RULE-3` a hand
    check."""
    made = Project(spec=spec_with_a_hand_check(3))
    _commit_tests(made, 'PROOF-1')
    made.evidence([_entry('PROOF-1', 'RULE-1')])
    made.audit('RULE-1')
    return made


def the_skills_ai_example():
    """An AI proof on two models: passed on the first, not run on the
    second."""
    made = Project(spec=ai_spec('@ai(%s, %s)' % (OPUS, SONNET)))
    _commit_tests(made, 'PROOF-1', 'PROOF-2')
    made.evidence([_entry('PROOF-1', 'RULE-1'),
                   _ai_entry('PROOF-2', 'RULE-2',
                             _model(OPUS, 'pass', 'pass', 'pass'),
                             status='not run')])
    return made


def _page(build, name='login'):
    made = build()
    try:
        return printed(made, '--spec', name)
    finally:
        made.close()


def status_spec_mistakes(folder):
    """Two lines under `## Proof` that cannot be read: one tag before the
    rule ids, and one line of another form."""
    made = Project(spec=(
        '# Feature: login\n\n## Rules\n\n- RULE-1: A wrong password signs '
        'nobody in\n\n## Proof\n\n- PROOF-1 (RULE-1): Sign in; it is refused\n'
        '- PROOF-7 @manual (RULE-1): A rejection message for an aged sample '
        'is clear to a technician\n- PROOF-8: no rule named\n'))
    try:
        done = made_status(made, '--spec', 'login')
        return '%s\nexit %d\n' % (done.stdout, done.returncode)
    finally:
        made.close()


# --- `purlin:init` and `purlin:init --update` ---------------------------------

def _settled(text, root):
    """`text` without what differs from one run to the next."""
    for sha in _git(root, 'log', '--format=%h').stdout.split():
        text = text.replace(sha, '<sha7>')
    text = text.replace(os.path.realpath(root), '<folder>')
    return text.replace(root, '<folder>').replace(upgrade.VERSION, '<version>')


def _updated(root, *flags, answers=''):
    """What the update prints for the project at `root`, each line it is
    answered on included."""
    done = upgrade._piped(root, answers, *flags)
    assert done.returncode == 0, done.stdout + done.stderr
    return _settled(done.stdout + done.stderr, root)


def _holding(root, files):
    """The project at `root` with `files` committed in it."""
    for rel, text in files.items():
        _write(os.path.join(root, *rel.split('/')), text)
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', 'the files of this case')
    return root


def setup_below(folder):
    """A project below the root set up from the root, then again from its own
    folder: the last lines name it in the first alone."""
    made = setup.Project()
    try:
        made.run()
        code, out, err = setup.from_the_root(
            made, '--project', 'components/a', '--yes')
        assert code == 0, out + err
        again, _config = setup.set_up_below(made, 'components/a')
        return _settled(out + err + '\n' + again, made.root)
    finally:
        made.close()


# One test file with a marker 0.9.5 read for a whole module, which the update
# leaves for the owner.
MODULE_WIDE = ('import pytest\n\n'
               'pytestmark = pytest.mark.proof("login", "PROOF-3", "RULE-3")\n')
NOTES = 'Run purlin:verify.\n'


def running_vitest(folder, scripts):
    """The sample 0.9.5 project with these `package.json` scripts."""
    root = upgrade._project(folder, upgrade.V095)
    upgrade._set_config(root, test_framework='vitest')
    return _holding(root, {'package.json': json.dumps({
        'name': 'studio', 'scripts': scripts,
        'devDependencies': {'vitest': '^3.0.0'}}, indent=2) + '\n'})


def update_not_applied(folder):
    """Nothing answered, for a project whose scripts run vitest whole and in
    part; then the command proposed alone, where the one script runs it in
    part, and where its options leave no test out."""
    shown = _updated(running_vitest(folder / 'whole', {
        'test': 'vitest run --project unit',
        'test:integration': 'vitest run --project integration',
        'test:all': 'vitest run'}))
    for name, script in (('part', 'vitest run --project unit'),
                         ('options', 'vitest run --coverage --reporter=dot')):
        lines = _updated(running_vitest(folder / name, {'test': script}))
        shown += '\n' + re.search(
            r'^ {6}vitest: .*\n(?: {8}.*\n)*', lines, re.M).group(0)
    return shown


def update_applied(folder):
    """Every migration applied, one marker left for the owner, and the log
    that holds each file's own line."""
    keys = upgrade.KEYS_PY_OLD.replace('"piano"', '"login"')
    root = _holding(upgrade._project(folder, upgrade.V095), {
        'tests/test_login.py': upgrade.OLD_PYTEST,
        'tests/test_keys.py': keys, 'tests/test_more.py': keys,
        'tests/test_module.py': MODULE_WIDE,
        'CLAUDE.md': upgrade.AGENT_MD_OLD,
        '.claude/hooks/check.sh': upgrade.CHECK_SH})
    shown = _updated(root, '--yes')
    return shown + '\nupdate.log\n\n' + _settled(
        upgrade._read(root, upgrade.LOG), root)


def update_some_applied(folder):
    return _updated(upgrade._project(folder, upgrade.V095),
                    '--apply', 'evidence')


def update_leaves_files(folder):
    """The files that instruct an agent before the others, each group the
    most lines first."""
    return _updated(_holding(upgrade._project(folder, upgrade.V095), {
        'notes/a.md': NOTES * 9, 'notes/b.md': NOTES * 7,
        '.claude/commands/ship.md': NOTES * 3,
        '.claude/RESUME.md': NOTES * 2,
        'AGENTS.md': NOTES * 2, 'CLAUDE.md': NOTES}), '--yes')


def update_restores(folder):
    """A project this release set up: both files restored, then one of two,
    then files that were there and read otherwise."""
    both = upgrade._fresh(folder / 'both')
    one = upgrade._fresh(folder / 'one')
    other = upgrade._fresh(folder / 'other')
    upgrade._set_config(other, version='0.0.1')
    _holding(other, {'.claude/rules/purlin.md': 'Other words.\n'})
    return '\n'.join((_updated(both, '--yes'), _updated(one, answers='n\ny\n'),
                      _updated(other, '--yes')))


# --- `purlin:status --covering` ------------------------------------------------

def status_covering(folder):
    """The rules of a file two specs and an anchor cover, a file none does,
    and a file of a project below."""
    root = covering.four_specs(folder)
    shown = [covering._ask(root, 'other/x.py')]
    monorepo_project.write(root, 'specs/_anchors/house.md',
                           covering._spec('house', '', kind='Anchor'))
    shown.insert(0, covering._ask(root, 'src/login.py'))
    above = monorepo_project.Monorepo(str(folder / 'above'))
    try:
        shown.append(covering._ask(above.top, 'components/a/src/alpha.py'))
    finally:
        above.close()
    return '\n'.join('\n'.join(lines) + '\n' for lines in shown)


# --- `purlin:status --links` ---------------------------------------------------

def _linked(root, *more):
    lines, code = links.links(root, *more)
    return '%s\nexit %d\n' % ('\n'.join(lines), code)


def status_links(folder):
    """Every project of a repository with nothing wrong, then with a test of
    the root naming a spec of the project below."""
    made = monorepo_project.Monorepo(str(folder / 'lab'), projects=[''])
    try:
        made.add_project('billing', 'billing', 'invoice')
        made.commit('chore: billing')
        shown = _linked(made.top, '--all-projects')
        made.write('', 'tests/test_x.py',
                   '# purlin: invoice PROOF-1\ndef test_x():\n    pass\n')
        return shown + '\n' + _linked(made.top, '--all-projects')
    finally:
        made.close()


def status_links_against(folder):
    """A branch compared with one last fetched three days ago, holding a
    problem that one already held."""
    above = links.projects_project.login(str(folder / 'above' / 'login'))
    links._bad_marker(above, 'PROOF-99')
    links.commit(above, 'test(login): bad')
    clone = str(folder / 'clone')
    links.git(str(folder), 'clone', '-q', above, clone)
    when = int(time.time()) - 3 * 86400 - 60
    _update_ref(clone, when, '--create-reflog', '-m', 'fetch',
                'refs/remotes/origin/main',
                links.git(clone, 'rev-parse', 'origin/main').strip())
    fetched = os.path.join(clone, '.git', 'FETCH_HEAD')
    _write(fetched, '')
    os.utime(fetched, (when, when))
    return _linked(clone, '--against', 'origin/main')


def _update_ref(root, when, *args):
    subprocess.run(['git', 'update-ref'] + list(args), cwd=root, check=True,
                   env=dict(os.environ, GIT_COMMITTER_DATE='@%d +0000' % when))


# --- `purlin:drift` -------------------------------------------------------------

def _drifted(root):
    lines = drifts._view(drifts._report(root))['lines']
    return re.sub(r'\d+ (second|minute)s? ago', '<n> seconds ago',
                  _settled('\n'.join(lines) + '\n', root))


PROOFS = {'PROOF-1': 'An age of 150 minutes', 'PROOF-2': 'Two',
          'PROOF-3': 'Three', 'PROOF-4': 'Four'}


def drift_after_a_pull(folder):
    """A pull that adds two proofs, rewords one in part and one whole and
    moves a third; then a merge that left one number twice, of a branch last
    fetched three days ago."""
    _up, pulled, _before = drifts._pulled(
        folder, {'specs/auth/login.md': drifts._login_with(PROOFS)},
        [{'specs/auth/login.md': drifts._login_with(dict(
            PROOFS, **{'PROOF-1': 'An age of 90 minutes', 'PROOF-2': 'Deux',
                       'PROOF-4': 'Another four', 'PROOF-5': 'Five',
                       'PROOF-6': 'Four', 'PROOF-7': 'Seven'}))}])
    shown = _drifted(pulled)
    (folder / 'merged').mkdir()
    merged = drifts._merged_twice(folder / 'merged')
    ref = 'refs/remotes/origin/main'
    fetched = drifts._sha(merged, ref)
    when = int(time.time()) - 3 * 86400 - 60
    # Git logs a ref's update only when its value moves.
    for sha in (drifts._sha(merged, fetched + '^'), fetched):
        _update_ref(merged, when, '-m', 'fetch: long ago', ref, sha)
    return shown + '\n' + _drifted(merged)


# --- `purlin:anchor sync --check` ----------------------------------------------

def anchor_check(folder):
    """One anchor behind its source, one with no pin and one whose source is
    gone. Git's own words on that one hold the folder, so they are left out."""
    made = anchors.a_workspace(folder)
    for name in ('no_eval', 'no_secrets'):
        anchors._add(made, name, 'specs/%s.md' % name)
    gone = anchors.upstream.anchor_path(made.root, 'no_secrets')
    text = read(gone).replace('policies.git', 'gone.git')
    anchors._write(gone, text)
    anchors._write(
        anchors.upstream.anchor_path(made.root, 'loose'),
        anchors.ANCHOR_V1.replace('no_eval', 'loose', 1).replace(
            '> Type: security', '> Type: security\n> Source: %s specs/no_eval.md'
            % made.anchor_repo))
    new = anchors._advance(made)
    code, shown = anchors._cli(made, ['sync', '--check'])
    for sha in (made.first_sha, new):
        shown = shown.replace(sha[:7], '<sha7>')
    return '%s\nexit %d\n' % (
        re.sub(r'gave ".*?"', 'gave "<what git said>"', shown), code)


# --- `scripts/spec/renumber.py` ------------------------------------------------

def renumber_plan(folder):
    """A plan where 18 lines of a guide and 5 test comments of another branch
    name the number that moves: 20 are named and the rest counted."""
    root = renumber._branches(folder, renumber.A_9, renumber.B_9)
    renumber._commit(root, {renumber.GUIDE: 'See login RULE-9.\n' * 18})
    renumber._on(root, 'stacked', 'feature', {
        'tests/test_%d.py' % n: renumber._marker('RULE-9') for n in range(5)})
    code, lines = renumber._run(root, '--all', '--against', 'main', '--dry-run')
    return '\n'.join(lines) + '\n\nexit %d\n' % code


# --- `scripts/ai/purlin_ai.py run`, no answer -----------------------------------

def ai_helper_no_answer(folder):
    """A model the program does not know, a login that expired and an option
    the program does not take: what the helper prints, and what it records."""
    shown = ''
    for name, answer in (
            ('model', helper.fake.answer(
                "There's an issue with the selected model (claude-nope). It "
                "may not exist or you may not have access to it.",
                error=True, exit_code=1)),
            ('login', helper.fake.answer(
                'Invalid API key · Please run /login', error=True)),
            ('option', helper.fake.answer(raw='', exit_code=1, stderr=(
                "error: unknown option '--plugin-dir'\nTry --help.\n")))):
        (folder / name).mkdir()
        made = helper.Made(folder / name)
        made.answers(answer)
        done = made.prompt() if name == 'model' else made.session()
        shown += '%s%s\nexit %d\nwhy: %s\n\n' % (
            done.stdout, done.stderr, done.returncode,
            helper.record_of(made.out)['why'])
    return shown


# --- `purlin:status`, one project ----------------------------------------------

def _spec(name, rules, kind='Feature', meta=''):
    """A spec of `rules`, each `(rule, the tag of its proof, None for no
    proof)`."""
    numbered = list(enumerate(rules, 1))
    return ('# %s: %s\n\n%s\n## Rules\n\n' % (kind, name, meta)
            + ''.join('- RULE-%d: %s\n' % (number, rule)
                      for number, (rule, _tag) in numbered)
            + '\n## Proof\n\n'
            + ''.join('- PROOF-%d (RULE-%d): Case %d is as the rule says%s\n'
                      % (number, number, number, tag)
                      for number, (_rule, tag) in numbered if tag is not None))


def _told(made, *args):
    """What the status prints for `made`, its name, its commits and its
    folder put in words."""
    shown = _settled(printed(made, *args), made.root)
    return shown.replace(os.path.basename(made.root), '<project>')


def _committed(made, message, files=()):
    for rel, text in dict(files).items():
        _write(os.path.join(made.root, *rel.split('/')), text)
    _git(made.root, 'add', '-A')
    _git(made.root, 'commit', '-q', '-m', message)


def _page_data(made):
    return states._dashboard_data(made.root)


# One rule for each word a passed cell and a strong cell can read.
WORK = (
    ('A known user is signed in', None),
    ('A wrong password signs nobody in', ''),
    ('A file lock is let go', ''),
    ('The reset mail names the address', ''),
    ('A session ends after 15 minutes', ''),
    ('A path with a backslash is read', ' @env(windows)'),
    ('The list of sessions is complete', ''),
    ('The mail is readable on a phone', ' @manual'),
    ('A thousand sign-ins leave no session behind', ' @slow'),
    ('The reply names the wait', ' @ai(%s, %s)' % (OPUS, SONNET)),
    ('The reply blames nobody', ' @ai(%s) @graded(%s)' % (OPUS, GRADER)))


def _policies(folder):
    """A git repository of two commits holding an anchor's rules: the sha
    before the last and the last."""
    os.makedirs(folder)
    _git(folder, 'init', '-q')
    _git(folder, 'config', 'user.email', 'dev@example.com')
    _git(folder, 'config', 'user.name', 'Dev')
    shas = []
    for text in ('# Anchor: policy\n', '# Anchor: policy\n\nv2\n'):
        _write(os.path.join(folder, 'policy.md'), text)
        _git(folder, 'add', '-A')
        _git(folder, 'commit', '-q', '-m', 'the policy')
        shas.append(_git(folder, 'rev-parse', 'HEAD').stdout.strip())
    return shas


def status_work_left(folder):
    """Work of every kind, an anchor out of date with a rule checked by hand,
    an anchor behind its source, a model that gave no answer, and two numbers
    the branch this one joins took too."""
    source = str(folder / 'policy-source')
    old, new = _policies(source)
    login = _spec('login', WORK, meta='> Scope: src/login.py, src/gone.py\n')
    made = Project(spec=login)
    try:
        made.spec(_spec('security', (
            ('No eval anywhere', ''), ('No key in a file', ''),
            ('The policy is on the wall', ' @manual')), 'Anchor'),
            name='security', category='_anchors')
        made.spec(_spec('policy', (('Every answer is JSON', ''),), 'Anchor',
                        '> Source: %s\n> Pinned: %s\n' % (source, old)),
                  name='policy', category='_anchors')
        made.spec(_spec('export', (('An export is a CSV file', ''),
                                   ('An empty export has a header', '')),
                        meta='> Scope: src/export.py\n')
                  + '- PROOF-2 (RULE-1): Case 2 again\n', name='export')
        proofs = [2, 3, 5, 6, 7, 9, 10, 11]
        _committed(made, 'feat: the code and its tests', {
            'src/export.py': 'ROWS = 1\n',
            'tests/test_login.py': _marked_tests(
                'RULE-1', *['PROOF-%d' % number for number in proofs])
            + _marked_tests('PROOF-40')})
        for name, count in (('security', 2), ('export', 2), ('policy', 1)):
            states._all_passing(made, name, count)
        # Later a proof is reworded and, on the branch this one joins, two
        # numbers are taken that this branch adds after it.
        base = made.head()
        taken = login.replace('\n\n## Proof', '\n- RULE-12: Theirs\n\n## Proof')
        made.spec(taken + '- PROOF-12 (RULE-12): Theirs\n')
        _committed(made, 'spec(login): theirs')
        _git(made.root, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        _git(made.root, 'reset', '-q', '--hard', base)
        made.spec(login.replace(
            '\n\n## Proof', '\n- RULE-12: Ours\n\n## Proof').replace(
            'Case 7 is as', 'Case seven is as')
            + '- PROOF-12 (RULE-12): Ours @env(windows)\n')
        _committed(made, 'spec(login): ours', {
            'src/login.py': 'def login():\n    return 201\n'})
        # No model answered the second one; RULE-3 fails on another system.
        silent = dict(_model(SONNET, 'not run'), passed=0)
        silent['runs'][0]['why'] = 'The login expired.'
        made.evidence([_entry('PROOF-3', 'RULE-3', status='fail')],
                      ci=True, os_name='linux'
                      if purlin_evidence.host_os() != 'linux' else 'macos')
        made.evidence([
            _entry('RULE-1', 'RULE-1'),
            _entry('PROOF-2', 'RULE-2', status='fail'),
            _entry('PROOF-3', 'RULE-3'),
            _entry('PROOF-5', 'RULE-5', status='not run'),
            _entry('PROOF-6', 'RULE-6', status='not run'),
            _entry('PROOF-7', 'RULE-7'),
            _entry('PROOF-9', 'RULE-9', status='not run'),
            _ai_entry('PROOF-10', 'RULE-10',
                      _model(OPUS, 'pass', 'pass', 'pass'), silent,
                      status='not run'),
            _ai_entry('PROOF-11', 'RULE-11', _model(
                OPUS, 'pass', 'pass', 'pass', grader=GRADER))])
        made.audit('RULE-7', observations=['The test reads the status alone.'])
        shown = _told(made)
        for sha, word in ((old, '<old7>'), (new, '<new7>')):
            shown = shown.replace(sha[:7], word)
        return shown.replace(
            {'macos': 'Linux/Unix', 'linux': 'macOS'}.get(
                purlin_evidence.host_os(), 'Linux/Unix'), '<Other system>')
    finally:
        made.close()


def status_met(folder):
    """A project met and not signed, with an audit, a graded rule, a rule at
    a pass bar and one checked by hand, whose page git does not ignore; then
    results written and not committed, and then the code changed."""
    rules = (('A known user is signed in', ''),
             ('A wrong password signs nobody in', ''),
             ('The reply blames nobody', ' @ai(%s) @graded(%s)'
              % (OPUS, GRADER)),
             ('The reply gives no address', ' @ai(%s, runs=3, pass=2)' % OPUS),
             ('The mail is readable on a phone', ' @manual'))
    made = Project(spec=_spec('login', rules, meta='> Scope: src/login.py\n'))
    try:
        made.spec(_spec('security', (('No eval anywhere', ''),
                                     ('No key in a file', '')), 'Anchor'),
                  name='security', category='_anchors')
        _committed(made, 'test(login): marked tests', {
            '.gitignore': '.purlin/runtime/\n',
            'tests/test_login.py': _marked_tests(
                *['PROOF-%d' % number for number in range(1, 5)])})
        entries = [
            _entry('PROOF-1', 'RULE-1'), _entry('PROOF-2', 'RULE-2'),
            _ai_entry('PROOF-3', 'RULE-3', _model(
                OPUS, 'pass', 'pass', 'pass', grader=GRADER)),
            _ai_entry('PROOF-4', 'RULE-4', _model(
                OPUS, 'pass', 'pass', 'fail', bar=2))]
        made.evidence(entries)
        states._all_passing(made, 'security', 2)
        made.audit('RULE-1')
        for rule_id in ('RULE-1', 'RULE-2'):
            made.audit(rule_id, feature='security', word='spot-checked')
        _committed(made, 'purlin: audit')
        shown = _told(made)
        for name in ('login', 'security'):
            path = os.path.join(made.root, '.purlin', 'evidence', 'local',
                                name + '.json')
            _write(path, read(path) + '\n')
        shown += '\n' + _told(made)
        _committed(made, 'feat(login): 201', {
            'src/login.py': 'def login():\n    return 201\n'})
        return shown + '\n' + _told(made)
    finally:
        made.close()


def status_sentences(folder):
    """The sentence over the rules, one line for each of its forms."""
    rule = sums.rule

    def barred(passed='passed'):
        made = rule(passed, strong='not audited' if passed == 'passed'
                    else None)
        made['proofs'][0]['bar'] = 18
        return made

    def graded(strong='not audited'):
        return rule('graded', strong=strong)

    def anchor(*rules):
        return sums.feature(list(rules), name='security', anchor=True)
    strong, weak = rule(strong='strong'), rule(strong='weak')
    spot = rule(strong='spot-checked')
    hand = rule('checked at sign-off', strong='checked at sign-off',
                manual=True)
    cases = (
        [sums.feature([rule()])],
        [sums.feature([rule()]), sums.feature([rule('failed')], name='b')],
        [sums.feature([rule()] * 9 + [hand])],
        [sums.feature([strong] * 9 + [hand])],
        [sums.feature([hand] * 2)],
        [sums.feature([graded()])],
        [sums.feature([rule()] * 7 + [graded()] * 2 + [hand])],
        [sums.feature([graded(strong='strong')] + [strong] * 33 + [weak] * 4
                      + [spot] * 2)],
        [sums.feature([strong, rule(strong='out of date'), rule()])],
        [sums.feature([strong] * 2 + [weak]), anchor(*[spot] * 8)],
        [anchor(*[spot] * 7 + [weak])],
        [sums.feature([barred()])],
        [sums.feature([barred(), rule()])],
        [sums.feature([barred('failed'), rule()])],
        [sums.feature([rule()] * 32 + [barred()] * 2 + [graded()] * 6)])
    return ''.join(sums.payload(features)['summary']['sentence'] + '\n'
                   for features in cases)


def status_last_line(folder):
    """The line a status that is met ends on, beside what `purlin:sign` says
    of the same results."""
    here = purlin_evidence.os_word(purlin_evidence.host_os())
    command = {'command': '0' * 64}
    note = {'notes.txt': 'a note\n'}
    timed, untimed = ({'at': '2026-09-12T12:00:00Z'}, {'at': ''})

    def of(what, section=(), given=None, files=(), ci=False):
        made = Project()
        try:
            made.evidence(sums.PASSING, ci=ci, commit_it=False)
            path, data, held = sums._local_section(
                made, 'ci' if ci else 'local')
            held.update(section)
            for entry in held['proofs'] if given else ():
                held['email'] = 'dev@example.com'
                entry['from_report'] = given
                entry['reported'] = {'cases': [], 'report': {
                    'file': 'out/core.xml', 'sha256': 'a' * 64}}
            _write(path, json.dumps(data, indent=2, sort_keys=True))
            _committed(made, 'purlin: evidence')
            if files:
                _committed(made, 'chore: later', files)
            lines = sums._status(made)
            refused = _settled(sums._refusal(made), made.root)
        finally:
            made.close()
        return '%s\n  %s\n  %s\n  %s\n' % (
            what, lines[1], lines[-1], refused or 'The sign-off is taken.')
    shown = ''.join((
        of('the results stand for this code'),
        of('a commit came after them', files=note),
        of('files were uncommitted', {'dirty': True}),
        of('another command took them', command),
        of('another command, then a commit', command, files=note),
        of('a report that says when', given=timed),
        of('a report that says when, elsewhere', given=timed, ci=True),
        of('a report that does not say when', given=untimed),
        of('a report that does not say when, elsewhere', given=untimed,
           ci=True)))
    return shown.replace(here, '<System>')


OLD_MARK = ('\n\n@pytest.mark.proof("login", "PROOF-2b"%s)\n'
            'def test_denied_%02d():\n    assert True\n')


def status_old_markers(folder):
    """23 tests under a marker of Purlin 0.9.5, one of them naming no rule
    and one a title joined over two lines; then one test. After each, the
    last warning of the dashboard's data."""
    shown = ''
    for files in (
            {'tests/test_login.py': 'import pytest\n' + ''.join(
                OLD_MARK % ('' if number == 2 else ', "RULE-2"', number)
                for number in range(1, 23)),
             'tests/login.test.ts':
                "import { test } from 'vitest';\n"
                "// purlin: login PROOF-1\n"
                "test('signs in', () => {});\n"
                "test('signs in again '\n"
                "  + '[proof:login:PROOF-1b:RULE-1:unit]', () => {});\n"},
            {'tests/test_login.py': 'import pytest\n'
                                    + OLD_MARK % (', "RULE-2"', 1)}):
        made = Project()
        try:
            _committed(made, 'test: old tests', files)
            shown += _told(made) + '\nIn the dashboard: %s\n\n' % (
                _page_data(made)['warnings'][-1])
            made.evidence(sums.PASSING)
            shown += printed(made).splitlines()[-1] + '\n\n'
        finally:
            made.close()
    return shown


def status_warnings(folder):
    """Specs, settings and anchors with something wrong: three or more lines
    of one kind fold into one, and `purlin:status <name>` prints each whole."""
    unread = '> Requires: api\n'
    made = Project(spec=_spec('login', (('A user signs in', ''),),
                              meta=unread + '> Scope: src/login.py\n'),
                   extra_config={'color': 'blue'})
    try:
        for name, meta in (
                ('alpha', unread + '> Scope: a.py, b.py, c.py\n'),
                ('beta', unread + '> Scope: src/beta.py\n'),
                ('delta', unread)):
            made.spec(_spec(name, (('It works', ''),), meta=meta), name=name)
        # Read from a path of a fixed length, so the cut falls at one place.
        for name, source in (('far', '/nowhere/' + 'x' * 90),
                             ('refused', '--upload-pack=/bin/echo')):
            made.spec(_spec(name, (('Every answer is JSON', ''),), 'Anchor',
                            '> Source: %s\n> Pinned: abc1234\n' % source),
                      name=name, category='_anchors')
        _committed(made, 'spec: the specs')
        made.spec(read(os.path.join(made.root, 'specs', 'auth', 'login.md'))
                  .replace('## Proof', '- RULE-1: A user signs in again\n'
                                       '- No number here\n\n## Proof'))
        shown = _told(made) + '\n' + made_status(made, '--spec', 'login').stdout
        data = _page_data(made)
        for tone in ('information', 'warnings'):
            shown += '\nThe dashboard\'s %s\n%s' % (
                tone, _settled(''.join('  %s\n' % line
                                       for line in data[tone]), made.root))
    finally:
        made.close()
    made = Project(spec=_spec('login', (('A user signs in', ''),),
                              meta=unread))
    try:
        made.spec(_spec('alpha', (('It works', ''),), meta=unread),
                  name='alpha')
        _committed(made, 'spec: two')
        shown += '\n' + _told(made)
        _git(made.root, 'rm', '-q', '-r', 'specs')
        shown += '\n' + _told(made)
        _write(os.path.join(made.root, '.purlin', 'config.json'),
               '{"version": "0.10.0",')
        return shown + '\n' + made_status(made).stdout
    finally:
        made.close()


# What a proof said when its test was committed, and what it says now.
REWORDED = (
    ('The package holds exactly the sixteen keys the rule names',
     'The package holds exactly the seventeen keys the rule names'),
    ('A sample taken 90 minutes ago reads 90',
     'A sample taken 90 minutes ago reads 90 minutes'),
    ('The export holds a header line and then one line per row',
     'The export holds a line and then one line per row'),
    ('Open the page and read one two three four five six seven eight nine '
     'ten words then stop', 'Open the page and read nothing then stop'),
    ('A', 'B'),
    ('Start %s end' % ' '.join('old%d' % n for n in range(9)),
     'Start %s end' % ' '.join('new%d' % n for n in range(9))))


def status_reworded_proofs(folder):
    """The list of the test comments to correct: each way a proof can be
    reworded, and a comment that names a proof no spec has."""
    def spec(at):
        return ('# Feature: login\n\n> Scope: src/login.py\n\n## Rules\n\n'
                + ''.join('- RULE-%d: Rule %d holds\n' % (n, n)
                          for n in range(1, 7)) + '\n## Proof\n\n'
                + ''.join('- PROOF-%d (RULE-%d): %s\n' % (n, n, texts[at])
                          for n, texts in enumerate(REWORDED, 1)))
    made = Project(spec=spec(0))
    try:
        _commit_tests(made, *['PROOF-%d' % n for n in range(1, 8)])
        made.spec(spec(1))
        _committed(made, 'spec(login): reworded')
        done = subprocess.run(
            [sys.executable, os.path.join(
                PROJECT_ROOT, 'scripts', 'mcp', 'purlin', 'wording.py'),
             '--project-root', made.root], capture_output=True,
            encoding='utf-8', stdin=subprocess.DEVNULL)
        assert done.returncode == 0, done.stderr
        return _settled(done.stdout, made.root) + '\n' + _told(made)
    finally:
        made.close()


# --- `purlin:status`, several projects -------------------------------------------

def status_projects(folder):
    """The root and two children, one child that added a number the branch it
    joins took; a child whose parent this checkout leaves out; the root with
    no spec of its own, as the projects below it are run; and a rule of the
    root's anchor out of date in one child, in both and in the root."""
    made = monorepo_project.Monorepo(str(folder / 'lab'))

    def told(rel='', *args, root=None):
        done = subprocess.run(
            [sys.executable, STATUS_PY, '--project-root',
             root or made.path(rel)] + list(args), capture_output=True,
            encoding='utf-8', stdin=subprocess.DEVNULL, timeout=180)
        assert done.returncode == 0, done.stdout + done.stderr
        return _settled(done.stdout, made.top) + '\n'

    def copied(name):
        one = monorepo_project.Monorepo.__new__(monorepo_project.Monorepo)
        one.top, one._made = str(folder / name / 'lab'), False
        shutil.copytree(made.top, one.top, symlinks=True)
        return one
    for rel in ('components/a', 'components/b', 'components/b/sub'):
        made.write(rel, '.gitignore', monorepo_project.suites.ignored())
    made.commit('chore: each child ignores what its runs write')
    for rel in ('components/b/sub', 'components/a', ''):
        made.evidence(rel, commit=True)
    shown = told() + told('components/a') + told('components/b/sub')
    clone = str(folder / 'clone')
    monorepo_project.git(str(folder), 'clone', '-q', '--no-checkout',
                         made.top, clone)
    monorepo_project.git(clone, 'sparse-checkout', 'set', 'components/a')
    monorepo_project.git(clone, 'checkout', '-q', 'main')
    shown += told(root=os.path.join(clone, 'components', 'a'))

    built, made = made, copied('number')
    spec, base = 'specs/core/alpha.md', read(
        made.path('components/a', 'specs/core/alpha.md'))
    head = monorepo_project.git(made.top, 'rev-parse', 'HEAD').strip()

    def added(words):
        made.write('components/a', spec, base.replace(
            '\n\n## Proof', '\n- RULE-3: %s\n\n## Proof' % words))
        made.write('components/a', 'tests/test_three.py',
                   '# purlin: alpha RULE-3\ndef test_three():\n    pass\n')
        made.commit('spec(alpha): ' + words)
        return monorepo_project.git(made.top, 'rev-parse', 'HEAD').strip()
    theirs = added('Theirs')
    monorepo_project.git(made.top, 'reset', '-q', '--hard', head)
    added('Ours')
    made.evidence('components/a', commit=True)
    # Fetched after the run, which would have moved the number itself.
    monorepo_project.git(made.top, 'update-ref', 'refs/remotes/origin/main',
                         theirs)
    shown += told() + told('components/a')

    made = built
    made = copied('bare')
    for path in ('specs', 'tests', 'src', '.purlin/evidence/local'):
        made.remove('', path)
    made.commit('chore: the root holds no spec')
    shown += told()
    made.evidence('components/b', commit=True)
    shown += told()
    for name in ('c', 'd'):
        made.write('components/' + name, '.purlin/config.json', json.dumps(
            monorepo_project.config(name), indent=2) + '\n')
    made.write('components/c', 'src/c.py', 'def one():\n    return 1\n')
    made.commit('chore: set up c and d')
    shown += told()

    made = built
    for rel, name in (('components/a', 'alpha'), ('components/b', 'beta'),
                      ('', 'integration')):
        made.write(rel, 'src/%s.py' % name,
                   monorepo_project.source(name) + '\n# changed\n')
        made.commit('feat: change ' + name)
        shown += told('', '--spec', 'security')

    signed = {'met': True, 'signoff': {
        'word': 'signed 1.0.0 at abc1234', 'version': '1.0.0',
        'commit': 'abc1234', 'since': 0}}
    unmet = dict(signed, met=False)
    for rows in ([signed] * 2, [signed, dict(signed, signoff={})],
                 [unmet] * 2):
        shown += summary.projects_ending(rows, 'Its own last line.')[1] + '\n'
    return shown


CASES = {'status-work-left': status_work_left,
         'status-met': status_met,
         'status-sentences': status_sentences,
         'status-last-line': status_last_line,
         'status-old-markers': status_old_markers,
         'status-warnings': status_warnings,
         'status-reworded-proofs': status_reworded_proofs,
         'status-projects': status_projects,
         'status-spec-feature': lambda folder: _page(a_feature),
         'status-spec-anchor': lambda folder: _page(an_anchor, 'security'),
         'status-spec-mistakes': status_spec_mistakes,
         'status-covering': status_covering,
         'status-links': status_links,
         'status-links-against': status_links_against,
         'drift-after-a-pull': drift_after_a_pull,
         'anchor-check': anchor_check,
         'renumber-plan': renumber_plan,
         'ai-helper-no-answer': ai_helper_no_answer,
         'init-in-a-project-below': setup_below,
         'init-update-not-applied': update_not_applied,
         'init-update-applied': update_applied,
         'init-update-some-applied': update_some_applied,
         'init-update-leaves-files': update_leaves_files,
         'init-update-restores': update_restores}


@pytest.mark.parametrize('case', sorted(CASES))
def test_a_command_prints_what_its_saved_copy_holds(case, tmp_path):
    path = os.path.join(SAVED, case + '.txt')
    shown = CASES[case](tmp_path)
    if os.environ.get('PURLIN_SAVE_OUTPUT'):
        _write(path, shown)
    with open(path, encoding='utf-8') as handle:
        assert shown == handle.read()


@pytest.mark.parametrize('at, build', [(0, the_skills_example),
                                       (1, the_skills_ai_example)])
def test_the_status_skills_examples_are_what_the_script_prints(at, build):
    blocks = re.findall(
        r'^```(\w*)\n(.*?)^```',
        under_heading(read(skill_path('status')), 'With a name'), re.M | re.S)
    examples = [body for language, body in blocks if not language]
    assert examples[at] == _page(build)
