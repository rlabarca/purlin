"""The golden captures of Purlin 0.10.4, for the status's speed work.

    python3 dev/golden_project.py (--write | --check) [CASE ...]

A helper module, not a test file: it carries no marker and pytest collects
nothing from it.

Four checkouts, each built fresh, give the status text, the dashboard data
and every feature's fingerprint, for the root and for each project below it:

- `sample_lab`: the sample lab, its tests run once (`projects_project.lab`);
- `login`: the `login` project of `dev/mcp_project.py`, one proof passing,
  one failing, `RULE-1` audited strong (`projects_project.login`);
- `purlin`: this repository at `PURLIN_REF`, the 0.10.4 code and specs,
  checked out as a git worktree, with the dashboard project below it;
- `large`: the repository `dev/large_project.py` writes at `LARGE_SCALE`,
  its tests run once and its evidence committed, with 15 projects below it.

Every value that differs from one build to the next is written as a
placeholder by `projects_project.normalise`, with the paths of the Python
that ran and of the folders the checkout was built in. The fingerprints are
taken with those paths written as placeholders in the `tests` setting of
each project too, and kept as a section 0.10.4 wrote is compared with them
(`fingerprint.unversioned`): no `version`, and the `tests` part covering
the `tests` setting, as 0.10.4's did. Each settings file below a project is
part of its anchors' `code` part. Where a project's
dashboard data is larger than `INLINE`, or the case is in `HASHED`, its
capture keeps the data's sha256 and size instead of the data itself, so the
folder stays small.

The captures are kept in `dev/fixtures/golden-0.10.4/<case>/`: for each
project, keyed by its path from the top (`root` for the top project),
`<key>.status.txt`, `<key>.payload.json` (or `<key>.payload.sha256`) and
`<key>.fingerprints.json`. `--write` writes them again from the code of this
checkout, which is only ever done on purpose. `--check` builds each case
again and names each file whose capture differs, exiting 1 on any.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
for _path in (DEV, os.path.join(ROOT, 'scripts', 'mcp')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import large_project  # noqa: E402
import projects_project  # noqa: E402
import suites  # noqa: E402
from purlin import PURLIN_VERSION  # noqa: E402
from purlin import board as purlin_board  # noqa: E402
from purlin import evidence as purlin_evidence  # noqa: E402
from purlin import fingerprint as purlin_fingerprint  # noqa: E402
from purlin import payload as purlin_payload  # noqa: E402
from purlin import projects as purlin_projects  # noqa: E402
from purlin import specs as purlin_specs  # noqa: E402
from purlin import states as purlin_states  # noqa: E402

GOLDEN = os.path.join(DEV, 'fixtures', 'golden-0.10.4')
# The commit Purlin 0.10.4 was signed at, with the example company renamed:
# the same code, a status of the same shape.
PURLIN_REF = '28c86bb75'
# The version that commit is stamped with and signed as. The case is read as a
# plugin of that version reads it: a later one also offers to stamp the project
# again, which is no part of the capture.
PURLIN_REF_VERSION = '0.10.4'
# The machine the evidence committed there names, on which the capture was
# written, so the capture holds it as `<machine>`. Read on any other, or on
# the same one under the host name another network gives it, the name in the
# evidence is not this host's and is written as the placeholder all the same.
PURLIN_MACHINE = 'LabConnect-M5-Max.local'
LARGE_SCALE = 0.1
# Dashboard data larger than this many bytes, and every project's of the
# cases named in HASHED, is kept as its sha256 and size.
INLINE = 400000
HASHED = ('large',)


def _sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _projects(top):
    """`[(key, folder)]`: the top project, then each project below it."""
    found = [('root', top)]
    for folder in sorted(purlin_projects.descendants(top)):
        found.append((os.path.relpath(folder, top).replace(os.sep, '/'),
                      folder))
    return found


def _volatile(top, scratch):
    pairs = projects_project._volatile(top)
    # The settings hold it quoted for the shell, as JSON writes it.
    quoted = json.dumps(suites.PYTHON)[1:-1]
    extra = [(sys.executable, '<python>'), (quoted, '<python>'),
             (os.path.realpath(sys.executable), '<python>'),
             (PURLIN_MACHINE, '<machine>')]
    for folder in {scratch, os.path.realpath(scratch)}:
        extra.append((folder, '<scratch>'))
    return sorted(pairs + extra, key=lambda pair: -len(pair[0]))


def capture(top, scratch):
    """`{key: {'status', 'payload', 'fingerprints'}}` for every project at
    or below `top`, normalised."""
    names = _volatile(top, scratch)
    host = purlin_evidence.host_os()
    out = {}
    for key, folder in _projects(top):
        text = projects_project.os_neutral(projects_project.normalise(
            projects_project.status_text(
                folder, projects_project.PURLIN_VERSION), names), host)
        data = purlin_payload.build_payload(folder)
        data.pop('schema_version', None)
        data = projects_project.payload_os_neutral(json.loads(
            projects_project.normalise(json.dumps(data, indent=2,
                                                  sort_keys=True), names)),
            host)
        out[key] = {'status': text, 'payload': data,
                    'fingerprints': json.loads(projects_project.normalise(
                        json.dumps(_fingerprints(folder, names),
                                   sort_keys=True), names))}
    return out


def _fingerprints(folder, names):
    """`{feature: fingerprint}` for the project at `folder`, taken with the
    `tests` setting of it and of each project below it written with
    placeholders for its paths, and read as a section with no `version` is
    compared with it (`fingerprint.unversioned`): the setting names the
    Python that built the checkout, and its hash is part of that `tests`
    part, as each settings file below is part of an anchor's `code` part.
    The settings files are put back as they were."""
    configs = [os.path.join(project, '.purlin', 'config.json')
               for project in [folder] + sorted(
                   purlin_projects.descendants(folder))]
    kept = {}
    for config in configs:
        with open(config, encoding='utf-8', newline='') as handle:
            kept[config] = handle.read()
    try:
        for config, text in kept.items():
            _write(config, projects_project.normalise(text, names))
        features = purlin_specs.scan_specs(folder)
        return {name: purlin_fingerprint.unversioned(
                    purlin_fingerprint.fingerprint(folder, name))
                for name in sorted(features)}
    finally:
        for config, text in kept.items():
            with open(config, 'w', encoding='utf-8', newline='') as handle:
                handle.write(text)


def _hold_agent_rules(top, scratch):
    """Put the words setup leaves an agent in `top`, a checkout of 0.10.4,
    which had no such file; the environment under which git ignores it."""
    projects_project.write(top, suites.AGENT_RULES, suites.agent_rules())
    ignore = os.path.join(scratch, 'ignore')
    _write(ignore, suites.AGENT_RULES + '\n')
    return {'GIT_CONFIG_COUNT': '1', 'GIT_CONFIG_VALUE_0': ignore,
            'GIT_CONFIG_KEY_0': 'core.excludesFile'}


def _read_as(version):
    """Have the code read a project as a plugin of `version`."""
    for name, module in list(sys.modules.items()):
        if (name.split('.')[0] == 'purlin' or module is projects_project) \
                and hasattr(module, 'PURLIN_VERSION'):
            module.PURLIN_VERSION = version


def _purlin(scratch):
    top = os.path.join(scratch, 'purlin')
    subprocess.run(['git', 'worktree', 'add', '-q', '--detach', top,
                    PURLIN_REF], cwd=ROOT, check=True)
    os.environ.update(_hold_agent_rules(top, scratch))
    _read_as(PURLIN_REF_VERSION)
    return top


def _drop_worktree(top):
    subprocess.run(['git', 'worktree', 'remove', '--force', top], cwd=ROOT,
                   capture_output=True)


def built(case):
    """`(top, scratch)`: `case` built in a new temporary folder."""
    scratch = tempfile.mkdtemp(prefix='purlin-golden-')
    if case == 'sample_lab':
        top = projects_project.lab(os.path.join(scratch,
                                                projects_project.NAME))
    elif case == 'login':
        top = projects_project.login(os.path.join(scratch,
                                                  projects_project.NAME))
    elif case == 'purlin':
        top = _purlin(scratch)
    elif case == 'large':
        top = large_project.build(os.path.join(scratch, 'large'),
                                  LARGE_SCALE)
    else:
        raise ValueError(case)
    return top, scratch


def close(case, top, scratch):
    if case == 'purlin':
        _read_as(PURLIN_VERSION)
        _drop_worktree(top)
    shutil.rmtree(scratch, ignore_errors=True)


CASES = ('sample_lab', 'login', 'purlin', 'large')


def _write(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)


def golden(case):
    """`{key: {'status', 'payload' or 'payload_sha256', 'fingerprints'}}`
    kept for `case`."""
    folder = os.path.join(GOLDEN, case)
    out = {}
    for name in sorted(os.listdir(folder)):
        key, kind = name.rsplit('.', 2)[0], '.'.join(name.rsplit('.', 2)[1:])
        key = key.replace('__', '/')
        with open(os.path.join(folder, name), encoding='utf-8') as handle:
            text = handle.read()
        entry = out.setdefault(key, {})
        if kind == 'status.txt':
            entry['status'] = text
        elif kind == 'payload.json':
            entry['payload'] = json.loads(text)
        elif kind == 'payload.sha256':
            entry['payload_sha256'] = text.split()[0]
        elif kind == 'fingerprints.json':
            entry['fingerprints'] = json.loads(text)
    return out


def payload_text(data):
    return json.dumps(data, indent=2, sort_keys=True) + '\n'


_REUSED = re.compile(
    r', \d+ results? reused from (?:an )?earlier runs?$'
    r'|^\d+ results? (?:is|are) reused from (?:an )?earlier runs?\..*\n', re.M)


# The rules' own lines below the table, or the line that stands for them:
# `board.rule_line`, then two spaces or more and the word of the passed cell.
_RULES = re.compile(
    r'\n(?:\n\S+ RULE-\d+: [^\n]*?  +(?:%s)$)+|^%s\n' % (
        '|'.join(purlin_states.PASSING
                 + ('checked at sign-off', 'failed', 'no test', 'not run',
                    'out of date', 'partial')),
        re.escape(purlin_board.EACH_RULE)), re.M)


def _narrower(text):
    """`text` with `, <n> reused` out of each child's `Tests` cell, the
    column and the lines of that table, the text's first, cut to the
    width that leaves."""
    cells = re.findall(r'(?:not )?met(?:, \d+ reused)?(?=\s)', text)
    wide = max(len(cell) for cell in cells if 'reused' in cell)
    then = max(len('Tests'), max(len(re.sub(', .*', '', cell))
                                 for cell in cells))
    out, lines = [], 0
    for line in text.split('\n'):
        found = re.search(r'(?<=  )(?:(?:not )?met(?:, \d+ reused)?|Tests)'
                          r'(?=  )', line)
        if lines < 2 and found and len(line) >= found.start() + wide:
            word = re.sub(', .*', '', found.group())
            line = (line[:found.start()] + word.ljust(then)
                    + line[found.start() + wide:])
        elif lines < 2 and line and not line.strip('\u2500'):
            lines += 1
            line = line[wide - then:]
        out.append(line)
    return '\n'.join(out)


def comparable(data):
    """`data`, a payload or a status's text, without what this code says of
    results an earlier run took and 0.10.4 did not: when, `carried_at`, and
    how many, `reused` and the words for it, nor each rule's own line in
    the status's text (`status_speed` RULE-1)."""
    if isinstance(data, str):
        data = _RULES.sub('', data)
        data = _REUSED.sub('', data)
        if re.search(r'met, \d+ reused', data):
            # A child's cell, whose column is the narrower without it.
            data = _narrower(data)
        return data
    if isinstance(data, dict):
        return {key: comparable(value) for key, value in data.items()
                if key not in ('carried_at', 'reused')}
    if isinstance(data, list):
        return [comparable(value) for value in data]
    return data


