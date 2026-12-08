"""The planted bug: one change per proof, in a copy of the project.

The audit's third step. The model's one reply for a rule holds a part for each
proof a bug is asked for: the smallest change to one file the feature covers
after which the case the proof names gives a different result, aimed past the
proof's test, exactly

    aim: past the test
    case: <the proof's case; the result the proof names; the result the changed code gives>
    file: src/age.py
    before:
    <the exact lines>
    after:
    <the lines>

or `no bug: <why>`, alone or under its `aim:` and `case:` lines, read as far as
the end of that line. `aim` is recorded `past the test` or `plain`, and `plain`
for any other word or none; `case` is the model's line, kept as written, at
most `CASE_LIMIT` characters. A case wrapped over a second line is read to the
end of that line, and a `case:` line between `file:` and `before:` is read. The
audit checks neither: a bug that survived is shown with its case (`AI_SAYS`).

`replay` plants a change an earlier audit recorded, with the same refusals and
the same two runs of the proof's tests, and asks no model: it is how
`purlin:audit --settle` learns whether a test now catches the bug it missed.

The change is made in a copy of the project, built from
`git ls-files -co --exclude-standard -z` under a folder named `purlin-bug-*`
in the system's temporary folder, never in the project. Only the proof's own
tests run there, through their suite's own `run` command, once before the
change and once with it in place; the copy is removed whatever they do.

    survived   every one of the proof's own tests still passes with the bug in place
    caught     a test of the proof's own ran and failed with the bug in place
    not run    anything else with the bug in place: a skip, a test not collected, a
               timeout. It is neither caught nor survived
    not made   the part is missing or names no change, it names a change and no case
               of the proof, the change touches only a comment (`only_comment`), it
               cannot be applied exactly once to a file the feature's `> Scope:`
               reaches, it names a file that holds one of the proof's tests, it would
               write outside the copy, or the proof's tests do not pass in the copy
               before the change

**A wrong output.** For an AI proof, one tagged `@ai`, the thing planted is
a wrong output: the part's `file:` is a path inside the output a passing run
of the proof's test kept, `reply.md` or a file under `files/`, and the
change is made in a copy of that folder, under the same `purlin-bug-*`
folder, never in the kept one. The project is not copied: the proof's own
tests run in the project, with what a run sets for them and `PURLIN_AI_REPLAY`
naming the copy, so the helper hands the test that copy and asks no model
for an output. They run once on the output as kept, where they must pass
(`BASELINE_OUTPUT`), and once with the change. A graded proof's test asks
its grader about the changed output, so a grader that accepts it leaves the
bug `survived`; one that gives no answer leaves it `not run` (`NO_GRADE`).
The refusals about the feature's scope, a test's file and a comment do not
apply; a path that is not one of the output's shown files is refused
(`NOT_IN_OUTPUT`): what the AI was given, under `input/`, the transcript and
the helper's record are no part of what it produced. `of_output` words a
sentence about a bug for a wrong output.

`snapshot` takes the project's `git status --porcelain -z` and the hash of
every file it lists; the audit takes one before it asks the model and compares
it after each rule's bugs (`check_unchanged`). A difference raises
`ProjectChanged`, and the audit prints `STOPPED` and exits 1. This module
writes nothing in the project.
"""

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = os.path.dirname(_HERE)
for _path in (os.path.join(_SCRIPTS, 'mcp'), os.path.join(_SCRIPTS, 'run')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from purlin import outputs as outputs_module                    # noqa: E402
from purlin import projects as projects_module                  # noqa: E402

STOPPED = ('The audit stopped: %s changed while the audit ran. Nothing in the '
           'project was written by the audit.')
SURVIVED = '%s: the test still passes when %s:%d reads "%s"'   # PROOF-N, file, line, the changed line
AI_SAYS = '%s: the AI says this breaks: %s'                    # PROOF-N, the model's case

# The two aims, and how much of a case is kept.
PAST_THE_TEST = 'past the test'
PLAIN = 'plain'
CASE_LIMIT = 300

COPY_PREFIX = 'purlin-bug-'
NO_CHANGE = 'the answer named no change'
NO_CASE = 'the answer named no case of the proof'
ONLY_COMMENT = 'the change touches only a comment'
OUTSIDE = '%s is outside the copy of the project'
NOT_IN_SCOPE = "%s is not a file the feature's scope names"
NO_FILE = '%s is not in the project'
NOT_FOUND = 'the lines before the change are not in %s'
FOUND_MORE = 'the lines before the change are in %s %d times, not once'
NO_DIFFERENCE = 'the change leaves %s as it was'
TEST_FILE = "%s holds one of the proof's tests"
NO_PART = 'it holds none'
BASELINE = 'the test does not pass in a copy of the project'
# Why a test that did not pass with the bug in place is still not a caught bug.
ERRORED = 'the test ended in an error, not a failure'

# A wrong output, the bug of an AI proof: where the copy of the kept output
# and the folder the run's variables name are made under the `purlin-bug-*`
# folder, and the reasons of its own. Every other reason is a bug's, worded
# through `of_output`.
OUTPUT_COPY = 'output'
OUTPUT_SPARE = 'out'
NOT_IN_OUTPUT = '%s is not in the output'
BASELINE_OUTPUT = 'the test does not pass on the kept output'
NO_GRADE = 'the grader gave no answer'
_FOR_OUTPUT = (('two planted bugs', 'two wrong outputs'),
               ('bug', 'wrong output'),
               ('in a copy of the project', 'on the kept output'),
               ('the copy of the project', 'the copy of the output'))

# Why no bug was planted, which the audit picks its sentence by. `_plant` sets
# it by where the reason came from: the model's own `no bug` line, a refusal
# of this module's, or the proof's tests.
MODEL_FOUND_NONE = 'model found none'
ANSWER_UNUSABLE = 'answer unusable'
TEST_DOES_NOT_PASS = 'test does not pass'
_OWN_WORDS = (NO_CHANGE, NO_CASE, ONLY_COMMENT, OUTSIDE, NOT_IN_SCOPE, NO_FILE, NOT_FOUND, FOUND_MORE,
              NO_DIFFERENCE, TEST_FILE, NO_PART, NOT_IN_OUTPUT)

_NO_BUG_RE = re.compile(r'^[ \t]*no bug:(.*)$')
_CHANGE_RE = re.compile(r'^file:[ \t]*(?P<file>[^\n]+?)[ \t]*\nbefore:[ \t]*\n(?P<before>.*?)\n'
                        r'after:[ \t]*\n?(?P<after>.*)$', re.S)
# What a terminal obeys and a person does not read: an escape sequence, then any
# other control character.
_ESCAPE_RE = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?'
                        r'|\x1b[@-_]?')
