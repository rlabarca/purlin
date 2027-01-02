"""The dashboard page and the data it holds: which commands write it, and
that nothing else does.

`purlin-report.html` carries its data inside itself. `purlin:status`,
`purlin:test`, `purlin:audit` and `purlin:sign` each write it as they finish,
from the plugin's own page, and nothing runs in the background, so an edit
made with no Purlin command leaves it as it was. Each test drives the real
command against a throwaway project and reads the page back.

A test with no `purlin:` comment above it is a plain test, tied to no rule:
`bash dev/run_tests.sh` and the workflow `tests.yml` run it.

    python3 -m pytest tests/test_report_refresh.py -q
"""

import json
import os
import re
import subprocess
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(TESTS)))
DEV = os.path.join(ROOT, 'dev')
sys.path.insert(0, DEV)
sys.path.insert(0, TESTS)
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'mcp'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'review'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'export'))

import sign as sign_module  # noqa: E402
from purlin import payload as payload_module  # noqa: E402
from purlin import report_data  # noqa: E402
from purlin import status as purlin_status  # noqa: E402
from mcp_project import SPEC, Project  # noqa: E402
from sign_project import signing_project  # noqa: E402
from test_run_script import (_setting_gains_v,  # noqa: E402
                             _touched_project)
from test_purlin_report import browser, build_page  # noqa: E402,F401

OLD_DATA = os.path.join('.purlin', 'report-data.js')
PAGE = 'purlin-report.html'


def _page_text(root):
    with open(os.path.join(str(root), PAGE), encoding='utf-8',
              newline='') as handle:
        return handle.read()


def _data(root):
    """The payload the page holds, or None where there is no page."""
    if not os.path.isfile(os.path.join(str(root), PAGE)):
        return None
    return payload_module.page_data(_page_text(root))


def _outside_data(text):
    """The page with its data script emptied: what the plugin ships."""
    assert payload_module.page_data(text) is not None, 'the page holds no data'
    return payload_module.page_without_data(text)


def _shipped():
    with open(report_data.SHIPPED_PAGE, encoding='utf-8',
              newline='') as handle:
        return handle.read()


def _stamp(root, name=PAGE):
    """A file's bytes and its modification time, to the nanosecond."""
    path = os.path.join(str(root), name)
    with open(path, 'rb') as handle:
        return handle.read(), os.stat(path).st_mtime_ns


def _git(root, *args):
    result = subprocess.run(['git'] + list(args), cwd=str(root),
                            capture_output=True, text=True, encoding='utf-8',
                            check=True)
    return result.stdout.strip()


def _rule_ids(data):
    return [rule['id'] for feature in data['features']
            for rule in feature['rules']]


# purlin: purlin_report PROOF-59
def test_a_sign_off_writes_the_page_naming_the_sign_off(capsys):
    made = signing_project()
    try:
        purlin_status.sync_status(made.root)
        os.remove(os.path.join(made.root, PAGE))
        answers = os.path.join(made.root, '.purlin', 'runtime',
                               'signoff-answers.json')
        os.makedirs(os.path.dirname(answers), exist_ok=True)
        with open(answers, 'w', encoding='utf-8') as handle:
            json.dump({'audit': 'go on', 'stops': {},
                       'sign': 'jane@acme.com'}, handle)
        code = sign_module.main(['--answers', answers, '--version', '1.0.0',
                                 '--project-root', made.root])
        assert code == 0, capsys.readouterr().out
        tagged = _git(made.root, 'rev-list', '-n', '1', 'signed/1.0.0')
        data = _data(made.root)
        assert data is not None, 'purlin:sign wrote no page'
        assert _rule_ids(data) == ['RULE-1', 'RULE-2']
        assert data['met'] is True
        assert data['signoff']['word'] == 'signed 1.0.0 at %s' % tagged[:7], \
            data['signoff']
    finally:
        made.close()


EXTRA_RULE = ('- RULE-3: A locked account reads 423 until fifteen minutes '
              'pass\n')


