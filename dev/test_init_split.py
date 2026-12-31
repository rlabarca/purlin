"""Behavioural proofs for `purlin:init --split <folder>`.

Every case builds a throwaway git project, runs `scripts/init/scaffold.py
--split` as `purlin:init` reaches it, as a subprocess, and reads what is on
disk, in the index and in the history afterwards. The project:

    .purlin/config.json        a pytest suite over tests/ and the folder's tests/
    specs/vision/detect.md     scoped components/vision/src/detect.py
    specs/main/main.md         scoped src/main.py
    specs/_anchors/security.md an anchor
    specs/misc/loose.md        no > Scope: line
    components/vision/src/detect.py, src/main.py, libs/common/c.py
    tests/test_detect.py       cites detect
    tests/test_main.py         cites main

Each case adds what it needs to that, commits, and splits.
"""

import json
import os
import subprocess
import sys

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
SCAFFOLD = os.path.join(ROOT, 'scripts', 'init', 'scaffold.py')
STATUS = os.path.join(ROOT, 'scripts', 'run', 'purlin_status.py')
VERSION = open(os.path.join(ROOT, 'VERSION'), encoding='utf-8').read().strip()
README = open(os.path.join(ROOT, 'templates', 'evidence-readme.md'),
              'rb').read()

FOLDER = 'components/vision'
SUBJECT = 'chore(init): split components/vision into project vision'
IDENTITY = ['-c', 'user.name=Quinn', '-c', 'user.email=quinn@example.com',
            '-c', 'commit.gpgsign=false']


def spec(name, scope, anchor=False):
    head = '# Anchor: %s\n\n' % name if anchor else '# Feature: %s\n\n' % name
    if scope is not None:
        head += '> Scope: %s\n' % scope
    return (head + '> Description: what %s does.\n\n## Rules\n\n'
            '- RULE-1: %s does its one thing\n\n## Proof\n\n'
            '- PROOF-1 (RULE-1): %s is run; it does its one thing\n'
            % (name, name, name))


def marked(*features):
    lines = []
    for index, feature in enumerate(features):
        lines += ['# purlin: %s PROOF-1' % feature,
                  'def test_%d():' % index, '    assert True', '']
    return '\n'.join(lines)


class Project(object):

    def __init__(self, root):
        self.root = str(root)

    def write(self, rel, text):
        path = os.path.join(self.root, *rel.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='') as handle:
            handle.write(text)

    def read(self, rel):
        with open(os.path.join(self.root, *rel.split('/')), 'rb') as handle:
            return handle.read()

    def exists(self, rel):
        return os.path.lexists(os.path.join(self.root, *rel.split('/')))

    def git(self, *args):
        done = subprocess.run(['git'] + IDENTITY + list(args), cwd=self.root,
                              capture_output=True, encoding='utf-8')
        assert done.returncode == 0, done.stderr
        return done.stdout

    def commit(self, message='work'):
        self.git('add', '-A')
        self.git('commit', '-q', '-m', message)

    def head(self):
        return self.git('rev-parse', 'HEAD').strip()

    def porcelain(self):
        return self.git('status', '--porcelain', '--untracked-files=all')

    def tree(self):
        """Every file outside `.git/`, with its bytes."""
        found = {}
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [d for d in dirnames if d != '.git']
            for name in filenames:
                path = os.path.join(dirpath, name)
                rel = os.path.relpath(path, self.root).replace(os.sep, '/')
                with open(path, 'rb') as handle:
                    found[rel] = handle.read()
        return found

    def split(self, *args, folder=FOLDER):
        env = dict(os.environ)
        env.update({'GIT_AUTHOR_NAME': 'Quinn', 'GIT_COMMITTER_NAME': 'Quinn',
                    'GIT_AUTHOR_EMAIL': 'quinn@example.com',
                    'GIT_COMMITTER_EMAIL': 'quinn@example.com'})
        done = subprocess.run(
            [sys.executable, SCAFFOLD, '--project-root', self.root,
             '--split', folder] + list(args),
            capture_output=True, encoding='utf-8', env=env,
            stdin=subprocess.DEVNULL, timeout=300)
        return done.returncode, done.stdout, done.stderr

    def changed(self, rev='HEAD'):
        """`git show --name-status` of one commit, as `(status, paths)`."""
        out = self.git('show', '--format=', '--name-status', '-M', rev)
        return [tuple(line.split('\t')) for line in out.splitlines() if line]