_CONTROL_RE = re.compile(r'[\x00-\x1f\x7f-\x9f]')
_AIM_RE = re.compile(r'^\s*aim:(.*)$', re.I)
_CASE_RE = re.compile(r'^\s*case:(.*)$', re.I)
_BEFORE_RE = re.compile(r'^before:[ \t]*$')
# What the line after a `case:` line opens with where it is no second line of
# the case.
_OPENS_RE = re.compile(r'^\s*(?:aim:|case:|file:|before:|after:|no bug:|===)', re.I)

# A comment line starts, after its indent, with `//` in any file, or with `#`
# in a file with one of these endings. A comment at the end of a code line
# starts, after white space, with `#` in a file with one of these endings and
# with `//` in any other file. A line opening with one of `DIRECTIVES` is code:
# it picks the interpreter, the build or what the compiler checks.
HASH_COMMENTS = ('.py', '.sh', '.bash', '.rb', '.yml', '.yaml', '.toml')
DIRECTIVES = ('#!', '//go:', '// @ts-')
_QUOTES = '\'"`'


class ProjectChanged(Exception):
    """Carries the path; audit_run prints STOPPED."""

    def __init__(self, path):
        Exception.__init__(self, path)
        self.path = path


class _Refused(Exception):
    """A write to a path outside the copy."""


def shown(text):
    """`text` as it is printed and stored: without escape sequences and control
    characters, outer spaces cut."""
    return _CONTROL_RE.sub('', _ESCAPE_RE.sub('', str(text or ''))).strip()


def of_output(words):
    """A sentence, or the template of one, about a planted bug, as it is said
    of a wrong output: `bug` reads `wrong output`, and a copy of the project
    the kept output or its copy. It is given the template, never the words
    a model wrote."""
    for bug, output in _FOR_OUTPUT:
        words = words.replace(bug, output)
    return words


def in_output(rel):
    """True for a path inside an output folder that a wrong output may change:
    `reply.md`, or a file under `files/`. What the AI was given, under `input/`,
    `transcript.jsonl` and the helper's record are not."""
    return rel == outputs_module.REPLY or rel.startswith(
        outputs_module.FILES + '/')


