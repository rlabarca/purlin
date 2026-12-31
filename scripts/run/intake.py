"""Record evidence from the test reports a build already wrote.

    purlin_run.py --test --from-report <path> [<path> ...]
                  [--machine NAME] [--system OS] [--on-commit COMMIT]
                  [--from-report <path> ...] [--commit] [--project-root DIR]
                  [--all-projects]
    purlin_run.py --ci --from-report <path> [...] [--commit] ...

`purlin:test --from-report` writes `.purlin/evidence/local/`, and
`--ci --from-report` writes `ci/`. Nothing is
started: no test command, no AI proof, no audit, and each report file is
left as it was.

**The reports.** Each path is a report file or a folder of them, named from
the working folder; a folder's own files are read and its subfolders are
not. A file's format is read from its content (`sniff`): XML whose root is
`testsuites` or `testsuite` is JUnit, XML whose root is `TestRun` is TRX,
and lines of JSON carrying `Action` are `go test -json`. A path that does
not exist or holds none of the three stops the run before anything is
written (`NOT_READ`), and the run exits 1. So does each file of a folder
that has a report's extension (`REPORT_EXTENSIONS`) and cannot be parsed:
one passed over in silence could hold a failure. A file there that parses
and is no report, such as a `coverage.xml`, is passed over.

**The code it ran on.** Each report says when it was taken (`taken_at`), and
is refused for a feature a file of whose spec, scope or marked tests was
written on this disk since (`other_code`), whatever was committed when: tests
run and then committed stand, and a report of another branch does not. One
whose commit is given, `--on-commit`, is refused where such a file holds other
content than that commit, and one from another machine must name it
(`NO_CODE`). A refusal is said and exits 1. Times are compared in whole
seconds. Nothing in a report proves who wrote it.

**Where it ran.** `--machine` and `--system`, after a `--from-report`, name
the machine and the operating system its reports ran on; without them they
are this machine's. Reports of several systems in one call give each its own
section, and those of several machines of one system are recorded together.
A report that names another host and was given no `--machine` is said to
(`OTHER_HOST`): some tools write another word there, so it is not followed.

**The tie.** Each case is tied to a marked test with the tie a run uses
(`reports.tie`), once per suite of the `tests` setting, over the marked
files that suite's `files` patterns hold, the report's names read from the
suite's `cwd` (`reports.from_folder`). A case that ties to no marked test is
ignored; a report none of whose cases ties is named with the test files it
names (`NONE_TIED`), and a path given none of whose reports ties a case makes
the run exit 1.

**What is recorded.** A proof whose tests have a case in the reports takes
the result those cases give, as a run reads them. Every other marked
test of the feature keeps the result this system's section holds, marked
`carried`, where that section still counts (`purlin_run.keep_slow_results`),
and else under `kept`, where it reads `out of date`. A test the project no
longer holds, or holds with no marker, is left out: what is kept is told test
by test, and no report is asked whether it is a whole one. An AI proof is never
taken from a report: its entry is kept the same way. A feature none of
whose tests is in the reports is left as it was. In a project with
children an anchor is not recorded (`ANCHOR_IN_PARTS`): it is proven in
parts by `purlin:test --all`.

The section names `HEAD` as its commit, the machine of its reports and the
checkout's git email, and carries `reports`: each report file read, its
path from the project folder and its sha256. Each entry a report updated
holds `from_report`: when the report says it was taken, on which machine, and
the commit `--on-commit` named, empty where none was. The status counts the
result as reused unless that commit is this version of the code
(`facts.reused_results`). A sign-off counts
the result only where the evidence names its whole environment, and the
package and the sign-off walk say it came from a report
(`purlin.evidence.report_gaps`). A change no commit holds,
outside Purlin's records and the report files given, records the section
with `dirty` true (`DIRTY_ONE`, `DIRTY_MANY`).

**Several projects.** With `--all-projects` each project ties only the
cases of its own test files, and a case two projects both tie is recorded
by neither (`TIED_TWICE`).
"""

import calendar
import copy
import hashlib
import json
import os
import re
import sys
import time
from xml.etree import ElementTree

_HERE = os.path.dirname(os.path.abspath(__file__))
_MCP_DIR = os.path.join(os.path.dirname(_HERE), 'mcp')
for _path in (_HERE, _MCP_DIR):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import evidence as evidence_writer                           # noqa: E402
import reports as reports_module                             # noqa: E402
from purlin import evidence as evidence_reader               # noqa: E402
from purlin import fingerprint as fingerprint_module         # noqa: E402
from purlin import markers as markers_module                 # noqa: E402
from purlin import outputs as outputs_module                 # noqa: E402
from purlin import projects as projects_module               # noqa: E402

# A path that cannot be read as a report: the path as given, and why.
NOT_READ = '%s: report not read. %s Run purlin:test to run the tests instead.'
NOT_THERE = 'It does not exist.'
NOT_A_REPORT = 'It is not JUnit XML, TRX or go test -json output.'
NO_REPORT_IN = 'It holds no JUnit XML, TRX or go test -json file.'
CUT_XML = 'It is XML that cannot be parsed, as a report cut short is.'
CUT_LINE = 'Its last line is cut short.'
# The extensions a report has: in a folder given, each such file that cannot
# be parsed is named.
REPORT_EXTENSIONS = ('.xml', '.trx', '.json', '.jsonl')
# What a line that refuses a report ends on.
DO_AGAIN = ('Run the tests again and record the report they write, or run '
            'purlin:test.')