@pytest.fixture
def project(tmp_path):
    root = tmp_path / 'repo'
    root.mkdir()
    made = Project(root)
    made.git('init', '-q', '.')
    made.git('config', 'commit.gpgsign', 'false')
    made.write('.purlin/config.json', json.dumps({
        'version': VERSION,
        'tests': [{'name': 'pytest',
                   'run': 'python3 -m pytest {files} --junitxml={report}',
                   'report': '.purlin/runtime/reports/pytest.xml',
                   'format': 'junit',
                   'files': ['tests/test_*.py',
                             'components/vision/tests/test_*.py']}]},
        indent=2) + '\n')
    made.write('specs/vision/detect.md',
               spec('detect', 'components/vision/src/detect.py'))
    made.write('specs/main/main.md', spec('main', 'src/main.py'))
    made.write('specs/_anchors/security.md', spec('security', None, True))
    made.write('specs/misc/loose.md', spec('loose', None))
    made.write('components/vision/src/detect.py', 'x = 1\n')
    made.write('src/main.py', 'x = 1\n')
    made.write('libs/common/c.py', 'x = 1\n')
    made.write('tests/test_detect.py', marked('detect'))
    made.write('tests/test_main.py', marked('main'))
    made.commit('init')
    return made


# ---------------------------------------------------------------------------
# The dry run
# ---------------------------------------------------------------------------

class TestTheDryRun:

    # purlin: split PROOF-1
    def test_the_dry_run_prints_the_moves_and_changes_nothing(self, project):
        head, tree = project.head(), project.tree()
        code, out, err = project.split()
        assert code == 0, err
        assert ('specs/vision/detect.md → '
                'components/vision/specs/vision/detect.md') in out
        assert project.porcelain() == ''
        assert project.head() == head
        assert project.tree() == tree

    # purlin: split PROOF-2
    def test_the_dry_run_names_the_test_moves_and_makes_none(self, project):
        tree = project.tree()
        code, out, err = project.split('--move-tests', 'tests/*.py')
        assert code == 0, err
        assert ('tests/test_detect.py → '
                'components/vision/tests/test_detect.py') in out
        # A test citing only a spec that stays is no candidate at all.
        assert 'tests/test_main.py →' not in out
        assert project.tree() == tree
        assert project.porcelain() == ''


# ---------------------------------------------------------------------------
# The one commit
# ---------------------------------------------------------------------------

class TestTheCommit:

    # purlin: split PROOF-3
    def test_apply_makes_one_commit_and_leaves_the_tree_clean(self, project):
        before = project.head()
        code, out, err = project.split('--apply')
        assert code == 0, err
        assert project.git('rev-parse', 'HEAD~1').strip() == before
        assert project.git('log', '-1', '--format=%s').strip() == SUBJECT
        assert project.git('rev-list', '--count', before + '..HEAD') \
            .strip() == '1'
        assert project.porcelain() == ''

    # purlin: split PROOF-4
    def test_the_commit_holds_exactly_the_split(self, project):
        code, _out, err = project.split('--apply')
        assert code == 0, err
        # A rename's similarity score aside: the spec changed one line.
        changed = sorted((entry[0][0],) + entry[1:]
                         for entry in project.changed())
        assert changed == sorted([
            ('A', 'components/vision/.gitignore'),
            ('A', 'components/vision/.purlin/config.json'),
            ('A', 'components/vision/.purlin/evidence/README.md'),
            ('R', 'specs/vision/detect.md',
             'components/vision/specs/vision/detect.md')])

    # purlin: split PROOF-4
    def test_a_refused_split_adds_no_commit(self, project):
        before = project.head()
        project.write('src/main.py', 'x = 2\n')
        code, _out, _err = project.split('--apply')
        assert code == 1
        assert project.head() == before

    # purlin: split PROOF-4
    def test_an_untracked_file_alone_refuses_and_adds_no_commit(
            self, project):
        before = project.head()
        project.write('src/new_untracked.py', 'y = 1\n')
        assert project.porcelain() == '?? src/new_untracked.py\n'
        code, out, err = project.split('--apply')
        assert code == 1, out + err
        assert 'uncommitted changes' in err, err
        assert project.head() == before
        assert project.git('rev-list', '--count', before + '..HEAD') \
            .strip() == '0'


