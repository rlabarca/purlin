"""The dashboard's tests, run from this project's folder, scripts/report/.

These tests drive the plugin the dashboard ships in: they build the page
with the repository's `dev/build_report.py`, write payloads with
`scripts/mcp/purlin/`, and borrow the sample projects of the repository's
own tests under `dev/`. So the session puts those folders on `sys.path`, as
the repository's own tests do, and, like the repository's own
`dev/conftest.py`, stands a fake `claude` first on PATH so no test reaches
the model.
"""
import os
import sys
import tempfile

import pytest

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(TESTS)))
DEV = os.path.join(ROOT, 'dev')

for _path in (os.path.join(ROOT, 'scripts', 'report'),
              os.path.join(ROOT, 'scripts', 'mcp'), DEV, TESTS):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import fake_claude  # noqa: E402


@pytest.fixture(scope='session', autouse=True)
def no_real_model():
    """A fake `claude` stands first on PATH for the whole session."""
    directory = fake_claude.install(tempfile.mkdtemp(prefix='purlin-claude-'))
    previous = os.environ.get('PATH', '')
    os.environ['PATH'] = directory + os.pathsep + previous
    yield directory
    os.environ['PATH'] = previous
