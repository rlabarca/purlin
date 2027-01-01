"""Keep every test off the model, and pick one system's tests on request.

With `PURLIN_TESTS_FOR=windows`, or `macos` or `linux`, a session runs only the
tests tied to a proof tagged `@env` for that system. The Windows runs set it:
`purlin_run.py --ci` starts a test file whole, and the files holding the tagged
tests take 40 minutes there.

A plain test that only Windows can show carries `@pytest.mark.needs_windows`:
it is skipped on any other system, and the Windows job of
`.github/workflows/tests.yml` runs it with `-m needs_windows`.
"""
import os
import sys
import tempfile

import pytest  # noqa: E402

DEV = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DEV)
for _path in (os.path.join(ROOT, 'scripts', 'mcp'), DEV):
    if _path not in sys.path:
        sys.path.insert(0, _path)
import fake_claude  # noqa: E402

TESTS_FOR = 'PURLIN_TESTS_FOR'


def tagged_tests(system):
    """`{(file, test)}`: each test under a marker of a proof tagged `@env` for
    `system`, the file from the top folder, the test as `Class::test_name`."""
    from purlin import markers, specs
    tagged = {(name, proof_id) for name, info in specs.scan_specs(ROOT).items()
              for proof_id, proof in info['proofs'].items()
              if proof.get('env') == system}
    return {(path, test.qualified('::'))
            for path, found in markers.scan(ROOT).items()
            for test in found.tests
            if tagged & {marker.key() for marker in test.markers}}


def pytest_configure(config):
    config.addinivalue_line(
        'markers', 'needs_windows: a plain test that only Windows can show')


def pytest_collection_modifyitems(config, items):
    if os.name != 'nt':
        for item in items:
            if item.get_closest_marker('needs_windows'):
                item.add_marker(pytest.mark.skip(
                    reason='only a Windows machine can show it'))
    system = os.environ.get(TESTS_FOR)
    if not system:
        return
    wanted = tagged_tests(system)
    kept, left = [], []
    for item in items:
        path = os.path.relpath(str(item.path), ROOT).replace(os.sep, '/')
        test = item.nodeid.split('::', 1)[-1].split('[', 1)[0]
        (kept if (path, test) in wanted else left).append(item)
    config.hook.pytest_deselected(items=left)
    items[:] = kept


@pytest.fixture(scope='session', autouse=True)
def no_real_model():
    """A fake `claude` stands first on PATH for the whole session.

    `purlin:audit` calls the model through the `claude` command. No test may
    reach the real one, so every test, and every process a test starts,
    finds this fake first. It answers that it plants no bug; a test that wants
    another answer installs its own fake and puts it in front of this one.
    """
    directory = fake_claude.install(tempfile.mkdtemp(prefix='purlin-claude-'))
    previous = os.environ.get('PATH', '')
    os.environ['PATH'] = directory + os.pathsep + previous
    yield directory
    os.environ['PATH'] = previous
