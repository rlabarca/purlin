"""Tests for signing a tree of projects in one repository.

Every fixture is a throwaway repository `sign_project.Tree` writes: a root
project, `alpha` at `components/a`, its child `sub` at `components/a/sub`,
and `beta` at `components/b`, each with both rules passing, an audit and a
`VERSION` of its own. Every key is a throwaway one in that repository's own
`.git`.

What each group holds:

*tags*        the tag each project writes, and the tags each reads as its own
*subjects*    the child's name opening its sign-off commit
*the walk*    `--show`, the question asked of each project below, `--answers`
*the check*   `--check` over a folder
*moving*      a moved child keeping its sign-off
*the package* `projects`, schema 4 still checked
*strict*      the root refused while a child is not signed at its code
*staleness*   a commit in a child, a sibling or the records alone
"""

import json
import os
import re
import sys

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
for _path in (os.path.join(ROOT, 'scripts', 'mcp'),
              os.path.join(ROOT, 'scripts', 'review'),
              os.path.join(ROOT, 'scripts', 'export'), DEV):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import package as package_module  # noqa: E402
import sign as sign_module  # noqa: E402
from purlin import facts as purlin_facts  # noqa: E402
from purlin import signatures as purlin_signatures  # noqa: E402
from purlin.evidence import host_os  # noqa: E402
from sign_project import (SPEC, Project, Tree, _Out, commit_all,  # noqa: E402
                          git, sign_answers, signing_key, signing_project,
                          write)

EMAIL = 'jane@acme.com'
VERSION = '1.0.0'
PACKAGE = '.purlin/evidence/package/%s.json' % VERSION
ANSWERS = '.purlin/runtime/signoff-answers.json'
MATCHES = 'The package matches its fingerprint.'
NOT_SIGNED_HERE = ('No sign-off: the project at %s is not signed at this '
                   'code. Run purlin:sign --project %s.')


def sign(folder, projects=(), email=EMAIL, version=None):
    """`sign.py --answers` in `folder`, `yes` to each project below named.
    `(exit, lines)`."""
    path = os.path.join(folder, *ANSWERS.split('/'))
    write(path, json.dumps(sign_answers(email, projects)))
    out = _Out()
    code = sign_module.walk_with_answers(folder, path, version, out=out)
    return code, out.text().splitlines()


def walked(folder, answers):
    """The walk in `folder`, answered by `answers` in order, input ending
    after them. `(exit, lines, questions)`."""
    left, asked, out = list(answers), [], _Out()

    def ask(_kind, _key, prompt):
        asked.append(prompt)
        return left.pop(0) if left else None
    code = sign_module.walk(folder, None, ask=ask, out=out)
    return code, out.text().splitlines(), asked


def tags(root):
    return git(root, 'tag', '--list').stdout.split()


def tag_commit(root, tag):
    return git(root, 'rev-parse', '%s^{commit}' % tag).stdout.strip()


def subjects(root, count):
    return git(root, 'log', '-n', str(count), '--format=%s').stdout.splitlines()


def fact(folder):
    return purlin_facts.signoff_fact(folder)


def read_package(folder):
    with open(os.path.join(folder, *PACKAGE.split('/')), 'rb') as handle:
        return json.loads(handle.read().decode('utf-8'))


def sign_all(tree):
    """Sign `beta`, then the root, walking `sub` and `alpha` first."""
    code, lines = sign(tree.folder('beta'))
    assert code == 0, lines
    code, lines = sign(tree.root, projects=('sub', 'alpha'))
    assert code == 0, lines
    return lines


@pytest.fixture
def tree():
    made = Tree()
    yield made
    made.close()


@pytest.fixture(scope='module')
def signed():
    """A tree with `beta` signed alone, then the root signed through
    `--answers`, which walks `sub` and `alpha` first. `signed.lines` is what
    the root's walk printed."""
    made = Tree()
    made.lines = sign_all(made)
    yield made
    made.close()


# ---------------------------------------------------------------------------
# Tags
# ---------------------------------------------------------------------------

