"""Resolve the conflict a merge left in a spec, renumber a number written
twice, and move the test comments that name it.

    renumber.py (<feature> | --all) [--against [REF]] [--dry-run | --yes]
                [--project-root DIR]
    renumber.py <feature> --next [--rules N] [--proofs M]
                [--project-root DIR]

Run as `sh scripts/purlin_python.sh scripts/spec/renumber.py`. It reads this
checkout only, as drift does, and only `--next` and a bare `--against` fetch:
it stages nothing and commits nothing. It plans these edits in the feature's
spec and in the test files of this checkout, prints the plan, and asks
`Do it? [y/N] ` on its input. `y`, `yes` or `--yes` makes them; any other answer, an empty one or
the end of input changes nothing. `--dry-run` prints the plan and asks
nothing, and says before its last line whether a person has anything to decide:
not where conflicts alone are resolved, both sides kept and no number moving.

0. A conflict git left in the spec. Where both sides only added rule lines
   or proof lines, both sides' lines are kept, the first side's first and a
   line both hold once. Where each side holds `> Highest-` lines, the higher
   of each kind stays. Any other conflict is left as it is and named with
   why: a side changed or removed a line of the version both sides started
   from, the conflict holds another kind of line, or git no longer holds
   that version, as after `git add`. A number written twice on a line of a
   conflict that is left waits for the next run. The renumbering is planned
   over the spec as it reads once those conflicts are resolved, and every
   line number printed is the line's number in the file on disk.
1. A number written twice. The line that moves is the one drift names: the
   line whose text is not on the default branch's copy; where neither is, or
   there is no default branch, the later line in the file. The `base` setting
   stands for the default branch where one is set. It takes the next free
   number of its kind, above every number claimed. A rule that moves takes
   with it every proof line that names it and is not on that copy. A proof
   line that copy holds word for word is the other side's there, so this
   branch's proof takes a number of its own and this branch's test comments
   with it. Where the two sides are merged and one line stands for both, the
   proof is written again below it, if a comment of this branch names it.
2. A test comment that names the moved id, where `git blame` says the
   comment was written when that id's text was the moving line's text. A
   comment not yet committed is named, not changed.
3. A test comment whose proof's wording changed after its test was last
   changed, where the wording it had then is now another id of the same
   spec: the comment moves to that id, the one `wording.py` names. Not
   taken in a run that reads a conflict: that run moves the comments of
   step 2 alone.
4. `> Highest-Rule:` / `> Highest-Proof:` raised to the new number.
5. Comments on other branches that name the moved id are named, never
   touched: every local branch but the current one, and every branch of a
   remote but its `HEAD`, as last fetched, less the branch compared with. One
   is named only where that branch wrote it for the line that moves: no
   commit of this checkout's history or of the branch compared with last
   wrote it, and the branch's copy of the spec does not hold another text
   under the id.
6. Every other tracked line of the project that cites the moved id by its
   full name, `login RULE-9`, and each line of the spec itself whose words
   name the id alone, are named, never changed: which of the two lines each
   means is a person's to say. A line of the spec the default branch's copy
   also holds means that branch's line and is not named. Of steps 5 and 6
   together at most 20 lines are named, these first, then the rest are
   counted, and none changes the exit code.

The steps an agent follows live in `skills/spec/SKILL.md`, under
`Renumbering`.

`--all` plans every spec of the project in one plan and one question.
`--against <ref>` compares with `<ref>` in place of the default branch:
every number moves above the highest `<ref>`'s copy holds, and each number
this branch added since its merge base with `<ref>` that `<ref>` holds with
other text or has retired moves too (`collisions`). Only this branch's lines
move: a number the merge base or `<ref>` writes twice itself stays. A test
comment naming a moved id is `<ref>`'s where a commit `<ref>` holds last wrote
it, and stays; any other is this branch's and moves, committed or not. Step 3
is not taken, and only the specs this branch changed since the merge base are
read, so a run with nothing to move costs a few git calls. A ref this clone lacks,
or no merge base, is said so and exits 1. With no ref named it compares with
the branch this checkout's work joins, as the status does
(`collisions.compared_with`): with none known it changes nothing and exits 0,
saying so in one line, or nothing at all with `--yes`, since the skills run
that before every commit holding a spec, and so does `purlin:test --commit`
(`before_commit`). Where this branch changed a spec it first fetches as
`--next` does, under the same 5 minutes (`joins`).

`--next` prints the next free rule and proof numbers of one spec, over the
working tree and every branch this clone holds: 1 of each, or as many as
`--rules` and `--proofs` say, 0 for none. It fetches the remote of the branch
this checkout's work joins first, for 10 seconds at most, saying so in one
line where it is stopped then and nothing where it fails sooner, unless that
branch was updated, or a fetch tried, in the last 5 minutes (`purlin/fetches.json`). It claims each number it gives, as a
run claims each number a line moved to, in `purlin/numbers.json` under the
clone's shared git folder, so `--next` in any other worktree of the clone
gives none of them. Asked again, it first gives the numbers its worktree
claims and has not written, and ends that worktree's claims past the count
asked for. A claim ends too once a branch of the clone holds the number in
that spec, or after 14 days. Where the claims cannot be kept, it answers
without them and says nothing.

Exit codes: 0 planned or done, or nothing to do; 1 the feature is no spec of
this checkout, or something is left for a person: a conflict left as it is,
a test comment left because it is not committed, an answer that was
not yes, or a ref that cannot be compared with; 2 the command line was
wrong. A dry run exits 0.
"""

import argparse
import contextlib
import errno
import io
import json
import os
import re
import signal
import subprocess
import sys
import time

try:
    import fcntl
except ImportError:             # Windows
    fcntl = None
    import msvcrt

_HERE = os.path.dirname(os.path.abspath(__file__))
_MCP_DIR = os.path.join(os.path.dirname(_HERE), 'mcp')
if _MCP_DIR not in sys.path:
    sys.path.insert(0, _MCP_DIR)

from purlin import (collisions as collisions_module,           # noqa: E402
                    console as console_module,
                    drift as drift_module,
                    markers as markers_module,
                    projects as projects_module,
                    specs as specs_module,
                    wording as wording_module)

MOVES = '%s: %s at line %d becomes %s: "%s".'
MOVES_NEITHER = ('%s: %s at line %d becomes %s: "%s". Neither line is on %s, '
                 'so the later one moves.')
MOVES_NO_DEFAULT = ('%s: %s at line %d becomes %s: "%s". This checkout has no '
                    'copy of a default branch, so the later one moves.')
MOVES_TAKEN = '%s: %s at line %d becomes %s: "%s". %s holds %s with other text.'
MOVES_RETIRED = ('%s: %s at line %d becomes %s: "%s". %s used %s and removed '
                 'it.')
PROOF_FOLLOWS = '%s: %s at line %d now names %s.'
PROOF_MOVES = ('%s: %s at line %d becomes %s and names %s: "%s". %s holds the '
               'same line, which keeps %s.')
PROOF_AGAIN = ('%s: %s at line %d is written again below it as %s and names '
               '%s: "%s". %s holds the same line, which keeps %s.')
COMMENT_MOVES = '%s:%d names %s %s and moves to %s.'
COMMENT_FOLLOWS = '%s:%d names %s %s and moves to %s, where its old wording is now.'
COMMENT_UNCOMMITTED = ('%s:%d names %s %s and is not committed, so it is not '
                       'changed: check which proof it means.')
HIGHEST = '%s: > Highest-%s: %d becomes %d.'
OTHER_BRANCH = ('%s names %s %s at %s:%d, which this checkout does not change. '
                'If it means the line that moves, move it to %s on that branch.')
CITED = ('%s:%d names %s, which is not changed. If it means the line that '
         'moves, change it to %s.')
CITED_REST = ('%s a number that moves and %s not changed. Search the project '
              'for each number above.')
# The line before a dry run's last, which `skills/spec/SKILL.md` keys on:
# whether a person has anything to decide.
NO_NEED = 'No need to ask: both sides are kept and no number moves.'
ASK_FIRST = 'Ask first: %s.'
ASK_LEFT = 'a conflict is left'
ASK_MOVES = 'a number or a test comment moves'
DRY_RUN = 'Nothing is changed: this is a dry run.'
DONE = 'Renumbered in %s: %s and %s.'
NOTHING = '%s: nothing to renumber.'
NOTHING_ALL = 'Nothing to renumber in %s.'
NEXT = '%s: %s.'
NEXT_ONE = 'the next %s is %s'
NEXT_SEVERAL = 'the next %ss are %s'
NEXT_ROW = '%s to %s'
ASK = 'Do it? [y/N] '
NOT_DONE = 'Nothing is changed.'
KEEPS_BOTH = ('%s: the conflict at line %d keeps both sides: %s from %s and '
              '%s from %s.')
