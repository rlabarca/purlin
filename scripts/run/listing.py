"""What a run would start, starting nothing: `purlin:test --list`.

    purlin_run.py --list [--feature NAME ... | --all] [--json]
    purlin_run.py --list --against [REF] [--json]

Both take `--project` and `--all-projects`. No test, no AI proof and no
audit is started, and nothing is written.

**What a run would start.** The features are the ones `purlin_run`'s own
`run_selection` answers for the same command line, so the listing and the
run cannot differ, and so are the tests: `slow_plan` says which a run leaves
out and `ai_proofs_started` which AI proofs it starts. With `--all`, a
child project also lists each anchor of a project above whose part over it
the run would prove (`inherited_parts`). The reasons are the run's; one a run
gives no reason for, under `--all` or `--feature`, has one of `NAMED`,
`EVERY_ANCHOR`, `NO_LOCAL_RUN`, `NOT_COMMITTED`, `FROM_REPORT` and
`NOT_ALL_PASS`, or says which part or that the test command changed since.

**What the branch changed.** With `--against` the answer is static. It
compares the merge base of `HEAD` and the ref with the working tree, once
for every project, by the names git gives: `git diff --name-only`, and
`git ls-files --others` for untracked files. A feature is listed where its
spec file, a file under its `> Scope:` or a test file carrying one of its
markers is among them; an anchor, whose code is the project, where any file
its fingerprint reads is. The merge base's copy of each changed test file is
read too, so one the branch deleted, renamed or took a marker out of lists
the feature it spoke for, and where the settings file changed, a feature is
listed whose tests another command now runs (`Base`). No evidence is read,
no fingerprint taken and no history walked. A file is compared whole, so an
edit to a spec's description lists its feature. A helper no scope names, a
`conftest.py` among them, is not seen. Slow and AI proofs are listed with
their tags, since no run is being foretold.

**The text.** One line per feature (`FEATURE_LINE`), then a line per
untracked file that selected one and the run's line for the slow proofs it
leaves out, then the count (`LISTED`). A feature of another project is named
`<project>:<feature>`, as a command takes it.

**`--json`.** One object: `references/purlin_commands.md`, "What a run would
start", is its contract. Every line that is not part of it goes to stderr.

**The exit code.** 0, whether or not anything is listed. 1 where the ref
cannot be compared, where `--against` finds no branch to compare with, and
where `purlin:test` would stop before any test: the settings file, or, without
`--against`, no spec or no test command. No object is printed then.
"""

import json
import os
import posixpath
import re
import subprocess
import sys

import purlin_run
from purlin import cache as cache_module
from purlin import collisions as collisions_module
from purlin import drift as drift_module
from purlin import evidence as evidence_reader
from purlin import fingerprint as fingerprint_module
from purlin import markers as markers_module
from purlin import nested as nested_module
from purlin import projects as projects_module
from purlin import specs as specs_module
from purlin import status as status_module

# One feature: its name, its reason, then its proofs and their test files.
FEATURE_LINE = '%s: %s. %s.'
PROOFS_IN = '%s in %s'
# How many proofs of the same files the line names before it counts the rest;
# `--json` names every one.
PROOFS_SHOWN = 10
AND_MORE = '%s and %d more'
NO_TESTS = 'It has no marked test'
# The reasons a run gives none for: a feature named on the command line,
# and what `--all` runs whose results are over the files as they are now.
NAMED = 'named'
EVERY_ANCHOR = 'an anchor, which --all always runs'
NO_LOCAL_RUN = 'no run on %s in .purlin/evidence/local yet'
NOT_COMMITTED = 'its results were taken with changes not committed'
NOT_ALL_PASS = 'its results are not all passes'
FROM_REPORT = 'its results are from a report with no %s'
# `fingerprint.CHANGED_SINCE`'s part where another command took the results,
# in the words of the status's last line, and the reason for a test file the
# branch deleted or renamed.
COMMAND = 'test command'
FILE_REMOVED = 'a test file was removed since %s'
# The last line.
LISTED = 'Listed %d of %s: %s in %s. Nothing was run. Run %s to run them.'
LISTED_NONE = 'Listed 0 of %s. Nothing was run.'
# `--against`: nothing the branch changed, no branch to compare with, and a
# comparison git did not make.
NOTHING_CHANGED = ('No spec, no file under a > Scope: and no marked test '
                   'differs from the merge base with %s.')
