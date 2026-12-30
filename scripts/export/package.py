"""The evidence package: one data file describing one version.

`purlin:sign` builds it, and nothing else does: `sign.py` calls `build`,
writes the file with `write` and commits it with the first sign-off of the
version. `sign.py --check FILE` calls `check_file`. This module has no
command line of its own.

The package holds, for every rule, its words, its proofs, its tests, each
result on each operating system with who ran it and on which machine, and
for a result reused the run that took it, what
the audit found, its two statuses, the one kind of work it waits for and
who wrote and last changed its words, its proofs and its tests. A rule whose
every proof is `@manual` has no test, so each of its results reads
`checked at sign-off`. Above them it carries whether the tests are met, the
total, the count that pass, what the audit found over the rules that pass
their tests and have a tested proof, what is left to do, the runs the
results came from, every hand check and every output its results name: each
test report, and each folder holding what an AI produced in one run of an AI
proof's test. Each result lists its tests with what the suite's report held
for each, and each proof tagged `@ai` the models it names, with every run on
each and, where a model graded the output, its grade and its reason. It is
written to

    .purlin/evidence/package/<version>.json

**It is evidence for review.** Purlin hands the package to a regulated
document and sign-off system, which holds the controlled document, the
authority to sign it off and the signature that counts under the regulation.
Purlin makes no claim that the software is compliant.

**It reads what git holds.** The package is built from a checkout of the
commit the evidence was taken at, so evidence that is written and not
committed is left out and named in the package's `warnings`. That commit is
`HEAD`, stepping back over any commit that changed nothing but a file under
the package folder, a sign-off included, so the package a tag carries names
the commit below it.

**The same commit always gives the same bytes.** Keys are sorted within
every object except the top level, which keeps the order the format names;
lists keep a fixed order; nothing records when the package was built; the
file is UTF-8 with `\\n` line ends and a trailing newline on every operating
system. The `fingerprint` field is the sha256 of the file's own bytes with
that field set to the empty string.

**The same version of the code.** A result counts for a sign-off only where
every commit from the one its section names to the package's `commit`
changes nothing but Purlin's records, the files under `.purlin/evidence/`
and `.purlin/runtime/` at any depth, read by `only_records_between`:
`same_code`. A commit to the project's own `.purlin/config.json` is passed
over too, while the feature's tests are still run by the command that took
the result. A result a run reused is recorded in a section that
names the run's own commit, so it counts there, and its `carried` names the
run that took it.

**A project with children.** A project whose folder holds other projects
records each direct child's sign-off under `projects`, and `purlin:sign`
refuses it while a direct child is not signed at its code:
`unsigned_children` names them, and `must_sign_first` lists, deepest first,
every project below that must sign before it. A commit inside a child's
folder is a commit in this project's folder, so it puts this project's
sign-off out of date too.

`references/formats/package_format.md` holds every field.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = os.path.dirname(_HERE)
for _path in (os.path.join(_SCRIPTS, 'mcp'),):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from purlin import (PURLIN_VERSION,                            # noqa: E402
                    evidence as evidence_module,
                    facts as facts_module,
                    fingerprint as fingerprint_module,
                    markers as markers_module,
                    outputs as outputs_module,
                    payload as payload_module,
                    project as project_module,
                    projects as projects_module,
                    signatures as signatures_module,
                    specs as specs_module,
                    states as states_module,
                    summary as summary_module,
                    wording as wording_module)

SCHEMA = 'purlin-package/5'
# The schema Purlin 0.10.3 and before wrote, which holds no `projects`. A
# package in it is checked as it was written.
SCHEMA_4 = 'purlin-package/4'
PACKAGE_DIR = signatures_module.PACKAGE_DIR

# The top-level keys in the order the file carries them. Whether the tests
# are met is what a reader sees first after the schema.
TOP_LEVEL = ('schema', 'met', 'rules', 'steps', 'audit', 'left',
             'purlin_version', 'project', 'version', 'tag', 'commit', 'runs',
             'features', 'hand_checks', 'outputs', 'projects', 'warnings',
             'fingerprint')
# The top-level keys of each schema `check_bytes` reads.
TOP_LEVEL_OF = {SCHEMA: TOP_LEVEL,
                SCHEMA_4: tuple(key for key in TOP_LEVEL if key != 'projects')}

# The refusal while a direct child is not signed at its code: the child's
# path from the git top folder, and its name.
CHILD_NOT_SIGNED = ('No sign-off: the project at %s is not signed at this '
                    'code. Run purlin:sign --project %s.')

CELLS = ('passed', 'strong')

# What a hand check's entry says of it: what each signer saw is in the
# sign-offs beside the package.
CHECKED = 'in the sign-offs'

# The prefix a test's skip reason carries when it found nothing to check.
NOTHING_TO_CHECK = 'nothing to check'

NOT_COMMITTED = '%s is written and not committed; the package leaves it out.'


class PackageError(Exception):
    """The package could not be built or written; the message says why."""


# ---------------------------------------------------------------------------
# git
# ---------------------------------------------------------------------------

def _git(project_root, *args):
    try:
        return subprocess.run(['git'] + list(args), capture_output=True,
                              text=True,
                              encoding='utf-8', errors='replace', cwd=project_root, timeout=120)
    except (subprocess.SubprocessError, OSError) as error:
        return subprocess.CompletedProcess(args, 1, '', str(error))


def _git_out(project_root, *args):
    """What a git command prints, stripped, or '' when it fails."""
    done = _git(project_root, *args)
    return done.stdout.strip() if done.returncode == 0 else ''


def _commit_of(project_root, ref):
    """The full sha `ref` names, or None."""
    if not ref:
        return None
    return _git_out(project_root, 'rev-parse', '--verify', '--quiet',
                    '%s^{commit}' % ref) or None


def _changed_paths(project_root, sha, relative=True, pathspecs=()):
    """The paths the commit `sha` changed, from the project folder and in it
    alone, or, with `relative` false, every path from the git top folder;
    with `pathspecs`, only those they reach."""
    listed = _git(project_root, 'diff-tree', '--no-commit-id', '--name-only',
                  '-r', '--root', *(('--relative',) if relative else ()),
                  '--end-of-options', sha, *(('--',) + tuple(pathspecs)
                                             if pathspecs else ()))
    if listed.returncode != 0:
        return None
    return [line.strip() for line in listed.stdout.splitlines() if line.strip()]


def _elsewhere_only(project_root, sha, reach=None):
    """True where the commit `sha` changed files of the checkout and none in
    the project's folder: another project's commit, which adds no evidence
    to this one. False where it changed a file a shared scope entry of the
    project reaches, `reach` being `code_pathspecs`' answer. Always False at
    the git top folder, where the two readings are the same."""
    if not projects_module.git_prefix(project_root):
        return False
    if reach and _changed_paths(project_root, sha, relative=False,
                                pathspecs=reach):
        return False
    return bool(_changed_paths(project_root, sha, relative=False))


def evidence_commit(project_root, start='HEAD'):
    """The commit the evidence was taken at: `start`, below any package commit.

    A commit that changed nothing but files under the package folder adds no
    evidence, so the walk steps to its parent. The package a tag carries
    therefore names the commit beneath it, and building the package at the
    tag again reads the same commit. In a repository of several projects, a
    commit that changed files elsewhere and none in the project's folder, a
    sibling's or the root's own, adds none either and is stepped over too,
    unless it changed a file a shared scope entry of the project reaches.
    None where there is no commit.
    """
    sha = _commit_of(project_root, start)
    if sha is None:
        return None
    reach = code_pathspecs(project_root)
    while True:
        paths = _changed_paths(project_root, sha)
        if paths == [] and _elsewhere_only(project_root, sha, reach):
            pass
        elif not paths or not all(path.startswith(PACKAGE_DIR + '/')
                                  for path in paths):
            return sha
        parent = _commit_of(project_root, '%s^' % sha)
        if parent is None:
            return sha
        sha = parent


def code_pathspecs(project_root):
    """The pathspecs that reach the project's code where a spec of it names
    a shared path, `/<path>` in its `> Scope:`: its folder and each such
    path (`projects.shared_pathspecs`). None where none does, or at the git
    top folder: the project's folder alone then reaches its code."""
    if not projects_module.git_prefix(project_root):
        return None
    entries = [entry for info in specs_module.scan_specs(project_root).values()
               for entry in info.get('scope') or ()]
    return projects_module.shared_pathspecs(project_root, entries)