# purlin: purlin_report PROOF-60
def test_an_edit_with_no_command_leaves_the_page_alone():
    made = Project()
    try:
        purlin_status.sync_status(made.root)
        before = _stamp(made.root)
        assert len(_rule_ids(_data(made.root))) == 2
        spec = os.path.join(made.root, 'specs', 'auth', 'login.md')
        with open(spec, encoding='utf-8') as handle:
            text = handle.read()
        with open(spec, 'w', encoding='utf-8') as handle:
            handle.write(text.replace('\n\n## Proof', '\n' + EXTRA_RULE
                                      + '\n## Proof'))
        with open(os.path.join(made.root, 'src', 'login.py'), 'a',
                  encoding='utf-8') as handle:
            handle.write('# edited\n')
        _git(made.root, 'add', '-A')
        _git(made.root, 'commit', '-q', '-m', 'an edit by hand')
        assert _stamp(made.root) == before
        assert len(_rule_ids(_data(made.root))) == 2
    finally:
        made.close()


# purlin: purlin_report PROOF-61
def test_a_directory_with_no_settings_file_gets_no_page(tmp_path):
    os.makedirs(os.path.join(str(tmp_path), 'specs', 'auth'))
    with open(os.path.join(str(tmp_path), 'specs', 'auth', 'login.md'), 'w',
              encoding='utf-8') as handle:
        handle.write(SPEC)
    assert not os.path.exists(os.path.join(str(tmp_path), '.purlin',
                                           'config.json'))
    purlin_status.sync_status(str(tmp_path))
    assert not os.path.exists(os.path.join(str(tmp_path), PAGE))
    assert os.listdir(str(tmp_path)) == ['specs']


# purlin: purlin_report PROOF-233
def test_the_page_data_names_the_branch_and_the_commit_it_ran_on():
    made = Project()
    try:
        _git(made.root, 'checkout', '-q', '-b', 'feature/login')
        purlin_status.sync_status(made.root)
        data = _data(made.root)
        head = _git(made.root, 'rev-parse', 'HEAD')
        assert data['branch'] == 'feature/login'
        assert len(head) == 40 and len(data['commit']) == 40
        # The commit itself, whole, as git names it: a string of its 40
        # characters, with nothing before, between or after them.
        assert type(data['commit']) is str and data['commit'] == head
        assert _git(made.root, 'rev-parse', data['commit']) == head
    finally:
        made.close()


def _write_page(root, text):
    with open(os.path.join(root, PAGE), 'w', encoding='utf-8',
              newline='') as handle:
        handle.write(text)


def test_status_replaces_an_older_page_with_the_plugins_own(browser,  # noqa: F811
                                                            tmp_path):
    shipped = build_page()
    older = shipped.replace('var SCHEMA = 21;', 'var SCHEMA = 11;')
    assert older != shipped
    made = Project()
    try:
        _write_page(made.root, older)
        purlin_status.sync_status(made.root)
        written = _page_text(made.root)
        assert written != _shipped()
        assert _outside_data(written) == _shipped()
        page = browser.new_page(viewport={'width': 1440, 'height': 1000})
        page.goto('file://' + os.path.join(made.root, PAGE))
        page.wait_for_selector('.topbar', timeout=10000)
        notices = page.eval_on_selector_all(
            '.notice', 'els => els.map(e => e.textContent)')
        boxes = len(page.query_selector_all('.tile'))
        rows = page.eval_on_selector_all(
            '.tr .name .n', 'els => els.map(e => e.textContent.trim())')
        page.close()
        assert not [line for line in notices if 'schema' in line], notices
        assert boxes >= 2 and rows == ['login'], (boxes, rows)
    finally:
        made.close()


def test_each_status_writes_the_page_again_with_the_new_commit(browser):  # noqa: F811
    made = Project()
    try:
        purlin_status.sync_status(made.root)
        first = _data(made.root)
        spec = os.path.join(made.root, 'specs', 'auth', 'login.md')
        with open(spec, 'a', encoding='utf-8') as handle:
            handle.write('\n')
        _git(made.root, 'commit', '-q', '-am', 'a change to a spec')
        head = _git(made.root, 'rev-parse', 'HEAD')
        assert first['commit'] != head
        purlin_status.sync_status(made.root)
        written = _page_text(made.root)
        assert payload_module.page_data(written)['commit'] == head
        assert _outside_data(written) == _shipped()
        # The page as a person opens it names the new commit.
        page = browser.new_page(viewport={'width': 1440, 'height': 1000})
        page.goto('file://' + os.path.join(made.root, PAGE))
        page.wait_for_selector('.topbar .stamp', timeout=10000)
        drawn = page.inner_text('.topbar .stamp').strip()
        page.close()
        branch = _git(made.root, 'rev-parse', '--abbrev-ref', 'HEAD')
        assert drawn.startswith('%s at %s, written ' % (branch, head[:7])), \
            drawn
        assert first['commit'][:7] not in drawn, drawn
    finally:
        made.close()


