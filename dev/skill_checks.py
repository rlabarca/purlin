"""The readers and the checks that the tests of the skills share.

`dev/test_purlin_agent.py` and `dev/test_skill_<name>.py` import what they use
from here. This file holds no test and no marker, and pytest does not collect
it.

Prose wraps, so a command a skill writes over a line break is still named:
`not_named()` reads a line break, with the white space around it, as one
space before a name is searched for, and holds every other space as written.
A name is held whole: `purlin:specs` does not name `purlin:spec`.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

AGENT = 'agents/purlin.md'


def skill_files():
    """Every `skills/<name>/SKILL.md`, as it stands, in name order."""
    return sorted(path.relative_to(ROOT).as_posix()
                  for path in (ROOT / 'skills').glob('*/SKILL.md'))


def reference_files():
    """Every `references/**/*.md`, in name order."""
    return sorted(path.relative_to(ROOT).as_posix()
                  for path in (ROOT / 'references').rglob('*.md'))


def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


def skill_path(name):
    return 'skills/%s/SKILL.md' % name


def flat(text):
    return re.sub(r'\s+', ' ', text)


# What may not follow a name that ends in a letter, a digit or `_`: a
# character that carries the word on, or a `.`, `/` or `:` that joins it to
# one more. `purlin:spec` is not named by `purlin:specs`, `purlin:spec-from-code`
# or `purlin:spec:x`, and is named by `purlin:spec.` ending a sentence.
_GOES_ON = r'(?![\w-]|[./:]\w)'


def holds(text, name):
    """True where `text` holds `name` whole, each space of it as written: the
    name is not followed by a character that could carry it on."""
    ends = _GOES_ON if re.search(r'\w$', name) else ''
    return re.search(re.escape(name) + ends, text) is not None


def not_named(text, names):
    """Each of `names` the text does not hold whole, line wrapping ignored:
    a line break and the white space around it read as one space."""
    text = re.sub(r'\s*\n\s*', ' ', text)
    return [name for name in names if not holds(text, name)]


def under_heading(text, heading):
    """The part of a Markdown text under the heading `heading`, up to the
    next heading of the same or a higher level; empty where there is none."""
    found = re.search(r'^(#+) %s\n' % re.escape(heading), text, re.M)
    if not found:
        return ''
    rest = text[found.end():]
    end = re.search(r'^#{1,%d} ' % len(found.group(1)), rest, re.M)
    return rest[:end.start()] if end else rest


# --- what a skill tells an agent to run --------------------------------------

# A path into one of the five folders an install carries and a skill may
# name. It starts a word, or follows the plugin root's `}/`; a path that
# follows any other folder, as in `my/scripts/x.py`, is not the repository's.
_PATH_RE = re.compile(
    r'(?:(?<=\}/)|(?<![\w./<>*-]))'
    r'(?:scripts|references|templates|skills|docs)/[\w./<>*{}\[\]-]*')
# What makes a path a pattern and not one path: `<name>`, `*`, `{a,b}`, `[`.
_PATTERN_RE = re.compile(r'[<>*{}\[\]]')


def named_paths(text):
    """Each path under `scripts/`, `references/`, `templates/`, `skills/` or
    `docs/` the text names, once, in the order named. A `#section` after a
    path and the full stop or slash ending it are not part of it; a path
    holding a placeholder or a wildcard names no one file and is left out."""
    found = []
    for path in _PATH_RE.findall(text):
        path = path.rstrip('./')
        if '/' in path and not _PATTERN_RE.search(path) and path not in found:
            found.append(path)
    return found


def _is_here(path):
    """True where the repository holds `path` under that very name, letter
    for letter. A file system that ignores case finds `references/Glossary.md`
    where the repository holds `glossary.md`, so each part is looked for in
    its folder's own listing."""
    folder = ROOT
    for part in path.split('/'):
        if not folder.is_dir() or part not in os.listdir(folder):
            return False
        folder = folder / part
    return True


def absent_paths(text):
    """Each path `named_paths` reads that is no file or folder here, under
    the very name the text gives it."""
    return [path for path in named_paths(text) if not _is_here(path)]


_SCRIPT_RE = re.compile(r'scripts/[\w/]+\.py')
_FLAG_RE = re.compile(r'(?<![\w-])--[a-z][a-z-]*')
_HELP = {}


