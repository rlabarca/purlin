"""Config resolver for Purlin projects.

A project has one settings file, `.purlin/config.json`, committed to git. It
holds `version`, `name`, `tests`, `runs` and `base` and nothing else. `name` is the
name a project nested in another goes by (`references/projects.md`); with
none, the name is read from the project's own files each time
(`purlin.project.project_name`). resolve_config reads the file whole; update_config sets one top-level
key in it and keeps every other key it held. A file that exists and cannot be
read is never read as empty: both raise ConfigUnreadable with the sentence
config_problem gives, so a save never overwrites a file a person can still fix.
settings_warnings names every other key the file carries, in one line, a
`runs` that is no number of runs in another, a `name` that is no name in
a third, a `base` that is no branch in a fourth, and each `tests` entry
whose `cwd` is no path from the git top folder in one more.
"""

import json
import os
import re


# The keys `.purlin/config.json` holds. Setup writes the first three; a
# project adds `runs` and `base` itself.
KNOWN_KEYS = ('version', 'name', 'tests', 'runs', 'base')

# The keys Purlin 0.9.5 wrote, each of which `purlin:init --update` takes out
# of the file.
UPGRADE_KEYS = ('test_framework', 'spec_dir', 'pre_push', 'report', 'digest',
                'audit_criteria')

SETTINGS_FILE = '.purlin/config.json'
SETTINGS_NOT_READ = 'This version does not read %s.'
SETTINGS_RUN_UPDATE = 'Run purlin:init --update.'
SETTINGS_REMOVE = 'Remove it from the file.'
SETTINGS_REMOVE_MANY = 'Remove them from the file.'
RUNS_NOT_READ = 'runs is not a whole number from 1 up.'
SETTINGS_CORRECT = 'Correct it in the file.'
NAME_NOT_READ = ('name is not a name: it holds letters, digits, ., _ and -, '
                 'opening on a letter or a digit.')
BASE_NOT_READ = 'base is not a branch as git names it, such as origin/main.'
_NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]*$')
CWD_NOT_READ = ('The cwd of the %s suite is not a path from the git top '
                'folder.')


def bad_cwds(config):
    """The names of the `tests` entries whose `cwd` is no path from the git
    top folder: not a string, empty, absolute, or climbing out with `..`."""
    found = []
    entries = (config or {}).get('tests')
    for index, entry in enumerate(entries if isinstance(entries, list)
                                  else ()):
        if not isinstance(entry, dict) or 'cwd' not in entry:
            continue
        value = entry['cwd']
        rel = value.strip().replace('\\', '/') \
            if isinstance(value, str) else ''
        if not rel or rel.startswith('/') or re.match(r'^[A-Za-z]:', rel) \
                or '..' in rel.split('/'):
            found.append(str(entry.get('name') or '').strip()
                         or 'suite%d' % (index + 1))
    return found


def runs(config):
    """How many times the settings say an AI proof's test runs on each
    model: `runs`, a whole number from 1 up, or None where `config` holds
    none or holds anything else. A proof's own `runs=` wins over it, and
    `purlin.outputs.RUNS` stands where neither is set."""
    value = (config or {}).get('runs')
    if isinstance(value, int) and not isinstance(value, bool) and value >= 1:
        return value
    return None


def name(config):
    """The project's `name` setting: letters, digits, `.`, `_` and `-`,
    opening on a letter or a digit, since it stands in a tag and before a
    spec's name (`<name>:<spec>`); None where `config` holds none or holds
    anything else."""
    value = (config or {}).get('name')
    if isinstance(value, str) and _NAME_RE.match(value):
        return value
    return None


def base(config):
    """The branch the project's work joins, as git names it, such as
    `origin/integration`: the `base` setting, or None where `config` holds
    none or holds anything but a non-empty string. `drift.base_branch`
    stands where it is not set."""
    value = (config or {}).get('base')
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def settings_warnings(config):
    """The warnings about the keys of `config`, `[]` where it has none.

    One line names every key it holds but `KNOWN_KEYS`, joined `, ` in the
    file's order. The line ends on
    `purlin:init --update` where the upgrade takes out every key it names,
    else on removing it by hand. One more names a `runs` that `runs` does
    not read, one more a `name` that `name` does not read, one more a
    `base` that `base` does not read, and one per `tests` entry whose `cwd` is no path from the git top folder
    (`bad_cwds`).
    """
    config = config or {}
    from purlin import notices
    warnings = []
    others = [key for key in config if key not in KNOWN_KEYS]
    if others:
        if all(key in UPGRADE_KEYS for key in others):
            fix = SETTINGS_RUN_UPDATE
        else:
            fix = SETTINGS_REMOVE if len(others) == 1 else SETTINGS_REMOVE_MANY
        warnings.append(notices.line('setting_unread', SETTINGS_FILE,
                                     SETTINGS_NOT_READ % ', '.join(others),
                                     fix))
    if 'runs' in config and runs(config) is None:
        warnings.append(notices.line('setting_unread', SETTINGS_FILE,
                                     RUNS_NOT_READ, SETTINGS_CORRECT))
    if 'name' in config and name(config) is None:
        warnings.append(notices.line('setting_unread', SETTINGS_FILE,
                                     NAME_NOT_READ, SETTINGS_CORRECT))
    if 'base' in config and base(config) is None:
        warnings.append(notices.line('setting_unread', SETTINGS_FILE,
                                     BASE_NOT_READ, SETTINGS_CORRECT))
    for suite in bad_cwds(config):
        warnings.append(notices.line('setting_unread', SETTINGS_FILE,
                                     CWD_NOT_READ % suite, SETTINGS_CORRECT))
    return warnings


