"""Read a feature's evidence files.

    .purlin/evidence/local/<feature>.json   written on a person's machine
    .purlin/evidence/ci/<feature>.json      written by a project's own run
                                            on another system

The folder is the source. Each file holds one section per operating system
that ran the feature's tests, and, once an audit has read the feature, one
audit entry per rule. `references/formats/evidence_format.md` is the shape.

This module reads and never writes. It answers four questions: which sections
exist, whether each is current against a fingerprint taken now and which
parts are out of date, which audit entry answers a rule whose rule, proof and
test hashes are known, and which section is the newest across both sources.
It also reads what a section says about each proof, where an AI proof's
result is read off the runs it holds on each model, and which tests it
lists, and which operating system this machine is, so a writer and a reader
spell it the same way, and the words a person reads for each operating
system.

A file that cannot be read, is not JSON, carries another schema, or names a
source other than its folder is ignored, and the reader says so once per file
in `warnings`, naming the run that writes it again.
"""

import json
import os
import re
import sys

_MCP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _MCP_DIR not in sys.path:
    sys.path.insert(0, _MCP_DIR)

from purlin import fingerprint as fingerprint_module, notices  # noqa: E402
from purlin import specs as specs_module                       # noqa: E402

SCHEMA = 'purlin-evidence/2'
SOURCES = ('local', 'ci')
PLATFORMS = ('windows', 'macos', 'linux')
EVIDENCE_DIR = '.purlin/evidence'

# The parts an audit entry is checked on, each with the key that stores it.
AUDIT_PARTS = (('rule', 'rule_hash'), ('proof', 'proof_hash'),
               ('test', 'test_hash'), ('code', 'code_hash'))

# What is said of a marker whose test left no passing or failing result:
# its file and line. A test run names it in an `evidence missing` line and
# writes it as the `why` of a model run that reads `not run`, as
# `references/formats/evidence_format.md` gives it; any other `why` is the
# reason a model gave no answer. `STOPPED` says the same of a test that
# failed before any model answered, under a pass bar. `NO_RESULT_WHY`
# matches either sentence whole.
NO_RESULT = 'The test at %s:%d has no result.'
STOPPED = 'The test at %s:%d stopped before the model answered.'
NO_RESULT_WHY = re.compile('(?:%s)$' % '|'.join(
    re.escape(said).replace('%s', '.+').replace('%d', r'\d+')
    for said in (NO_RESULT, STOPPED)))

# A proof whose every tied test skipped with a reason starting with these
# words reads this result, its reason the text after them.
NOTHING_TO_CHECK = 'nothing to check'
NOTHING_TO_CHECK_PREFIX = 'nothing to check:'


def nothing_reason(reason):
    """The text after `nothing to check: ` where a skip's reason starts
    exactly `nothing to check:`, else None."""
    if not isinstance(reason, str) or not reason.startswith(
            NOTHING_TO_CHECK_PREFIX):
        return None
    return reason[len(NOTHING_TO_CHECK_PREFIX):].strip()


# How `sys.platform` spells each operating system a section is keyed by.
_OS_PREFIXES = (('win', 'windows'), ('darwin', 'macos'))


def host_os():
    """`windows`, `macos` or `linux` for the machine this runs on.

    The one answer, so a run that writes a section and a cell that reads one
    never spell an operating system two ways. A system that is neither
    Windows nor macOS is `linux`.
    """
    for prefix, name in _OS_PREFIXES:
        if sys.platform.startswith(prefix):
            return name
    return 'linux'


# What a person reads for each stored system word, in full and in a small
# box. A word that is not one of the three is read as `linux`.
OS_WORDS = {'windows': ('Windows', 'Win'), 'macos': ('macOS', 'Mac'),
            'linux': ('Linux/Unix', 'Lin')}


def os_word(key):
    """`Windows`, `macOS` or `Linux/Unix` for a stored system word."""
    return OS_WORDS.get(key, OS_WORDS['linux'])[0]


def os_short(key):
    """`Win`, `Mac` or `Lin` for a stored system word."""
    return OS_WORDS.get(key, OS_WORDS['linux'])[1]


def evidence_path(source, feature):
    """`.purlin/evidence/<source>/<feature>.json`, `/` separated."""
    return '%s/%s/%s.json' % (EVIDENCE_DIR, source, feature)