NO_BRANCH = collisions_module.NO_BRANCH
NOT_COMPARED = ('%s: git could not compare it with the working tree. Run '
                'git diff --name-only %s to see why.')


class Stopped(Exception):
    """What a run would stop on before any test: its lines, and the exit
    code, 2 where a feature named is no spec's."""

    def __init__(self, lines, code=1):
        Exception.__init__(self)
        self.lines = lines
        self.code = code


def _count(number, word):
    return '%d %s' % (number, word if number == 1 else word + 's')


# ---------------------------------------------------------------------------
# One feature's entry
# ---------------------------------------------------------------------------

def _ties(scan):
    """`{(feature, id): [(path, test)]}` for every marker a test carries,
    the test None for a file that is one test."""
    found = {}
    for path in sorted(scan):
        read = scan[path]
        held = ([(None, read.markers)] if read.whole
                else [(test, test.markers) for test in read.tests])
        for test, markers in held:
            for marker in markers:
                found.setdefault(marker.key(), []).append((path, test))
    return found


def _tags(proof):
    """A proof's tags that say when and where its test is started."""
    tags = ['slow'] if proof.get('slow') else []
    if proof.get('ai'):
        tags.append('ai')
    if proof.get('env'):
        tags.append('env(%s)' % proof['env'])
    return tags


def _project(project_root):
    """The name a project's status opens on, read once per listing."""
    return projects_module.kept_now(
        'name', project_root,
        lambda: nested_module.display_name(project_root))


def _entry(project_root, name, reason, info, ties, starts=None):
    """One listed feature. `starts(key, path, test)` says whether the run
    starts that test; every test is started where it is None."""
    prefix = projects_module.git_prefix(project_root)
    proofs = info.get('proofs') or {}
    entry = {'project': _project(project_root),
             'name': name, 'reason': reason, 'proofs': [], 'left_out': []}
    ids = [marker_id for feature, marker_id in ties if feature == name
           and (marker_id in proofs or marker_id in (info.get('rules') or {}))]
    for marker_id in sorted(set(ids), key=lambda one: (
            one.startswith('RULE-'), int(one.rsplit('-', 1)[1]))):
        split = {'proofs': [], 'left_out': []}
        for path, test in ties[(name, marker_id)]:
            go = starts is None or starts((name, marker_id), path, test)
            split['proofs' if go else 'left_out'].append(
                {'file': prefix + path,
                 'name': markers_module.test_name(path, test)})
        for kind, tests in split.items():
            if tests:
                entry[kind].append({'id': marker_id,
                                    'tags': _tags(proofs.get(marker_id) or {}),
                                    'tests': tests})
    return entry


# ---------------------------------------------------------------------------
# What a run would start
# ---------------------------------------------------------------------------

def _why_all(project_root, name, info, given, os_name):
    """The reason `--all` runs a feature: the one a run with no feature
    named gives where it gives one, else what `fingerprint.carry_plan` read
    in its `local` results."""
    if given:
        return '; '.join(given)
    if info.get('is_anchor'):
        return EVERY_ANCHOR
    section = ((evidence_reader.load(project_root, name)['files'].get('local')
                or {}).get('platforms') or {}).get(os_name)
    if not isinstance(section, dict):
        return NO_LOCAL_RUN % evidence_reader.os_word(os_name)
    if section.get('dirty') is True:
        return NOT_COMMITTED
    now = fingerprint_module.fingerprint(project_root, name)
    parts = fingerprint_module.differing_parts(section.get('fingerprint'), now)
    if not parts and not fingerprint_module.same_command(section, now.command):
        parts = [COMMAND]
    if parts:
        since = str(section.get('commit') or 'unknown')[:7]
        return '; '.join(fingerprint_module.CHANGED_SINCE % (
            fingerprint_module.changed_word(section.get('fingerprint'), part),
            since)
                         for part in parts)
    gaps = evidence_reader.report_gaps(section)
    if gaps:
        return FROM_REPORT % ', '.join(gaps)
    return NOT_ALL_PASS