# One taken before a file of a feature was last changed: its path, or the
# first of several, the feature, when it was taken and the file.
OLD_FOR = ('%s: not recorded for %s. It was taken at %s, before %s was last '
           'changed. ')
# One whose commit was given, over a file that holds something else here: its
# path, or the first of several, the feature, the commit and the file.
OTHER_CODE = ('%s: not recorded for %s. It ran on commit %s, and %s is not as '
              'that commit holds it. ')
# One that names another host than this machine, given no `--machine`: its
# path, the host, this machine and its system.
OTHER_HOST = ('%s: it names the host %s. Its results are recorded as run on '
              '%s, %s. Name another with --machine and --system.')
# What is wrong with `--system` and `--on-commit`, before anything is read.
NO_MACHINE = ('%s: report not read. Its system is %s and this machine is %s. '
              'Name the machine it ran on with --machine.')
NO_COMMIT = '%s: report not read. %s is no commit of this repository.'
NO_CODE = ('%s: report not read. It ran on another machine. Name the commit it '
           'ran on with --on-commit.')
# What such a line adds for a report whose time names no zone.
ZONELESS = ('Its time names no zone, so it was read as the earlier of local '
            'time and UTC. ')
# A report recorded that holds no time: its path.
UNTIMED = ('%s: recorded, but a sign-off does not count its results: it holds '
           'no time of its own. references/supported_frameworks.md says which '
           'tools write one.')
AND_MORE = '%s and %d more'
# A report none of whose cases ties to a marked test: its path from the
# project folder, how many cases it holds, then why.
NONE_TIED = '%s: nothing recorded, 0 of %d cases tie to a marked test. %s'
# Why, from the first test file it names: that file as the report spells it,
# and the project's own file it may be, the project's marked test files, or
# that its tests carry no marker.
NAMED_FROM_ELSEWHERE = (
    'It names %s, and the test file here is %s. Write the report from the '
    'project folder, or run the tests here with purlin:test.')
NAMED_NO_FILE = (
    'It names %s, which no entry of the tests setting lists; they list %s. '
    'Write the report from the project folder, or run the tests here with '
    'purlin:test.')
NAMED_UNMARKED = ('It names %s, where none of these tests has a purlin: '
                  'comment above it.')
NAMES_NO_FILE = ("It names no test file. Check its test tool's report "
                 'settings in references/supported_frameworks.md.')
# A feature some of whose proofs the reports updated and some of which
# kept their result: the feature, the counts and the commit kept from.
UPDATED_KEPT = '%s: %s updated, %d reused from %s.'
# The same for the proofs whose recorded result stays and no longer counts.
UPDATED_STALE = ('%s: %s updated. %s not in the report: what was recorded '
                 'stays, out of date.')
# A test that failed after the report that passes it was taken: the feature
# and proof, and when each was.
FAILED_SINCE = ('%s %s: feature not recorded. The report passes it and was taken at '
                '%s; it failed over the same files at %s. ')
# An anchor of a project with children, which reports do not record.
ANCHOR_IN_PARTS = ('%s: not recorded. An anchor of a project with children '
                   'is proven in parts. Run purlin:test --all.')
# A change no commit holds, outside the records and the reports given.
DIRTY_ONE = ('1 file is not committed, first %s. A sign-off does not take '
             'these results. Commit it, run the tests again, then record the '
             'new report.')
DIRTY_MANY = ('%d files are not committed, first %s. A sign-off does not '
              'take these results. Commit them, run the tests again, then '
              'record the new report.')
# A case two projects both tie: the case and the two projects.
TIED_TWICE = '%s: tied in %s and %s. Neither records it.'
# The line before the status.
UPDATED = 'Updated %s of %s from %s.'


def _plural(count, one, many):
    return '%d %s' % (count, one if count == 1 else many)


# ---------------------------------------------------------------------------
# The reports
# ---------------------------------------------------------------------------

class Report(object):
    """One report file: its full path, its format, its bytes' sha256 and
    extension, its cases, and `taken`, the second it was taken in: the one
    it holds, with `zoned` false where that names no zone, or where it holds
    none, and `timed` is false, the one the file was last modified in, the
    latest it can be. `host` is the machine it names, or None. `placed`
    gives it its `machine`, its `system`, whether it ran `elsewhere` than on
    this machine, and its `commit`, None where none was given."""

    machine = system = commit = None
    elsewhere = False
    given = None        # which of the paths given it was read from

    def __init__(self, full, fmt, data, cases, time_held, written):
        self.full = full
        self.fmt = fmt
        self.data = data
        self.sha = hashlib.sha256(data).hexdigest()
        self.extension = os.path.splitext(full)[1].lower()
        self.cases = cases
        self.timed = time_held is not None
        self.taken, self.zoned = time_held or (written, True)
        self.host = None

    def rel(self, project_root):
        """The file's path from `project_root`, `/` separated."""
        folder, name = os.path.split(self.full)
        return os.path.relpath(
            os.path.join(os.path.realpath(folder), name),
            os.path.realpath(project_root)).replace(os.sep, '/')


