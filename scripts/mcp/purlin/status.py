"""The status report: the two facts, one row per spec, and what is left.

The report opens on three lines, the project and the two facts, which
`scripts/mcp/purlin/summary.py` writes for every surface, then, where the
status wrote the dashboard page, the line that names it:

    Purlin status: examplelab, plugin 0.10.0
    Tests: not met
    Sign-off: signed 0.1.0, 4 commits since
    Dashboard: purlin-report.html (purlin:status --open opens it)

The table is the dashboard's board, rendered as text. Its columns are the
board's columns and its cells are the board's cells, character for character,
because a reader who learns one should not have to learn the other:
`scripts/mcp/purlin/board.py` renders both. A row says how many rules the
spec has, how many proofs it writes and how many of those have no test, and
how many rules pass their tests. Where the project has an anchor, the line
`Anchors` heads the anchors' rows and the line `Specs` every other spec's,
as the dashboard lists anchors above the spec table. Where any rule has an
audit entry, the row adds how many rules the audit found strong. A project is
shown a proof count only where it writes a proof line.

A project with projects below it shows, above that table, one row per
direct child, `Project`, `Tests`, `Sign-off`, `Rules` and `Next`, the rows
with work left first; with more than five, the children met and signed at
their code fold into one line (`project_table`). A child's own table ends on
the anchors it inherits that have work left, under `Anchors from <parent>`,
and the rest fold into one line below it (`inherited_folds`). A project with
projects below it and no spec gets its status all the same.
`references/projects.md` is the behaviour.

Right below the table comes each rule its rows count, on one line: the spec,
the number, its sentence cut to the line, and whether its tests pass, so a
person reviews what the project must hold without opening a file. A project of
more than 40 rules shows one line in their place, naming the command that
shows a spec's (`rule_lines`).

Then come each anchor rule that passes with nothing to check here,
the specs that name no files, one line per spec whose `> Scope:` names files
not written yet, and the anchors whose pin is not current, then the warnings,
the last of them the one for the markers Purlin 0.9.5 wrote that are still in
a test: its line, which ends on what to do, then one line per test with the
feature and the rule the marker names. The dashboard's data carries that
warning as one line. Every one of these lines takes the one shape
`scripts/mcp/purlin/notices.py` gives: what it is about, its kind, what is
wrong, what to run. Three or more of one kind fold into one line that opens
on the kind (`notices.folded`), and `purlin_status.py --spec <name>` prints
each line of a spec whole. The report ends on the summary sentence, `Left to do` and the last
line, with `→ Run: purlin:init --update` above them while an upgrade is
pending. Where every rule passes and `purlin:sign` would refuse the results
as they stand, the last line names the run to make first
(`facts.results_to_retake`).

The status of a project Purlin 0.9.5 set up, while its upgrade is pending, is
three lines, and it writes no file: the dashboard page stays as it is until
the project is brought to this version.

Copy follows `references/writing_style.md`: sentence case, second person for what you
do, third person for what Purlin does, exact numbers, and the only glyphs are
`->`, `>` and `v` in their unicode forms. No emoji, anywhere.
"""

import io
import os
import re
import subprocess
import sys
import tokenize

_MCP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _MCP_DIR not in sys.path:
    sys.path.insert(0, _MCP_DIR)

from config_engine import config_problem
from purlin import cache as cache_module                       # noqa: E402
from purlin import (board as board_module, drift as drift_module,
                    fingerprint as fingerprint_module,
                    markers as markers_module,
                    nested as nested_module,
                    payload as payload_module,
                    notices,
                    project as project_module,
                    projects as projects_module, report_data,
                    specs as specs_module, states as states_module,
                    summary as summary_module)

ARROW = '→'
DOT = board_module.DOT

# An anchor rule whose proof found nothing to check: the anchor, the rule,
# the reason after `nothing to check: `.
NOTHING_LINE = 'It passes: %s.'

# What the status says, after its first line, of a project Purlin 0.9.5 set
# up while its upgrade is pending.
PENDING = ('This project was set up by Purlin 0.9.5. Nothing here counts '
           'until it is brought to %s.')

