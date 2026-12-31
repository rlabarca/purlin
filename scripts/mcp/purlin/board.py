"""The columns every surface reads a spec's row from, rendered once.

The dashboard's board and the `purlin:status` table both answer the same
questions about one spec, and they have to answer them in the same
words: a reader who learns the board reads the table without learning it
again. So the columns and the cell text live here, and
each surface renders what this module returns rather than composing its own
string. `scripts/report/src/board.js` mirrors these
strings on the dashboard's side; changing one here changes the table.

The columns, left to right:

    Spec     the spec's name
    Rules    how many rules the spec has
    Proofs   how many proof lines it writes, and how many have no test;
             only where the project writes a proof line at all
    Tests    how many rules pass, and how many are checked by hand, are
             partial or are failing; for an anchor, how many have results
             out of date
    Strong   how many of its rules the audit found strong, of those that
             pass their tests and have a tested proof, wherever a rule of
             the project has an audit entry; for an anchor, whose rules
             get no planted bug and are never found strong, the one word
             of what the audit found

Every when, who and platform detail lives in a hover on the dashboard and on
the rule screen; a cell here carries counts and nothing else.
"""

DOT = ' · '

# The five columns, left to right.
COLUMNS = ('Spec', 'Rules', 'Proofs', 'Tests', 'Strong')
STRONG_COLUMNS = ('Strong',)


def shows_proofs(proofs):
    """Whether the Proofs column and the proof count are shown.

    A project that writes no proof line is shown no count of them.
    """
    return bool(proofs)


def shows_strong(audit, features=()):
    """Whether the Strong column is shown: an audit has read a rule.

    `audit` is the payload's `summary.audit`, read as `summary.has_audit`
    reads it, and `features` the payload's: a rule that carries an audit
    entry answers too, whatever its strong cell reads now. A project no
    audit has read shows no Strong column.
    """
    from purlin import summary
    return summary.has_audit(audit) or any(
        rule.get('audit') for feature in features or ()
        for rule in feature.get('rules') or ())


def columns_for(proofs=1, audited=False):
    """The columns, left to right.

    `proofs` is how many proof lines the project writes; `audited` is
    `shows_strong`'s answer.
    """
    columns = [name for name in COLUMNS[:4]
               if name != 'Proofs' or shows_proofs(proofs)]
    if audited:
        columns.extend(STRONG_COLUMNS)
    return tuple(columns)


def passing(rollup):
    """How many of a spec's rules pass their tests.

    A rule is counted in exactly one bucket, so the rules that pass are the
    ones left after the four that do not: untested, failing, partial and
    checked by hand. Reading it this way means the five buckets always add
    up to the rule total.
    """
    total = rollup.get('rules') or 0
    short = sum(rollup.get(key) or 0
                for key in ('untested', 'failing', 'partial', 'by_hand'))
    return max(total - short, 0)


def strong_met(rollup):
    """How many of a spec's rules the audit found strong."""
    return rollup.get('strong') or 0


# The rollup's five audit flags, one per word `summary.AUDIT_WORDS` counts.
AUDIT_FLAGS = ('strong', 'weak', 'spot_checked', 'audit_out_of_date',
               'not_audited')


def audited_rules(rollup):
    """How many of a spec's rules the audit can speak of: those that pass
    their tests and have a tested proof.

    The sum of the rollup's five audit flags, which is what
    `summary.audit_counts` counts over the same rules: a strong cell reads
    one of the five words only where the passed cell reads `passed` and a
    test answers a proof.
    """
    return sum(rollup.get(key) or 0 for key in AUDIT_FLAGS)


def rules_cell(rollup):
    """`<n>`: how many rules the spec has."""
    return '%d' % (rollup.get('rules') or 0)


def proofs_cell(rollup):
    """`<n>`, and `· <k> no test` when a proof has none.

    The count calls the gap out because a spec can write ten proofs and have
    two of them observed by nothing, and the rule counts beside it would not
    show that.
    """
    total = rollup.get('proofs') or 0
    without = rollup.get('proofs_without_test') or 0
    if not without:
        return '%d' % total
    return '%d%s%d no test' % (total, DOT, without)


