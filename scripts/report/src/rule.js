/* The Rule screen: one rule and its cells, what the audit found, the proofs
   that stand for it with the tests that carry them, and the tests marked
   with the rule's own id. Its heading names the spec that owns the rule,
   then the rule's id. */

/* The open rule, by the spec that owns it and its id: opening
   `ai_audit RULE-1` and `security_no_dangerous_patterns RULE-1` opens two
   rules, wherever either was clicked. */
function ruleInView() {
  var feature = featureNamed(VIEW.feature);
  var found = ruleNamed(VIEW.feature, VIEW.rule);
  return feature && found ? {feature: feature, rule: found} : null;
}

/* One small box per operating system a counting run covered, in the tone of
   what that run found there, labelled with the system's short word. The
   board draws no such box; this is where the page says which system passed,
   and the hover names the system and says where the run came from and how
   old it is. */
function platformBoxes(cell) {
  var platforms = (cell && cell.platforms) || {};
  return Object.keys(platforms).sort().map(function (os) {
    var entry = platforms[os];
    return '<span class="os ' + (entry.word === 'passed' ? 'pass'
        : entry.word === 'failed' ? 'fail' : 'none') + '"'
      + hover([[systemWords(os).word, platformWord(cell, entry),
        entry.source || 'local',
        ageText(entry.at).text].join(DOT)])
      + '>' + esc(systemWords(os).short) + '</span>';
  }).join(' ');
}

/* One row per cell the page draws, the strong cell only where a rule of
   the project has an audit entry: the word it reads, the passed cell's platforms, which
   the word alone leaves out, then the reasons, each already a sentence
   fragment the payload wrote. */
function cellRow(rule, name) {
  var cell = cellOf(rule, name);
  if (!cell || (name === 'strong' && !audited())) { return ''; }
  var reasons = (cell.reasons || []).filter(function (text) {
    return showsProofs() || text !== 'no proof written';
  }).join('; ');
  var beside = name === 'passed' ? platformBoxes(cell) : '';
  return '<dt>' + esc(CELL_LABELS[name]) + '</dt><dd>' + pill(cell.word)
    + (beside ? ' ' + beside : '')
    + (reasons ? ' <span class="sec">' + esc(reasons) + '</span>' : '')
    + '</dd>';
}

/* The audit's answer, as the terminal words it: the entry's `verdict`. */
var VERDICT_LINES = {'strong': 'Strong.', 'weak': 'Weak.',
  'spot-checked': 'Spot-checked.'};
var STRONG_NOTHING = 'Strong. It found nothing.';
var NO_AUDIT = 'No audit has read this rule yet.';
var OUT_OF_DATE = 'Out of date: ';
var SPOT_TESTS_NOTHING = 'The spot tests found nothing.';

/* What the audit found, and nothing about what to do with it, drawn once
   a rule of the project has an audit entry. Where the entry is out of date
   the panel opens on `Out of date:` and the strong cell's reasons, what
   changed since and what the audit found then, and still reads the entry
   beneath. Then its answer; each finding on its own line as the audit wrote
   it; each proof no bug was caught for, with its reason, which for a
   spot-checked rule follow `The spot tests found nothing.` on one line;
   each sentence of the model's explanation; each planted bug the rule's
   tests missed; then the model that read the rule and when. The audit
   writes sentences, so there is no list of check names to render here. */
function auditPanel(rule) {
  var cell = cellOf(rule, 'strong');
  if (!cell || !audited()) { return ''; }
  var audit = rule.audit;
  var lines = [];
  var findings = (audit && audit.findings) || [];
  var noBug = (audit && audit.no_bug) || [];
  if (!audit) {
    lines.push(line(NO_AUDIT));
  } else {
    if ((audit.out_of_date || []).length) {
      lines.push(line(OUT_OF_DATE + (cell.reasons || []).join('; ')));
    }
    lines.push(line(audit.verdict === 'strong' && !findings.length
      ? STRONG_NOTHING : VERDICT_LINES[audit.verdict] || ''));
  }
  findings.forEach(function (text) { lines.push(line(text)); });
  if (audit && audit.verdict === 'spot-checked') {
    lines.push(line([SPOT_TESTS_NOTHING].concat(noBug).join(' ')));
  } else {
    noBug.forEach(function (text) { lines.push(line(text)); });
  }
  ((audit && audit.explanation) || []).forEach(function (text) {
    lines.push(line(text));
  });
  if (audit) {
    lines.push(missedBugs(audit.bugs));
    lines.push('<p class="sec">Read by <span class="mono">'
      + esc(audit.model || 'unknown') + '</span> on '
      + unbroken(moment(audit.at)) + '</p>');
    if (audit.path) {
      lines.push('<p class="sec mono">' + pathText(audit.path) + '</p>');
    }
  }
  return '<div class="panel"><h2>Audit</h2>' + lines.join('') + '</div>';
}

/* Each planted bug the rule's tests missed, by proof: the audit changed one
   line of the code in a copy of the project, and the proof's own tests still
   passed. One sentence names the proof, the file and the line; beneath it
   the line as it was and as the bug left it. A bug the tests caught, and one
   that could not be planted, draw nothing. `bugs` is the audit entry's
   own map, `{proof: {file, line, before, after, result}}`. */
function missedBugs(bugs) {
  return Object.keys(bugs || {}).sort(function (one, two) {
    return parseInt(one.split('-')[1], 10) - parseInt(two.split('-')[1], 10);
  }).filter(function (proof) {
    return bugs[proof] && bugs[proof].result === 'survived';
  }).map(function (proof) {
    var bug = bugs[proof];
    return '<div class="bug"><p class="sec">' + esc(proof)
      + ': its tests missed a bug planted at ' + unbroken(bug.file + ':'
        + bug.line) + '.</p><dl class="kv"><dt>Before</dt><dd><pre class="code">'
      + esc(codeLines(bug.before)) + '</pre></dd><dt>After</dt><dd>'
      + '<pre class="code">' + esc(codeLines(bug.after))
      + '</pre></dd></dl></div>';
  }).join('');
}

/* The lines of a change as the audit recorded them, without the line ends
   that close the last one and without the indent every line shares. A line
   too long for its box scrolls inside it and never breaks. */
function codeLines(text) {
  var lines = String(text == null ? '' : text).replace(/[\r\n]+$/, '')
    .split(/\r?\n/);
  var indent = Math.min.apply(null, lines.filter(function (one) {
    return one.trim();
  }).map(function (one) { return one.length - one.replace(/^\s+/, '').length; })
    .concat([Infinity]));
  return lines.map(function (one) {
    return isFinite(indent) ? one.slice(indent) : one;
  }).join('\n');
}

function line(text) { return '<p class="sec">' + esc(text) + '</p>'; }

/* A value set on one line, so a date or an address never breaks inside
   itself; the sentence around it still wraps. */
function unbroken(text) {
  return '<span class="nowrap">' + esc(text) + '</span>';
}

/* A command the page cannot run, named as the line to type:
   `Type <command> in Claude Code.`, the command in the monospace face, after
   whatever the line says first. The sentence is one span, so a line that
   lays its parts out side by side, as a test's line does, keeps it whole. */
function typeLine(command, before) {
  return '<p class="sec"><span>' + esc(before) + 'Type <span class="cmd">'
    + esc(command) + '</span> in Claude Code.</span></p>';
}

/* What a proof or a rule with no test says, and the command that writes
   one for the spec that owns the rule. */
function noTestLine(owner) {
  return typeLine('purlin:build ' + owner, 'No test yet. ');
}

/* The word a test reads: the evidence writes `pass`, `fail`, `missing` or
   `not run`, and the page shows the cell word the run gave the rule for
   each, so a test and its rule never disagree. */
var TEST_WORDS = {pass: 'passed', fail: 'failed', missing: 'not run',
  'not run': 'not run'};

/* A proof's own word. The payload writes `hand check` for a `@manual`
   proof, which a person checks at the sign-off, and the page reads it as
   the strong cell does: `checked at sign-off`. */
var HAND_CHECK = 'hand check';
var CHECKED_AT_SIGNOFF = 'checked at sign-off';

function proofWord(proof) {
  var word = proof.result || 'not run';
  return word === HAND_CHECK ? CHECKED_AT_SIGNOFF : word;
}

/* What a `@manual` proof no test carries says under its tests:
   `checked at sign-off`, and beneath it each note of the newest sign-off
   that holds one, `noted at the sign-off of <version> by <signer>, <since>:
   <note>`, which the payload writes as the reasons of the rule's strong cell
   while that cell reads `checked at sign-off`. Where the rule or the proof
   was reworded since that note, the payload writes one reason saying so
   before it, so the line stands above the note. */
function handCheckLines(rule) {
  var cell = cellOf(rule, 'strong') || {};
  var notes = cell.word === CHECKED_AT_SIGNOFF ? cell.reasons || [] : [];
  return [CHECKED_AT_SIGNOFF].concat(notes).map(function (text) {
    return '<p class="sec"><span>' + esc(text) + '</span></p>';
  }).join('');
}

/* Tests, one line each: a dot in the colour of the word its run gave it,
   the word in the dot's hover, then `file :: name`. A narrow line may break
   after a `::`, between a test's class and its name, rather than inside
   either. Under a test that failed, one panel holds the text its tool
   reported, `failure` in the payload, as the evidence keeps it; a failing
   test with no such text, and a test that did not fail, have none. */
function testLines(tests) {
  return (tests || []).map(function (t) {
    var word = TEST_WORDS[t.result] || 'not run';
    return '<p><span class="dot" role="img" title="' + esc(word)
      + '" aria-label="' + esc(word) + '" style="color:var(--state-'
      + tone(word) + ')"></span><span class="mono">' + esc(t.file) + ' :: '
      + esc(t.name).split('::').join('::<wbr>') + '</span></p>'
      + (t.result === 'fail' && t.failure
        ? '<pre class="code failure">' + esc(t.failure) + '</pre>' : '');
  }).join('');
}

/* Where a run carried results forward, the row `Carried from`: for each
   operating system whose results were taken by an earlier run and recorded
   again by a later one, the system's short word and the first seven
   characters of the commit they were taken at, the pair on one line.
   `carried` is the payload's `{os: commit}`; with none the row is not
   drawn. */
function carriedRow(carried) {
  var systems = Object.keys(carried || {}).sort();
  if (!systems.length) { return ''; }
  return '<dt>Carried from</dt><dd>' + systems.map(function (os) {
    return '<span class="carried nowrap"><span class="os none">'
      + esc(systemWords(os).short) + '</span> <span class="mono">'
      + esc(String(carried[os]).slice(0, 7)) + '</span></span>';
  }).join(' ') + '</dd>';
}

/* The runs of one model the page opens: the one that failed, the one that
   is not run, and every run a grader read. Each is one line: which run it
   was of how many, its word, and the reason there is to read, the grader's
   own for a graded run and why the model gave no answer for a `not run`
   one. A run that passed and no grader read draws nothing. */
function runLines(model, of, graded) {
  return (model.runs || []).map(function (run, index) {
    if (run.result === 'pass' && !run.grade) { return ''; }
    var word = run.result === 'pass' && graded ? WORDS.graded
      : TEST_WORDS[run.result] || WORDS.not_run;
    var reason = (run.grade || {}).reason || run.why || '';
    return '<p class="run"><span class="mono nowrap">' + (index + 1) + ' '
      + WORDS.of + ' ' + of + '</span> <span class="mono nowrap" '
      + 'style="color:var(--state-' + tone(word) + ')">' + esc(word)
      + '</span>' + (reason ? ' <span class="sec">' + esc(reason) + '</span>'
        : '') + '</p>';
  }).join('');
}

/* An AI proof's models, one line each as the terminal prints it under
   `purlin:status <name>`: the model's word, how many of its runs passed of
   how many, and the model, `graded 3 of 3 on claude-opus-5-5`, the count
   out of the runs asked now where they are more than the runs held
   (`states.runs_of`), and with its pass bar after the count where it has
   one, `passed 19 of 24, bar 18, on <model>`. Under it, the runs `runLines` opens. Before the
   models, for a graded proof, the model that grades. A proof with no
   `@ai(...)` tag draws neither row. */