class TestTags:

    # purlin: signatures PROOF-320
    def test_root_and_child_sign_one_version_without_collision(self, signed):
        held = tags(signed.root)
        assert 'signed/alpha/1.0.0' in held and 'signed/1.0.0' in held
        alpha_at = tag_commit(signed.root, 'signed/alpha/1.0.0')
        root_at = tag_commit(signed.root, 'signed/1.0.0')
        assert alpha_at != root_at
        assert fact(signed.folder('alpha'))['word'] == 'signed 1.0.0 at %s' % alpha_at[:7]
        assert fact(signed.root)['word'] == 'signed 1.0.0 at %s' % root_at[:7]
        assert fact(signed.root)['warnings'] == []

    # purlin: signatures PROOF-321
    def test_a_child_with_no_name_signs_under_its_path(self):
        made = Tree(version='0.1.0', names=False)
        try:
            code, lines = sign(made.folder('beta'))
            assert code == 0, lines
            assert tags(made.root) == ['signed/components/b/0.1.0']
            assert 'Tagged signed/components/b/0.1.0 at' in ' '.join(lines)
        finally:
            made.close()

    # purlin: signatures PROOF-322
    def test_a_named_project_with_no_parent_signs_under_its_name(self):
        made = Project(config={'name': 'alpha'})
        try:
            write(os.path.join(made.root, 'VERSION'), VERSION + '\n')
            commit_all(made.root, 'chore: the version')
            made.evidence(commit_it=False, source='ci')
            made.audit('RULE-1')
            made.audit('RULE-2')
            commit_all(made.root)
            signing_key(made.root, EMAIL)
            code, lines = sign(made.root)
            assert code == 0, lines
            assert tags(made.root) == ['signed/alpha/1.0.0']
        finally:
            made.close()

    # purlin: signatures PROOF-323
    def test_the_root_never_reads_a_childs_tag(self, tree):
        code, lines = sign(tree.folder('alpha'), projects=('sub',))
        assert code == 0, lines
        assert 'signed/alpha/1.0.0' in tags(tree.root)
        assert fact(tree.root)['word'] == 'not signed'
        assert fact(tree.root)['warnings'] == []

    # purlin: signatures PROOF-324
    def test_a_child_never_reads_the_roots_or_a_siblings_tag(self, tree):
        git(tree.root, 'tag', 'signed/1.0.0')
        git(tree.root, 'tag', 'signed/beta/1.0.0')
        found = fact(tree.folder('alpha'))
        assert found['word'] == 'not signed'
        assert found['warnings'] == []
        # The root does read its own: the tag holds no package, and says so.
        assert fact(tree.root)['warnings'] == [
            'signed/1.0.0: tag with no sign-off. Its commit holds no evidence '
            'package for 1.0.0. Run git tag -d signed/1.0.0.']

    # purlin: signatures PROOF-325
    def test_a_child_named_by_its_path_skips_its_childs_tag(self):
        made = Tree(names=False)
        try:
            git(made.root, 'tag', 'signed/components/a/sub/1.0.0')
            found = fact(made.folder('alpha'))
            assert found['word'] == 'not signed'
            assert found['warnings'] == []
            # `sub` reads it as its own, and warns: it holds no package.
            warned = fact(made.folder('sub'))['warnings']
            assert warned == [
                'signed/components/a/sub/1.0.0: tag with no sign-off. Its '
                'commit holds no evidence package for 1.0.0. Run git tag -d '
                'signed/components/a/sub/1.0.0.']
            assert 'signed/1.0.0' not in ' '.join(warned)
        finally:
            made.close()

    def test_git_tag_list_matches_a_slash(self, tree):
        # The filter is what holds: git's `*` matches `/` too.
        git(tree.root, 'tag', 'signed/1.0.0')
        git(tree.root, 'tag', 'signed/alpha/1.0.0')
        listed = git(tree.root, 'tag', '--list', 'signed/*').stdout.split()
        assert 'signed/alpha/1.0.0' in listed
        assert purlin_facts.own_versions('signed/', listed) == ['1.0.0']


# ---------------------------------------------------------------------------
# Subjects
# ---------------------------------------------------------------------------

