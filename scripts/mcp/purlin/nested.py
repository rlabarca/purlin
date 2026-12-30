"""What a project's status says of the projects above and below it.

`references/projects.md` is the behaviour. `payload.build_payload` adds
three keys through `add_to`, each left out where it would be empty, so a
project with no project above or below it reads exactly as a single
project does:

- `projects`: one row per direct child, rows with work left first, then by
  name. Each is `{name, path, report, report_exists, met, reused, signoff,
  rules: {total, passing}, next, stamp_drift, descendants}`: `path` from
  the git top folder; `report` the child's page as a link from this
  project's own; `next`, where the child has no spec, the command its own
  status names for one (`status.no_spec_command`) ending
  ` --project <name>`, else `purlin:sign --project <name>` where the
  child's tests are met, nothing of a blocking kind is left and its code is
  not signed, else its first line of `Left to do`, its command ending
  ` --project <name>`, else None (`next_line`); `stamp_drift` true where
  the child's settings name another version than the plugin's and not a
  newer one;
  `descendants` `{count, not_met}` over the child's own descendants, or
  None where it has none.
- `parent`: `{name, path, report, report_exists, in_checkout}` for the
  nearest project above, `in_checkout` false where a sparse checkout
  leaves its folder out.
- `inherited`: the anchors of every project above, nearest first, each in
  the shape of `features[]` with `from: {name, path, report}`. They are
  read only: no count, fact or line of `Left to do` reads them.

A row is read from the child's summary, `.purlin/runtime/summary.json`:
the row's fields and `key`. The key is the folder's git tree at HEAD
(`HEAD:./`), its uncommitted changes, each with its content's hash,
Purlin's runtime records left out, the hash of its `.purlin/config.json`,
its own `signed/<name>/*` tags with what each points at, the tree of its
`specs/` on the branch its work joins, the plugin's version, and `schema`, the number of the cache's shape (`cache.SCHEMA`), so a
summary another build of the same version wrote is never read. While the key a child's summary holds is the key taken now, the
row is that summary and no payload is built for the child, where no commit
since `head`, HEAD when it was written, changed the child's code
(`facts.records_only_since`); otherwise the
child's payload is built, its summary written, and the payload kept in
`BUILT` for the dashboard's refresh to write the child's page from. A
child whose specs name a shared path, `/<path>`, reads files outside its
folder, so its key also holds `shared_sha`, the hash of each file those
paths reach with what it holds now (`shared_hash`). A summary with a test
read against a reworded proof, or waiting to be, keeps `tests_read` beside
the key (`_read_still`).
With `PURLIN_NO_CACHE=1` no summary is read and every child is built
(`cache.disabled`). `COUNTS` counts the summaries reused and the payloads
built.
"""

import hashlib
import json
import os
import pathlib
import re
import subprocess

from purlin import PURLIN_VERSION
from purlin import projects as projects_module

SUMMARY = os.path.join('.purlin', 'runtime', 'summary.json')
PAGE = 'purlin-report.html'
RUNTIME = '.purlin/runtime/'

# The payloads built for a child this process has not yet written a page
# from, by the child's real path; and how many summaries were reused and
# how many payloads built.
BUILT = {}
COUNTS = {'reused': 0, 'built': 0}

_SHARED_SCOPE = re.compile(r'^>\s*Scope:.*(?:^|[\s,:])/', re.MULTILINE)


def _git(root, *args):
    try:
        done = subprocess.run(['git'] + list(args), capture_output=True,
                              cwd=root, timeout=30)
    except (subprocess.SubprocessError, OSError):
        return None
    return done.stdout if done.returncode == 0 else None


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def display_name(root):
    """The name a project's status opens on: a child's label
    (`projects.project_label`), else the name `project.project_name` reads."""
    if projects_module.is_child(root):
        return projects_module.project_label(root)
    from purlin import project as project_module
    return project_module.project_name(root)


def from_top(folder):
    """`folder`'s path from its git top folder, `/` separated, `''` at the
    top. It need not exist on disk."""
    top = projects_module.toplevel(folder) or projects_module.toplevel(
        _existing(folder))
    if not top:
        return ''
    rel = os.path.relpath(os.path.realpath(folder), os.path.realpath(top))
    return '' if rel == '.' else rel.replace(os.sep, '/')


def _existing(folder):
    while folder and not os.path.isdir(folder):
        above = os.path.dirname(folder)
        if above == folder:
            break
        folder = above
    return folder


def place(path):
    """How a line names a project by its path from the git top folder:
    the path, or `the root` for the top folder itself."""
    return path or 'the root'


