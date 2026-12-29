#!/usr/bin/env python3
"""A repository of the large shape, for timing the status at scale.

    python3 dev/large_project.py OUT [--scale F] [--no-evidence]

Writes `OUT/repo`, one git repository holding 16 Purlin projects, and
`OUT/anchors.git`, a bare repository the root pulls one anchor from. At
`--scale 1` the repository holds:

- the root and 15 children, `services/<name>/`, each with its own
  `.purlin/config.json` and one pytest suite (`dev/suites.py`);
- 384 specs, 24 per project, with 3,400 rules and 5,300 proofs in all,
  about 3.9 MB of spec text;
- 1,300 marked test files, one marked test per proof, each test calling
  the function of its rule in `src/<spec>.py`;
- two anchors at the root, one local and one pulled from `anchors.git`,
  proven by the root's own tests;
- 2,000 commits: each spec is written in several commits, rules, proofs,
  tests and code added together, interleaved across every project, with
  commits that change only code between them, so `git blame` of a test
  file finds several commits as it would in a repository grown by hand.

Then `scaffold.py --update --yes --all-projects` writes and commits what
`purlin:init` writes in each project, and
`purlin_run.py --all --test --all-projects --commit` runs every test
once and commits the evidence, unless `--no-evidence` is given. Every test
passes, so the status of each project reads every rule passed.

`--scale F` multiplies the counts of specs, rules, proofs, test files and
commits by `F`, for a quick build. The same command builds the same specs,
tests and code, commit for commit: the history is written with
`git fast-import` at fixed times, and only the evidence commits differ.

A helper, not a test file: it carries no marker and pytest collects nothing
from it.
"""

import argparse
import json
import os
import random
import subprocess
import sys

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
for _path in (DEV, os.path.join(ROOT, 'scripts', 'mcp')):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import suites  # noqa: E402
from purlin import PURLIN_VERSION  # noqa: E402

RUN_SCRIPT = os.path.join(ROOT, 'scripts', 'run', 'purlin_run.py')
SCAFFOLD = os.path.join(ROOT, 'scripts', 'init', 'scaffold.py')

PROJECTS = 16
SPECS = 384
RULES = 3400
PROOFS = 5300
TEST_FILES = 1300
COMMITS = 2000
# Commits that change only code, of COMMITS.
CODE_COMMITS = 150

AUTHOR = 'Quinn <quinn@example.com>'
START = 1767225600  # 2026-01-01T00:00:00Z
STEP = 3600

CHILDREN = ('accounts', 'billing', 'catalog', 'courier', 'devices',
            'exports', 'forms', 'gateway', 'imaging', 'inventory', 'labels',
            'notify', 'orders', 'reports', 'schedule')
CATEGORIES = ('core', 'api', 'data', 'flows', 'ui', 'jobs')
NOUNS = ('sample', 'order', 'label', 'batch', 'record', 'invoice', 'kit',
         'courier', 'request', 'result', 'account', 'device', 'session',
         'export', 'report', 'shipment', 'manifest', 'barcode', 'site',
         'visit', 'schedule', 'notice', 'form', 'field', 'study', 'tube')
VERBS = ('keeps', 'rejects', 'records', 'names', 'sorts', 'checks', 'holds',
         'returns', 'counts', 'lists', 'refuses', 'stores', 'marks', 'sends')
ADJECTIVES = ('empty', 'late', 'open', 'closed', 'signed', 'unsigned',
              'expired', 'current', 'pending', 'shipped', 'held', 'void',
              'partial', 'whole', 'first', 'last', 'duplicate', 'missing')

GITIGNORE = suites.ignored()


def _sentence(rng, words):
    """A plain sentence of about `words` words."""
    out = []
    while len(out) < words:
        out.extend([rng.choice(('the', 'each', 'every', 'a')),
                    rng.choice(ADJECTIVES), rng.choice(NOUNS),
                    rng.choice(VERBS), 'its', rng.choice(NOUNS)])
        if rng.random() < 0.4:
            out.extend(['when', 'the', rng.choice(NOUNS), 'is',
                        rng.choice(ADJECTIVES)])
    return ' '.join(out[:words])