class TestSubjects:

    # purlin: signatures PROOF-326
    def test_a_childs_sign_off_subject_opens_on_its_name(self, signed):
        held = subjects(signed.root, 3)
        assert held[0] == 'sign(1.0.0): jane@acme.com'
        assert held[1] == 'alpha: sign(1.0.0): jane@acme.com'
        assert git(signed.root, 'log', '-n', '1', '--format=%s',
                   'signed/alpha/1.0.0').stdout.strip() == \
            'alpha: sign(1.0.0): jane@acme.com'


# ---------------------------------------------------------------------------
# The walk
# ---------------------------------------------------------------------------

class TestWalk:

    # purlin: signatures PROOF-327
    def test_show_lists_the_projects_below_first_deepest_first(self, tree):
        before = tree.root_project.head()
        out = _Out()
        code = sign_module.show(tree.root, out=out)
        lines = out.text().splitlines()
        assert code == 0
        sub = lines.index('Sign sub (components/a/sub) first? yes / no')
        alpha = lines.index('Sign alpha (components/a) first? yes / no')
        beta = lines.index('Sign beta (components/b) first? yes / no')
        assert sub < alpha < beta
        signing = [i for i, line in enumerate(lines)
                   if line.startswith('Signing 1.0.0 at ')]
        assert len(signing) == 4
        assert sub < signing[0] < alpha < signing[1] < beta < signing[2]
        assert not [line for line in lines if line.startswith('No sign-off')]
        assert lines[-1] == sign_module.SHOW_NEXT
        assert tree.root_project.head() == before
        assert tags(tree.root) == []

    # purlin: signatures PROOF-328
    def test_answers_sign_the_projects_below_then_the_root(self, signed):
        assert subjects(signed.root, 3) == [
            'sign(1.0.0): jane@acme.com',
            'alpha: sign(1.0.0): jane@acme.com',
            'sub: sign(1.0.0): jane@acme.com']
        assert sorted(tags(signed.root)) == [
            'signed/1.0.0', 'signed/alpha/1.0.0', 'signed/beta/1.0.0',
            'signed/sub/1.0.0']
        # Each tag stands on the commit that signs its own project.
        head = git(signed.root, 'rev-parse', 'HEAD').stdout.strip()
        assert tag_commit(signed.root, 'signed/1.0.0') == head
        assert tag_commit(signed.root, 'signed/alpha/1.0.0') == \
            git(signed.root, 'rev-parse', 'HEAD~1').stdout.strip()
        assert tag_commit(signed.root, 'signed/sub/1.0.0') == \
            git(signed.root, 'rev-parse', 'HEAD~2').stdout.strip()
        for tag, said in (('signed/1.0.0', 'sign(1.0.0): jane@acme.com'),
                          ('signed/alpha/1.0.0',
                           'alpha: sign(1.0.0): jane@acme.com'),
                          ('signed/sub/1.0.0',
                           'sub: sign(1.0.0): jane@acme.com')):
            assert git(signed.root, 'log', '-n', '1', '--format=%s',
                       tag).stdout.strip() == said
        lines = signed.lines
        assert lines.index(
            'Sign sub (components/a/sub) first? yes / no yes') < \
            lines.index('Sign alpha (components/a) first? yes / no yes')

    # purlin: signatures PROOF-329
    def test_no_to_the_question_refuses_and_writes_nothing(self, tree):
        before = tree.root_project.head()
        code, lines, asked = walked(tree.root, ['no'])
        assert code == 1
        assert asked == ['Sign sub (components/a/sub) first? yes / no ']
        assert lines == [NOT_SIGNED_HERE % ('components/a/sub', 'sub')]
        assert tree.root_project.head() == before
        assert tags(tree.root) == []

    # purlin: signatures PROOF-333
    def test_a_project_named_by_its_path_is_asked_by_its_path_once(
            self, tree, monkeypatch):
        label = sign_module.projects_module.project_label

        def unnamed(folder):
            found = label(folder)
            return 'components/b' if found == 'beta' else found
        monkeypatch.setattr(sign_module.projects_module, 'project_label',
                            unnamed)
        out = _Out()
        assert sign_module.show(tree.root, out=out) == 0
        lines = out.text().splitlines()
        assert 'Sign components/b first? yes / no' in lines
        assert 'Sign sub (components/a/sub) first? yes / no' in lines
        assert not [line for line in lines if '(components/b)' in line]

    def test_the_walk_signs_each_on_yes(self, tree):
        code, lines, asked = walked(tree.folder('alpha'), ['yes', 'y', 'y'])
        assert asked[0] == 'Sign sub (components/a/sub) first? yes / no '
        assert code == 0, lines
        assert sorted(tags(tree.root)) == ['signed/alpha/1.0.0', 'signed/sub/1.0.0']