def _link(folder, root):
    """The page of the project at `folder`, as a link from `root`'s page."""
    return os.path.relpath(os.path.join(folder, PAGE),
                           root).replace(os.sep, '/')


# ---------------------------------------------------------------------------
# The summary and its key
# ---------------------------------------------------------------------------

def _changes(root):
    """The hash of the folder's uncommitted changes: each path `git status`
    lists, every untracked file named, with the hash of what it holds now,
    Purlin's runtime records left out."""
    listed = _git(root, '-c', 'core.quotepath=false', 'status',
                  '--porcelain', '-z', '--untracked-files=all', '--', '.')
    if listed is None:
        return None
    lines = []
    fields = listed.decode('utf-8', 'replace').split('\0')
    while fields:
        field = fields.pop(0)
        if len(field) < 4:
            continue
        if field[0] in 'RC' and fields:
            field += ' <- ' + fields.pop(0)
        path = field[3:].split(' <- ')[0]
        if ('/' + RUNTIME) in '/' + path:
            continue
        full = os.path.join(projects_module.toplevel(root) or root,
                            *path.split('/'))
        try:
            held = _sha(pathlib.Path(full).read_bytes())
        except (IOError, OSError):
            held = '-'
        lines.append('%s %s' % (field, held))
    return _sha('\n'.join(sorted(lines)).encode('utf-8'))


def _own_tags(root):
    """The hash of the project's own `signed/*` tags, each with what it
    points at."""
    from purlin import facts
    prefix = facts.tag_prefix(root)
    listed = _git(root, 'for-each-ref', '--format=%(refname:short) '
                  '%(objectname)', 'refs/tags/' + prefix.rstrip('/'))
    if listed is None:
        return None
    lines = []
    for line in listed.decode('utf-8', 'replace').splitlines():
        name = line.split(' ', 1)[0]
        if facts.own_versions(prefix, [name]):
            lines.append(line)
    return _sha('\n'.join(sorted(lines)).encode('utf-8'))


def _config_hash(root):
    try:
        return _sha(pathlib.Path(root, '.purlin', 'config.json').read_bytes())
    except (IOError, OSError):
        return None


def shares_files(root):
    """True where a spec of the project names a shared path, `/<path>`, in
    its `> Scope:`."""
    specs = os.path.join(root, 'specs')
    prunes = projects_module.prune_dirs(root)
    for folder, dirs, files in os.walk(specs):
        rel = os.path.relpath(folder, root).replace(os.sep, '/')
        if projects_module.pruned(rel, prunes):
            dirs[:] = []
            continue
        for name in files:
            if not name.endswith('.md'):
                continue
            try:
                path = os.path.join(folder, name)
                with open(path, encoding='utf-8') as handle:
                    if _SHARED_SCOPE.search(handle.read()):
                        return True
            except (IOError, OSError, UnicodeDecodeError):
                continue
    return False


def shared_hash(root):
    """The hash of the files the project's shared paths, `/<path>`, reach,
    each named as git names it from the project's folder with the blob id
    of what it holds now, or None where git cannot give it."""
    from purlin import fingerprint as fingerprint_module
    from purlin import specs as specs_module
    entries = sorted({entry.strip()
                      for info in specs_module.scan_specs(root).values()
                      for entry in info.get('scope') or ()
                      if projects_module.is_shared(entry.strip())})
    files, _unmatched = fingerprint_module.expand_scope(root, entries)
    ids = fingerprint_module.blob_ids(root, files)
    if any(not ids[path] for path in files
           if os.path.isfile(os.path.join(root, path))):
        return None
    return _sha('\n'.join('%s %s' % (path, ids[path])
                          for path in files).encode('utf-8'))


def _base_specs(root):
    """The git tree of the project's `specs/` on the branch its work joins
    (`drift.base_branch`), or `''` where there is none: a number that branch
    took since is work left here, which no change of this folder says."""
    from purlin import drift
    ref = drift.base_branch(root)
    tree = _git(root, 'rev-parse', '-q', '--verify', '--end-of-options',
                projects_module.show_spec(ref, 'specs')) if ref else None
    return (tree or b'').decode('ascii', 'replace').strip()


def cache_key(root):
    """The key a project's summary is kept under, or None where git cannot
    give one part of it. A project whose specs name a shared path also
    keys the files those paths reach, under `shared_sha`."""
    from purlin import cache
    tree = _git(root, 'rev-parse', projects_module.show_spec('HEAD', ''))
    key = {'tree': tree.decode('ascii', 'replace').strip() if tree else None,
           'porcelain_sha': _changes(root),
           'config_sha': _config_hash(root),
           'tags_sha': _own_tags(root),
           'base_specs': _base_specs(root),
           'plugin': PURLIN_VERSION,
           'schema': cache.SCHEMA}
    if shares_files(root):
        key['shared_sha'] = shared_hash(root)
    if any(value is None for value in key.values()):
        return None
    return key