def tests_cell(rollup, out_of_date=0):
    """`<passed> of <rules>`, then `· <k> by hand`, `· <k> partial`,
    `· <k> failing` and `· <k> out of date`.

    `out_of_date` is `out_of_date_rules`' count, which a surface passes for
    an anchor alone: an anchor covers the whole project, so any commit can
    leave every one of its results behind, and the cell says how many.
    """
    text = '%d of %d' % (passing(rollup), rollup.get('rules') or 0)
    if rollup.get('by_hand'):
        text += '%s%d by hand' % (DOT, rollup['by_hand'])
    if rollup.get('partial'):
        text += '%s%d partial' % (DOT, rollup['partial'])
    if rollup.get('failing'):
        text += '%s%d failing' % (DOT, rollup['failing'])
    if out_of_date:
        text += '%s%d out of date' % (DOT, out_of_date)
    return text


def out_of_date_rules(rules):
    """How many of a spec's rule entries have a passed cell reading
    `out of date`."""
    from purlin import states
    return sum(1 for rule in rules or ()
               if ((rule.get('cells') or {}).get('passed') or {}).get('word')
               == states.OUT_OF_DATE)


def strong_cell(rollup, anchor=False):
    """`<strong> of <n>`: how many of the spec's rules the audit found
    strong, `<n>` being `audited_rules`.

    Empty where `<n>` is 0: no rule of the spec passes its tests with a
    tested proof. An anchor's cell is `anchor_word` and never a share.
    """
    if anchor:
        return anchor_word(rollup)
    total = audited_rules(rollup)
    if not total:
        return ''
    return '%d of %d' % (strong_met(rollup), total)


def anchor_word(rollup):
    """What the audit found for an anchor, in one word, or nothing.

    No bug is planted for an anchor's rule, so none is found strong: the
    word is `weak` where any rule is, else `out of date` where any rule's
    entry is, else `spot-checked` where every rule of `audited_rules` is,
    else empty.
    """
    if rollup.get('weak'):
        return 'weak'
    if rollup.get('audit_out_of_date'):
        return 'out of date'
    spot_checked = rollup.get('spot_checked') or 0
    if spot_checked and spot_checked == audited_rules(rollup):
        return 'spot-checked'
    return ''


def row_cells(name, rollup, proofs=1, audited=False, anchor=False,
              rules=()):
    """One spec's row, as the tuple the columns describe.

    `proofs` and `audited` are read as `columns_for` reads them; `anchor`
    is the feature entry's `is_anchor` and `rules` its rule entries, which
    an anchor's `Tests` cell counts out of date.
    """
    cells = [name, rules_cell(rollup)]
    if shows_proofs(proofs):
        cells.append(proofs_cell(rollup))
    cells.append(tests_cell(rollup,
                            out_of_date_rules(rules) if anchor else 0))
    if audited:
        cells.append(strong_cell(rollup, anchor))
    return tuple(cells)


# ---------------------------------------------------------------------------
# One rule on one line
# ---------------------------------------------------------------------------

# A rule's line wherever a terminal shows its sentence: the spec, the number
# and the sentence. A status sets the rule's state after it and cuts it at
# RULE_WIDTH characters; `purlin:status --covering` gives it whole.
RULE_LINE = '%s %s: %s'
RULE_WIDTH = 120
CUT = ' ...'
# A status with more rules than this names `EACH_RULE` in place of the lines.
RULES_SHOWN = 40
EACH_RULE = 'Each rule on one line: purlin:status <name>'


def rule_line(name, rule_id, text, width=None):
    """`<name> RULE-<n>: <text>`, on one line. Over `width` characters it is
    cut after its last whole word that leaves room for ` ...`."""
    line = RULE_LINE % (name, rule_id, ' '.join((text or '').split()))
    if width is None or len(line) <= width:
        return line
    head = line[:width - len(CUT) + 1]
    return (head.rsplit(' ', 1)[0] if ' ' in head[len(name) + len(rule_id)
                                                  + 3:]
            else head[:-1]) + CUT