TAKES_HIGHER = ('%s: the conflict at line %d takes > Highest-%s: %d, the '
                'higher of %d and %d.')
LEFT = ('%s: the conflict at line %d is left: %s. Resolve it by hand, then '
        'run purlin:spec %s again.')
LEFT_BOTH_CHANGED = 'both sides changed %s'
LEFT_CHANGED = 'a side changed %s'
LEFT_REMOVED = 'a side removes %s'
LEFT_OTHER_LINE = ('it holds a line that is not a rule, a proof or a '
                   '> Highest- line')
LEFT_NO_BASE = 'git holds no version both sides started from'
RESOLVED = 'Resolved %s in %s.'
# What ends a run on its own, which a run about to commit leaves out.
NOT_COMMITTED = ' Nothing is committed.'
# A fetch stopped after `_FETCH_SECONDS`: the remote.
NOT_REACHED = ('%s was not reached, so numbers come from what this clone '
               'already holds.')
NOT_A_SPEC = ('%s: no spec of this checkout has that name. Run purlin:status to '
              'see its specs.')

EXIT_OK = 0
EXIT_NOT_A_SPEC = 1
# Something is left for a person: a conflict, a test comment left because it
# is not committed, or an answer that was not yes.
EXIT_LEFT = 1

# How many lines that name a moved number and stay a run names, over every spec,
# those of other branches among them.
CITED_NAMED = 20

_HEADS = 'refs/heads/'
_REMOTES = 'refs/remotes/'


def _plural(count, word):
    return '%d %s' % (count, word if count == 1 else word + 's')


def _set_id(line, old, new):
    """The rule or proof line `line` with its own id `old` written `new`."""
    return re.sub(r'^(\s*-\s+)%s\b' % re.escape(old), r'\g<1>' + new, line,
                  count=1)


def _set_rule(line, old, new):
    """The proof line `line` naming the rule `new` where it named `old`."""
    return re.sub(r'\(([^)]*)\)',
                  lambda found: '(%s)' % re.sub(
                      r'\b%s\b' % re.escape(old), new, found.group(1)),
                  line, count=1)


def _set_comment(line, feature, old, new):
    """The marker line `line` naming `feature new` where it named `old`."""
    return re.sub(r'(purlin:\s+%s\s+)%s\b' % (re.escape(feature), re.escape(old)),
                  r'\g<1>' + new, line, count=1)


def _read(path):
    with open(path, 'r', encoding='utf-8', newline='') as handle:
        return handle.read().splitlines(True)


def _write(path, lines):
    with open(path, 'w', encoding='utf-8', newline='') as handle:
        handle.write(''.join(lines))


def _highest(parsed, kind):
    return parsed.get('highest_rule' if kind == 'Rule' else 'highest_proof')


# ---------------------------------------------------------------------------
# A conflict git left in the spec
# ---------------------------------------------------------------------------

_OURS_RE = re.compile(r'^<{7}(?:[ \t]+(.*))?$')
_BASE_RE = re.compile(r'^\|{7}(?:[ \t].*)?$')
_SPLIT_RE = re.compile(r'^={7}[ \t]*$')
_THEIRS_RE = re.compile(r'^>{7}(?:[ \t]+(.*))?$')
_ID_RE = re.compile(r'^-\s+((?:RULE|PROOF)-\d+)\b')
_HIGHEST_LINE_RE = re.compile(r'^>[ \t]*Highest-(Rule|Proof):[ \t]*(\d+)[ \t]*$')
_KINDS = ('Rule', 'Proof')


def _bare(line):
    return line.rstrip('\r\n')


def _line_id(text):
    """The id a rule line or a proof line opens on, or None for any other."""
    text = text.strip()
    if (specs_module._RULE_RE.match(text)
            or specs_module._PROOF_LINE_RE.match(text)):
        return _ID_RE.match(text).group(1)
    return None


def _blocks(lines):
    """Each whole conflict of `lines`, in order: `{start, end, ours, theirs,
    labels}`. `start` and `end` are the 1-based numbers of git's opening and
    closing lines, and a side is `[(number, line)]`. The lines git shows of
    the starting version, under `|||||||`, belong to neither side."""
    found, block, part = [], None, None
    for number, line in enumerate(lines, 1):
        text = _bare(line)
        opened = _OURS_RE.match(text)
        if opened:
            block = {'start': number, 'ours': [], 'theirs': [],
                     'labels': [(opened.group(1) or '').strip(), '']}
            part = 'ours'
        elif block is None:
            continue
        elif _BASE_RE.match(text) and part == 'ours':
            part = 'base'
        elif _SPLIT_RE.match(text) and part in ('ours', 'base'):
            part = 'theirs'
        elif _THEIRS_RE.match(text) and part == 'theirs':
            block['end'] = number
            block['labels'][1] = (_THEIRS_RE.match(text).group(1) or '').strip()
            found.append(block)
            block, part = None, None
        elif part in ('ours', 'theirs'):
            block[part].append((number, line))
    return found


def _left_why(sides, base):
    """Why a conflict of rule lines and proof lines is left, or None where
    both sides only added lines. `base` is the starting version's text."""
    base_lines = {line.strip() for line in base.splitlines()}
    base_ids = {_line_id(line) for line in base.splitlines()} - {None}
    held = []   # per side, {id: True where a line of it is the base's own}
    for side in sides:
        ids = {}
        for text in side:
            item = _line_id(text)
            ids[item] = ids.get(item, False) or text.strip() in base_lines
        held.append(ids)
    seen = []
    for ids in held:
        seen += [item for item in ids if item not in seen]
    for item in seen:
        if item not in base_ids:
            continue
        if not all(item in ids for ids in held):
            return LEFT_REMOVED % item
        changed = [not ids[item] for ids in held]
        if all(changed):
            return LEFT_BOTH_CHANGED % item
        if any(changed):
            return LEFT_CHANGED % item
    return None


def _highest_values(side):
    """`{kind: (value, number, line)}` for a side, `[(number, line)]`, of
    `> Highest-` lines: the higher where the side writes a kind twice."""
    found = {}
    for number, line in side:
        if not line.strip():
            continue
        kind, value = _HIGHEST_LINE_RE.match(_bare(line).strip()).groups()
        if kind not in found or int(value) > found[kind][0]:
            found[kind] = (int(value), number, line)
    return found


def conflicts(lines, base):
    """Each conflict git left in `lines`, a spec's lines, in order:
    `{start, ours, theirs, labels, kind, why}`.

    `start` is the 1-based line of git's `<<<<<<<`; `ours` and `theirs` are
    the two sides, each `[(number, line)]`; `labels` is the text after git's
    `<<<<<<< ` and `>>>>>>> `. `base` is the version both sides started
    from, `git show :1:<spec>`, or None where git holds none.

    `kind` is `both` where every line of each side is blank, or a rule or
    proof line whose id `base` does not hold, or holds with the same text on
    both sides; `highest` where each side holds only `> Highest-` lines and
    neither drops one `base` holds; else `left`, with `why` saying so in
    words.
    """
    found = []
    for block in _blocks(lines):
        sides = [[line for _number, line in block[key] if line.strip()]
                 for key in ('ours', 'theirs')]
        texts = [line for side in sides for line in side]
        kind, why = 'both', ''
        if base is None:
            kind, why = 'left', LEFT_NO_BASE
        elif texts and all(_HIGHEST_LINE_RE.match(_bare(line).strip())
                           for line in texts):
            values = [_highest_values(block[key])
                      for key in ('ours', 'theirs')]
            # A kind one side alone holds was added by it, unless the
            # starting version held that line: then the other side removed it.
            missing = [name for name in _KINDS
                       if (name in values[0]) != (name in values[1])
                       and re.search(r'^>[ \t]*Highest-%s:' % name, base,
                                     re.MULTILINE)]
            if missing:
                kind, why = 'left', LEFT_REMOVED % ('the > Highest-%s: line'
                                                    % missing[0])
            else:
                kind = 'highest'
        elif not all(_line_id(line) for line in texts):
            kind, why = 'left', LEFT_OTHER_LINE
        else:
            why = _left_why(sides, base)
            kind, why = ('left', why) if why else ('both', '')
        found.append({'start': block['start'], 'end': block['end'],
                      'ours': block['ours'], 'theirs': block['theirs'],
                      'labels': block['labels'], 'kind': kind, 'why': why})
    return found