def content(data):
    """A report file's bytes as the text its reader takes: UTF-8, or UTF-16
    where it opens with that byte order mark. XML in another encoding stays
    bytes, which the XML reader decodes as the file itself says; anything
    else that is neither is None."""
    if data[:2] in (b'\xff\xfe', b'\xfe\xff'):
        encoding = 'utf-16'
    else:
        encoding = 'utf-8-sig'
    try:
        return data.decode(encoding).strip()
    except UnicodeDecodeError:
        return data if data.lstrip().startswith(b'<') else None


def sniff(text):
    """`(format, None)`, `junit`, `trx` or `gotest`, or `(None, why)` for a
    file's `content`, read from the content alone. A `go test -json` stream
    may hold lines that are no JSON, as a build that failed prints; one
    whose last line opens as JSON and is not has been cut short."""
    if not text:
        return None, NOT_A_REPORT
    if text[:1] in ('<', b'<') or isinstance(text, bytes):
        try:
            root = ElementTree.fromstring(text)
        except (ElementTree.ParseError, ValueError, LookupError):
            return None, CUT_XML
        tag = root.tag.rsplit('}', 1)[-1]
        if tag in ('testsuites', 'testsuite'):
            return 'junit', None
        if tag == 'TestRun':
            return 'trx', None
        return None, NOT_A_REPORT
    seen, cut = False, False
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        cut = False
        try:
            found = json.loads(line)
        except ValueError:
            cut = line.startswith('{')
            continue
        seen = seen or isinstance(found, dict) and 'Action' in found
    if not seen:
        return None, NOT_A_REPORT
    return (None, CUT_LINE) if cut else ('gotest', None)


# ---------------------------------------------------------------------------
# When a report was taken
# ---------------------------------------------------------------------------

_TIME = re.compile(r'(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d):(\d\d)'
                   r'(?:[.,]\d+)?\s*(Z|[+-]\d\d:?\d\d)?\Z', re.I)
# A time before this year is one a tool wrote for want of any.
_FIRST_YEAR = 1980


def _seconds(text):
    """A time a report carries as `(whole seconds since 1970, whether it
    names its zone)`, or None where it is no time. Tools write one with no
    zone in local time and in UTC alike, so it is read as the earlier of the
    two: a report may be refused wrongly by this machine's distance from
    UTC, and is never taken to be newer than it is."""
    found = _TIME.match(str(text or '').strip())
    if not found or int(found.group(1)) < _FIRST_YEAR:
        return None
    fields = tuple(int(part) for part in found.groups()[:6])
    zone = found.group(7)
    try:
        utc = calendar.timegm(fields + (0, 0, 0))
        if zone is None:
            return min(utc, int(time.mktime(fields + (0, 0, -1)))), False
    except (ValueError, OverflowError):
        return None
    if zone in 'Zz':
        return utc, True
    digits = zone[1:].replace(':', '')
    offset = int(digits[:2]) * 3600 + int(digits[2:]) * 60
    return (utc - offset if zone[0] == '+' else utc + offset), True


def taken_at(fmt, text):
    """`_seconds`' answer for when a report was taken: the earliest
    `timestamp` of a JUnit file's suites, the earlier of `start` and
    `creation` in a TRX file's `Times`, the first `Time` of a `go test
    -json` stream. Each is when the tests began, so a file changed while
    they ran is newer than the report. None where it carries none."""
    if fmt == 'gotest':
        for line in text.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            found = _seconds(event.get('Time')) \
                if isinstance(event, dict) else None
            if found is not None:
                return found
        return None
    names = (('start', 'creation') if fmt == 'trx' else ('timestamp',))
    wanted = ('Times',) if fmt == 'trx' else ('testsuites', 'testsuite')
    found = [_seconds(node.get(name))
             for node in ElementTree.fromstring(text).iter()
             if node.tag.rsplit('}', 1)[-1] in wanted for name in names]
    return min((held for held in found if held is not None), default=None)


def _iso(seconds):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(seconds))


def _read_one(full):
    """`(Report, None)` or `(None, why)` for one file."""
    try:
        with open(full, 'rb') as handle:
            data = handle.read()
        written = int(os.stat(full).st_mtime)
    except (IOError, OSError):
        return None, NOT_A_REPORT
    text = content(data)
    fmt, why = sniff(text)
    if fmt is None:
        return None, why
    try:
        cases = reports_module.READERS[fmt](text)
    except (ElementTree.ParseError, ValueError):
        return None, NOT_A_REPORT
    report = Report(full, fmt, data, cases, taken_at(fmt, text), written)
    report.host = host_named(fmt, text)
    return report, None


def host_named(fmt, text):
    """The machine a report names, or None: the first `hostname` of a JUnit
    file's suites, the first `computerName` of a TRX file's results. A `go
    test -json` stream names none, and `localhost` is no machine's name."""
    wanted = {'junit': ('testsuite', 'hostname'),
              'trx': ('UnitTestResult', 'computerName')}.get(fmt)
    if wanted is None:
        return None
    for node in ElementTree.fromstring(text).iter():
        if node.tag.rsplit('}', 1)[-1] == wanted[0]:
            name = (node.get(wanted[1]) or '').strip()
            if name and name.lower() != 'localhost':
                return name
    return None


def _host(name):
    """A host's name as two spellings of it are compared: its first label,
    which one machine keeps from one network to the next."""
    return str(name or '').split('.')[0].lower()


