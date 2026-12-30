"""What two runs of one project at the same time share, one of them at a time.

Each lock is a file under `.purlin/runtime/`, held by the open file: the
system lets go of it when the process that holds it ends, however it ends, so
a file left behind by a run that was stopped holds nothing. `fcntl` takes it
on macOS and Linux, `msvcrt` on Windows. A disk that keeps no locks is written
to without one.
"""

import contextlib
import os
import time

RUNTIME = os.path.join('.purlin', 'runtime')
# One lock file per run still going, named by its process.
RUNS = os.path.join(RUNTIME, 'runs')


def taken(handle):
    """True where this process now holds the lock on the open file."""
    try:
        if os.name == 'nt':
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError, PermissionError):
        return False
    except (OSError, ImportError):
        return True     # a disk that keeps no locks
    return True


@contextlib.contextmanager
def held(project_root, name, waiting=None):
    """Hold the lock `name` of the project while the `with` block runs, once
    whoever holds it now is done. `waiting` is a line to print, once, where
    that takes a wait."""
    path = os.path.join(project_root, RUNTIME, name)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        handle = open(path, 'a', encoding='utf-8')
    except OSError:
        yield
        return
    with handle:
        while not taken(handle):
            if waiting:
                print(waiting, flush=True)
                waiting = None
            time.sleep(0.02)
        yield


@contextlib.contextmanager
def running(project_root):
    """Say that a run of the project is going while the `with` block runs."""
    name = '%d.lock' % os.getpid()
    with held(project_root, os.path.join('runs', name)):
        yield
    with contextlib.suppress(OSError):
        os.remove(os.path.join(project_root, RUNS, name))


def another_running(project_root):
    """True while a run of the project in another process is going."""
    folder = os.path.join(project_root, RUNS)
    try:
        names = os.listdir(folder)
    except OSError:
        return False
    for name in names:
        if name == '%d.lock' % os.getpid():
            continue
        try:
            path = os.path.join(folder, name)
            with open(path, 'a', encoding='utf-8') as handle:
                if not taken(handle):
                    return True
        except OSError:
            continue
    return False
