#!/usr/bin/env python3
"""Print the status the `sync_status` tool answers, for a session without the tool.

    purlin_status.py [--project-root DIR] [--project NAME]
                     [--spec NAME | --rules NAME | --projects
                      | --covering PATH-or-NAME [...]
                      | --links [--all-projects]] [--against [REF]]
    purlin_status.py --help | -h

With no `--spec` it prints `status.sync_status` for the folder, the text the
tool answers, and exits 0. Where the tool would refuse, it prints only that
refusal and exits 1 (`project.refusal`): a folder with no
`.purlin/config.json`, a settings file that cannot be read, or Purlin's own
folder named from a working directory outside it. `--project-root` defaults
to the working directory.

`--spec NAME` shows one spec. It prints first each line the status has about
the spec, its warnings and then its lines of information, every one whole:
the status folds three or more of a kind into one line, which sends a reader
here. Then an empty line; then the spec's view, which opens on
its path and how many rules it has and gives one line per rule:

    specs/auth/login.md: 2 rules
      login RULE-1: Valid credentials open a session  passed  not audited
        PROOF-1  passed  tests/test_login.py::test_proof_1
      login RULE-2: A wrong password is refused  no test  waiting
        no test: no test for PROOF-2
        PROOF-2  no test

A rule's line holds the spec, the number, the rule's sentence cut to the line
(`board.rule_line`; `--rules` prints it whole) and its two cells' words; under it come the reasons of each
cell whose word is none of `passed`, `graded` and `strong`, then one line
per proof with its result and its tests, each further test set under the
first. An AI proof has one line per model of its tag, its word there, then
how many of its runs passed, of how many, and the model:

        PROOF-4  passed  3 of 3 on claude-opus-5-5  tests/test_report.py::test_names_findings
        PROOF-5  graded  3 of 3 on claude-opus-5-5  tests/test_report.py::test_states_no_fact
        PROOF-6  not run  0 of 3 on claude-sonnet-5-5  tests/test_report.py::test_refuses
        PROOF-7  passed  19 of 24, bar 18, on claude-opus-5-5  tests/test_report.py::test_asks

The last has a pass bar, which stands beside its count wherever it is shown.
A failure on a model that is kept until something it was taken over changes
says so under it, with the command that starts it again.

Under
a proof whose results a run reused, one line per system names the
commit they were taken at and how long ago:

        PROOF-1  passed  tests/test_login.py::test_proof_1
          reused from 4f1c2ab on macOS, 3 days

Under a test that failed, where the evidence keeps the text its tool
reported, one line gives that text's first line, at most 200 characters:

        PROOF-2  failed  tests/test_login.py::test_proof_2
          failed with: AssertionError: expected 'Account locked'

It
exits 1 where it printed a warning and 0 where not. A name no spec of the
checkout has is said so, and exits 1. The view writes nothing.

A spec name the project does not have is looked for in the projects below
it, by file name alone (`projects.route`): held by one, its view is that
project's, under the line `<spec> is in the project <path>.`; held by two
or more, the one line naming each is printed and it exits 1.
`<name>:<spec>` and `<path>:<spec>` name the project outright.

`--rules NAME` prints the spec's rule lines alone, `- RULE-<n>: <text>`, in
the order written, and exits 0; the name is routed as for `--spec`, and one
neither this project nor a project below it holds is looked for among the
anchors of the projects above, the ones a child inherits. A name found
nowhere is said so, and exits 1.

`--covering PATH [...]` prints each rule that covers the paths, or the specs,
named, one per line, then their count (`covering.py`), and exits 0. It reads
the specs alone and writes nothing.

`--project NAME` runs in the project below of that name, or at that path from
this project or from the git top folder; a name no project below carries is
said so, and exits 2. `--projects` shows every row of the project table,
none folded.

`--links` checks the links between the specs and the tests alone
(`links.py`): one line per problem, a line counting the proofs with no test
yet, then `Links: <n> problems in <s> specs and <m> markers.`; it exits 1 on
any problem and 0 otherwise, and reads no evidence, takes no fingerprint,
walks no history and writes nothing. With `--all-projects` it checks this
project and each below it and ends on one line per project and the total.
`--against REF` compares the numbers this branch added with REF's, in the
status and in `--links`, where `--links` also leaves out each problem the
merge base with REF already held, counted on one line. With no REF it takes
the branch the project's work joins, the `base` setting or else the default
branch (`collisions.compared_with`); where this checkout knows none, it says
so in one line first and does the rest as with no `--against`.

A wrong command line prints one `purlin:` line and the usage to stderr and
exits 2.
"""

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_MCP_DIR = os.path.join(os.path.dirname(_HERE), 'mcp')
if _MCP_DIR not in sys.path:
    sys.path.insert(0, _MCP_DIR)

