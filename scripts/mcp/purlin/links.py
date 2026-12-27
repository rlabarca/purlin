"""`purlin:status --links`: a static check of the links between specs and tests.

It reads the specs and the test files of the working tree, untracked ones
included, and nothing else: no evidence, no fingerprint, no history and no
network, and it writes nothing. Each problem is named in the line the
status or a test run already prints for it:

- a marker naming a spec, a rule or a proof the project does not have, or a
  rule that has proofs, or a spec of a project below
  (`markers.marker_problems`);
- a number written twice, lines left from a merge conflict, a line under
  `## Proof` that is not a proof line, two specs of one name, and a
  `> Scope:` entry reaching into another project (`specs.spec_mistakes`);
- a line under `## Rules` with no number (`specs.unnumbered_warnings`).

A proof no marked test names is not a problem: a spec comes before its
tests, so the check counts them on one line and the exit does not change.
"""

from purlin import markers as markers_module
from purlin import nested as nested_module
from purlin import projects as projects_module
from purlin import specs as specs_module

# The kinds of `specs.spec_mistakes` lines that break a link. The others,
# such as a field Purlin does not read, are the status's to warn of.
LINK_KINDS = frozenset(('same_name', 'to_repair', 'proof_unread',
                        'scope_reach'))

NO_TEST_ONE = '1 proof has no test yet. Run purlin:status to see it.'
NO_TEST_MANY = '%d proofs have no test yet. Run purlin:status to see them.'
SUMMARY = 'Links: %s in %s and %s.'
SUMMARY_PROJECTS = 'Links: %s in %s.'
PROJECT_LINE = '%s: %s in %s and %s.'


def counted(count, one, many=None):
    """`1 spec`, `2 specs`; `many` where the plural is not `one` + `s`."""
    return '%d %s' % (count, one if count == 1 else (many or one + 's'))


def problems_phrase(count):
    return 'no problems' if not count else counted(count, 'problem')


def check(project_root):
    """`{problems, specs, markers, without_test}` for the project at
    `project_root`: `problems` the lines naming each problem, in the order
    the status gives them, then each marker's by file and line."""
    features = specs_module.scan_specs(project_root)
    suites = markers_module.read_suites(project_root)[0]
    scanned = markers_module.scan(project_root, suites)
    problems = [line for line in specs_module.spec_mistakes(project_root,
                                                            features)
                if getattr(line, 'kind', None) in LINK_KINDS]
    problems.extend(specs_module.unnumbered_warnings(features))
    problems.extend(markers_module.marker_problems(scanned, features,
                                                   project_root))
    tied = markers_module.tied_ids(project_root, scanned)
    without = 0
    for name, info in features.items():
        for proof_id, proof in (info.get('proofs') or {}).items():
            if not proof.get('manual') and (name, proof_id) not in tied:
                without += 1
    return {'problems': problems, 'specs': len(features),
            'markers': sum(len(found.markers) for found in scanned.values()),
            'without_test': without}


def _without_line(count):
    if not count:
        return []
    return [NO_TEST_ONE if count == 1 else NO_TEST_MANY % count]


def report(project_root):
    """`(lines, exit code)` of `--links` for one project."""
    found = check(project_root)
    lines = list(found['problems'])
    lines.extend(_without_line(found['without_test']))
    lines.append(SUMMARY % (problems_phrase(len(found['problems'])),
                            counted(found['specs'], 'spec'),
                            counted(found['markers'], 'marker')))
    return lines, 1 if found['problems'] else 0


def report_all(project_root):
    """`(lines, exit code)` of `--links --all-projects`: each project's
    problems, the proofs with no test counted over all of them, then one
    line per project and the total."""
    folders = [project_root] + sorted(projects_module.descendants(
        project_root))
    lines = []
    per_project = []
    total = without = 0
    for folder in folders:
        found = check(folder)
        lines.extend(found['problems'])
        total += len(found['problems'])
        without += found['without_test']
        per_project.append(PROJECT_LINE % (
            nested_module.display_name(folder),
            problems_phrase(len(found['problems'])),
            counted(found['specs'], 'spec'),
            counted(found['markers'], 'marker')))
    lines.extend(_without_line(without))
    lines.extend(per_project)
    lines.append(SUMMARY_PROJECTS % (problems_phrase(total),
                                     counted(len(folders), 'project')))
    return lines, 1 if total else 0