def place(project_root, reports, facts):
    """Give each report where it ran and on which commit, `facts` being one
    `{'machine', 'system', 'commit'}` per report, each None where it was not
    given. The lines that stop the run, and those that do not."""
    import purlin_run
    here, system = evidence_writer.local_machine(), purlin_run.host_os()
    stops, notes, said = [], [], set()
    for report, given in zip(reports, facts):
        rel = report.rel(project_root)
        report.system = given.get('system') or system
        report.machine = given.get('machine') or here
        report.elsewhere = report.system != system \
            or _host(report.machine) != _host(here)
        if report.system != system and not given.get('machine'):
            stops.append(NO_MACHINE % (rel, evidence_reader.os_word(
                report.system), evidence_reader.os_word(system)))
            continue
        if given.get('commit'):
            found = projects_module._git(
                project_root, 'rev-parse', '-q', '--verify',
                '--end-of-options', given['commit'] + '^{commit}')
            report.commit = (found or '').strip() or None
            if report.commit is None:
                stops.append(NO_COMMIT % (rel, given['commit']))
        elif report.elsewhere:
            stops.append(NO_CODE % rel)
        if report.host and not given.get('machine') \
                and _host(report.host) != _host(here) \
                and report.host not in said:
            said.add(report.host)
            notes.append(OTHER_HOST % (rel, report.host, here,
                                       evidence_reader.os_word(system)))
    return stops, notes


def _another_kind(full, why):
    """True where a file `_read_one` refused for `why` parses all the same:
    XML with another root, or JSON, whole or line by line, with no
    `Action`."""
    if why != NOT_A_REPORT:
        return False
    try:
        with open(full, 'rb') as handle:
            text = content(handle.read())
    except (IOError, OSError):
        return False
    if not text:
        return False
    if text[:1] in ('<', b'<') or isinstance(text, bytes):
        # `sniff` parsed it: a file it could not parse is `CUT_XML`.
        return True
    for parts in ([text], [line for line in text.splitlines()
                           if line.strip()]):
        try:
            for part in parts:
                json.loads(part)
            return True
        except ValueError:
            continue
    return False


def _read_folder(full, given):
    """`(reports, problems)` for a folder: each file at its top level that
    is a report, and a `NOT_READ` line for each that should be one and
    cannot be parsed."""
    reports, problems = [], []
    lead = given.replace(os.sep, '/').rstrip('/') + '/'
    for name in sorted(os.listdir(full)):
        path = os.path.join(full, name)
        if not os.path.isfile(path):
            continue
        report, why = _read_one(path)
        if report is not None:
            reports.append(report)
        elif why == CUT_LINE or os.path.splitext(name)[1].lower() \
                in REPORT_EXTENSIONS and not _another_kind(path, why):
            problems.append(NOT_READ % (lead + name, why))
    if not reports and not problems:
        problems.append(NOT_READ % (given, NO_REPORT_IN))
    return reports, problems


def read_given(paths, working, facts=()):
    """`(reports, problems, facts)` for the paths given, each named from the
    folder `working`; `facts`, one entry per path, comes back one per
    report. `problems` is one `NOT_READ` line per file that cannot be
    read; with any, nothing is to be written."""
    reports, problems, placed = [], [], []
    facts = list(facts) or [{} for _path in paths]
    for given, fact in zip(paths, facts):
        full = os.path.abspath(os.path.join(working, given))
        if os.path.isdir(full):
            found, unread = _read_folder(full, given)
            for report in found:
                report.given = given
            reports.extend(found)
            placed.extend(fact for _report in found)
            problems.extend(unread)
            continue
        if not os.path.isfile(full):
            problems.append(NOT_READ % (given, NOT_THERE))
            continue
        report, why = _read_one(full)
        if report is None:
            problems.append(NOT_READ % (given, why))
        else:
            report.given = given
            reports.append(report)
            placed.append(fact)
    return reports, problems, placed


def _case_name(case):
    """How a line names one case: `<class or file>::<name>`."""
    where = case.classname or case.file or case.package or ''
    return '%s::%s' % (where, case.name) if where else case.name


# ---------------------------------------------------------------------------
# The tie
# ---------------------------------------------------------------------------

class Tied(object):
    """What the reports tie to in one project: `runs`, one
    `purlin_run.SuiteRun` per suite with a marked file, and `cases`,
    `{(report index, case index): [(suite name, (path, test line))]}` for
    every case tied."""

    def __init__(self):
        self.runs = []
        self.cases = {}