def _write_golden(cases):
    for case in cases:
        top, scratch = built(case)
        try:
            found = capture(top, scratch)
        finally:
            close(case, top, scratch)
        folder = os.path.join(GOLDEN, case)
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
        for key, entry in found.items():
            stem = os.path.join(folder, key.replace('/', '__'))
            _write(stem + '.status.txt', entry['status'])
            text = payload_text(entry['payload'])
            if len(text) > INLINE or case in HASHED:
                _write(stem + '.payload.sha256',
                       '%s %d\n' % (_sha(text), len(text)))
            else:
                _write(stem + '.payload.json', text)
            _write(stem + '.fingerprints.json',
                   json.dumps(entry['fingerprints'], indent=2,
                              sort_keys=True) + '\n')
        print('wrote %s: %d projects' % (folder, len(found)))


def differences(case):
    """The names of the files of `case` whose capture, built again now,
    differs from the one kept."""
    top, scratch = built(case)
    try:
        found = capture(top, scratch)
    finally:
        close(case, top, scratch)
    kept = golden(case)
    named = []
    for key in sorted(set(found) | set(kept)):
        now, then = found.get(key), kept.get(key)
        stem = key.replace('/', '__')
        if now is None or then is None:
            named.append(stem)
            continue
        if comparable(now['status']) != then.get('status'):
            named.append(stem + '.status.txt')
        if now['fingerprints'] != then.get('fingerprints'):
            named.append(stem + '.fingerprints.json')
        text = payload_text(comparable(now['payload']))
        if 'payload_sha256' in then:
            if _sha(text) != then['payload_sha256']:
                named.append(stem + '.payload.sha256')
        elif comparable(now['payload']) != then.get('payload'):
            named.append(stem + '.payload.json')
    return named


if __name__ == '__main__':
    args = sys.argv[1:]
    if not args or args[0] not in ('--write', '--check'):
        print('Usage: golden_project.py (--write | --check) [CASE ...]',
              file=sys.stderr)
        sys.exit(2)
    if args[0] == '--write':
        _write_golden(args[1:] or CASES)
        sys.exit(0)
    failed = False
    for case in args[1:] or CASES:
        named = differences(case)
        print('%s: %s' % (case, ', '.join(named) if named else 'same'))
        failed = failed or bool(named)
    sys.exit(1 if failed else 0)