def summary_from(root, payload):
    """The summary of the project at `root`, from its payload: every field
    of a row but `report` and `report_exists`."""
    name = projects_module.project_label(root)
    left = payload.get('left') or ()
    signoff = dict(payload.get('signoff') or {})
    signoff.pop('warnings', None)
    summary = payload.get('summary') or {}
    return {
        'name': name,
        'path': from_top(root),
        'met': bool(payload.get('met')),
        'reused': payload.get('reused'),
        'signoff': signoff,
        'rules': {'total': summary.get('rules') or 0,
                  'passing': (summary.get('steps') or {}).get('passed') or 0},
        'next': next_line(name, payload.get('met'), left, signoff,
                          no_spec=_no_spec(root, payload)),
        'stamp_drift': stamp_drift(root),
        'descendants': descendants(payload.get('projects')),
    }


def _no_spec(root, payload):
    """The command a project's own status names while it has no spec, else
    None: a project with no rule to sign has nothing to sign yet."""
    if payload.get('features'):
        return None
    from purlin import status as status_module
    return status_module.no_spec_command(root)


def next_line(name, met, left, signoff, no_spec=None):
    """A child's `next`: `no_spec`, the command that writes its first spec,
    ending ` --project <name>`, where it has no spec; else
    `summary.SIGN_NEXT` where its tests are met, no line of `left` is of a
    kind in `summary.BEFORE_SIGNOFF` and its sign-off is not at its code; else its first line
    of `left`, its command ending ` --project <name>`; else None."""
    from purlin import facts
    from purlin import summary as summary_module
    if no_spec:
        return summary_module.PROJECT_COMMAND % (no_spec, name)
    blocking = any(item.get('kind') in summary_module.BEFORE_SIGNOFF
                   for item in left or ())
    if met and not blocking and not facts.is_signed_here(signoff):
        return summary_module.SIGN_NEXT % name
    if left:
        return '%s: %s --project %s' % (left[0]['text'], left[0]['command'],
                                        name)
    return None


def stamp_drift(root):
    """True where the project's settings name another version than the
    plugin's, a newer one apart: this plugin cannot update that project."""
    try:
        path = os.path.join(root, '.purlin', 'config.json')
        with open(path, encoding='utf-8') as handle:
            config = json.load(handle)
    except (IOError, OSError, ValueError):
        return False
    if not isinstance(config, dict) or config.get('version') == PURLIN_VERSION:
        return False
    from purlin import status as status_module
    return status_module.older_plugin(root) is None


def descendants(rows):
    """`{count, not_met}` over the projects below a project, from its own
    rows, each rolling up its own; None where it has none."""
    if not rows:
        return None
    count = not_met = 0
    for row in rows:
        below = row.get('descendants') or {}
        count += 1 + (below.get('count') or 0)
        not_met += (0 if row.get('met') else 1) + (below.get('not_met') or 0)
    return {'count': count, 'not_met': not_met}


def read_summary(root):
    try:
        with open(os.path.join(root, SUMMARY), encoding='utf-8') as handle:
            found = json.load(handle)
    except (IOError, OSError, ValueError):
        return None
    return found if isinstance(found, dict) else None


def write_summary(root, payload, key=None):
    """Write the project's summary from its payload, under `key`, the key
    taken now where none is given. Nothing is written without a key. A
    write that fails changes nothing."""
    key = cache_key(root) if key is None else key
    summary = summary_from(root, payload)
    if key is None:
        return summary
    summary['key'] = key
    summary['head'] = _head(root)
    read = _tests_read(root, payload)
    if read:
        # A commit message alone clears a test not read, or takes that back,
        # and changes nothing the key holds.
        summary['tests_read'] = dict(read, head=_head(root))
    _keep(root, summary)
    return summary


def _keep(root, summary):
    from purlin import cache
    cache.write_whole(os.path.join(root, SUMMARY),
                      json.dumps(summary, indent=2, sort_keys=True) + '\n')


def kept_summary(root, key=None):
    """The summary the project at `root` holds while its key is `key`, the
    key taken now where none is given; else None, as where the cache is
    turned off."""
    from purlin import cache
    held = None if cache.disabled() else read_summary(root)
    if not held:
        return None
    key = cache_key(root) if key is None else key
    return (held if key is not None and held.get('key') == key
            and _read_still(root, held.get('tests_read'))
            and _same_code(root, held.get('head')) else None)