def tie(project_root, suites, scan, reports, run_root=None):
    """`Tied` for one project: each report tied once per suite, over the
    marked files that suite holds, its names read from the suite's
    `cwd`. `run_root`, the project the run started in where it is another,
    a parent: a path read from there names the project from that folder,
    and loses that lead too."""
    import purlin_run
    tied = Tied()
    for suite in suites:
        if suite.format == 'exit':
            continue
        here = {path: found for path, found in scan.items()
                if markers_module.suite_of(path, suites) is suite}
        if not here:
            continue
        done = purlin_run.SuiteRun(suite)
        _folder, lead = purlin_run.suite_folder(project_root, suite)
        for number, report in enumerate(reports):
            proxy = markers_module.Suite(suite.name, suite.run, suite.report,
                                         report.fmt, suite.files, suite.cwd,
                                         suite.lead)
            copies = [copy.copy(case) for case in report.cases]
            for index, case in enumerate(copies):
                case.source = report.rel(project_root)
                # Which case of which report it is, so a case two
                # projects tie can be taken out of both.
                case.key = (number, index)
            copies = reports_module.from_folder(copies, lead)
            if run_root and os.path.realpath(run_root) != \
                    os.path.realpath(project_root):
                child = os.path.relpath(os.path.realpath(project_root),
                                        os.path.realpath(run_root))
                copies = reports_module.from_folder(
                    copies, child.replace(os.sep, '/') + '/')
            outcomes, problems = reports_module.tie(project_root, proxy,
                                                    copies, here)
            for key, found in outcomes.items():
                done.outcomes.setdefault(key, []).extend(found)
                for outcome in found:
                    outcome.key = outcome.case.key
                    tied.cases.setdefault(outcome.key, []).append(
                        (suite.name, key))
            for key, reasons in purlin_run.skip_reasons(
                    project_root, proxy, copies, here).items():
                done.reasons.setdefault(key, []).extend(reasons)
            done.problems.extend(line for line in problems
                                 if line not in done.problems)
            done.hashes[report.rel(project_root)] = report.sha
        tied.runs.append(done)
    return tied


def drop_cases(tied, keys):
    """Take the cases `keys` names, `(report index, case index)` pairs, out
    of `tied`'s outcomes."""
    for run in tied.runs:
        for test, found in list(run.outcomes.items()):
            run.outcomes[test] = [outcome for outcome in found
                                  if getattr(outcome, 'key', None)
                                  not in keys]


def none_tied_lines(project_root, reports, tied_keys, suites, scan,
                    twice=()):
    """`(lines, failed)`: one `NONE_TIED` line per report none of whose cases
    is in `tied_keys`, a set of `(report index, case index)`, and whether a
    path given holds no report that ties one. `suites` and `scan` are the
    project's, which say why. The case keys `twice` two projects tied, which
    has a line of its own."""
    lines, ties = [], {}
    for number, report in enumerate(reports):
        tied = any(key[0] == number for key in tied_keys)
        ties[report.given] = ties.get(report.given) or tied
        if not tied and not any(key[0] == number for key in twice):
            lines.append(NONE_TIED % (
                report.rel(project_root), len(report.cases),
                _why_none(project_root, report, suites, scan)))
    return lines, not all(ties.values())


def _named_file(case):
    """The test file a case names, as its report spells it, or None: its
    `file`, or its class where that is a path or a dotted Python module."""
    if case.file:
        return case.file
    name = case.classname or ''
    if reports_module._PATHLIKE.search(name):
        return name
    parts = name.split('.')
    while parts and parts[-1][:1].isupper():
        parts.pop()
    return '/'.join(parts) + '.py' if len(parts) > 1 else None


def _why_none(project_root, report, suites, scan):
    """Why no case of a report ties, from the first test file it names."""
    named = next(filter(None, map(_named_file, report.cases)), None)
    if named is None:
        return NAMES_NO_FILE
    path = reports_module._normalise_file(project_root, named)
    known = set(markers_module.test_files(project_root, suites)) | set(scan)
    if path in known:
        return NAMED_UNMARKED % path
    here = sorted(one for one in known if one.endswith('/' + path)
                  or path.endswith('/' + one))
    if here:
        return NAMED_FROM_ELSEWHERE % (path, here[0])
    globs = [glob for suite in suites for glob in suite.files]
    return NAMED_NO_FILE % (path, ', '.join(globs[:3]) + (
        ' and %d more' % (len(globs) - 3) if len(globs) > 3 else ''))


# ---------------------------------------------------------------------------
# A report older than the code
# ---------------------------------------------------------------------------

def differing(project_root, commit):
    """The files whose content here is not `commit`'s, or that git neither
    tracks nor ignores, by path from the git top folder, sorted."""
    top = projects_module.toplevel(project_root) or project_root
    said = projects_module._git(
        top, '-c', 'core.quotepath=false', 'diff', '--name-only', '-z',
        '--no-renames', commit)
    return sorted({path for path in (said or '').split('\0') if path}
                  | set(fingerprint_module.loose_files(project_root)))


def written(project_root):
    """`{path from the git top folder: the second it was last written in}`
    for each file git does not ignore."""
    top = projects_module.toplevel(project_root) or project_root
    said = projects_module._git(top, '-c', 'core.quotepath=false',
                                'ls-files', '-z')
    out = {}
    for path in set((said or '').split('\0')) | set(
            fingerprint_module.loose_files(project_root)):
        try:
            out[path] = int(os.lstat(
                os.path.join(top, *path.split('/'))).st_mtime)
        except OSError:
            continue
    return out


def tied_features(project_root, features, scan, tied):
    """`{report number: {feature}}`: the features each report's cases speak
    for, an anchor of a project with children, which no report records, left
    out."""
    whole = not projects_module.children(project_root)
    held = {}
    for path, read in scan.items():
        for test in read.tests:
            held[(path, test.line)] = {
                marker.feature for marker in test.markers
                if marker.feature in features and (
                    whole or not features[marker.feature].get('is_anchor'))}
    names = {}
    for (number, _index), places in tied.cases.items():
        for _suite, key in places:
            if held.get(key):
                names.setdefault(number, set()).update(held[key])
    return names