def only_records_between(project_root, older, newer, settings=False):
    """True when `older` is `newer`, or an ancestor of it from which every commit up
    to `newer` changes only Purlin's records, the paths under `.purlin/evidence/`
    and `.purlin/runtime/` at any depth (`projects.is_record`). A commit changing
    `.purlin/config.json`, any key of it, changes the code, but where
    `settings` is true, as it is for a result: an edit to the project's own
    settings file outdates no result (`fingerprint`), so it counts as a
    record. A commit changing a file a shared scope entry of the project
    reaches (`code_pathspecs`) changes the code too, though the file lies
    outside the project's folder."""
    older = _commit_of(project_root, older)
    newer = _commit_of(project_root, newer)
    if older is None or newer is None:
        return False
    if older == newer:
        return True
    if _git(project_root, 'merge-base', '--is-ancestor', older,
            newer).returncode != 0:
        return False
    reach = code_pathspecs(project_root)
    listed = _git(project_root, 'log', '-m', '--format=', '--name-only',
                  *(('--relative',) if reach is None else ()),
                  '--end-of-options', '%s..%s' % (older, newer),
                  '--', *(reach or ()))
    if listed.returncode != 0:
        return False
    paths = {line.strip() for line in listed.stdout.splitlines()
             if line.strip()}
    if settings:
        # `git log` names a path from the top folder unless `--relative`.
        paths.discard(('' if reach is None
                       else projects_module.git_prefix(project_root))
                      + '.purlin/config.json')
    return all(projects_module.is_record(path) for path in paths)


def same_code(project_root, section_commit, head=None):
    """only_records_between(section_commit, head or HEAD) for a result, the
    project's own settings file counting as a record; False for an empty
    commit."""
    if not section_commit:
        return False
    return only_records_between(project_root, section_commit, head or 'HEAD',
                                settings=True)


def uncommitted_evidence(project_root):
    """The evidence files, sorted, that are not committed as they stand."""
    listed = _git(project_root, 'status', '--porcelain', '--untracked-files=all',
                  '--', evidence_module.EVIDENCE_DIR)
    if listed.returncode != 0:
        return []
    prefix = projects_module.git_prefix(project_root)
    found = set()
    for line in listed.stdout.splitlines():
        if len(line) <= 3:
            continue
        path = projects_module.strip_prefix(
            prefix, line[3:].strip('"').split(' -> ')[-1])
        if not path:
            continue
        if not path.endswith('.json'):
            continue
        if any(path.startswith('%s/%s/' % (evidence_module.EVIDENCE_DIR, source))
               for source in evidence_module.SOURCES):
            found.add(path)
    return sorted(found)


class _Checkout(object):
    """A checkout of one commit in a temporary folder, removed on close.

    Its folder carries the project's own folder name, so the project name a
    reader works out from it is the project's. Where the project sits in a
    folder of a bigger checkout, the whole checkout is checked out and `root`
    is the same folder inside it.
    """

    def __init__(self, project_root, sha):
        self.project_root = project_root
        self.parent = tempfile.mkdtemp(prefix='purlin-package-')
        prefix = projects_module.git_prefix(project_root).rstrip('/')
        name = os.path.basename(os.path.abspath(project_root)) or 'project'
        self.top = os.path.join(self.parent, 'checkout' if prefix else name)
        self.root = (os.path.join(self.top, *prefix.split('/')) if prefix
                     else self.top)
        added = _git(project_root, 'worktree', 'add', '--detach', '--quiet',
                     '--', self.top, sha)
        if added.returncode != 0:
            shutil.rmtree(self.parent, ignore_errors=True)
            raise PackageError('the commit %s could not be checked out: %s'
                               % (sha[:7], added.stderr.strip()))

    def close(self):
        _git(self.project_root, 'worktree', 'remove', '--force', '--',
             self.top)
        shutil.rmtree(self.parent, ignore_errors=True)
        _git(self.project_root, 'worktree', 'prune')


# ---------------------------------------------------------------------------
# The version
# ---------------------------------------------------------------------------

def project_version(project_root):
    """The VERSION file, package.json, pyproject.toml or the first root *.csproj, in
    that order; None where none states a version."""
    for reader in (_version_file, _package_json, _pyproject, _csproj):
        named = reader(project_root)
        if named:
            return named
    return None


_PACKAGE_JSON = 'package.json'
_PYPROJECT = 'pyproject.toml'
_PYPROJECT_TABLES = ('project', 'tool.poetry')
_TOML_VERSION = re.compile(r'''^version\s*=\s*(["'])(.*?)\1\s*(#.*)?$''')
_CSPROJ_VERSION = re.compile(r'<Version>\s*([^<]*?)\s*</Version>')


def _read(project_root, name):
    try:
        with open(os.path.join(project_root, name), 'r',
                  encoding='utf-8') as handle:
            return handle.read()
    except (IOError, OSError, UnicodeDecodeError):
        return ''


def _version_file(project_root):
    return _read(project_root, 'VERSION').strip()


def _package_json(project_root):
    try:
        data = json.loads(_read(project_root, _PACKAGE_JSON) or '{}')
    except ValueError:
        return ''
    version = data.get('version') if isinstance(data, dict) else None
    return version.strip() if isinstance(version, str) else ''


def _pyproject(project_root):
    text = _read(project_root, _PYPROJECT)
    for table in _PYPROJECT_TABLES:
        inside = False
        for raw in text.splitlines():
            line = raw.strip()
            if line.startswith('['):
                inside = line.split('#', 1)[0].strip() == '[%s]' % table
                continue
            found = _TOML_VERSION.match(line) if inside else None
            if found and found.group(2).strip():
                return found.group(2).strip()
    return ''


def _csproj(project_root):
    try:
        names = sorted(name for name in os.listdir(project_root)
                       if name.endswith('.csproj'))
    except OSError:
        return ''
    for name in names:
        found = _CSPROJ_VERSION.search(_read(project_root, name))
        if found and found.group(1):
            return found.group(1)
    return ''


def package_path(version):
    """`.purlin/evidence/package/<version>.json`, `/` separated."""
    return signatures_module.package_rel(version)


