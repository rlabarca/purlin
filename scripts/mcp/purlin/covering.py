"""`purlin:status --covering`: the rules that already cover some files.

What an agent about to write a rule reads to find one to widen: a line per
rule, `<feature> RULE-<n>: <the rule's sentence>`, and one line counting them.
It reads the specs of the projects concerned and nothing else, no evidence,
no test and no history, and writes nothing.

A word names a spec, in the forms `--spec` takes, or a path from the project
folder. A spec covers a path where an entry of its `> Scope:` names it, a
folder over it or a pattern it matches, or names something under it; the path
need not exist yet. Every anchor of the project holding the path, and of each
project above that one, covers it too.
"""

import os
import re

from purlin import markers, projects, specs

LINE = '%s %s: %s'
COUNT = '%s: %d from %s and %d from %s.'
NONE = 'No rule covers %s.'


def _count(number, word):
    return '%d %s' % (number, word if number == 1 else word + 's')


def _matches(entry, path):
    """True where the `> Scope:` entry `entry` reaches `path`, or something
    under it, both `/` separated from one folder."""
    entry = re.sub(r'^(\./)+', '', entry.strip().lstrip('/')).rstrip('/')
    if entry in ('', '.') or path == '.':
        return True
    if any(char in entry for char in '*?['):
        head = projects.literal_head(entry)
        return re.match(markers._glob_regex(entry), path) is not None \
            or bool(head) and (head + '/').startswith(path + '/')
    return (path + '/').startswith(entry + '/') \
        or entry.startswith(path + '/')


def _from(folder, path):
    """`path` from `folder`, `/` separated, or None where it lies outside."""
    rel = os.path.relpath(path, folder).replace(os.sep, '/')
    return None if rel == '..' or rel.startswith('../') else rel


def _reaches(root, info, path, shared_alone):
    """True where the scope of the spec `info` of `root` covers `path`."""
    top = projects.toplevel(root) or root
    for entry in info.get('scope') or ():
        shared = projects.is_shared(entry)
        if shared_alone and not shared:
            continue
        rel = _from(top if shared else root, path)
        if rel is not None and _matches(entry, rel):
            return True
    return False


def _holder(root, path):
    """The project folder holding `path`, which need not exist, or None."""
    here = path
    while not os.path.isdir(here) and os.path.dirname(here) != here:
        here = os.path.dirname(here)
    return projects.owner(here)


@projects.snapshot
def lines(project_root, words):
    """The lines `--covering` prints for `words`. Raises
    `projects.RouteError` for a spec name two projects below hold."""
    root = os.path.realpath(project_root)
    scanned, found, anchors = {}, set(), set()

    def read(folder):
        if folder not in scanned:
            scanned[folder] = specs.scan_specs(folder)
        return scanned[folder]
    for word in words:
        folder, name = projects.route(root, word) \
            if '/' not in word and not os.path.lexists(
                os.path.join(root, word)) else (root, word)
        folder = os.path.realpath(folder)
        if name in read(folder):
            found.add((folder, name))
            holder = folder
        else:
            path = os.path.realpath(os.path.join(root, word))
            holder = _holder(root, path)
            for folder in {root, holder or root}:
                above = projects.ancestors(folder) if folder != holder else ()
                if folder != holder and holder is not None \
                        and holder not in above:
                    continue
                found.update((folder, name)
                             for name, info in read(folder).items()
                             if _reaches(folder, info, path,
                                         folder != holder))
        for folder in [holder or root] + projects.ancestors(holder or root):
            anchors.update((folder, name)
                           for name, info in read(folder).items()
                           if info.get('is_anchor'))
    upward = {root} | set(projects.ancestors(root))
    said, counts = [], []
    for group in (found - anchors, anchors):
        before = len(said)
        for folder, name in sorted(group, key=lambda one: one[::-1]):
            info = scanned[folder][name]
            shown = name if folder in upward else '%s:%s' % (
                projects.project_label(folder), name)
            said.extend(LINE % (shown, rule, ' '.join(
                info['rules'].get(rule, '').split()))
                for rule in info.get('rule_order') or ())
        counts.append(len(said) - before)
    asked = ', '.join(words)
    if not said:
        return [NONE % asked]
    return said + [COUNT % (
        '%s cover%s %s' % (_count(len(said), 'rule'),
                           's' if len(said) == 1 else '', asked),
        counts[0], _count(len(found - anchors), 'spec'),
        counts[1], _count(len(anchors), 'anchor'))]