function modelRows(proof) {
  var models = proof.models || [];
  if (!models.length) { return ''; }
  return (proof.graded ? '<dt>Grader</dt><dd><span class="mono nowrap">'
      + esc(proof.graded) + '</span></dd>' : '')
    + '<dt>Models</dt><dd class="models">' + models.map(function (model) {
      var of = Math.max(model.of || 0, proof.runs || 0);
      return '<p class="mono"><span class="nowrap" style="color:var(--state-'
        + tone(model.word) + ')">' + esc(model.word) + '</span> '
        + '<span class="nowrap">' + (model.passed || 0) + ' ' + WORDS.of + ' '
        + of + (model.bar ? ', bar ' + model.bar + ',' : '')
        + '</span> <span class="nowrap">on ' + esc(model.model)
        + '</span></p>' + runLines(model, of, !!proof.graded);
    }).join('') + '</dd>';
}

/* One proof: its id and words, its own result, its `@manual`, `@slow` and
   `@env` tags, the last naming the operating system it asks for, and its
   tests with what each found, and under its result where its results were
   carried from, then, for an AI proof, its grader and its models. An AI
   proof is slow by its `@ai(...)` tag and carries no `@slow` of its own,
   so none is drawn for it. A `@manual` proof no test carries is checked at
   the sign-off, and says so.
   `rule.feature` is the spec that owns the rule, whose build writes a
   missing test. */
function proofDetail(proof, rule) {
  var owner = rule.feature;
  var tags = (proof.manual ? ['@manual'] : [])
    .concat(proof.slow && !(proof.ai || []).length ? ['@slow'] : [])
    .concat(proof.env ? ['@env(' + proof.env + ')'] : []);
  var tests = testLines(proof.tests)
    || (proof.manual ? handCheckLines(rule)
    : proofWord(proof) === 'not run'
      ? '<p class="sec">No run has listed its tests yet.</p>'
      : noTestLine(owner));
  return '<dl class="kv">'
    + '<dt>' + esc(proof.id) + '</dt><dd>' + esc(proof.text) + '</dd>'
    + '<dt>Result</dt><dd>' + pill(proofWord(proof)) + '</dd>'
    + carriedRow(proof.carried)
    + modelRows(proof)
    + (tags.length ? '<dt>Tags</dt><dd>' + tag(tags.join(' '), true) + '</dd>'
      : '')
    + '<dt>Tests</dt><dd class="ptests">' + tests + '</dd></dl>';
}

function proofPanel(proof, rule) {
  return '<div class="panel proof">' + proofDetail(proof, rule) + '</div>';
}

/* The tests marked with the rule's own id, one line each with its result.
   Shown wherever a rule lists any, and always where the page shows no
   proofs, so a rule with no proof shows the tests behind it. */
function testsSection(rule) {
  var tests = rule.tests || [];
  if (!tests.length && showsProofs()) { return ''; }
  var lines = testLines(tests) || noTestLine(rule.feature);
  return '<section><p class="eyebrow">Tests</p><div class="panel tests">'
    + lines + '</div></section>';
}

/* The link back closes the rule rather than leaving it open behind the
   board. */
function backLink() {
  return '<button class="btn" data-act="close">Back to the board</button>';
}

function renderRule() {
  var found = ruleInView();
  if (!found) {
    return '<div class="empty">That rule is not in this data. Go back to the '
      + 'board and pick one.</div>';
  }
  var feature = found.feature;
  var rule = found.rule;
  var rows = [cellRow(rule, 'passed'), cellRow(rule, 'strong')];
  rows.push('<dt>Spec</dt><dd><span class="mono">'
    + pathText(feature.spec_path) + '</span></dd>');
  rows.push('<dt>Last run</dt><dd>' + runLine(feature) + '</dd>');
  rows.push(carriedRow(rule.carried));
  return backLink()
    + '<section class="rule-head"><hgroup><p class="eyebrow">'
    + esc(feature.name) + '</p><h1>' + esc(rule.id) + '</h1></hgroup>'
    + '<p class="sec">' + esc(rule.text) + '</p></section>'
    + '<section class="stack"><div class="panel"><dl class="kv">'
    + rows.join('') + '</dl></div>'
    + auditPanel(rule) + '</section>'
    + (showsProofs() ? '<section><p class="eyebrow">Proofs</p>'
      + '<div class="stack">' + ((rule.proofs || []).length
        ? rule.proofs.map(function (proof) {
          return proofPanel(proof, rule);
        }).join('')
        : '<div class="panel sec">No proof written.</div>')
      + '</div></section>' : '')
    + testsSection(rule);
}