# The other way round: the plugin is older than the project. The status
# prints it first, and every run that would write evidence or a sign-off
# prints it alone, `NOTHING_RECORDED` after it, and stops. The project's
# version, then the plugin's.
OLDER_PLUGIN = ('This project was set up by Purlin %s, newer than this plugin, '
                '%s. Run claude plugin update purlin@purlin --scope project.')
NOTHING_RECORDED = ' Nothing was recorded.'

# What the status says while a tracked test file still holds a marker Purlin
# 0.9.5 wrote, where that release read it. In the terminal: the line, about
# the count, or about the one test by its file and line, ending on what to
# do, then one line per test, `OLD_MARKERS_SHOWN` of them and then the rest
# counted. In the dashboard's data: the line, ending on `purlin:status`.
OLD_MARKER_ONE = '%s:%d'
OLD_MARKER_MANY = '%d tests'
OLD_MARKERS_WRONG = 'It is not read.'
OLD_MARKERS_SHOWN = 20
OLD_MARKERS_MORE = '  and %d more'
OLD_MARKERS_DO = ('For each, write the proof with purlin:spec, put the '
                  'comment above the test, and take the old tag out.')
OLD_MARKERS_DO_ONE = ('Write the proof with purlin:spec, put the comment '
                      'above the test, and take the old tag out.')
OLD_MARKERS_DATA = 'Run purlin:status to see each.'
OLD_MARKERS_DATA_ONE = 'Run purlin:status to see what it names.'

# A spec ahead of its code: one line for the spec, as information.
NOT_WRITTEN_ONE = '%s is not written yet.'
NOT_WRITTEN_MANY = '%d files are not written yet, the first %s.'
NOT_WRITTEN_DO = 'Run purlin:build %s, or purlin:spec %s to correct the path.'

# The feature specs with no `> Scope:` line: one spec, then several.
NO_SCOPE_ONE = 'Its tests run every time.'
NO_SCOPE_ONE_DO = 'Run purlin:spec %s to add its > Scope: line.'
NO_SCOPE_MANY = 'Their tests run every time: %s.'
NO_SCOPE_MANY_DO = 'Run purlin:spec with each name to add its > Scope: line.'

# The spec files that are not committed, each as git names it.
UNCOMMITTED_SPECS = '%s.'

# What a tree holds that counts as code, for a project with no spec yet: a
# file git lists, tracked or not ignored, outside these folders, with one of
# these extensions.
_NOT_CODE_FOLDERS = ('specs/', '.purlin/', '.github/', 'docs/')
_CODE_EXTENSIONS = frozenset(
    '.py .pyi .js .jsx .mjs .cjs .ts .tsx .cs .fs .vb .go .java .kt .rb .php '
    '.rs .swift .c .h .cc .cpp .hpp .m .scala .sql .sh .ps1'.split())


def _holds_code(project_root):
    """True when the tree holds a file of code outside the folders above,
    every descendant project's folder left out."""
    try:
        listed = subprocess.run(
            ['git', 'ls-files', '--cached', '--others', '--exclude-standard',
             '-z'], cwd=project_root, capture_output=True, check=False)
    except OSError:
        return False
    if listed.returncode != 0:
        return False
    prunes = projects_module.prune_dirs(project_root)
    for raw in listed.stdout.split(b'\0'):
        path = raw.decode('utf-8', 'replace')
        if not path or path.startswith(_NOT_CODE_FOLDERS) \
                or projects_module.pruned(path, prunes):
            continue
        if os.path.splitext(path)[1] in _CODE_EXTENSIONS:
            return True
    return False


def no_spec_command(project_root):
    """The command that is a project's next step while it has no spec: by
    the state of the project, not set up, set up over code, or set up over
    no code. A parent's `Next` cell names the same command for a child
    (`nested.next_line`)."""
    if not os.path.isfile(os.path.join(project_root, '.purlin', 'config.json')):
        return 'purlin:init'
    if _holds_code(project_root):
        return 'purlin:spec-from-code'
    return 'purlin:spec <name>'


# What each no-spec command does, as the second line names it.
_NO_SPEC_PURPOSE = {
    'purlin:init': 'to set this project up.',
    'purlin:spec-from-code': 'to write the specs this code already implies.',
    'purlin:spec <name>': 'to write the first spec.',
}