# The step that writes an ignored file again, by the folder it sits in.
REWRITE_LOCAL = 'Run purlin:test %s.'
REWRITE_CI = 'Start the run that wrote it again.'


# Why an evidence file is ignored, after `<path>: evidence file ignored.`
NOT_JSON = 'It is not valid JSON.'
NOT_AN_OBJECT = 'It is not a JSON object.'
OTHER_SCHEMA = 'It carries the schema %s, not %s.'
OTHER_SOURCE = 'It names the source %s.'


def _ignored(path, feature, why, fix):
    return notices.line('evidence_ignored', path, why, fix, feature=feature)


def rewrite_fix(source, feature):
    """The sentence an ignored evidence file's warning ends on."""
    return REWRITE_CI if source == 'ci' else REWRITE_LOCAL % feature


def load(project_root, feature):
    """Both evidence files of one feature.

    Returns `{feature, files, paths, warnings}`: `files` maps each source to
    the parsed file, or `None` when there is none or it was ignored; `paths`
    maps each source to its project-relative path; `warnings` holds one
    line per ignored file, ending on the step that writes it again.
    """
    files = {}
    paths = {}
    warnings = []
    for source in SOURCES:
        path = evidence_path(source, feature)
        paths[source] = path
        files[source] = None
        full = os.path.join(project_root, *path.split('/'))
        if not os.path.isfile(full):
            continue
        fix = rewrite_fix(source, feature)
        try:
            with open(full, 'r', encoding='utf-8') as handle:
                data = json.load(handle)
        except (IOError, OSError, UnicodeDecodeError, ValueError):
            warnings.append(_ignored(path, feature, NOT_JSON, fix))
            continue
        if not isinstance(data, dict):
            warnings.append(_ignored(path, feature, NOT_AN_OBJECT, fix))
            continue
        if data.get('schema') != SCHEMA:
            warnings.append(_ignored(path, feature, OTHER_SCHEMA % (
                _shown(data.get('schema')), SCHEMA), fix))
            continue
        if data.get('source') != source:
            warnings.append(_ignored(path, feature, OTHER_SOURCE % _shown(
                data.get('source')), fix))
            continue
        files[source] = data
    return {'feature': feature, 'files': files, 'paths': paths,
            'warnings': warnings}


def sections(loaded):
    """Every platform section, `local` first, then by operating system.

    Each entry is `{source, os, path, section}`, where `section` is the
    object the file holds for that operating system. A key other than
    `windows`, `macos` or `linux`, or a section that is not an object, is
    skipped.
    """
    out = []
    for source in SOURCES:
        data = loaded['files'].get(source)
        platforms = data.get('platforms') if data else None
        if not isinstance(platforms, dict):
            continue
        for os_name in PLATFORMS:
            section = platforms.get(os_name)
            if isinstance(section, dict):
                out.append({'source': source, 'os': os_name,
                            'path': loaded['paths'][source],
                            'section': section})
    return out


def check(section, now, project_root=None, path=None):
    """`{current, out_of_date}` for one section against a fingerprint taken now.

    `out_of_date` lists the parts, of `spec`, `code` and `tests`, whose
    stored hash differs from `now`; the section is current when it is empty.
    A section with no fingerprint is out of date on all three.

    An anchor's section in a project with children holds its code part by
    part (`fingerprint.anchor_parts`). Where only children's parts differ,
    and `project_root` is given, the answer also carries `stale_in`, the
    name of each such child (`projects.project_label`), sorted: the
    section is out of date in those projects alone.

    A section on the fingerprint taken now is out of date on `code` where
    code no spec covers changed since: `outside` then says which.
    `path` is the evidence file holding the section.
    """
    stored = section.get('fingerprint')
    parts = fingerprint_module.differing_parts(stored, now)
    found = {'current': not parts, 'out_of_date': parts}
    outside = getattr(now, 'outside', None)
    why = outside(section, path) if outside and not parts else None
    if why:
        return {'current': False, 'out_of_date': ['code'], 'outside': why}
    stale = fingerprint_module.stale_parts(stored, now)
    if project_root and parts == ['code'] and stale \
            and fingerprint_module.OWN_PART not in stale:
        from purlin import projects as projects_module
        found['stale_in'] = sorted(projects_module.project_label(
            os.path.join(project_root, *folder.split('/')))
            for folder in stale)
    return found