def tag_name(version, project_root=None):
    """`signed/<version>`, or `signed/<name>/<version>` for a child project."""
    if project_root is None:
        return 'signed/%s' % version
    return facts_module.tag_name(project_root, version)


# ---------------------------------------------------------------------------
# The projects below
# ---------------------------------------------------------------------------

def _top_path(project_root):
    """A project's path from the git top folder, `.` at the top."""
    return projects_module.git_prefix(project_root).rstrip('/') or '.'


def signed_here(project_root):
    """The sign-off fact of a project where it reads `signed <version> at
    <sha7>`, else None."""
    fact = facts_module.signoff_fact(project_root)
    return fact if facts_module.is_signed_here(fact) else None


def unsigned_children(project_root):
    """The direct child projects not signed at their code, by path, as
    absolute paths."""
    return [child for child in projects_module.children(project_root)
            if signed_here(child) is None]


def must_sign_first(project_root):
    """Every project below this one that must sign before it, deepest first:
    for each direct child not signed at its code, those below it that must
    sign first, then the child."""
    found = []
    for child in unsigned_children(project_root):
        found.extend(must_sign_first(child))
        found.append(child)
    return found


def child_refusal(project_root):
    """The refusal line naming the first direct child not signed at its
    code, or None where every one is."""
    for child in unsigned_children(project_root):
        return CHILD_NOT_SIGNED % (_top_path(child),
                                   projects_module.project_label(child))
    return None


def _projects(tree):
    """`projects`: one entry per direct child of the project at `tree`, a
    checkout of one commit, by path. The child's sign-off is read as that
    commit holds it, so the same commit gives the same entries."""
    entries = []
    for child in projects_module.children(tree):
        fact = signed_here(child)
        version = fact['version'] if fact else None
        entries.append({
            'name': projects_module.project_label(child),
            'path': _top_path(child),
            'version': version,
            'tag': facts_module.tag_name(child, version) if fact else None,
            'package_fingerprint': (signatures_module.committed_fingerprint(
                child, version) if fact else None),
            'commit': fact['commit'] if fact else None})
    return sorted(entries, key=lambda entry: entry['path'])


# ---------------------------------------------------------------------------
# Building the package
# ---------------------------------------------------------------------------

def build(project_root, version):
    """The package for `version` as a dict, its top-level keys in the format's order."""
    commit = evidence_commit(project_root)
    if commit is None:
        raise PackageError('the project has no commit yet')
    warnings = [NOT_COMMITTED % path
                for path in uncommitted_evidence(project_root)]

    checkout = _Checkout(project_root, commit)
    try:
        tree = checkout.root
        # A warning about a tag passed over is left out: two clones of one
        # commit may hold different tags, and must build the same bytes.
        payload = payload_module.build_payload(tree, generated_by='sign',
                                               tag_warnings=False,
                                               with_projects=False)
        features = specs_module.scan_specs(tree)
        seen = []
        entries = _features(tree, payload, features, commit, seen)
        project = project_module.project_name(tree)
        children = _projects(tree)
    finally:
        checkout.close()

    for warning in payload.get('warnings') or ():
        if warning not in warnings:
            warnings.append(warning)

    left = [dict(item) for item in payload.get('left') or ()]
    summary = payload.get('summary') or {}
    steps = summary.get('steps') or {}
    values = {
        'schema': SCHEMA,
        'met': not any(item.get('kind') in summary_module.BLOCKING
                       for item in left),
        'rules': sum(len(feature['rules']) for feature in entries),
        'steps': dict({'passed': steps.get('passed') or 0,
                       'graded': steps.get('graded') or 0},
                      **({'at_bar': steps['at_bar']}
                         if steps.get('at_bar') else {})),
        'audit': audit_counts(entries),
        'left': left,
        'purlin_version': PURLIN_VERSION,
        'project': project,
        'version': version,
        'tag': tag_name(version, project_root),
        'commit': commit,
        'runs': runs_of(seen),
        'features': entries,
        'hand_checks': _hand_checks(entries),
        'outputs': _outputs(entries, version),
        'projects': children,
        'warnings': warnings,
        'fingerprint': '',
    }
    package = {key: values[key] for key in TOP_LEVEL}
    package['fingerprint'] = fingerprint_of(package)
    return package


def with_results(package, notes):
    """`package` with the result its first sign-off gives each hand check
    `notes` names, and its fingerprint worked out again."""
    given = {(note['feature'], note['rule']): note['result'] for note in notes}
    checks = [dict(check, result=given[(check['feature'], check['rule'])])
              if (check['feature'], check['rule']) in given else check
              for check in package['hand_checks']]
    made = dict(package, hand_checks=checks)
    made['fingerprint'] = fingerprint_of(made)
    return made


def _rule_number(rule_id):
    digits = str(rule_id).rsplit('-', 1)[-1]
    return int(digits) if digits.isdigit() else 0


def _features(tree, payload, features, commit, seen):
    """`features[]`, by name, each carrying its own rules by number.

    A feature entry holds `name`, `spec`, `scope`, `anchor` and `rules`, and
    nothing else; an anchor's `scope` is `[]`, since its rules cover the
    whole project. `seen` gains `(section entry, feature, rule id, taken)`
    for each result, `taken` being `_taken`'s answer, which `runs_of`
    groups.
    """
    index = fingerprint_module.marker_index(tree)
    authors = _Authors(tree)
    authors.prefetch(payload.get('features') or ())
    same = {}
    out = []
    for feature in sorted(payload.get('features') or (),
                          key=lambda entry: entry.get('name') or ''):
        name = feature.get('name')
        loaded = evidence_module.load(tree, name)
        sections = []
        # The feature's `code` part, which an audit entry is checked on.
        code = ''
        if any(loaded['files'].values()):
            now = fingerprint_module.fingerprint(tree, name, features, index)
            sections = evidence_module.checked_sections(loaded, now)
            code = now['code']
        for entry in sections:
            sha = entry['section'].get('commit') or ''
            if sha not in same:
                same[sha] = same_code(tree, sha, commit)
            entry['command'] = fingerprint_module.same_command(
                entry['section'], now.command)
        own = [rule for rule in feature.get('rules') or ()
               if rule.get('feature') == name]
        own.sort(key=lambda rule: _rule_number(rule.get('id')))
        seen.extend((entry, name, rule.get('id'),
                     _taken(entry['section'], _ids(rule)))
                    for rule in own for entry in sections
                    if _speaks(entry['section'], rule.get('id'),
                               _ids(rule)))
        anchor = bool(feature.get('is_anchor'))
        spec = feature.get('spec_path')
        out.append({
            'name': name,
            'spec': spec,
            'scope': [] if anchor else list(feature.get('scope') or ()),
            'anchor': anchor,
            'rules': [_rule(rule, loaded, sections, same,
                            authors.of(name, spec, rule), code)
                      for rule in own],
        })
    return out


