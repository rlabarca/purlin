/* The Board: how many rules pass their tests and how many the audit found
   strong, and which specs hold the rules that have not got there yet. */

/* The boxes, in the order the work is done. Wherever the project writes a
   proof line the `No proof` box comes first, counting the rules that have
   none yet; then `Passing`, the payload's `summary.steps.passed`, carrying
   the project's total under its label and, where a rule passes with a
   proof a model graded, how many do, `summary.steps.graded`, on a line
   under that; then, where a rule's passed cell
   reads `failed`, `Failing`, counting those rules in the fail tone, so a
   failing rule is on the first screen however many specs the board lists;
   then, where any rule has an audit
   entry, `Strong`, the payload's `summary.audit.strong`. A count is
   green once it is complete and amber until then: `No proof` at zero,
   `Passing` once every rule passes or is checked at sign-off, `Strong` once
   every rule the audit could read that is not an anchor's is strong, the
   share `summary.audit_share` gives the terminal's sentence. Each
   box carries the hover its column carries, read over every spec, but
   `Failing`, whose hover names each spec with a failing rule and how many
   it holds, and `Strong`, whose hover reads the audit's counts. The
   terminal prints a summary sentence; the boxes carry the same counts, so
   the page prints none. */
function statStrip() {
  var summary = DATA.summary || {};
  var total = summary.rules || 0;
  var project = wholeProject();
  var boxes = [];
  if (showsProofs()) {
    var missing = ruleCounts(function (rule) {
      return rule.left === 'no_proof';
    });
    var count = missing.reduce(function (sum, pair) { return sum + pair[1]; },
                               0);
    boxes.push(box(NO_PROOF, count, count ? 'warn' : 'pass',
      missing.map(function (pair) { return pair[0] + DOT + pair[1]; })));
  }
  var passing = (summary.steps || {}).passed || 0;
  var byHand = (summary.steps || {}).by_hand || 0;
  var graded = (summary.steps || {}).graded || 0;
  var atBar = (summary.steps || {}).at_bar || 0;
  boxes.push(box(PASSING, passing, passing + byHand === total ? 'pass' : 'warn',
                 platformLines(project),
                 [total + (total === 1 ? ' rule total' : ' rules total')]
                   .concat(graded ? [graded + GRADED_BY_AI] : [])
                   .concat(atBar ? [atBar + AT_A_BAR] : [])));
  var failing = ruleCounts(function (rule) {
    return cellWord(rule, 'passed') === 'failed';
  });
  if (failing.length) {
    boxes.push(box(FAILING, failing.reduce(function (sum, pair) {
      return sum + pair[1];
    }, 0), 'fail', failing.map(function (pair) {
      return pair[0] + DOT + pair[1];
    })));
  }
  var found = auditShare();
  if (audited() && found.over) {
    var strong = (summary.audit || {}).strong || 0;
    boxes.push(box(STRONG, strong,
                   found.strong === found.over ? 'pass' : 'warn',
                   auditCountLines(), null));
  }
  /* Under 1024 pixels the boxes stand three to a line. Four boxes stand
     four to a line, and two to a line under 768 pixels, so the fourth never
     stands alone under the other three. */
  return '<div class="strip' + (boxes.length > 3 ? ' four' : '')
    + '"><div class="tiles">' + boxes.join('') + '</div></div>';
}

/* One box: its count in its tone, its label, each line of `under` beneath
   the label, and its hover where it has one. */
function box(label, count, hue, lines, under) {
  return '<div class="tile"' + (lines.length ? hover(lines) : '')
    + '><div class="tile-v" style="color:var(--state-' + hue + ')">' + count
    + '</div><div class="tile-l">' + esc(label) + '</div>'
    + (under || []).map(function (text) {
      return '<div class="tile-l tile-t">' + esc(text) + '</div>';
    }).join('')
    + '</div>';
}

/* The specs that hold a rule `counted` answers for, and how many each
   holds, as `[[spec, count]]`, by name. */
function ruleCounts(counted) {
  var byFeature = {};
  var names = [];
  everyRule().forEach(function (pair) {
    if (!counted(pair.rule)) { return; }
    var name = pair.feature.name;
    if (!(name in byFeature)) { byFeature[name] = 0; names.push(name); }
    byFeature[name] += 1;
  });
  return names.sort().map(function (name) { return [name, byFeature[name]]; });
}