# ---------------------------------------------------------------------------
# The check
# ---------------------------------------------------------------------------

class TestCheck:

    # purlin: signatures PROOF-330
    def test_check_reads_every_package_of_the_tree(self, signed, capsys):
        code = sign_module.main(['--check', signed.root])
        lines = capsys.readouterr().out.splitlines()
        assert code == 0
        assert sorted(lines) == sorted([
            '.purlin/evidence/package/1.0.0.json: ' + MATCHES,
            'components/a/.purlin/evidence/package/1.0.0.json: ' + MATCHES,
            'components/a/sub/.purlin/evidence/package/1.0.0.json: ' + MATCHES,
            'components/b/.purlin/evidence/package/1.0.0.json: ' + MATCHES])

    # purlin: signatures PROOF-331
    def test_check_names_the_package_that_does_not_match(self, signed, capsys):
        path = os.path.join(signed.folder('alpha'), *PACKAGE.split('/'))
        with open(path, 'rb') as handle:
            kept = handle.read()
        try:
            with open(path, 'wb') as handle:
                handle.write(kept.replace(b'"met": true', b'"met": false', 1))
            code = sign_module.main(['--check', signed.root])
            lines = capsys.readouterr().out.splitlines()
        finally:
            with open(path, 'wb') as handle:
                handle.write(kept)
        assert code == 1
        assert len(lines) == 4
        alpha = [line for line in lines if line.startswith('components/a/.')]
        assert alpha[0].startswith(
            'components/a/.purlin/evidence/package/1.0.0.json: The package '
            'does not match its fingerprint: ')
        assert len([line for line in lines if line.endswith(MATCHES)]) == 3


# ---------------------------------------------------------------------------
# Moving
# ---------------------------------------------------------------------------

class TestMoving:

    # purlin: signatures PROOF-332
    def test_a_moved_child_keeps_its_sign_off(self, tree):
        code, lines = sign(tree.folder('alpha'), projects=('sub',))
        assert code == 0, lines
        moved = git(tree.root, 'mv', 'components/a', 'components/alpha')
        assert moved.returncode == 0, moved.stderr
        commit_all(tree.root, 'refactor: move alpha')
        folder = os.path.join(tree.root, 'components', 'alpha')
        found = fact(folder)
        assert found['word'] == 'signed 1.0.0, 1 commit since'
        assert found['warnings'] == []
        held = purlin_signatures.load_signoffs(folder, VERSION)
        assert held and all(item['counts'] for item in held)


# ---------------------------------------------------------------------------
# The package
# ---------------------------------------------------------------------------

class TestPackage:

    # purlin: package PROOF-121
    def test_the_roots_package_records_each_direct_child(self, signed):
        package = read_package(signed.root)
        assert package['schema'] == 'purlin-package/5'
        alpha_package = read_package(signed.folder('alpha'))
        assert package['projects'] == [
            {'name': 'alpha', 'path': 'components/a', 'version': '1.0.0',
             'tag': 'signed/alpha/1.0.0',
             'commit': tag_commit(signed.root, 'signed/alpha/1.0.0'),
             'package_fingerprint': package_module.fingerprint_of(alpha_package)},
            {'name': 'beta', 'path': 'components/b', 'version': '1.0.0',
             'tag': 'signed/beta/1.0.0',
             'commit': tag_commit(signed.root, 'signed/beta/1.0.0'),
             'package_fingerprint': package_module.fingerprint_of(
                 read_package(signed.folder('beta')))}]
        # `alpha`'s records its own child.
        assert [entry['name'] for entry in alpha_package['projects']] == ['sub']

    # purlin: package PROOF-122
    def test_a_project_with_no_child_records_none(self, signed):
        assert read_package(signed.folder('beta'))['projects'] == []

    # purlin: package PROOF-123
    def test_the_package_purlin_0_10_3_signed_still_matches(self, capsys):
        path = os.path.join(ROOT, '.purlin', 'evidence', 'package',
                            '0.10.3.json')
        sign_module.main(['--check', path])
        lines = capsys.readouterr().out.splitlines()
        assert lines[0] == MATCHES

    # purlin: package PROOF-124
    def test_a_schema_4_package_is_checked_as_written(self, signed, tmp_path,
                                                      capsys):
        package = read_package(signed.root)
        older = {key: value for key, value in package.items()
                 if key != 'projects'}
        older['schema'] = 'purlin-package/4'
        older['fingerprint'] = package_module.fingerprint_of(older)
        path = str(tmp_path / '1.0.0.json')
        with open(path, 'wb') as handle:
            handle.write(package_module.canonical_bytes(older))
        assert sign_module.main(['--check', path]) == 0
        assert capsys.readouterr().out.splitlines() == [MATCHES]
        mixed = dict(package, schema='purlin-package/4')
        mixed['fingerprint'] = package_module.fingerprint_of(mixed)
        with open(path, 'wb') as handle:
            handle.write(package_module.canonical_bytes(mixed))
        assert sign_module.main(['--check', path]) == 1