def _spread(rng, total, slots, low):
    """`slots` integers, each at least `low`, summing to `total`."""
    counts = [low] * slots
    for _ in range(total - low * slots):
        counts[rng.randrange(slots)] += 1
    return counts


class Spec(object):
    """One spec, the files it grows and the commits it grows them in."""

    def __init__(self, rng, project, name, category, rules, proofs_per_rule,
                 files, steps):
        self.project = project
        self.name = name
        self.category = category
        self.description = _sentence(rng, 70)
        self.rules = [_sentence(rng, 48) for _ in range(rules)]
        self.proofs = []          # [(rule number, text)], PROOF-n is index+1
        for number in range(1, rules + 1):
            for _ in range(proofs_per_rule[number - 1]):
                self.proofs.append((number, _sentence(rng, 84)))
        self.files = files
        # The rule count after each of its commits, the last being all.
        cuts = sorted(rng.sample(range(1, rules), min(steps, rules) - 1)) \
            if rules > 1 and steps > 1 else []
        self.stages = cuts + [rules]
        self.code_revisions = 0

    @property
    def prefix(self):
        return self.project + '/' if self.project else ''

    def spec_path(self):
        return '%sspecs/%s/%s.md' % (self.prefix, self.category, self.name)

    def source_path(self):
        return '%ssrc/%s.py' % (self.prefix, self.name)

    def test_path(self, index):
        return '%stests/test_%s_%d.py' % (self.prefix, self.name, index + 1)

    def spec_text(self, rules):
        proofs = [(index + 1, rule, text)
                  for index, (rule, text) in enumerate(self.proofs)
                  if rule <= rules]
        lines = ['# Feature: %s' % self.name, '',
                 '> Description: %s' % self.description,
                 '> Scope: src/%s.py' % self.name,
                 '> Stack: python/stdlib',
                 '> Highest-Rule: %d' % rules,
                 '> Highest-Proof: %d' % len(proofs), '', '## Rules', '']
        lines += ['- RULE-%d: %s' % (number, self.rules[number - 1])
                  for number in range(1, rules + 1)]
        lines += ['', '## Proof', '']
        lines += ['- PROOF-%d (RULE-%d): %s' % proof for proof in proofs]
        return '\n'.join(lines) + '\n'

    def source_text(self, rules):
        parts = ['"""The %s code."""\n' % self.name]
        for number in range(1, rules + 1):
            parts.append('\n\ndef rule_%d():\n    return %d\n'
                         % (number, number))
        for revision in range(self.code_revisions):
            parts.append('\n\n# Revision %d.\n' % (revision + 1))
        return ''.join(parts)

    def test_texts(self, rules):
        """`{path: text}` of every test file holding a proof of the first
        `rules` rules."""
        files = {}
        for index, (rule, _text) in enumerate(self.proofs):
            if rule > rules:
                continue
            slot = index % self.files
            files.setdefault(slot, []).append((index + 1, rule))
        out = {}
        for slot, proofs in files.items():
            body = ['import importlib.util', 'import os', '', '',
                    'def _load():',
                    '    path = os.path.join(os.path.dirname(__file__), '
                    '"..", "src", "%s.py")' % self.name,
                    '    found = importlib.util.spec_from_file_location('
                    '"%s", path)' % self.name,
                    '    module = importlib.util.module_from_spec(found)',
                    '    found.loader.exec_module(module)',
                    '    return module']
            for proof, rule in proofs:
                body += ['', '', '# purlin: %s PROOF-%d' % (self.name, proof),
                         'def test_proof_%d():' % proof,
                         '    assert _load().rule_%d() == %d' % (rule, rule)]
            out[self.test_path(slot)] = '\n'.join(body) + '\n'
        return out