/* The columns the project reaches, and no others. Every when, who and
   platform detail is in the cell's hover rather than a column of its own,
   which is what lets every column fit a 1024-wide window.

   `width` is the share of the table the column asks for once every column
   holds its content. A value never breaks inside itself, `42 · 2 no test`
   and `2 of 4 · 1 partial · 1 failing` alike, so each value column is at least
   as wide as its widest value: the rows share the table's own tracks, so that width is
   the same in every row. The spec's name is the one text that gives way,
   cut with an ellipsis at `floor` pixels, its full path in the hover. Under
   1024 pixels the table is no table: each spec is a block of labelled
   pairs, and the stylesheet says how. */
function boardColumns() {
  var columns = [{label: COLUMNS[0], width: '1.7fr', floor: 200},
                 {label: COLUMNS[1], width: '1.6fr'}];
  if (showsProofs()) {
    columns.push({label: COLUMNS[2], width: '2fr'});
  }
  columns.push({label: COLUMNS[3], width: '2fr'});
  if (audited()) {
    columns.push({label: COLUMNS[4], width: '1.5fr'});
  }
  return columns;
}

/* How many proof lines this spec holds, and how many of them no marked test
   runs. A proof nothing tests is the gap between what the spec claims and
   what the tests check, so it is on the board rather than one screen deeper,
   and its ids are in the hover. Both numbers are the rollup's own, so the
   cell reads what `board.proofs_cell` reads: a `@manual` proof declares that
   no test is written for it, and only the payload knows that. */
function proofsCell(feature) {
  var rollup = feature.rollup || {};
  var ids = rollup.proofs_without_test_ids || [];
  return '<span' + hover([ids.length ? 'no test' + DOT + ids.join(', ')
      : 'every proof has a test']) + '>'
    + counts([[rollup.proofs || 0, '', ''],
      [rollup.proofs_without_test || 0, WORDS.no_test, 'warn']]) + '</span>';
}

/* How many rules the spec has, the count alone, as `board.rules_cell`
   reads it: every rule a spec lists is its own. */
function rulesCell(feature) {
  return '<span class="mono">' + (feature.rules || []).length + '</span>';
}

/* What the marked tests found, as the passed cells read it and as
   `board.tests_cell` words it: how many of the spec's rules passed
   everywhere they ran, a rule that reads `graded` among them, then how many are checked by hand, which no test
   runs for, then the two words that say a test did not pass, and, on an
   anchor's row, how many rules read `out of date`, the results its own
   changes left behind. A feature's row never carries that part. The share
   is complete once every rule passes or is checked by hand. The hover says
   which platforms ran and what each found. */
function testsCell(feature) {
  var found = {};
  var rules = feature.rules || [];
  rules.forEach(function (rule) {
    var word = cellWord(rule, 'passed');
    found[word] = (found[word] || 0) + 1;
  });
  var byHand = found['checked at sign-off'] || 0;
  return '<span' + hover(platformLines(feature)) + '>'
    + counts([share((found.passed || 0) + (found.graded || 0), rules.length,
                    byHand),
      [byHand, WORDS.by_hand, 'neutral'],
      [found.partial || 0, WORDS.partial, 'warn'],
      [found.failed || 0, WORDS.failing, 'fail'],
      [feature.is_anchor ? found['out of date'] || 0 : 0, WORDS.out_of_date,
       'warn']]) + '</span>';
}

/* `n of m` as the first part of a count cell: the share reads pass when every
   rule is there, warn while some are, and idle while none is. `aside` is
   how many of the `m` the count never takes in, a rule checked by hand
   among the rules that pass their tests. */
function share(count, total, aside) {
  return [count + ' ' + WORDS.of + ' ' + total, '',
          total && count + (aside || 0) === total ? 'pass'
            : count ? 'warn' : 'idle'];
}

/* How many of the spec's rules the audit found strong, as
   `board.strong_cell` reads it: `<strong> of <n>`, `<n>` the spec's rules
   that pass their tests and have a tested proof, which are the rules whose
   strong cell reads one of the audit's five words. Empty where the spec has
   none. The hover says where the newest audit came from and how old it
   is.

   An anchor's cell is one word and never a share, as `board.anchor_word`
   reads it: no bug is planted for an anchor's rule, so none is found
   strong. `weak`, in the warn tone, where any of those rules is; else
   `out of date` where any is; else `spot-checked` where every one is; else
   empty. Its hover says so first, on a line of its own. */
function strongCell(feature) {
  var read = auditRead(feature);
  if (feature.is_anchor) {
    var word = anchorWord(read);
    return word ? '<span' + hover([NO_ANCHOR_BUG].concat(auditLines(feature)))
      + '>' + counts([[word, '', word === 'weak' ? 'warn' : '']]) + '</span>'
      : '';
  }
  if (!read.length) { return ''; }
  var strong = read.filter(function (rule) {
    return cellWord(rule, 'strong') === 'strong';
  }).length;
  return '<span' + hover(auditLines(feature)) + '>'
    + counts([share(strong, read.length)]) + '</span>';
}