# ---------------------------------------------------------------------------
# The child's setup
# ---------------------------------------------------------------------------

class TestTheChild:

    # purlin: split PROOF-5
    def test_the_child_config_names_the_folder(self, project):
        code, _out, err = project.split('--apply')
        assert code == 0, err
        config = json.loads(project.read(FOLDER + '/.purlin/config.json'))
        assert sorted(config) == ['name', 'tests', 'version']
        assert config['name'] == 'vision'
        assert config['version'] == VERSION
        assert project.read(FOLDER + '/.purlin/evidence/README.md') == README

    # purlin: split PROOF-6
    def test_the_child_is_a_project_holding_the_spec(self, project):
        code, _out, err = project.split('--apply')
        assert code == 0, err
        assert '.purlin/runtime/' in project.read(
            FOLDER + '/.gitignore').decode('utf-8')
        assert os.path.isdir(os.path.join(project.root, 'components',
                                          'vision', 'specs'))
        done = subprocess.run(
            [sys.executable, STATUS, '--project-root',
             os.path.join(project.root, 'components', 'vision')],
            capture_output=True, encoding='utf-8', timeout=300)
        assert 'detect' in done.stdout, done.stdout + done.stderr
        assert 'main' not in done.stdout.split()


# ---------------------------------------------------------------------------
# The specs
# ---------------------------------------------------------------------------

class TestTheSpecs:

    # purlin: split PROOF-7
    def test_a_spec_inside_moves_with_its_scope_rewritten(self, project):
        project.write('specs/vision/detect.md', spec(
            'detect', 'components/vision/src/detect.py, '
                      'components/vision/lib/**'))
        project.commit()
        old = project.read('specs/vision/detect.md').decode('utf-8')
        code, out, err = project.split('--apply')
        assert code == 0, err
        new_path = FOLDER + '/specs/vision/detect.md'
        assert project.exists(new_path)
        assert not project.exists('specs/vision/detect.md')
        new = project.read(new_path).decode('utf-8')
        assert '> Scope: src/detect.py, lib/**\n' in new
        old_lines, new_lines = old.splitlines(), new.splitlines()
        assert len(old_lines) == len(new_lines)
        differ = [index for index, (a, b) in
                  enumerate(zip(old_lines, new_lines)) if a != b]
        assert [old_lines[index] for index in differ] == [
            '> Scope: components/vision/src/detect.py, '
            'components/vision/lib/**']

    # purlin: split PROOF-8
    def test_each_spec_moves_once_to_its_category(self, project):
        project.write('specs/a/b/calibrate.md', spec(
            'calibrate', 'components/vision/src/calibrate.py'))
        project.commit()
        code, _out, err = project.split('--apply')
        assert code == 0, err
        files = project.git('ls-files').split()
        assert FOLDER + '/specs/vision/detect.md' in files
        assert FOLDER + '/specs/a/b/calibrate.md' in files
        for name in ('detect.md', 'calibrate.md'):
            assert [path for path in files
                    if path.endswith('/' + name)] != []
            assert len([path for path in files
                        if path.endswith('/' + name)]) == 1, files
        assert not project.exists('specs/vision/detect.md')
        assert not project.exists('specs/a/b/calibrate.md')

    # purlin: split PROOF-9
    def test_the_folder_itself_becomes_everything(self, project):
        project.write('specs/vision/whole.md',
                      spec('whole', 'components/vision/'))
        project.write('specs/vision/near.md',
                      spec('near', 'components/visionary/x.py'))
        project.commit()
        code, _out, err = project.split('--apply')
        assert code == 0, err
        assert '> Scope: **\n' in project.read(
            FOLDER + '/specs/vision/whole.md').decode('utf-8')
        assert project.exists('specs/vision/near.md')
        assert not project.exists(FOLDER + '/specs/vision/near.md')

    # purlin: split PROOF-10
    def test_a_straddling_spec_is_listed_and_stays(self, project):
        project.write('specs/vision/frames.md', spec(
            'frames', 'components/vision/src/frames.py, libs/common/**'))
        project.commit()
        before = project.read('specs/vision/frames.md')
        code, out, err = project.split()
        assert code == 0, err
        line = [line for line in out.splitlines()
                if line.strip().startswith('specs/vision/frames.md')]
        assert line and 'libs/common/** outside' in line[0], out
        code, _out, err = project.split('--apply')
        assert code == 0, err
        assert project.read('specs/vision/frames.md') == before
        assert not project.exists(FOLDER + '/specs/vision/frames.md')

    # purlin: split PROOF-11
    def test_include_moves_it_with_shared_paths(self, project):
        project.write('specs/vision/frames.md', spec(
            'frames', 'components/vision/src/frames.py, libs/common/**'))
        project.commit()
        code, _out, err = project.split('--apply', '--include', 'frames')
        assert code == 0, err
        assert not project.exists('specs/vision/frames.md')
        assert '> Scope: src/frames.py, /libs/common/**\n' in project.read(
            FOLDER + '/specs/vision/frames.md').decode('utf-8')

    # purlin: split PROOF-12
    def test_a_spec_reaching_another_project_is_refused(self, project):
        project.write('components/other/.purlin/config.json',
                      json.dumps({'version': VERSION, 'tests': []}))
        project.write('components/other/x.py', 'x = 1\n')
        project.write('specs/vision/cross.md', spec(
            'cross', 'components/vision/src/a.py, components/other/x.py'))
        project.commit()
        before = project.read('specs/vision/cross.md')
        code, out, err = project.split('--apply', '--include', 'cross')
        assert code == 0, err
        assert ('cross: scope reaches into the project at components/other.'
                in out), out
        assert project.read('specs/vision/cross.md') == before
        assert not project.exists(FOLDER + '/specs/vision/cross.md')

    # purlin: split PROOF-13
    def test_anchors_loose_and_outside_specs_stay(self, project):
        kept = {rel: project.read(rel) for rel in (
            'specs/_anchors/security.md', 'specs/misc/loose.md',
            'specs/main/main.md')}
        code, _out, err = project.split('--apply')
        assert code == 0, err
        for rel, data in kept.items():
            assert project.read(rel) == data, rel
        assert not project.exists(FOLDER + '/specs/_anchors')
        assert not project.exists(FOLDER + '/specs/misc')
        assert not project.exists(FOLDER + '/specs/main')