ANCHOR_LOCAL = ('# Anchor: house_style\n\n'
                '> Description: Rules every project in the repository keeps.\n\n'
                '## Rules\n\n'
                '- RULE-1: No source file holds a tab character\n'
                '- RULE-2: Every source file ends with a newline\n\n'
                '## Proof\n\n'
                '- PROOF-1 (RULE-1): Every source file under the repository '
                'is read; none holds a tab\n'
                '- PROOF-2 (RULE-2): Every source file under the repository '
                'is read; each ends with a newline\n')

ANCHOR_REMOTE = ('# Anchor: shared_policy\n\n'
                 '> Description: A policy every repository of the team '
                 'keeps.\n\n'
                 '## Rules\n\n'
                 '- RULE-1: No source file calls eval\n\n'
                 '## Proof\n\n'
                 '- PROOF-1 (RULE-1): Every source file under the repository '
                 'is read; none calls eval\n')

ANCHOR_TESTS = (
    'import os\n\n\n'
    'def _sources():\n'
    '    for folder, _dirs, files in os.walk("src"):\n'
    '        for name in files:\n'
    '            if name.endswith(".py"):\n'
    '                with open(os.path.join(folder, name)) as handle:\n'
    '                    yield handle.read()\n\n\n'
    '# purlin: house_style PROOF-1\n'
    'def test_no_tab():\n'
    '    assert all("\\t" not in text for text in _sources())\n\n\n'
    '# purlin: house_style PROOF-2\n'
    'def test_ends_with_newline():\n'
    '    assert all(text.endswith("\\n") for text in _sources())\n\n\n'
    '# purlin: shared_policy PROOF-1\n'
    'def test_no_eval():\n'
    '    assert all("ev" + "al(" not in text for text in _sources())\n')


def config(name=None):
    made = {'version': PURLIN_VERSION}
    if name:
        made['name'] = name
    made['tests'] = [suites.pytest_suite()]
    return json.dumps(made, indent=2) + '\n'


