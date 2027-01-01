"""The links on the pages under `docs/`, read as the git host reads them.

A plain test, tied to no rule: `bash dev/run_tests.sh` and the workflow
`tests.yml` run it.
"""

import glob
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DOCS = os.path.join(ROOT, 'docs')


def read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


def pages():
    """Every Markdown page under `docs/`, as its path from the repository's
    root, in name order."""
    return sorted('docs/' + os.path.basename(path)
                  for path in glob.glob(os.path.join(DOCS, '*.md')))


# --- The links --------------------------------------------------------------

LINK = re.compile(r'\[([^\]]*)\]\(([^)\s]+)\)')
HTML_LINK = re.compile(r'<a\b[^>]*?\bhref\s*=\s*["\']?([^"\'\s>]+)', re.I)


def targets(text):
    """Every link target of a Markdown text, in the order they stand, one
    written as an HTML `<a href>` included."""
    found = [(match.start(), match.group(2)) for match in LINK.finditer(text)]
    found += [(match.start(), match.group(1))
              for match in HTML_LINK.finditer(text)]
    return [target for _, target in sorted(found)]


def anchor_of(heading):
    """A heading's anchor as the git host spells it: lower case, every
    character but a letter, a digit, a space, `-` and `_` dropped, and each
    space a `-`."""
    kept = re.sub(r'[^\w\- ]', '', heading.strip().lower())
    return kept.replace(' ', '-')


def anchors_in(text):
    """Every anchor a Markdown file's headings give, a repeat numbered as the
    git host numbers it, `-1`, `-2`. Headings inside a fenced block are not
    headings."""
    seen, found, fenced = {}, set(), False
    for line in text.splitlines():
        if line.lstrip().startswith('```'):
            fenced = not fenced
            continue
        match = re.match(r'#{1,6} (.+)$', line)
        if fenced or not match:
            continue
        slug = anchor_of(match.group(1))
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        found.add(slug if count == 0 else '%s-%d' % (slug, count))
    return found


def broken_links(page, text):
    """`<page>: <target>` for each relative link of `text` that names no file
    in the repository, or whose `#` part is no heading of that file."""
    broken = []
    folder = os.path.dirname(os.path.join(ROOT, page))
    for target in targets(text):
        if re.match(r'[a-z]+:', target):
            continue
        path, _, part = target.partition('#')
        full = (os.path.normpath(os.path.join(folder, *path.split('/')))
                if path else os.path.join(ROOT, page))
        if not os.path.isfile(full):
            broken.append('%s: %s' % (page, target))
        elif part and part not in anchors_in(read(full)):
            broken.append('%s: %s' % (page, target))
    return broken


def test_every_relative_link_on_the_docs_pages_names_a_file_and_a_heading():
    found = pages()
    assert 'docs/index.md' in found and len(found) >= 9, found
    followed = [target for page in found
                for target in targets(read(os.path.join(ROOT, page)))
                if not re.match(r'[a-z]+:', target)]
    assert len(followed) >= 40, followed
    assert [line for page in found
            for line in broken_links(page, read(os.path.join(ROOT, page)))
            ] == []
    # A file the repository holds is named letter for letter: each folder
    # and the file of a link are an entry of their folder's own listing, so
    # `Audit.md` does not name `audit.md` where the disk ignores case.
    miscased = []
    for page in found:
        for target in targets(read(os.path.join(ROOT, page))):
            path = target.partition('#')[0]
            if re.match(r'[a-z]+:', target) or not path:
                continue
            at = os.path.dirname(os.path.join(ROOT, page))
            for name in path.rstrip('/').split('/'):
                if name == '..':
                    at = os.path.dirname(at)
                elif name != '.':
                    if name not in os.listdir(at):
                        miscased.append('%s: %s' % (page, target))
                        break
                    at = os.path.join(at, name)
    assert miscased == []
    # Each link is followed from the page's own folder: one to a file the
    # repository does not hold, and one to a heading its file does not have,
    # are found, and one that climbs out of `docs/` to a real file is not.
    text = ('[a](how-purlin-works.md#no-such-heading) [b](no-such-page.md) '
            '[c](../README.md#install) '
            '[d](how-purlin-works.md#purlin-keeps-two-facts)')
    assert broken_links('docs/index.md', text) == [
        'docs/index.md: how-purlin-works.md#no-such-heading',
        'docs/index.md: no-such-page.md']
    # A link written in HTML is followed like any other.
    written = ('<a href="how-purlin-work.md">how-purlin-works.md</a> '
               '<a href="how-purlin-works.md">the model</a>')
    assert broken_links('docs/index.md', written) == [
        'docs/index.md: how-purlin-work.md']
