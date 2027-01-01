"""`.claude/rules/purlin.md`: the words that tell an agent a project has rules.

Claude Code loads every file in `.claude/rules/` by itself, again after
compaction and for a helper agent. The text has one home, the plugin's
`templates/agent-rules.md`; setup and `purlin:init --update` copy it and the
status compares the copy with it.

The file sits in the folder of the project with no project above it and
serves each project below: Claude Code loads the rules of the folder a
session starts in and of each folder above, and those of a folder below once
the session works there. So where one folder of a bigger repository uses
Purlin, the words reach the sessions working in that folder and no other. A
child neither writes the file nor says anything of it.

What stands at that path and is not a text Purlin shipped (`SHIPPED`), a
person's own file or one of Purlin's edited since, is moved to `KEPT` beside it
before anything is written there, and Claude Code goes on loading it.
"""

import hashlib
import os
import subprocess

from purlin import notices, projects

FILE = projects.WRITTEN
KEPT = 'purlin-kept%s.md'
# The sha256 of every text a release shipped, `\n` line endings, today's
# last. A changed template adds one here and takes none out: a file holding
# any of them holds nothing of the project's own.
SHIPPED = (
    'cdc9329e86b5a870019d76e84f398f9810d76b12c58f5335d92f873d1895b694',
    'def07d0681fb354ba05f9646509d2fc0c23c99ce2491e0ef5904a13c6ea3c4fa',
    'b090c0c1041ff7ad2c315ece7a581a2a00fbddff070aa4d124a4c638855e40b0',
    '4447e9b2c12207d83f5fda26a93bf569744820ce2983653a8ac1e36a63cfcece',)
TEMPLATE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))), 'templates', 'agent-rules.md')

CURRENT, MISSING, DIFFERENT, NOT_OURS = (
    'current', 'missing', 'different', 'not ours')

IS_MISSING = 'It is missing, so an agent here is not told of the rules.'
IS_DIFFERENT = 'Its text is not the one this plugin ships.'
# What setup and the update print where they wrote the file, unasked.
WROTE = ('Wrote %s, which tells an agent working here that the project has '
         'rules. Claude Code loads it by itself.')
MOVED = 'Moved what was in %s to %s: it was not Purlin\'s text.'


def _read(path):
    """The text, each line ending read as `\\n`, or None with no file."""
    try:
        with open(path, encoding='utf-8', errors='replace') as handle:
            return handle.read()
    except (IOError, OSError):
        return None


def text():
    return _read(TEMPLATE) or ''


def _path(project_root):
    return os.path.join(project_root, *FILE.split('/'))


def state(project_root):
    if projects.parent(project_root) is not None:
        return NOT_OURS
    held = _read(_path(project_root))
    if held is None:
        return MISSING
    return CURRENT if held == text() else DIFFERENT


def foreign(project_root):
    """True where what stands at the file's place is anything but a text
    Purlin shipped: a person's own, an edited one, a link or a folder."""
    path = _path(project_root)
    held = _read(path)
    return os.path.lexists(path) and (
        held is None or os.path.islink(path) or hashlib.sha256(
            held.encode('utf-8')).hexdigest() not in SHIPPED)


def set_aside(project_root):
    """Move what `foreign` finds to a free name beside it: the new path from
    the project folder, or None where nothing was moved."""
    if not foreign(project_root):
        return None
    path = _path(project_root)
    folder, number = os.path.dirname(path), 1
    while True:
        name = KEPT % ('-%d' % number if number > 1 else '')
        if not os.path.lexists(os.path.join(folder, name)):
            break
        number += 1
    os.rename(path, os.path.join(folder, name))
    return FILE[:-len(os.path.basename(FILE))] + name


def write(project_root):
    """Write the file, what stood there set aside first (`set_aside`):
    `(the lines to print, the paths to commit)`, each path from the project
    folder. What was set aside is to commit where git tracked it."""
    tracked = subprocess.run(
        ['git', 'ls-files', '-z', '--', FILE], cwd=project_root,
        capture_output=True, encoding='utf-8', errors='replace').stdout
    kept = set_aside(project_root)
    path = _path(project_root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text())
    if not kept:
        return [WROTE % FILE], [FILE]
    return ([MOVED % (FILE, kept), WROTE % FILE],
            [FILE] + [kept + held[len(FILE):]
                      for held in tracked.split('\0') if held])


def notice(project_root):
    """The status's line where the file is missing or is not the text this
    plugin ships, else None."""
    wrong = {MISSING: IS_MISSING, DIFFERENT: IS_DIFFERENT}.get(
        state(project_root))
    return wrong and notices.line('to_restore', FILE, wrong,
                                  notices.run('purlin:init --update'))
