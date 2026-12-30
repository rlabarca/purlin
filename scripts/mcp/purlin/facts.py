"""The two facts: whether the tests are met, and whether this code is signed.

Every surface states both in these words: the status opens on them, the
dashboard's first two boxes read them from the payload, and a test run ends on the
status. `Tests: met` where no work left is of a blocking kind, followed by how
many results were reused from earlier runs where any were (`reused_results`);
`Sign-off: signed 0.1.0 at a1b2c3d` where the newest version whose sign-off
counts sits on code nothing has changed since, else
`signed 0.1.0, 4 commits since`, or `not signed` where there is none. A
version is read from the project's own tag on HEAD or an ancestor of it,
`signed/<version>` at a root and `signed/<name>/<version>` in a child
(`tag_prefix`), where
`signatures.standing` decides whether the tag's sign-off counts and a tag
written by hand is passed over, with one warning. Where this checkout holds
no tag for a version whose sign-off files HEAD holds, as after a pull that
fetched no tag, `signatures.standing_by_files` reads the sign-off from those
files, with one line naming `git fetch --tags`.

`results_to_retake` answers a third question for the status's last line:
whether `purlin:sign` would refuse the committed results as they stand,
because some are recorded on an earlier version of the code, were taken by
another test command, came from a report whose environment is not recorded
in full or were taken while files were changed and not committed.
"""

import os
import re
import subprocess
import sys

_MCP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_EXPORT_DIR = os.path.join(os.path.dirname(_MCP_DIR), 'export')

TESTS_MET = 'met'
TESTS_NOT_MET = 'not met'
# The same where some results come from tests an earlier run ran.
REUSED_ONE = ', 1 result reused from an earlier run'
REUSED_MANY = ', %d results reused from earlier runs'
# What a proof entry of the evidence reads where its result passes.
PASSING = ('pass', 'nothing to check')
SIGNED_AT = 'signed %s at %s'                 # version, sha7 of the tagged commit
SIGNED_SINCE = 'signed %s, %d commits since'  # 'signed 0.1.0, 1 commit since' for one
NOT_SIGNED = 'not signed'

# How far HEAD is from a signed commit, as a hand check's note says it.
AT_THIS_COMMIT = 'at this commit'
COMMITS_SINCE = '%d commits since'
ONE_COMMIT_SINCE = '1 commit since'

# The tag a root's sign-off writes is `signed/<version>`; a child's is
# `signed/<name>/<version>`. `tag_prefix` gives the one a project reads.
TAG_PREFIX = 'signed/'

# A sign-off read from its files: the tag, the version, the sha7 of the commit
# that added the sign-off.
TAG_NOT_HERE = 'The sign-off at %s is read from its files.'
TAG_NOT_HERE_DO = 'Run git fetch --tags, or purlin:sign if no one wrote the tag.'


def tests_fact(payload):
    """`met` when no entry of `left` is of a kind in summary.BLOCKING, else `not met`."""
    from purlin import summary
    blocking = [item for item in payload.get('left') or ()
                if item.get('kind') in summary.BLOCKING]
    return TESTS_NOT_MET if blocking else TESTS_MET


def signoff_fact(project_root):
    """{'word','version','commit','since','warnings'} for the newest version whose
    sign-off counts, numbered versions compared as numbers. The versions read are
    those of the signed/* tags on HEAD or an ancestor of it, where
    `signatures.standing` answers, and those of the `.signoffs` folders HEAD holds
    with no tag of that name in this checkout, where `signatures.standing_by_files`
    answers with the commit that added the sign-off. SIGNED_AT where
    package.only_records_between(that commit, HEAD), else SIGNED_SINCE with the
    count of commits from it to HEAD; word NOT_SIGNED and the rest None where there
    is none. `warnings` holds one line per tag passed over on the way, newest
    first, the tag and why it is no sign-off, and TAG_NOT_HERE where the sign-off
    is read from its files."""
    from purlin import signatures
    warnings = []
    none = {'word': NOT_SIGNED, 'version': None, 'commit': None, 'since': None,
            'warnings': warnings}
    prefix = tag_prefix(project_root)
    tags = git_line(project_root, 'tag', '--merged', 'HEAD', '--list', prefix + '*')
    tagged = set(own_versions(prefix, tags.split()))
    versions = tagged | set(signatures.signed_versions(project_root))
    for version in sorted(versions, key=version_order, reverse=True):
        name = prefix + version
        if version in tagged:
            stands, why = signatures.standing(project_root, version)
            if not stands:
                warnings.append(why)
                continue
            commit = git_line(project_root, 'rev-list', '-n', '1', name)
        else:
            # No tag on HEAD: the files answer where the checkout holds no
            # tag of that name at all. A tag on another branch, or files no
            # sign-off of which counts, leave the version not signed.
            commit, _why = signatures.standing_by_files(project_root, version)
            if not commit:
                continue
            from purlin import notices
            warnings.append(notices.line(
                'tag_not_here', name, TAG_NOT_HERE % commit[:7],
                TAG_NOT_HERE_DO))
        since = commits_since(project_root, commit)
        if records_only_since(project_root, commit):
            word = SIGNED_AT % (version, commit[:7])
        else:
            word = since_word(version, since)
        return {'word': word, 'version': version, 'commit': commit, 'since': since,
                'warnings': warnings}
    return none