def _kept(conflict):
    """The lines a `both` or `highest` conflict leaves, `[(number, line)]`.

    `both`: the first side's lines, then the second's that the first does
    not hold. `highest`: of each kind, the line naming the higher number,
    the first side's where both name one number."""
    ours, theirs = conflict['ours'], conflict['theirs']
    if conflict['kind'] == 'both':
        held = {line.strip() for _number, line in ours}
        return ours + [(number, line) for number, line in theirs
                       if line.strip() not in held]
    values = [_highest_values(side) for side in (ours, theirs)]
    best = {}
    for side in values:
        for kind, entry in side.items():
            if kind not in best or entry[0] > best[kind][0]:
                best[kind] = entry
    order = [kind for side in values
             for kind in sorted(side, key=lambda name: side[name][1])]
    return [best[kind][1:] for kind in dict.fromkeys(order)]


def resolve(lines, found):
    """`lines` with each `both` and `highest` conflict of `found` resolved,
    as `[(number, line)]`: each kept line with the number it has on disk. A
    conflict that is `left` stays whole, git's own lines included."""
    by_start = {conflict['start']: conflict for conflict in found
                if conflict['kind'] != 'left'}
    resolved, number = [], 1
    while number <= len(lines):
        conflict = by_start.get(number)
        if conflict is None:
            resolved.append((number, lines[number - 1]))
            number += 1
            continue
        resolved.extend(_kept(conflict))
        number = conflict['end'] + 1
    return resolved


def _count(side):
    return len([line for _number, line in side if line.strip()])


def _second(first, second):
    """The second side's count: with its noun only where the noun differs
    from the first side's, as `1 line from HEAD and 1 from qa/login`."""
    if (first == 1) == (second == 1):
        return '%d' % second
    return _plural(second, 'line')


def _keeps_both(name, conflict):
    first, second = _count(conflict['ours']), _count(conflict['theirs'])
    return KEEPS_BOTH % (name, conflict['start'], _plural(first, 'line'),
                         conflict['labels'][0], _second(first, second),
                         conflict['labels'][1])


def _conflict_lines(name, found):
    """The plan's lines for the conflicts, one per conflict; a conflict
    holding both kinds of `> Highest-` line has one per kind that differs."""
    lines = []
    for conflict in found:
        start = conflict['start']
        if conflict['kind'] == 'left':
            lines.append(LEFT % (name, start, conflict['why'], name))
        elif conflict['kind'] == 'both':
            lines.append(_keeps_both(name, conflict))
        else:
            values = [_highest_values(conflict[key])
                      for key in ('ours', 'theirs')]
            # One line per kind the two sides wrote differently; where
            # none differs, the first kind both wrote.
            kinds = [kind for kind in sorted(
                values[0], key=lambda name: values[0][name][1])
                if kind in values[1]]
            differ = [kind for kind in kinds
                      if values[0][kind][0] != values[1][kind][0]]
            for kind in differ or kinds[:1]:
                ours, theirs = values[0][kind][0], values[1][kind][0]
                lines.append(TAKES_HIGHER % (name, start, kind,
                                             max(ours, theirs), ours, theirs))
            if not kinds:
                lines.append(_keeps_both(name, conflict))
    return lines


def _outside(info, found, kept):
    """`info` without the numbers written twice that a conflict left as it
    is holds a line of: such a number waits for the person's choice, and the
    next run sees what they chose."""
    left = [(conflict['start'], conflict['end']) for conflict in found
            if conflict['kind'] == 'left']
    inside = {index for index, (number, _line) in enumerate(kept, 1)
              if any(start <= number <= end for start, end in left)}
    return _without(info, {
        item for item, written in (info.get('doubled_lines') or {}).items()
        if any(line['line'] in inside for line in written)})


def _without(info, items):
    """`info` with none of `items` read as written twice."""
    if not items:
        return info
    return dict(
        info,
        doubled_lines={item: written for item, written
                       in info['doubled_lines'].items() if item not in items},
        doubled_rules=[item for item in info['doubled_rules']
                       if item not in items],
        doubled_proofs=[item for item in info['doubled_proofs']
                        if item not in items])


def _base(project_root, spec_path):
    """The version of the spec both sides of a merge started from, as git
    holds it while the file is not yet marked resolved, or None."""
    return drift_module._git(project_root, [
        'show', '--end-of-options',
        projects_module.show_spec(':1', spec_path)]) or None


# ---------------------------------------------------------------------------
# The renumbering
# ---------------------------------------------------------------------------

def _moves(project_root, info, ref, spec_lines, disk, floor, before=None):
    """Step 1: `(lines, spec edits, moved)`. `before` is the merge base's
    copy of the spec where a ref is compared with: a line it holds stays,
    and the other moves. `spec_lines` are the spec's
    lines as `info` was read from them, and `disk` maps a line's number
    there to its number in the file on disk, the one printed. `moved` maps
    each id that moves to `(new id, the moving line's text)`; a spec edit is
    `(line number in spec_lines, function of the line)`."""
    lines, edits, moved = [], [], {}
    follows = []
    for entry in drift_module.numbers_twice(
            project_root, {info['name']: info}, ref,
            spec_lines={info['name']: spec_lines},
            floor={info['name']: floor}):
        item, to, moving = entry['id'], entry['to'], entry['moves']
        shape = {'neither': MOVES_NEITHER,
                 'no_default': MOVES_NO_DEFAULT}.get(entry['case'], MOVES)
        held = drift_module.text_of(before or {}, item)
        if shape is MOVES_NEITHER and held is not None:
            added = [line for line in info['doubled_lines'][item]
                     if line['text'] != held]
            if len(added) < len(info['doubled_lines'][item]):
                moving, shape = added[-1], MOVES
        values = (info['name'], item, disk(moving['line']), to, moving['text'])
        lines.append(shape % (values + ((ref,) if shape is MOVES_NEITHER
                                        else ())))
        edits.append((moving['line'],
                      lambda text, old=item, new=to: _set_id(text, old, new)))
        moved[item] = (to, moving['text'])
        for follow in entry.get('follows') or ():
            follows.append(PROOF_FOLLOWS % (info['name'], follow['proof'],
                                            disk(follow['line']), to))
            edits.append((follow['line'], lambda text, old=item, new=to:
                           _set_rule(text, old, new)))
    return lines + follows, edits, moved


def _raised(floor, moved):
    """`floor`, each kind raised to the highest number `moved` moved a line
    of that kind to."""
    return {kind: max([floor[kind]] + [
        drift_module._rule_number(to) for to, _text in moved.values()
        if to.startswith(kind + '-')]) for kind in floor}


def _floor(copies, claimed):
    """`{'RULE': n, 'PROOF': m}`: the highest number of each kind that any of
    `copies`, parsed specs, holds or names in its `> Highest-` line, or that
    `claimed`, ids, names; 0 where none does. The next free number of a kind
    is above it, for `--next` and for a line that moves alike."""
    ids = set(claimed).union(*[_ids_of(copy) for copy in copies])
    return {kind: max([copy.get(highest) or 0 for copy in copies]
                      + [drift_module._rule_number(item) for item in ids
                         if item.startswith(kind + '-')] + [0])
            for kind, highest in (('RULE', 'highest_rule'),
                                  ('PROOF', 'highest_proof'))}


def _collision_moves(project_root, info, ref, found, spec_lines, disk, moved,
                     floor):
    """`(lines, spec edits)` for each number this branch added that `ref`
    holds with other text or has retired, `found` (`collisions`), each
    moving above the highest number either side holds; `moved` gains
    each."""
    lines, edits, follows = [], [], []
    taken = {kind: [number] for kind, number in floor.items()}
    for entry in found:
        item = entry['id']
        if item in moved:
            continue
        number = next((index for index, text in enumerate(spec_lines, 1)
                       if _line_id(text) == item), None)
        if number is None:
            continue
        to = drift_module._next_free(info, item.split('-')[0], taken)
        shape = MOVES_TAKEN if entry['kind'] == 'taken' else MOVES_RETIRED
        lines.append(shape % (info['name'], item, disk(number), to,
                              entry['text'], ref, item))
        edits.append((number,
                      lambda text, old=item, new=to: _set_id(text, old, new)))
        moved[item] = (to, entry['text'])
        if item.startswith('RULE-'):
            for follow in drift_module._follows(
                    project_root, ref, info, item,
                    [_bare(text) for text in spec_lines]):
                follows.append(PROOF_FOLLOWS % (info['name'], follow['proof'],
                                                disk(follow['line']), to))
                edits.append((follow['line'], lambda text, old=item, new=to:
                              _set_rule(text, old, new)))
    return lines + follows, edits