def other_code(project_root, features, scan, names, reports):
    """`{feature: ([report number, ...], path)}`: the reports refused for
    each feature, `path` a file of the feature's spec, scope or marked tests
    that was another when they ran. Where a report's commit was given that is
    a file holding something else here than there, else one written here after
    the report was taken. `names` is `tied_features`' answer."""
    import listing
    given = {os.path.realpath(report.full) for report in reports}
    top = projects_module.toplevel(project_root) or project_root
    times = None
    found, reaches = {}, {}
    for number in sorted(names):
        report = reports[number]
        if report.commit:
            paths = differing(project_root, report.commit)
        else:
            times = written(project_root) if times is None else times
            paths = [path for path, at in times.items() if at > report.taken]
        paths = tuple(sorted(
            path for path in paths if os.path.realpath(
                os.path.join(top, *path.split('/'))) not in given))
        if paths not in reaches:
            reaches[paths] = listing.Reach(project_root, paths, scan)
        for name in sorted(names[number]):
            path = reaches[paths].first(name, features.get(name) or {})
            if path is not None:
                found.setdefault(name, ([], path))[0].append(number)
    return found


def old_for_lines(project_root, reports, older):
    """One `OLD_FOR` line per feature of `other_code`'s answer, or
    `OTHER_CODE` where the report's commit was given."""
    lines = []
    for name in sorted(older):
        numbers, path = older[name]
        first = reports[numbers[0]]
        said = first.rel(project_root)
        if len(numbers) > 1:
            said = AND_MORE % (said, len(numbers) - 1)
        inside = projects_module.to_project_paths(project_root, [path])
        if first.commit:
            lines.append(OTHER_CODE % (said, name, first.commit[:7],
                                       inside[0] if inside else path)
                         + DO_AGAIN)
            continue
        lines.append(OLD_FOR % (said, name, _iso(first.taken),
                                inside[0] if inside else path)
                     + ('' if first.zoned else ZONELESS) + DO_AGAIN)
    return lines


def without(tied, numbers):
    """`tied`'s runs with the cases of the reports `numbers` left out."""
    runs = []
    for run in tied.runs:
        run = copy.copy(run)
        run.outcomes = {
            test: [outcome for outcome in found
                   if getattr(outcome, 'key', (None,))[0] not in numbers]
            for test, found in run.outcomes.items()}
        runs.append(run)
    return runs


# ---------------------------------------------------------------------------
# What is recorded
# ---------------------------------------------------------------------------

def dirty_paths(project_root, reports):
    """What git lists as changed or untracked, file by file, outside
    Purlin's records and the report files given, sorted."""
    given = {os.path.realpath(report.full) for report in reports}
    entries = projects_module.status_entries(
        project_root, '--no-renames', '--untracked-files=all')
    top = projects_module.toplevel(project_root) or project_root
    prefix = projects_module.git_prefix(project_root)
    found = set()
    for _code, path in entries or ():
        if projects_module.is_record(path):
            continue
        full = os.path.realpath(os.path.join(project_root, path)) \
            if not prefix else os.path.realpath(os.path.join(top, prefix,
                                                             path))
        if full in given:
            continue
        found.add(path)
    return sorted(found)


def dirty_line(paths):
    if not paths:
        return None
    if len(paths) == 1:
        return DIRTY_ONE % paths[0]
    return DIRTY_MANY % (len(paths), paths[0])


def _taken_words(reports):
    """When the earliest of the reports was taken, as an entry's
    `from_report` holds it, empty where one of them holds no time."""
    reports = list(reports)
    if not reports or not all(report.timed for report in reports):
        return ''
    return _iso(min(report.taken for report in reports))


def _commit(reports):
    """The commit the reports ran on, as `--on-commit` gave it: empty where
    one of them was given none, or two were given different ones."""
    named = {report.commit or '' for report in reports}
    return named.pop() if len(named) == 1 else ''


def _machines(reports):
    """The machine the reports ran on, or each of them, by name."""
    return ', '.join(sorted({report.machine or evidence_writer.local_machine()
                             for report in reports}))


def tied_ids(scan, tied):
    """`{(feature, id): {report number}}`: the reports holding a case of a
    test the marker is tied to."""
    held = {(path, test.line): [marker.key() for marker in test.markers]
            for path, read in scan.items() for test in read.tests}
    found = {}
    for (number, _index), places in tied.cases.items():
        for _suite, key in places:
            for marker in held.get(key) or ():
                found.setdefault(marker, set()).add(number)
    return found


def failed_since(project_root, name, os_name, source, fingerprint, taken):
    """`{id: when}`: the proofs of `taken`, `{id: when its report was taken}`,
    that a result held here says failed later than that, over the files as
    they are now."""
    section = ((evidence_writer.read_file(project_root, source, name) or {})
               .get('platforms') or {}).get(os_name)
    if not isinstance(section, dict) or not evidence_reader.check(
            section, fingerprint)['current']:
        return {}
    found = {}
    for entry in section.get('proofs') or ():
        at = str((entry.get('carried') or entry.get('from_report')
                  or section).get('at') or '')
        if entry.get('result') == 'fail' and at > taken.get(entry.get('id'), at):
            found[entry['id']] = max(at, found.get(entry['id'], ''))
    return found