def parse_answer(text):
    """`('change', file, before, after, aim, case)`, `('no bug', why)`, or None for
    anything else. `aim` and `case` are read from the lines `aim:` and `case:` that
    stand before `before:`, above the `file:` line or under it, in any letter case
    and after any indent: `aim` is `past the test` or `plain`, and `plain` for any
    other word or no such line; `case` is its line with outer spaces cut, at most
    `CASE_LIMIT` characters, and `''` where there is no such line. Where the line
    after `case:` is not blank and opens none of `aim:`, `case:`, `file:`,
    `before:`, `after:`, `no bug:` or `===`, it is the case's second line, read
    to its end. `case`, the file's path and `why` are each as `shown` gives them.
    Where the first line that is neither reads `no bug: <why>`, the part names
    no bug, and `why` is that one line's."""
    text = (text or '').strip('\n')
    lines = text.split('\n')
    while lines and lines[0].strip().startswith('```'):
        lines.pop(0)
    while lines and lines[-1].strip().startswith('```'):
        lines.pop()
    aim, case = PLAIN, ''
    head, index = [], 0
    while index < len(lines) and not _BEFORE_RE.match(lines[index]):
        line = lines[index]
        said, named = _AIM_RE.match(line), _CASE_RE.match(line)
        if said:
            aim = (PAST_THE_TEST if said.group(1).strip().lower() == PAST_THE_TEST
                   else PLAIN)
        elif named:
            words = named.group(1)
            second = lines[index + 1] if index + 1 < len(lines) else ''
            if second.strip() and not _OPENS_RE.match(second):
                words = '%s %s' % (words.strip(), second.strip())
                index += 1
            case = shown(words)[:CASE_LIMIT]
        elif line.strip() or head:
            if not head:
                found = _NO_BUG_RE.match(line)
                if found and shown(found.group(1)):
                    return ('no bug', shown(found.group(1)))
            head.append(line)
        index += 1
    found = _CHANGE_RE.match('\n'.join(head + lines[index:]).strip('\n'))
    if not found or not found.group('before').strip():
        return None
    # Blank lines between the lines before and `after:` are no part of the change.
    before = re.sub(r'(\n[ \t]*)+$', '', found.group('before'))
    return ('change', shown(found.group('file')), before,
            found.group('after').rstrip('\n'), aim, case)


def _hashes(path):
    return str(path or '').lower().endswith(HASH_COMMENTS)


def _code_lines(path, text):
    """`[(index, line)]` for each line of `text` that is neither blank nor a comment
    line, its trailing white space cut. A line opening with one of `DIRECTIVES`
    is no comment line."""
    hashes = _hashes(path)
    kept = []
    for index, line in enumerate(str(text).split('\n')):
        start = line.strip()
        if not start:
            continue
        if not start.startswith(DIRECTIVES) and (
                start.startswith('//') or (hashes and start.startswith('#'))):
            continue
        kept.append((index, line.rstrip()))
    return kept


def _without_end_comment(path, line):
    """`line` without the comment at its end. The comment starts at the first `#`
    (a file ending as `HASH_COMMENTS` lists) or `//` (any other file) that follows
    white space. A line holding a quotation mark before it is left whole: the mark
    may stand inside a string. A line opening, after its indent, with one of
    `DIRECTIVES` is left whole too: it is code from its first character."""
    if line.strip().startswith(DIRECTIVES):
        return line
    found = re.search(r'\s#' if _hashes(path) else r'\s//', line)
    if not found or any(mark in line[:found.start()] for mark in _QUOTES):
        return line
    return line[:found.start()].rstrip()


def only_comment(path, before, after):
    """True where `after` differs from `before` only in blank lines, comment lines
    and the comment at the end of a code line. A comment line starts, after its
    indent, with `//` in any file, or with `#` in a file ending as `HASH_COMMENTS`
    lists, and a line opening `#!`, `//go:` or `// @ts-`, after any indent, is code;
    `_without_end_comment` says what the comment at a line's end is. A block
    comment, a docstring and any other comment are code to this check."""
    if before == after:
        return False

    def code(text):
        return [_without_end_comment(path, line) for _index, line in _code_lines(path, text)]

    return code(before) == code(after)