def _rule(rule, loaded, sections, same, authors, code=''):
    rule_id = rule.get('id')
    proofs = rule.get('proofs') or ()
    return {
        'id': rule_id,
        'text': rule.get('text') or '',
        'left': rule.get('left'),
        # A pass bar and a check of the grader stand only where there is one.
        'proofs': [dict({'id': proof.get('id'),
                         'text': proof.get('text') or '',
                         'manual': bool(proof.get('manual')),
                         'env': proof.get('env'),
                         'ai': list(proof.get('ai') or ()),
                         'graded': proof.get('graded'),
                         'runs': proof.get('runs'),
                         'models': json.loads(json.dumps(
                             proof.get('models') or []))},
                        **{key: json.loads(json.dumps(proof[key]))
                           for key in ('bar', 'grader_check')
                           if proof.get(key)}) for proof in proofs],
        'tests': _tests(rule),
        'results': _results(rule_id, proofs, sections, same),
        'audit': _audit(rule, loaded, code),
        'statuses': {name: _status(rule, name) for name in CELLS
                     if name in (rule.get('cells') or {})},
        'authors': authors,
    }


def _tests(rule):
    """`{proof, file, name}` per test backing a proof, then per test marked
    with the rule's own id, whose `proof` is then the `RULE-N`."""
    rule_id = rule.get('id')
    return ([{'proof': proof.get('id'), 'file': test.get('file'),
              'name': test.get('name')}
             for proof in rule.get('proofs') or ()
             for test in proof.get('tests') or ()]
            + [{'proof': rule_id, 'file': test.get('file'),
                'name': test.get('name')}
               for test in rule.get('tests') or ()])


def _entries(section, ids):
    """The section's proof entries for the ids given, by id."""
    found = {}
    for entry in (section or {}).get('proofs') or ():
        if isinstance(entry, dict) and entry.get('id') in ids:
            found.setdefault(entry['id'], []).append(entry)
    return found


def _ids(rule):
    """The ids a section lists a rule's results under: its proofs', else its own."""
    return {proof.get('id') for proof in rule.get('proofs') or ()} \
        or {rule.get('id')}


def _speaks(section, rule_id, ids):
    """True when a section holds a result for the rule."""
    return (rule_id in ((section or {}).get('rules') or {})
            or bool(_entries(section, ids)))


def _word(section, rule_id, ids):
    """What one section saw for a rule: its own word, else read from its proofs."""
    word = ((section or {}).get('rules') or {}).get(rule_id)
    if word:
        return word
    seen = [entry.get('result')
            for entries in _entries(section, ids).values()
            for entry in entries]
    if not seen:
        return 'no test'
    if 'fail' in seen:
        return 'failed'
    if all(result == 'pass' for result in seen):
        return 'passed'
    return 'not run'


def _nothing_to_check(section, ids):
    """`[{proof, reason}]` for each proof whose every entry found nothing to check."""
    out = []
    for proof_id, entries in sorted(_entries(section, ids).items(),
                                    key=lambda item: _rule_number(item[0])):
        if entries and all(entry.get('result') == NOTHING_TO_CHECK
                           for entry in entries):
            out.append({'proof': proof_id,
                        'reason': str(entries[0].get('reason') or '')})
    return out


# What a carried result names of the run that took it.
_CARRIED_KEYS = ('commit', 'at', 'machine', 'email')


def _carried(section, ids):
    """`[{proof, commit, at, machine, email}]`, by proof number, for each
    proof of the rule one of whose entries holds `carried`: a result the
    section's own run did not take, and the run that took it, the newest
    where the proof's tests were taken in several."""
    out = []
    for proof_id, entries in sorted(_entries(section, ids).items(),
                                    key=lambda item: _rule_number(item[0])):
        found = [entry['carried'] for entry in entries
                 if isinstance(entry.get('carried'), dict)]
        if not found:
            continue
        newest = max(found, key=lambda one: str(one.get('at') or ''))
        out.append(dict({key: newest.get(key) or None
                         for key in _CARRIED_KEYS}, proof=proof_id))
    return out


# The results a test gave; an entry with any other was not taken anywhere.
_GIVEN = ('pass', 'fail', NOTHING_TO_CHECK)


def _commits(section, entries):
    """`[(commit, at)]`, one per result among `entries`: the commit it was
    taken at and when, which for a result reused is where the run
    that took it stood. An AI proof has one result per model."""
    own = {'commit': section.get('commit'), 'at': section.get('at')}
    out = []
    for entry in entries:
        if not entry.get('test') or entry.get('result') not in _GIVEN:
            continue
        whole = entry.get('carried')
        whole = whole if isinstance(whole, dict) else own
        models = [model for model in entry.get('models') or ()
                  if isinstance(model, dict)]
        for held in models or [entry]:
            taken = held.get('carried')
            taken = taken if isinstance(taken, dict) else whole
            out.append((taken.get('commit') or None,
                        str(taken.get('at') or '')))
    return out


def _taken(section, ids):
    """`{by, machine, at, commit, carried, from_report, commits}`: the run a
    rule's results in one section were taken in, `(at, commit)` of the newest
    report that gave one of them, None where no report did, and `_commits`'
    answer for them.

    Where every entry the section holds for the rule was reused,
    that is the newest of the runs that took them, and `carried` is true.
    Otherwise it is the section's own run.
    """
    entries = [entry for found in _entries(section, ids).values()
               for entry in found]
    reports = [(str(entry['from_report'].get('at') or ''),
                str(entry['from_report'].get('commit') or ''))
               for entry in entries
               if isinstance(entry.get('from_report'), dict)]
    given = max(reports) if reports else None
    carried = [entry['carried'] for entry in entries
               if isinstance(entry.get('carried'), dict)]
    commits = _commits(section or {}, entries)
    if entries and len(carried) == len(entries):
        newest = max(carried, key=lambda one: str(one.get('at') or ''))
        return {'by': str(newest.get('email') or 'unknown'),
                'machine': newest.get('machine') or None,
                'at': str(newest.get('at') or ''),
                'commit': newest.get('commit') or None, 'carried': True,
                'from_report': given, 'commits': commits}
    return {'by': str((section or {}).get('email') or 'unknown'),
            'machine': (section or {}).get('machine') or None,
            'at': str((section or {}).get('at') or ''),
            'commit': (section or {}).get('commit'), 'carried': False,
            'from_report': given, 'commits': commits}


def _results(rule_id, proofs, sections, same):
    """One entry per section: what that run saw for this rule, by operating system.

    A rule whose every proof is `@manual` reads `checked at sign-off`,
    whatever word the section holds: no test ran for it. `same_code` is false
    for a section that names other code, or whose tests another command of
    the `tests` setting ran (`fingerprint.same_command`). `carried` names each proof whose
    result the section's own run did not take, and the run that took it."""
    ids = {proof.get('id') for proof in proofs} or {rule_id}
    by_hand = bool(proofs) and all(proof.get('manual') for proof in proofs)
    out = []
    for entry in sections:
        section = entry['section']
        if not _speaks(section, rule_id, ids):
            continue
        out.append({'os': entry['os'], 'source': entry['source'],
                    'result': (states_module.CHECKED_AT_SIGNOFF if by_hand
                               else _word(section, rule_id, ids)),
                    'at': section.get('at'),
                    'commit': section.get('commit'),
                    'runner': section.get('runner'),
                    'machine': section.get('machine'),
                    'current': bool(entry['current']),
                    'out_of_date': sorted(entry['out_of_date']),
                    'same_code': bool(same.get(section.get('commit') or '')
                                      and entry['command']),
                    'carried': _carried(section, ids),
                    'nothing_to_check': _nothing_to_check(section, ids),
                    'tests': _result_tests(section, ids)})
    out.sort(key=lambda item: (item['os'], item['source']))
    return out