# ---------------------------------------------------------------------------
# The tests
# ---------------------------------------------------------------------------

class TestTheTests:

    # purlin: split PROOF-14
    def test_a_test_inside_stays_in_place(self, project):
        project.write(FOLDER + '/tests/test_inside.py', marked('detect'))
        project.commit()
        data = project.read(FOLDER + '/tests/test_inside.py')
        code, out, err = project.split()
        assert code == 0, err
        lines = out.splitlines()
        at = lines.index('Tests that move with the folder: 1 file.')
        assert lines[at + 1] == '  ' + FOLDER + '/tests/test_inside.py'
        code, _out, err = project.split('--apply')
        assert code == 0, err
        assert project.read(FOLDER + '/tests/test_inside.py') == data

    # purlin: split PROOF-15
    def test_a_test_inside_citing_a_spec_that_stays_is_named(self, project):
        project.write(FOLDER + '/tests/test_mixed.py', marked('main'))
        project.commit()
        code, out, err = project.split()
        assert code == 0, err
        assert ('  %s/tests/test_mixed.py cites main, which does not move.'
                % FOLDER) in out, out

    # purlin: split PROOF-16
    def test_tests_outside_are_listed_with_their_specs(self, project):
        code, out, err = project.split()
        assert code == 0, err
        lines = out.splitlines()
        at = lines.index('  tests/test_detect.py: detect')
        assert lines[at + 1] == ('  move these into components/vision, or '
                                 'keep them as root integration tests')
        assert not any(line.startswith('  tests/test_main.py')
                       for line in lines)

    # purlin: split PROOF-17
    def test_move_tests_moves_the_matched_files_alone(self, project):
        project.write('tests/test_other.py', marked('detect'))
        project.commit()
        data = project.read('tests/test_detect.py')
        other = project.read('tests/test_other.py')
        code, _out, err = project.split('--apply', '--move-tests',
                                        'tests/test_detect*.py')
        assert code == 0, err
        assert project.read(FOLDER + '/tests/test_detect.py') == data
        assert not project.exists('tests/test_detect.py')
        assert project.read('tests/test_other.py') == other
        assert ('R100', 'tests/test_detect.py',
                FOLDER + '/tests/test_detect.py') in project.changed()


