"""The rule and proof numbers a branch added that another branch also took.

Two branches that each add `RULE-9` to one spec collide when the later one
merges. This module names such a number before the merge, reading git's
objects alone: it never fetches and makes no network call.

`collisions(project_root, ref)` compares this checkout's specs, as the
working tree holds them, with `<ref>` and with the merge base of `HEAD` and
`<ref>`. A number counts as added on this branch where the merge base's copy
of the spec does not hold it. Such a number is

- `taken` where `<ref>`'s copy holds it with other text;
- `retired` where `<ref>`'s copy does not hold it, its `> Highest-` line of
  that kind is at or above it, and `<ref>`'s history held it once: `<ref>`
  used the number and removed it. One `<ref>` only passed over, as where a
  third branch claimed a higher one, is free.

A number both sides added with the same text is no collision, and neither is
one rule reworded on one side: where a text `<ref>` has held under the number
since the merge base is one this branch has held there too, as after a squash
merge, the two are one (`_same_origin`). A spec this
branch and `<ref>` both added under one path is compared number by number,
as any other. A number the working tree writes twice is left to the
renumbering, which `drift.numbers_twice` plans.

Only the specs this branch changed since the merge base, and that `<ref>`
changed too, are read, so a status in a large project pays a few git calls.

`against(project_root, ref)` resolves the ref and the merge base, or gives
the one line that says why it cannot: `REF_NOT_FOUND` or `NO_MERGE_BASE`.
`compared_with` gives the ref a command line's `--against` names, a bare one
included, or `NO_BRANCH` where this checkout knows none. `status_lines` gives the lines the plain status prints against the
branch the project's work joins (`drift.base_branch`), and `line` words one
entry for any caller, `links` included.
"""

import os
import subprocess

from purlin import notices
from purlin import projects as projects_module
from purlin import specs as specs_module

# Why `--against <ref>` cannot compare: the ref, then the ref again.
REF_NOT_FOUND = '%s: not found. Run git fetch.'
NO_MERGE_BASE = ('%s: no merge base in this clone. Fetch more history: '
                 'git fetch --deepen 200.')
# What a bare `--against` says where this checkout knows no branch its work
# joins, whatever the reason. It is no failure of the project.
NO_BRANCH = ('--against: no branch to compare with, so nothing was compared. '
             'To name one, set base in .purlin/config.json.')

# What one collision is, after `<spec> <id>: `: the kind and the ref.
TAKEN = 'number taken on %s.'
RETIRED = 'number retired on %s.'


def _git(root, *args):
    try:
        done = subprocess.run(['git'] + list(args), capture_output=True,
                              text=True, encoding='utf-8', errors='replace',
                              cwd=root, timeout=30)
    except (subprocess.SubprocessError, OSError):
        return None
    return done.stdout if done.returncode == 0 else None


def against(project_root, ref):
    """`(merge base sha, None)`, or `(None, the line saying why not)` where
    this clone has no `ref` or no merge base of `HEAD` and `ref`."""
    if not ref or _git(project_root, 'rev-parse', '--verify', '-q',
                       '--end-of-options', ref + '^{commit}') is None:
        return None, REF_NOT_FOUND % ref
    base = _git(project_root, 'merge-base', 'HEAD', ref)
    if not base or not base.strip():
        return None, NO_MERGE_BASE % ref
    return base.strip(), None


def compared_with(project_root, given):
    """`(ref, None)` for the `<ref>` of `--against <ref>`, or for a bare
    `--against`, `given` empty, the branch the project's work joins
    (`drift.base_branch`); `(None, NO_BRANCH)` where none is known. The
    caller then leaves the comparison out and does the rest."""
    if given:
        return given, None
    from purlin import drift as drift_module
    ref = drift_module.base_branch(project_root)
    return (ref, None) if ref else (None, NO_BRANCH)


def changed_here(project_root):
    """Every file, from the project folder, that this checkout's work added
    or changed: since the merge base with the branch it joins
    (`compared_with`), or, with no such branch, since `HEAD`; what is not
    committed and what is not tracked included."""
    ref, _why = compared_with(project_root, None)
    base = against(project_root, ref)[0] if ref else None
    return _changed(project_root, base or 'HEAD')


def _changed(project_root, rev_a, rev_b=None, under='.'):
    """The files under `under`, paths from the project folder, that differ
    between `rev_a` and `rev_b`, or between `rev_a` and the working tree
    where `rev_b` is None, untracked files included in that case."""
    # Without the setting, `git diff` may write the index it was given.
    args = ['-c', 'diff.autoRefreshIndex=false', 'diff', '--name-only', '--relative',
            '-z', '--no-renames', rev_a]
    if rev_b:
        args.append(rev_b)
    found = set((_git(project_root, *args + ['--', under]) or '').split('\0'))
    if rev_b is None:
        found.update((_git(project_root, 'ls-files', '--others',
                           '--exclude-standard', '-z', '--', under)
                      or '').split('\0'))
    return found - {''}


def _changed_specs(project_root, rev_a, rev_b=None):
    """The spec files, paths from the project folder, that differ between
    `rev_a` and `rev_b`, or between `rev_a` and the working tree where
    `rev_b` is None, untracked spec files included in that case."""
    return {path for path in _changed(project_root, rev_a, rev_b, 'specs')
            if path.endswith('.md')}


def _copy(project_root, rev, info):
    """The spec `info` as `rev` holds it, parsed, or None where it holds no
    such file."""
    content = _git(project_root, 'show', '--end-of-options',
                   projects_module.show_spec(rev, info['spec_path']))
    if content is None:
        return None
    return specs_module._parse_spec(info['name'], info['spec_path'], content)