# ---------------------------------------------------------------------------
# Strict
# ---------------------------------------------------------------------------

class TestStrict:

    # purlin: package PROOF-125
    def test_the_root_is_refused_naming_the_unsigned_child(self, tree):
        code, lines = sign(tree.folder('alpha'), projects=('sub',))
        assert code == 0, lines
        before = tree.root_project.head()
        refused = NOT_SIGNED_HERE % ('components/b', 'beta')
        assert sign_module.refusal(tree.root)[:2] == ([refused], 1)
        code, lines, asked = walked(tree.root, ['no'])
        assert (code, lines) == (1, [refused])
        assert asked == ['Sign beta (components/b) first? yes / no ']
        assert tree.root_project.head() == before
        assert 'signed/1.0.0' not in tags(tree.root)

    # purlin: package PROOF-126
    def test_a_code_commit_in_a_signed_child_refuses_the_root(self, tree):
        code, lines = sign(tree.folder('beta'))
        assert code == 0, lines
        code, lines = sign(tree.folder('alpha'), projects=('sub',))
        assert code == 0, lines
        assert sign_module.refusal(tree.root)[0] == []
        tree.change_code('alpha')
        refused = NOT_SIGNED_HERE % ('components/a', 'alpha')
        assert sign_module.refusal(tree.root)[:2] == ([refused], 1)
        code, lines, _asked = walked(tree.root, ['no'])
        assert (code, lines) == (1, [refused])

    # purlin: package PROOF-127
    def test_a_child_is_refused_while_its_own_child_is_unsigned(self, tree):
        refused = NOT_SIGNED_HERE % ('components/a/sub', 'sub')
        assert sign_module.refusal(tree.folder('alpha'))[:2] == ([refused], 1)
        code, lines, _asked = walked(tree.folder('alpha'), ['no'])
        assert (code, lines) == (1, [refused])

    # purlin: package PROOF-128
    def test_a_records_commit_in_a_child_refuses_nothing(self, tree):
        code, lines = sign(tree.folder('beta'))
        assert code == 0, lines
        code, lines = sign(tree.folder('alpha'), projects=('sub',))
        assert code == 0, lines
        tree['alpha'].evidence(commit_it=False, source='ci',
                               at='2026-09-14T12:00:00Z')
        commit_all(tree.root)
        # The commit changes `alpha`'s evidence and nothing else.
        assert git(tree.root, 'diff-tree', '--no-commit-id', '--name-only',
                   '-r', 'HEAD').stdout.split() == [
            'components/a/.purlin/evidence/ci/login.json']
        assert sign_module.refusal(tree.root)[0] == []
        code, lines = sign(tree.root)
        assert code == 0, lines
        assert 'signed/1.0.0' in tags(tree.root)


# ---------------------------------------------------------------------------
# Staleness
# ---------------------------------------------------------------------------

