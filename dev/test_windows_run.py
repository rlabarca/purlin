"""What this repository's own Windows run, `dev/windows_run.py`, refuses.

Plain tests, tied to no rule: `bash dev/run_tests.sh` and the workflow
`tests.yml` run them. Nothing here reaches GitHub or starts the real `gh`.
The pushing, waiting and pulling back is tested by nothing here: the run
before a release shows it.
"""

import os
import subprocess
import sys

DEV = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DEV)

import windows_run  # noqa: E402

NOT_COMMITTED = ('This checkout has changes that are not committed, so a run '
                 'would prove something other than what is here. Commit them, '
                 'then run python3 dev/windows_run.py again.')


# ---------------------------------------------------------------------------
# Stand-ins
# ---------------------------------------------------------------------------

def stand_in(folder, name):
    """A program `name` in `folder` that the system's own lookup finds.

    On POSIX a file with no ending and the exec bit set; on Windows
    `<name>.cmd`, which `PATHEXT` names.
    """
    if os.name == 'nt':
        path = os.path.join(str(folder), name + '.cmd')
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write('@echo off\r\n')
    else:
        path = os.path.join(str(folder), name)
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write('#!/bin/sh\n')
        os.chmod(path, 0o755)
    return path


def git(cwd, *args):
    result = subprocess.run(['git'] + list(args), cwd=str(cwd),
                            capture_output=True, text=True)
    assert result.returncode == 0, ' '.join(args) + ': ' + result.stderr
    return result


def make_repo(path):
    """A git repository with one commit on `main`."""
    os.makedirs(str(path), exist_ok=True)
    git(path, 'init', '--quiet', '-b', 'main')
    git(path, 'config', 'user.name', 'Ada Lovelace')
    git(path, 'config', 'user.email', 'ada@example.com')
    git(path, 'config', 'commit.gpgsign', 'false')
    with open(os.path.join(str(path), 'README.md'), 'w',
              encoding='utf-8') as handle:
        handle.write('the project\n')
    git(path, 'add', '-A')
    git(path, 'commit', '--quiet', '-m', 'the project')
    return str(path)


def _gh_on_the_path(tmp_path, monkeypatch):
    """A stand-in `gh` ahead of the search path, which still finds git."""
    folder = tmp_path / 'with-gh'
    folder.mkdir()
    stand_in(folder, 'gh')
    monkeypatch.setenv('PATH', str(folder) + os.pathsep + os.environ['PATH'])


# ---------------------------------------------------------------------------
# The refusal
# ---------------------------------------------------------------------------

def test_one_uncommitted_file_exits_1_with_the_one_line_and_no_push(
        tmp_path, monkeypatch, capsys):
    """A run against a commit the tree no longer matches proves the wrong thing."""
    project = make_repo(tmp_path / 'project')
    git(project, 'remote', 'add', 'origin', str(tmp_path / 'github.git'))
    _gh_on_the_path(tmp_path, monkeypatch)
    with open(os.path.join(project, 'uncommitted.txt'), 'w',
              encoding='utf-8') as handle:
        handle.write('x\n')
    started = []

    def record(root, argv, **_kwargs):
        # A push that got this far fails, so the run ends here and not after
        # a minute of asking GitHub for a run.
        started.append(list(argv))
        return 1
    monkeypatch.setattr(windows_run, '_run', record)

    assert windows_run.windows_run(project) == 1
    assert capsys.readouterr().out.splitlines() == [NOT_COMMITTED]
    assert started == [], 'a tree with uncommitted changes started %r' % started

    # The one file is refused whichever way it is not committed: new and
    # staged with `git add`, and a committed file changed on disk.
    staged = make_repo(tmp_path / 'staged')
    git(staged, 'remote', 'add', 'origin', str(tmp_path / 'github.git'))
    with open(os.path.join(staged, 'staged.txt'), 'w',
              encoding='utf-8') as handle:
        handle.write('x\n')
    git(staged, 'add', 'staged.txt')
    assert git(staged, 'status', '--porcelain').stdout == 'A  staged.txt\n'
    assert windows_run.windows_run(staged) == 1
    assert capsys.readouterr().out.splitlines() == [NOT_COMMITTED]
    assert started == [], 'a tree with a staged file started %r' % started

    changed = make_repo(tmp_path / 'changed')
    git(changed, 'remote', 'add', 'origin', str(tmp_path / 'github.git'))
    with open(os.path.join(changed, 'README.md'), 'w',
              encoding='utf-8') as handle:
        handle.write('the project, changed\n')
    assert git(changed, 'status', '--porcelain').stdout == ' M README.md\n'
    assert windows_run.windows_run(changed) == 1
    assert capsys.readouterr().out.splitlines() == [NOT_COMMITTED]
    assert started == [], 'a tree with a changed file started %r' % started


def test_any_argument_is_refused_with_one_line_and_nothing_starts(
        tmp_path, monkeypatch, capsys):
    """`--help` would otherwise push a run branch."""
    started = []

    def record(*args, **_kwargs):
        started.append(args)
        raise AssertionError('a command line with an argument started %r'
                             % (args,))
    monkeypatch.setattr(subprocess, 'run', record)
    monkeypatch.setattr(windows_run, 'windows_run', record)

    assert windows_run.main(['--help'], str(tmp_path)) == 2
    assert capsys.readouterr().out.splitlines() == [
        '--help is not an argument of python3 dev/windows_run.py, which '
        'takes none, so nothing was pushed. Run python3 dev/windows_run.py.']
    assert started == []