/* What the audit found for an anchor, in one word, or nothing: `read` is
   the anchor's rules the audit can speak of. */
function anchorWord(read) {
  var words = read.map(function (rule) { return cellWord(rule, 'strong'); });
  if (words.indexOf('weak') !== -1) { return 'weak'; }
  if (words.indexOf('out of date') !== -1) { return 'out of date'; }
  return words.length && words.every(function (word) {
    return word === 'spot-checked';
  }) ? 'spot-checked' : '';
}

function featureRow(feature, columns) {
  var rollup = feature.rollup || {};
  var open = !!VIEW.features[feature.name];
  var cells = ['<span class="name"><span class="caret">'
    + (open ? '▼' : '▶') + '</span>'
    + '<span class="n"' + hover([feature.spec_path || feature.name]) + '>'
    + esc(feature.name) + '</span></span>'];
  cells.push(rulesCell(feature));
  if (showsProofs()) { cells.push(proofsCell(feature)); }
  cells.push(testsCell(feature));
  if (audited()) { cells.push(strongCell(feature)); }
  /* Each value cell carries its column's heading, which a narrow screen,
     with no heading row, draws beside the value as a labelled pair. */
  var row = '<div class="tr" data-act="feature" data-feature="'
    + esc(feature.name) + '">' + cells.map(function (cell, index) {
      return '<div' + (index ? ' data-label="' + esc(columns[index].label)
        + '"' : '') + '>' + cell + '</div>';
    }).join('') + '</div>';
  if (!open) { return row; }
  return row + description(feature) + (feature.rules || []).map(function (rule) {
    return '<div class="rule" data-act="rule" data-feature="'
      + esc(rule.feature) + '" data-rule="' + esc(rule.id) + '">'
      + '<span class="rid">' + esc(rule.id) + '</span>'
      + '<span class="rt">' + esc(rule.text) + '</span>'
      + '<span class="rp">' + badges(rule) + '</span></div>';
  }).join('');
}

/* The spec's `> Description:`, drawn when its row is opened, above its
   rules. A spec that writes none shows nothing here. */
function description(feature) {
  return feature.description ? '<p class="desc">' + esc(feature.description)
    + '</p>' : '';
}

/* The band over a category's specs, one row with two ends. At the left the
   glyph, the category's name, which is the strongest thing in the band, and
   how many specs it holds; at the right how many of their rules pass their
   tests, `187 of 187 rules pass`. A band counts the rules of the specs it holds; an
   anchor stands in the anchors' section above and in no band. The whole band
   is the control that folds the group, from the keyboard too, and says
   whether it is open.
   Under 1024 pixels the right end drops beneath the left. */
function groupBand(name, features, columns) {
  var open = VIEW.groups[name] !== false;
  var rules = [].concat.apply([], features.map(function (feature) {
    return feature.rules || [];
  }));
  var total = rules.length;
  var passing = rules.filter(function (rule) {
    return passes(cellWord(rule, 'passed')); }).length;
  return '<div class="group" role="button" tabindex="0" aria-expanded="'
    + (open ? 'true' : 'false') + '" data-act="group" data-group="'
    + esc(name) + '"><span class="gl"><span class="caret" aria-hidden="true">'
    + (open ? '▼' : '▶') + '</span><span class="gt">' + esc(name)
    + '</span><span class="gs">' + features.length
    + (features.length === 1 ? ' spec' : ' specs') + '</span></span>'
    + '<span class="gr"><span class="gc"><b>' + passing + ' ' + WORDS.of + ' '
    + total + '</b> ' + (total === 1 ? 'rule passes' : 'rules pass')
    + '</span></span></div>'
    + (open ? features.map(function (feature) {
      return featureRow(feature, columns);
    }).join('') : '');
}

/* One table under its small label: the heading row, then its rows. The
   table owns the tracks and every row shares them, so a heading and its
   cells start at one edge. A value column is never narrower than its widest
   value; the name gives way at its floor. */
function specTable(label, columns, body) {
  return '<section data-table="' + label.toLowerCase() + '"><p class="eyebrow">'
    + label + '</p><div class="tbl specs" style="--cols:'
    + columns.map(function (c) {
      return 'minmax(' + (c.floor ? c.floor + 'px' : 'max-content') + ','
        + c.width + ')';
    }).join(' ') + '"><div class="th">' + columns.map(function (c) {
      return '<div>' + esc(c.label) + '</div>';
    }).join('') + '</div>' + body + '</div></section>';
}