def _help(script, *before):
    """What `<script> [<subcommand>] --help` prints, on either stream."""
    key = (script,) + before
    if key not in _HELP:
        ran = subprocess.run(
            [sys.executable, str(ROOT / script)] + list(before) + ['--help'],
            capture_output=True, text=True, encoding='utf-8', cwd=str(ROOT))
        _HELP[key] = ran.stdout + ran.stderr
    return _HELP[key]


def script_flags(script):
    """Every `--flag` the script takes, read from its `--help`, and for a
    script with subcommands from each subcommand's `--help` too."""
    text = _help(script)
    flags = set(_FLAG_RE.findall(text))
    choices = re.search(r'\{([a-z][a-z,-]*)\}', text)
    for sub in choices.group(1).split(',') if choices else ():
        flags.update(_FLAG_RE.findall(_help(script, sub)))
    return flags


def passed_flags(text):
    """`(script, flag)` for each `--flag` written after a `scripts/**/*.py`
    on one line of the text, a line ending in a backslash read with the next."""
    found = []
    for line in re.sub(r'\\\n', ' ', text).splitlines():
        scripts = list(_SCRIPT_RE.finditer(line))
        for at, script in enumerate(scripts):
            end = scripts[at + 1].start() if at + 1 < len(scripts) else None
            for flag in _FLAG_RE.findall(line[script.end():end]):
                if (script.group(), flag) not in found:
                    found.append((script.group(), flag))
    return found


def unknown_flags(text):
    """Each `(script, flag)` the text passes that the script does not take. A
    script that is not in the repository is `absent_paths`' to name."""
    return [(script, flag) for script, flag in passed_flags(text)
            if (ROOT / script).is_file() and flag not in script_flags(script)]


# What follows a command is read to the end of its quote, its sentence or its
# line, or to the next command.
_COMMAND_RE = re.compile(r'(?<![\w-])purlin:([a-z][\w-]*)([^`\n]*?)'
                         r'(?=`|$|purlin:|[.,;] )', re.M)
# The option a skill answers itself: `status` opens the page with
# `scripts/report/open_page.py`, and its script has no such option.
_BY_THE_SKILL = {('status', '--open')}


def unknown_commands(text):
    """Each `purlin:<name>` the text names that no skill under `skills/` is."""
    return sorted({'purlin:' + found.group(1)
                   for found in _COMMAND_RE.finditer(text)
                   if not (ROOT / skill_path(found.group(1))).is_file()})


def _command_flags(name):
    """Every option of `purlin:<name>`: those of the scripts its skill runs,
    and the one the skill answers itself."""
    flags = {flag for skill, flag in _BY_THE_SKILL if skill == name}
    for script in set(_SCRIPT_RE.findall(read(skill_path(name)))):
        if (ROOT / script).is_file():
            flags |= script_flags(script)
    return flags


def unknown_options(text):
    """Each option the text names that nothing takes: `purlin:<name> --flag`
    where the command does not, and a quote opening on a `--flag` that no
    command takes. A command that is no skill is `unknown_commands`' to
    name."""
    skills = {rel.split('/')[1] for rel in skill_files()}
    found = {'purlin:%s %s' % (command.group(1), flag)
             for command in _COMMAND_RE.finditer(text)
             if command.group(1) in skills
             for flag in _FLAG_RE.findall(command.group(2))
             if flag not in _command_flags(command.group(1))}
    every = set().union(*(_command_flags(name) for name in skills))
    return sorted(found | {flag for quote in re.findall(r'`(--[^`]*)`', text)
                           for flag in _FLAG_RE.findall(quote)
                           if flag not in every})


def dev_paths(text):
    """Each line of the text that holds `dev/`, every `/dev/null` set aside."""
    return [line for line in text.splitlines()
            if 'dev/' in line.replace('/dev/null', '')]


def json_block_under(text, heading):
    """The first fenced `json` block under the heading that starts with
    `heading`, parsed."""
    import json
    section = re.search(r'^#+ %s.*?(?=^#+ |\Z)' % re.escape(heading), text,
                        re.M | re.S)
    assert section, 'there is no heading %r' % heading
    block = re.search(r'```json\n(.*?)```', section.group(), re.S)
    assert block, 'there is no json block under %r' % heading
    return json.loads(block.group(1))