# ---------------------------------------------------------------------------
# The projects below, and the anchors from above
# ---------------------------------------------------------------------------

# The project table's columns, left to right: the child's name with its path
# beside it, its two facts, its rules that pass, and its next step.
PROJECT_COLUMNS = ('Project', 'Tests', 'Sign-off', 'Rules', 'Next')
# A row's `Rules` cell where the child has projects of its own.
DESCENDANTS_ONE = '%d project, %d not met'
DESCENDANTS_MANY = '%d projects, %d not met'
# A row's step where the child's settings name another version of Purlin.
STAMP_DRIFT = '→ purlin:init --update --project %s'
# The same said once under the table, where it holds for several children.
STAMPS_DRIFT = ('%d projects not at this plugin\'s version: '
                'purlin:init --update --all-projects')
# What a child's `Tests` cell adds where results were reused from earlier
# runs: how many.
REUSED = ', %d reused'
# More than FOLD_OVER children fold those met and signed at their code into
# one line.
FOLD_OVER = 5
FOLDED_ONE = '1 more project: met and signed. purlin:status --projects lists it.'
FOLDED_MANY = ('%d more projects: met and signed. purlin:status --projects '
               'lists them.')
# The heading of the anchors a child inherits, and the line the ones that
# pass fold into; `%s` is the project they come from, by its path from the
# git top folder or `the root`.
ANCHORS_FROM = 'Anchors from %s'
ANCHORS_PASS = 'Anchors from %s: %d, all pass'


def project_rules_cell(row):
    """`<passing> of <n>`, then `· <k> projects, <j> not met` where the
    child has projects of its own."""
    rules = row.get('rules') or {}
    text = '%d of %d' % (rules.get('passing') or 0, rules.get('total') or 0)
    below = row.get('descendants')
    if below:
        words = DESCENDANTS_ONE if below.get('count') == 1 else DESCENDANTS_MANY
        text += DOT + words % (below.get('count') or 0,
                               below.get('not_met') or 0)
    return text


def drifting(rows):
    """How many of `rows` wait for an update of their settings."""
    return sum(1 for row in rows or () if row.get('stamp_drift'))


def project_next_cell(row, update=True):
    """The child's next step, then, with `update`, the update its settings
    wait for."""
    parts = [row['next']] if row.get('next') else []
    if update and row.get('stamp_drift'):
        parts.append(STAMP_DRIFT % row.get('name'))
    return '  '.join(parts)


def project_cells(row, name_width=0, update=True):
    """One child's row, as the tuple PROJECT_COLUMNS describes: the name
    set to `name_width`, then its path where the path is not its name.
    `update` is `project_next_cell`'s."""
    from purlin import facts
    name = row.get('name') or row.get('path') or ''
    path = row.get('path') or ''
    project = (name.ljust(name_width) + '  ' + path) if path != name else name
    return (project.rstrip(),
            facts.tests_word(row.get('met'))
            + (REUSED % row['reused'] if row.get('reused') else ''),
            (row.get('signoff') or {}).get('word') or facts.NOT_SIGNED,
            project_rules_cell(row), project_next_cell(row, update))


def folded_projects(rows, every=False):
    """`(shown, folded)`: the rows to show, and how many fold into
    FOLDED_ONE or FOLDED_MANY. With more than FOLD_OVER rows, those met
    and signed at their code fold, unless `every`."""
    from purlin import nested
    rows = list(rows or ())
    if every or len(rows) <= FOLD_OVER:
        return rows, 0
    shown = [row for row in rows
             if not (nested.settled(row) and not row.get('stamp_drift'))]
    return shown, len(rows) - len(shown)


def folded_line(count):
    return FOLDED_ONE if count == 1 else FOLDED_MANY % count