# How `resolve_project_root` found the root it returned, in the order it
# tries them. The third is a guess, not a find: no `.purlin/` marker was
# seen anywhere, so the caller is told which of the three answered rather
# than being handed a directory with no account of where it came from.
PROJECT_ROOT_SOURCES = {
    'env': 'the PURLIN_PROJECT_ROOT environment variable',
    'climb': 'climbing from the working directory to a .purlin/ marker',
    'cwd': 'the working directory, with no .purlin/ marker in it or above it',
}


def resolve_project_root(start_dir=None):
    """Detect the project root and name how it was found.

    Returns `(root, source)` where source is a key of PROJECT_ROOT_SOURCES.
    Precedence is fixed: `PURLIN_PROJECT_ROOT` when it names a directory
    that exists, then a climb from start_dir (or cwd) to the nearest
    `.purlin/` marker, then cwd as a last resort.
    """
    env_root = os.environ.get('PURLIN_PROJECT_ROOT', '')
    if env_root and os.path.isdir(env_root):
        return env_root, 'env'

    current = os.path.abspath(start_dir or os.getcwd())
    while True:
        if os.path.isdir(os.path.join(current, '.purlin')):
            return current, 'climb'
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent

    return os.path.abspath(os.getcwd()), 'cwd'


def find_project_root(start_dir=None):
    """The project root alone, for callers that do not report how it was found."""
    return resolve_project_root(start_dir)[0]


def _config_path(project_root):
    return os.path.join(project_root, '.purlin', 'config.json')


CONFIG_CANNOT_BE_READ = ('.purlin/config.json cannot be read: %s. Fix the file '
                         'by hand; nothing ran and nothing was saved.')

# The JSON value that stands where an object belongs, in the cause's words.
_NOT_AN_OBJECT = ((bool, 'a boolean'), (list, 'a list'), (str, 'a string'),
                  ((int, float), 'a number'))


class ConfigUnreadable(ValueError):
    """`.purlin/config.json` exists and cannot be read; the message is the sentence."""


def config_problem(project_root):
    """The sentence saying `.purlin/config.json` cannot be read, or None.

    None when the file reads as a JSON object or does not exist. Otherwise
    the cause is the first that applies: the text is not UTF-8, the JSON
    reader's own message and line, the kind of value standing where an object
    belongs, or the operating system's own message for an open that failed.
    """
    path = _config_path(project_root)
    if not os.path.lexists(path):
        return None
    try:
        with open(path, 'rb') as f:
            raw = f.read()
    except OSError as error:
        return CONFIG_CANNOT_BE_READ % (error.strerror or str(error))
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        return CONFIG_CANNOT_BE_READ % 'it is not UTF-8 text'
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        return CONFIG_CANNOT_BE_READ % ('%s at line %d'
                                        % (error.msg, error.lineno))
    if isinstance(data, dict):
        return None
    what = 'null'
    for kind, words in _NOT_AN_OBJECT:
        if isinstance(data, kind):
            what = words
            break
    return CONFIG_CANNOT_BE_READ % ('it holds %s where an object belongs' % what)


def _read_json(project_root):
    """The settings as a dict, or None when the file is absent.

    A file that exists and cannot be read raises ConfigUnreadable carrying
    config_problem's sentence; it is never folded into "absent".
    """
    problem = config_problem(project_root)
    if problem:
        raise ConfigUnreadable(problem)
    path = _config_path(project_root)
    if not os.path.isfile(path):
        return None
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def resolve_config(project_root):
    """Return `.purlin/config.json` as a dict, or {} when it is absent."""
    return _read_json(project_root) or {}


def update_config(project_root, key, value):
    """Set a top-level key in `.purlin/config.json`, keeping every other key.

    Refused with ConfigUnreadable, the file untouched, while the file cannot
    be read. The whole file is written beside the target and moved onto it;
    a write or move that fails removes the file written beside it and raises
    the error, so the caller can say the setting was not saved.
    """
    path = _config_path(project_root)
    config = _read_json(project_root) or {}
    config[key] = value

    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = path + '.tmp'
    try:
        # newline='\n': the file reads the same on every system, and Windows
        # does not add a carriage return to each line of a committed file.
        with open(tmp_path, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(config, f, indent=2)
            f.write('\n')
        os.replace(tmp_path, path)
    except OSError:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise
