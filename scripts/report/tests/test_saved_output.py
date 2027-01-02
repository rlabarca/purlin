"""What the dashboard's page reads, held to a saved copy.

Each case opens the page on a sample of `tests/fixtures/` with a browser
whose clock stands at the moment the samples were written, and compares all it
reads with `tests/fixtures/saved-output/<case>.txt`. In a copy a hover stands
in `{}`, a label with a border in `[]` and the name a notice opens on, set in
the machine typeface, in backticks; a word drawn in a state's tone is followed
by the tone, as in `7 (warn)`.

A test here is a plain test, tied to no rule: `bash dev/run_tests.sh` and the
workflow `tests.yml` run it, and `purlin:test` does not. After a deliberate
change of the words, write the copies again and read the difference before
you commit it:

    PURLIN_SAVE_OUTPUT=1 python3 -m pytest tests/test_saved_output.py
"""

import os

import pytest

from test_purlin_report import (FIXTURES, browser,  # noqa: F401
                                feature_names, give_lines, login_reworded,
                                notice_module, not_written_line, open_board,
                                payload_named, read, reworded_proof_line,
                                status_sentences, without_proof_lines)

SAVED = os.path.join(FIXTURES, 'saved-output')
WRITTEN_AT = '2026-10-01T10:42:13Z'

# The screen as lines of text: one for each row, notice, box and paragraph.
SCREEN = r"""() => {
  const ROW = '.stamp,.brand,.partof,.btn,.fact,.tile,.notice,.th,.tr,.group,'
    + '.rule,.desc,.eyebrow,.fold,.empty,h1,h2,dt,dd p,dd,p';
  const CELLS = '.fact,.tile,.th,.tr,.group,.rule';
  const tone = el => ((el.getAttribute('style') || '')
    .match(/color:var\(--state-(\w+)\)/) || [])[1];
  const after = el => {
    const hover = el.getAttribute('title');
    return (tone(el) ? ' (' + tone(el) + ')' : '')
      + (hover ? ' {' + hover.split('\n').join(' / ') + '}' : '');
  };
  const shown = el => { const how = getComputedStyle(el).display;
    return how === 'contents' || (how !== 'none'
      && el.getClientRects().length); };
  const inline = el => {
    if (!shown(el)) { return ''; }
    const style = getComputedStyle(el);
    const drawn = getComputedStyle(el, '::before').content;
    let text = /^"/.test(drawn) ? drawn.slice(1, -1) + ' ' : '';
    const parts = Array.from(el.childNodes).map(node =>
      node.nodeType === 3 ? (style.textTransform === 'uppercase'
        ? node.textContent.toUpperCase() : node.textContent)
      : node.nodeType === 1 ? inline(node) : '');
    text += parts.join(el.matches(CELLS) ? ' | '
      : el.matches('.gl,.rp,.name,.trio') ? ' ' : '');
    if (el.matches('.dot')) { text = '(dot)'; }
    if (el.matches('img')) { text = el.getAttribute('alt') + ' '; }
    if (style.fontFamily.startsWith('"Courier New"')
        && el.matches('.notice-name')) { text = '`' + text + '`'; }
    if (parseFloat(style.borderTopWidth) >= 1
        && el.matches('.notice-kind,.tag,.pill,.os')) { text = '[' + text + ']'; }
    return text + after(el) + (el.matches('.dot,.fact') ? ' ' : '');
  };
  const lines = [];
  const walk = el => {
    if (!shown(el)) { return; }
    if (el.matches('pre')) {
      el.textContent.split('\n').forEach(text => lines.push('    ' + text));
    } else if (el.matches(ROW) && !el.querySelector('p, pre')) {
      lines.push(inline(el).replace(/\s+/g, ' ').trim());
    } else {
      Array.from(el.children).forEach(walk);
    }
  };
  walk(document.querySelector('#app'));
  return lines.filter(Boolean).join('\n');
}"""