def _result_tests(section, ids):
    """`[{proof, test, result, reported}]`: each test the section lists for
    the rule, in the section's order, with what the suite's report holds
    for it as the evidence keeps it, None where the evidence keeps none. An
    entry the evidence holds `models` for, an AI proof's, carries them as
    the evidence keeps them, each run's own `reported` with it. A proof no
    test is tied to has no entry."""
    out = []
    for entry in (section or {}).get('proofs') or ():
        if not isinstance(entry, dict) or entry.get('id') not in ids \
                or not entry.get('test'):
            continue
        reported = entry.get('reported')
        out.append({'proof': entry.get('id'), 'test': entry.get('test'),
                    'result': entry.get('result'),
                    'reported': (json.loads(json.dumps(reported))
                                 if isinstance(reported, dict) else None)})
        if isinstance(entry.get('from_report'), dict):
            out[-1]['from_report'] = {
                'at': entry['from_report'].get('at') or None,
                'commit': entry['from_report'].get('commit') or None}
        if isinstance(entry.get('models'), list):
            out[-1]['models'] = json.loads(json.dumps(entry['models']))
    return out


def _runs(test):
    """Each run a result's test entry holds under `models`."""
    return [run for model in test.get('models') or ()
            if isinstance(model, dict)
            for run in model.get('runs') or () if isinstance(run, dict)]


def _outputs(entries, version):
    """`outputs[]`: one entry per output the package's results name, by
    file.

    A report is `{kind, file, sha256, from, tests}`: `report`, where the
    file is committed beside the package when the machine that signs first
    keeps it, the sha256 of its bytes, the path the run read it from, and
    how many test results name it, a run of an AI proof's test counted with
    its test. What an AI produced in one run is `{kind, file, sha256,
    runs}`: `ai-output`, the folder it is committed as, the sha256 the
    evidence names the folder by, and how many runs name it. Both are read
    from the evidence alone, so the same commit lists the same outputs on
    every machine.
    """
    reports, folders = {}, {}
    for feature in entries:
        for rule in feature['rules']:
            for result in rule['results']:
                for test in result['tests']:
                    key = (feature['name'], result['os'], result['source'],
                           test['proof'], test['test'])
                    runs = _runs(test)
                    for held in [test] + runs:
                        report = (held.get('reported') or {}).get('report') \
                            or {}
                        sha = str(report.get('sha256') or '')
                        if not _SHA256.match(sha):
                            continue
                        known = reports.setdefault(
                            sha, {'from': str(report.get('file') or ''),
                                  'tests': set()})
                        known['tests'].add(key)
                    for index, run in enumerate(runs):
                        sha = str(run.get('output') or '')
                        if _SHA256.match(sha):
                            folders.setdefault(sha, set()).add(key + (index,))
    out = [{'kind': outputs_module.REPORT,
            'file': outputs_module.output_rel(
                version, outputs_module.REPORT, sha,
                outputs_module.extension_of(known['from'])),
            'sha256': sha, 'from': known['from'],
            'tests': len(known['tests'])}
           for sha, known in reports.items()]
    out.extend({'kind': outputs_module.AI_OUTPUT,
                'file': outputs_module.output_rel(
                    version, outputs_module.AI_OUTPUT, sha),
                'sha256': sha, 'runs': len(named)}
               for sha, named in folders.items())
    out.sort(key=lambda item: item['file'])
    return out


_SHA256 = re.compile(r'^[0-9a-f]{64}$')


def _audit(rule, loaded, code=''):
    """What the audit last found for the rule, or None where no audit read it.

    `code` is the `code` part of the feature's fingerprint taken now, the
    fourth hash an entry is checked on. `out_of_date` names the parts that
    changed since the entry was written, `[]` for a current one."""
    summary = rule.get('audit')
    if not summary:
        return None
    entry = evidence_module.audit_entry(
        loaded, rule.get('id'), rule.get('rule_hash'), rule.get('proof_hash'),
        rule.get('test_hash'), code) or {}
    return {'verdict': summary.get('verdict'),
            'findings': [str(line) for line in summary.get('findings') or ()],
            'no_bug': [str(line) for line in entry.get('no_bug') or ()],
            'out_of_date': [str(part) for part in
                            entry.get('out_of_date') or ()],
            'notes': [str(line) for line in summary.get('notes') or ()],
            'explanation': [str(line) for line in entry.get('explanation') or ()],
            'bugs': dict(entry.get('bugs') or {}),
            'model': summary.get('model'),
            'criteria': entry.get('criteria'),
            'at': summary.get('at'),
            'commit': summary.get('commit'),
            'source': entry.get('source')}


# The key a rule is counted under, by its strong cell's word.
_AUDIT_KEYS = {word: key for key, word in summary_module.AUDIT_WORDS}


def audit_counts(entries):
    """`{strong, weak, spot_checked, out_of_date, not_audited}`, as
    `summary.audit_counts` counts them.

    A rule is counted where its passed status reads `passed` or
    `graded`, under its strong status's word where that is one of the five. No other rule is
    counted: one that does not pass, and one checked by hand, whose strong
    status reads `checked at sign-off`."""
    counts = {key: 0 for key, _word in summary_module.AUDIT_WORDS}
    for feature in entries:
        for rule in feature['rules']:
            if not states_module.passes(
                    (rule['statuses'].get('passed') or {}).get('word')):
                continue
            word = (rule['statuses'].get('strong') or {}).get('word')
            if word in _AUDIT_KEYS:
                counts[_AUDIT_KEYS[word]] += 1
    return counts


def _hand_checks(entries):
    """Every rule with a `@manual` proof, by feature then number, with its proofs."""
    out = []
    for feature in entries:
        for rule in feature['rules']:
            manual = [proof['id'] for proof in rule['proofs'] if proof['manual']]
            if manual:
                out.append({'feature': feature['name'], 'rule': rule['id'],
                            'proofs': manual, 'checked': CHECKED})
    return out


def _status(rule, name):
    """One status: its word and its reasons."""
    cell = (rule.get('cells') or {}).get(name) or {}
    return {'word': cell.get('word'),
            'reasons': [str(reason) for reason in cell.get('reasons') or ()]}


# ---------------------------------------------------------------------------
# The runs
# ---------------------------------------------------------------------------