def no_spec_lines(project_root):
    """The two lines every surface prints for a project with no spec.

    The second names the next step by the state of the project
    (`no_spec_command`).
    """
    command = no_spec_command(project_root)
    second = '%s Run: %s %s' % (ARROW, command, _NO_SPEC_PURPOSE[command])
    return ['No specs found under specs/.', second]


def columns_for(proofs=1, audited=False):
    """The table's columns, left to right: the board's own."""
    return board_module.columns_for(proofs, audited)


# The status's fourth line, where it wrote the dashboard page.
DASHBOARD_LINE = ('Dashboard: purlin-report.html (purlin:status --open opens '
                  'it)')


def release_number(version):
    """`version` as the numbers of a release, `(0, 11)` for `0.11.0`, zeros
    at its end left out so `0.11` and `0.11.0` are one release; None where
    it is no release number."""
    if not isinstance(version, str) \
            or not re.fullmatch(r'[0-9]+(?:\.[0-9]+)*', version.strip()):
        return None
    numbers = [int(part) for part in version.strip().split('.')]
    while numbers and not numbers[-1]:
        numbers.pop()
    return tuple(numbers)


def older_plugin(project_root, stopped=False):
    """`OLDER_PLUGIN` where this plugin's version is lower than the one the
    project's settings hold, else None: one line for the status, the runs
    and the sign-off, with `NOTHING_RECORDED` after it where `stopped`, as a
    command that would have written evidence prints it. A project with no `version`, and a version that is no
    release number, answer None, as does a plugin whose own `VERSION`
    cannot be read, which reads as `0.0.0`."""
    plugin = payload_module.PURLIN_VERSION
    project = markers_module.load_config(project_root).get('version')
    mine, theirs = release_number(plugin), release_number(project)
    if not mine or theirs is None or mine >= theirs:
        return None
    return OLDER_PLUGIN % (project.strip(), plugin) + (
        NOTHING_RECORDED if stopped else '')


PUT_BACK = '%s changed it from %s to %s, as an older plugin does.'
_VERSION_LINE_RE = re.compile(r'^([+-])[{\s]*"version"\s*:\s*"([^"]*)"',
                              re.MULTILINE)


def version_put_back(project_root):
    """The notice that the newest commit to change the settings' `version`
    lowered it, as `purlin:init --update` of a plugin older than the project
    does, or None. git is asked only where the version there is lower than
    this plugin's."""
    held = markers_module.load_config(project_root).get('version')
    stamp = release_number(held)
    if stamp is None or stamp >= (release_number(
            payload_module.PURLIN_VERSION) or ()):
        return None
    found = drift_module._git(project_root, [
        'log', '-1', '--format=%h', '--abbrev=7', '-p', '-U0',
        '--no-color', '--no-ext-diff', '-G', '"version"', '--',
        projects_module.CONFIG])
    was = dict(_VERSION_LINE_RE.findall(found)).get('-')
    if (release_number(was) or ()) <= stamp:
        return None
    return notices.line(
        'version_back', projects_module.CONFIG,
        PUT_BACK % (found.split(None, 1)[0], was, held),
        notices.run('purlin:init --update'))