from purlin import board as board_module                       # noqa: E402
from purlin import cache as cache_module                       # noqa: E402
from purlin import collisions as collisions_module             # noqa: E402
from purlin import console as console_module                   # noqa: E402
from config_engine import config_problem                       # noqa: E402
from purlin import covering as covering_module                 # noqa: E402
from purlin import evidence as evidence_module                 # noqa: E402
from purlin import links as links_module                       # noqa: E402
from purlin import payload as payload_module                   # noqa: E402
from purlin import project as project_module                   # noqa: E402
from purlin import projects as projects_module                 # noqa: E402
from purlin import specs as specs_module                       # noqa: E402
from purlin import states as states_module                     # noqa: E402
from purlin import status as status_module                     # noqa: E402

USAGE = ('Usage: purlin_status.py [--project-root DIR] [--project NAME] '
         '[--spec NAME | --rules NAME | --covering PATH-or-NAME [...] | '
         '--projects | --links [--all-projects]] '
         '[--against [REF]]')

OLDER_SETUP = ('This project was set up by an older Purlin and not upgraded, '
               'so nothing was checked. Run purlin:init --update.')

NOT_A_SPEC = '%s: no spec of this checkout has that name. Run purlin:status to see its specs.'


def _count(number, word):
    return '%d %s' % (number, word if number == 1 else word + 's')


# A flag that may stand with no value after it.
BARE = 'bare'
# A flag that takes every value up to the next flag, as a list.
MANY = 'many'


def parse_args(argv, flags):
    """`({flag: value}, error)` for a command line of `--flag VALUE` pairs.

    `flags` maps each flag to True where it takes a value, and to `BARE`
    where it may: with none after it, its value is `''`. `MANY` takes one or
    more and answers a list. `--help` and `-h`
    answer `{'--help': True}` alone.
    """
    found = {}
    index = 0
    while index < len(argv):
        token = argv[index]
        if token in ('--help', '-h'):
            return {'--help': True}, None
        if token not in flags:
            return found, 'unknown argument %s' % token
        if not flags[token]:
            found[token] = True
        elif flags[token] == BARE and (index + 1 >= len(argv)
                                       or argv[index + 1].startswith('-')):
            found[token] = ''
        else:
            index += 1
            if index >= len(argv) or not argv[index].strip():
                return found, '%s needs a value' % token
            found[token] = argv[index]
            if flags[token] == MANY:
                found[token] = [argv[index]]
                while index + 1 < len(argv) \
                        and not argv[index + 1].startswith('-'):
                    index += 1
                    found[token].append(argv[index])
        index += 1
    return found, None


def wrong_command_line(error, usage):
    print('purlin: %s.' % error, file=sys.stderr)
    print(usage, file=sys.stderr)
    return 2


def rule_lines(project_root, spec):
    """`- RULE-<n>: <text>` for each rule of the spec `spec` names, in the
    order written, or None where no spec has that name. The name is routed
    as `--spec` routes it; one this project and those below it do not hold
    is looked for among the anchors of the projects above."""
    try:
        folder, name = projects_module.route(project_root, spec)
    except projects_module.RouteError:
        return None
    info = specs_module.scan_specs(folder).get(name)
    if info is None and ':' not in spec:
        for above in projects_module.ancestors(project_root):
            found = specs_module.scan_specs(above).get(name)
            if found is not None and found.get('is_anchor'):
                info = found
                break
    if info is None:
        return None
    return ['- %s: %s' % (rule_id, info['rules'].get(rule_id, ''))
            for rule_id in info.get('rule_order') or ()]


@projects_module.snapshot
@cache_module.using
def spec_lines(project_root, name):
    """`(lines, exit code)` for `--spec NAME`."""
    info = specs_module.scan_specs(project_root).get(name)
    if info is None:
        return [NOT_A_SPEC % name], 1
    path = info.get('spec_path') or ''
    data = payload_module.build_payload(project_root)
    warnings, information = status_module.spec_notices(project_root, data,
                                                       name)
    feature = next((entry for entry in data['features']
                    if entry['name'] == name), None)
    said = warnings + information
    lines = said + [''] if said else []
    lines.extend(view_lines(feature or {'spec_path': path, 'rules': []}))
    return lines, 1 if warnings else 0