def runs_of(seen):
    """`runs[]`: one per group of results sharing a source, a system, who
    took them, a machine, whether they were reused and whether a
    report gave them, and of which commit, local first, then by system, a
    group of carried results after the run that carried them.

    `seen` is `(section entry, feature, rule id, taken)` per result, `taken`
    being `_taken`'s answer. Each run names `by`, `machine`, `os`, `source`,
    `at` and `commit`, those of the newest run its results were taken in,
    `rules`, how many rules it holds a result for, `carried`, and `commits`,
    `[{commit, at, results}]`, every commit one of its results was taken at,
    newest first, with how many came from it. One of
    results a report gave also names `from_report`, the newest time one of
    those reports holds, and `report_commit`, the commit their tests ran on.
    """
    groups = {}
    for entry, feature, rule_id, taken in seen:
        given = taken['from_report']
        key = (entry['source'], entry['os'], taken['by'],
               taken['machine'] or '', taken['carried'],
               given is not None, given[1] if given else '')
        group = groups.setdefault(key, {'rules': set(), 'at': '',
                                        'commit': None, 'given': '',
                                        'commits': {},
                                        'machine': taken['machine']})
        group['rules'].add((feature, rule_id))
        for commit, at in taken['commits']:
            known = group['commits'].setdefault(commit, ['', 0])
            known[0], known[1] = max(known[0], at), known[1] + 1
        group['given'] = max(group['given'], given[0] if given else '')
        if group['commit'] is None or taken['at'] > group['at']:
            group['at'], group['commit'] = taken['at'], taken['commit']
    order = {name: index for index, name in
             enumerate(states_module.SYSTEM_ORDER)}
    out = []
    for key in sorted(groups, key=lambda key: (
            evidence_module.SOURCES.index(key[0])
            if key[0] in evidence_module.SOURCES else 9,
            order.get(key[1], 9), key[1], key[4], key[5], key[6], key[2], key[3])):
        source, os_name, by, _machine, carried, given, ran_on = key
        group = groups[key]
        out.append({'by': by, 'machine': group['machine'], 'os': os_name,
                    'source': source, 'at': group['at'] or None,
                    'commit': group['commit'], 'rules': len(group['rules']),
                    'carried': carried,
                    'commits': [
                        {'commit': commit, 'at': at or None, 'results': count}
                        for commit, (at, count) in sorted(
                            group['commits'].items(), reverse=True,
                            key=lambda item: (item[1][0], str(item[0])))]})
        if given:
            out[-1]['from_report'] = group['given'] or None
            out[-1]['report_commit'] = ran_on or None
    return out


def time_words(at):
    """`2026-10-01 12:17 UTC` for `2026-10-01T12:17:13Z`."""
    return '%s %s UTC' % (at[:10], at[11:16])


RUN_LINE = 'Tests run by %s on %s at %s on %s: %s on %s.'
# The same for results a run reused: who took them, on which
# machine, and the time and commit of the newest run among them.
CARRIED_LINE = ('Reused from earlier runs by %s on %s, the newest at '
                '%s on %s: %s on %s.')
# The same two for results a report a build wrote gave: who recorded them, on
# which machine, when and on which commit, then the time the newest of those
# reports holds, or `NO_TIME`, and the commit their tests ran on, or
# `NO_COMMIT`.
REPORT_LINE = ('Taken from a report, not from a run by Purlin: recorded by %s on %s '
               'at %s on %s, its tests run at %s on %s: %s on %s.')
CARRIED_REPORT_LINE = ('Reused, taken from a report, not from a run by Purlin: '
                       'recorded by %s on %s, the newest at %s on %s, its tests '
                       'run at %s on %s: %s on %s.')
NO_TIME = 'a time it does not hold'
NO_COMMIT = 'a commit that was not named'
# Under a run's line, where its results were taken at more than one commit:
# how many commits, then COMMIT_WORDS for each.
COMMITS_LINE = '  Its results were taken at %d commits: %s.'
COMMIT_WORDS = '%s at %s'                       # 2 results, a sha7


def _rules_words(count):
    return '1 rule' if count == 1 else '%d rules' % count


def _results_words(count):
    return '1 result' if count == 1 else '%d results' % count


def run_lines(package):
    """K8's run lines, local first, each followed by the commits its results
    were taken at where they are more than one. A package Purlin 0.10 wrote
    names one commit per run."""
    lines = []
    for run in package.get('runs') or ():
        at = time_words(str(run.get('at') or ''))
        commit = str(run.get('commit') or '')[:7]
        system = evidence_module.os_word(run.get('os'))
        named = (run.get('by'), run.get('machine'), at, commit)
        words = CARRIED_LINE if run.get('carried') else RUN_LINE
        if 'from_report' in run:
            words = CARRIED_REPORT_LINE if run.get('carried') else REPORT_LINE
            named += (time_words(run['from_report']) if run['from_report']
                      else NO_TIME,
                      str(run.get('report_commit') or '')[:7] or NO_COMMIT)
        lines.append(words % (named + (_rules_words(run.get('rules') or 0),
                                       system)))
        commits = run.get('commits') or ()
        if len(commits) > 1:
            lines.append(COMMITS_LINE % (len(commits), ', '.join(
                COMMIT_WORDS % (_results_words(one['results']),
                                str(one['commit'] or 'no commit')[:7])
                for one in commits)))
    return lines


def off_code(package, project_root):
    """[(system words, source, [features])]: the results not recorded on
    the package's commit, by system in the order a person reads them."""
    found = {}
    for feature in package.get('features') or ():
        for rule in feature.get('rules') or ():
            for result in rule.get('results') or ():
                if result.get('same_code'):
                    continue
                key = (result.get('os'), result.get('source'))
                names = found.setdefault(key, [])
                if feature['name'] not in names:
                    names.append(feature['name'])
    return _by_system(found)


def _by_system(found):
    """`{(os, source): [features]}` as `[(system words, source, [features])]`,
    by system in the order a person reads them, a person's run first."""
    order = {name: index for index, name in
             enumerate(states_module.SYSTEM_ORDER)}
    return [(evidence_module.os_word(os_name), source, sorted(names))
            for (os_name, source), names in sorted(
                found.items(), key=lambda item: (
                    order.get(item[0][0], 9), item[0][0],
                    evidence_module.SOURCES.index(item[0][1])
                    if item[0][1] in evidence_module.SOURCES else 9))]


# The kinds of work a rule waits for while a test of its own has not run.
_WAITING = ('to_test', 'to_run_slow', 'to_test_model', 'to_test_remote')


def models_not_run(package):
    """[(model, 'local', [features])]: the models an AI proof names that
    hold no counting result on the package's commit, in `off_code`'s shape
    and in the order the package first names them.

    A model is one where its word under the proof reads `not run`: the
    evidence holds no entry for it, a run of it is `not run`, or it holds
    fewer runs than the proof asks. Read for the rules that wait for a
    run, so a rule with no test is left to its own refusal.
    """
    found = []
    for feature in package.get('features') or ():
        for rule in feature.get('rules') or ():
            if rule.get('left') not in _WAITING:
                continue
            for proof in rule.get('proofs') or ():
                for model in proof.get('models') or ():
                    if model.get('word') != 'not run':
                        continue
                    known = next((item for item in found
                                  if item[0] == model.get('model')), None)
                    if known is None:
                        found.append((model.get('model'), 'local',
                                      [feature['name']]))
                    elif feature['name'] not in known[2]:
                        known[2].append(feature['name'])
    return [(model, source, sorted(names)) for model, source, names in found]


def taken_dirty(package, project_root):
    """[(system words, source, [features])]: the committed results taken while
    the working tree held changes that were not committed, in `off_code`'s
    shape and order. A section says so itself, under `dirty`."""
    return _sections_where(package, project_root, lambda source, section, ids:
                           section.get('dirty') is True)


def report_gaps(package, project_root):
    """`(missing, [(system words, source, [features])])`: the committed
    results a report gave whose environment the evidence does not name in
    full, in `off_code`'s shape and order, and what is missing of it
    (`evidence.report_gaps`)."""
    missing = []

    def gaps(source, section, ids):
        found = evidence_module.report_gaps(section, ids)
        missing.extend(word for word in found if word not in missing)
        return bool(found)
    return missing, _sections_where(package, project_root, gaps)


