"""Record evidence from the test reports a build already wrote.

    purlin_run.py --test --from-report <path> [--from-report <path> ...]
                  [--commit] [--project-root DIR] [--all-projects]
    purlin_run.py --ci --from-report <path> [...] [--commit] ...

`purlin:test --from-report` writes this machine's section of
`.purlin/evidence/local/`, and `--ci --from-report` writes `ci/`. Nothing is
started: no test command, no AI proof, no audit, and each report file is
left as it was.

**The reports.** Each path is a report file or a folder of them, named from
the working folder. Its format is read from its content (`sniff`): XML whose
root is `testsuites` or `testsuite` is JUnit, XML whose root is `TestRun`
is TRX, and JSON lines carrying `Action` are `go test -json`. A path that
does not exist or holds none of the three stops the run before anything is
written (`NOT_READ`), and the run exits 1.

**The tie.** Each case is tied to a marked test with the tie a run uses
(`reports.tie`), once per suite of the `tests` setting, over the marked
files that suite's `files` patterns hold, the report's names read from the
suite's `cwd` (`reports.from_folder`). A case that ties to no marked test is
ignored; a report none of whose cases ties is named (`NONE_TIED`).

**What is recorded.** A proof whose tests have a case in the reports takes
the result those cases give, as a run reads them. Every other proof of the
feature keeps the result this system's section holds, marked `carried`
(`purlin_run.keep_slow_results`); where that section was taken over another
fingerprint than the one taken now, the entry keeps that fingerprint as its
own `fingerprint`, so its result reads `out of date`. An AI proof is never
taken from a report: its entry is kept the same way. A feature none of
whose tests is in the reports is left as it was. In a project with
children an anchor is not recorded (`ANCHOR_IN_PARTS`): it is proven in
parts by `purlin:test --all`.

The section names `HEAD` as its commit, this host as its machine and the
checkout's git email, and carries `reports`: each report file read, its
path from the project folder and its sha256. A change no commit holds,
outside Purlin's records and the report files given, records the section
with `dirty` true (`DIRTY_ONE`, `DIRTY_MANY`).

**Several projects.** With `--all-projects` each project ties only the
cases of its own test files, and a case two projects both tie is recorded
by neither (`TIED_TWICE`).
"""

import copy
import hashlib
import os
import sys
from xml.etree import ElementTree

_HERE = os.path.dirname(os.path.abspath(__file__))
_MCP_DIR = os.path.join(os.path.dirname(_HERE), 'mcp')
for _path in (_HERE, _MCP_DIR):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import evidence as evidence_writer                           # noqa: E402
import reports as reports_module                             # noqa: E402
from purlin import markers as markers_module                 # noqa: E402
from purlin import outputs as outputs_module                 # noqa: E402
from purlin import projects as projects_module               # noqa: E402

# A path that cannot be read as a report: the path as given, and why.
NOT_READ = '%s: report not read. %s Run purlin:test to run the tests instead.'
NOT_THERE = 'It does not exist.'
NOT_A_REPORT = 'It is not JUnit XML, TRX or go test -json output.'
NO_REPORT_IN = 'It holds no JUnit XML, TRX or go test -json file.'
# A report none of whose cases ties to a marked test: its path from the
# project folder and how many cases it holds.
NONE_TIED = ('%s: 0 of %d cases tie to a marked test. Check its test '
             "tool's report settings in references/supported_frameworks.md.")
# A feature some of whose proofs the reports updated and some of which
# kept their result: the feature, the counts and the commit kept from.
UPDATED_KEPT = '%s: %s updated, %d kept from %s.'
# An anchor of a project with children, which reports do not record.
ANCHOR_IN_PARTS = ('%s: not recorded. An anchor of a project with children '
                   'is proven in parts. Run purlin:test --all.')
# A change no commit holds, outside the records and the reports given.
DIRTY_ONE = ('1 file is not committed, first %s. A sign-off does not take '
             'these results. Commit them and run this again.')
DIRTY_MANY = ('%d files are not committed, first %s. A sign-off does not '
              'take these results. Commit them and run this again.')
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
    extension, and its cases."""

    def __init__(self, full, fmt, data, cases):
        self.full = full
        self.fmt = fmt
        self.data = data
        self.sha = hashlib.sha256(data).hexdigest()
        self.extension = os.path.splitext(full)[1].lower()
        self.cases = cases

    def rel(self, project_root):
        """The file's path from `project_root`, `/` separated."""
        return os.path.relpath(self.full, project_root).replace(os.sep, '/')


def sniff(data):
    """`junit`, `trx`, `gotest` or None for a file's bytes, read from its
    content alone."""
    try:
        text = data.decode('utf-8').lstrip('\ufeff').strip()
    except UnicodeDecodeError:
        return None
    if not text:
        return None
    if text.startswith('<'):
        try:
            root = ElementTree.fromstring(text)
        except ElementTree.ParseError:
            return None
        tag = root.tag.rsplit('}', 1)[-1]
        if tag in ('testsuites', 'testsuite'):
            return 'junit'
        if tag == 'TestRun':
            return 'trx'
        return None
    import json
    seen = False
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            found = json.loads(line)
        except ValueError:
            return None
        if not isinstance(found, dict):
            return None
        seen = seen or 'Action' in found
    return 'gotest' if seen else None