class TestStaleness:

    # purlin: package PROOF-129
    def test_a_grandchilds_code_commit_stales_the_root(self, tree):
        sign_all(tree)
        assert fact(tree.root)['word'].startswith('signed 1.0.0 at ')
        tree.change_code('sub')
        assert fact(tree.root)['word'] == 'signed 1.0.0, 1 commit since'

    # purlin: package PROOF-130
    def test_a_siblings_or_the_roots_commit_leaves_a_child_current(self, tree):
        code, lines = sign(tree.folder('alpha'), projects=('sub',))
        assert code == 0, lines
        at = tag_commit(tree.root, 'signed/alpha/1.0.0')
        assert git(tree.root, 'log', '-n', '1', '--format=%s', at
                   ).stdout.strip() == 'alpha: sign(1.0.0): jane@acme.com'
        taken = read_package(tree.folder('alpha'))['commit']
        tree.change_code('beta')
        tree.change_code('root')
        alpha = tree.folder('alpha')
        found = fact(alpha)
        assert found['word'] == 'signed 1.0.0 at %s' % at[:7]
        assert (found['commit'], found['since']) == (at, 0)
        # Nor are the results it signed out of date: the evidence still
        # reads as taken where the signed package says it was.
        assert package_module.evidence_commit(alpha) == taken

    # purlin: package PROOF-131
    def test_records_alone_in_a_grandchild_leave_the_root_current(self, tree):
        sign_all(tree)
        at = tag_commit(tree.root, 'signed/1.0.0')
        sub = tree.folder('sub')
        write(os.path.join(sub, '.purlin', 'runtime', 'note.json'), '{}\n')
        write(os.path.join(sub, '.purlin', 'evidence', 'ci', 'note.json'),
              '{}\n')
        git(tree.root, 'add', '-f', '--',
            os.path.join(sub, '.purlin', 'runtime', 'note.json'),
            os.path.join(sub, '.purlin', 'evidence', 'ci', 'note.json'))
        git(tree.root, 'commit', '-q', '-m', 'sub: purlin: records')
        assert fact(tree.root)['word'] == 'signed 1.0.0 at %s' % at[:7]
        tree.change_code('sub')
        assert fact(tree.root)['word'] == 'signed 1.0.0, 2 commits since'

    # purlin: package PROOF-133
    def test_a_childs_settings_commit_stales_it_and_refuses_the_root(
            self, tree):
        code, lines = sign(tree.folder('beta'))
        assert code == 0, lines
        code, lines = sign(tree.folder('alpha'), projects=('sub',))
        assert code == 0, lines
        assert sign_module.refusal(tree.root)[0] == []
        tree['beta'].config(runs=5)
        commit_all(tree.root, 'beta: chore: five runs')
        assert git(tree.root, 'diff-tree', '--no-commit-id', '--name-only',
                   '-r', 'HEAD').stdout.split() == [
            'components/b/.purlin/config.json']
        assert fact(tree.folder('beta'))['word'] == \
            'signed 1.0.0, 1 commit since'
        refused = NOT_SIGNED_HERE % ('components/b', 'beta')
        assert sign_module.refusal(tree.root)[:2] == ([refused], 1)
        code, lines, _asked = walked(tree.root, ['no'])
        assert (code, lines) == (1, [refused])

    # purlin: package PROOF-135
    def test_a_shared_scope_commit_stales_the_child_and_refuses_the_root(
            self, tree):
        beta = tree['beta']
        beta.spec(SPEC.replace('> Scope: src/login.py',
                              '> Scope: src/login.py, /lib/shared.py'))
        write(os.path.join(tree.root, 'lib', 'shared.py'), 'SHARED = 1\n')
        commit_all(tree.root, 'beta: feat(login): a shared file')
        tree.rerun('beta')
        tree.rerun('root')
        code, lines = sign(tree.folder('beta'))
        assert code == 0, lines
        code, lines = sign(tree.folder('alpha'), projects=('sub',))
        assert code == 0, lines
        assert sign_module.refusal(tree.root)[0] == []
        at = tag_commit(tree.root, 'signed/alpha/1.0.0')
        write(os.path.join(tree.root, 'lib', 'shared.py'), 'SHARED = 2\n')
        commit_all(tree.root, 'fix(lib): change the shared file')
        changed = git(tree.root, 'rev-parse', 'HEAD').stdout.strip()
        assert git(tree.root, 'diff-tree', '--no-commit-id', '--name-only',
                   '-r', 'HEAD').stdout.split() == ['lib/shared.py']
        folder = tree.folder('beta')
        assert fact(folder)['word'] == 'signed 1.0.0, 1 commit since'
        features = beta.payload().get('features')
        assert purlin_facts.results_to_retake(folder, features) == (
            'code', [('ci', host_os())])
        assert package_module.evidence_commit(folder) == changed
        assert fact(tree.folder('alpha'))['word'] == \
            'signed 1.0.0 at %s' % at[:7]
        refused = NOT_SIGNED_HERE % ('components/b', 'beta')
        assert sign_module.refusal(tree.root)[:2] == ([refused], 1)
        code, lines, _asked = walked(tree.root, ['no'])
        assert (code, lines) == (1, [refused])

    # purlin: package PROOF-134
    def test_a_settings_commit_stales_a_single_projects_sign_off(self):
        made = signing_project()
        try:
            code, lines = sign(made.root, version=VERSION)
            assert code == 0, lines
            assert fact(made.root)['word'].startswith('signed 1.0.0 at ')
            made.config(runs=5)
            commit_all(made.root, 'chore: five runs')
            assert git(made.root, 'diff-tree', '--no-commit-id',
                       '--name-only', '-r', 'HEAD').stdout.split() == [
                '.purlin/config.json']
            assert fact(made.root)['word'] == 'signed 1.0.0, 1 commit since'
            before = made.head()
            code, lines = sign(made.root, version='1.0.1')
            assert len(lines) == 1, lines
            assert lines[0].startswith(
                'No sign-off: these results are not recorded on this '
                'version of the code'), lines
            assert (code, made.head()) == (1, before)
            package = package_module.build(made.root, '1.0.1')
            found = [result['same_code'] for feature in package['features']
                     for rule in feature['rules']
                     for result in rule['results']]
            assert found and not any(found)
        finally:
            made.close()


    # purlin: package PROOF-132
    def test_another_projects_commit_is_not_where_the_evidence_was_taken(
            self, tree):
        taken = tree.root_project.head()
        tree.change_code('beta')
        tree.change_code('root')
        alpha = tree.folder('alpha')
        assert package_module.build(alpha, VERSION)['commit'] == taken
        out = _Out()
        assert sign_module.show(alpha, out=out) == 0
        assert 'Signing 1.0.0 at %s.' % taken[:7] in out.text().splitlines()