/* A list with the members `first` answers for moved to its front, each
   part in the order it had. */
function firstThose(list, first) {
  return list.filter(first).concat(list.filter(function (item) {
    return !first(item);
  }));
}

/* --- nested projects ------------------------------------------------- */

/* The words of the `Projects` section and of the inherited anchors, in one
   place. `board.py` prints the same rows for `purlin:status`. The column
   headings reuse the top bar's `TESTS` and `SIGNOFF`, which `app.js`
   declares after this file, so they are read when a row is drawn. */
var PROJECTS = 'Projects';
function projectColumns() { return ['Project', TESTS, SIGNOFF, 'Rules']; }
var NO_DASHBOARD = 'no dashboard yet: run ';
var STATUS_FOR = 'purlin:status --project ';
var STAMP_DRIFT = '→ purlin:init --update --project ';
var ANCHORS_FROM = 'Anchors from ';
var ALL_PASS = ', all pass';

/* A pill whose word is the data's own, set as the machine wrote it rather
   than in capitals, in the tone given. */
function wordPill(word, hue) {
  return '<span class="pill word" style="color:var(--state-' + hue + ')"><b>'
    + esc(word) + '</b></span>';
}

/* The tone of a sign-off: pass at the signed commit, warn once commits
   followed it, neutral where nothing is signed. The top bar's box reads the
   same word by the same test. */
function signoffHue(signoff) {
  if (!signoff || !signoff.version) { return 'neutral'; }
  return / at [0-9a-f]+$/.test(signoff.word || '') ? 'pass' : 'warn';
}

/* The `next` line: the words a person reads, then the command, which is
   machine text, in Courier New. A line with no words before its command,
   `purlin:sign --project <name>`, is the command alone. */
function nextLine(text) {
  var at = String(text).indexOf(': ');
  if (at < 0) { return '<span class="mono">' + esc(text) + '</span>'; }
  return esc(text.slice(0, at + 2)) + '<span class="mono">'
    + esc(text.slice(at + 2)) + '</span>';
}

/* One row per project below this one, in the data's order, which puts the
   rows with work left first. The name in Courier New with the path beside
   it, and, where the project has projects of its own, how many and how many
   of them are not met; then the two pills, the rules that pass, and beneath
   them the lines of what is left. A row whose page exists is a relative link
   to it; a row whose page does not exist says how to write it. */
function projectRow(project) {
  var name = project.name || project.path || '';
  var rules = project.rules || {};
  var found = project.descendants;
  var parts = ['<span class="pname">' + esc(name) + '</span>'];
  if (project.path && project.path !== name) {
    parts.push('<span class="ppath">' + esc(project.path) + '</span>');
  }
  if (found) {
    parts.push('<span class="ppath">' + esc(DOT.slice(1) + found.count
      + (found.count === 1 ? ' project, ' : ' projects, ') + found.not_met
      + ' ' + NOT_MET) + '</span>');
  }
  var cells = ['<span class="pcell">' + parts.join(' ') + '</span>',
    wordPill((project.met ? MET : NOT_MET).toUpperCase(),
             project.met ? 'pass' : 'fail'),
    wordPill((project.signoff || {}).word || NOT_SIGNED,
             signoffHue(project.signoff)),
    counts([share(rules.passing || 0, rules.total || 0)])];
  var lines = [];
  if (project.next) { lines.push('<p>' + nextLine(project.next) + '</p>'); }
  var linked = project.report && project.report_exists;
  if (!linked) {
    lines.push('<p>' + esc(NO_DASHBOARD) + '<span class="mono">'
      + esc(STATUS_FOR + name) + '</span></p>');
  }
  if (project.stamp_drift) {
    lines.push('<p class="mono" style="color:var(--state-warn)">'
      + esc(STAMP_DRIFT + name) + '</p>');
  }
  var inner = cells.map(function (cell, index) {
    return '<div' + (index ? ' data-label="' + esc(projectColumns()[index])
      + '"' : '') + '>' + cell + '</div>';
  }).join('') + (lines.length ? '<div class="pnext">' + lines.join('')
    + '</div>' : '');
  return linked
    ? '<a class="tr prow" data-project="' + esc(name) + '" href="'
      + esc(project.report) + '">' + inner + '</a>'
    : '<div class="tr prow plain" data-project="' + esc(name) + '">' + inner
      + '</div>';
}

/* The `Projects` section, where the data carries `projects`, and nothing
   where it does not. */