# ---------------------------------------------------------------------------
# The child's tests setting
# ---------------------------------------------------------------------------

class TestTheTestsSetting:

    # purlin: split PROOF-18
    def test_the_setting_is_rewritten_from_the_parent(self, project):
        config = json.loads(project.read('.purlin/config.json'))
        config['tests'] = [config['tests'][0],
                           {'name': 'shell', 'run': 'bash {files}',
                            'report': None, 'format': 'exit',
                            'files': ['scripts/*.test.sh']}]
        config['tests'][0]['files'] = ['tests/test_*.py']
        project.write('.purlin/config.json', json.dumps(config, indent=2))
        project.commit()
        code, out, err = project.split('--apply', '--move-tests',
                                       'tests/test_detect.py')
        assert code == 0, err
        child = json.loads(project.read(FOLDER + '/.purlin/config.json'))
        assert len(child['tests']) == 1, child
        entry = child['tests'][0]
        assert entry['name'] == 'pytest'
        assert entry['files'] == ['tests/test_*.py']
        assert entry['run'] == config['tests'][0]['run']
        assert 'cwd' not in entry

    # purlin: split PROOF-19
    def test_a_folder_glob_is_rewritten_and_a_workspace_gets_cwd(
            self, project):
        config = json.loads(project.read('.purlin/config.json'))
        config['tests'][0]['files'] = ['components/vision/test/*_test.py']
        project.write('.purlin/config.json', json.dumps(config, indent=2))
        project.write('pytest.ini', '[pytest]\n')
        project.write(FOLDER + '/test/detect_test.py', marked('detect'))
        project.commit()
        code, out, err = project.split('--apply')
        assert code == 0, err
        entry = json.loads(project.read(
            FOLDER + '/.purlin/config.json'))['tests'][0]
        assert entry['files'] == ['test/*_test.py']
        assert entry['cwd'] == '.'


# ---------------------------------------------------------------------------
# Evidence, and the last line
# ---------------------------------------------------------------------------

class TestTheEvidence:

    # purlin: split PROOF-20
    def test_evidence_stays_and_the_run_is_named(self, project):
        project.write('.purlin/evidence/local/detect.json', '{"a": 1}\n')
        project.commit()
        data = project.read('.purlin/evidence/local/detect.json')
        code, out, err = project.split('--apply')
        assert code == 0, err
        assert project.read('.purlin/evidence/local/detect.json') == data
        assert not project.exists(FOLDER + '/.purlin/evidence/local')
        # The last line printed is the run, with nothing after it.
        assert out.endswith('\nRun purlin:test --all --project vision.\n'), \
            repr(out[-80:])
        assert out.splitlines()[-1] == \
            'Run purlin:test --all --project vision.'
        assert out.splitlines()[-2] == (
            'The results recorded for the specs that moved stay here and do '
            'not count in vision. The next run here removes them.')


# ---------------------------------------------------------------------------
# The refusals
# ---------------------------------------------------------------------------