def test_a_status_removes_the_data_file_an_earlier_version_wrote(browser,  # noqa: F811
                                                               tmp_path):
    made = Project()
    try:
        old = os.path.join(made.root, OLD_DATA)
        os.makedirs(os.path.dirname(old), exist_ok=True)
        with open(old, 'w', encoding='utf-8') as handle:
            handle.write('const PURLIN_DATA = {"written": "by 0.10.0"};\n')
        purlin_status.sync_status(made.root)
        assert not os.path.exists(old)
        page = browser.new_page(viewport={'width': 1440, 'height': 1000})
        page.goto('file://' + os.path.join(made.root, PAGE))
        page.wait_for_selector('.topbar', timeout=10000)
        rows = page.eval_on_selector_all(
            '.tr .name .n', 'els => els.map(e => e.textContent.trim())')
        page.close()
        assert rows == ['login'], rows
    finally:
        made.close()


# ---------------------------------------------------------------------------
# The lines the status prints between its table and its sentence
# ---------------------------------------------------------------------------

def _between(text):
    """The lines a status report prints after its table's closing rule and
    before its summary sentence, the empty ones and each rule's own line
    left out."""
    lines = text.splitlines()
    closing = [index for index, line in enumerate(lines)
               if line.startswith('─')][1]
    sentence = next(index for index, line in enumerate(lines)
                    if index > closing and re.match(r'\d+ rules?\. ', line))
    return [line for line in lines[closing + 1:sentence] if line
            and not re.match(r'\S+ RULE-\d+: .*  (passed|no test)$', line)]


NO_SCOPE_SPEC = SPEC.replace('> Scope: src/login.py\n', '')
NO_FILES = ('login: spec with no scope. Its tests run every time. Run '
            'purlin:spec login to add its > Scope: line.')


# purlin: purlin_report PROOF-198
def test_the_page_data_carries_the_line_for_a_spec_that_names_no_files():
    assert '> Scope:' not in NO_SCOPE_SPEC
    made = Project(spec=NO_SCOPE_SPEC)
    try:
        text = purlin_status.sync_status(made.root)
        assert NO_FILES.startswith('login: spec with no scope. ')
        assert _between(text)[0] == NO_FILES, text
        assert text.count(NO_FILES) == 1, text
        data = _data(made.root)
        assert data['information'] == [NO_FILES], data['information']
    finally:
        made.close()


# purlin: purlin_report PROOF-198
def test_the_page_data_carries_an_anchor_rule_with_nothing_to_check():
    made = Project()
    try:
        made.spec('# Anchor: screens\n\n## Rules\n\n- RULE-1: Every screen in '
                  'the project names its page\n\n## Proof\n\n- PROOF-1 '
                  '(RULE-1): Open each screen and read its title\n',
                  name='screens', category='_anchors')
        _git(made.root, 'add', '-A')
        _git(made.root, 'commit', '-q', '-m', 'anchor(screens): create')
        rel = made.evidence([{'id': 'PROOF-1', 'rule': 'RULE-1',
                              'status': 'pass'}], feature='screens',
                            commit_it=False)
        path = os.path.join(made.root, *rel.split('/'))
        with open(path, encoding='utf-8') as handle:
            file = json.load(handle)
        for section in file['platforms'].values():
            section['proofs'][0].update(result='nothing to check',
                                        reason='this project has no screens')
        with open(path, 'w', encoding='utf-8') as handle:
            json.dump(file, handle)
        line = ('screens RULE-1: nothing to check here. It passes: this '
                'project has no screens.')
        text = purlin_status.sync_status(made.root)
        assert _between(text)[0] == line, text
        assert _data(made.root)['information'] == [line]
    finally:
        made.close()