def checked_sections(loaded, now, project_root=None):
    """`sections(loaded)`, each entry carrying `check`'s keys as well.

    A proof entry holding a `fingerprint` of its own that is not `now`, one
    a recording from reports kept from a section taken over another
    fingerprint, is read apart from its section (`kept_apart`): the section
    is checked without it, and each such fingerprint gives one more entry
    after it, carrying `kept` true, checked on its own.
    """
    out = []
    for entry in sections(loaded):
        section, apart = kept_apart(entry['section'], now)
        found = dict(entry, section=section)
        found.update(check(section, now, project_root, entry['path']))
        out.append(found)
        for kept in apart:
            found = dict(entry, section=kept, kept=True)
            found.update(check(kept, now, project_root, entry['path']))
            out.append(found)
    return out


def kept_apart(section, now):
    """`(section, [kept])`: `section` without its proof entries that hold a
    `fingerprint` of their own other than `now`, and one section per such
    fingerprint holding those entries, its `commit`, `at` and `machine`
    the ones the first of them was carried from. `section` itself, and `[]`,
    where it holds none."""
    groups = {}
    rest = []
    for listed in section.get('proofs') or ():
        own = listed.get('fingerprint') if isinstance(listed, dict) else None
        if isinstance(own, dict) and not fingerprint_module.same(own, now):
            groups.setdefault(json.dumps(own, sort_keys=True),
                              (own, []))[1].append(listed)
        else:
            rest.append(listed)
    if not groups:
        return section, []
    kept = []
    for own, listed in groups.values():
        carried = listed[0].get('carried')
        carried = carried if isinstance(carried, dict) else {}
        kept.append({'commit': _text(carried.get('commit')),
                     'dirty': section.get('dirty'),
                     'at': _text(carried.get('at')),
                     'machine': _text(carried.get('machine')),
                     'fingerprint': dict(own), 'rules': {},
                     'proofs': listed})
    return dict(section, proofs=rest), kept


def newest(loaded):
    """The section with the latest `at` across both sources, or `None`.

    Two sections with the same `at` resolve to the first in `sections`
    order, so `local` wins a tie.
    """
    best = None
    for entry in sections(loaded):
        at = _text(entry['section'].get('at'))
        if best is None or at > _text(best['section'].get('at')):
            best = entry
    return best


def audit_entry(loaded, rule_id, rule_hash, proof_hash, test_hash, code_hash):
    """The rule's audit entry, or None: a current one before one out of date,
    then the later `at`. A copy carrying `source`, `path` and `out_of_date`,
    the parts of `rule`, `proof`, `test` and `code` whose stored hash is not
    the one given, in that order; [] for a current entry."""
    given = {'rule_hash': rule_hash, 'proof_hash': proof_hash,
             'test_hash': test_hash, 'code_hash': code_hash}
    best = best_rank = None
    for source in SOURCES:
        data = loaded['files'].get(source)
        audit = data.get('audit') if data else None
        rules = audit.get('rules') if isinstance(audit, dict) else None
        entry = rules.get(rule_id) if isinstance(rules, dict) else None
        if not isinstance(entry, dict):
            continue
        parts = [part for part, key in AUDIT_PARTS
                 if entry.get(key) != given[key]]
        rank = (not parts, _text(entry.get('at')))
        if best is None or rank > best_rank:
            best_rank = rank
            best = dict(entry, source=source, path=loaded['paths'][source],
                        out_of_date=parts)
    return best


# What a check of a grader against a person found, and where none counts.
GRADER_AGREED = ('grader agreed with a person on %d of %d outputs: %d of %d '
                 'passes, %d of %d fails')
GRADER_NOT_CHECKED = 'grader not checked against a person'


def grader_agreed(check):
    """What one `grader_check` found in one line, `GRADER_NOT_CHECKED` where
    there is none."""
    if not check:
        return GRADER_NOT_CHECKED
    passes, fails = check.get('passes') or {}, check.get('fails') or {}
    counts = (passes.get('accepted') or 0, passes.get('of') or 0,
              fails.get('rejected') or 0, fails.get('of') or 0)
    return GRADER_AGREED % ((counts[0] + counts[2], counts[1] + counts[3])
                            + counts)


