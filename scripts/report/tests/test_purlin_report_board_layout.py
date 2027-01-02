"""The page at every width: no sideways scroll and no value on two lines, in
a browser.

The page and the samples are `tests/test_purlin_report.py`'s, opened the same way.
Each test here is a plain test, tied to no rule: `bash dev/run_tests.sh` and
the workflow `tests.yml` run it.
"""

import os
import sys

DEV = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DEV)

from test_purlin_report import (browser, open_board,  # noqa: E402,F401
                                open_in_theme, payload_named)

# The five widths a person opens the page at, from a wide screen to a phone.
EVERY_WIDTH = (1500, 1280, 1024, 768, 390)

# Every element that holds one count, label, box or rule id, and how many
# lines its own text takes: the distinct tops of the line boxes a range over
# its content gives. A value broken inside itself has two.
BROKEN_VALUES = """() => {
  const sel = ['.trio', '.tr > div[data-label]', '.fact-l', '.fact b', '.stamp',
               '.tag',
               '.pill', '.os', '.rule .rid', 'h1', '.tile-v', '.tile-l',
               '.name .n', '.group .gt', '.group .gs', '.group .gc',
               '.kv dt', '.th > div', '.eyebrow', '.btn',
               '.models .nowrap'];
  const out = [];
  document.querySelectorAll(sel.join(',')).forEach(el => {
    if (!el.textContent.trim() || !el.getClientRects().length) { return; }
    const near = parseFloat(getComputedStyle(el).fontSize) * 0.6;
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const tops = [];
    while (walker.nextNode()) {
      if (!walker.currentNode.textContent.trim()) { continue; }
      const range = document.createRange();
      range.selectNodeContents(walker.currentNode);
      Array.from(range.getClientRects()).forEach(r => {
        if (r.width < 1) { return; }
        if (!tops.some(t => Math.abs(t - r.top) < near)) { tops.push(r.top); }
      });
    }
    if (tops.length > 1) { out.push(el.textContent.trim()); }
  });
  return out;
}"""

# How far the page, or any table on it, scrolls sideways.
SIDEWAYS = """() => Math.max(document.documentElement.scrollWidth
  - document.documentElement.clientWidth, ...Array.from(
    document.querySelectorAll('.tbl')).map(t => t.scrollWidth - t.clientWidth))"""

# How many values the selector above measures on the open screen, so a screen
# that drew nothing cannot pass.
MEASURED = """() => document.querySelectorAll(
  '.fact b, .stamp, .pill, .tile-v, .rule .rid, h1, .kv dt').length"""


def test_both_screens_fit_every_width_in_the_dark_theme(browser, tmp_path):  # noqa: F811
    wrong = []
    for width in EVERY_WIDTH:
        page = open_board(browser, tmp_path / str(width),
                          payload_named('regulated'),
                          viewport={'width': width, 'height': 900})
        assert page.get_attribute('html', 'data-theme') == 'dark'
        page.click('[data-act="feature"][data-feature="login"]')
        assert page.evaluate(MEASURED) > 10, width
        seen = [('board', page.evaluate(SIDEWAYS),
                 page.evaluate(BROKEN_VALUES))]
        page.click('.rule[data-feature="login"][data-rule="RULE-1"] .rt')
        assert page.inner_text('h1') == 'RULE-1', width
        seen.append(('rule', page.evaluate(SIDEWAYS),
                     page.evaluate(BROKEN_VALUES)))
        page.close()
        wrong += [(width, screen, sideways, broken)
                  for screen, sideways, broken in seen if sideways or broken]
    assert wrong == [], wrong


# A plain test: each rule's sentence is one line of its spec's list, two under
# 1024 pixels, ended with an ellipsis where it is longer, and its screen gives
# it whole.
def test_a_long_rule_keeps_its_row_to_a_line_and_its_screen_whole(browser, tmp_path):  # noqa: F811
    payload = payload_named('regulated')
    (login,) = [f for f in payload['features'] if f['name'] == 'login']
    login['rules'][1]['text'] = 'The account stays locked ' * 20 + 'to the end.'
    for width in EVERY_WIDTH:
        page = open_board(browser, tmp_path / str(width), payload,
                          viewport={'width': width, 'height': 900})
        page.click('[data-act="feature"][data-feature="login"]')
        row = '.rule[data-feature="login"][data-rule="RULE-2"]'
        lines, cut = page.evaluate("""(row) => {
          const el = document.querySelector(row + ' .rt');
          const one = document.createRange();
          one.setStart(el.firstChild, 0); one.setEnd(el.firstChild, 1);
          return [Math.round(el.clientHeight
                    / one.getBoundingClientRect().height),
                  getComputedStyle(el).textOverflow];
        }""", row)
        assert (lines, cut) == (1 if width > 1023 else 2, 'ellipsis'), width
        page.click(row)
        assert 'to the end.' in page.inner_text('body'), width
        page.close()


# How many parts of a model's line the selector above measures on the open
# screen: its word, its count and its name, and the same of each run.
MODEL_PARTS = """() => document.querySelectorAll('.models .nowrap').length"""


def test_an_ai_proofs_models_fit_every_width_in_both_themes(browser, tmp_path):  # noqa: F811
    payload = payload_named('prompts')
    (reply,) = [feature for feature in payload['features']
                if feature['name'] == 'support_reply']
    rules = [rule['id'] for rule in reply['rules']]
    assert len(rules) == 6
    wrong = []
    parts = 0
    for theme in ('dark', 'light'):
        for width in EVERY_WIDTH:
            page = open_in_theme(browser, tmp_path / ('%s-%d' % (theme, width)),
                                 payload, theme)
            page.set_viewport_size({'width': width, 'height': 900})
            page.click('[data-act="feature"][data-feature="support_reply"]')
            seen = [('board', page.evaluate(SIDEWAYS),
                     page.evaluate(BROKEN_VALUES))]
            for rule in rules:
                page.click('.rule[data-feature="support_reply"]'
                           '[data-rule="%s"] .rt' % rule)
                assert page.inner_text('h1') == rule, (theme, width)
                parts += page.evaluate(MODEL_PARTS)
                seen.append((rule, page.evaluate(SIDEWAYS),
                             page.evaluate(BROKEN_VALUES)))
                page.click('[data-act="close"]')
                page.wait_for_selector('.rule', timeout=10000)
            page.close()
            wrong += [(theme, width, screen, sideways, broken)
                      for screen, sideways, broken in seen
                      if sideways or broken]
    assert wrong == [], wrong
    # Six rules' model lines and their runs, at five widths in two themes.
    assert parts == 10 * 64, parts