# purlin: purlin_report PROOF-198
def test_the_page_data_carries_no_line_for_a_changed_tests_setting(tmp_path):
    root, _sha = _touched_project(tmp_path)
    _setting_gains_v(root)
    text = purlin_status.sync_status(str(root))
    assert not [line for line in _between(text)
                if 'tests setting' in line], text
    warnings = _data(root)['warnings']
    assert not [line for line in warnings if 'tests setting' in line], \
        warnings


def _anchor_source(folder):
    """A git repository holding an anchor, with two commits: `(old, new)`."""
    os.makedirs(folder)
    shas = []
    for body in ('v1', 'v2'):
        with open(os.path.join(folder, 'policy.md'), 'w',
                  encoding='utf-8') as handle:
            handle.write('# Anchor: policy\n\n%s\n' % body)
        if not shas:
            _git(folder, 'init', '-q')
            _git(folder, 'config', 'user.email', 'dev@example.com')
            _git(folder, 'config', 'user.name', 'Dev')
        _git(folder, 'add', '-A')
        _git(folder, 'commit', '-q', '-m', body)
        shas.append(_git(folder, 'rev-parse', 'HEAD'))
    return shas


# purlin: purlin_report PROOF-198
def test_the_page_data_carries_an_anchor_whose_pin_is_behind(tmp_path):
    source = str(tmp_path / 'policy-source')
    old, new = _anchor_source(source)
    made = Project()
    try:
        made.spec('# Anchor: policy\n\n> Source: %s\n> Pinned: %s\n\n'
                  '## Rules\n\n- RULE-1: Every answer is JSON\n\n## Proof\n\n'
                  '- PROOF-1 (RULE-1): An answer parses as JSON\n'
                  % (source, old), name='policy', category='_anchors')
        _git(made.root, 'add', '-A')
        _git(made.root, 'commit', '-q', '-m', 'anchor(policy): create')
        line = ('policy: anchor pin behind. The pin %s is behind its source, '
                'now %s. Run purlin:anchor sync policy.' % (old[:7], new[:7]))
        text = purlin_status.sync_status(made.root)
        assert line in _between(text), text
        warnings = _data(made.root)['warnings']
        assert line in warnings, warnings
        assert 'Anchors:' not in warnings, warnings
        # No line reads `Anchors:` with a space after it either, or opens
        # with it: the pin line is all the warnings hold.
        assert [warning for warning in warnings
                if warning.strip().startswith('Anchors')] == [], warnings
        assert warnings == [line], warnings
    finally:
        made.close()


# purlin: purlin_report PROOF-198
def test_the_page_data_carries_the_uncommitted_spec_files_on_one_line():
    made = Project()
    try:
        with open(os.path.join(made.root, 'specs', 'auth', 'login.md'), 'a',
                  encoding='utf-8') as handle:
            handle.write('\n')
        made.spec(SPEC.replace('login', 'logout'), name='logout')
        text = purlin_status.sync_status(made.root)
        between = _between(text)
        line = ('specs/: spec change not committed. M specs/auth/login.md, '
                '?? specs/auth/logout.md. Commit them.')
        assert between.count(line) == 1, text
        warnings = _data(made.root)['warnings']
        assert line in warnings, warnings
    finally:
        made.close()


# purlin: purlin_report PROOF-198
def test_the_page_data_names_no_update_once_the_page_is_replaced():
    made = Project()
    try:
        with open(os.path.join(made.root, '.gitignore'), 'a',
                  encoding='utf-8') as handle:
            handle.write('.purlin/report-data.js\npurlin-report.html\n')
        os.makedirs(os.path.join(made.root, '.purlin', 'evidence'))
        with open(os.path.join(made.root, '.purlin', 'evidence', 'README.md'),
                  'w', encoding='utf-8') as handle:
            handle.write('What a run leaves behind.\n')
        _git(made.root, 'add', '-A')
        _git(made.root, 'commit', '-q', '-m', 'chore: set up')
        _write_page(made.root, 'an older page\n')
        text = purlin_status.sync_status(made.root)
        assert _between(text) == [], text
        data = _data(made.root)
        assert data['warnings'] == [] and data['information'] == [], data
    finally:
        made.close()
