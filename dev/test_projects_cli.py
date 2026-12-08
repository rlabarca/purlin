"""Tests for the command line of `scripts/mcp/purlin/projects.py`
(specs/mcp/projects.md, RULE-21 and RULE-22).

An agent runs it to apply the boundary between projects: `--owner <path>`
names the project a path belongs to, and `--tree` lists the projects from
here down. Each test builds the repository of `dev/monorepo_project.py`.
"""

import os
import subprocess
import sys

import pytest

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
if DEV not in sys.path:
    sys.path.insert(0, DEV)

from monorepo_project import Monorepo  # noqa: E402

SCRIPT = os.path.join(ROOT, 'scripts', 'mcp', 'purlin', 'projects.py')


@pytest.fixture
def repo(tmp_path):
    made = Monorepo(str(tmp_path / 'repo'))
    yield made
    made.close()


def _run(cwd, *args):
    return subprocess.run([sys.executable, SCRIPT] + list(args), cwd=cwd,
                          capture_output=True, text=True, encoding='utf-8')


# purlin: projects PROOF-39
def test_owner_names_the_project_a_path_is_in(repo):
    for path, line in (('components/b/sub/src/gamma.py', 'components/b/sub\tsub'),
                       ('components/b/src', 'components/b\tb'),
                       ('src/integration.py',
                        '.\t' + os.path.basename(repo.top))):
        done = _run(repo.top, '--owner', path)
        assert (done.returncode, done.stdout) == (0, line + '\n'), path


# purlin: projects PROOF-40
def test_owner_of_a_path_no_project_holds(tmp_path):
    outside = tmp_path / 'outside'
    outside.mkdir()
    done = _run(str(tmp_path), '--owner', str(outside))
    assert (done.returncode, done.stdout) == (
        1, '%s: no Purlin project holds it.\n' % outside)


# purlin: projects PROOF-41
def test_tree_starts_at_the_project_of_the_working_folder(repo):
    done = _run(repo.path('components/b', 'src'), '--tree')
    assert (done.returncode, done.stdout) == (
        0, 'b\tcomponents/b\n  sub\tcomponents/b/sub\n')


# purlin: projects PROOF-42
def test_tree_from_the_top_lists_every_project_in_order(repo, tmp_path):
    done = _run(str(tmp_path), '--tree', '--project-root', repo.top)
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines() == [
        '%s\t.' % os.path.basename(repo.top), '  a\tcomponents/a',
        '  b\tcomponents/b', '    sub\tcomponents/b/sub']