def _would_run(project_root, args):
    """`(entries, how many features the project has, lines)` for one project,
    `lines` those the run prints of them. Raises Stopped where the run stops
    before any test."""
    features = specs_module.scan_specs(project_root)
    if not features:
        if projects_module.children(project_root):
            # Nothing of its own to run, as the run itself reads it.
            return [], 0, []
        raise Stopped(status_module.no_spec_lines(project_root))
    unknown = purlin_run.unknown_specs(args, features)
    if unknown:
        raise Stopped(unknown, 2)
    suites, problems = markers_module.read_suites(project_root)
    lines = [purlin_run.SUITE_PROBLEM % problem for problem in problems]
    if not suites:
        raise Stopped(lines + purlin_run.no_test_command_lines(project_root))
    os_name = purlin_run.host_os()
    selected, _carry, rows = purlin_run.run_selection(project_root, args,
                                                      features, os_name)
    if args.all:
        given = {row['feature']: row['reasons'] for row in
                 fingerprint_module.selection(project_root, features, os_name,
                                              only=selected)}
        reasons = {name: _why_all(project_root, name, features[name],
                                  given.get(name), os_name)
                   for name in selected}
    elif rows is None:
        reasons = {name: NAMED for name in selected}
    else:
        chosen = [row for row in rows if row['selected']]
        reasons = {row['feature']: '; '.join(row['reasons'])
                   for row in chosen}
        lines += purlin_run.untracked_lines(chosen)
        lines += purlin_run.wide_lines(project_root, features, selected,
                                       suites)

    # Which of their tests the run starts, as `purlin_run.main` asks it.
    scan = markers_module.scan(project_root, suites)
    foreign = {(feature, proof_id) for feature, proof_id, _env in
               purlin_run.foreign_env_proofs(features, selected, os_name)}
    started = purlin_run.ai_proofs_started(features, selected, args.all,
                                           foreign=foreign)
    plan = purlin_run.slow_plan(features, scan, suites, only_ai=args.all)

    def starts(key, path, test):
        proof = (features[key[0]].get('proofs') or {}).get(key[1]) or {}
        if proof.get('ai'):
            return key in started
        return (path, test.line if test else None) not in plan.held
    ties = _ties(scan)
    entries = [_entry(project_root, name, reasons[name], features[name], ties,
                      starts) for name in dict.fromkeys(selected)]
    lines += purlin_run.slow_lines(plan, selected, {}, started)
    if args.all and not args.all_projects:
        more, said = _inherited(project_root, os_name)
        entries += more
        lines += said
    return entries, len(features), lines


def _inherited(project_root, os_name):
    """`(entries, lines)` for the anchors of the projects above whose part
    over this one a run with `--all` proves (`purlin_run.inherited_parts`)."""
    entries, lines = [], []
    for found in purlin_run.inherited_parts(project_root, os_name):
        lines += found['lines']
        ancestor = found['ancestor']
        ties = _ties(markers_module.scan(ancestor)) if found['due'] else {}
        for name, _stored, _command in found['due']:
            since = str(found['commits'].get(name) or 'unknown')[:7]
            entries.append(_entry(
                ancestor, name,
                fingerprint_module.CHANGED_SINCE % ('code', since),
                found['features'][name], ties))
    return entries, lines


# ---------------------------------------------------------------------------
# What the branch changed
# ---------------------------------------------------------------------------

def _changed(project_root, base):
    """Every path from the git top folder that differs between the commit
    `base` and the working tree, untracked files included; None where git
    did not answer."""
    top = projects_module.toplevel(project_root)
    differ = fingerprint_module._git_lines(
        top, ['diff', '--name-only', '-z', '--no-renames', base])
    loose = fingerprint_module._git_lines(
        top, ['ls-files', '-z', '--others', '--exclude-standard'])
    if differ is None or loose is None:
        return None
    return sorted(set(differ) | set(loose))