@projects_module.snapshot
@cache_module.using
def sync_status(project_root, every_project=False, against=None):
    """The whole status report for a project root, as text.

    It opens on `OLDER_PLUGIN` where the plugin is older than the project.

    A settings file that cannot be read stops it before anything is read or
    written: the report is that one sentence. `every_project` shows every
    row of the project table, none folded (`--projects`). `against` names
    the branch a number this branch added is compared with, the default
    branch where None (`--against`).
    """
    problem = config_problem(project_root)
    if problem:
        return problem
    if (project_module.set_up_by_095(project_root)
            and _update_pending(project_root)):
        # Nothing is read and nothing is written: the page and the data file
        # the project holds are the ones its own release wrote.
        return '\n'.join(pending_lines(project_root))
    data = payload_module.build_payload(project_root, generated_by='sync_status',
                                        against=against)
    warnings = list(data['warnings'])
    old = _old_markers_found(project_root)
    if old:
        # The last of the warnings, so it reads nearest `Left to do`; the
        # dashboard shows it as a notice, one line, from the same list.
        data['warnings'].append(old_marker_line(old))
    # The dashboard reads what the table reads: every command that ends on
    # this table writes the page with the same payload in it.
    page = report_data.refresh(project_root, data)
    if projects_module.is_child(project_root):
        # What a parent reads of this project, kept until it changes.
        nested_module.write_summary(project_root, data)
    older = older_plugin(project_root)
    if not data['features'] and not data.get('projects'):
        return '\n'.join(([older] if older else [])
                         + no_spec_lines(project_root))

    lines = ([older] if older else []) + summary_module.opening(data)
    if page:
        # Straight after the two facts, so whoever reads the status learns
        # the board is there and how to show it.
        lines.append(DASHBOARD_LINE)
    if data.get('projects'):
        lines.append('')
        lines.extend(project_table(data, every_project))
    if data['features']:
        lines.append('')
        lines.extend(_table(data))
    lines.extend(inherited_folds(data))
    lines.extend(rule_lines(data))
    # Three or more lines of one kind fold into one, as on the dashboard
    # (`notices.folded`); `purlin:status <name>` prints each of a spec whole.
    nothing = nothing_lines(data)
    if nothing:
        lines.append('')
        lines.extend(notices.folded(nothing))
    names = incomplete_names(data)
    information = data.get('information') or []
    if names or information:
        lines.append('')
    if names:
        lines.append(incomplete_line(names))
    lines.extend(notices.folded(information))

    pin_lines = _pin_lines(project_root)
    if pin_lines:
        lines.append('')
        lines.extend(notices.folded(pin_lines))

    uncommitted = uncommitted_line(project_root)
    if uncommitted:
        lines.append('')
        lines.append(uncommitted)

    if warnings or old:
        lines.append('')
        lines.extend(notices.folded(warnings))
        lines.extend(old_marker_lines(old))

    lines.append('')
    lines.extend(ending_lines(data, project_root))
    return '\n'.join(lines)


def spec_notices(project_root, data, name):
    """`(warnings, information)`: every line the status folds that is
    about the spec `name`, each whole. `data` is the payload. It is what a
    folded line sends a reader to: an anchor's pin line, then each warning
    that names the spec or its file; then each line of information that
    names the spec."""
    path = (next((feature.get('spec_path') for feature in data['features']
                  if feature['name'] == name), None) or '')
    warnings = [line for line in _pin_lines(project_root)
                if getattr(line, 'feature', None) == name]
    warnings += [line for line in data['warnings']
                 if getattr(line, 'feature', None) == name
                 or (path and path in line)]
    names = incomplete_names(data)
    information = (nothing_lines(data)
                   + ([incomplete_line([name])] if name in names else [])
                   + list(data.get('information') or ()))
    return warnings, [line for line in information
                      if getattr(line, 'feature', None) == name]


def pending_lines(project_root):
    """The whole status of a project Purlin 0.9.5 set up, while its
    upgrade is pending: the first line, then what set the project up, that
    nothing counts yet, and the command.

    No table, no warning and no `Left to do`: none of them means anything
    until the project is brought to this version.
    """
    version = payload_module.PURLIN_VERSION
    return [summary_module.OPENING % (
                project_module.project_name(project_root), version),
            PENDING % version,
            '%s Run: purlin:init --update' % ARROW]


def _update_module():
    """`scripts/init/update.py`, the one home of what Purlin 0.9.5 wrote.

    Imported when asked for rather than at the top: the update imports this
    package.
    """
    import importlib
    init_dir = os.path.join(os.path.dirname(_MCP_DIR), 'init')
    if init_dir not in sys.path:
        sys.path.insert(0, init_dir)
    return importlib.import_module('update')


def _update_pending(project_root):
    """True while `purlin:init --update` still has migrations to apply.

    Whatever goes wrong while asking it, the table is still printed.
    """
    try:
        return bool(_update_module().pending(project_root))
    except Exception:                       # noqa: BLE001 - never block status
        return False


# ---------------------------------------------------------------------------
# The markers Purlin 0.9.5 wrote that are still in a test
# ---------------------------------------------------------------------------

_OLD_TOKENS = ('[proof:', 'pytest.mark.proof')