def cause_of(why):
    """The cause read back from the words of a `not made` result's `why`, for an
    entry that records no other trace of where its reason came from:
    `'test does not pass'` for `BASELINE`, `'answer unusable'` for this module's
    own words, and `'model found none'` for any other. A result `_plant` gives
    carries its `cause` outright, set by where the reason came from."""
    why = str(why or '')
    if why in (BASELINE, BASELINE_OUTPUT):
        return TEST_DOES_NOT_PASS
    for words in _OWN_WORDS + (of_output(OUTSIDE),):
        pattern = re.escape(words).replace('%s', '.+').replace('%d', r'\d+')
        if re.fullmatch(pattern, why, re.S):
            return ANSWER_UNUSABLE
    return MODEL_FOUND_NONE


def plant_bug(project_root, feature, proof, tests, scope_files, answer, timeout=None,
              output=None):
    """One planted bug for one proof. `tests` is the proof's own tied tests. `answer` is
    the proof's part of the model's reply, or None where the reply holds none.
    Returns {'proof','aim','case','file','line','before','after','result','why','cause',
    'finding'}: result 'caught' | 'survived' | 'not run' | 'not made'; `aim` is
    'past the test' or 'plain' and `case` the model's line, '' where the part names
    none; `cause` is '' or, for 'not made', 'model found none', 'answer unusable' or
    'test does not pass'; finding is SURVIVED filled, or None.

    `proof` is `{'id', 'text'}` or its id; each of `tests` is `{'file', 'name',
    'source'}`. `timeout` bounds each run of the tests, in seconds, as
    `--arm-timeout` does.

    `output` makes the bug a wrong output, for an AI proof: `{'folder', 'model'}`,
    the kept output folder to plant it in, from the project root, and the model
    that output was made on. The change is then made in a copy of that folder and
    the tests run in the project with `PURLIN_AI_REPLAY` naming the copy.
    """
    return _plant(project_root, feature, proof, tests or [], scope_files or [], answer,
                  timeout, output)


def replay(project_root, feature, proof, tests, scope_files, kept, timeout=None,
           output=None):
    """The change an earlier audit recorded, planted again: `kept` is its entry under
    `bugs`, whose `file`, `before`, `after`, `aim` and `case` name it. The change
    goes through every refusal `plant_bug` has, the proof's own tests run once
    before it and once with it in place, and no model is asked. Returns what
    `plant_bug` returns. `output` is `plant_bug`'s, for a recorded wrong output."""
    if isinstance(proof, str):
        proof = {'id': proof}
    change = (shown(kept.get('file')), str(kept.get('before') or ''),
              str(kept.get('after') or ''),
              PAST_THE_TEST if kept.get('aim') == PAST_THE_TEST else PLAIN,
              shown(kept.get('case'))[:CASE_LIMIT])
    if not change[0] or not change[1].strip():
        return _result(proof.get('id'), 'not made', NO_CHANGE, cause=ANSWER_UNUSABLE)
    return _plant_change(project_root, feature, proof.get('id'), tests or [],
                         scope_files or [], change, timeout, output)


def check_unchanged(project_root, before):
    """Raise `ProjectChanged` where the project differs from the snapshot `before`."""
    changed = _difference(before, snapshot(project_root))
    if changed is not None:
        raise ProjectChanged(changed)


# ---------------------------------------------------------------------------
# The bug
# ---------------------------------------------------------------------------

def _result(proof_id, result, why='', change=None, line=None, finding=None, cause=None):
    change = change or (None, None, None, PLAIN, '')
    if result != 'not made':
        cause = ''
    elif cause is None:
        cause = (TEST_DOES_NOT_PASS if why in (BASELINE, BASELINE_OUTPUT)
                 else ANSWER_UNUSABLE)
    return {'proof': proof_id, 'aim': change[3], 'case': change[4], 'file': change[0],
            'line': line, 'before': change[1], 'after': change[2], 'result': result,
            'why': why, 'cause': cause, 'finding': finding}


def _plant(project_root, feature, proof, tests, scope_files, answer, timeout, output=None):
    if isinstance(proof, str):
        proof = {'id': proof}
    proof_id = proof.get('id')
    if answer is None:
        return _result(proof_id, 'not made', NO_PART)
    parsed = parse_answer(answer)
    if parsed is None:
        return _result(proof_id, 'not made', NO_CHANGE)
    if parsed[0] == 'no bug':
        # The reason is the model's, whatever its words are.
        return _result(proof_id, 'not made', parsed[1], cause=MODEL_FOUND_NONE)
    return _plant_change(project_root, feature, proof_id, tests, scope_files,
                         parsed[1:], timeout, output)