class Changed(object):
    """The paths a branch changed, as one project reads them: `inside`, those
    in its folder, named from there; `own`, those less the ones of the
    projects below it."""

    def __init__(self, project_root, paths):
        self._root = project_root
        prefix = projects_module.git_prefix(project_root)
        self._prunes = projects_module.prune_dirs(project_root)
        self.inside = projects_module.to_project_paths(project_root, paths,
                                                       prefix)
        self.own = set(projects_module.keep_own(self.inside, self._prunes))
        # The rest as git names them from the project's folder, `../x`.
        outside = [posixpath.relpath(path, prefix.rstrip('/'))
                   for path in paths if prefix and not path.startswith(prefix)]
        # What a shared entry may name, from the git top folder.
        self._shared = [posixpath.normpath(prefix + path) for path in
                        projects_module.shared_files(
                            project_root, self.inside + outside)]
        self._outside = outside
        self._answers = {}

    def under(self, scope):
        """True where a `> Scope:` entry of `scope` reaches a changed path,
        read as `fingerprint.expand_scope` reads the entry."""
        return any(self._reached(entry.strip()) for entry in scope or ()
                   if entry.strip())

    def _reached(self, entry):
        if entry not in self._answers:
            self._answers[entry] = self._read(entry)
        return self._answers[entry]

    def _read(self, entry):
        if projects_module.scope_reach(self._root, entry, self._prunes):
            return False
        if projects_module.is_shared(entry):
            paths = self._shared
        else:
            paths = self._outside if entry.startswith('../') else self.own
        entry = posixpath.normpath(entry.strip('/') if entry.strip('/')
                                   else '.')
        paths = [path for path in paths
                 if path == entry or not projects_module.is_written(path)]
        if any(char in entry for char in projects_module._GLOB_CHARS):
            # A glob matches a whole path, `*` within one folder, as git's
            # `:(glob)` does.
            regex = re.compile(markers_module._glob_regex(entry))
            return any(regex.match(path) for path in paths)
        return entry == '.' and bool(paths) or any(
            path == entry or path.startswith(entry + '/') for path in paths)

    def project(self):
        """True where a file an anchor's `code` part reads is among them:
        any in the folder but Purlin's records, the file it writes for the
        agent and the settings files."""
        return any(not projects_module.is_record(path)
                   and not projects_module.is_written(path)
                   and not projects_module.is_settings(path)
                   for path in self.inside)


def changed_parts(changed, name, info, tested):
    """`{part: true where it changed}` for one feature: `changed` is a
    `Changed`, and `tested` the features the changed test files name."""
    return {'spec': info.get('spec_path') in changed.own,
            'code': (changed.project() if info.get('is_anchor')
                     else changed.under(info.get('scope'))),
            'tests': name in tested}