class _Run(object):
    """What one run reads once for every spec it plans, each when it is first
    asked for: `ref`, the ref given or else the branch this checkout's work
    joins, None where this clone holds no such branch; with a ref
    given, `base`, its merge base with `HEAD`, and `ours` and `theirs`, the
    spec files each side changed since; the test comments; and which of them
    a rewording left on the wrong id."""

    def __init__(self, project_root, names, features, against=None, base=None):
        self.root = project_root
        self.names = names
        self.features = features
        self.against = against
        self.base = base
        joins = None if against else drift_module.base_branch(project_root)
        self.ref = against or (
            joins if joins and drift_module._names(project_root, joins)
            else None)
        self.ours = self.theirs = None
        if against:
            self.ours = collisions_module._changed_specs(project_root, base)
            self.theirs = (collisions_module._changed_specs(
                project_root, base, against) if self.ours else set())
        self._scanned = self._stale = None
        self._on_ref = {}

    def scanned(self):
        if self._scanned is None:
            self._scanned = markers_module.scan(self.root)
        return self._scanned

    def stale(self):
        """Step 3's comments; none while a spec this run reads holds a
        conflict, so resolving one moves no comment whose number stays."""
        if self._stale is None and any(
                _blocks(_read(os.path.join(self.root, *self.features[name][
                    'spec_path'].split('/')))) for name in self.names):
            self._stale = {}
        if self._stale is None:
            self._stale = {
                (entry['file'], entry['line'], entry['id']): entry['now_under']
                for entry in wording_module.stale_comments(
                    self.root, {name: self.features[name]
                                for name in self.names},
                    scanned=self.scanned())}
        return self._stale

    def on_ref(self, sha):
        """True where the ref compared with holds the commit `sha`."""
        if sha not in self._on_ref:
            self._on_ref[sha] = _in_history(self.root, sha, self.ref)
        return self._on_ref[sha]

    def ours_names(self, feature, item):
        """True where a test comment of this branch names `feature item`: one
        not committed, or that no commit `ref` holds last wrote."""
        for path, scanned in self.scanned().items():
            for marker in scanned.markers:
                if (marker.feature, marker.id) == (feature, item):
                    sha = drift_module._blamed_commit(self.root, path,
                                                      marker.line)
                    if sha is None or not self.on_ref(sha):
                        return True
        return False


def _own_proofs(run, info, spec_lines, disk, moved, floor):
    """`(lines, spec edits, ids)`: for each proof line that names a moved
    rule and that `ref`'s copy holds word for word, so that it is `ref`'s
    there, a proof of this branch's own that names the rule's new number.
    `moved` gains each such proof, and `ids` are they: a test comment naming
    one is told `ref`'s or this branch's by its commit, the text being one.

    Before a merge the line is this branch's and takes the new number. Once
    merged, the rule written twice, one line stands for both sides, and the
    proof is written again below it where a comment of this branch names it.
    A line the merge base holds belongs to neither side and stays."""
    rules = {item: to for item, (to, _text) in moved.items()
             if item.startswith('RULE-')}
    if not rules or not run.ref:
        return [], [], set()
    held = (drift_module.default_spec(run.root, run.ref, info) or {})
    shared = set(drift_module._lines(drift_module._git(run.root, [
        'show', '--end-of-options',
        projects_module.show_spec(run.ref, info['spec_path'])])))
    doubled = info.get('doubled_lines') or {}
    # Which of two lines is this branch's is known where `ref` has the other.
    rules = {item: to for item, to in rules.items() if item not in doubled
             or drift_module.text_of(held, item)
             in [line['text'] for line in doubled[item]]}
    before = None
    lines, edits, ids = [], [], set()
    taken = {kind: [number] for kind, number in floor.items()}
    for number, text in enumerate(spec_lines, 1):
        proof = specs_module._PROOF_LINE_RE.match(text.strip())
        if not proof or text.strip() not in shared:
            continue
        item, words = proof.group(1), proof.group(3)
        named = [rule for rule in specs_module._split_list(proof.group(2))
                 if rule in rules]
        if not named or item in ids:
            continue
        if item in doubled:
            # Written twice with one text: the copy that moves is ours.
            if item in moved and moved[item][1] == drift_module.text_of(
                    held, item):
                last = doubled[item][-1]['line']
                for rule in named:
                    lines.append(PROOF_FOLLOWS % (info['name'], item,
                                                  disk(last), rules[rule]))
                edits.append((last, _renames(None, None, named, rules)))
                ids.add(item)
            continue
        merged = any(rule in doubled for rule in named)
        if merged:
            if not run.ours_names(info['name'], item):
                continue
        else:
            if before is None:
                before = collisions_module._copy(run.root, run.base,
                                                 info) or {}
            if drift_module.text_of(before, item) is not None:
                continue
        to = drift_module._next_free(info, 'PROOF', taken)
        lines.append((PROOF_AGAIN if merged else PROOF_MOVES) % (
            info['name'], item, disk(number), to,
            ' and '.join(rules[rule] for rule in named), words, run.ref,
            item))
        rename = _renames(item, to, named, rules)
        edits.append((number, (lambda line, change=rename: _bare(line)
                               + (line[len(_bare(line)):] or '\n')
                               + change(line)) if merged else rename))
        moved[item] = (to, proof.group(3))
        ids.add(item)
    return lines, edits, ids


def _renames(item, to, named, rules):
    """The function of a proof line that writes its id `item` as `to`, where
    given, and each rule of `named` as `rules` has it."""
    def change(line):
        for rule in named:
            line = _set_rule(line, rule, rules[rule])
        return _set_id(line, item, to) if item else line
    return change


def _comments(run, info, moved, shared=()):
    """Steps 2 and 3: `(lines, file edits, the number of comments changed,
    the number left, the comments read)`. A file edit is `(path, line
    number, function of the line)`; a comment read is `(path, line number)`,
    one naming a moved id, whether or not it moves.

    Compared with a ref, a comment is the ref's where a commit the ref holds
    last wrote it, and this branch's otherwise, committed or not: this
    branch's all move. One naming a proof of `shared`, whose text both sides
    hold, is told apart so in any run. Step 3 is left to a run with no ref,
    so a run that moves no number reads no comment and starts no blame."""
    if run.against and not moved:
        return [], [], 0, 0, set()
    project_root, name = run.root, info['name']
    read = set()
    cache = {}
    moves, follows, uncommitted, edits = [], [], [], []
    doubled = set(info.get('doubled_lines') or {})
    scanned = run.scanned()
    stale = {} if run.against else run.stale()
    for path in sorted(scanned):
        for marker in scanned[path].markers:
            if marker.feature != name:
                continue
            if marker.id in moved:
                read.add((path, marker.line))
                to, text = moved[marker.id]
                sha = drift_module._blamed_commit(project_root, path,
                                                  marker.line)
                if run.against:
                    if sha is not None and run.on_ref(sha):
                        continue
                elif sha is None:
                    uncommitted.append(COMMENT_UNCOMMITTED % (
                        path, marker.line, name, marker.id))
                    continue
                elif marker.id in shared:
                    if run.on_ref(sha):
                        continue
                elif drift_module.text_of(drift_module.spec_at(
                        project_root, sha, name, info['spec_path'], cache),
                        marker.id) != text:
                    continue
                moves.append(COMMENT_MOVES % (path, marker.line, name,
                                              marker.id, to))
            elif marker.id not in doubled:
                to = stale.get((path, marker.line, marker.id))
                if not to:
                    continue
                follows.append(COMMENT_FOLLOWS % (path, marker.line, name,
                                                  marker.id, to))
            else:
                continue
            edits.append((path, marker.line,
                          lambda text, old=marker.id, new=to:
                          _set_comment(text, name, old, new)))
    return (moves + follows + uncommitted, edits, len(edits),
            len(uncommitted), read)


def _highest_lines(info, moved):
    """Step 4: `(lines, spec edits)` for each Highest line the moves raise."""
    lines, edits = [], []
    for kind, prefix in (('Rule', 'RULE-'), ('Proof', 'PROOF-')):
        numbers = [int(to.split('-')[1]) for to, _ in moved.values()
                   if to.startswith(prefix)]
        old = _highest(info, kind)
        if not numbers or old is None or max(numbers) <= old:
            continue
        new = max(numbers)
        lines.append(HIGHEST % (info['name'], kind, old, new))
        pattern = re.compile(r'^(>[ \t]*Highest-%s:[ \t]*)%d\b' % (kind, old))
        edits.append((pattern, new))
    return lines, edits