def plan(scale, seed=7):
    """`(specs, steps)`: every Spec, and the commits after the first as a
    list of `('spec', spec)` or `('code', spec)`, in order."""
    rng = random.Random(seed)
    n_specs = max(PROJECTS, int(SPECS * scale))
    n_rules = max(n_specs * 2, int(RULES * scale))
    n_proofs = max(n_rules, int(PROOFS * scale))
    n_files = max(n_specs, int(TEST_FILES * scale))
    n_commits = max(n_specs + 2, int(COMMITS * scale))
    n_code = int(CODE_COMMITS * scale)
    projects = [''] + ['services/%s' % name for name in CHILDREN]
    rules = _spread(rng, n_rules, n_specs, 2)
    extra = _spread(rng, n_proofs - n_rules, n_rules, 0)
    files = _spread(rng, n_files, n_specs, 1)
    steps = _spread(rng, n_commits - 1 - n_code, n_specs, 1)
    per_rules = []
    rule_at = 0
    for count in rules:
        per_rules.append([1 + extra[rule_at + k] for k in range(count)])
        rule_at += count
    # No spec has more test files than proofs; the rest go to specs with
    # room, so the count is exact.
    proofs = [sum(per_rule) for per_rule in per_rules]
    files = [min(count, most) for count, most in zip(files, proofs)]
    while sum(files) < n_files:
        index = rng.randrange(n_specs)
        if files[index] < proofs[index]:
            files[index] += 1
    specs = []
    for index in range(n_specs):
        project = projects[index % PROJECTS]
        label = os.path.basename(project) or 'core'
        name = '%s_%s_%d' % (label, NOUNS[index % len(NOUNS)], index)
        specs.append(Spec(rng, project, name,
                          CATEGORIES[index % len(CATEGORIES)], rules[index],
                          per_rules[index], files[index], steps[index]))
    # A spec with fewer rules than commits takes fewer commits; code commits
    # make up the rest, so the history holds `n_commits` commits.
    n_code = n_commits - 1 - sum(len(spec.stages) for spec in specs)
    order = [('spec', spec) for spec in specs
             for _ in range(len(spec.stages))]
    rng.shuffle(order)
    # A spec's first commit comes before its code commits.
    for _ in range(n_code):
        at = rng.randrange(len(order) // 4, len(order))
        order.insert(at, ('code', order[rng.randrange(at)][1]))
    return specs, projects, order


def _blob(stream, path, text):
    data = text.encode('utf-8')
    stream.write(b'M 100644 inline %s\ndata %d\n' % (path.encode('utf-8'),
                                                     len(data)))
    stream.write(data + b'\n')


def _commit(stream, number, message, files):
    when = START + number * STEP
    stream.write(b'commit refs/heads/main\n')
    stream.write(b'committer %s %d +0000\n' % (AUTHOR.encode(), when))
    data = message.encode('utf-8')
    stream.write(b'data %d\n%s\n' % (len(data), data))
    for path, text in files:
        _blob(stream, path, text)
    stream.write(b'\n')


def history(repo, specs, projects, order, anchor_source, anchor_pin):
    """Write every commit into `repo` with `git fast-import`."""
    proc = subprocess.Popen(['git', 'fast-import', '--quiet'], cwd=repo,
                            stdin=subprocess.PIPE)
    stream = proc.stdin
    first = [('.gitignore', GITIGNORE),
             (suites.AGENT_RULES, suites.agent_rules())]
    for project in projects:
        prefix = project + '/' if project else ''
        first.append((prefix + '.purlin/config.json',
                      config(os.path.basename(project) or None)))
    first.append(('specs/_anchors/house_style.md', ANCHOR_LOCAL))
    first.append(('specs/_anchors/shared_policy.md', ANCHOR_REMOTE.replace(
        '\n\n## Rules', '\n> Source: %s specs/shared_policy.md\n'
        '> Pinned: %s\n\n## Rules' % (anchor_source, anchor_pin), 1)))
    first.append(('tests/test_anchors.py', ANCHOR_TESTS))
    _commit(stream, 0, 'chore: the repository of projects', first)
    stage = {id(spec): 0 for spec in specs}
    for number, (kind, spec) in enumerate(order, 1):
        if kind == 'spec':
            at = stage[id(spec)]
            rules = spec.stages[at]
            stage[id(spec)] = at + 1
            files = [(spec.spec_path(), spec.spec_text(rules)),
                     (spec.source_path(), spec.source_text(rules))]
            files += sorted(spec.test_texts(rules).items())
            message = 'feat(%s): rules to RULE-%d' % (spec.name, rules)
        else:
            rules = spec.stages[stage[id(spec)] - 1]
            spec.code_revisions += 1
            files = [(spec.source_path(), spec.source_text(rules))]
            message = 'refactor(%s): revision %d' % (spec.name,
                                                     spec.code_revisions)
        _commit(stream, number, message, files)
    stream.close()
    if proc.wait() != 0:
        raise SystemExit('git fast-import failed')


# A fixed time for the commits written with `git commit`, so the anchor
# repository's sha is the same in every build.
DATES = {'GIT_AUTHOR_DATE': '2026-01-01T00:00:00Z',
         'GIT_COMMITTER_DATE': '2026-01-01T00:00:00Z'}


def _git(cwd, *args):
    done = subprocess.run(['git', '-c', 'user.name=Quinn', '-c',
                           'user.email=quinn@example.com', '-c',
                           'commit.gpgsign=false'] + list(args), cwd=cwd,
                          capture_output=True, text=True, encoding='utf-8',
                          env=dict(os.environ, **DATES))
    if done.returncode != 0:
        raise SystemExit('git %s: %s' % (' '.join(args), done.stderr))
    return done.stdout.strip()


def anchor_repository(path):
    """A bare repository holding `specs/shared_policy.md`; its HEAD sha."""
    work = path + '.work'
    os.makedirs(os.path.join(work, 'specs'), exist_ok=True)
    _git(work, 'init', '-q', '-b', 'main')
    with open(os.path.join(work, 'specs', 'shared_policy.md'), 'w',
              encoding='utf-8', newline='\n') as handle:
        handle.write(ANCHOR_REMOTE)
    _git(work, 'add', '-A')
    _git(work, 'commit', '-q', '-m', 'feat: the shared policy')
    _git(os.path.dirname(path), 'clone', '-q', '--bare', work, path)
    sha = _git(path, 'rev-parse', 'HEAD')
    subprocess.run(['rm', '-rf', work], check=True)
    return sha


def build(out, scale=1.0, evidence=True):
    """Write `out/repo` and `out/anchors.git`; the repository's path."""
    out = os.path.abspath(out)
    repo = os.path.join(out, 'repo')
    if os.path.exists(repo):
        raise SystemExit('%s exists. Remove it or name another folder.' % repo)
    os.makedirs(repo)
    bare = os.path.join(out, 'anchors.git')
    pin = anchor_repository(bare)
    specs, projects, order = plan(scale)
    _git(repo, 'init', '-q', '-b', 'main')
    for key, value in (('user.name', 'Quinn'),
                       ('user.email', 'quinn@example.com'),
                       ('commit.gpgsign', 'false')):
        _git(repo, 'config', key, value)
    # The anchor's source is named from the repository's folder, so the
    # spec's text, and its fingerprint, are the same wherever it is built.
    history(repo, specs, projects, order, '../anchors.git', pin)
    _git(repo, 'reset', '-q', '--hard', 'main')
    # What `purlin:init` writes in each project and commits: the ignore
    # block and the evidence folder's README.
    done = subprocess.run(
        [sys.executable, SCAFFOLD, '--update', '--yes', '--all-projects',
         '--project-root', repo],
        capture_output=True, text=True, encoding='utf-8', cwd=repo)
    if done.returncode != 0:
        sys.stderr.write(done.stdout[-4000:] + done.stderr[-4000:])
        raise SystemExit('purlin:init --update exited %d' % done.returncode)
    if evidence:
        done = subprocess.run(
            [sys.executable, RUN_SCRIPT, '--all', '--test', '--all-projects',
             '--commit', '--project-root', repo],
            capture_output=True, text=True, encoding='utf-8', cwd=repo)
        if done.returncode != 0:
            sys.stdout.write(done.stdout[-4000:])
            sys.stderr.write(done.stderr[-4000:])
            raise SystemExit('the evidence run exited %d' % done.returncode)
    return repo


def describe(repo):
    """One line counting what `repo` holds."""
    files = _git(repo, 'ls-files').splitlines()
    specs = [path for path in files if '/specs/' in '/' + path
             and path.endswith('.md') and '_anchors' not in path]
    size = sum(os.path.getsize(os.path.join(repo, path)) for path in specs)
    rules = proofs = 0
    for path in specs:
        with open(os.path.join(repo, path), encoding='utf-8') as handle:
            for line in handle:
                rules += line.startswith('- RULE-')
                proofs += line.startswith('- PROOF-')
    tests = [path for path in files if '/tests/test_' in '/' + path]
    commits = _git(repo, 'rev-list', '--count', 'HEAD')
    configs = [path for path in files if path.endswith('.purlin/config.json')]
    return ('%d projects, %d specs, %d rules, %d proofs, %d test files, '
            '%.1f MB of specs, %s commits.'
            % (len(configs), len(specs), rules, proofs, len(tests),
               size / 1e6, commits))


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='Write a repository of the large shape.')
    parser.add_argument('out', help='the folder to write repo/ and '
                        'anchors.git/ into')
    parser.add_argument('--scale', type=float, default=1.0)
    parser.add_argument('--no-evidence', action='store_true')
    args = parser.parse_args(argv)
    repo = build(args.out, args.scale, not args.no_evidence)
    print(repo)
    print(describe(repo))


if __name__ == '__main__':
    main()