class Reach(object):
    """Which features `paths`, each from the git top folder, reach: one
    whose fingerprint reads any of them, its spec, a file under its
    `> Scope:` or a test file carrying one of its markers."""

    def __init__(self, project_root, paths, scan):
        self._root, self._paths, self._scan = project_root, paths, scan
        self._changed = Changed(project_root, paths)
        self._tested = _tested(scan, self._changed)

    def of(self, name, info):
        return any(changed_parts(self._changed, name, info,
                                 self._tested).values())

    def first(self, name, info):
        """The first of the paths, sorted, that reaches the feature, or
        None. Found by halves, since a checkout may change thousands."""
        if not self.of(name, info):
            return None
        paths = sorted(self._paths)
        while len(paths) > 1:
            half = paths[:len(paths) // 2]
            paths = half if Reach(self._root, half, self._scan).of(
                name, info) else paths[len(half):]
        return paths[0]


def _tested(scan, changed):
    """The features the changed test files carry a marker of."""
    return {feature for path in changed.own & set(scan)
            for feature in scan[path].features()}


class Base(object):
    """What the commit `base` held of one project's tests, where the branch
    changed them: `removed`, the features a test file it no longer has
    carried a marker of; `unmarked`, those a file it still has carried one
    of and no longer does; and `commanded`, those whose tests the `tests`
    setting now runs by another command."""

    def __init__(self, project_root, base, changed, scan):
        prefix = projects_module.git_prefix(project_root)
        suites = markers_module.read_suites(project_root)[0]
        before = None
        if projects_module.CONFIG in changed.inside:
            held = _texts_at(project_root, base,
                             [prefix + projects_module.CONFIG])
            before = self._suites(project_root, held)
        self.removed, self.unmarked, self.commanded = set(), set(), set()
        wanted = {}
        for path in sorted(changed.own):
            suite = markers_module.suite_of(path, before or suites) \
                or markers_module.suite_of(path, suites)
            if suite is not None:
                wanted[prefix + path] = (path, suite.format)
        for full, text in _texts_at(project_root, base, wanted).items():
            path, fmt = wanted[full]
            if 'purlin:' not in text:
                continue
            carried = markers_module.read_text(path, text, fmt).features()
            here = scan[path].features() if path in scan else set()
            gone = not os.path.isfile(os.path.join(project_root,
                                                   *path.split('/')))
            (self.removed if gone else self.unmarked).update(carried - here)
        if before is not None:
            index = markers_module.marker_index(project_root)
            now, then = {'suites': suites}, {'suites': before}
            self.commanded = {
                name for name in index
                if fingerprint_module.command_hash(
                    project_root, name, index, now)
                != fingerprint_module.command_hash(
                    project_root, name, index, then)}

    @staticmethod
    def _suites(project_root, held):
        """The suites of the settings text `held`, or None where the base
        held no settings file that can be read."""
        try:
            config = json.loads(next(iter(held.values()), ''))
        except ValueError:
            return None
        return markers_module.read_suites(project_root, config)[0] \
            if isinstance(config, dict) else None


def _texts_at(project_root, base, paths):
    """`{path from the git top folder: its text}` for each of `paths` the
    commit `base` holds, through one `git cat-file`."""
    paths = [path for path in paths if '\n' not in path]
    if not paths:
        return {}
    try:
        done = subprocess.run(
            ['git', 'cat-file', '--batch'], capture_output=True, timeout=60,
            cwd=projects_module.toplevel(project_root) or project_root,
            input=''.join('%s:%s\n' % (base, path)
                          for path in paths).encode('utf-8'))
    except (subprocess.SubprocessError, OSError):
        return {}
    out, found, at = done.stdout, {}, 0
    for path in paths:
        end = out.find(b'\n', at)
        if end < 0:
            break
        header = out[at:end].split()
        at = end + 1
        if len(header) == 3 and header[1] == b'blob':
            size = int(header[2])
            found[path] = out[at:at + size].decode('utf-8', 'replace')
            at += size + 1
    return found


def _branch_changed(project_root, paths, base):
    """`(entries, how many features the project has)` for one project."""
    features = specs_module.scan_specs(project_root)
    changed = Changed(project_root, paths)
    if not changed.inside and not any(
            projects_module.is_shared(entry) or entry.startswith('../')
            for info in features.values()
            for entry in info.get('scope') or ()):
        return [], len(features)
    scan = markers_module.scan(project_root)
    held = Base(project_root, base, changed, scan)
    tested = _tested(scan, changed) | held.unmarked
    ties = _ties(scan)
    entries = []
    for name in sorted(features):
        info = features[name]
        parts = changed_parts(changed, name, info, tested)
        reasons = [fingerprint_module.CHANGED_SINCE % (part, base[:7])
                   for part in fingerprint_module.PARTS if parts[part]]
        if name in held.removed:
            reasons.append(FILE_REMOVED % base[:7])
        if name in held.commanded:
            reasons.append(fingerprint_module.CHANGED_SINCE % (COMMAND,
                                                               base[:7]))
        if reasons:
            entries.append(_entry(project_root, name, '; '.join(reasons),
                                  info, ties))
    return entries, len(features)


# ---------------------------------------------------------------------------
# What is printed
# ---------------------------------------------------------------------------

def _files(entries):
    return sorted({test['file'] for entry in entries
                   for proof in entry['proofs'] for test in proof['tests']})


def _tests_words(entry):
    """`PROOF-1, PROOF-2 in <file>; PROOF-3 @slow in <file>`, the proofs of
    the same files together."""
    groups = {}
    for proof in entry['proofs']:
        files = tuple(sorted({test['file'] for test in proof['tests']}))
        groups.setdefault(files, []).append(' '.join(
            [proof['id']] + ['@' + tag for tag in proof['tags']]))
    if not groups:
        return NO_TESTS
    return '; '.join(PROOFS_IN % (_shown(ids), ', '.join(files))
                     for files, ids in groups.items())


def _shown(ids):
    if len(ids) <= PROOFS_SHOWN:
        return ', '.join(ids)
    return AND_MORE % (', '.join(ids[:PROOFS_SHOWN]), len(ids) - PROOFS_SHOWN)


def _command(args, entries, names):
    """The command that runs what was listed: with `--against` one for each
    project, since a run takes the features of one."""
    command = 'purlin:test'
    if args.against is not None:
        by_project = {}
        for entry, name in zip(entries, names):
            by_project.setdefault(entry['project'], []).append(name)
        return ' and '.join('%s %s' % (command, ' '.join(found))
                            for found in by_project.values())
    if args.all:
        command += ' --all'
    elif args.features:
        command += ' ' + ' '.join(names)
    if args.all_projects:
        command += ' --all-projects'
    return command


def _text(here, args, entries, total, lines, ref):
    """The listing as lines. A feature of a project other than `here`, the
    one the command was given in, is named with it."""
    label = _project(here)
    names = [entry['name'] if entry['project'] == label
             else '%s:%s' % (entry['project'], entry['name'])
             for entry in entries]
    out = [FEATURE_LINE % (name, entry['reason'], _tests_words(entry))
           for name, entry in zip(names, entries)]
    features = _count(total, 'feature')
    if not entries:
        out.append(purlin_run.NOTHING_TO_RUN if args.against is None
                   else NOTHING_CHANGED % ref)
        return out + lines + [LISTED_NONE % features]
    proofs = sum(len(entry['proofs']) for entry in entries)
    return out + lines + [LISTED % (
        len(entries), features, _count(proofs, 'proof'),
        _count(len(_files(entries)), 'test file'),
        _command(args, entries, names))]


@projects_module.snapshot
@cache_module.reading
def run(project_root, args):
    """Print the listing the command line asks for. The exit code."""
    def aside(line):
        print(line, file=sys.stderr if args.json else sys.stdout)

    def from_here(folder, said):
        # A command a line of a project below names, as given from here.
        return said if folder == project_root else [
            projects_module.with_project(
                line, projects_module.project_label(folder)) for line in said]

    folders = [project_root]
    if args.all_projects:
        folders = purlin_run.projects_below(project_root) + folders
    for folder in folders:
        stopped = purlin_run.settings_stop(folder)
        if stopped:
            aside(stopped)
            return 1
    older = next(filter(None, map(status_module.older_plugin, folders)), None)
    if older:
        aside(older)

    against = None
    if args.against is not None:
        ref = args.against or drift_module.base_branch(project_root)
        against = {'ref': ref, 'merge_base': None}
        if not ref:
            aside(NO_BRANCH)
            return 1
        base, why = collisions_module.against(project_root, ref)
        paths = None if why else _changed(project_root, base)
        if paths is None:
            aside(why or NOT_COMPARED % (ref, base[:7]))
            return 1
        against['merge_base'] = base

    entries, total, lines = [], 0, []
    code = 0
    for folder in folders:
        try:
            if against:
                found, count = _branch_changed(folder, paths, base)
                said = []
            else:
                found, count, said = _would_run(folder, args)
        except Stopped as stopped:
            code = max(code, stopped.code)
            if stopped.code == 2:
                # A wrong command line, said where the run says it.
                print('\n'.join(stopped.lines), file=sys.stderr)
                return code
            if folder != project_root:
                aside(purlin_run.PROJECT_OUTPUT
                      % projects_module.project_label(folder))
            for line in from_here(folder, stopped.lines):
                aside(line)
            continue
        entries += found
        total += count
        lines += from_here(folder, said)
    if args.json:
        for line in lines:
            aside(line)
        if not code:
            _print_json(against, entries)
        return code
    if entries or not code:
        for line in _text(project_root, args, entries, total, lines,
                          against and against['ref']):
            print(line)
    return code


def _print_json(against, entries):
    print(json.dumps({'against': against, 'features': entries,
                      'files': _files(entries)}, indent=2,
                     ensure_ascii=False))