def _other_refs(project_root, ref):
    """Every local branch but the current one, and every remote branch but a
    remote's `HEAD` and the branch compared with, as full ref names."""
    current = drift_module._git(project_root, ['symbolic-ref', '-q', 'HEAD'])
    out = drift_module._git(project_root, [
        'for-each-ref', '--format=%(refname)', _HEADS, _REMOTES])
    refs = []
    for name in out.splitlines():
        if name == current or name.endswith('/HEAD'):
            continue
        if ref and name in (_REMOTES + ref, _HEADS + ref):
            continue
        refs.append(name)
    return refs


def _short(name):
    for prefix in (_HEADS, _REMOTES):
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def _other_branches(run, info, moved):
    """Step 5: one line per comment on another branch that names a moved id
    and that the branch wrote for the line that moves; none, and no git call,
    where nothing moves. The commits that neither `HEAD` nor `run.ref` holds
    are asked once, whatever the number of branches, for one that touches
    such a comment, and only a branch holding one is read."""
    if not moved:
        return []
    root, name = run.root, info['name']
    pattern = r'purlin:[[:space:]]+%s[[:space:]]+(%s)([^0-9]|$)' % (
        name, '|'.join(sorted(moved)))
    commits, paths = [], set()
    for line in drift_module._git(root, [
            '-c', 'core.quotepath=false', '-c', 'log.showSignature=false',
            'log', '--format=%x01%H', '--name-only', '--no-renames',
            '--relative', '--full-history', '-G' + pattern, '--branches',
            '--remotes', '^HEAD'] + (['^' + run.ref] if run.ref else [])
            + ['--', '.'], timeout=60).splitlines():
        if line.startswith('\x01'):
            commits.append(line[1:])
        elif line:
            paths.add(line)
    if not commits:
        return []
    holding = drift_module._git(root, ['for-each-ref', '--format=%(refname)'] + [
        '--contains=' + sha for sha in commits] + [_HEADS, _REMOTES])
    refs = [full for full in _other_refs(root, run.ref)
            if full in holding.splitlines()]
    copies = _copies_at(root, info, refs)
    theirs = drift_module.default_spec(root, run.ref, info) or {}
    lines, ours = [], {}
    for full in refs:
        for hit in drift_module._git(root, [
                'grep', '-n', '-I', '-z', '-E', pattern, full, '--']
                + [':(literal)' + path for path in sorted(paths)]).split('\n'):
            parts = hit.split('\0')
            if len(parts) < 3 or not parts[1].isdigit():
                continue
            path, number = parts[0][len(full) + 1:], int(parts[1])
            feature, item = markers_module.parse_comment(parts[2]) or (None,
                                                                       None)
            if feature != name or item not in moved:
                continue
            if item not in ours:
                ours[item] = _held_here(run, info, item, moved[item][1],
                                        drift_module.text_of(theirs, item))
            if not _means_ours(copies.get(full) or {}, item, ours[item]):
                continue
            sha = drift_module._blamed_commit(root, path, number, rev=full)
            if sha and (_in_history(root, sha)
                        or run.ref and run.on_ref(sha)):
                continue
            lines.append(OTHER_BRANCH % (_short(full), name, item, path,
                                         number, moved[item][0]))
    return lines


def _held_here(run, info, item, text, on_ref):
    """Every text this branch has held under the moved id `item`: `text`, the
    moving line's, and, compared with a ref, each it read since the merge
    base, less `on_ref`, the text of the line that keeps the number."""
    held = {text.strip()}
    if run.against:
        held |= collisions_module._texts_since(run.root, run.base, 'HEAD',
                                               info, item)
        held -= {(on_ref or '').strip()} - {text.strip()}
    return held


def _means_ours(copy, item, ours):
    """True where a branch holding the spec as `copy` has the moving line
    under `item`, one of `ours`, or no line of that id at all, so what its
    comment names cannot be told."""
    texts = [line['text'] for line in
             (copy.get('doubled_lines') or {}).get(item) or ()]
    if not texts and drift_module.text_of(copy, item) is not None:
        texts = [drift_module.text_of(copy, item)]
    return not texts or any(text.strip() in ours for text in texts)


def _cited_in_spec(project_root, info, moved, ref, spec_lines, disk, edited,
                   names):
    """Step 6 in the spec itself: `[(path, line on disk, id, id)]` for each
    line whose words name a moved id, or a proof line that names a moved rule
    and is not in `edited`. A line `ref`'s copy also holds means `ref`'s
    line, and an id after the name of another spec, one of `names`, is that
    spec's."""
    on_ref = set(drift_module._lines(drift_module._git(project_root, [
        'show', '--end-of-options',
        projects_module.show_spec(ref, info['spec_path'])]))) if ref else ()
    found = []
    for number, line in enumerate(spec_lines, 1):
        words = line.strip()
        if words in on_ref:
            continue
        rule = specs_module._RULE_RE.match(words)
        proof = specs_module._PROOF_LINE_RE.match(words)
        if rule:
            words = rule.group(2)
        elif proof:
            words = proof.group(3)
            if number not in edited:
                words = '%s: %s' % (proof.group(2), words)
        for item in moved:
            if any(before not in names or before == info['name']
                   for before in re.findall(
                       r'(?:(?<![\w-])(\w[\w-]*)\s+)?\b%s\b' % item, words)):
                found.append((info['spec_path'], disk(number), item, item))
    return found


def _cited_elsewhere(project_root, info, moved, read):
    """Step 6 in every other tracked file under the project folder:
    `[(path, line, id, "<spec> <id>")]`, in one git call. A comment step 2
    read, `read`, is not named, nor what a run wrote under `.purlin/`, nor a
    file of a project below that holds a spec of this name."""
    name = info['name']
    out = drift_module._git(project_root, [
        '-c', 'grep.fullName=false', '-c', 'grep.column=false', 'grep',
        '--no-color', '-n', '-I', '-z', '-E',
        '%s[[:space:]]+(%s)' % (name, '|'.join(sorted(moved))), '--', '.',
        ':(exclude,literal)%s' % info['spec_path'], ':(exclude,glob)**/.purlin/**'],
        timeout=60)
    found, below, own = [], None, {}
    for hit in out.split('\n'):
        parts = hit.split('\0')
        if len(parts) < 3 or not parts[1].isdigit():
            continue
        path, number = parts[0], int(parts[1])
        if (path, number) in read:
            continue
        if below is None:
            below = projects_module.prune_dirs(project_root)
        folder = projects_module._nearest(path, below)
        if folder is not None:
            if folder not in own:
                own[folder] = name in specs_module.scan_specs(
                    os.path.join(project_root, *folder.split('/')))
            if own[folder]:
                continue
        found += [(path, number, item, '%s %s' % (name, item))
                  for item in moved
                  if re.search(r'(?<![\w-])%s\s+%s\b' % (name, item),
                               parts[2])]
    return found


def _cited(project_root, info, moved, ref, spec_lines, disk, edited, names,
           read):
    """Step 6: one plan line per line that cites a moved id, by file, line
    and id, each once; none, and no git call, where nothing moves."""
    if not moved:
        return []
    found = (_cited_in_spec(project_root, info, moved, ref, spec_lines, disk,
                            edited, names)
             + _cited_elsewhere(project_root, info, moved, read))
    order = lambda entry: entry[:2] + (entry[2].split('-')[0] != 'RULE',
                                       drift_module._rule_number(entry[2]))
    return [CITED % (path, number, cited, moved[item][0])
            for path, number, item, cited in sorted(set(found), key=order)]


def _in_history(project_root, sha, rev='HEAD'):
    """True when the commit `sha` is in the history of `rev`."""
    try:
        return subprocess.run(
            ['git', 'merge-base', '--is-ancestor', '--end-of-options', sha,
             rev], capture_output=True, cwd=project_root,
            timeout=15).returncode == 0
    except (subprocess.SubprocessError, OSError):
        return False


