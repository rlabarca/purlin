"""The helper files behind a test, as far as Purlin can find them.

`of` names them for one test file. A helper is looked for in Python alone. It
is:

- a `conftest.py` in the test's folder or in one above it;
- a file the test, or a helper already found, imports that a suite's `files`
  patterns match (the `tests` setting), wherever it sits;
- a file so imported from the test's own folder or below it, unless the
  spec's `> Scope:` covers it: it is then code under test.

At the project's top folder nothing tells a helper from the code beside it,
so there only the first two are found. No helper is found in any other
language, nor a file a test opens as data or loads by a name it works out as
it runs. The evidence package reads this for a test's last change, and says
of each test whether a helper was found.
"""

import ast
import os
import posixpath

CONFTEST = 'conftest.py'


class Finder(object):
    """Finds helpers over one checkout, each file read once."""

    def __init__(self, project_root, suites=()):
        self.root = project_root
        self.suites = list(suites)
        self._imports = {}

    def of(self, path, scope=()):
        """The helper files of the test file at `path`, sorted. `scope` holds
        the files the spec's `> Scope:` reaches."""
        if not path.endswith('.py'):
            return []
        folder = posixpath.dirname(path)
        found, above = set(), folder
        while True:
            conftest = posixpath.join(above, CONFTEST)
            if conftest != path and self._is_file(conftest):
                found.add(conftest)
            if not above:
                break
            above = posixpath.dirname(above)
        waiting = [path] + sorted(found)
        while waiting:
            for name in self._imported(waiting.pop(), folder):
                if name == path or name in found \
                        or not self._helper(name, folder, scope):
                    continue
                found.add(name)
                waiting.append(name)
        return sorted(found)

    def _helper(self, name, folder, scope):
        if any(suite.matches(name) for suite in self.suites):
            return True
        return bool(folder) and name.startswith(folder + '/') \
            and name not in scope

    def _is_file(self, path):
        return os.path.isfile(os.path.join(self.root, *path.split('/')))

    def _imported(self, path, folder):
        """The project's files the Python file at `path` imports, a name
        looked for beside the file, in the test's `folder` and at the
        project's top."""
        found = []
        here = posixpath.dirname(path)
        for lead, name in self._names(path):
            rel = name.replace('.', '/')
            if not rel:
                continue
            for base in ([lead] if lead is not None else [here, folder, '']):
                for tail in ('.py', '/__init__.py'):
                    named = posixpath.normpath(
                        posixpath.join(base, rel + tail))
                    if named not in found and self._is_file(named):
                        found.append(named)
        return found

    def _names(self, path):
        """`[(folder or None, dotted name)]` for each import of a file: the
        folder a relative import starts from, None for any other."""
        if path not in self._imports:
            self._imports[path] = self._read_names(path)
        return self._imports[path]

    def _read_names(self, path):
        try:
            with open(os.path.join(self.root, *path.split('/')), 'rb') as handle:
                tree = ast.parse(handle.read())
        except (IOError, OSError, SyntaxError, ValueError):
            return []
        names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.extend((None, alias.name) for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                lead = None
                if node.level:
                    lead = posixpath.dirname(path)
                    for _step in range(node.level - 1):
                        lead = posixpath.dirname(lead)
                module = node.module or ''
                names.append((lead, module))
                names.extend((lead, '%s.%s' % (module, alias.name) if module
                              else alias.name) for alias in node.names)
        return names