function projectsSection() {
  var list = DATA.projects || [];
  if (!list.length) { return ''; }
  var labels = projectColumns();
  return specTable(PROJECTS, [{label: labels[0], width: '2.4fr', floor: 200},
    {label: labels[1], width: '1fr'},
    {label: labels[2], width: '1.6fr'},
    {label: labels[3], width: '1fr'}],
    list.map(projectRow).join(''));
}

/* One inherited anchor: the anchors' cells and row look, read-only. It
   opens nothing, and its rules are counted in no box, band or fact. */
function inheritedRow(feature, columns) {
  var cells = ['<span class="name"><span class="n"'
    + hover([feature.spec_path || feature.name]) + '>' + esc(feature.name)
    + '</span></span>', rulesCell(feature)];
  if (showsProofs()) { cells.push(proofsCell(feature)); }
  cells.push(testsCell(feature));
  if (audited()) { cells.push(strongCell(feature)); }
  return '<div class="tr ro" data-inherited="' + esc(feature.name) + '">'
    + cells.map(function (cell, index) {
      return '<div' + (index ? ' data-label="' + esc(columns[index].label)
        + '"' : '') + '>' + cell + '</div>';
    }).join('') + '</div>';
}

/* The anchors this project inherits, one section per project they come
   from: a row for each anchor with a rule that does not pass, and the rest
   folded into one line, `Anchors from <parent>: <n>, all pass`. */
function inheritedSections(columns) {
  var list = DATA.inherited || [];
  if (!list.length) { return ''; }
  var order = [];
  var byName = {};
  list.forEach(function (feature) {
    var from = feature.from || {};
    var name = from.name || from.path || parentName(DATA.parent || {});
    if (!byName[name]) { byName[name] = []; order.push(name); }
    byName[name].push(feature);
  });
  return order.map(function (name) {
    var label = ANCHORS_FROM + name;
    var shown = byName[name].filter(function (feature) {
      return !(feature.rules || []).every(function (rule) {
        return passes(cellWord(rule, 'passed'));
      });
    });
    var folded = byName[name].length - shown.length;
    var fold = folded ? '<p class="fold">' + esc(label + ': ' + folded
      + ALL_PASS) + '</p>' : '';
    if (!shown.length) {
      return '<section data-table="inherited"><p class="eyebrow">'
        + esc(label) + '</p>' + fold + '</section>';
    }
    return specTable(esc(label), columns, shown.map(function (feature) {
      return inheritedRow(feature, columns);
    }).join('')).replace('</section>', fold + '</section>');
  }).join('');
}

/* The board opens on the step boxes, then the notices, then the two tables
   beneath them: the anchors, where the project has one, and then the specs,
   grouped by category. The boxes stand above the notices, so the counts and
   the `Failing` box are on the first screen at every width however many
   notices the data carries. The anchors' section says what they are, so they carry no band
   and no mark of their own.

   The order is the data's, but a spec with a failing rule comes before one
   with none, among the anchors and within each category, and a category
   holding such a spec before one holding none: the failing spec's row is
   the first of its table. The two tables follow the same line: where a
   spec has a failing rule and no anchor has one, the spec table stands
   above the anchors, so that row is on the first screen. The status table lists the spec with the most
   rules left to do first, of every kind of work, and has no categories. */
function renderBoard() {
  var columns = boardColumns();
  var shown = DATA.features || [];
  var anchors = firstThose(shown.filter(function (f) { return f.is_anchor; }),
                           hasFailing);
  var order = [];
  var groups = {};
  shown.forEach(function (feature) {
    if (feature.is_anchor) { return; }
    var name = feature.category || 'specs';
    if (!groups[name]) { groups[name] = []; order.push(name); }
    groups[name].push(feature);
  });
  order.forEach(function (name) {
    groups[name] = firstThose(groups[name], hasFailing);
  });
  order = firstThose(order, function (name) {
    return groups[name].some(hasFailing);
  });
  var anchorTable = (anchors.length ? specTable('Anchors', columns,
    anchors.map(function (feature) { return featureRow(feature, columns); })
      .join('')) : '') + inheritedSections(columns);
  var specsTable = order.length ? specTable('Specs', columns, order.map(
    function (name) { return groupBand(name, groups[name], columns); }
  ).join('')) : '';
  var specsFirst = !anchors.some(hasFailing) && order.some(function (name) {
    return groups[name].some(hasFailing);
  });
  return '<section>' + statStrip() + '</section>' + notices()
    + projectsSection() + (specsFirst ? specsTable + anchorTable : anchorTable + specsTable);
}