def record(project_root, features, indexes, reports, os_name, source, commit,
           dirty, older=None, given=None):
    """`(sections, lines, updated, failed)` for one project.

    `indexes(numbers)` is `purlin_run.marker_results`' answer over the tied
    runs, the reports `numbers` left out; `older` is `{feature: numbers}`,
    the reports each feature leaves out. `reports` is `{number: Report}` and
    `given` `{(feature, id): numbers}`, the reports holding its tests.
    `sections` is `{feature: section}` for each feature a report holds a
    test of; `lines` what to print of them; `updated` the number of proofs
    the reports updated; `failed` true where a recorded test failed, or one a
    report passes failed since.
    """
    import purlin_run
    older = older or {}
    in_reports = {}
    for name in [None] + sorted(older):
        # Every feature but those `older` names, then each of those.
        for (feature, marker_id), entries in indexes(
                older[name] if name else ()).items():
            if feature not in features or (
                    (feature != name) if name else (feature in older)):
                continue
            for entry in entries:
                if entry.get('reported') is not None \
                        and not entry.get('held'):
                    in_reports.setdefault(feature, set()).add(marker_id)
    with_children = bool(projects_module.children(project_root))
    runner = purlin_run.runner_name(project_root)
    markers = fingerprint_module.marker_index(project_root)
    sections, lines = {}, []
    updated = 0
    failed = False
    for name in sorted(in_reports):
        info = features.get(name) or {}
        if info.get('is_anchor') and with_children:
            lines.append(ANCHOR_IN_PARTS % name)
            continue
        by_rule = info.get('proofs_by_rule') or {}
        ids = sorted(info.get('proofs') or {}) + [
            rule_id for rule_id in info.get('rule_order') or ()
            if not by_rule.get(rule_id)]
        left_out = older.get(name) or ()
        index = indexes(left_out)
        listed = [{'path': report.rel(project_root), 'sha256': report.sha}
                  for number, report in sorted(reports.items())
                  if number not in left_out]
        entries = {}
        fingerprint = fingerprint_module.fingerprint(project_root, name,
                                                     features, markers)
        # A report that holds no time was taken no later than its file was
        # written, which is what its `taken` says.
        taken = {marker_id: _iso(min(
            [reports[number].taken for number in
             (given or {}).get((name, marker_id)) or ()
             if number in reports and number not in left_out]
            or [time.time()]))
            for marker_id in in_reports[name]
            if not any(entry.get('status') == reports_module.FAIL
                       for entry in index.get((name, marker_id), []))}
        since = failed_since(project_root, name, os_name, source, fingerprint,
                             taken)
        if since:
            # The feature stays as it was: a section made without the failure
            # would let the same report in the next time.
            failed = True
            lines.extend(FAILED_SINCE % (name, marker_id, taken[marker_id],
                                         at) + DO_AGAIN
                         for marker_id, at in sorted(since.items()))
            continue
        for marker_id in ids:
            found = index.get((name, marker_id), [])
            if not found:
                continue
            # A test not in the reports keeps what it had.
            entries[marker_id] = [
                entry if entry.get('reported') is not None else
                dict(entry, held=True, keep='report') for entry in found]
        entries = purlin_run.keep_slow_results(project_root, name, os_name,
                                               fingerprint, entries, source,
                                               dirty=dirty, any_command=True)
        kept, stale = {}, 0
        for marker_id, found in entries.items():
            if marker_id in in_reports[name]:
                mine = [reports[number] for number in
                        (given or {}).get((name, marker_id)) or ()
                        if number in reports and number not in left_out]
                took = {'at': _taken_words(mine), 'machine': _machines(mine),
                        'commit': _commit(mine)}
                entries[marker_id] = [
                    entry if entry.get('reported') is None
                    or entry.get('keep') else dict(entry, from_report=took)
                    for entry in found]
                continue
            stale += any(entry.get('kept') for entry in found)
            for entry in found:
                carried = entry.get('carried')
                if isinstance(carried, dict) and not entry.get('models'):
                    kept.setdefault(marker_id, carried.get('commit') or '')
        mine = sorted(in_reports[name])
        updated += len(mine)
        failed = failed or any(
            entry.get('status') == reports_module.FAIL
            for marker_id in mine for entry in entries.get(marker_id) or ())
        if kept:
            lines.append(UPDATED_KEPT % (
                name, _plural(len(mine), 'proof', 'proofs'), len(kept),
                sorted(kept.values())[-1][:7]))
        if stale:
            lines.append(UPDATED_STALE % (
                name, _plural(len(mine), 'proof', 'proofs'),
                _plural(stale, 'proof is', 'proofs are')))
        sections[name] = evidence_writer.build_section(
            info, entries, os_name, commit, dirty, runner, fingerprint,
            machine=_machines(report for number, report in reports.items()
                              if number not in left_out),
            reports=listed)
        if any(isinstance(entry.get('carried'), dict)
               for found in entries.values() for entry in found):
            # The results kept are those of the section replaced, and so is
            # the command that took them.
            held = ((evidence_writer.read_file(project_root, source, name)
                     or {}).get('platforms') or {}).get(os_name) or {}
            if held.get('command'):
                sections[name]['command'] = held['command']
    return sections, lines, updated, failed


def keep_reports(project_root, reports):
    """Keep each report file's bytes under its sha256, as a run keeps the
    reports it read, for a sign-off to commit with the package."""
    for report in reports:
        outputs_module.keep(project_root, report.data, report.extension)