def plan(run, feature):
    """The plan for `feature`, one of `run.features`.

    `{'lines', 'resolved', 'conflicts', 'spec_edits', 'highest_edits',
    'comment_edits', 'spec_lines', 'comments', 'cited', 'taken'}`: `lines`
    are the plan's lines in order, the conflicts' first, without the closing
    line; `resolved` is the spec's text, line by line, once its conflicts are
    resolved, which the edits are made over; `conflicts` counts the conflicts
    resolved, `left` those left as they are, `uncommitted` the test comments
    not committed that name a moved id and stay, `cited` holds a line for
    each other line that cites one and `elsewhere` one for each comment on
    another branch, which the run prints after every spec's
    plan, and `taken` is each id a line moves to.

    Where `run` compares with a ref, that ref stands for the default branch,
    every number moves above the highest that ref's copy holds, each number
    this branch added that the ref holds with other text or has retired
    moves too (`collisions.collisions`), and a number the merge base or the
    ref writes twice itself stays.
    """
    project_root, ref = run.root, run.ref
    path = run.features[feature]['spec_path']
    spec_lines = _read(os.path.join(project_root, *path.split('/')))
    found = (conflicts(spec_lines, _base(project_root, path))
             if _blocks(spec_lines) else [])
    kept = resolve(spec_lines, found)
    resolved = [line for _number, line in kept]
    info = specs_module._parse_spec(feature, path, ''.join(resolved))
    disk = lambda number: kept[number - 1][0]

    twice = _outside(info, found, kept)
    before, copies, collided = None, [], []
    if run.against and twice.get('doubled_lines'):
        before = collisions_module._copy(project_root, run.base, info) or {}
        copies = [collisions_module._copy(project_root, ref, info) or {}]
        twice = _without(twice, {
            item for item in twice['doubled_lines']
            if any(item in (copy.get('doubled_lines') or {})
                   for copy in [before] + copies)})
    if run.against and path in run.theirs:
        collided = collisions_module.collisions(
            project_root, ref, {feature: info}, run.base)
        copies = copies or [collisions_module._copy(project_root, ref, info)
                            or {}]
    move_lines, spec_edits, moved, shared = [], [], {}, set()
    if twice.get('doubled_lines') or collided:
        with _claims(project_root, keep=False) as claims:
            floor = _floor(copies, claims.get(
                projects_module.git_prefix(project_root) + path) or {})
        if twice.get('doubled_lines'):
            move_lines, spec_edits, moved = _moves(
                project_root, twice, ref, resolved, disk, floor, before)
        more_lines, more_edits = _collision_moves(
            project_root, info, ref, collided, resolved, disk, moved,
            _raised(floor, moved))
        own_lines, own_edits, shared = _own_proofs(
            run, twice, resolved, disk, moved, _raised(floor, moved))
        move_lines += more_lines + own_lines
        spec_edits += more_edits + own_edits
    comment_lines, comment_edits, comments, uncommitted, read = _comments(
        run, info, moved, shared)
    highest_lines, highest_edits = _highest_lines(info, moved)
    return {'info': info,
            'lines': (_conflict_lines(feature, found) + move_lines
                      + comment_lines + highest_lines),
            'resolved': resolved,
            'conflicts': len([conflict for conflict in found
                              if conflict['kind'] != 'left']),
            'left': len([conflict for conflict in found
                         if conflict['kind'] == 'left']),
            'uncommitted': uncommitted,
            'spec_edits': spec_edits, 'highest_edits': highest_edits,
            'comment_edits': comment_edits, 'spec_lines': len(spec_edits),
            'comments': comments,
            'cited': _cited(project_root, info, moved, ref, resolved, disk,
                            {number for number, _edit in spec_edits},
                            run.features, read),
            'elsewhere': _other_branches(run, info, moved),
            'taken': [to for to, _text in moved.values()]}


def apply(project_root, planned):
    """Write the spec with its conflicts resolved, then make the edits
    `planned` holds. Nothing is staged or committed."""
    spec = os.path.join(project_root,
                        *planned['info']['spec_path'].split('/'))
    lines = list(planned['resolved'])
    for number, edit in planned['spec_edits']:
        lines[number - 1] = edit(lines[number - 1])
    for pattern, new in planned['highest_edits']:
        lines = [pattern.sub(r'\g<1>%d' % new, line) for line in lines]
    _write(spec, lines)
    by_file = {}
    for path, number, edit in planned['comment_edits']:
        by_file.setdefault(path, []).append((number, edit))
    for path, changes in by_file.items():
        full = os.path.join(project_root, *path.split('/'))
        lines = _read(full)
        for number, edit in changes:
            lines[number - 1] = edit(lines[number - 1])
        _write(full, lines)


def _answered_yes(out, source):
    """Ask `ASK` on `out` and read one line of `source`. Reading the input
    rather than testing for a terminal lets a script pipe its answer in, and
    the end of input is no, so a run with nobody there changes nothing."""
    out.write(ASK)
    out.flush()
    answer = source.readline()
    if not source.isatty():
        # No terminal echoed the answer's line end, so the next line starts
        # on a line of its own.
        out.write('\n')
    return answer.strip().lower() in ('y', 'yes')


def _exit(plans, unread=(), yes_given=True):
    """`EXIT_LEFT` where something is left for a person, else `EXIT_OK`:
    `unread` names the specs that could not be read."""
    if unread or not yes_given:
        return EXIT_LEFT
    if any(planned['left'] or planned['uncommitted'] for planned in plans):
        return EXIT_LEFT
    return EXIT_OK


def run(project_root, feature, dry_run=False, yes=False, out=None,
        source=None, against=None, every=False, only=(), committing=False):
    """Print the plan; make it on `yes` or a yes read from `source`, never
    on `dry_run`; return the exit code. `every` plans every spec of the
    project in one plan, or those `only` names where it names any; `against`
    names the ref to compare with. `committing` is for a caller about to
    commit: with nothing to do nothing is printed, and no line says that
    nothing is committed."""
    out = out or sys.stdout
    base = None
    if against:
        base, why = collisions_module.against(project_root, against)
        if base is None:
            print(why, file=out)
            return EXIT_LEFT
    features = specs_module.scan_specs(project_root)
    if not every and feature not in features:
        print(NOT_A_SPEC % feature, file=out)
        return EXIT_NOT_A_SPEC
    names = (sorted(set(only) & set(features) if only else features) if every
             else [feature])
    # A spec that cannot be read is left as it is, and named, but by a run
    # about to commit, which names it itself and carries on.
    unread = [name for name in names if features[name].get('unread')]
    names = [name for name in names if name not in unread]
    if committing:
        unread = []
    for name in unread:
        print(specs_module.unread_line(name, features[name]), file=out)
    ending = '' if committing else NOT_COMMITTED
    shared = _Run(project_root, names, features, against, base)
    plans = [plan(shared, name) for name in names if shared.ours is None
             or features[name]['spec_path'] in shared.ours]
    for planned in plans:
        for line in planned['lines']:
            print(line, file=out)
    # What a person may have to change by hand: this checkout's lines first.
    cited = [line for key in ('cited', 'elsewhere') for planned in plans
             for line in planned[key]]
    for line in cited[:CITED_NAMED]:
        print(line, file=out)
    rest = len(cited) - CITED_NAMED
    if rest > 0:
        print(CITED_REST % (('1 more line names', 'is') if rest == 1 else
                            ('%d more lines name' % rest, 'are')), file=out)
    doing = [planned for planned in plans
             if planned['spec_edits'] or planned['comment_edits']
             or planned['conflicts']]
    left = any(planned['left'] for planned in plans)
    if dry_run and (doing or left):
        moves = any(planned['spec_edits'] or planned['comment_edits']
                    for planned in doing)
        print(ASK_FIRST % (ASK_LEFT if left else ASK_MOVES)
              if left or moves else NO_NEED, file=out)
    if not doing:
        if committing:
            pass
        elif every:
            print(NOTHING_ALL % _plural(len(names), 'spec'), file=out)
        elif not unread:
            print(NOTHING % feature, file=out)
        return _exit(plans, unread)
    if dry_run:
        print(DRY_RUN, file=out)
        return EXIT_OK
    if not yes and not _answered_yes(out, source or sys.stdin):
        print(NOT_DONE, file=out)
        return _exit(plans, yes_given=False)
    for planned in doing:
        apply(project_root, planned)
    _claim(project_root, doing)
    renumbered = [planned for planned in doing
                  if planned['spec_edits'] or planned['comment_edits']]
    resolved = sum(planned['conflicts'] for planned in doing)
    where = (_plural(len(renumbered), 'spec') if every
             else feature)
    if not renumbered:
        print(RESOLVED % (_plural(resolved, 'conflict'),
                          _plural(len(doing), 'spec') if every
                          else feature) + ending, file=out)
        return _exit(plans, unread)
    if resolved:
        print(RESOLVED % (_plural(resolved, 'conflict'),
                          _plural(len(doing), 'spec') if every else feature),
              file=out)
    print(DONE % (where,
                  _plural(sum(p['spec_lines'] for p in renumbered),
                          'spec line'),
                  _plural(sum(p['comments'] for p in renumbered),
                          'test comment')) + ending, file=out)
    return _exit(plans, unread)