def grader_check(loaded, proof, models):
    """The check of a graded proof's grader against a person, or None.

    The newest entry `graders.<PROOF-N>` of the feature's files, where it is
    of the grader the tag names and of the proof's text as it stands, and
    where every grade of `models`, the proof's results, that names the
    reported model or the instructions names the ones checked. A grade that
    names neither is older than the record of them and is compared with
    nothing.
    """
    if not proof.get('graded'):
        return None
    grades = [run.get('grade') for model in models or ()
              for run in model.get('runs') or ()
              if isinstance(run.get('grade'), dict)]
    found = None
    for source in SOURCES:
        held = (loaded['files'].get(source) or {}).get('graders')
        entry = held.get(proof['id']) if isinstance(held, dict) else None
        if not isinstance(entry, dict) \
                or entry.get('model') != proof['graded'] \
                or entry.get('proof_hash') != specs_module.proof_text_hash(
                    proof['text']):
            continue
        if any(grade.get(key) and entry.get(key)
               and grade[key] != entry[key]
               for grade in grades for key in ('answered_by',
                                               'instructions')):
            continue
        if found is None or _text(entry.get('at')) > _text(found.get('at')):
            found = entry
    return found


# A proof's result in one section is the worst of its tests', in this order.
_WORST = {'fail': 3, 'not run': 2, NOTHING_TO_CHECK: 1, 'pass': 0}
_READ_AS = {'pass': 'pass', 'fail': 'fail', 'missing': 'not run',
            'not run': 'not run', NOTHING_TO_CHECK: NOTHING_TO_CHECK}


def model_word(model, asked=None):
    """`failed`, `not run` or `passed` for one entry of a proof's `models`.

    `failed` where one of its runs reads `fail`; else `not run` where one
    reads anything but `pass` or it holds fewer runs than `asked`, the runs
    asked for now, its own `of` where none is given; else `passed`.

    An entry that holds a pass bar, `bar`, reads `not run` until every run
    asked has passed or failed, then `passed` where at least `bar` of them
    passed, else `failed`. The bar is part of the spec's fingerprint, so a
    current section holds the one the tag sets now.
    """
    model = model if isinstance(model, dict) else {}
    runs = [run.get('result') if isinstance(run, dict) else None
            for run in model.get('runs') or ()]
    if asked is None:
        asked = model.get('of') if isinstance(model.get('of'), int) else 1
    bar = bar_of(model)
    if bar is not None:
        if any(result not in ('pass', 'fail') for result in runs) \
                or len(runs) < max(asked, 1):
            return 'not run'
        return 'passed' if runs.count('pass') >= bar else 'failed'
    if 'fail' in runs:
        return 'failed'
    if any(result != 'pass' for result in runs) or len(runs) < max(asked, 1):
        return 'not run'
    return 'passed'


def bar_of(model):
    """The pass bar one entry of `models` holds, or None where every run
    must pass."""
    bar = (model or {}).get('bar')
    return bar if isinstance(bar, int) and not isinstance(bar, bool) \
        and bar > 0 else None


def answered(run):
    """True for one run of a model that a model answered in: it passed, or
    it failed and kept an output or the helper's record. A test that
    stopped before any model answered keeps neither."""
    run = run if isinstance(run, dict) else {}
    return run.get('result') == 'pass' or (
        run.get('result') == 'fail'
        and bool(run.get('output') or run.get('made')))


def complete(model):
    """True where one entry of `models` is a complete result, pass or
    fail: it holds the runs its own `of` asked for, and a model answered in
    each (`answered`). Anything less is no result, and is taken again."""
    model = model if isinstance(model, dict) else {}
    runs = model.get('runs') or ()
    asked = model.get('of') if isinstance(model.get('of'), int) else 1
    return len(runs) >= max(asked, 1) and all(answered(run) for run in runs)


def models_result(models, asked=None):
    """`fail`, `not run` or `pass` for a proof entry's `models`: `fail`
    where one model reads `failed`, else `not run` where one reads `not
    run` or there is no model, else `pass`."""
    words = [model_word(model, asked) for model in models or ()]
    if 'failed' in words:
        return 'fail'
    if not words or 'not run' in words:
        return 'not run'
    return 'pass'