def _sections_where(package, project_root, test):
    """[(system words, source, [features])]: the committed sections holding a
    result for a rule of the package for which `test(source, section, ids)`
    is true, `ids` that rule's proofs."""
    found = {}
    for feature in package.get('features') or ():
        name = feature['name']
        loaded = evidence_module.load(project_root, name)
        for entry in evidence_module.sections(loaded):
            section = entry['section']
            if not any(_speaks(section, rule.get('id'), _ids(rule))
                       and test(entry['source'], section, _ids(rule))
                       for rule in feature.get('rules') or ()):
                continue
            names = found.setdefault((entry['os'], entry['source']), [])
            if name not in names:
                names.append(name)
    return _by_system(found)


# ---------------------------------------------------------------------------
# Who wrote and last changed each rule, proof and test
# ---------------------------------------------------------------------------

# What each last change of a test was read over: the test's own, the same
# where there is no other beside it, and the suite's.
COVERS_TEST = "the test's own lines"
COVERS_TEST_ONLY = "the test's own lines only: no suite lists its file"
COVERS_SUITE = 'every file the tests setting lists for the suite'

# How many paths one `git log` is asked about: a command line has a limit.
_PATH_BATCH = 200

_PROOF_LINE = r'^\s*-\s+%s\s*\('

# What git prints per commit a rule or a proof is read from: the sha, the
# author's email, then each `Co-Authored-By` trailer's value, whatever the
# case of its key's letters, the values parted by `\x1f`
# as well: a text's `splitlines` leaves that character alone.
_CO_AUTHORS = ('%(trailers:key=Co-authored-by,valueonly,unfold,'
               'separator=%x1f)')
_COMMIT_FORMAT = '--format=%H %ae%x1f' + _CO_AUTHORS
# How many commits one `git log` is asked for the trailers of.
_TRAILER_BATCH = 500


class _Authors(object):
    """`authors` for each rule, read from git in the checkout."""

    def __init__(self, tree):
        self.tree = tree
        self._text = {}
        self._tests = None
        self._logs = {}
        self._reader = None
        self._changes = {}
        self._co_authors = {}
        self._suites = None
        self._suite_changes = {}

    def prefetch(self, features):
        """Ask git every question `of` will ask for these features, several
        at once: one `git log` per rule and per proof, one blame per test
        file. `of` then answers from what came back."""
        from concurrent.futures import ThreadPoolExecutor
        asked, files = [], set()
        for feature in features:
            spec = feature.get('spec_path')
            for rule in feature.get('rules') or ():
                if rule.get('feature') != feature.get('name'):
                    continue
                asked.append(self._rule_args(spec, rule.get('text') or ''))
                asked.extend(self._proof_args(spec, proof.get('id'))
                             for proof in rule.get('proofs') or ())
                files.update(test['file'] for test in _tests(rule))
        asked = sorted({args for args in asked if args})
        with ThreadPoolExecutor(max_workers=8) as pool:
            for args, listed in zip(asked, pool.map(
                    lambda args: _git_out(self.tree, *args), asked)):
                self._logs[args] = listed
        self._reader = wording_module.reader(self.tree, files)
        # One more question, for every test at once: the co-authors of the
        # commits the blames named.
        changed = {found[0] for feature in features
                   for rule in feature.get('rules') or ()
                   if rule.get('feature') == feature.get('name')
                   for test in _tests(rule)
                   for found in [self._change(feature.get('name'), test)]
                   if found}
        self._ask_co_authors(sorted(changed))

    def _log(self, args):
        if args not in self._logs:
            self._logs[args] = _git_out(self.tree, *args)
        return self._logs[args]

    def _rule_args(self, spec, text):
        """The `git log` that finds who first wrote a rule's words, or None."""
        if not (text and spec):
            return None
        return ('log', '--reverse', _COMMIT_FORMAT, '-S', text, '--', spec)

    def _proof_args(self, spec, proof_id):
        """The `git log` over a proof's own line, or None where it has none."""
        pattern = re.compile(_PROOF_LINE % re.escape(str(proof_id)))
        for index, line in enumerate(self._lines(spec), 1):
            if pattern.match(line):
                return ('log', '-s', _COMMIT_FORMAT,
                        '-L%d,%d:%s' % (index, index, spec))
        return None

    def of(self, feature, spec, rule):
        """`{rule, proofs, tests}` for one payload rule entry."""
        return {'rule': self._rule(spec, rule.get('text') or ''),
                'proofs': [self._proof(spec, proof.get('id'))
                           for proof in rule.get('proofs') or ()],
                'tests': [self._test(feature, test)
                          for test in _tests(rule)]}

    def _lines(self, spec):
        if spec not in self._text:
            self._text[spec] = _read(self.tree, spec).splitlines()
        return self._text[spec]

    def _rule(self, spec, text):
        """Who first wrote the rule's words, whatever id they stood under."""
        found = None
        args = self._rule_args(spec, text)
        if args:
            listed = self._log(args)
            found = self._commit(listed.splitlines()[0]) if listed else None
        return {'written_by': found[1] if found else None,
                'commit': found[0] if found else None,
                'co_authors': self._named(found)}

    def _proof(self, spec, proof_id):
        """Who first wrote the proof's line and who last changed it."""
        history = []
        args = self._proof_args(spec, proof_id)
        if args:
            listed = self._log(args)
            history = [self._commit(line) for line in listed.splitlines()
                       if re.match(r'^[0-9a-f]{40,64} ', line)]
        written = history[-1] if history else None
        changed = history[0] if history else None
        return {'id': proof_id,
                'written_by': written[1] if written else None,
                'written_commit': written[0] if written else None,
                'written_co_authors': self._named(written),
                'changed_by': changed[1] if changed else None,
                'changed_commit': changed[0] if changed else None,
                'changed_co_authors': self._named(changed)}

    def _commit(self, line):
        """`(sha, email)` for one line of `_COMMIT_FORMAT`, its co-authors
        kept for `_named`."""
        head, _, trailers = line.partition('\x1f')
        found = _pair(head)
        self._co_authors[found[0]] = _values(trailers)
        return found

    def _named(self, found):
        """The co-authors of the commit `found` names, `[]` where it names
        none or there is no commit."""
        if not found:
            return []
        if found[0] not in self._co_authors:
            self._ask_co_authors([found[0]])
        return list(self._co_authors.get(found[0]) or ())

    def _ask_co_authors(self, shas):
        """Read the co-authors of every commit in `shas` git has not given
        yet, `_TRAILER_BATCH` commits to a process."""
        wanted = [sha for sha in shas if sha not in self._co_authors]
        for start in range(0, len(wanted), _TRAILER_BATCH):
            batch = wanted[start:start + _TRAILER_BATCH]
            listed = _git_out(self.tree, 'log', '--no-walk=unsorted',
                              '--format=%H%x1f' + _CO_AUTHORS, *batch)
            for line in listed.splitlines():
                sha, _, trailers = line.partition('\x1f')
                self._co_authors[sha.strip()] = _values(trailers)
            for sha in batch:
                self._co_authors.setdefault(sha, [])

    def _test(self, feature, test):
        """Who last changed one tied test, as `wording.test_last_change` reads
        it, and under `suite_change` who last changed any file of its suite.
        `suite_change` is left out where no suite lists the test's file."""
        found = self._change(feature, test)
        suite, change = self._suite_change(test['file'])
        entry = {'file': test['file'], 'name': test['name'],
                 'changed_by': found[1] if found else None,
                 'changed_commit': found[0] if found else None,
                 'changed_co_authors': self._named(found),
                 'covers': COVERS_TEST if change else COVERS_TEST_ONLY}
        if change:
            entry['suite_change'] = {
                'suite': suite, 'changed_by': change[1],
                'changed_commit': change[0],
                'changed_co_authors': self._named(change),
                'covers': COVERS_SUITE}
        return entry

    def _suite_change(self, path):
        """`(suite name, (sha, email))` of the newest commit that changed a
        tracked file the suite of the test file at `path` lists, `(None,
        None)` where no suite lists it. A file two suites list counts
        for each."""
        if self._suites is None:
            self._suites = markers_module.read_suites(self.tree)[0]
        suite = markers_module.suite_of(path, self._suites)
        if suite is None:
            return None, None
        if suite.key() not in self._suite_changes:
            self._suite_changes[suite.key()] = self._newest(sorted(
                markers_module.test_files(self.tree, [suite], by_git=True)))
        change = self._suite_changes[suite.key()]
        return (suite.name, change) if change else (None, None)

    def _newest(self, paths):
        """`(sha, email)` of the newest commit that changed one of `paths`,
        or None."""
        found = []
        for start in range(0, len(paths), _PATH_BATCH):
            listed = self._log(('log', '-n', '1', _COMMIT_FORMAT, '--')
                               + tuple(':(literal)' + path for path in
                                       paths[start:start + _PATH_BATCH]))
            if listed:
                found.append(self._commit(listed.splitlines()[0]))
        if len(found) < 2:
            return found[0] if found else None
        newest = _git_out(self.tree, 'rev-list', '--no-walk=sorted',
                          *sorted({change[0] for change in found}))
        return next(change for change in found
                    if change[0] == newest.splitlines()[0])

    def _change(self, feature, test):
        """`(sha, email)` of the commit that last changed one tied test's own
        lines, or None, each test read once."""
        key = (feature, test['file'], test['name'], test['proof'])
        if key not in self._changes:
            span = self._span(feature, test)
            if self._reader is None:
                self._reader = wording_module.reader(self.tree)
            self._changes[key] = (
                wording_module.test_last_change(
                    self.tree, test['file'], span[0], span[1],
                    reader=self._reader) if span else None)
        return self._changes[key]

    def _span(self, feature, test):
        """`(marker line, last line)` of a tied test, or None where it is not found."""
        if self._tests is None:
            self._tests = {}
            suites = markers_module.read_suites(self.tree)[0]
            for path, found in markers_module.scan(self.tree, suites).items():
                text = _read(self.tree, path)
                for declared in found.tests:
                    for marker in declared.markers:
                        end = declared.end
                        if end is not None and not path.endswith('.py'):
                            end = text.count('\n', 0, end) + 1
                        self._tests[(path, markers_module.test_name(
                            path, declared), marker.feature, marker.id)] = (
                                marker.line, end)
                if found.whole:
                    for marker in found.markers:
                        self._tests[(path, markers_module.test_name(
                            path, None), marker.feature, marker.id)] = (
                                marker.line, len(text.splitlines()))
        return self._tests.get((test['file'], test['name'], feature,
                                test['proof']))