class TestTheRefusals:

    # purlin: split PROOF-21
    @pytest.mark.parametrize('folder, why', [
        ('../elsewhere', 'not inside the project'),
        ('.', 'holds the project itself'),
        (FOLDER, 'already a project'),
    ])
    def test_a_folder_that_cannot_be_split(self, project, folder, why):
        os.makedirs(os.path.join(project.root, '..', 'elsewhere'),
                    exist_ok=True)
        if why == 'already a project':
            project.write(FOLDER + '/.purlin/config.json', '{"tests": []}\n')
            project.commit()
        head, tree = project.head(), project.tree()
        code, out, err = project.split('--apply', folder=folder)
        assert code == 1, out + err
        assert why in err, err
        assert project.head() == head
        assert project.tree() == tree

    # purlin: split PROOF-22
    def test_uncommitted_changes_are_refused(self, project):
        project.write('src/main.py', 'x = 2\n')
        head, tree = project.head(), project.tree()
        porcelain = project.porcelain()
        code, out, err = project.split('--apply')
        assert code == 1
        assert 'uncommitted changes' in err, err
        assert project.head() == head
        assert project.tree() == tree
        assert project.porcelain() == porcelain

    # purlin: split PROOF-23
    def test_a_folder_inside_another_project_is_refused(self, project):
        project.write('components/b/.purlin/config.json', '{"tests": []}\n')
        project.write('components/b/sub/x.py', 'x = 1\n')
        project.commit()
        code, out, err = project.split('--apply', folder='components/b/sub')
        assert code == 1
        message = ('components/b/sub: in the project at components/b. '
                   'Run purlin:init --split there, with --project-root '
                   'components/b.')
        assert message in err, err
        assert 'in the project at components/b/sub' not in err, err

    # purlin: split PROOF-24
    def test_two_tests_landing_on_one_path_are_refused(self, project):
        project.write('tests/a/test_x.py', marked('detect'))
        project.write('tests/b/test_x.py', marked('detect'))
        config = json.loads(project.read('.purlin/config.json'))
        config['tests'][0]['files'].append('tests/**/test_*.py')
        project.write('.purlin/config.json', json.dumps(config, indent=2))
        project.commit()
        head, tree = project.head(), project.tree()
        code, out, err = project.split('--apply', '--move-tests', 'tests/**')
        assert code == 1, out + err
        assert '%s/tests/test_x.py: wanted by tests/a/test_x.py, ' \
            'tests/b/test_x.py' % FOLDER in err, err
        assert project.head() == head
        assert project.tree() == tree

    # purlin: split PROOF-25
    def test_a_tracked_dashboard_page_in_the_folder_stops_apply(self, project):
        project.write(FOLDER + '/purlin-report.html', '<html>ours</html>\n')
        project.commit()
        code, out, err = project.split()
        assert code == 0, err
        lines = out.splitlines()
        at = lines.index('These stop --apply:')
        assert lines[at + 1].startswith('  %s/purlin-report.html: tracked'
                                        % FOLDER), out
        head, tree = project.head(), project.tree()
        code, out, err = project.split('--apply')
        assert code == 1, out + err
        assert '%s/purlin-report.html: tracked' % FOLDER in err, err
        assert project.head() == head
        assert project.tree() == tree

    # purlin: split PROOF-26
    def test_a_move_onto_a_file_already_there_is_refused(self, project):
        project.write(FOLDER + '/specs/vision/detect.md', spec('detect', 'x'))
        project.commit()
        before = project.read('specs/vision/detect.md')
        head = project.head()
        code, out, err = project.split('--apply')
        assert code == 1, out + err
        assert '%s/specs/vision/detect.md: already there' % FOLDER in err, err
        assert project.read('specs/vision/detect.md') == before
        assert project.head() == head


# ---------------------------------------------------------------------------
# The child's name
# ---------------------------------------------------------------------------

class TestTheName:

    # purlin: split PROOF-27
    def test_name_names_the_child_in_config_subject_and_tail(self, project):
        code, out, err = project.split('--apply', '--name', 'eyes')
        assert code == 0, err
        config = json.loads(project.read(FOLDER + '/.purlin/config.json'))
        assert config['name'] == 'eyes'
        assert project.git('log', '-1', '--format=%s').strip() == (
            'chore(init): split components/vision into project eyes')
        assert out.rstrip('\n').splitlines()[-1] == \
            'Run purlin:test --all --project eyes.'

    # purlin: split PROOF-29
    def test_a_child_split_opens_its_subject_on_its_name(self, project):
        config = json.loads(project.read('.purlin/config.json'))
        config['name'] = 'app'
        project.write('.purlin/config.json', json.dumps(config, indent=2)
                      + '\n')
        project.commit('app: chore: a name')
        code, out, err = project.split('--apply')
        assert code == 0, err
        subject = 'app: ' + SUBJECT
        assert project.git('log', '-1', '--format=%s').strip() == subject
        sha = project.git('rev-parse', '--short=7', 'HEAD').strip()
        assert 'Committed %s, %s.' % (sha, subject) in out.splitlines(), out

    # purlin: split PROOF-28
    def test_a_name_a_config_cannot_hold_is_refused(self, project):
        head, tree = project.head(), project.tree()
        code, out, err = project.split('--apply', '--name', 'bad/name')
        assert code == 2, out + err
        assert 'bad/name' in err, err
        assert project.head() == head
        assert project.tree() == tree
        assert project.porcelain() == ''