def _read_one(full):
    """`(Report, None)` or `(None, why)` for one file."""
    try:
        with open(full, 'rb') as handle:
            data = handle.read()
    except (IOError, OSError):
        return None, NOT_A_REPORT
    fmt = sniff(data)
    if fmt is None:
        return None, NOT_A_REPORT
    text = data.decode('utf-8').lstrip('\ufeff')
    try:
        cases = reports_module.READERS[fmt](text)
    except (ElementTree.ParseError, ValueError):
        return None, NOT_A_REPORT
    return Report(full, fmt, data, cases), None


def read_given(paths, working):
    """`(reports, problems)` for the paths given, each named from the folder
    `working`. `problems` is one `NOT_READ` line per path that cannot be
    read; with any, nothing is to be written."""
    reports, problems = [], []
    for given in paths:
        full = os.path.abspath(os.path.join(working, given))
        if os.path.isdir(full):
            found = []
            for name in sorted(os.listdir(full)):
                path = os.path.join(full, name)
                if os.path.isfile(path):
                    report, _why = _read_one(path)
                    if report is not None:
                        found.append(report)
            if not found:
                problems.append(NOT_READ % (given, NO_REPORT_IN))
            reports.extend(found)
            continue
        if not os.path.isfile(full):
            problems.append(NOT_READ % (given, NOT_THERE))
            continue
        report, why = _read_one(full)
        if report is None:
            problems.append(NOT_READ % (given, why))
        else:
            reports.append(report)
    return reports, problems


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


def none_tied_lines(project_root, reports, tied_keys):
    """One `NONE_TIED` line per report none of whose cases is in
    `tied_keys`, a set of `(report index, case index)`."""
    lines = []
    for number, report in enumerate(reports):
        if not any(key[0] == number for key in tied_keys):
            lines.append(NONE_TIED % (report.rel(project_root),
                                      len(report.cases)))
    return lines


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


def record(project_root, features, index, reports, os_name, source, commit,
           dirty):
    """`(sections, lines, updated, failed)` for one project.

    `index` is `purlin_run.marker_results`' answer over the tied runs.
    `sections` is `{feature: section}` for each feature a report holds a
    test of; `lines` what to print of them; `updated` the number of proofs
    the reports updated; `failed` true where a recorded test failed.
    """
    import purlin_run
    from purlin import fingerprint as fingerprint_module
    purlin_run.hold_ai_results(features, index)
    in_reports = {}
    for (name, marker_id), entries in index.items():
        for entry in entries:
            if entry.get('reported') is not None and not entry.get('held'):
                in_reports.setdefault(name, set()).add(marker_id)
    with_children = bool(projects_module.children(project_root))
    runner = purlin_run.runner_name(project_root)
    machine = evidence_writer.local_machine()
    markers = fingerprint_module.marker_index(project_root)
    listed = [{'path': report.rel(project_root), 'sha256': report.sha}
              for report in reports]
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
        entries = {}
        for marker_id in ids:
            found = index.get((name, marker_id), [])
            if not found:
                continue
            if marker_id not in in_reports[name]:
                # Its test is not in the reports: it keeps what it had.
                found = [dict(entry, held=True) for entry in found]
            entries[marker_id] = found
        fingerprint = fingerprint_module.fingerprint(project_root, name,
                                                     features, markers)
        entries = purlin_run.keep_slow_results(project_root, name, os_name,
                                               fingerprint, entries, source,
                                               keep_stale=True)
        kept = {}
        for marker_id, found in entries.items():
            if marker_id in in_reports[name]:
                continue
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
        sections[name] = evidence_writer.build_section(
            info, entries, os_name, commit, dirty, runner, fingerprint,
            machine=machine, reports=listed)
        if any(isinstance(entry.get('carried'), dict)
               for marker_id, found in entries.items()
               if marker_id not in in_reports[name] for entry in found):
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
    reports, problems = read_given(args.from_report, working)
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
    all_keys = set(owners) - set(twice)
    for line in none_tied_lines(project_root, reports, all_keys):
        print(line)

    os_name = purlin_run.host_os()
    source = 'ci' if args.action == 'ci' else 'local'
    total, recorded, failed = 0, 0, False
    for folder in folders:
        if folder not in found:
            continue
        features, suites, scan = found[folder]
        index = purlin_run.marker_results(scan, suites, tied[folder].runs)
        commit = purlin_run.head_commit(folder)
        dirty = dirty_paths(folder, reports)
        sections, lines, updated, broke = record(
            folder, features, index, reports, os_name, source, commit,
            bool(dirty))
        for line in lines:
            print(line)
        if not sections:
            continue
        said = dirty_line(dirty)
        if said:
            print(said)
        paths = purlin_run.write_sections(folder, features, sections,
                                          os_name, source)
        keep_reports(folder, reports)
        print(evidence_writer.written_line(paths, source))
        total += updated
        recorded += len(sections)
        failed = failed or broke
        if args.commit:
            if source == 'ci':
                evidence_writer.commit_ci(folder, commit)
            else:
                evidence_writer.commit_local(folder, commit)
    print('')
    print(UPDATED % (_plural(total, 'proof', 'proofs'),
                     _plural(recorded, 'feature', 'features'),
                     _plural(len(reports), 'report', 'reports')))
    print('')
    print(status_module.sync_status(project_root))
    return 1 if failed else 0