def _pair(line):
    sha, _, email = line.partition(' ')
    return sha, email.strip() or None


def _values(trailers):
    """Each trailer value of a `\\x1f`-parted line, as git gives it."""
    return [value.strip() for value in trailers.split('\x1f')
            if value.strip()]


# ---------------------------------------------------------------------------
# The canonical form and the fingerprint
# ---------------------------------------------------------------------------

def _sorted(value):
    if isinstance(value, dict):
        return {key: _sorted(value[key]) for key in sorted(value)}
    if isinstance(value, list):
        return [_sorted(item) for item in value]
    return value


def canonical_bytes(package):
    """The package's bytes: the top level in the format's order, every other
    object's keys sorted, two-space indent, UTF-8, `\\n`, a trailing newline.

    A key the format does not name at the top level has no place in the
    order, so it is refused rather than guessed at.
    """
    unknown = [key for key in package if key not in TOP_LEVEL]
    if unknown:
        raise PackageError('the package carries keys the format does not '
                           'name: %s' % ', '.join(sorted(unknown)))
    ordered = {key: _sorted(package[key]) for key in TOP_LEVEL
               if key in package}
    text = json.dumps(ordered, indent=2, ensure_ascii=False)
    return (text + '\n').encode('utf-8')


def fingerprint_of(package):
    """sha256 of the canonical bytes with `fingerprint` set to the empty string."""
    blank = dict(package)
    blank['fingerprint'] = ''
    return hashlib.sha256(canonical_bytes(blank)).hexdigest()


def check_bytes(data):
    """`None` when the bytes are a package that matches its fingerprint, else why not."""
    try:
        package = json.loads(data.decode('utf-8'))
    except (UnicodeDecodeError, ValueError):
        return 'the file is not UTF-8 JSON'
    if not isinstance(package, dict) or package.get('schema') not in TOP_LEVEL_OF:
        return 'the file does not carry the schema %s or %s' % (SCHEMA, SCHEMA_4)
    try:
        canonical = canonical_bytes(package)
    except PackageError as error:
        return str(error)
    keys = TOP_LEVEL_OF[package['schema']]
    if list(package) != list(keys):
        return 'the top-level keys are not the ones the format names, in its order'
    stored = package.get('fingerprint')
    computed = fingerprint_of(package)
    if stored != computed:
        return ('the package records the fingerprint %s and its content '
                'gives %s' % (stored, computed))
    if canonical != data:
        return ('the fingerprint matches the content, but the bytes are not '
                'in the canonical form')
    return None


def check_file(path):
    """`None` when the file matches its fingerprint, else why not."""
    try:
        with open(path, 'rb') as handle:
            data = handle.read()
    except (IOError, OSError) as error:
        return 'the file could not be read: %s' % error
    return check_bytes(data)


def check_outputs(path):
    """`[(kind, listed, kept, differing)]` for the outputs a package file
    lists, read beside it, one per kind it lists, reports first: how many
    of that kind it lists, how many are there and give the sha256 it
    records, and `[(file, sha256 it gives)]` for each that is there and
    gives another. `path` is a package that matches its fingerprint; an
    output is looked for under the package's own folder, wherever that
    folder is.
    """
    with open(path, 'rb') as handle:
        listed = json.loads(handle.read().decode('utf-8')).get('outputs') or []
    folder = os.path.dirname(os.path.abspath(path))

    def locate(rel):
        if not rel.startswith(PACKAGE_DIR + '/'):
            return None
        return os.path.join(folder, *rel[len(PACKAGE_DIR) + 1:].split('/'))
    out = []
    for kind in (outputs_module.REPORT, outputs_module.AI_OUTPUT):
        of_kind = [item for item in listed if item.get('kind') == kind]
        if of_kind:
            out.append((kind, len(of_kind))
                       + outputs_module.check(of_kind, locate))
    return out


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------

def write(project_root, package):
    """Write the package's canonical bytes. Its project-relative path."""
    rel = package_path(package['version'])
    full = os.path.join(project_root, *rel.split('/'))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'wb') as handle:
        handle.write(canonical_bytes(package))
    return rel