# ---------------------------------------------------------------------------
# A project below, in the walk above it
# ---------------------------------------------------------------------------

CHILD_NO_VERSION = ('components/a: no version: nothing in this project '
                    'states one. Write it to components/a/VERSION, or run '
                    'purlin:sign --project alpha --version <version>.')


def _shown(folder, version=None):
    out = _Out()
    code = sign_module.show(folder, version, out=out)
    return code, out.text().splitlines()


def _no_version(tree, name):
    os.remove(os.path.join(tree.folder(name), 'VERSION'))
    commit_all(tree.root, 'chore: %s states no version' % name)
    for each in ('sub', 'alpha', 'beta', 'root'):
        tree.rerun(each)


def _commands_carry(lines, name):
    """True where every command the lines name ends ` --project <name>`."""
    named = [line for line in lines if 'purlin:' in line]
    return bool(named) and all(
        line.count('purlin:') == line.count(' --project %s' % name)
        for line in named)


class TestBelow:

    # purlin: signatures PROOF-334
    def test_a_child_with_no_version_is_named_with_its_own_command(self, tree):
        _no_version(tree, 'alpha')
        for version in (None, '2.0.0'):
            code, lines = _shown(tree.root, version)
            assert code == 1
            at = lines.index('Sign alpha (components/a) first? yes / no')
            assert lines[at + 1] == CHILD_NO_VERSION
            assert sign_module.NO_VERSION not in lines
        before = tree.root_project.head()
        code, lines, _asked = walked(tree.root, ['yes', 'y', 'yes'])
        assert code == 1
        assert lines[-1] == CHILD_NO_VERSION
        assert tags(tree.root) == ['signed/sub/1.0.0']
        assert git(tree.root, 'rev-parse', 'HEAD~1').stdout.strip() == before

    # purlin: signatures PROOF-335
    def test_a_moved_child_names_its_own_new_version(self, tree):
        code, lines = sign(tree.folder('alpha'), projects=('sub',))
        assert code == 0, lines
        at = tag_commit(tree.root, 'signed/alpha/1.0.0')
        tree.change_code('alpha')
        tree.rerun('alpha')
        code, lines = _shown(tree.root)
        assert code == 1
        at_alpha = lines.index('Sign alpha (components/a) first? yes / no')
        assert lines[at_alpha + 1] == (
            'No sign-off: signed/alpha/1.0.0 is at %s, and the code has '
            'changed since. To sign this code, name a new version: write it '
            'to components/a/VERSION, or run purlin:sign --project alpha '
            '--version <version>.' % at[:7])

    # purlin: signatures PROOF-336
    def test_each_command_in_a_childs_stop_names_the_child(self, tree):
        tree.change_code('alpha')
        code, lines = _shown(tree.root)
        assert code == 1
        at = lines.index('Sign alpha (components/a) first? yes / no')
        refused = lines[at + 1]
        assert refused.startswith('No sign-off: these results are not '
                                  'recorded on this version of the code')
        assert refused.endswith(', then purlin:sign --project alpha.')
        assert 'purlin:test --all --commit --project alpha' in refused or \
            'purlin:test --project alpha on ' in refused
        assert _commands_carry([refused], 'alpha')
        # The walk signs `sub` first, so the commit it names is the next.
        code, lines, _asked = walked(tree.root, ['yes', 'y', 'yes'])
        assert code == 1 and _sha7_out(lines[-1]) == _sha7_out(refused)
        out = _Out()
        assert sign_module.walk_with_answers(
            tree.root, _answers(tree, ('alpha',)), out=out) == 1
        assert _sha7_out(out.text().splitlines()[-1]) == _sha7_out(refused)

    # purlin: signatures PROOF-337
    def test_the_answers_give_a_child_its_version(self, tree):
        _no_version(tree, 'alpha')
        code, lines = sign(tree.folder('beta'))
        assert code == 0, lines
        path = _answers(tree, ('sub', 'alpha'), versions={'alpha': '2.0.0'})
        out = _Out()
        code = sign_module.walk_with_answers(tree.root, path, out=out)
        assert code == 0, out.text()
        assert sorted(tags(tree.root)) == [
            'signed/1.0.0', 'signed/alpha/2.0.0', 'signed/beta/1.0.0',
            'signed/sub/1.0.0']

    # purlin: signatures PROOF-338
    def test_project_option_names_each_command_with_the_project(
            self, tree, capsys):
        tree.change_code('beta')
        code = sign_module.main(['--show', '--project-root', tree.root,
                                 '--project', 'beta'])
        lines = capsys.readouterr().out.splitlines()
        assert code == 1
        assert len(lines) == 1, lines
        assert lines[0].endswith(', then purlin:sign --project beta.')
        assert _commands_carry(lines, 'beta')
        _no_version(tree, 'beta')
        code = sign_module.main(['--show', '--project-root', tree.root,
                                 '--project', 'components/b'])
        assert code == 1
        assert capsys.readouterr().out.splitlines() == [
            'components/b: no version: nothing in this project states one. '
            'Write it to components/b/VERSION, or run purlin:sign --project '
            'beta --version <version>.']


def _sha7_out(line):
    return re.sub(r'\b[0-9a-f]{7}\b', '<sha7>', line)


def _answers(tree, projects, versions=None):
    """The answers file at the root: yes to each project named, with the
    version `versions` gives it."""
    held = sign_answers(EMAIL, projects)
    for name, version in (versions or {}).items():
        held['projects'][name]['version'] = version
    path = os.path.join(tree.root, *ANSWERS.split('/'))
    write(path, json.dumps(held))
    return path


def test_project_option_names_a_child_by_name_or_folder(tree):
    assert os.path.samefile(sign_module.project_named(tree.root, 'sub'),
                            tree.folder('sub'))
    assert os.path.samefile(sign_module.project_named(tree.root,
                                                      'components/b'),
                            tree.folder('beta'))
    assert sign_module.project_named(tree.root, 'nowhere') is None