def signing_name(project_root):
    """The name a project's tag and commit subjects carry, or None for a root.

    A root is a project with no parent project and no `name` in its
    `.purlin/config.json`: it signs `signed/<version>`. Every other project
    is a child and carries `projects.project_label`, so a child whose parent
    is not in this checkout, as in a sparse checkout, still reads its own
    tags and never the root's.
    """
    from purlin import projects
    if not projects.is_child(project_root):
        return None
    return projects.project_label(project_root)


def tag_prefix(project_root):
    """`signed/` at a root, `signed/<name>/` in a child."""
    name = signing_name(project_root)
    return '%s%s/' % (TAG_PREFIX, name) if name else TAG_PREFIX


def tag_name(project_root, version):
    """`signed/<version>` at a root, `signed/<name>/<version>` in a child."""
    return tag_prefix(project_root) + version


def own_versions(prefix, names):
    """The versions of the tags in `names` that are the project's own: those
    whose rest after `prefix` is not empty and holds no `/`, so a root never
    reads `signed/<name>/<version>` and a child never reads a project's below
    it. Git's `*` in `tag --list` matches `/` as well, so this filter is the
    one that holds."""
    found = []
    for name in names:
        if not name.startswith(prefix):
            continue
        rest = name[len(prefix):]
        if rest and '/' not in rest:
            found.append(rest)
    return found


def is_signed_here(signoff):
    """True where the sign-off reads `signed <version> at <sha7>`."""
    signoff = signoff or {}
    if not signoff.get('version') or not signoff.get('commit'):
        return False
    return signoff.get('word') == SIGNED_AT % (signoff['version'],
                                               signoff['commit'][:7])


def since_word(version, count):
    """`signed 0.1.0, 4 commits since`, singular for one."""
    if count == 1:
        return (SIGNED_SINCE % (version, count)).replace('commits', 'commit')
    return SIGNED_SINCE % (version, count)


def distance(project_root, commit):
    """`at this commit`, `1 commit since` or `<n> commits since` from `commit` to HEAD."""
    if records_only_since(project_root, commit):
        return AT_THIS_COMMIT
    count = commits_since(project_root, commit)
    return ONE_COMMIT_SINCE if count == 1 else COMMITS_SINCE % count


def records_only_since(project_root, commit, settings=False):
    """True where `commit` is HEAD, or every commit since changes only Purlin's
    records under `.purlin/evidence/` and `.purlin/runtime/`; a change to
    `.purlin/config.json` is a change to the code, except with `settings`,
    for a result, which a settings edit does not outdate."""
    head = git_line(project_root, 'rev-parse', 'HEAD')
    if not commit or not head:
        return False
    if commit == head:
        return True
    if _EXPORT_DIR not in sys.path:
        sys.path.insert(0, _EXPORT_DIR)
    import package
    return bool(package.only_records_between(project_root, commit, head,
                                             settings))


def reused_results(project_root, evidence, edited):
    """How many of the passing results that count did not come from tests
    run for them on the code exactly as it stands, or 0.

    `evidence` is `{feature: {'sections': [...]}}`, each section checked
    against the files as they are, and `edited` says whether a file is
    changed and not committed. A result is one test read for one proof, an
    AI proof's one per model, in the newest section that counts on each
    system. One is fresh where the run its section names took it, not
    `carried`, on this version of the code (`records_only_since`), with
    nothing uncommitted then or now; any other is reused. One a report gave
    is fresh only where the commit its tests ran on is named too, and is
    this version of the code.
    """
    count, same = 0, {}

    def here(commit):
        if commit not in same:
            same[commit] = records_only_since(project_root, commit)
        return same[commit]
    for found in evidence.values():
        newest = {}
        for entry in found['sections']:
            held = newest.get(entry['os'])
            if entry['current'] and (held is None or str(
                    entry['section'].get('at') or '') > str(
                    held.get('at') or '')):
                newest[entry['os']] = entry['section']
        for section in newest.values():
            earlier = (edited or section.get('dirty') is True
                       or not here(section.get('commit') or ''))
            for listed in section.get('proofs') or ():
                if listed.get('result') not in PASSING:
                    continue
                given = listed.get('from_report')
                before = earlier or isinstance(given, dict) \
                    and not here(given.get('commit') or '')
                count += sum(1 for one in listed.get('models') or [listed]
                             if before or one.get('carried'))
    return count