# ---------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------

def _project(project_root):
    """`(features, suites, scan)` of one project, or None where it has no
    spec or no suite."""
    from purlin import specs as specs_module
    from config_engine import resolve_config
    features = specs_module.scan_specs(project_root)
    suites, _problems = markers_module.read_suites(
        project_root, resolve_config(project_root))
    if not features or not suites:
        return None
    return features, suites, markers_module.scan(project_root, suites)


def run(project_root, args, working, projects=None):
    """Record the reports `args.from_report` names in `project_root`, and
    with `projects` in each of those folders too. The exit code."""
    import purlin_run
    from purlin import status as status_module
    reports, problems, facts = read_given(args.from_report, working,
                                          args.report_facts)
    notes = []
    if not problems:
        problems, notes = place(project_root, reports, facts)
    if problems:
        for line in problems:
            print(line)
        return 1
    folders = list(projects or [project_root])
    found = {}
    for folder in folders:
        read = _project(folder)
        if read is not None:
            found[folder] = read
    if not found and purlin_run.write_tests_setting(project_root, args):
        read = _project(project_root)
        found = {} if read is None else {project_root: read}
    if not found:
        for line in purlin_run.no_test_command_lines(project_root):
            print(line)
        return 1
    tied = {folder: tie(folder, read[1], read[2], reports, project_root)
            for folder, read in found.items()}
    # A case two projects tie is recorded by neither.
    owners = {}
    for folder, one in tied.items():
        for key in one.cases:
            owners.setdefault(key, []).append(folder)
    twice = {key: places for key, places in owners.items()
             if len(places) > 1}
    for key in sorted(twice):
        case = reports[key[0]].cases[key[1]]
        names = [projects_module.project_label(folder)
                 for folder in twice[key][:2]]
        print(TIED_TWICE % (_case_name(case), names[0], names[1]))
    for folder in tied:
        drop_cases(tied[folder], set(twice))
        tied[folder].cases = {key: places for key, places
                              in tied[folder].cases.items()
                              if key not in twice}
    all_keys = set(owners) - set(twice)
    here = found.get(project_root) or next(iter(found.values()))
    none, nothing = none_tied_lines(project_root, reports, all_keys, here[1],
                                    here[2], twice)
    for line in notes + none:
        print(line)

    # What each feature leaves out: a report of other code than its files.
    speaks = {folder: tied_features(folder, found[folder][0],
                                    found[folder][2], one)
              for folder, one in tied.items()}
    spoken = {number for names in speaks.values() for number in names}
    left_out = {}
    for folder in folders:
        if folder not in found:
            continue
        old = other_code(folder, found[folder][0], found[folder][2],
                         speaks[folder], reports)
        for line in old_for_lines(folder, reports, old):
            print(line)
        left_out[folder] = {name: set(old[name][0]) for name in old}
    # A report no feature takes is recorded nowhere.
    taken = {number: report for number, report in enumerate(reports)
             if number not in spoken or any(
                 number not in left_out[folder].get(name, ())
                 for folder, names in speaks.items()
                 for name in names.get(number, ()))}

    source = 'ci' if args.action == 'ci' else 'local'
    for number in sorted(spoken & set(taken)):
        if not reports[number].timed:
            print(UNTIMED % reports[number].rel(project_root))
    total, recorded, failed = 0, 0, False
    refused = any(left_out.values())
    for folder in folders:
        if folder not in found:
            continue
        features, suites, scan = found[folder]
        kept = {}

        def indexes(numbers, scan=scan, suites=suites, one=tied[folder],
                    kept=kept, features=features):
            numbers = tuple(numbers)
            if numbers not in kept:
                kept[numbers] = purlin_run.marker_results(
                    scan, suites, without(one, numbers))
                purlin_run.hold_ai_results(features, kept[numbers])
            return kept[numbers]
        commit = purlin_run.head_commit(folder)
        dirty = dirty_paths(folder, reports)
        ids = tied_ids(scan, tied[folder])
        written, names = [], set()
        for system in sorted({report.system for report in taken.values()}):
            # Each system's reports make that system's own section.
            group = {number: report for number, report in taken.items()
                     if report.system == system}
            others = set(range(len(reports))) - set(group)
            sections, lines, updated, broke = record(
                folder, features, lambda numbers, others=others:
                indexes(sorted(others | set(numbers))), group, system, source,
                commit, bool(dirty), left_out[folder], ids)
            for line in lines:
                print(line)
            failed = failed or broke
            if not sections:
                continue
            written += [path for path in purlin_run.write_sections(
                folder, features, sections, system, source)
                if path not in written]
            names.update(sections)
            total += updated
        if not names:
            continue
        said = dirty_line(dirty)
        if said:
            print(said)
        keep_reports(folder, taken.values())
        print(evidence_writer.written_line(written, source))
        recorded += len(names)
        if args.commit:
            if source == 'ci':
                evidence_writer.commit_ci(folder, commit)
            else:
                evidence_writer.commit_local(folder, commit)
    print('')
    print(UPDATED % (_plural(total, 'proof', 'proofs'),
                     _plural(recorded, 'feature', 'features'),
                     _plural(len(taken), 'report', 'reports')))
    print('')
    print(status_module.sync_status(project_root))
    return 1 if failed or refused or nothing else 0