def joins(project_root, out=None):
    """`(ref, None)`, the branch this checkout's work joins, or `(None, why)`
    where none is known (`collisions.compared_with`), for a repair about to
    compare with it. Its remote is fetched first as `--next` fetches it
    (`_fetch`), so a branch that moved since is seen, unless this branch
    changed no spec and so has no number to move."""
    ref, _why = collisions_module.compared_with(project_root, '')
    base = collisions_module.against(project_root, ref)[0] if ref else None
    if base is None or collisions_module._changed_specs(project_root, base):
        _fetch(project_root, out)
        ref, _why = collisions_module.compared_with(project_root, '')
    return ref, _why


def before_commit(project_root, names=()):
    """The repair `--all --against --yes` makes, as `purlin:test --commit`
    asks for it before anything runs, over the specs `names` where it names
    any. `(what it printed, True where something is left for a person)`:
    `('', False)` where nothing moves, and where there is no branch to
    compare with or this clone cannot compare with it, which the status
    says."""
    out = io.StringIO()
    ref, _why = joins(project_root, out)
    if ref is None or collisions_module.against(project_root, ref)[0] is None:
        return out.getvalue(), False
    code = run(project_root, None, yes=True, out=out, against=ref, every=True,
               only=names, committing=True)
    return out.getvalue(), code == EXIT_LEFT


# ---------------------------------------------------------------------------
# The next free numbers, and the claims on them
# ---------------------------------------------------------------------------

# A claim on a number no branch came to hold ends after this many seconds.
CLAIM_SECONDS = 14 * 24 * 60 * 60
# How long a run waits for another that is taking numbers.
_LOCK_SECONDS = 30
_CLAIMED_RE = re.compile(r'(?:RULE|PROOF)-[0-9]+$')
_LOCK_HELD = (errno.EACCES, errno.EAGAIN, errno.EDEADLK)


def _claims_folder(project_root):
    """`(folder, worktree)`: the folder of the clone's claims, under the git
    folder every worktree of it shares, and what names this worktree among
    them, its own git folder as seen from the shared one; `(None, None)`
    outside a git repository."""
    found = drift_module._git(project_root, [
        'rev-parse', '--git-common-dir', '--git-dir']).splitlines()
    if len(found) != 2:
        return None, None
    common, own = [os.path.realpath(os.path.join(project_root, path))
                   for path in found]
    return (os.path.join(common, 'purlin'),
            os.path.relpath(own, common).replace(os.sep, '/'))


def _lock(handle):
    """Take the lock on the open file `handle`, waiting while another run
    holds it. False where it cannot be had. The system lets go of the lock
    when a run ends, however it ends."""
    deadline = time.monotonic() + _LOCK_SECONDS
    while True:
        try:
            if fcntl:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            else:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError as error:
            if error.errno not in _LOCK_HELD or time.monotonic() > deadline:
                return False
        time.sleep(0.02)


def _unlock(handle):
    if fcntl:
        fcntl.flock(handle, fcntl.LOCK_UN)
    else:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def _read_claims(path):
    """`{spec's path from the git top folder: {id: {'at': when it was given,
    'by': the worktree it was given to}}}`, less each claim 14 days old; `{}`
    where the file cannot be read as that."""
    now = time.time()
    try:
        with open(path, encoding='utf-8') as handle:
            return {spec: {item: {'at': claim['at'], 'by': claim['by']}
                           for item, claim in given.items()
                           if _CLAIMED_RE.match(item)
                           and abs(now - claim['at']) < CLAIM_SECONDS}
                    for spec, given in json.load(handle).items()}
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return {}


def _write_beside(path, held):
    """Write `held` as JSON beside `path`, then put that file in its place, so
    no run reads half of one. A file that cannot be written is left out."""
    beside = '%s.%d' % (path, os.getpid())
    try:
        with open(beside, 'w', encoding='utf-8') as handle:
            json.dump(held, handle, indent=1, sort_keys=True)
        os.replace(beside, path)
    except OSError:
        with contextlib.suppress(OSError):
            os.remove(beside)


@contextlib.contextmanager
def _claims(project_root, keep=True):
    """The clone's claims, for one run at a time: what the `with` block
    leaves in them is written at its end, unless `keep` is False. Where they
    cannot be kept the block gets what can be read and nothing is written."""
    folder, _worktree = _claims_folder(project_root)
    path = os.path.join(folder, 'numbers.json') if folder else None
    handle = None
    if folder and (keep or os.path.exists(path)):
        with contextlib.suppress(OSError):
            os.makedirs(folder, exist_ok=True)
            handle = open(os.path.join(folder, 'numbers.lock'), 'ab')
    held = handle is not None and _lock(handle)
    try:
        claims = _read_claims(path) if path else {}
        yield claims
        if held and keep:
            _write_beside(path, {spec: given for spec, given in claims.items()
                                 if given})
    finally:
        if held:
            _unlock(handle)
        if handle is not None:
            handle.close()


def _claim(project_root, plans):
    """Claim each number a line of `plans` took, for the specs it is in."""
    if not any(planned['taken'] for planned in plans):
        return
    prefix = projects_module.git_prefix(project_root)
    _folder, worktree = _claims_folder(project_root)
    claim = {'at': int(time.time()), 'by': worktree}
    with _claims(project_root) as claims:
        for planned in plans:
            claims.setdefault(prefix + planned['info']['spec_path'],
                              {}).update(dict.fromkeys(planned['taken'],
                                                       claim))


# How long a run waits for a fetch, and how long one it tried, or an update
# of the branch, saves the next.
_FETCH_SECONDS = 10
_FETCHED_SECONDS = 5 * 60


def _to_fetch(project_root):
    """`(remote, branch)`: the remote of the branch this checkout's work joins
    and that branch, or else `origin`, or else the first remote, with None;
    `(None, None)` in a clone with no remote."""
    remotes = drift_module._git(project_root, ['remote']).splitlines()
    if not remotes:
        return None, None
    ref = drift_module.base_branch(project_root) or ''
    its = [name for name in remotes if ref.startswith(name + '/')]
    if its:
        return max(its, key=len), ref
    return ('origin' if 'origin' in remotes else remotes[0]), None


def _read_fetches(path):
    """`{remote: when a run last tried to fetch it}`, or `{}`."""
    try:
        with open(path, encoding='utf-8') as handle:
            return {remote: at for remote, at in json.load(handle).items()
                    if isinstance(at, (int, float))}
    except (OSError, ValueError, AttributeError):
        return {}


def _fetch(project_root, out=None):
    """Fetch the remote `_to_fetch` names, unless its branch was updated or a
    fetch of it tried, whether it worked or not, in the last
    `_FETCHED_SECONDS`: a machine with no network waits once, not each time.
    It asks for no credential, it is stopped with every program it started
    after `_FETCH_SECONDS`, printing `NOT_REACHED`, and it says nothing
    however else it ends."""
    remote, branch = _to_fetch(project_root)
    if remote is None:
        return
    age = drift_module.fetched_age(project_root, branch)
    if age is not None and age < _FETCHED_SECONDS:
        return
    folder, _worktree = _claims_folder(project_root)
    path = os.path.join(folder, 'fetches.json')
    if 0 <= time.time() - _read_fetches(path).get(remote, 0) \
            < _FETCHED_SECONDS:
        return
    if not _run_fetch(project_root, remote):
        print(NOT_REACHED % remote, file=out or sys.stdout)
    with contextlib.suppress(OSError):
        os.makedirs(folder, exist_ok=True)
    _write_beside(path, dict(_read_fetches(path), **{remote: time.time()}))


def _run_fetch(project_root, remote):
    """`git fetch <remote>`, for `_FETCH_SECONDS` at most: False where it was
    stopped then."""
    # A session of its own has no terminal to ask at, and is stopped whole.
    apart = hasattr(os, 'killpg')
    try:
        fetching = subprocess.Popen(
            ['git', 'fetch', '--quiet', '--no-recurse-submodules', remote],
            cwd=project_root, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=dict(os.environ, GIT_TERMINAL_PROMPT='0'),
            start_new_session=apart)
    except OSError:
        return True
    try:
        fetching.wait(timeout=_FETCH_SECONDS)
        return True
    except subprocess.TimeoutExpired:
        with contextlib.suppress(OSError):
            if apart:
                os.killpg(fetching.pid, signal.SIGKILL)
            else:
                fetching.kill()
        fetching.wait()
        return False