# The view of one spec: its path and rule count, then per rule its line, the
# reasons of a cell that names work to do, and its proofs.
VIEW_OPENING = '%s: %s'                     # specs/auth/login.md, '2 rules'
RULE_LINE = '  %s  %s  %s'                  # board.rule_line, passed, strong
REASON_LINE = '    %s: %s'                  # not audited, no audit has ...
PROOF_LINE = '    %s  %s'                   # PROOF-1, passed
# What stands for an AI proof's result on the line of one model: its word
# there, then `states.count_on`: how many runs passed, of how many, its pass
# bar where it has one, and the model. The second count is the runs asked
# now where the model holds fewer.
MODEL_RESULT = '%s  %s'              # passed, 3 of 3 on claude-opus-5-5
# Under a model that failed on a complete set of runs, which `--all` keeps.
FAILURE_KEPT = ('      kept until the spec, the code or the tests change; '
                'purlin:test --clean starts it again')
# Under a proof whose results a run reused: the commit, the system and how long
# ago the results were taken, `today`, `1 day` or `<n> days`.
CARRIED_LINE = '      reused from %s on %s, %s'      # 4f1c2ab, macOS, 3 days
CARRIED_SHORT = '      reused from %s on %s'          # no time known
# Under a failing test, the first line of the text its tool reported, a line
# over FAILURE_SHOWN characters cut there and ended `...`.
FAILURE_LINE = '      failed with: %s'
FAILURE_SHOWN = 200
MET = {'passed': 'passed', 'strong': 'strong'}
# Cell words that name no work to do, so the view gives no reason under them.
QUIET = states_module.PASSING + ('strong', 'not audited', 'waiting')


def view_lines(feature):
    """One spec's view, from its entry in the payload."""
    rules = feature.get('rules') or []
    lines = [VIEW_OPENING % (feature.get('spec_path') or feature.get('name'),
                             _count(len(rules), 'rule'))]
    for rule in rules:
        cells = rule.get('cells') or {}
        words = [(cells.get(name) or {}).get('word') or '' for name in MET]
        lines.append(RULE_LINE % (board_module.rule_line(
            feature.get('name'), rule['id'], rule.get('text'),
            board_module.RULE_WIDTH), words[0], words[1]))
        for name, word in zip(MET, words):
            if word in QUIET:
                continue
            lines.extend(REASON_LINE % (word, reason)
                         for reason in (cells.get(name) or {}).get('reasons')
                         or ())
        for proof in rule.get('proofs') or ():
            for result, kept in _model_results(proof) or [
                    (proof.get('result') or '', False)]:
                lines.extend(_proof_lines(proof['id'], result,
                                          proof.get('tests')))
                lines.extend([FAILURE_KEPT] if kept else [])
            lines.extend(_failure_lines(proof.get('tests')))
            lines.extend(_carried_lines(proof.get('carried'),
                                        proof.get('carried_at')))
        for test in rule.get('tests') or ():
            lines.append(PROOF_LINE % (rule['id'], _test_name(test)))
            lines.extend(_failure_lines([test]))
        lines.extend(_carried_lines(rule.get('carried'),
                                    rule.get('carried_at')))
    return lines


def _model_results(proof):
    """`[(result, kept)]` for each model of an AI proof, in its tag's order,
    the payload's `models`: its `MODEL_RESULT`, and whether it is a failure
    `--all` keeps; `[]` for any other proof."""
    return [(MODEL_RESULT % (
                entry.get('word'),
                states_module.count_on(entry, proof.get('runs'))),
             entry.get('word') == 'failed'
             and evidence_module.complete(entry))
            for entry in proof.get('models') or ()]


def _carried_lines(carried, taken=None, now=None):
    """One line per system whose results were reused, `carried`
    being the payload's `{os: commit}` and `taken` its `{os: at}`, in the
    order a person reads the systems."""
    carried = carried or {}
    taken = taken or {}
    lines = []
    for name in states_module.SYSTEM_ORDER:
        if not carried.get(name):
            continue
        sha7, system = str(carried[name])[:7], evidence_module.os_word(name)
        age = age_words(taken.get(name), now)
        lines.append(CARRIED_LINE % (sha7, system, age) if age
                     else CARRIED_SHORT % (sha7, system))
    return lines


def age_words(at, now=None):
    """How long ago `at`, an ISO 8601 time, was, in whole days by the UTC
    date: `today`, `1 day` or `<n> days`. None where `at` is not a time."""
    import datetime
    try:
        then = datetime.datetime.fromisoformat(
            str(at).replace('Z', '+00:00'))
    except ValueError:
        return None
    if then.tzinfo is None:
        then = then.replace(tzinfo=datetime.timezone.utc)
    now = now or datetime.datetime.now(datetime.timezone.utc)
    days = (now.astimezone(datetime.timezone.utc).date()
            - then.astimezone(datetime.timezone.utc).date()).days
    if days <= 0:
        return 'today'
    return '1 day' if days == 1 else '%d days' % days


