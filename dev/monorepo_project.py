"""The repository of nested projects the tests of `references/projects.md` build.

A helper module, not a test file: it carries no marker and pytest collects
nothing from it.

`Monorepo()` writes one git repository holding four projects, each a folder
with its own `.purlin/config.json`:

    <top>                   the root: no `name`, the spec `integration`
                            scoped to `src/**` and the anchor `security`
    <top>/components/a      `name` `a`, the spec `alpha`
    <top>/components/b      `name` `b`, the spec `beta`
    <top>/components/b/sub  `name` `sub`, the spec `gamma`

Each project holds `src/<feature>.py` and `tests/test_<feature>.py`, one
marked test per proof, and the `tests` setting `dev/suites.py` gives, so
its tests run on this interpreter. The root's `tests/test_security.py`
proves the anchor. Everything is committed once.

The helpers name a project by its path from the top, `''` for the root:
`path`, `write`, `remove`, `commit`, `run` (`purlin_run.py` there),
`evidence` (its tests run once, with `--commit` where asked), `payload`
(`payload.build_payload` there), `status` (`purlin_status.py` there) and
`fingerprint`. `close()` removes the folder.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
for _path in (DEV, os.path.join(ROOT, 'scripts', 'mcp')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import suites  # noqa: E402
from purlin import PURLIN_VERSION  # noqa: E402
from purlin import fingerprint as purlin_fingerprint  # noqa: E402
from purlin import payload as purlin_payload  # noqa: E402

RUN_SCRIPT = os.path.join(ROOT, 'scripts', 'run', 'purlin_run.py')
STATUS_SCRIPT = os.path.join(ROOT, 'scripts', 'run', 'purlin_status.py')
IDENTITY = ('-c', 'user.name=Quinn', '-c',
            'user.email=quinn.qa@example.com', '-c',
            'commit.gpgsign=false')

# `{path from the top: (name, feature, category)}`; the root has no name.
PROJECTS = {
    '': (None, 'integration', 'flows'),
    'components/a': ('a', 'alpha', 'core'),
    'components/b': ('b', 'beta', 'core'),
    'components/b/sub': ('sub', 'gamma', 'core'),
}


def spec(feature, scope):
    """A spec of two rules, one proof each, scoped to `scope`."""
    return ('# Feature: %s\n\n'
            '> Description: The %s part.\n'
            '> Scope: %s\n\n'
            '## Rules\n\n'
            '- RULE-1: %s answers 1\n'
            '- RULE-2: %s answers 2\n\n'
            '## Proof\n\n'
            '- PROOF-1 (RULE-1): Calling %s.one gives 1\n'
            '- PROOF-2 (RULE-2): Calling %s.two gives 2\n'
            % (feature, feature, scope, feature, feature, feature, feature))


ANCHOR = ('# Anchor: security\n\n'
          '> Description: Rules every project in the repository keeps.\n\n'
          '## Rules\n\n'
          '- RULE-1: No source file holds the word password\n\n'
          '## Proof\n\n'
          '- PROOF-1 (RULE-1): Every source file under the repository is '
          'read; none holds the word password\n')

ANCHOR_TEST = (
    'import os\n\n\n'
    '# purlin: security PROOF-1\n'
    'def test_no_source_holds_a_password():\n'
    '    for folder, _dirs, files in os.walk("."):\n'
    '        for name in files:\n'
    '            if name.endswith(".py") and "tests" not in folder:\n'
    '                with open(os.path.join(folder, name)) as handle:\n'
    '                    assert "pass" + "word" not in handle.read()\n')


def source(feature):
    return 'def one():\n    return 1\n\n\ndef two():\n    return 2\n'


def tests(feature):
    """One marked test per proof of `spec(feature, ...)`."""
    return ('import importlib.util\nimport os\n\n\n'
            'def _load():\n'
            '    path = os.path.join(os.path.dirname(__file__), "..", '
            '"src", "%s.py")\n'
            '    found = importlib.util.spec_from_file_location("%s", path)\n'
            '    module = importlib.util.module_from_spec(found)\n'
            '    found.loader.exec_module(module)\n'
            '    return module\n\n\n'
            '# purlin: %s PROOF-1\n'
            'def test_one():\n'
            '    assert _load().one() == 1\n\n\n'
            '# purlin: %s PROOF-2\n'
            'def test_two():\n'
            '    assert _load().two() == 2\n'
            % (feature, feature, feature, feature))


def git(root, *args):
    done = subprocess.run(('git',) + IDENTITY + args, cwd=root,
                          capture_output=True, text=True, encoding='utf-8')
    assert done.returncode == 0, done.stderr
    return done.stdout


def write(root, path, text):
    full = os.path.join(root, *path.split('/'))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)


def config(name=None):
    """A project's settings: the plugin's version, `name` where given, and
    one pytest suite."""
    made = {'version': PURLIN_VERSION}
    if name:
        made['name'] = name
    made['tests'] = [suites.pytest_suite()]
    return made


class Monorepo(object):
    """A git repository holding the root and its three nested projects."""

    def __init__(self, folder=None, projects=None):
        self.top = folder or tempfile.mkdtemp(prefix='purlin-monorepo-')
        self._made = folder is None
        os.makedirs(self.top, exist_ok=True)
        git(self.top, 'init', '-q', '-b', 'main')
        for name, value in (('user.name', 'Quinn'),
                            ('user.email', 'quinn.qa@example.com'),
                            ('commit.gpgsign', 'false')):
            git(self.top, 'config', name, value)
        write(self.top, '.gitignore', suites.ignored())
        write(self.top, suites.AGENT_RULES, suites.agent_rules())
        for rel in sorted(projects or PROJECTS):
            self.add_project(rel, *PROJECTS.get(rel, (os.path.basename(rel),
                                                      os.path.basename(rel),
                                                      'core')))
        write(self.top, 'specs/_anchors/security.md', ANCHOR)
        write(self.top, 'tests/test_security.py', ANCHOR_TEST)
        self.commit('chore: the repository of projects')

    def close(self):
        if self._made:
            shutil.rmtree(self.top, ignore_errors=True)

    def path(self, rel='', *more):
        parts = [part for part in (rel,) + more if part]
        return os.path.join(self.top, *'/'.join(parts).split('/')) \
            if parts else self.top

    def add_project(self, rel, name, feature, category='core', scope=None):
        """Write a project at `rel`: its settings, one spec, its source and
        its marked tests. Nothing is committed."""
        root = self.path(rel)
        write(root, '.purlin/config.json', json.dumps(config(name),
                                                      indent=2) + '\n')
        write(root, 'specs/%s/%s.md' % (category, feature),
              spec(feature, scope or ('src/**' if not rel
                                      else 'src/%s.py' % feature)))
        write(root, 'src/%s.py' % feature, source(feature))
        write(root, 'tests/test_%s.py' % feature, tests(feature))
        return root

    def write(self, rel, path, text):
        write(self.path(rel), path, text)

    def remove(self, rel, path):
        full = self.path(rel, path)
        if os.path.isdir(full):
            shutil.rmtree(full)
        else:
            os.remove(full)

    def commit(self, message='chore: change'):
        git(self.top, 'add', '-A')
        git(self.top, 'commit', '-q', '--allow-empty', '-m', message)

    def run(self, rel, *args):
        """`purlin_run.py` in the project at `rel`; the finished process."""
        return subprocess.run(
            [sys.executable, RUN_SCRIPT, '--project-root', self.path(rel)]
            + list(args), capture_output=True, text=True, encoding='utf-8',
            cwd=self.path(rel))

    def evidence(self, rel, commit=False):
        """Run every test of the project at `rel` once, its evidence
        written, and committed with `commit`."""
        args = ['--all', '--test'] + (['--commit'] if commit else [])
        done = self.run(rel, *args)
        assert done.returncode == 0, done.stdout + done.stderr
        return done

    def payload(self, rel=''):
        return purlin_payload.build_payload(self.path(rel))

    def status(self, rel='', *args):
        """`purlin_status.py` in the project at `rel`; the finished
        process."""
        return subprocess.run(
            [sys.executable, STATUS_SCRIPT, '--project-root', self.path(rel)]
            + list(args), capture_output=True, text=True, encoding='utf-8',
            cwd=self.path(rel))

    def fingerprint(self, rel, feature):
        return purlin_fingerprint.fingerprint(self.path(rel), feature)