def _text(parsed, item):
    if item.startswith('RULE-'):
        return (parsed.get('rules') or {}).get(item)
    proof = (parsed.get('proofs') or {}).get(item)
    return proof['text'] if proof else None


def _number(item):
    return int(item.split('-', 1)[1])


def _ids(parsed):
    """Every rule id, then every proof id, of a parsed spec, in number
    order within each kind."""
    rules = sorted(parsed.get('rules') or {}, key=_number)
    proofs = sorted(parsed.get('proofs') or {}, key=_number)
    return rules + proofs


def _texts_since(project_root, base, rev, info, item):
    """Every text the spec `info` has held under the number `item` in the
    commits of `rev` since `base`, each stripped."""
    commits = _git(project_root, 'rev-list', '--end-of-options',
                   '%s..%s' % (base, rev), '--', info['spec_path'])
    copies = (_copy(project_root, sha, info) or {}
              for sha in (commits or '').split())
    return {text.strip() for text in (_text(copy, item) for copy in copies)
            if text is not None}


def once_held(project_root, revs, spec_path, item):
    """True where a commit of `revs`, a ref or `--all`, wrote or removed the
    line of the number `item` in the spec at `spec_path`."""
    return bool(_git(project_root, 'log', '-1', '--format=%H',
                     '-G^[[:space:]]*-[[:space:]]+' + item + '[^0-9]', revs,
                     '--', spec_path))


def _same_origin(project_root, base, ref, info, item):
    """True where this branch and `ref` have both held one text under the
    number `item` since the merge base `base`: the rule or proof is one,
    merged once already or shared by two branches, and reworded since."""
    ours = _texts_since(project_root, base, 'HEAD', info, item)
    ours.add((_text(info, item) or '').strip())
    return bool(ours & _texts_since(project_root, base, ref, info, item))


def collisions(project_root, ref, features=None, base=None):
    """`[{feature, id, kind, text, ref_text}]`, one per number this branch
    added since its merge base with `ref` that `ref` holds with other text
    (`kind` `taken`) or has retired (`retired`), by spec name and then rules
    before proofs in number order. `text` is this branch's text, `ref_text`
    `ref`'s, None where retired. `features` is `specs.scan_specs`' answer,
    read where None; `base` is the merge base where the caller resolved it
    (`against`). Where `ref` or the merge base cannot be had, `[]`."""
    if base is None:
        base, _why = against(project_root, ref)
        if base is None:
            return []
    if features is None:
        features = specs_module.scan_specs(project_root)
    ours = _changed_specs(project_root, base)
    if not ours:
        return []
    theirs = _changed_specs(project_root, base, ref)
    found = []
    for name in sorted(features):
        info = features[name]
        path = info.get('spec_path')
        if path not in ours or path not in theirs:
            continue
        other = _copy(project_root, ref, info)
        if other is None:
            continue
        before = _copy(project_root, base, info) or {}
        doubled = set(info.get('doubled_lines') or {})
        for item in _ids(info):
            if item in doubled or _text(before, item) is not None:
                continue
            mine, held = _text(info, item), _text(other, item)
            if held is not None:
                if held.strip() != (mine or '').strip() \
                        and not _same_origin(project_root, base, ref, info,
                                             item):
                    found.append({'feature': name, 'id': item,
                                  'kind': 'taken', 'text': mine,
                                  'ref_text': held})
                continue
            highest = other.get('highest_rule' if item.startswith('RULE-')
                                else 'highest_proof')
            if highest is not None and highest >= _number(item) \
                    and once_held(project_root, ref, path, item):
                found.append({'feature': name, 'id': item, 'kind': 'retired',
                              'text': mine, 'ref_text': None})
    return found


def line(entry, ref, do):
    """One collision as a line in the warning shape:
    `<spec> <id>: number taken on <ref>. <do>`, `retired` for a retired one.
    `do` is the whole sentence naming what to run."""
    about = '%s %s' % (entry['feature'], entry['id'])
    wrong = (TAKEN if entry['kind'] == 'taken' else RETIRED) % ref
    made = notices.Notice('%s: %s %s' % (about, wrong, do))
    made.about = about
    made.kind = 'number_' + entry['kind']
    made.feature = entry['feature']
    made.rule = entry['id'] if entry['id'].startswith('RULE-') else None
    made.proof = entry['id'] if entry['id'].startswith('PROOF-') else None
    return made


def is_collision(said):
    """True for a line of `status_lines` that names a collision, not a ref
    this clone lacks."""
    return str(getattr(said, 'kind', '')).startswith('number_')


def status_lines(project_root, features, ref=None):
    """The lines the plain status prints: each collision against `ref`,
    `drift.base_branch` where None, ending `Run purlin:spec <spec>.`; none
    where this checkout knows no such branch, `HEAD` is on it, or no merge
    base is found. A `base` setting naming a ref this clone lacks is the one
    line `REF_NOT_FOUND`. Nothing is fetched."""
    from purlin import drift as drift_module
    ref = ref or drift_module.base_branch(project_root)
    if not ref:
        return []
    head = _git(project_root, 'rev-parse', '-q', '--verify', 'HEAD')
    tip = _git(project_root, 'rev-parse', '-q', '--verify',
               '--end-of-options', ref + '^{commit}')
    if head and not tip and drift_module.base_setting(project_root) == ref:
        return [REF_NOT_FOUND % ref]
    if not head or not tip or head.strip() == tip.strip():
        return []
    base, _why = against(project_root, ref)
    if base is None:
        return []
    return [line(entry, ref, notices.run('purlin:spec %s' % entry['feature']))
            for entry in collisions(project_root, ref, features, base)]