def _failure_lines(tests):
    """One line per failing test the payload carries a `failure` for: the
    first line of the text its tool reported that says something."""
    lines = []
    for test in tests or ():
        said = next((line.strip() for line
                     in str(test.get('failure') or '').splitlines()
                     if line.strip()), '')
        if not said:
            continue
        if len(said) > FAILURE_SHOWN:
            said = said[:FAILURE_SHOWN] + '...'
        lines.append(FAILURE_LINE % said)
    return lines


def _test_name(test):
    """`<file>::<name>`, or the file alone where the test has no name."""
    name = test.get('name')
    return '%s::%s' % (test.get('file'), name) if name else test.get('file')


def _proof_lines(proof_id, result, tests):
    """A proof's line, its first test after its result, and one line per
    further test set under the first."""
    first = PROOF_LINE % (proof_id, result)
    if not tests:
        return [first]
    lines = ['%s  %s' % (first, _test_name(tests[0]))]
    indent = ' ' * (len(first) + 2)
    lines.extend(indent + _test_name(test) for test in tests[1:])
    return lines


def main(argv=None):
    console_module.force_utf8_stdio()
    found, error = parse_args(list(sys.argv[1:] if argv is None else argv),
                              {'--project-root': True, '--spec': True,
                               '--rules': True, '--covering': MANY,
                               '--project': True,
                               '--projects': False, '--links': False,
                               '--all-projects': False, '--against': BARE})
    if found.get('--help'):
        print(USAGE)
        return 0
    if error:
        return wrong_command_line(error, USAGE)
    project_root = os.path.abspath(
        os.path.expanduser(found.get('--project-root', '.')))
    if '--project' in found and project_module.refusal(
            project_root, os.getcwd()) is None:
        try:
            project_root = projects_module.named_project(project_root,
                                                         found['--project'])
        except projects_module.RouteError as error:
            print(str(error))
            return 2
        # Its output names each command as this session runs it, with
        # ` --project <name>`.
        with projects_module.commands_for(
                projects_module.project_label(project_root)):
            return _report(project_root, found)
    return _report(project_root, found)


def _links(project_root, every_project, against=None):
    """`--links`: print the link check and return its exit code. A project
    Purlin 0.9.5 set up and not yet updated prints `OLDER_SETUP` and exits
    1: its markers are read another way."""
    problem = config_problem(project_root)
    if problem:
        print(problem)
        return 1
    if project_module.set_up_by_095(project_root):
        print(OLDER_SETUP)
        return 1
    if against is not None:
        against, why = collisions_module.compared_with(project_root, against)
        if why:
            print(why)
    report = links_module.report_all if every_project else links_module.report
    lines, code = report(project_root, against)
    print('\n'.join(lines))
    return code


def _report(project_root, found):
    """What the command line asks of the project at `project_root`."""
    refused = project_module.refusal(project_root, os.getcwd())
    if refused:
        print(refused)
        return 1
    if '--links' in found:
        return _links(project_root, '--all-projects' in found,
                      found.get('--against'))
    if '--covering' in found:
        try:
            print('\n'.join(covering_module.lines(project_root,
                                                  found['--covering'])))
        except projects_module.RouteError as error:
            print(str(error))
            return 1
        return 0
    if '--rules' in found:
        lines = rule_lines(project_root, found['--rules'])
        if lines is None:
            print(NOT_A_SPEC % found['--rules'])
            return 1
        print('\n'.join(lines))
        return 0
    if '--spec' in found:
        try:
            folder, name = projects_module.route(project_root,
                                                 found['--spec'])
        except projects_module.RouteError as error:
            print(str(error))
            return 1
        routed = projects_module.routed_line(project_root, folder, name)
        lines, code = spec_lines(folder, name)
        print('\n'.join(([routed] if routed else []) + lines))
        return code
    against = found.get('--against')
    if against is not None:
        against, why = collisions_module.compared_with(project_root, against)
        if why:
            print(why)
        else:
            _base, why = collisions_module.against(project_root, against)
            if why:
                print(why)
                return 1
    print(status_module.sync_status(project_root,
                                    every_project='--projects' in found,
                                    against=against))
    return 0


if __name__ == '__main__':
    sys.exit(main())