def entry_result(entry, asked=None):
    """One proof entry's `result`, an AI proof's read from its `models`.

    `asked` is `{proof id: runs}`, the runs asked for now of each AI proof
    (`outputs.asked_runs`). An entry that holds `models`, for a proof it
    names, reads `models_result` against that many runs, so a stored `pass`
    reads `not run` once more runs are asked for; any other entry reads the
    `result` it stores.
    """
    if asked and isinstance(entry.get('models'), list) \
            and entry.get('id') in asked \
            and entry.get('result') in ('pass', 'fail', 'not run'):
        return models_result(entry['models'], asked[entry['id']])
    return entry.get('result')


# What the evidence names of the environment a report's result was taken in,
# in the words that say one is missing (`report_gaps`).
REPORT_TIME = 'time of its own'
REPORT_FILE = 'path and sha256'
REPORT_COMMIT = 'commit'
REPORT_MACHINE = 'machine'
REPORT_PERSON = 'git email'
REPORT_TREE = 'word on uncommitted changes'


def report_gaps(section, ids=None):
    """What a section does not name, in order, of the environment of the
    results a report gave it: none where it names all of it, or holds no
    such result. An entry holding `from_report` is one. It names the time
    the report itself holds and the report file and its sha256, and it or
    its section the commit, the machine and the person that recorded it;
    the section says whether files were changed and not committed. A
    sign-off counts such a result, whichever folder holds it, only with all
    of them, and `purlin:test --all` carries no section with a gap. `ids`
    are the proofs to read, every one where None."""
    section = section or {}
    missing = set()
    for entry in section.get('proofs') or ():
        if not isinstance(entry, dict) \
                or not isinstance(entry.get('from_report'), dict) \
                or ids is not None and entry.get('id') not in ids:
            continue
        report = (entry.get('reported') or {}).get('report') or {}
        taken = entry['carried'] if isinstance(entry.get('carried'), dict) \
            else section
        for word, named in (
                (REPORT_TIME, entry['from_report'].get('at')),
                (REPORT_FILE, report.get('file') and report.get('sha256')),
                (REPORT_COMMIT, taken.get('commit')),
                (REPORT_MACHINE, taken.get('machine')),
                (REPORT_PERSON, taken.get('email')),
                (REPORT_TREE, isinstance(section.get('dirty'), bool))):
            if not named or named == 'unknown':
                missing.add(word)
    return [word for word in (REPORT_TIME, REPORT_FILE, REPORT_COMMIT,
                              REPORT_MACHINE, REPORT_PERSON, REPORT_TREE)
            if word in missing]


def proof_results(section, asked=None):
    """`{proof_id: {'result': ..., 'reason': ...}}` for one section.

    Each proof reads the worst of the entries the section lists against it:
    `fail` where one failed, else `not run` where one is `missing` or `not
    run`, else `nothing to check` where one reads so, else `pass`. A proof
    has passed only when every test tied to it ran and passed. `reason` is
    there only where an entry gave one. `asked` is `entry_result`'s: with
    it, an AI proof's entries are read from their `models`.
    """
    results = {}
    for entry in (section or {}).get('proofs') or ():
        if not isinstance(entry, dict):
            continue
        proof_id = entry.get('id')
        result = _READ_AS.get(entry_result(entry, asked))
        if not proof_id or result is None:
            continue
        known = results.get(proof_id)
        if known is None or _WORST[result] > _WORST[known['result']]:
            known = results[proof_id] = {'result': result}
        if (known['result'] == result and 'reason' not in known
                and isinstance(entry.get('reason'), str)):
            known['reason'] = entry['reason']
    return results


def proof_tests(section, proof_id):
    """`[(file, name)]` for the tests one section lists against a proof."""
    out = []
    for entry in (section or {}).get('proofs') or ():
        if not isinstance(entry, dict) or entry.get('id') != proof_id:
            continue
        test = entry.get('test') or ''
        if not test:
            continue
        path, _, name = test.partition('::')
        if (path, name) not in out:
            out.append((path, name))
    return out


def _text(value):
    return value if isinstance(value, str) else ''


def _shown(value):
    return 'none' if value is None else json.dumps(value)