def _plant_change(project_root, feature, proof_id, tests, scope_files, change, timeout,
                  output=None):
    """One change, `(file, before, after, aim, case)`, through every refusal and
    then planted in a copy, the proof's own tests run before it and with it. With
    `output` the copy is of that kept output folder and the tests run in the
    project, handed the copy."""
    path, old, new, aim, case = change
    change = (path, old, new, aim, case)
    outside = of_output(OUTSIDE) if output else OUTSIDE
    if not case:
        return _result(proof_id, 'not made', NO_CASE, change)
    if not output and only_comment(path, old, new):
        return _result(proof_id, 'not made', ONLY_COMMENT, change)
    rel = path.replace('\\', '/')
    normal = os.path.normpath(rel).replace(os.sep, '/')
    if os.path.isabs(rel) or normal == '..' or normal.startswith('../'):
        return _result(proof_id, 'not made', outside % path, change)
    if output:
        if not in_output(normal):
            return _result(proof_id, 'not made', NOT_IN_OUTPUT % path, change)
    else:
        own = {os.path.normpath(t['file']).replace(os.sep, '/') for t in tests if t.get('file')}
        if normal in own:
            return _result(proof_id, 'not made', TEST_FILE % path, change)
        scope = {os.path.normpath(p).replace(os.sep, '/') for p in scope_files}
        if normal not in scope:
            return _result(proof_id, 'not made', NOT_IN_SCOPE % path, change)
    made = tempfile.mkdtemp(prefix=COPY_PREFIX)
    try:
        import purlin_run
        if output:
            # The project stays where it is: its tests are handed the copy.
            copy = os.path.join(made, OUTPUT_COPY)
            shutil.copytree(os.path.join(project_root, *str(output['folder']).split('/')),
                            copy)
            where, environment = project_root, purlin_run.ai_variables(
                str(output.get('model') or ''),
                os.path.join(made, OUTPUT_SPARE), copy)
        else:
            copy = made
            _copy_project(project_root, copy)
            where, environment = copy, None
        try:
            text = _read_in(copy, normal)
        except _Refused:
            return _result(proof_id, 'not made', outside % path, change)
        if text is None:
            return _result(proof_id, 'not made',
                           (NOT_IN_OUTPUT if output else NO_FILE) % path, change)
        if old not in text and '\r\n' in text:
            # The model was shown the file's lines with `\n` ends; the file's are CRLF.
            old, new = _crlf(old), _crlf(new)
        count = text.count(old)
        if count == 0:
            return _result(proof_id, 'not made', NOT_FOUND % path, change)
        if count > 1:
            return _result(proof_id, 'not made', FOUND_MORE % (path, count), change)
        if old == new:
            return _result(proof_id, 'not made', NO_DIFFERENCE % path, change)
        # Each run is in a process group of its own, ended when it is done: a
        # process the change started does not outlive the audit.
        if purlin_run.proof_result(where, feature, proof_id, tests, timeout,
                                   environment, own_group=True) != 'pass':
            return _result(proof_id, 'not made',
                           BASELINE_OUTPUT if output else BASELINE, change)
        at = text.index(old)
        changed = text[:at] + new + text[at + len(old):]
        try:
            stamp = os.stat(_inside(copy, normal)).st_mtime
            _write_in(copy, normal, changed)
            # The tests already ran here once: the changed file must read as newer,
            # or a cache keyed by time and size, such as Python's, serves the old code.
            os.utime(_inside(copy, normal), (stamp + 2, stamp + 2))
        except (_Refused, OSError):
            return _result(proof_id, 'not made', outside % path, change)
        line, words = _changed_line(normal, changed, at, old, new)
        ran = purlin_run.proof_result(where, feature, proof_id, tests, timeout,
                                      environment, own_group=True)
        if output and ran != 'pass' and _no_grade(copy):
            # The grader said nothing of the changed output: nothing caught it.
            return _result(proof_id, 'not run', NO_GRADE, change, line)
        if ran == 'pass':
            return _result(proof_id, 'survived', '', change, line,
                           SURVIVED % (proof_id, path, line, words))
        if ran == 'fail':
            return _result(proof_id, 'caught', '', change, line)
        return _result(proof_id, 'not run', ERRORED if ran == 'error' else '',
                       change, line)
    finally:
        shutil.rmtree(made, ignore_errors=True)


def _no_grade(copy):
    """True where the last grade the helper recorded for the output at `copy` is
    of a grader that gave no answer."""
    grade = outputs_module.read_record(copy).get('grade')
    return isinstance(grade, dict) and grade.get('accepted') is None