def _same_code(root, head):
    """True where no commit since `head`, HEAD when a summary was written,
    changes the project's code: one that does makes its results reused, also
    where the files end as they were and the key is the same."""
    from purlin import facts
    return facts.records_only_since(root, head)


def _tests_read(root, payload):
    """`payload`'s `tests_read` with those of the summaries below it, since
    its row counts them; None where none has any."""
    held = [payload.get('tests_read')] + [
        (read_summary(child) or {}).get('tests_read')
        for child in projects_module.children(root)]
    held = [read for read in held if read]
    if not held:
        return None
    return {'waiting': sum(read.get('waiting') or 0 for read in held),
            'in': sorted({commit for read in held
                          for commit in read.get('in') or ()})}


def _head(root):
    return (_git(root, 'rev-parse', 'HEAD') or b'').decode(
        'ascii', 'replace').strip()


def _read_still(root, read):
    """True where the commits a summary read `Tests read:` lines in still
    answer: `HEAD` has not moved while a test waits for one, and each that
    cleared a test is still in the history of `HEAD`."""
    if not read:
        return True
    if read.get('head') == _head(root):
        return True
    return not read.get('waiting') and all(
        _git(root, 'merge-base', '--is-ancestor', commit, 'HEAD') is not None
        for commit in read.get('in') or ())


def child_summary(child):
    """The summary of the project at `child`: the one it holds while its key
    is the key taken now, else one written from a payload built now."""
    key = cache_key(child)
    held = kept_summary(child, key)
    if held:
        COUNTS['reused'] += 1
        head = _head(child)
        if held['head'] != head:
            # The next look then reads only the commits made since this one.
            held['head'] = head
            _keep(child, held)
        return held
    from purlin import payload as payload_module
    built = payload_module.build_payload(child)
    COUNTS['built'] += 1
    BUILT[os.path.realpath(child)] = built
    return write_summary(child, built, key)


# ---------------------------------------------------------------------------
# The three keys
# ---------------------------------------------------------------------------

def settled(row):
    """True where a child's row is met and signed at its code."""
    from purlin import facts
    return bool(row.get('met')) and facts.is_signed_here(row.get('signoff'))


def rows(root):
    """One row per direct child of `root`, rows with work left first."""
    found = []
    for child in projects_module.children(root):
        summary = child_summary(child)
        page = os.path.join(child, PAGE)
        found.append({
            'name': summary.get('name'),
            'path': summary.get('path'),
            'report': _link(child, root),
            'report_exists': os.path.isfile(page),
            'met': bool(summary.get('met')),
            'signoff': summary.get('signoff') or {},
            'rules': summary.get('rules') or {'total': 0, 'passing': 0},
            'next': summary.get('next'),
            'stamp_drift': bool(summary.get('stamp_drift')),
            'descendants': summary.get('descendants'),
        })
        if summary.get('reused'):
            found[-1]['reused'] = summary['reused']
    found.sort(key=lambda row: (settled(row) and not row['stamp_drift'],
                                row['name'] or ''))
    return found


def parent_entry(root):
    """`parent` for the project at `root`, or None where it has none."""
    folder = projects_module.parent(root)
    here = folder is not None
    if not here:
        folder = projects_module.missing_parent(root)
        if folder is None:
            return None
    page = os.path.join(folder, PAGE)
    path = from_top(folder)
    return {'name': (display_name(folder) if here
                     else path or os.path.basename(folder)),
            'path': path,
            'report': _link(folder, root),
            'report_exists': here and os.path.isfile(page),
            'in_checkout': here}


def inherited(root):
    """The anchors of every project above `root`, nearest first, each with
    `from`. Each project's are read once while one status is built."""
    from purlin import payload as payload_module
    found = []
    for folder in projects_module.ancestors(root):
        entries = projects_module._kept(
            'anchors', folder,
            lambda folder=folder: payload_module.anchor_entries(folder))
        source = {'name': display_name(folder), 'path': from_top(folder),
                  'report': _link(folder, root)}
        found.extend(dict(entry, **{'from': dict(source)})
                     for entry in entries)
    return found


def add_to(payload, root):
    """Add `projects`, `parent` and `inherited` to `payload`, each only
    where it is not empty."""
    found = rows(root)
    if found:
        payload['projects'] = found
    above = parent_entry(root)
    if above:
        payload['parent'] = above
        if above['in_checkout']:
            anchors = inherited(root)
            if anchors:
                payload['inherited'] = anchors
    return payload


def passes_all(feature):
    """True where every rule of an inherited anchor passes its tests."""
    from purlin import states
    return all(states.passes(((rule.get('cells') or {}).get('passed')
                              or {}).get('word'))
               for rule in feature.get('rules') or ())