def board(page):
    """The board with every spec open."""
    for name in feature_names(page):
        row = '[data-act="feature"][data-feature="%s"]' % name
        page.click(row)
    return page.evaluate(SCREEN)


def every_screen(page):
    """The board with every spec open, then each rule's screen."""
    screens = [board(page)]
    rules = page.eval_on_selector_all(
        '.rule', 'els => els.map(e => [e.dataset.feature, e.dataset.rule])')
    for feature, rule in rules:
        page.click('.rule[data-feature="%s"][data-rule="%s"]' % (feature, rule))
        page.wait_for_selector('h1', timeout=10000)
        screens.append('=== %s %s ===\n%s' % (
            feature, rule, page.evaluate('() => { const top = '
            'document.querySelector(".topbar"); const was = top.style.display;'
            ' top.style.display = "none"; const read = (%s)();'
            ' top.style.display = was; return read; }' % SCREEN)))
        page.click('[data-act="close"]')
        page.wait_for_selector('.rule', timeout=10000)
    return '\n\n'.join(screens)


def same(case, text):
    """Hold `text` to the saved copy `case`."""
    path = os.path.join(SAVED, case + '.txt')
    text = text.rstrip('\n') + '\n'
    if os.environ.get('PURLIN_SAVE_OUTPUT'):
        os.makedirs(SAVED, exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(text)
    assert text == read(path), case


def audited():
    """An audit, two anchors, two systems and a hand check."""
    return payload_named('regulated')


def no_audit():
    """A project no audit has read, which no page names the audit to."""
    return payload_named('solo')


def no_proof_line():
    """The same project with no proof line, which is shown no such word."""
    return without_proof_lines(payload_named('solo'))


def graded():
    """AI proofs, graded and not, and a model that gave no answer."""
    return payload_named('prompts')


@pytest.mark.parametrize('sample', [audited, no_audit, no_proof_line, graded],
                         ids=lambda sample: sample.__name__)
def test_every_screen_of_a_sample(browser, tmp_path, sample):  # noqa: F811
    page = open_board(browser, tmp_path, sample(), clock_at=WRITTEN_AT)
    text = every_screen(page)
    page.close()
    same(sample.__name__.replace('_', '-'), text)


def test_a_phones_board_names_each_value_of_a_row(browser, tmp_path):  # noqa: F811
    page = open_board(browser, tmp_path, no_audit(), clock_at=WRITTEN_AT,
                      viewport={'width': 390, 'height': 900})
    text = board(page)
    page.close()
    same('phone', text)


def test_a_spec_no_run_covered_and_a_proof_with_no_test(browser, tmp_path):  # noqa: F811
    payload = payload_named('team')
    for rule in payload['features'][0]['rules']:
        rule['cells']['passed']['platforms'] = {}
    page = open_board(browser, tmp_path, payload, clock_at=WRITTEN_AT)
    text = board(page)
    page.close()
    same('no-run', text)


NOTICES = "() => (%s)().split('\\n').filter(l => l.startsWith('(dot)')" \
          ").join('\\n')" % SCREEN


def one_line_of_each_kind(name):
    """The line the status writes about `name` for each kind of warning about
    one spec, in the order `notices.KINDS` lists the kinds."""
    specs, _status, _wording, evidence = status_sentences()
    mistake = specs._mistake
    return [
        reworded_proof_line(name),
        mistake('to_repair', name, specs.WRITTEN_TWICE,
                about='%s RULE-2' % name, rule='RULE-2'),
        mistake('unnumbered', name, specs.UNNUMBERED_ONE),
        mistake('same_name', name, specs.SAME_NAME % ('specs/a/%s.md' % name),
                specs.SAME_NAME_DO % ('specs/b/%s.md' % name, 'specs/b')),
        mistake('name_refused', name, specs.NAME_REFUSED,
                specs.NAME_REFUSED_DO % ('specs/a/%s.md' % name,
                                         'specs/a/renamed.md')),
        mistake('proof_unread', name, specs.PROOF_LINE_UNREAD % (
            specs.TAG_AT_END, '- PROOF-1 @slow (RULE-1): text')),
        mistake('heading', name, specs.HEADING_NAMES_OTHER % 'other'),
        specs._proof_mistake('tags_conflict', {}, name, 'PROOF-3',
                             specs.READ_AS_MANUAL % '@slow'),
        mistake('line_unread', name, specs.UNREAD_FIELD % '> Requires:'),
        evidence._ignored(evidence.evidence_path('local', name), name,
                          evidence.NOT_JSON,
                          evidence.rewrite_fix('local', name)),
    ]


def one_line_of_information_of_each_kind(name, number):
    """`name`'s line for each kind of information about one spec but the one
    that names the specs with no scope, which is one line for them all."""
    status = status_sentences()[1]
    return [not_written_line(name, 'src/a.py'),
            notice_module().line(
                'nothing_to_check', '%s RULE-%d' % (name, number),
                status.NOTHING_LINE % 'this project has no screens',
                feature=name, rule='RULE-%d' % number)]


def test_each_kind_of_notice_alone_and_grouped(browser, tmp_path):  # noqa: F811
    names = ['export', 'invoice', 'login']
    status = status_sentences()[1]
    read_as = []
    for title, chosen in (('One of each kind', names[2:]),
                          ('Three of each kind', names)):
        payload = payload_named('regulated')
        warnings = [line for kind in zip(*map(one_line_of_each_kind, chosen))
                    for line in kind]
        information = [
            line for kind in zip(*(one_line_of_information_of_each_kind(name, n)
                                   for n, name in enumerate(chosen, 1)))
            for line in kind] + [status.incomplete_line(chosen)]
        give_lines(payload, warnings, information)
        page = open_board(browser, tmp_path / chosen[0], payload,
                          clock_at=WRITTEN_AT)
        read_as.append('%s\n\n%s' % (title, page.evaluate(NOTICES)))
        page.close()
    payload = payload_named('regulated')
    login_reworded(payload)
    page = open_board(browser, tmp_path / 'reworded', payload,
                      clock_at=WRITTEN_AT)
    read_as.append('A reworded proof\n\n%s' % page.evaluate(NOTICES))
    page.close()
    same('notices', '\n\n'.join(read_as))


# Where the top bar's theme button and its two boxes stand, against the
# mark: the button's distance from the bar's right edge, whether its middle is
# on the mark's line, and how many boxes stand below the mark's line.
TOP_BAR = """() => {
  const bar = document.querySelector('.topbar').getBoundingClientRect();
  const mark = document.querySelector('.brand').getBoundingClientRect();
  const btn = document.querySelector('.topbar [data-act="theme"]')
    .getBoundingClientRect();
  const boxes = Array.from(document.querySelectorAll('.topbar .fact')).map(
    f => f.getBoundingClientRect());
  const middle = btn.top + btn.height / 2;
  return {
    gap: Math.round(bar.right - btn.right),
    onMarkLine: middle > mark.top && middle < mark.bottom,
    clear: boxes.every(b => b.right <= btn.left || b.top >= btn.bottom),
    boxes: boxes.length,
    below: boxes.filter(b => b.top >= mark.bottom).length,
  };
}"""


def test_where_the_theme_button_and_the_boxes_stand(browser, tmp_path):  # noqa: F811
    lines = []
    for width in (1500, 1024, 390):
        page = open_board(browser, tmp_path / str(width),
                          payload_named('regulated'),
                          viewport={'width': width, 'height': 900})
        bar = page.evaluate(TOP_BAR)
        page.close()
        lines.append('%d wide: the button is on the mark\'s line: %s, %d '
                     'pixels from the right, touching no box: %s; %d of %d '
                     'boxes below the mark'
                     % (width, bar['onMarkLine'], bar['gap'], bar['clear'],
                        bar['below'], bar['boxes']))
    same('top-bar', '\n'.join(lines))