def _tracked(project_root):
    """Every path git tracks under the root, less each in a descendant
    project's folder, or [] where git cannot say."""
    try:
        listed = subprocess.run(['git', 'ls-files', '-z'], cwd=project_root,
                                capture_output=True, check=False, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return []
    if listed.returncode != 0:
        return []
    return projects_module.keep_own(
        [raw.decode('utf-8', 'replace')
         for raw in listed.stdout.split(b'\0') if raw],
        projects_module.prune_dirs(project_root))


def _proof_mark_lines(text):
    """The lines of a Python file on which `pytest.mark.proof` is code, not
    words in a comment or a docstring; None where the file cannot be read
    as Python."""
    names, lines = [], set()
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type in (tokenize.NAME, tokenize.OP):
                names.append(token.string)
                if names[-5:] == ['pytest', '.', 'mark', '.', 'proof']:
                    lines.add(token.start[0])
            elif token.type not in (tokenize.NL, tokenize.COMMENT):
                names.append('')
    except (tokenize.TokenError, SyntaxError, IndentationError):
        return None
    return lines


# The feature and the rule an old marker names, read from the marker itself:
# a title tag's first and third fields, a mark's first and third arguments.
_OLD_TAG_RULE_RE = re.compile(r':(RULE-\d+)[:\]]')
_OLD_MARK_RE = re.compile(
    r"pytest\.mark\.proof\(\s*[\"']([^\"']+)[\"']"
    r"(?:\s*,\s*[\"'][^\"']*[\"'](?:\s*,\s*[\"'](RULE-\d+)[\"'])?)?")


def _line_start(text, line):
    """The offset at which line `line` of `text`, counted from 1, starts."""
    offset = 0
    for _ in range(line - 1):
        offset = text.find('\n', offset) + 1
        if not offset:
            return len(text)
    return offset


def _named(text, ext, line, pair):
    """`(feature, rule)` as the old marker at `line` names them, each None
    where the marker does not name it."""
    start = _line_start(text, line)
    if ext == '.py':
        mark = _OLD_MARK_RE.search(text, start)
        if mark is None or text.count('\n', start, mark.start()):
            return (pair[0] if pair else None), None
        return mark.group(1), mark.group(2)
    if not pair:
        return None, None
    tag = '[proof:%s:%s' % pair
    at = text.find(tag, start)
    if at < 0:
        return pair[0], None
    rule = _OLD_TAG_RULE_RE.match(text, at + len(tag))
    return pair[0], rule.group(1) if rule else None


def old_markers(project_root):
    """`(file, line, feature, rule)` for each 0.9.5 marker a tracked test
    file still holds where that release read it, sorted by file then line: a
    tag in a test's title, or a `pytest.mark.proof` mark.

    `line` is the line the tag or the mark is on in the file as it stands.
    `feature` and `rule` are read from the marker itself, each None where it
    does not name one. `purlin:init --update`'s own reader finds the places
    (`update.rewrite_markers`), so the status names the markers the upgrade
    leaves. A tag in a comment, in a docstring or in a string that is no
    test's title is not one.
    """
    update = _update_module()
    found = {}
    for rel in _tracked(project_root):
        ext = os.path.splitext(rel)[1].lower()
        if ext == '.py':
            wanted = _OLD_TOKENS[1:]
        elif ext in update.TEST_EXTENSIONS and ext not in (
                '.sh', '.bash', '.sql', '.cs'):
            wanted = _OLD_TOKENS[:1]
        else:
            continue
        try:
            path = os.path.join(project_root, rel)
            with open(path, encoding='utf-8', newline='') as handle:
                text = handle.read()
        except (IOError, OSError, UnicodeDecodeError):
            continue
        if not any(token in text for token in wanted):
            continue
        left = update.rewrite_markers(text, ext)[2]
        if ext != '.py':
            # A tag counts where the test run's own reader finds it in a
            # test's title. The update also names a tag it leaves in any
            # other string, which no release read.
            titles = [test.name for test in markers_module.js_tests(text)]
            left = [entry for entry in left if entry[1] is not None
                    and any('[proof:%s:%s:' % entry[1] in title
                            for title in titles)]
        elif left:
            code = _proof_mark_lines(text)
            if code is not None:
                left = [entry for entry in left if entry[0] in code]
        for line, pair in left:
            if (rel, line) not in found:
                found[(rel, line)] = _named(text, ext, line, pair)
    return [place + found[place] for place in sorted(found)]


def _old_markers_found(project_root):
    """`old_markers`, or [] whatever goes wrong while looking: the status is
    still printed."""
    try:
        return old_markers(project_root)
    except Exception:                       # noqa: BLE001 - never block status
        return []


def _old_marker_opening(found):
    """What the warning is about: the one test, `<file>:<line>`, or how many."""
    return (OLD_MARKER_ONE % found[0][:2] if len(found) == 1
            else OLD_MARKER_MANY % len(found))


def old_marker_line(found):
    """The warning for the 0.9.5 markers `old_markers` found, as the one
    line the dashboard's data carries."""
    return notices.line('old_marker', _old_marker_opening(found),
                        OLD_MARKERS_WRONG,
                        OLD_MARKERS_DATA_ONE if len(found) == 1
                        else OLD_MARKERS_DATA)


def old_marker_lines(found):
    """The same warning as the terminal prints it, or [] with none found:
    the line, ending on what to do, then one line per test, `<file>:<line>`
    then the feature and the rule its marker names, the first
    `OLD_MARKERS_SHOWN` and then the rest counted."""
    if not found:
        return []
    lines = [notices.line('old_marker', _old_marker_opening(found),
                          OLD_MARKERS_WRONG,
                          OLD_MARKERS_DO_ONE if len(found) == 1
                          else OLD_MARKERS_DO)]
    for rel, line, feature, rule in found[:OLD_MARKERS_SHOWN]:
        named = ' '.join(word for word in (feature, rule) if word)
        lines.append(('  %s:%d  %s' % (rel, line, named)).rstrip())
    if len(found) > OLD_MARKERS_SHOWN:
        lines.append(OLD_MARKERS_MORE % (len(found) - OLD_MARKERS_SHOWN))
    return lines


# ---------------------------------------------------------------------------
# The table
# ---------------------------------------------------------------------------

# The label lines of the table's two groups, where the project has an anchor.
ANCHORS = 'Anchors'
SPECS = 'Specs'


def _row(feature, proofs=1, audited=False):
    """One spec's row, rendered by the module the board renders from."""
    return board_module.row_cells(feature['name'], feature['rollup'],
                                  proofs, audited,
                                  bool(feature.get('is_anchor')),
                                  feature.get('rules'))


def _proof_lines(data):
    """How many proof lines the project writes."""
    return (data.get('summary') or {}).get('proofs') or 0


def _table(data):
    proofs = _proof_lines(data)
    audited = board_module.shows_strong(
        (data.get('summary') or {}).get('audit'), data.get('features'))
    columns = columns_for(proofs, audited)
    # The feature with the most rules left to do reads first: the table
    # opens on the work rather than on the alphabet.
    features = _most_left_first(data)
    anchors = [_row(f, proofs, audited)
               for f in features if f.get('is_anchor')]
    specs = [_row(f, proofs, audited)
             for f in features if not f.get('is_anchor')]
    # The anchors from above that have work left, by the project they come
    # from, below every spec of this project's own.
    from_above = [(label, [_row(f, proofs, audited) for f in group])
                  for label, group in inherited_groups(data, shown=True)]
    rows = anchors + specs + [row for _label, group in from_above
                              for row in group]
    widths = [max(len(columns[i]), max((len(r[i]) for r in rows), default=0))
              for i in range(len(columns))]
    rule = '─' * (sum(widths) + 2 * (len(widths) - 1))
    lines = [_line(columns, widths, columns), rule]
    if anchors:
        # The anchors first, under their label line, then every other spec
        # under its own; with no anchor there is no label line.
        lines.append(ANCHORS)
        lines.extend(_line(row, widths, columns) for row in anchors)
    if anchors or from_above:
        lines.append(SPECS)
    lines.extend(_line(row, widths, columns) for row in specs)
    for label, group in from_above:
        lines.append(board_module.ANCHORS_FROM % label)
        lines.extend(_line(row, widths, columns) for row in group)
    lines.append(rule)
    return lines


def inherited_groups(data, shown=True):
    """`[(place, [feature])]`: the inherited anchors, by the project they
    come from, nearest first, `place` its path from the git top folder or
    `the root`. `shown` keeps those with a rule that does not pass; else
    those whose every rule passes."""
    groups = []
    for feature in data.get('inherited') or ():
        if nested_module.passes_all(feature) == shown:
            continue
        where = nested_module.place((feature.get('from') or {}).get('path'))
        if not groups or groups[-1][0] != where:
            groups.append((where, []))
        groups[-1][1].append(feature)
    return groups


def inherited_folds(data):
    """`Anchors from <parent>: <n>, all pass` for each project above whose
    anchors pass, nearest first."""
    return [board_module.ANCHORS_PASS % (where, len(group))
            for where, group in inherited_groups(data, shown=False)]


def project_table(data, every=False):
    """The table of the projects below: one row per direct child, the rows
    with work left first, those met and signed folded with more than five
    unless `every`, then the update where more than one waits for it, and
    the line they fold into."""
    shown, folded = board_module.folded_projects(data.get('projects'), every)
    lines = []
    if shown:
        columns = board_module.PROJECT_COLUMNS
        name_width = max(len(row.get('name') or '') for row in shown)
        drifting = board_module.drifting(shown)
        rows = [board_module.project_cells(row, name_width, drifting == 1)
                for row in shown]
        widths = [max(len(columns[i]), max(len(r[i]) for r in rows))
                  for i in range(len(columns))]
        rule = '─' * (sum(widths) + 2 * (len(widths) - 1))
        lines = [_line(columns, widths, columns), rule]
        lines.extend(_line(row, widths, columns) for row in rows)
        lines.append(rule)
        if drifting > 1:
            lines.append(board_module.STAMPS_DRIFT % drifting)
    if folded:
        lines.append(board_module.folded_line(folded))
    return lines


def _left_count(feature):
    """How many of the rules a feature lists wait for some kind of work."""
    return sum(1 for rule in feature.get('rules') or () if rule.get('left'))


def rule_lines(data):
    """Below the table, each rule its rows count on one line, in the table's
    order: `board.rule_line`, then the word of its passed cell. Over
    `board.RULES_SHOWN` rules, the one line naming the command that shows a
    spec's; with none, no line."""
    features = _ordered(data)
    count = sum(len(feature.get('rules') or ()) for feature in features)
    if not count:
        return []
    if count > board_module.RULES_SHOWN:
        return [board_module.EACH_RULE]
    rows = [(board_module.rule_line(feature['name'], rule['id'],
                                    rule.get('text'),
                                    board_module.RULE_WIDTH),
             ((rule.get('cells') or {}).get('passed') or {}).get('word') or '')
            for feature in features for rule in feature.get('rules') or ()]
    width = max(len(said) for said, _word in rows)
    return [''] + ['%s  %s' % (said.ljust(width), word) for said, word in rows]


def _most_left_first(data):
    return sorted(data['features'], key=lambda f: (-_left_count(f), f['name']))


def _ordered(data):
    """The features of the table's rows, in its order: the anchors, the
    other specs, each with the most rules left to do first, then the
    inherited anchors that have work left."""
    features = _most_left_first(data)
    return ([f for f in features if f.get('is_anchor')]
            + [f for f in features if not f.get('is_anchor')]
            + [f for _label, group in inherited_groups(data, shown=True)
               for f in group])


def _line(cells, widths, columns):
    """One table line, every cell set from its column's left edge.

    A `Tests` cell reads `12 of 14 · 1 failing` beside one that reads
    `11 of 11`, and a count and its words line up only from the left, as they
    do on the board.
    """
    return '  '.join(cell.ljust(widths[index])
                     for index, cell in enumerate(cells)).rstrip()


# ---------------------------------------------------------------------------
# The specs that name no files, and the ending
# ---------------------------------------------------------------------------

def incomplete_names(data):
    """The feature specs with no `> Scope:` line, sorted. Anchors are never one."""
    return sorted(feature['name'] for feature in data['features']
                  if feature.get('incomplete')
                  and feature.get('incomplete_reason')
                  == fingerprint_module.NO_SCOPE_LINE)


def incomplete_line(names):
    """The one line for the feature specs that name no files, with its step.

    The status prints it, and so does the upgrade.
    """
    if len(names) == 1:
        return notices.line('no_scope', names[0], NO_SCOPE_ONE,
                            NO_SCOPE_ONE_DO % names[0], feature=names[0])
    return notices.line('no_scope', '%d specs' % len(names),
                        NO_SCOPE_MANY % ', '.join(names), NO_SCOPE_MANY_DO)


def nothing_lines(data):
    """`NOTHING_LINE` for each anchor rule that passes with nothing to check here."""
    lines = []
    for feature in data.get('features') or ():
        if not feature.get('is_anchor'):
            continue
        for rule in feature.get('rules') or ():
            passed = (rule.get('cells') or {}).get('passed') or {}
            if not states_module.passes(passed.get('word')):
                continue
            for item in passed.get('nothing_to_check') or ():
                lines.append(notices.line(
                    'nothing_to_check',
                    '%s %s' % (feature['name'], rule['id']),
                    NOTHING_LINE % item['reason'], feature=feature['name'],
                    rule=rule['id']))
    return lines


def not_written_lines(project_root, features):
    """One line per feature spec whose `> Scope:` names files that do not exist.

    Writing a spec before its code is the normal order, so the line is
    information: it names the files, `purlin:build` to write them, then
    `purlin:spec` to correct a path. By spec name.
    """
    lines = []
    for name in sorted(features or {}):
        info = features[name]
        if info.get('is_anchor'):
            continue
        scope = [entry.strip() for entry in info.get('scope') or ()
                 if entry.strip()]
        if not scope:
            continue
        _files, unmatched = fingerprint_module.expand_scope(project_root, scope)
        if not unmatched:
            continue
        wrong = (NOT_WRITTEN_ONE % unmatched[0] if len(unmatched) == 1
                 else NOT_WRITTEN_MANY % (len(unmatched), unmatched[0]))
        lines.append(notices.line('not_written', name, wrong,
                                  NOT_WRITTEN_DO % (name, name), feature=name))
    return lines


def ending_lines(data, project_root):
    """`→ Run: purlin:init --update` where an upgrade is pending, then the summary.

    The lines every command that ends as the status ends prints last. A
    plugin older than the project names no update: the one it would run
    writes its own, older version into the project's settings.
    """
    lines = []
    if older_plugin(project_root) is None and (
            any('purlin:init --update' in warning
                for warning in data['warnings'])
            or _update_pending(project_root)):
        lines.append('%s Run: purlin:init --update' % ARROW)
    lines.append(summary_module.ending(data))
    return lines


# ---------------------------------------------------------------------------
# Pins and the working tree
# ---------------------------------------------------------------------------

def _pin_lines(project_root):
    """One line per anchor whose pin is not current, or whose Source is
    refused, as `drift.pin_line` words it. Asked once while a
    `projects.snapshot` call runs: the check of a pulled anchor's source goes
    online."""
    return list(projects_module.kept_now('pin_lines', project_root,
                                      lambda: _read_pin_lines(project_root)))


def _read_pin_lines(project_root):
    features = specs_module.scan_specs(project_root)
    rows = drift_module.pin_report(project_root, features)
    # An anchor whose source names no repository is read as any spec;
    # purlin:drift and the anchor check name it, and the status does not.
    return [drift_module.pin_line(row) for row in rows
            if not row.get('not_a_spec')]


def uncommitted_line(project_root):
    """The one line naming the spec files that are not committed, each as
    git names it, `M specs/auth/login.md`, or None with none."""
    found = [line.strip() for line in _uncommitted_specs(project_root)]
    if not found:
        return None
    return notices.line('spec_uncommitted', 'specs/',
                        UNCOMMITTED_SPECS % ', '.join(found),
                        'Commit it.' if len(found) == 1 else 'Commit them.')


def _uncommitted_specs(project_root):
    """`git status` lines for spec files that are not committed, each
    path from the project folder."""
    try:
        result = subprocess.run(
            ['git', 'status', '--porcelain', '--', 'specs/'],
            capture_output=True, text=True,
            encoding='utf-8', errors='replace', cwd=project_root, timeout=15)
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    prefix = projects_module.git_prefix(project_root)
    found = []
    for line in result.stdout.splitlines():
        path = projects_module.strip_prefix(prefix, line[3:])
        if len(line) > 3 and path and path.endswith('.md'):
            found.append(line[:3] + path)
    return found