def _branch_copies(project_root, info):
    """The spec `info` as each branch this clone holds has it, local and
    fetched, parsed."""
    refs = drift_module._git(project_root, [
        'for-each-ref', '--format=%(refname)', _HEADS, _REMOTES])
    return list(_copies_at(project_root, info, [
        ref for ref in refs.splitlines()
        if not ref.endswith('/HEAD')]).values())


def _copies_at(project_root, info, refs):
    """`{ref: the spec `info` as it holds it, parsed}`, a ref that holds none
    left out. Refs that hold one file share one parsed copy: a clone with a
    thousand branches holds a few versions of a spec. Two git calls read
    them, whatever the number of refs."""
    if not refs:
        return {}
    path = projects_module.git_prefix(project_root) + info['spec_path']
    # One answer for each ref asked, in order, `<name> missing` among them.
    answers = _cat_file(project_root, '--batch-check', [
        '%s:%s' % (ref, path) for ref in refs]).splitlines()
    held = {ref: fields[0] for ref, fields
            in zip(refs, (answer.split() for answer in answers))
            if len(fields) == 3 and fields[1] == b'blob'}
    data = _cat_file(project_root, '--batch', [
        name.decode('ascii') for name in dict.fromkeys(held.values())])
    parsed, start = {}, 0
    while start < len(data):
        end = data.index(b'\n', start)
        name, _kind, size = data[start:end].split()
        start = end + 1 + int(size) + 1
        parsed[name] = specs_module._parse_spec(
            info['name'], info['spec_path'],
            data[end + 1:start - 1].decode('utf-8', 'replace'))
    return {ref: parsed[name] for ref, name in held.items()
            if name in parsed}


def _cat_file(project_root, how, names):
    """What `git cat-file <how>` answers for `names`; nothing where git gave
    no answer."""
    if not names:
        return b''
    try:
        done = subprocess.run(['git', 'cat-file', how],
                              input='\n'.join(names + ['']).encode('utf-8'),
                              capture_output=True, cwd=project_root,
                              timeout=60)
    except (subprocess.SubprocessError, OSError):
        return b''
    return done.stdout if done.returncode == 0 else b''


def _ids_of(copy):
    """Every rule and proof id a parsed spec holds, one written twice
    included."""
    return (set(copy.get('rules') or {}) | set(copy.get('proofs') or {})
            | set(copy.get('doubled_lines') or {}))


def next_numbers(project_root, feature, rules=1, proofs=1):
    """`{'RULE': [number, ...], 'PROOF': [...]}`: the `rules` and the `proofs`
    numbers this run gives, lowest first; None where it is no spec of this
    checkout. Each number given is claimed for this worktree.

    First come the numbers this worktree claims and its working tree does not
    hold; its other such claims of a kind asked for end. The rest are above
    the highest number of their kind the spec holds or names in its
    `> Highest-` line, in the working tree and on every branch this clone
    holds, local and fetched, and above every number claimed.

    A claim ends where a branch holds the number, never where a working tree
    alone does: no other worktree reads that one."""
    info = specs_module.scan_specs(project_root).get(feature)
    if info is None:
        return None
    spec = projects_module.git_prefix(project_root) + info['spec_path']
    _folder, worktree = _claims_folder(project_root)
    # The branches are read while the claims are held: a number a branch came
    # to hold in between would be neither claimed nor seen.
    with _claims(project_root) as claims:
        branches = _branch_copies(project_root, info)
        copies = [info] + branches
        held = set().union(*[_ids_of(copy) for copy in branches])
        claimed = {item: claim for item, claim
                   in (claims.get(spec) or {}).items() if item not in held}
        given = {}
        for kind, count in (('RULE', rules), ('PROOF', proofs)):
            given[kind] = _given_back(project_root, info, copies, claimed,
                                      worktree, kind, count)
            first = _floor(copies, claimed)[kind] + 1
            given[kind] += range(first, first + count - len(given[kind]))
            claimed.update({'%s-%d' % (kind, number): {
                'at': int(time.time()), 'by': worktree}
                for number in given[kind]})
        claims[spec] = claimed
    return given


def _given_back(project_root, info, copies, claimed, worktree, kind, count):
    """The first `count` numbers of `kind` that `claimed` holds for
    `worktree` and the spec there, `info`, does not; where `count` is not 0,
    `claimed` loses the rest. One a branch once held and removed is not
    free, and is lost too: only a number a `> Highest-` line has passed can
    be one."""
    if not count:
        return []
    passed = _floor(copies, ())[kind]
    written = _ids_of(info)
    back = []
    for number in sorted(drift_module._rule_number(item)
                         for item, claim in claimed.items()
                         if claim['by'] == worktree and item not in written
                         and item.startswith(kind + '-')):
        item = '%s-%d' % (kind, number)
        if len(back) < count and not (
                number <= passed and collisions_module.once_held(
                    project_root, '--all', info['spec_path'], item)):
            back.append(number)
        else:
            del claimed[item]
    return back


def _next_line(feature, given):
    said = []
    for word, kind in (('rule', 'RULE'), ('proof', 'PROOF')):
        rows = []
        for number in given[kind]:
            if rows and rows[-1][1] == number - 1:
                rows[-1][1] = number
            else:
                rows.append([number, number])
        ids = ', '.join(
            '%s-%d' % (kind, first) if first == last else
            NEXT_ROW % ('%s-%d' % (kind, first), '%s-%d' % (kind, last))
            for first, last in rows)
        if ids:
            said.append((NEXT_ONE if len(given[kind]) == 1 else NEXT_SEVERAL)
                        % (word, ids))
    return NEXT % (feature, ' and '.join(said))


def main(argv=None):
    console_module.force_utf8_stdio()
    parser = argparse.ArgumentParser(
        prog='renumber.py',
        description='Resolve the conflict a merge left in a spec, renumber a '
                    'number it writes twice or another branch took, and move '
                    'the test comments that name it. It asks before it '
                    'changes a file.')
    parser.add_argument('feature', nargs='?')
    parser.add_argument('--all', action='store_true', dest='every',
                        help='plan every spec of the project')
    parser.add_argument('--against', metavar='REF', nargs='?', const='',
                        help='move the numbers this branch added that REF '
                             'took or retired; with no REF, the branch this '
                             'checkout\'s work joins')
    parser.add_argument('--next', action='store_true', dest='next_free',
                        help='print the next free rule and proof numbers and '
                             'claim them for this worktree')
    parser.add_argument('--rules', type=int, metavar='N',
                        help='how many rule numbers --next gives, 1 unless '
                             'said')
    parser.add_argument('--proofs', type=int, metavar='M',
                        help='how many proof numbers --next gives, 1 unless '
                             'said')
    how = parser.add_mutually_exclusive_group()
    how.add_argument('--dry-run', action='store_true',
                     help='print the plan and change nothing')
    how.add_argument('--yes', action='store_true',
                     help='make the edits without asking')
    parser.add_argument('--project-root', default='.')
    args = parser.parse_args(argv)
    if args.every == bool(args.feature):
        parser.error('name one spec or pass --all')
    if args.next_free:
        if args.every or args.against is not None or args.dry_run or args.yes:
            parser.error('--next takes one spec and nothing else')
        rules, proofs = [1 if count is None else count
                         for count in (args.rules, args.proofs)]
        if min(rules, proofs) < 0 or not rules + proofs:
            parser.error('--rules and --proofs count the numbers to give: 0 '
                         'or more, and not 0 of both')
        _fetch(args.project_root)
        given = next_numbers(args.project_root, args.feature, rules, proofs)
        if given is None:
            print(NOT_A_SPEC % args.feature)
            return EXIT_NOT_A_SPEC
        print(_next_line(args.feature, given))
        return EXIT_OK
    if args.rules is not None or args.proofs is not None:
        parser.error('--rules and --proofs go with --next')
    against = args.against
    if against == '':
        against, why = joins(args.project_root)
        if why:
            if not args.yes:
                print(why)
            return EXIT_OK
    return run(args.project_root, args.feature, dry_run=args.dry_run,
               yes=args.yes, against=against, every=args.every)


if __name__ == '__main__':
    sys.exit(main())