def tests_word(met, reused=0):
    """`met` or `not met`, then `, 27 results reused from earlier runs`
    where any were."""
    return (TESTS_MET if met else TESTS_NOT_MET) + (
        '' if not reused else REUSED_ONE if reused == 1
        else REUSED_MANY % reused)


def _speaks(section, rule_id, ids):
    """True where the section holds a result for the rule, under its own id
    or one of its proofs'."""
    return rule_id in (section.get('rules') or {}) or any(
        isinstance(entry, dict) and entry.get('id') in ids
        for entry in section.get('proofs') or ())


def results_to_retake(project_root, features):
    """Why `purlin:sign` would refuse the results as they stand, or None:
    `(why, [(source, system)])`, each source and system once, in the order
    the sections are read.

    `why` is `code` where a section that holds a result for a rule names
    another version of the code than HEAD's, one from which a commit since
    changes a path other than Purlin's records under `.purlin/evidence/` and
    `.purlin/runtime/` and the project's own `.purlin/config.json`, `found`
    then naming those taken by another command too; `command` where a
    section was taken by another command of the `tests` setting than the one
    that runs the feature's tests now (`fingerprint.same_command`) and none
    names another version; else `report`, where a report gave one of its
    results and its environment is not named in full
    (`evidence.report_gaps`); else `dirty` where such a section was taken
    while files were changed and not committed. A result a run
    reused is recorded in a section that names the run's own commit, and
    counts there. `features` is the payload's
    feature entries; each rule is read under the spec that owns it. This is
    what `scripts/export/package.py` records for the sign-off, `off_code`
    then `taken_dirty`, read here from the working tree.
    """
    from purlin import evidence, fingerprint
    same = {}
    cache = {}
    off, commands, reports, dirty = [], [], [], []
    for feature in features or ():
        name = feature.get('name')
        own = [rule for rule in feature.get('rules') or ()
               if rule.get('feature') == name]
        if not own:
            continue
        for entry in evidence.sections(evidence.load(project_root, name)):
            section = entry['section']
            if not any(_speaks(section, rule.get('id'),
                               {proof.get('id') for proof
                                in rule.get('proofs') or ()}
                               or {rule.get('id')})
                       for rule in own):
                continue
            key = (entry['source'], entry['os'])
            commit = section.get('commit') or ''
            if commit not in same:
                same[commit] = records_only_since(project_root, commit,
                                                  settings=True)
            if not same[commit]:
                if key not in off:
                    off.append(key)
            elif key not in commands and section.get('command') is not None \
                    and not fingerprint.same_command(
                        section, _command(project_root, name, cache)):
                commands.append(key)
            if key not in reports and evidence.report_gaps(section, {
                    one for rule in own for one in
                    [proof.get('id') for proof in rule.get('proofs') or ()]
                    or [rule.get('id')]}):
                reports.append(key)
            if section.get('dirty') is True and key not in dirty:
                dirty.append(key)
    if off:
        return 'code', off + [key for key in commands if key not in off]
    if commands:
        return 'command', commands
    if reports:
        return 'report', reports
    if dirty:
        return 'dirty', dirty
    return None


def _command(project_root, feature, cache):
    """How the feature's tests are run now (`fingerprint.command_hash`), each
    asked once through `cache`."""
    from purlin import fingerprint
    if 'index' not in cache:
        cache['index'] = fingerprint.marker_index(project_root)
    if ('command', feature) not in cache:
        cache['command', feature] = fingerprint.command_hash(
            project_root, feature, cache['index'], cache)
    return cache['command', feature]


def commits_since(project_root, commit):
    """How many commits HEAD holds that `commit` does not."""
    # A project in a folder of a bigger checkout counts only the commits that
    # change its folder, or a file a shared scope entry of it reaches: a
    # sibling's commit is no commit since.
    from purlin import projects
    scoped = []
    if projects.git_prefix(project_root):
        if _EXPORT_DIR not in sys.path:
            sys.path.insert(0, _EXPORT_DIR)
        import package
        scoped = ['--'] + (package.code_pathspecs(project_root) or ['.'])
    counted = git_line(project_root, 'rev-list', '--count', '%s..HEAD' % commit,
                       *scoped)
    return int(counted) if counted.isdigit() else 0


def version_order(name):
    """A sort key for a tag name or a version: numbered versions as numbers, after
    any other name."""
    version = str(name)[len(TAG_PREFIX):] if str(name).startswith(TAG_PREFIX) else str(name)
    parts = re.split(r'[.\-+]', version)
    numbers = []
    for part in parts:
        if not part.isdigit():
            break
        numbers.append(int(part))
    return (bool(numbers), numbers, version)


def git_line(project_root, *args):
    try:
        result = subprocess.run(['git'] + list(args), capture_output=True, text=True,
                                encoding='utf-8', errors='replace',
                                cwd=project_root, timeout=15)
    except (subprocess.SubprocessError, OSError):
        return ''
    return result.stdout.strip() if result.returncode == 0 else ''