def _crlf(text):
    """`text` with every line end as CRLF."""
    return text.replace('\r\n', '\n').replace('\n', '\r\n')


def _changed_line(path, changed, at, old, new):
    """`(line number, the line's words)` of the first line the change made different
    that is neither blank nor a comment line; where it left no such line, of the
    first line it made different."""
    first = changed.count('\n', 0, at) + 1
    old_lines, new_lines = old.split('\n'), new.split('\n')
    was = [line for _index, line in _code_lines(path, old)]
    step = None
    for place, (index, line) in enumerate(_code_lines(path, new)):
        if place >= len(was) or was[place] != line:
            step = index
            break
    if step is None:
        step = 0
        while (step < min(len(old_lines), len(new_lines))
               and old_lines[step] == new_lines[step]):
            step += 1
        if step >= len(new_lines):
            step = max(len(new_lines) - 1, 0)
    lines = changed.split('\n')
    number = first + step
    words = lines[number - 1].strip() if number - 1 < len(lines) else ''
    return number, words


# ---------------------------------------------------------------------------
# The copy: every write goes through one function that stays inside it
# ---------------------------------------------------------------------------

def _inside(copy, rel):
    root = os.path.realpath(copy)
    full = os.path.realpath(os.path.join(root, *rel.split('/')))
    if not full.startswith(root + os.sep):
        raise _Refused(rel)
    return full


def _write_in(copy, rel, data):
    """Write `data` at `rel` under the copy; a path that leaves the copy is refused."""
    full = _inside(copy, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    mode = 'wb' if isinstance(data, bytes) else 'w'
    with open(full, mode, **({} if isinstance(data, bytes) else {'encoding': 'utf-8',
                                                                   'newline': ''})) as handle:
        handle.write(data)


def _read_in(copy, rel):
    full = _inside(copy, rel)
    try:
        with open(full, 'r', encoding='utf-8', newline='') as handle:
            return handle.read()
    except (IOError, OSError, UnicodeDecodeError):
        return None


def _listed(project_root):
    done = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', '-z'],
                          capture_output=True, cwd=project_root, timeout=120)
    if done.returncode != 0:
        return []
    return [p for p in os.fsdecode(done.stdout).split('\0') if p]


def _copy_project(project_root, copy):
    for rel in _listed(project_root):
        source = os.path.join(project_root, *rel.split('/'))
        if os.path.islink(source) or not os.path.isfile(source):
            continue
        with open(source, 'rb') as handle:
            data = handle.read()
        _write_in(copy, rel, data)
        os.chmod(_inside(copy, rel), os.stat(source).st_mode & 0o777)


# ---------------------------------------------------------------------------
# The guard
# ---------------------------------------------------------------------------

def snapshot(project_root):
    """`(git status --porcelain -z, {path: hash of its bytes})` for every path it lists
    in the project's folder, each path from that folder."""
    done = subprocess.run(['git', 'status', '--porcelain', '-z', '--', '.'],
                          capture_output=True, cwd=project_root, timeout=120)
    status = done.stdout
    prefix = projects_module.git_prefix(project_root)
    paths = []
    parts = os.fsdecode(status).split('\0')
    index = 0
    while index < len(parts):
        entry = parts[index]
        index += 1
        if len(entry) < 4:
            continue
        paths.append(entry[3:])
        if entry[0] in 'RC':
            paths.append(parts[index])
            index += 1
    paths = projects_module.to_project_paths(project_root, paths, prefix)
    return status, {path: _hash(os.path.join(project_root, *path.rstrip('/').split('/')))
                    for path in paths}


def _hash(full):
    digest = hashlib.sha256()
    if os.path.isdir(full):
        for dirpath, dirnames, filenames in os.walk(full):
            dirnames.sort()
            for name in sorted(filenames):
                digest.update(os.fsencode(name))
                digest.update(_hash(os.path.join(dirpath, name)).encode())
        return digest.hexdigest()
    try:
        with open(full, 'rb') as handle:
            digest.update(handle.read())
    except (IOError, OSError):
        return 'absent'
    return digest.hexdigest()


def _difference(before, after):
    """The first path whose status or bytes differ between two snapshots, or None."""
    if before == after:
        return None
    old, new = before[1], after[1]
    for path in sorted(set(old) | set(new)):
        if old.get(path) != new.get(path):
            return path.rstrip('/')
    return sorted(set(old) | set(new))[0].rstrip('/') if (old or new) else '.'
