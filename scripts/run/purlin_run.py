"""Run a project's marked tests, write the evidence, and audit it on request.

    purlin_run.py [--feature NAME ... | --all] (--test | --ci) [--commit]
                  [--write-tests] [--arm-timeout SECONDS] [--project-root DIR]
    purlin_run.py --clean --test [--commit] [--write-tests]
                  [--arm-timeout SECONDS] [--project-root DIR]
    purlin_run.py [--feature NAME ... | --all] --audit [--commit]
                  [--write-tests] [--arm-timeout SECONDS] [--project-root DIR]
    purlin_run.py --feature NAME --audit --settle RULE-N [--settle RULE-N ...]
                  [--sound PROOF-N ...] [--commit] [--write-tests]
                  [--arm-timeout SECONDS] [--project-root DIR]
    purlin_run.py (--test | --ci) --from-report PATH ... [--machine NAME]
                  [--system windows|macos|linux] [--on-commit COMMIT]
                  [--from-report PATH ... ...] [--commit] [--project-root DIR]
    purlin_run.py --list [--feature NAME ... | --all | --against [REF]]
                  [--json] [--project-root DIR]
    purlin_run.py --help | -h

`--list` prints what a run would start and starts nothing:
`scripts/run/listing.py` is what it does.

`--from-report` records the reports a build already wrote and starts no
test: `scripts/run/intake.py` is what it does. It goes with none of
`--audit`, `--clean`, `--all`, `--settle` and `--feature`. With no
`--machine` the results are recorded as run on this machine.

**Before anything runs.** With no `.purlin/config.json` the run says so,
names `purlin:init`, writes nothing and exits 1. A settings file that cannot
be read is named with its cause the same way (`config_problem`). In a
project Purlin 0.9.5 set up and nobody upgraded (`set_up_by_095`) it names
`purlin:init --update` the same way. Where the plugin is older than the
project (`status.older_plugin`) it prints that line alone the same way. With
the `tests` setting empty, where
it detects one test tool it knows, it writes that tool's entry
(`frameworks.suggest`), says so in one line, and the run goes on: it asks
nothing, and commits the setting only as `--commit` commits the rest of the
work. Where it detects several it prints each one's entry, writes nothing and
exits 1, unless `--write-tests` is given, which writes them all; `--ci`, which
changes no file of the project but its evidence, does the same for one. Where
it detects no tool it says to write the command, writes nothing and exits 1.

**Which features run.** `--feature` names them. `--all`, under `--test` and
`--audit`, covers every feature: it runs each one `fingerprint.carry_plan`
answers `run` for, a feature whose spec, code or tests changed since its
last results here, one whose results here are not all passes, one with
results from a report that holds no time of its own
(`evidence.carried_plan`), and every anchor, and it carries every other
feature forward (`carry_forward`): the feature's section is recorded again
on this run's commit, each result marked `carried` with the commit, time,
machine and person of the run that took it. It carries a section another system or another source wrote the
same way, into that section, where it was taken over the spec, code and
tests as they are now. The run then prints how many features it ran and how
many it reused. `--clean`, with `--test`, runs every test of every
feature and carries nothing. With none of these, `--test` and `--audit` run
the features the change touched:
`fingerprint.selection` selects a feature with no section for this
operating system, one whose newest such section was taken over another
spec, code or tests, one whose current section leaves a rule the status
counts under `rules to test`, one with an untracked file beside its tests that no
part of its fingerprint covers, and one whose spec names no files. Before anything runs the run
prints what it selected and why, what it skipped, and each untracked file
that selected a feature; with nothing selected it says so and runs no test.
What it skipped is left as it was, and `purlin:test --clean` runs it too.
`--ci` with no feature named runs every feature that has a proof tagged
`@env` for this machine's system.

**Slow proofs.** `--test` and `--audit` without `--all` never start a test
whose every marker names a proof tagged `@slow` (`slow_plan`), but for the
proofs of the rules `--settle` names (`settled_proofs`), whose tests start
with the feature's other tests: the test is
left out through its own tool's option (`frameworks.leave_out`), the run
says which proofs it left out, lists each as `not run`, and keeps the
result the section it replaces holds for it where that section was taken
over the same spec, code and tests, marked `carried` with the commit, time,
machine and person of the run that took it (`keep_slow_results`). `--all`,
`--clean` and `--ci` start every test of each feature they run, an AI
proof's apart. A slow test a suite's command cannot leave out is started,
and the run says so.

**AI proofs.** A proof tagged `@ai(<model>, ...)` is a slow proof whose test
starts `scripts/ai/purlin_ai.py`. Every run leaves its test out of the
suites. A run that starts slow proofs, `--all`, `--clean`, `--ci` for the
proofs it answers for and `--settle` for the rules it names, then starts
each such test alone (`proof_result`), for each model the tag names, as
many times as the proof's `runs=` says, else the `runs` setting, else 3
(`run_ai_proofs`). Before each start it empties the folder
`.purlin/runtime/ai/<feature>/<PROOF-N>/<model>/<n>`, prints `Running
<feature> <PROOF-N> on <model>, <i> of <n>`, and sets `PURLIN_AI`, the path
of the helper, `PURLIN_AI_MODEL` and `PURLIN_AI_OUT`, the folder. Every run
is recorded under its model, pass or fail, with the sha256 of its folder,
and the proof passes on a model where every run passed, or, where its tag
sets a pass bar with `pass=`, where at least that many did. A run whose record
says a model gave no answer reads `not run`: the run prints one `model not
reached` warning for that model, starts no further test on it, and exits as
it would have without it. Outside `--clean` and `--ci`, a model that holds
a complete result, pass or fail, in the section the run replaces over the
same spec, code and tests, is kept and marked `carried`, and only the other
models start: a failure stays until one of those changes or `--clean` starts
it again. The sets of runs a later one replaced stay under `earlier`.
A run that leaves the test out keeps the whole entry the same way. What a
suite's own pass saw of such a test, where its command cannot leave it out,
is no result of the proof.

**How the tests run.** The settings file names the project's own suites
under `tests`, each with its command, where its report lands, the report's
format and the globs its test files live under. The run runs each suite's
own command, reads the report it wrote, and ties every result to the marker
comments above its test (`scripts/run/reports.py`,
`references/formats/marker_format.md`). Every run gives `{files}` the test
files that carry a marker of a feature it runs, and starts no suite that
has none; a run over every feature hands over every marked file. Where the
command with its files would be longer than `COMMAND_LIMIT` characters the
suite is started with no file list, and the run says so. Before each suite
starts the run prints `Running <suite>: <the command as run>`. A test file
the suites' `files` patterns match that carries no marker is never handed
over, and a `--test` or `--audit` run with `--all` says how many there are,
after the `Markers:` line (`unmarked_line`); the files of a suite started
with no file list, which runs them all, are not counted.

`--test` is what `purlin:test` runs: the suites run, and the run writes this
operating system's section of `.purlin/evidence/local/<feature>.json` for
every feature it covered. After the `Markers:` line it prints each test
comment whose proof's wording changed after the test was last changed
(`wording.stale_comments`). It names each rule that fails or has no test,
with the command that fixes it, and ends on the status table, the summary
sentence and `Left to do`, which count every rule under `specs/`. It writes
and does not commit. `--commit` makes two commits under the person's own
identity: the specs of the features run, the test files carrying their
markers and the settings file, then the evidence, which names the first;
nothing here ever pushes. Where files are still not committed after them,
the run names up to ten and says to commit them and run again
(`uncommitted_lines`). A section's `commit` is the first of those
commits where `--commit` made one, else `HEAD` when the run started.

`--test` with `--all` or `--clean` also keeps an audited anchor current. Any
change to the project ends an anchor's audit results, and no bug is planted
for an anchor's rule, so once the anchors' tests have run the spot tests read
again each rule of an anchor that passes and holds an audit entry, with no
model asked (`audit_run.read_anchors_again`), and the run prints
`Anchors: the spot tests read <n> audited rules again. <s> spot-checked, <w>
weak.` An anchor never audited is left as it is.

`--audit` is what `purlin:audit` runs: the tests, as `--test` runs them, then
the audit (`scripts/review/audit_run.py`): the spot tests, the planted bugs
and the model's reading, written into the same evidence file under `audit`,
which `--commit` commits the same way. With features named it reads their
rules; otherwise every feature's, and `--all` reads every passing rule again.

`--settle RULE-N`, given once per rule beside `--audit` and exactly one
`--feature`, is what `purlin:audit <feature> RULE-N --settle` runs: the
feature's tests, those of the slow proofs of the rules named among them,
then the audit of the rules named alone, each bug it keeps
as `survived` planted again and its proof's test run as it stands
(`references/review_criteria.md`, "Settling a finding"). Without `--audit`,
without `--feature` or with two features it is refused, exit 2; a rule the
feature's spec does not have is named, exit 1. Both before anything runs.

`--sound PROOF-N`, given once per proof beside `--settle`, says that proof's
test was read against the proof and judged to assert what it names already.
A settle is refused for a proof whose test is as it was when its bug got
past it; for a proof named here it goes on, and the evidence records that
the test was not changed. Without `--settle` it is refused, exit 2; a proof
that is no proof of a rule `--settle` names, or that keeps no bug as
`survived`, is named, exit 1. Both before anything runs.

`--ci` is what a project's own run on another system runs. It answers only
for the proofs tagged `@env` for this machine's own system: a feature with
none is not run, `{files}` is the test files carrying those proofs' markers,
a suite with no such file is not started, and only those markers count for
missing evidence and for the exit code. A file holding other tests beside
them is started whole, and the results of the others are neither written nor
counted. It writes this system's section of
`.purlin/evidence/ci/<feature>.json`, listing those proofs and the rules they
prove, on whatever branch it runs. `--commit` makes one commit of the files
under `.purlin/evidence/ci/`, under the git identity set in that checkout;
nothing here pushes. The audit is not called there.

**Projects below** (`references/projects.md`). `--project <name|path>`
runs the command in the project below of that name or path, as if started
there. `--all-projects` runs it in each project below, deepest first, each
in its own process with its own commits, then here, and prints one line per
project below (`project_line`), the whole output of each that is not met,
then this project's own; its exit code is the highest. A `--feature`
`<name>:<spec>`, or a spec name this project lacks and one project below
holds, runs there as `--project` would, after the line `<spec> is in the
project <path>.`; a name two projects below hold, or features of two
projects, are refused with exit 2. A suite's `cwd` is
the folder its command runs in, a path from the git top folder; the paths
it is handed and its report's names are then from that folder
(`suite_folder`, `reports.from_folder`). In a child, `--test --all` also
proves the parts over it of the anchors it inherits that its commits put
out of date (`prove_inherited_parts`), and its evidence commit carries the
evidence files it wrote for them.

Under `--test` and `--audit` a proof the spec tags `@env` for another
operating system reads `not run`, whatever its test did here. The run counts
those proofs in one line per system and names `purlin:test` on that system.

No suite ever reads this process's stdin, and none may ask git for a
password: a pipeline is nobody's terminal, and a command that stops for an
answer holds the whole run until the job limit cancels it. Every suite also
gets `--arm-timeout` seconds, 3600 by default; past it the suite is killed,
what it printed is kept, the run reports the timeout as missing evidence and
carries on.

Exit codes for `--test`: 0 everything asked happened; 1 a tied test failed
or did not run, evidence is missing, a marker names nothing a spec has, a
spec writes a number twice or holds a merge-conflict line, there is no
settings file or it cannot be read, an older Purlin set the project up and
it was not upgraded, the plugin is older than the project, or no test
command is set and none was written; 2 the
command line was
wrong. A test comment to correct sets no code. `--audit` exits as its tests
do, whatever the audit found, or 1 where the audit stopped because the
project changed while the audit ran. `--help` and `-h` print the usage
to stdout and exit 0. `--ci` exits 1 only when a test tied to a proof
tagged for its system failed or could not run.

The flow is one pass. Resolve the configuration and the suites, scan the
specs and the markers, run each suite, then check two things no test
framework reports on its own:

  loud failure A  a suite ran and left no report to read
  loud failure B  a marker of a feature this run covers has no passing or
                  failing result: its test was skipped, no case in the report
                  is its test, or no test follows the marker. An anchor's
                  test skipped with a reason starting `nothing to check:` has
                  its result. A test the report holds under a name that
                  differs from its title only by white space, quotes or
                  joined pieces is named with both names.

Both are silent in every test framework there is. A marker that names a
feature, a proof or a rule no spec has, or names a rule that has proofs, is
printed by file and line and fails the run.
`references/formats/evidence_format.md` is the shape of what the run then
writes.
"""

import contextlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_MCP_DIR = os.path.join(os.path.dirname(_HERE), 'mcp')
_REVIEW_DIR = os.path.join(os.path.dirname(_HERE), 'review')
for _path in (_MCP_DIR, _REVIEW_DIR, _HERE):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from config_engine import (config_problem, resolve_config,     # noqa: E402
                           update_config)
from purlin import (collisions as collisions_module,          # noqa: E402
                    console as console_module,
                    covering as covering_module,
                    evidence as evidence_reader,
                    fingerprint as fingerprint_module,
                    frameworks as frameworks_module,
                    markers as markers_module,
                    notices,
                    payload as payload_module,
                    project as project_module,
                    projects as projects_module,
                    specs as specs_module,
                    status as status_module,
                    wording as wording_module)
from purlin import locks as locks_module                       # noqa: E402
from purlin import outputs as outputs_module                   # noqa: E402
from purlin import states as states_module                     # noqa: E402
import evidence as evidence_writer                             # noqa: E402
import reports as reports_module                               # noqa: E402

LOG_PATH = os.path.join('.purlin', 'runtime', 'run.log')

USAGE = (
    'Usage: purlin_run.py [--feature NAME ... | --all] (--test | --ci) '
    '[--commit] [--write-tests] [--arm-timeout SECONDS] [--project-root DIR]\n'
    '       purlin_run.py --clean --test [--commit] [--write-tests] '
    '[--arm-timeout SECONDS] [--project-root DIR]\n'
    '       purlin_run.py [--feature NAME ... | --all] --audit [--commit] '
    '[--write-tests] [--arm-timeout SECONDS] [--project-root DIR]\n'
    '       purlin_run.py --feature NAME --audit --settle RULE-N '
    '[--settle RULE-N ...] [--sound PROOF-N ...] [--commit] [--write-tests] '
    '[--arm-timeout SECONDS] [--project-root DIR]\n'
    '       purlin_run.py (--test | --ci) --from-report PATH ... '
    '[--machine NAME] [--system windows|macos|linux] [--on-commit COMMIT] '
    '[--from-report PATH ... ...] [--commit] [--project-root DIR]\n'
    '       purlin_run.py --list [--feature NAME ... | --all | '
    '--against [REF]] [--json] [--project-root DIR]\n'
    '       purlin_run.py (--project NAME|PATH | --all-projects) '
    '<any form above>')

# What the run says about the proofs tagged for an operating system it is
# not on, one line per system, each in the words a person reads. A proof
# with no test tied to it is not counted: it has its rule's no-test line.
NEEDS_ONE = '1 proof needs it, and this machine is %s.'
NEEDS_MANY = '%d proofs need it, and this machine is %s.'

# How long one arm may take before it is killed. An hour is longer than any
# shipped suite and far shorter than a hosted pipeline's six-hour job limit, so
# a stuck arm ends as a named piece of missing evidence rather than as a
# cancelled job with an empty log.
ARM_TIMEOUT_DEFAULT = 3600

# What `_run` returns when it killed the command.
TIMED_OUT = 'timed out'

# How many lines of a failing suite's own output the run prints. Everything a
# suite prints is captured into the run log, which a job log never shows, so a
# suite that exits non-zero or is killed would otherwise leave a reader with a
# failure and no reason. Sixty lines carry the summary and the first failing
# assertion of every framework init writes a command for.
ARM_TAIL_LINES = 60

# What the run says, and does not run, before any test.
SETTINGS_PATH = os.path.join('.purlin', 'config.json')
NO_SETTINGS = ('No .purlin/config.json here, so nothing ran. Run purlin:init '
               'to write it.')
SET_UP_BY_AN_OLDER_PURLIN = (
    'This project was set up by an older Purlin and not upgraded, so nothing '
    'ran. Run purlin:init --update.')
NO_TEST_COMMAND = ('No test command is set in .purlin/config.json, so nothing '
                   'ran.')
SUGGESTED_FOR = 'Suggested for %s: %s'
SUGGESTED_SETTING = 'Suggested tests setting: %s'
SET_THEM = ('Write the entries this project uses under tests in '
            '.purlin/config.json, or run purlin:test --write-tests to write '
            'them all.')
NO_TEST_TOOL = ('No test command is set and no test tool Purlin knows was '
                'found, so nothing ran. Write the command that runs the '
                'tests under tests in .purlin/config.json, then run '
                'purlin:test.')

# A spec named on the command line that the project does not have.
NO_SUCH_SPEC = ('purlin: no spec named %s under specs/. Run purlin:status to '
                'see the specs this project has.')

# Features named on the command line that live in more than one project.
FEATURES_APART = ('purlin: the features named are in the projects %s. Run '
                  'the features of each project on their own.')

# A problem in the `tests` setting, then the step that puts it right.
SUITE_PROBLEM = ('purlin: %s. Fix the tests setting in .purlin/config.json, '
                 'then run purlin:test.')

# What the run says of each piece of evidence it could not take, each a
# line of the kind `evidence missing` with the step that puts it right. A
# suite's line is about `<suite> suite`: what it did, then what to do. The
# timeouts name the command the run was started by, `test` or `audit`.
SUITE = '%s suite'
# The exit codes that say a suite's command was stopped before its tests were
# done: the one `timeout` gives, a kill, a stop and an interrupt, and each
# signal as Python names it.
CUT_CODES = (124, 137, 143, 130, -9, -15, -2)
# What stopped it where that was not Purlin's own limit: the command's exit
# code and how long it ran, then where that limit is.
CUT_BY_COMMAND = ('Its own command stopped it after %d s%s, exit code %d. '
                  "That is not Purlin's limit, which is %d s.")
CUT_BY_COMMAND_DO = ("Raise the limit in the suite's run under tests in "
                     '.purlin/config.json, then run purlin:%s.')
# How many tests a suite cut short left with no result, and what became of
# what was recorded for them.
CUT_KEPT = ('%s suite: cut short. Tests with no result: %d. What was recorded '
            'for them stays as it was.')
TIMED_OUT_ON = 'It timed out after %d s on %s.'
TIMED_OUT_AFTER = 'It timed out after %d s.'
TIMED_OUT_DO = 'Run purlin:%s --arm-timeout <seconds>.'
NO_REPORT_DO = 'Check the suite in .purlin/config.json, then run purlin:test.'
# A suite its tool could not load: the exit code, the file with no result, or
# how many, and what to do.
NOT_LOADED = ('Its tests could not be loaded: it exited %d with no result for '
              '%s.')
NOT_LOADED_DO = ('No earlier result of the suite counts. Repair what its '
                 'output above shows, then run purlin:test.')
# Said once where another run of the project is reading its reports.
WAITING = 'Waiting for another run of this project to finish its suite.'
REPORTS_HELD = 'PURLIN_REPORTS_HELD'
# Said once where another commit came in while the tests ran: the commit they
# started on, then HEAD's.
MOVED_ON = ('Another commit came in while the tests ran. These results are '
            'recorded on %s, the commit they started on, and count as reused '
            'on %s.')
# Said of a feature whose spec, code or tests changed while its tests ran.
CHANGED_IN_RUN = ('Its results are recorded over the files the run started '
                  'on, so they read as out of date.')
# What to do about a marker whose test has no passing or failing result,
# which `evidence.NO_RESULT` names.
NO_RESULT_DO = 'Check that it ran and was not skipped, then run purlin:test.'
# The same for an AI proof's test that stopped before any model answered.
STOPPED_DO = 'Repair the test, then run purlin:test --all.'
# A marker whose test ran and is named differently in the report: the file,
# the marker's line and the report's name.
RAN_AS = 'The report names the test at %s:%d "%s".'
RAN_AS_DO = 'Write that as its title, then run purlin:test.'

# What the run prints as each suite starts, flushed before the tool starts:
# the suite and the command as run. An `exit` suite runs its command once
# per file, so its line keeps `{files}` and counts the files.
RUNNING = 'Running %s: %s'
RUNNING_EACH_ONE = 'Running %s: %s, for 1 file'
RUNNING_EACH = 'Running %s: %s, once for each of %d files'

# The longest command a suite is started with. Windows refuses a command
# line of more than 32,767 characters and Linux one argument of more than
# 131,072 bytes, and the whole command is one argument to bash; 30,000
# stays under both, and is the same on every system. A longer one is
# started with no file list.
COMMAND_LIMIT = 30000
TOO_MANY_FILES = ('The %s suite has %d test files, more than one command '
                  'line holds, so it runs with no file list.')

# What a `--commit` run says of the files still not committed after its
# commits, at most `UNCOMMITTED_SHOWN` named.
STILL_ONE = '1 file is still not committed:'
STILL_MANY = '%d files are still not committed:'
STILL_MORE = '  and %d more'
STILL_DO = ('Commit them, then run purlin:test --all --commit again: a '
            'sign-off needs results taken with nothing uncommitted.')
UNCOMMITTED_SHOWN = 10

# What the run says about each rule of the features it ran that fails or
# has no test, before the status: a line of the kind `Left to do` counts the
# rule under. A failing rule names its first failing test and counts the
# rest; a rule with proofs no test is tied to names them; a rule with no
# proof and no test says nothing more than its kind.
RULE_FAILS = '%s fails.'
RULE_FAILS_MORE = '%s and %d more fail.'
NO_TEST_FOR_ONE = '%s has no test.'
NO_TEST_FOR_MANY = '%s have no test.'

# What a run that left slow proofs' tests out says before it starts, and
# what it says of each suite whose command could not leave them out.
LEFT_OUT_ONE = ('Left out 1 slow proof: %s. purlin:test --all runs it when '
                'it is due.')
LEFT_OUT_MANY = ('Left out %d slow proofs: %s. purlin:test --all runs them '
                 'when they are due.')
STARTED_SLOW = ('Started %s in the %s suite: its command gives Purlin no way '
                'to leave one test out.')

# What a run over every feature says where it reused features' results:
# `RAN` without its full stop, then for how many features and the run that
# reuses none. Then one line per other system whose results it reused, the
# system in the words a person reads.
RAN = 'Ran %s on %s.'
AND_REUSED = ' and reused the results of %d. purlin:test --clean runs every test.'
REUSED_SYSTEM = 'Reused the %s results of %s.'

# The start of the reason an anchor's test skips with where the project has
# nothing it checks (`reports RULE-32`).
NOTHING_TO_CHECK = 'nothing to check:'

# What the run says about the markers it read, once per run.
TIED_LINE = 'Markers: %d tied to a test, %d not tied.'
# What a run with `--all` says, after that line, of the test files the suites'
# `files` patterns match that carry no marker: no run hands one to its suite.
UNMARKED_ONE = '1 test file carries no marker and was not run.'
UNMARKED_MANY = '%d test files carry no marker and were not run.'



# ---------------------------------------------------------------------------
# The command line
# ---------------------------------------------------------------------------

# The flags that say something of the reports of the `--from-report` before
# them, and the key `intake` reads each under.
REPORT_FACTS = {'--machine': 'machine', '--system': 'system',
                '--on-commit': 'commit'}
# `--from-report` beside a flag it cannot go with: the flag.
FROM_REPORT_REFUSED = '--from-report records reports; it cannot run with %s'
# `--list` beside a flag of a run, and `--against` beside a way of naming
# the features: the flag. Then a flag that only `--list` takes.
LIST_REFUSED = '--list starts nothing and writes nothing; it cannot run with %s'
AGAINST_REFUSED = '--against lists what the branch changed; it cannot run with %s'
GOES_WITH_LIST = '%s goes with --list'


class Args(object):
    """One parsed invocation, or the reason it could not be parsed."""

    def __init__(self):
        self.features = []
        self.all = False
        self.clean = False          # run every test and carry nothing
        self.action = None          # 'test', 'audit' or 'ci'
        self.commit = False
        self.settle = []            # the rules `--settle` names, in order
        self.sound = []             # the proofs `--sound` names, in order
        self.write_tests = False
        self.arm_timeout = ARM_TIMEOUT_DEFAULT
        self.project_root = '.'
        self.project = None         # `--project`: a project below, by name or path
        self.all_projects = False   # `--all-projects`: every project below too
        self.from_report = []       # `--from-report`: report files to record
        # Beside each, what `--machine`, `--system` and `--on-commit` say of
        # it.
        self.report_facts = []
        self.list = False           # `--list`: print what a run would start
        self.json = False           # `--json`, with `--list`
        # `--against`, with `--list`: the ref, '' where none was given, or
        # None without the flag.
        self.against = None
        self.help = False
        self.error = None


def parse_args(argv):
    args = Args()
    actions = []
    index = 0
    while index < len(argv):
        token = argv[index]
        if token in ('--help', '-h'):
            args.help = True
            return args
        if token == '--feature':
            index += 1
            if index >= len(argv):
                args.error = '--feature needs a name'
                return args
            args.features.append(argv[index])
        elif token == '--all':
            args.all = True
        elif token == '--clean':
            args.clean = True
        elif token in ('--test', '--audit', '--ci'):
            actions.append(token[2:])
        elif token == '--commit':
            args.commit = True
        elif token == '--settle':
            index += 1
            if index >= len(argv):
                args.error = '--settle needs a rule, as RULE-N'
                return args
            if argv[index] not in args.settle:
                args.settle.append(argv[index])
        elif token == '--sound':
            index += 1
            if index >= len(argv):
                args.error = '--sound needs a proof, as PROOF-N'
                return args
            if argv[index] not in args.sound:
                args.sound.append(argv[index])
        elif token == '--write-tests':
            args.write_tests = True
        elif token == '--arm-timeout':
            index += 1
            value = argv[index] if index < len(argv) else ''
            if not value.isdigit() or int(value) < 1:
                args.error = '--arm-timeout needs a whole number of seconds'
                return args
            args.arm_timeout = int(value)
        elif token == '--project':
            index += 1
            if index >= len(argv) or not argv[index].strip():
                args.error = '--project needs a project\'s name or path'
                return args
            args.project = argv[index]
        elif token == '--all-projects':
            args.all_projects = True
        elif token == '--from-report':
            index += 1
            if index >= len(argv) or not argv[index].strip():
                args.error = '--from-report needs a report file or folder'
                return args
            facts = {}
            while True:
                args.from_report.append(argv[index])
                args.report_facts.append(facts)
                if index + 1 >= len(argv) or argv[index + 1].startswith('-') \
                        or not argv[index + 1].strip():
                    break
                index += 1
        elif token in REPORT_FACTS:
            index += 1
            value = argv[index].strip() if index < len(argv) else ''
            if not value or value.startswith('-'):
                args.error = '%s needs a value' % token
                return args
            if not args.report_facts:
                args.error = '%s goes after --from-report' % token
                return args
            if token == '--system' and value not in evidence_reader.PLATFORMS:
                args.error = '--system needs windows, macos or linux'
                return args
            # The paths of one `--from-report` share one object.
            args.report_facts[-1][REPORT_FACTS[token]] = value
        elif token == '--list':
            args.list = True
        elif token == '--json':
            args.json = True
        elif token == '--against':
            args.against = ''
            if index + 1 < len(argv) and not argv[index + 1].startswith('--'):
                index += 1
                args.against = argv[index].strip()
        elif token == '--project-root':
            index += 1
            if index >= len(argv):
                args.error = '--project-root needs a directory'
                return args
            if not argv[index].strip():
                # An empty value would become the working directory, because
                # that is what `os.path.abspath('')` answers, so a caller whose
                # variable did not get set would run against whatever tree the
                # run was started in. Naming the flag is the only safe answer.
                args.error = '--project-root needs a directory, not an empty '\
                             'value'
                return args
            args.project_root = argv[index]
        else:
            args.error = 'unknown argument %s' % token
            return args
        index += 1

    if args.list and not actions:
        # What it lists is what `--test` would run.
        actions.append('test')
    if len(actions) != 1:
        args.error = 'name exactly one of --test, --audit and --ci'
        return args
    args.action = actions[0]
    args.error = _list_refusal(args)
    if args.error:
        return args
    if args.all and args.features:
        args.error = 'name features or --all, not both'
        return args
    if args.clean and args.action != 'test':
        args.error = '--clean goes with --test'
        return args
    if args.clean and args.features:
        args.error = 'name features or --clean, not both'
        return args
    # `--clean` covers every feature, as `--all` does.
    args.all = args.all or args.clean
    if args.settle and args.action != 'audit':
        args.error = '--settle goes with --audit'
        return args
    if args.settle and len(set(args.features)) != 1:
        args.error = '--settle needs exactly one --feature'
        return args
    if args.sound and not args.settle:
        args.error = '--sound goes with --settle'
        return args
    if args.from_report:
        # It records reports a build wrote: it chooses no feature and
        # starts nothing.
        for flag, given in (('--audit', args.action == 'audit'),
                            ('--clean', args.clean),
                            ('--all', args.all),
                            ('--settle', bool(args.settle)),
                            ('--feature', bool(args.features))):
            if given:
                args.error = FROM_REPORT_REFUSED % flag
                return args
    return args


def _list_refusal(args):
    """What is wrong with the flags of `--list`, or None."""
    if not args.list:
        for flag, given in (('--json', args.json),
                            ('--against', args.against is not None)):
            if given:
                return GOES_WITH_LIST % flag
        return None
    for flag, given in (('--audit', args.action == 'audit'),
                        ('--ci', args.action == 'ci'),
                        ('--clean', args.clean),
                        ('--commit', args.commit),
                        ('--write-tests', args.write_tests),
                        ('--settle', bool(args.settle)),
                        ('--sound', bool(args.sound)),
                        ('--from-report', bool(args.from_report))):
        if given:
            return LIST_REFUSED % flag
    if args.against is not None:
        for flag, given in (('--all', args.all),
                            ('--feature', bool(args.features))):
            if given:
                return AGAINST_REFUSED % flag
    return None


# ---------------------------------------------------------------------------
# The operating system, and the proofs another one owns
# ---------------------------------------------------------------------------

def host_os():
    """`windows`, `macos` or `linux` for the machine this run is on.

    The reader package answers it, so the platform a run writes into its
    evidence and the platform a cell reads back out are the same string.
    """
    return evidence_reader.host_os()


def foreign_env_proofs(features, selected, os_name):
    """`[(feature, proof_id, env)]` for proofs another operating system owns."""
    out = []
    for name in selected:
        info = features.get(name) or {}
        for proof_id in sorted(info.get('proofs', {})):
            env = info['proofs'][proof_id].get('env')
            if env and env != os_name:
                out.append((name, proof_id, env))
    return out


def needs_lines(foreign, index, os_name):
    """One line per other system that proofs with a tied test wait on.

    `foreign` is `foreign_env_proofs`' answer and `index` the markers this
    run tied to tests. The systems come in the reader's order.
    """
    counts = {}
    for feature, proof_id, env in foreign:
        if index.get((feature, proof_id)):
            counts[env] = counts.get(env, 0) + 1
    here = evidence_reader.os_word(os_name)
    lines = []
    for env in evidence_reader.PLATFORMS:
        count = counts.get(env)
        there = evidence_reader.os_word(env)
        if count:
            lines.append(notices.line(
                'other_system', there,
                NEEDS_ONE % here if count == 1 else NEEDS_MANY % (count, here),
                notices.run('purlin:test on %s' % there)))
    return lines


def tagged_here(features, selected, os_name):
    """`{(feature, proof_id)}` for the proofs tagged `@env` for `os_name`.

    What a `--ci` run answers for: it runs only the tests tied to these
    proofs, and a feature with none of them is not run.
    """
    return {(name, proof_id) for name in selected
            for proof_id, proof in ((features.get(name) or {})
                                    .get('proofs') or {}).items()
            if proof.get('env') == os_name}


# ---------------------------------------------------------------------------
# The suites
# ---------------------------------------------------------------------------

def arm_environment(extra=None):
    """The environment every suite and every engine is given.

    `GIT_TERMINAL_PROMPT=0` makes git fail instead of asking for a password.
    A hosted pipeline is nobody's terminal, so the question would never be
    answered and the run would sit there until the job limit cancelled it.
    """
    environment = dict(os.environ)
    environment['GIT_TERMINAL_PROMPT'] = '0'
    environment.update(extra or {})
    return environment


def bash_command():
    """The bash that runs a suite's command, found rather than taken from PATH.

    Everywhere but Windows the answer is `bash` on PATH. On Windows PATH
    normally finds `C:\\Windows\\System32\\bash.exe` first, and that is not a
    shell at all: it is the launcher for the Windows Subsystem for Linux,
    which on a machine with no distribution installed prints "Windows
    Subsystem for Linux has no installed distributions" and exits 1 before it
    has read the command. Every hosted Windows machine is such a machine.

    Git for Windows ships a real bash beside its own git, so the answer there
    is found from git: `<install>/bin/bash.exe`, next to `<install>/cmd/git.exe`
    or `<install>/bin/git.exe`. The usual install directories are tried after
    that, and `bash` is the last resort, because a machine that has a working
    bash on PATH and no Git for Windows is better served by trying it than by
    refusing to run.
    """
    if os.name != 'nt':
        return 'bash'
    candidates = []
    git = shutil.which('git')
    if git:
        install = os.path.dirname(os.path.dirname(git))
        candidates.append(os.path.join(install, 'bin', 'bash.exe'))
    for variable in ('ProgramFiles', 'ProgramW6432', 'ProgramFiles(x86)',
                     'LOCALAPPDATA'):
        base = os.environ.get(variable)
        if base:
            candidates.append(os.path.join(base, 'Git', 'bin', 'bash.exe'))
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return 'bash'


def command_line(command):
    """The line the run log names a command by, before its output."""
    return '$ %s' % ' '.join(command)


def _end_group(pid):
    """End every process still in the process group `pid` leads. A group
    with nothing left in it is no error."""
    try:
        os.killpg(pid, signal.SIGKILL)
    except OSError:
        pass


def _run(command, project_root, log, timeout, environment=None,
         keep_stdout=False, own_group=False):
    """Run one command in the project root, echoing it and its output.

    The command gets no stdin: a pipeline is nobody's terminal, and a prompt
    nobody answers is a run that never ends. It gets `timeout` seconds; past
    them it is killed, whatever it printed is kept, and `TIMED_OUT` comes
    back so the caller names the timeout as missing evidence. With
    `keep_stdout` the answer is `(code, stdout)`, for a suite whose report
    is its standard output.

    With `own_group` the command starts in a process group of its own, and
    every process still in that group once the command has returned or
    passed its limit is ended: the audit asks for it, so a process a planted
    bug started does not outlive it. A process that left the group is not
    reached. Windows has no such group, and nothing is ended there.
    """
    log.append(command_line(command))
    own_group = own_group and os.name != 'nt'
    try:
        process = subprocess.Popen([*command], cwd=project_root,
                                   stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True,
                                   encoding='utf-8', errors='replace',
                                   env=environment or arm_environment(),
                                   start_new_session=own_group)
    except (OSError, subprocess.SubprocessError) as error:
        log.append(str(error))
        return (127, '') if keep_stdout else 127
    timed_out = False
    try:
        with process:
            try:
                stdout, stderr = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                process.kill()
                if own_group:
                    # Before its output is read to the end: a process of
                    # the group that holds a stream open would keep it open.
                    _end_group(process.pid)
                stdout, stderr = process.communicate()
            except BaseException:
                # As `subprocess.run` does: the command is not left running
                # where the wait for it was interrupted.
                process.kill()
                raise
    except (OSError, subprocess.SubprocessError) as error:
        log.append(str(error))
        return (127, '') if keep_stdout else 127
    finally:
        if own_group:
            _end_group(process.pid)
    for stream in (stdout, stderr):
        if stream:
            log.append(stream if timed_out else stream.rstrip('\n'))
    if timed_out:
        log.append('timed out after %d s' % timeout)
        return (TIMED_OUT, '') if keep_stdout else TIMED_OUT
    if keep_stdout:
        return process.returncode, stdout or ''
    return process.returncode


def print_arm_output(name, text):
    """Print the tail of one suite's captured output, as soon as it failed.

    The suites write into the run log, which is a file on the machine and
    never reaches a job log, so a suite that exits non-zero or is killed
    reads there as a bare exit code. This puts the last `ARM_TAIL_LINES`
    lines of that suite's own output on stdout, flushed, before the
    missing-evidence lines, so the reason is in the job log every time.
    """
    lines = text.splitlines()
    print('--- %s output (last %d lines) ---' % (name, ARM_TAIL_LINES))
    if lines:
        for line in lines[-ARM_TAIL_LINES:]:
            print(line)
    else:
        print('The %s suite printed nothing.' % name)
    print('--- end of %s output ---' % name)
    sys.stdout.flush()


class SuiteRun(object):
    """What running one suite left: its outcomes, its failures, its log."""

    def __init__(self, suite):
        self.suite = suite
        self.outcomes = {}        # (path, test line) -> [outcome]
        self.reasons = {}         # (path, test line) -> [skip reason]
        self.ran_as = {}          # (path, test line) -> the report's name
        self.file_results = {}    # path -> pass | fail, for an exit suite
        self.hashes = {}          # report file -> the sha256 of its bytes
        self.failures = []
        self.failed_tests = False  # it ran, and at least one test failed
        self.not_loaded = []       # the files its tool could not load
        self.cut = False           # stopped before its tests were done
        self.problems = []
        self.log = ''
        self.output = ''

    def keep_log(self, entries, commands):
        """Keep what the suite's commands logged: `log` whole, and `output`
        without the line naming each of `commands`, so the tail a failing
        suite prints is what the suite itself printed."""
        named = {command_line(command) for command in commands}
        self.log = '\n'.join(entries)
        self.output = '\n'.join(entry for entry in entries
                                if entry not in named)


def suite_folder(project_root, suite):
    """`(folder, lead)`: where a suite's command runs, its `cwd` or the
    project folder, and the project folder's path from there, `/`
    separated and ending `/`, `''` where the two are one. `{files}` and
    `{report}` are handed over from that folder, each path being `lead`
    and its path from the project folder."""
    return (getattr(suite, 'cwd', None) or project_root,
            getattr(suite, 'lead', '') or '')


def _led(lead, paths):
    return [lead + path for path in paths] if lead else list(paths)


def run_suite(project_root, suite, files, log, timeout=ARM_TIMEOUT_DEFAULT,
              marked=None, action='test', option='', held=(), keep=False,
              environment=None, own_group=False):
    """Run one suite and read what it saw. A `SuiteRun`.

    `files` is the test files to hand `{files}`, or empty for a suite
    started with no file list. An `exit` suite runs its command once per file, `{files}` being
    that one file, and every file it matches when `files` is empty; each
    file passes when the command exits 0. Any other suite runs once and its
    report is read and tied to the markers in `marked`. `action` is the
    command the run was started by, `test` or `audit`, which a timeout
    names as the one to run again with a longer limit. `option` is the
    tool's own option that leaves the slow tests out, and `held` the files
    of an `exit` suite that are not run. With `keep`, each file the report
    was read from is kept under its sha256, `outputs.keep`, for a sign-off
    to commit with the package; the sha256 is taken either way.
    `environment` is the variables to add to what the suite's command gets
    (`arm_environment`). With `own_group` each command starts in a process
    group of its own, ended when the command is done (`_run`).
    """
    done = SuiteRun(suite)
    mark = len(log)
    environment = arm_environment(environment)
    folder, lead = suite_folder(project_root, suite)
    if suite.format == 'exit':
        paths = [path for path in list(files) or sorted(
            markers_module.test_files(project_root, [suite]))
            if path not in held]
        failed = []
        ran = []
        for path in paths:
            command = [bash_command(), '-c',
                       reports_module.command_for(suite, _led(lead, [path]))]
            ran.append(command)
            began = time.monotonic()
            code = _run(command, folder, log, timeout, environment,
                        own_group=own_group)
            if _cut_short(done, code, timeout, time.monotonic() - began,
                          action, path):
                continue
            done.file_results[path] = (reports_module.PASS if code == 0
                                       else reports_module.FAIL)
            if code != 0:
                failed.append(path)
        done.failed_tests = bool(failed)
        done.keep_log(log[mark:], ran)
        return done

    report = suite.report_path()
    with _report_alone(project_root, report, environment):
        reports_module.clear_report(project_root, report)
        command = [bash_command(), '-c', suite_command(suite, files, option,
                                                       lead)]
        began = time.monotonic()
        code, stdout = _run(command, folder, log, timeout, environment,
                            keep_stdout=True, own_group=own_group)
        done.keep_log(log[mark:], [command])
        _cut_short(done, code, timeout, time.monotonic() - began, action)
        done.failed_tests = code != 0 and not done.cut
        if option and code == frameworks_module.PYTEST_NOTHING_COLLECTED \
                and frameworks_module.tool_of(suite) == 'pytest':
            # Every test it was given was a slow one left out: nothing failed.
            done.failed_tests = False
        cases, problem = reports_module.read_report(suite.format, project_root,
                                                    report, stdout)
        if lead:
            # The report names each test from the folder the command ran in.
            cases = reports_module.from_folder(cases, lead)
        here = {path: found for path, found in (marked or {}).items()
                if markers_module.suite_of(path, [suite]) is suite}
        # `failed_tests` is false where pytest had nothing left to start.
        exited = done.failed_tests and code != \
            frameworks_module.PYTEST_NOTHING_COLLECTED
        if problem:
            if exited:
                _could_not_load(done, code, list(files) or sorted(here))
            # Loud failure A: the suite ran and there is no report to read. A
            # suite that exits non-zero over a report it wrote has only failing
            # tests, which the report itself says. One cut short has said so.
            if done.cut:
                return done
            done.failures.append(notices.line(
                'evidence_missing', SUITE % suite.name, problem, NO_REPORT_DO))
            return done
        for source, (sha, data, extension) in reports_module.sources(
                suite.format, project_root, report, stdout).items():
            done.hashes[source] = sha
            if keep:
                outputs_module.keep(project_root, data, extension)
    done.outcomes, done.problems = reports_module.tie(project_root, suite,
                                                      cases, here)
    done.reasons = skip_reasons(project_root, suite, cases, here)
    done.ran_as = reports_module.ran_as(project_root, suite, cases, here,
                                        done.outcomes)
    if done.cut:
        _drop_unfinished(done, suite, cases)
    seen = {path for path, _line in list(done.outcomes) + list(done.ran_as)}
    if exited:
        _could_not_load(done, code, [
            path for path in list(files) or sorted(here)
            if path not in seen and path in here and here[path].tests])
    return done


def _cut_short(done, code, timeout, seconds, action, path=None):
    """True where `code` says the suite `done` ran was stopped before its
    tests were done, which is then said on it with the limit that stopped
    it: Purlin's own, `timeout`, or the command's, after `seconds`."""
    if code == TIMED_OUT:
        why = (TIMED_OUT_ON % (timeout, path) if path
               else TIMED_OUT_AFTER % timeout)
        do = TIMED_OUT_DO % action
    elif code in CUT_CODES:
        why = CUT_BY_COMMAND % (round(seconds), ' on %s' % path if path
                                else '', code, timeout)
        do = CUT_BY_COMMAND_DO % action
    else:
        return False
    done.cut = True
    done.failures.append(notices.line('evidence_missing',
                                      SUITE % done.suite.name, why, do))
    return True


def _drop_unfinished(done, suite, cases):
    """Take out of `done`, a suite cut short, a test it was in the middle of:
    one of several cases whose last one may not be there. That is the test
    the report's last case belongs to and, in a `go test` stream, each whose
    own result is not there beside its subtests'. A failure stays."""
    last = cases[-1] if cases else None
    for key, found in list(done.outcomes.items()):
        names = [outcome.case.name for outcome in found]
        if suite.format == 'gotest':
            open_ended = all('/' in name for name in names)
        else:
            open_ended = any(outcome.case is last for outcome in found) \
                and any(name[-1:] in (']', ')') for name in names)
        if open_ended and reports_module.FAIL not in found:
            del done.outcomes[key]


def _could_not_load(done, code, files):
    """Say on `done`, a run of a suite that exited `code`, that its tool
    could load none of `files`, the test files it left no result for."""
    if files:
        done.not_loaded = files
        done.failures.append(notices.line(
            'evidence_missing', SUITE % done.suite.name, NOT_LOADED % (
                code, files[0] if len(files) == 1
                else '%d files' % len(files)), NOT_LOADED_DO))


@contextlib.contextmanager
def _report_alone(project_root, report, environment):
    """Hold the project's report files from before a suite starts until its
    report is read, so a run beside this one neither removes the report nor
    leaves its own to be read in its place. The other run waits. The lock
    goes with the process that holds it; a run that a test of this project
    starts finds it held above it, in `environment`, and takes none.
    `report` `-` names no file."""
    folder = os.path.realpath(os.path.join(project_root, '.purlin', 'runtime'))
    if report == '-' or os.environ.get(REPORTS_HELD) == folder:
        yield
        return
    with locks_module.held(project_root, 'reports.lock', WAITING):
        environment[REPORTS_HELD] = folder
        yield


def suite_command(suite, files, option='', lead=None):
    """The command `run_suite` starts a report suite with, as text: `files`
    and the report from the folder it runs in, `lead` being the project
    folder's path from there, the suite's own where none is given
    (`suite_folder`)."""
    lead = (getattr(suite, 'lead', '') or '') if lead is None else lead
    report = suite.report_path()
    if lead and report and report != '-':
        report = lead + report
    return reports_module.command_for(suite, _led(lead, files), report,
                                      option)


def running_line(project_root, suite, files, option='', held=()):
    """The line a run prints as a suite starts: its name and its command."""
    if suite.format != 'exit':
        return RUNNING % (suite.name, suite_command(suite, files, option))
    count = len([path for path in list(files) or sorted(
        markers_module.test_files(project_root, [suite]))
        if path not in held])
    return (RUNNING_EACH_ONE % (suite.name, suite.run) if count == 1
            else RUNNING_EACH % (suite.name, suite.run, count))


def skip_reasons(project_root, suite, cases, marked):
    """`{(path, test line): [reason, ...]}` for each marked test a case
    with a skip reason was tied to, the case tied as `reports.tie` ties it."""
    reasons = {}
    cache = {}
    for case in cases:
        reason = getattr(case, 'reason', None)
        if not reason:
            continue
        found = reports_module.locate(project_root, suite, case, marked, cache)
        if len(found) == 1:
            path, test = found[0]
            reasons.setdefault((path, test.line), []).append(reason)
    return reasons


def reason_of(status, reasons):
    """The reason a test that did not run gives, or None.

    Only a test whose every case skipped gives one, and only where each of
    them gave the same: one result reads one reason.
    """
    if status != reports_module.NOT_RUN or not reasons:
        return None
    return reasons[0] if len(set(reasons)) == 1 else None


def marker_results(scan, suites, runs, held=()):
    """`{(feature, id): [entry, ...]}` for every marker whose suite ran.

    Each entry is `{status, test_file, test_name, line, reason, held}`,
    `status` being `pass`, `fail` or `not run`, and `reason` the text a test
    that was skipped gave, or None. A test of a report also carries
    `reported`, what the report holds for its cases, `reports.reported`'s
    answer, None where it holds none. A test with no result that the report
    holds under another spelling of its title carries that name as `ran_as`. A test of a report also carries
    `errored`, true where it reads `fail` on an error and no failure. A marker no test follows gets no entry:
    the run reports it by file and line instead. `held` is the `(path, test
    line)` pairs of the slow tests the run left out, the line None for a
    file that is one test: each has its entry whether its suite started or
    not, `held` true unless the test ran all the same.
    """
    by_name = {run.suite.name: run for run in runs}
    index = {}
    for path in sorted(scan):
        found = scan[path]
        suite = markers_module.suite_of(path, suites)
        done = by_name.get(suite.name) if suite else None
        if suite is None:
            continue
        if found.whole:
            left_out = (path, None) in held
            if done is None and not left_out:
                continue
            status = (done.file_results.get(path, reports_module.NOT_RUN)
                      if done else reports_module.NOT_RUN)
            for marker in found.markers:
                index.setdefault(marker.key(), []).append({
                    'status': status, 'test_file': path,
                    'test_name': reports_module.test_name(path, None, 'exit'),
                    'line': marker.line, 'reason': None,
                    'held': left_out and status == reports_module.NOT_RUN})
            continue
        for test in found.tests:
            if not test.markers:
                continue
            left_out = (path, test.line) in held
            if done is None and not left_out:
                continue
            cases = done.outcomes.get((path, test.line), []) if done else []
            status = reports_module.result_of(cases)
            left_out = left_out and status == reports_module.NOT_RUN
            reason = None if left_out or done is None else reason_of(
                status, done.reasons.get((path, test.line)))
            for marker in test.markers:
                index.setdefault(marker.key(), []).append({
                    'status': status, 'test_file': path,
                    'test_name': reports_module.test_name(path, test,
                                                          suite.format),
                    'line': marker.line, 'reason': reason,
                    'held': left_out,
                    'errored': reports_module.errored(cases),
                    'reported': reports_module.reported(
                        cases, done.hashes if done else None),
                    'ran_as': (done.ran_as.get((path, test.line))
                               if done is not None and not cases else None),
                    'title': test.name})
    return index


# ---------------------------------------------------------------------------
# Slow proofs
# ---------------------------------------------------------------------------

class SlowPlan(object):
    """What a run does about the tests of the proofs tagged `@slow`.

    `held` is the `(path, test line)` pairs it leaves out, the line None for
    a file that is one test; `options` gives each suite's command the tool's
    own option that leaves them out; `started` is `{suite name: [path]}`
    for the slow tests a suite's command cannot leave out, one path per
    test; `proofs` is the `(feature, proof id)` pairs the held tests carry.
    """

    def __init__(self):
        self.held = set()
        self.options = {}
        self.started = {}
        self.proofs = set()

    def all_held(self, path, found):
        """True for a file every test of which is left out."""
        if found.whole:
            return (path, None) in self.held
        return bool(found.tests) and all((path, test.line) in self.held
                                         for test in found.tests)


def slow_plan(features, scan, suites, asked=(), only_ai=False):
    """The `SlowPlan` of a run: the tests its pass over the suites leaves out.

    A test is a slow proof's when it carries a marker and every marker it
    carries names a proof tagged `@slow`; a test that also carries another
    proof's marker is that proof's too, and runs. `asked` is the `(feature,
    proof id)` pairs a person asked for by name, the proofs of the rules a
    settle names: their tests are started like any other. An AI proof's
    test is left out whoever asked, since the run starts it on its own,
    once per model and per run (`run_ai_proofs`); with `only_ai`, the plan
    of a run that starts every slow test, it is the only kind left out.
    """
    proofs = {(name, proof_id): proof for name, info in features.items()
              for proof_id, proof in (info.get('proofs') or {}).items()}
    slow_ids = (set() if only_ai else
                {key for key, proof in proofs.items() if proof.get('slow')}
                - set(asked))
    slow_ids |= {key for key, proof in proofs.items() if proof.get('ai')}
    plan = SlowPlan()
    if not slow_ids:
        return plan

    def is_slow(markers):
        return bool(markers) and all(marker.key() in slow_ids
                                     for marker in markers)
    for suite in suites:
        slow, others = [], []
        for path in sorted(scan):
            found = scan[path]
            if markers_module.suite_of(path, suites) is not suite:
                continue
            if found.whole:
                (slow if is_slow(found.markers) else others).append(
                    (path, None))
                continue
            for test in found.tests:
                (slow if is_slow(test.markers) else others).append(
                    (path, test))
        option, held, started = frameworks_module.leave_out(suite, slow,
                                                            others)
        if option:
            plan.options[suite.name] = option
        if started:
            plan.started[suite.name] = [path for path, _test in started]
        for path, test in held:
            plan.held.add((path, test.line if test is not None else None))
            markers = scan[path].markers if test is None else test.markers
            plan.proofs.update(marker.key() for marker in markers)
    return plan


def settled_proofs(features, selected, rules):
    """The `(feature, proof id)` pairs of the rules `--settle` names, which
    are rules of the one feature selected; none without `--settle`."""
    if not rules or not selected:
        return set()
    by_rule = (features.get(selected[0]) or {}).get('proofs_by_rule') or {}
    return {(selected[0], proof_id) for rule in rules
            for proof_id in by_rule.get(rule) or ()}


def slow_lines(plan, selected, given, started=()):
    """What a run says of the slow proofs before it starts a suite.

    One line naming the proofs of the features it runs whose tests it left
    out, then one per suite it starts that holds a slow test its command
    cannot leave out. `given` is `{suite name: files}` for the suites the
    run starts, the files empty for a suite run whole. `started` is the AI
    proofs the run starts on their own after the suites: none is named as
    left out.
    """
    lines = []
    named = ['%s %s' % key for key in sorted(plan.proofs)
             if key[0] in selected and key not in started]
    if len(named) == 1:
        lines.append(LEFT_OUT_ONE % named[0])
    elif named:
        lines.append(LEFT_OUT_MANY % (len(named), ', '.join(named)))
    for name in sorted(plan.started):
        if name not in given:
            continue
        count = len([path for path in plan.started[name]
                     if not given[name] or path in given[name]])
        if count:
            lines.append(STARTED_SLOW % (
                '1 slow test' if count == 1 else '%d slow tests' % count,
                name))
    return lines


def recorded_results(project_root, name, os_name, fingerprint,
                     source='local', dirty=False, any_command=False):
    """`({(id, test): entry}, taken, why)`: every result the feature's
    section for this system in `source` holds, the run that took them, and
    what moved since, in the words of `evidence.KEPT_WHY`: [] where they
    count for a section made now, as `kept_results` says. With `any_command`
    another test command is no reason."""
    data = evidence_writer.read_file(project_root, source, name) or {}
    held = (data.get('platforms') or {}).get(os_name)
    if not isinstance(held, dict):
        return {}, {}, []
    why = fingerprint_module.differing_parts(held.get('fingerprint'),
                                             fingerprint)
    if not why and not fingerprint_module.same(held.get('fingerprint'),
                                               fingerprint):
        why = ['code']
    if not any_command and not fingerprint_module.same_command(
            held, getattr(fingerprint, 'command', None)):
        why.append('command')
    if held.get('dirty') is True and not dirty:
        why.append('dirty')
    return _listed(held), evidence_writer.taken_by(held), why


def kept_results(project_root, name, os_name, fingerprint, source='local',
                 dirty=False):
    """`({(id, test): entry}, taken)` for the feature's section for this
    system in `source`, where it was taken over `fingerprint` by the command
    that runs the feature's tests now (`same_command`): each proof
    entry it lists, and the `commit`, `at`, `machine` and `email` of the
    run that wrote it. `({}, {})` where there is no such section, and where
    it was taken with changes not committed and `dirty`, whether the one
    asked for is, is false: it did not run on what a commit holds."""
    found, taken, why = recorded_results(project_root, name, os_name,
                                         fingerprint, source, dirty)
    return ({}, {}) if why else (found, taken)


def _listed(section):
    """`{(id, test): entry}` for the proof entries of a section."""
    found = {}
    for listed in section.get('proofs') or ():
        if not isinstance(listed, dict):
            continue
        # A child's own result for a part of an anchor stands beside the
        # project's own for one test, and only where it did not pass.
        if (listed.get('id'), listed.get('test')) not in found \
                or listed.get('part'):
            found[(listed.get('id'), listed.get('test'))] = listed
    return found


def replaced_results(project_root, name, os_name, fingerprint,
                     source='local'):
    """`({(id, test): entry}, taken)` for the section this run replaces,
    where it was taken over the same spec, code and tests, by whatever
    command and with changes not committed or without: what a set of model
    runs keeps as `earlier` is read from it. A file a merge left conflicted
    is read from its first side holding such a section."""
    data = evidence_writer.read_file(project_root, source, name)
    for one in [data] if data else evidence_writer.read_conflicted(
            project_root, source, name):
        section = (one.get('platforms') or {}).get(os_name)
        if not isinstance(section, dict) or not fingerprint_module.same(
                section.get('fingerprint'), fingerprint):
            continue
        return {(entry.get('id'), entry.get('test')): entry
                for entry in section.get('proofs') or ()
                if isinstance(entry, dict)}, evidence_writer.taken_by(section)
    return {}, {}


def keep_slow_results(project_root, name, os_name, fingerprint, entries,
                      source='local', dirty=False, any_command=False):
    """`entries` with each held test given the result the feature's local
    section for this system already holds for it, where that section was
    taken over the same fingerprint.

    An entry whose `keep` is true is of a test this run or report has nothing
    to say of: a suite was cut short before it, could not be loaded (`load`)
    or its case is in no report given. Where its recorded result does not
    count, it is written beside the `not run` as `kept`
    (`evidence.kept_result`), so nothing recorded is lost and nothing passes
    on it. `any_command` is `recorded_results`'.

    A slow proof's result counts until the feature's spec, code or tests
    change, and a run that left its test out is no reason to drop it. Each
    such entry holds `carried`, the `commit`, `at`, `machine` and `email` of
    the run that took the result: the ones the result was already carried
    under, else that section's own. An AI proof's entry is kept whatever it
    reads, with its `models`, each marked `carried` the same way; one this
    run started, which holds `models` already, is left as the run made it.
    One that can be kept nothing of keeps what its models hold under
    `earlier` alone (`evidence.history_alone`).
    `source` is the folder whose section is read: `local`, or `ci` for a
    `--ci` run that records reports (`intake`). `dirty` says whether the section
    being made is taken with changes not committed.
    """
    if not any(entry.get('held') for found in entries.values()
               for entry in found):
        return entries
    recorded, taken, why = recorded_results(
        project_root, name, os_name, fingerprint, source, dirty, any_command)
    known = {} if why else recorded
    results = (reports_module.PASS, reports_module.FAIL,
               evidence_reader.NOTHING_TO_CHECK)
    out = {}
    replaced = None
    for marker_id, found in entries.items():
        out[marker_id] = []
        for entry in found:
            test = (marker_id, '%s::%s' % (entry.get('test_file', ''),
                                           entry.get('test_name', '')))
            lost = entry.get('keep') == 'load'
            listed = None if lost else known.get(test)
            before = recorded.get(test) or {}
            if entry.get('held') and 'models' not in entry and (
                    entry.get('keep') and (why or lost)
                    or isinstance(before.get('kept'), dict)):
                kept = evidence_writer.kept_result(
                    before, taken, why + ['load'] if lost else why)
                if kept:
                    entry = dict(entry, kept=kept)
            models = (listed or {}).get('models')
            if entry.get('held') and 'models' not in entry \
                    and listed is None:
                if replaced is None:
                    replaced = replaced_results(project_root, name, os_name,
                                                fingerprint, source)
                history = evidence_writer.history_alone(
                    (replaced[0].get((marker_id, '%s::%s' % (
                        entry.get('test_file', ''),
                        entry.get('test_name', '')))) or {}).get('models'),
                    replaced[1])
                if history:
                    entry = dict(entry, models=history)
            if not entry.get('held') or 'models' in entry or listed is None \
                    or not (listed.get('result') in results
                            or isinstance(models, list)):
                out[marker_id].append(entry)
                continue
            earlier = listed.get('carried')
            where = dict(earlier) if isinstance(earlier, dict) else dict(taken)
            if isinstance(models, list):
                entry = dict(entry, models=evidence_writer.carried_models(
                    models, taken))
            if listed['result'] == evidence_reader.NOTHING_TO_CHECK:
                if isinstance(listed.get('from_report'), dict):
                    entry = dict(entry, from_report=listed['from_report'])
                out[marker_id].append(dict(
                    entry, held=False, carried=where,
                    reported=listed.get('reported'), reason='%s %s' % (
                        evidence_reader.NOTHING_TO_CHECK_PREFIX,
                        listed.get('reason') or '')))
            elif listed['result'] in results:
                if isinstance(listed.get('from_report'), dict):
                    entry = dict(entry, from_report=listed['from_report'])
                out[marker_id].append(dict(entry, held=False, carried=where,
                                           reported=listed.get('reported'),
                                           status=listed['result']))
            else:
                # An AI proof no model has passed yet: still `not run`.
                out[marker_id].append(dict(entry, carried=where))
    return out


# ---------------------------------------------------------------------------
# One proof's own tests, started alone
# ---------------------------------------------------------------------------

def proof_result(project_root, feature, proof_id, tests, timeout=None,
                 environment=None, own_group=False):
    """Start one proof's own tests alone. `pass`, `fail`, `error` or `not
    run`.

    `tests` is the proof's tests as `[{file, name}]`, the name as the
    evidence spells it; with none, every test in `project_root` carrying
    the proof's marker. `fail` where a test of the proof's own ran and
    failed; `error` where one reads `fail` and each that does ended in an
    error its tool does not report as a failure; `pass` where every one
    reads `pass` and no suite reported a failure; else `not run`.
    `environment` is the variables to add to what each suite's command
    gets: the run sets an AI proof's model and folder there, and the audit
    the output to replay. With `own_group`, which the audit asks for, each
    command starts in a process group of its own and whatever is left in
    the group is ended when the command is done (`_run`).
    """
    return proof_run(project_root, feature, proof_id, tests, timeout,
                     environment, own_group=own_group)[0]


def proof_run(project_root, feature, proof_id, tests, timeout=None,
              environment=None, log=None, keep=False, own_group=False):
    """`(word, entries)` for one start of one proof's own tests: what
    `proof_result` answers, and `marker_results`' entry for each of those
    tests, which holds what the suite's report said of it.

    Each suite holding one of the tests runs its own command over their
    files, with every other marked test of those files left out where its
    tool can leave a test out by name (`_others_left_out`). `log` takes
    what the commands printed, and `keep` keeps each report read
    (`run_suite`).
    """
    suites, _problems = markers_module.read_suites(project_root)
    scan = markers_module.scan(project_root, suites)
    wanted_files = sorted({t['file'] for t in tests}) if tests else sorted(
        path for path, found in scan.items()
        if any(m.key() == (feature, proof_id) for m in found.markers))
    by_suite = {}
    for path in wanted_files:
        suite = markers_module.suite_of(path, suites)
        if suite is None:
            return 'not run', []
        by_suite.setdefault(suite.name, (suite, []))[1].append(path)
    if not by_suite:
        return 'not run', []
    log = [] if log is None else log
    runs = []
    for name in sorted(by_suite):
        suite, files = by_suite[name]
        runs.append(run_suite(
            project_root, suite, files, log,
            timeout=timeout or ARM_TIMEOUT_DEFAULT, marked=scan,
            action='audit', keep=keep, environment=environment,
            own_group=own_group,
            option=_others_left_out(suite, files, scan, feature, proof_id,
                                    tests)))
    entries = marker_results(scan, suites, runs).get((feature, proof_id), [])
    if tests:
        named = {(t['file'], t.get('name')) for t in tests}
        own = [e for e in entries if (e['test_file'], e['test_name']) in named]
        files = {t['file'] for t in tests}
        entries = own or [e for e in entries if e['test_file'] in files]
    failed = [e for e in entries if e['status'] == 'fail']
    if failed:
        return ('error' if all(e.get('errored') for e in failed)
                else 'fail'), entries
    if entries and all(e['status'] == 'pass' for e in entries) and not any(
            run.failures for run in runs):
        return 'pass', entries
    return 'not run', entries


def _others_left_out(suite, files, scan, feature, proof_id, tests=()):
    """The option that leaves out of one suite's run every marked test of
    `files` that is not the proof's own, or '' where the suite's tool cannot
    leave a test out by name: the whole file then runs. A test the tool
    cannot leave out without one of the proof's own going with it is
    started. Where `tests` names some of the proof's tests and not others,
    the others are left out as well, so one test is started at a time."""
    named = {(t['file'], t.get('name')) for t in tests or ()}
    own, others = [], []
    for path in files:
        found = scan.get(path)
        if found is None or found.whole:
            continue
        for test in found.tests:
            mine = any(marker.key() == (feature, proof_id)
                       for marker in test.markers)
            (own if mine else others).append((path, test))
    chosen = [(path, test) for path, test in own
              if (path, reports_module.test_name(path, test, suite.format))
              in named]
    if chosen and len(chosen) < len(own):
        others += [pair for pair in own if pair not in chosen]
        own = chosen
    if not own or not others:
        return ''
    return frameworks_module.leave_out(suite, others, own)[0]


# ---------------------------------------------------------------------------
# AI proofs: one start per model, per run
# ---------------------------------------------------------------------------

# The helper an AI proof's test starts, which the run names in `PURLIN_AI`.
AI_HELPER_PATH = os.path.join(os.path.dirname(_HERE), 'ai', 'purlin_ai.py')


def ai_variables(model, folder, replay=None):
    """The variables an AI proof's test is given: `PURLIN_AI`, the helper;
    `PURLIN_AI_MODEL`, the model; `PURLIN_AI_OUT`, the folder the output
    goes in; and, where the audit hands the test an earlier output,
    `PURLIN_AI_REPLAY`, the folder holding it."""
    made = {outputs_module.AI_HELPER: AI_HELPER_PATH,
            outputs_module.AI_MODEL: model, outputs_module.AI_OUT: folder}
    if replay:
        made[outputs_module.AI_REPLAY] = replay
    return made

# What the run prints, flushed, before each run of an AI proof's test: the
# feature, the proof, the model, which run this is and how many are asked.
AI_RUNNING = 'Running %s %s on %s, %d of %d'
# What the run prints where it keeps a model that failed, in place of
# starting it: the feature, the proof, then its count and the model.
AI_KEPT_FAILED = ('Kept %s %s, failed %s: the spec, code and tests are the '
                  'same. purlin:test --clean starts it again.')
# What the warning about a model that gave no answer says where the
# helper's record gives no reason.
NO_ANSWER = 'It gave no answer.'


def ai_proofs_started(features, selected, every, asked=(), foreign=(),
                      only=None):
    """The `(feature, proof id)` pairs of the AI proofs a run starts, sorted.

    The AI proofs of the features in `selected`: all of them where `every`
    holds, as under `--all`, `--clean` and `--ci`, else those in `asked`,
    the proofs of the rules a settle names. A proof in `foreign`, tagged
    for another operating system, is never started, and under `--ci` only
    those in `only`, the proofs tagged for this machine's system, are.
    """
    return sorted(
        (name, proof_id) for name in selected
        for proof_id, proof in ((features.get(name) or {})
                                .get('proofs') or {}).items()
        if proof.get('ai') and (every or (name, proof_id) in asked)
        and (name, proof_id) not in foreign
        and (only is None or (name, proof_id) in only))


def hold_ai_results(features, index):
    """Take out of `index` what the pass over the suites saw of each AI
    proof's test: every entry of an AI proof reads `not run` and `held`.

    The pass leaves those tests out. One it started all the same, because
    its suite's command cannot leave a test out or because the test
    carries another proof's marker too, ran with no model named and no
    folder to write, so what it did there is no result of the AI proof.
    """
    for (name, proof_id), entries in index.items():
        proof = ((features.get(name) or {}).get('proofs') or {}).get(proof_id)
        if not (proof or {}).get('ai'):
            continue
        for entry in entries:
            entry.update(status=reports_module.NOT_RUN, held=True,
                         reason=None, reported=None, errored=False,
                         ran_as=None)


def _sentence(text):
    """`text` as one sentence that ends on a full stop, or `NO_ANSWER`."""
    text = ' '.join(str(text or '').split())
    if not text:
        return NO_ANSWER
    return text if text[-1] in '.!?' else text + '.'


def ai_start(project_root, feature, proof, entry, model, run, test, timeout,
             log):
    """One run of one test of an AI proof on one model: `(made, silent)`.

    The folder `outputs.ai_run_dir` names is emptied and made, the test is
    started alone (`proof_run`) with `ai_variables` set, and the helper's
    record is read back. `made` is
    the run as the evidence holds it: `result`, then `output`, the folder's
    sha256, where the run passed or failed and left a file; `made`, as the
    record says; `why` where it reads `not run`; `reported`, what the
    suite's report held; and `grade` where the record holds one, with what
    the record names of what ran (`RAN_FIELDS`) and `input`, the sha256 of
    what the AI was given alone. `silent`
    is `(model, why)` where a model gave no answer, the model tested or the
    grader, else None: the run then reads `not run` whatever the test did.
    Under a pass bar a test that failed before any model answered, its
    folder holding neither a file nor a record, reads `not run` too: a
    failure the bar allows is the AI's own.
    """
    folder = os.path.join(project_root, *outputs_module.ai_run_dir(
        feature, proof['id'], model, run, test).split('/'))
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder, exist_ok=True)
    word, found = proof_run(
        project_root, feature, proof['id'],
        [{'file': entry['test_file'], 'name': entry['test_name']}], timeout,
        ai_variables(model, folder), log=log, keep=True)
    record = outputs_module.read_record(folder)
    grade = record.get('grade') if isinstance(record.get('grade'),
                                              dict) else None
    silent = None
    if record.get('reached') is False:
        silent = (model, _sentence(record.get('why')))
    elif grade is not None and grade.get('accepted') is None:
        silent = (str(proof.get('graded') or grade.get('model') or model),
                  _sentence(grade.get('reason')))
    if silent:
        made = {'result': reports_module.NOT_RUN, 'why': silent[1]}
    elif word == 'pass':
        made = {'result': reports_module.PASS}
    elif word in ('fail', 'error') and proof.get('bar') and not record \
            and not outputs_module.folder_files(folder):
        made = {'result': reports_module.NOT_RUN,
                'why': evidence_reader.STOPPED % (entry['test_file'],
                                                  entry['line'])}
    elif word in ('fail', 'error'):
        made = {'result': reports_module.FAIL}
    else:
        made = {'result': reports_module.NOT_RUN,
                'why': evidence_reader.NO_RESULT % (entry['test_file'],
                                                    entry['line'])}
    if made['result'] != reports_module.NOT_RUN:
        sha = outputs_module.folder_sha256(folder)
        if sha:
            made['output'] = sha
        given = outputs_module.folder_sha256(
            os.path.join(folder, outputs_module.INPUT))
        if given:
            made['input'] = given
    if record.get('made'):
        made['made'] = record['made']
    made.update(_named(record, RAN_FIELDS))
    reported = found[0].get('reported') if found else None
    if isinstance(reported, dict) and reported.get('cases'):
        made['reported'] = reported
    if grade is not None:
        made['grade'] = dict({key: grade.get(key)
                              for key in ('model', 'accepted', 'reason')},
                             **_named(grade, GRADED_FIELDS))
    return made, silent


# What the helper's record names of what ran, for the model tested and for
# the grader: the model as the provider reported it, the `claude` program's
# version, the grader's instructions by their sha256, the tokens in and out
# and the seconds it took.
RAN_FIELDS = ('answered_by', 'claude', 'tokens', 'seconds')
GRADED_FIELDS = ('answered_by', 'instructions', 'tokens', 'seconds')


def _named(record, keys):
    """The values of `keys` the record names, one it does not left out."""
    return {key: record[key] for key in keys if record.get(key) is not None}


def run_ai_proofs(project_root, features, index, started, kept_for,
                  replaced_for, setting, timeout, log):
    """Start each AI proof in `started` on each model its tag names, as
    many times as are asked, and write what happened onto its entries in
    `index`. `(missing, files)`: the tests that left no result, as
    `(feature, proof id, why)`, and the test files started.

    For each proof, each model in the tag's order and each run from 1, the
    run prints `AI_RUNNING` and starts each of the proof's tests alone
    (`ai_start`). Every run that happened is recorded, pass or fail. A
    model that gave no answer is named once, in a `model not reached`
    warning, and no further test is started on it, or graded by it, in
    this run. `kept_for(feature)` is `kept_results`' answer for the section
    this run replaces: a model that holds a complete result there, pass or
    fail, is kept, marked `carried`, and not started, but for one that
    passed fewer runs than are now asked. A failure kept is named
    (`AI_KEPT_FAILED`). `replaced_for(feature)` is `replaced_results`'
    answer: a model started again keeps under `earlier` the sets of runs it
    held there (`evidence.earlier_sets`).

    Under a pass bar the entry holds it as `bar`, and a test that stopped
    before any model answered leaves the set unfinished, so the model is
    started no further.

    Each entry then holds `models`, one per model of the tag, and reads
    the worst of them (`evidence.models_result`): `fail`, else `not run`,
    held as a test left out is, else `pass`.
    """
    silent = set()
    missing, files = [], []
    for name, proof_id in started:
        entries = index.get((name, proof_id)) or []
        proof = dict(features[name]['proofs'][proof_id], id=proof_id)
        asked = outputs_module.runs_asked(proof, setting)
        known, taken = kept_for(name) if entries else ({}, {})
        before, since = replaced_for(name) if entries else ({}, {})
        listed, older = [[found.get((proof_id, '%s::%s' % (
            entry['test_file'], entry['test_name']))) or {}
            for entry in entries] for found in (known, before)]
        models = [[] for _entry in entries]
        for model in proof['ai']:
            fresh = []
            said = False
            for at, entry in enumerate(entries):
                held = _model_of(listed[at], model)
                if evidence_reader.complete(held) and \
                        evidence_reader.model_word(held, asked) != 'not run':
                    models[at].extend(evidence_writer.carried_models(
                        [held], taken))
                    if evidence_reader.model_word(held, asked) == 'failed' \
                            and not said:
                        said = True
                        print(AI_KEPT_FAILED % (
                            name, proof_id,
                            states_module.count_on(held)), flush=True)
                    continue
                models[at].append({'model': model, 'passed': 0, 'of': asked,
                                   'graded': bool(proof.get('graded')),
                                   'runs': []})
                if proof.get('bar'):
                    models[at][-1]['bar'] = proof['bar']
                sets = evidence_writer.earlier_sets(
                    _model_of(older[at], model), since)
                if sets:
                    models[at][-1]['earlier'] = sets
                fresh.append(at)
            stopped = False
            for run in range(1, asked + 1):
                if stopped or not fresh \
                        or {model, proof.get('graded')} & silent:
                    break
                print(AI_RUNNING % (name, proof_id, model, run, asked),
                      flush=True)
                for at in fresh:
                    entry = entries[at]
                    if entry['test_file'] not in files:
                        files.append(entry['test_file'])
                    made, gone = ai_start(project_root, name, proof, entry,
                                          model, run, at + 1, timeout, log)
                    models[at][-1]['runs'].append(made)
                    if gone:
                        if gone[0] not in silent:
                            print(notices.model_not_reached(*gone),
                                  flush=True)
                        silent.add(gone[0])
                        break
                    if made['result'] == reports_module.NOT_RUN:
                        stopped = stopped or bool(proof.get('bar'))
                        if (name, proof_id, made['why']) not in missing:
                            missing.append((name, proof_id, made['why']))
        for at, entry in enumerate(entries):
            for model in models[at]:
                model['passed'] = sum(
                    1 for made in model['runs']
                    if made.get('result') == reports_module.PASS)
            result = evidence_reader.models_result(models[at], asked)
            entry.update(models=models[at], status=result,
                         held=result == reports_module.NOT_RUN)
            if all('carried' in model for model in models[at]):
                # This run took none of it: the entry is the one kept.
                earlier = listed[at].get('carried')
                entry['carried'] = (dict(earlier) if isinstance(earlier, dict)
                                    else dict(taken))
    return missing, files


def _model_of(entry, model):
    """The entry of `model` among a proof entry's `models`, or None."""
    return next((one for one in (entry or {}).get('models') or ()
                 if isinstance(one, dict) and one.get('model') == model),
                None)


def marked_files(scan, suite, selected, proofs=None):
    """The `/` relative paths, sorted, of one suite's files a run gives `{files}`.

    A file is given when it carries a marker of a feature in `selected`, or,
    where `proofs` names the `(feature, proof_id)` pairs a `--ci` run
    answers for, a marker of one of them. The files are read from the disk,
    tracked or not, so a new test is run before anyone has added it.
    """
    wanted = set(selected)

    def carries(found):
        if proofs is None:
            return bool(found.features() & wanted)
        return any(marker.key() in proofs for marker in found.markers)
    return sorted(path for path, found in scan.items()
                  if markers_module.suite_of(path, [suite]) is suite
                  and carries(found))


# ---------------------------------------------------------------------------
# Who ran, and on what
# ---------------------------------------------------------------------------

def unmarked_line(project_root, suites, scan, given):
    """`UNMARKED_ONE` or `UNMARKED_MANY` for the test files the suites'
    `files` patterns match that are not in `scan`, the files that carry a
    marker; None where every one carries a marker.

    `given` is the files each suite started was handed. A suite started
    with no file list, or whose command names no `{files}`, runs every file
    it matches, so its files are not counted.
    """
    whole = {suite.name for suite in suites
             if suite.name in given and suite.format != 'exit'
             and (not given[suite.name] or '{files}' not in suite.run)}
    count = sum(1 for path, suite in markers_module.test_files(
        project_root, suites).items()
        if path not in scan and suite.name not in whole)
    if not count:
        return None
    return UNMARKED_ONE if count == 1 else UNMARKED_MANY % count


def runner_name(project_root):
    """The slug of the git email set in this checkout, under every action."""
    return evidence_writer.runner_slug(_git_email(project_root))


def _git_email(project_root):
    try:
        result = subprocess.run(['git', 'config', 'user.email'],
                                capture_output=True, text=True,
                                encoding='utf-8', errors='replace',
                                cwd=project_root, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ''
    return result.stdout.strip()


def head_commit(project_root):
    return payload_module.head_sha(project_root) or ''


def uncommitted_paths(project_root):
    """What git lists as changed or untracked outside Purlin's records,
    `.purlin/evidence/` and `.purlin/runtime/` at any depth, sorted. A
    change to `.purlin/config.json` is listed: the settings are part of the
    code a run's results describe.

    The files `working_tree_dirty` answers true for: a section taken while
    one of them stood is recorded as taken with uncommitted changes, which
    a sign-off refuses. A folder nothing of which is tracked is listed once,
    as git lists it.
    """
    entries = projects_module.status_entries(project_root, '--no-renames')
    return sorted({path for _code, path in entries or ()
                   if not projects_module.is_record(path)})


def uncommitted_lines(project_root):
    """What a `--commit` run says of the files its commits left out.

    The count, up to `UNCOMMITTED_SHOWN` paths, how many more there are,
    and the step that makes the results count at a sign-off. Nothing where
    nothing is left.
    """
    paths = uncommitted_paths(project_root)
    if not paths:
        return []
    lines = [STILL_ONE if len(paths) == 1 else STILL_MANY % len(paths)]
    lines.extend('  %s' % path for path in paths[:UNCOMMITTED_SHOWN])
    if len(paths) > UNCOMMITTED_SHOWN:
        lines.append(STILL_MORE % (len(paths) - UNCOMMITTED_SHOWN))
    lines.append(STILL_DO)
    return lines


def working_tree_dirty(project_root):
    """True when the tree carries a change no commit holds, outside Purlin's
    records under `.purlin/evidence/` and `.purlin/runtime/`.

    What Purlin writes about a project is not a change to the project, so
    the evidence a run has just written does not make the next run's tree
    read as dirty. A change outside the project's folder, in a bigger
    checkout, is not one of its own.
    """
    return bool(uncommitted_paths(project_root))


# ---------------------------------------------------------------------------
# The evidence
# ---------------------------------------------------------------------------


def fingerprints(project_root, features, selected):
    """`{feature: its fingerprint now}`, one reading of the project."""
    markers, cache = fingerprint_module.marker_index(project_root), {}
    return {name: fingerprint_module.fingerprint(
        project_root, name, features, markers, cache) for name in selected}


def changed_lines(project_root, before, selected):
    """A line for each feature whose spec, code or tests are no longer what
    `before`, `fingerprints`' answer as the run started, holds."""
    now = specs_module.scan_specs(project_root)
    still = [name for name in selected if name in now]
    after = fingerprints(project_root, now, still)
    return [notices.line('changed_in_run', name, CHANGED_IN_RUN,
                         notices.run('purlin:test'))
            for name in selected if name not in after
            or not fingerprint_module.same(before[name], after[name])]


def build_sections(project_root, args, features, selected, index, os_name,
                   commit, before, dirty=False, proofs=None):
    """`{feature: section}`, one section per feature this run covered.

    `commit` is the code the sections describe: the run's own commit of the
    specs, tests and settings where `--commit` made one, else `HEAD` when
    the run started, which it also is where another commit came in while the
    tests ran (`evidence.ran_on`). `before` is `fingerprints`' answer from before the
    first test: the results are recorded against the files that ran, so one
    changed since leaves them out of date. `dirty` is true where a change
    stood uncommitted then that the run did not commit. `proofs`, under
    `--ci`, is the `(feature, proof_id)` pairs tagged for this machine's
    system: each section lists those proofs alone.
    """
    dirty = dirty or working_tree_dirty(project_root)
    runner = runner_name(project_root)
    machine = evidence_writer.local_machine()
    sections = {}
    for name in selected:
        info = features.get(name) or {}
        entries = {}
        source = 'ci' if args.action == 'ci' else 'local'
        by_rule = info.get('proofs_by_rule') or {}
        # A rule with no proof may be marked by its own id instead.
        ids = sorted(info.get('proofs') or {}) + [
            rule_id for rule_id in info.get('rule_order') or ()
            if not by_rule.get(rule_id)]
        for marker_id in ids:
            found = index.get((name, marker_id), [])
            if found:
                entries[marker_id] = found
        fingerprint = before[name]
        if args.action != 'ci' or any(entry.get('keep') for found in
                                      entries.values() for entry in found):
            entries = keep_slow_results(project_root, name, os_name,
                                        fingerprint, entries, source,
                                        dirty=dirty)
        for found in entries.values():
            for entry in found:
                if entry.get('keep') and not entry.get('kept'):
                    # Nothing was recorded for it: it has no result.
                    entry['held'] = False
        sections[name] = evidence_writer.build_section(
            info, entries, os_name, commit, dirty, runner,
            fingerprint,
            machine=machine,
            only=(None if proofs is None else
                  {pid for feature, pid in proofs if feature == name}))
    return sections


def write_sections(project_root, features, sections, os_name, source):
    """Merge each section into its feature's file. The paths.

    Each file is read from disk and only this operating system's section is
    replaced, so a `--feature` run, and a run on another machine, leave
    every other section as it was.

    A file a merge left conflicted is written afresh, then keeps from both
    of its sides the newer check of each proof's grader and each audit entry whose rule, proof and test are the rule's
    current ones.
    """
    conflicted = {}
    for name in sections:
        sides = evidence_writer.read_conflicted(project_root, source, name)
        if sides:
            conflicted[name] = sides
    paths = [evidence_writer.write_section(
        project_root, source, name, features.get(name) or {}, os_name,
        section) for name, section in sections.items()]
    for name, sides in conflicted.items():
        evidence_writer.restore_graders(
            project_root, source, name, evidence_writer.kept_graders(sides))
    if conflicted:
        # The current hashes are read after the new sections are written:
        # a rule's test hash is taken over the tests its results name.
        payload = payload_module.build_payload(project_root, generated_by='run')
        for feature in payload.get('features') or ():
            name = feature.get('name')
            if name not in conflicted:
                continue
            current = {rule['id']: (rule.get('rule_hash'),
                                    rule.get('proof_hash'),
                                    rule.get('test_hash'))
                       for rule in feature.get('rules') or ()
                       if rule.get('feature') == name}
            entries = evidence_writer.kept_audits(conflicted[name], current)
            if entries:
                evidence_writer.write_audit(
                    project_root, source, name, features.get(name) or {},
                    entries)
    return paths


def carry_forward(project_root, features, plan, commit):
    """Record again, on `commit`, each section `plan` carries. What was
    written: `(paths, {os: [feature]})`.

    `plan` is `fingerprint.carry_plan`'s answer. A section a run
    marked already on the same code is left as it was and named in neither
    answer (`evidence.write_carried`). `paths` holds each file written, once;
    the second answer names, per operating system, the features one of
    whose sections was written.
    """
    paths, by_os = [], {}
    for row in plan:
        name = row['feature']
        for source, os_name in row['carry']:
            path = evidence_writer.write_carried(
                project_root, source, name, features.get(name) or {},
                os_name, commit)
            if path is None:
                continue
            if path not in paths:
                paths.append(path)
            names = by_os.setdefault(os_name, [])
            if name not in names:
                names.append(name)
    return paths, by_os


def ran_line(ran, count, carried=None):
    """The line naming the suites a run started and how many features it
    ran; `carried`, on a run over every feature that reused some,
    is how many, and the line then names `purlin:test --clean`."""
    line = RAN % (', '.join(ran) or 'nothing',
                  '1 feature' if count == 1 else '%d features' % count)
    if not carried:
        return line
    return line[:-1] + AND_REUSED % carried


def carried_system_lines(by_os, os_name):
    """One line per system other than this machine's whose results a run
    reused, in the order a person reads the systems."""
    lines = []
    for name in evidence_reader.PLATFORMS:
        count = len(by_os.get(name) or ()) if name != os_name else 0
        if count:
            lines.append(REUSED_SYSTEM % (
                evidence_reader.os_word(name),
                '1 feature' if count == 1 else '%d features' % count))
    return lines


def rule_problems(features, sections, index):
    """One line per rule of the features run that fails or has no test.

    Read from the words this run's sections give each rule, so the lines,
    the evidence and the exit code say the same. A failing rule names the
    first of its tests that failed here and counts the rest. A rule that
    has no test names each of its proofs no test is tied to; a rule with no
    proof, and no test marked with its own id, is named by its kind alone.
    """
    lines = []
    for name, section in sections.items():
        info = features.get(name) or {}
        by_rule = info.get('proofs_by_rule') or {}
        build = notices.run('purlin:build %s' % name)
        for rule_id in info.get('rule_order') or ():
            word = (section.get('rules') or {}).get(rule_id)
            if word == 'failed':
                failing = []
                for marker_id in (by_rule.get(rule_id) or [rule_id]):
                    for entry in index.get((name, marker_id)) or ():
                        test = '%s::%s' % (entry['test_file'],
                                           entry['test_name'])
                        if entry['status'] == reports_module.FAIL \
                                and test not in failing:
                            failing.append(test)
                wrong = (RULE_FAILS % failing[0] if len(failing) == 1
                         else RULE_FAILS_MORE % (failing[0], len(failing) - 1)
                         if failing else None)
                lines.append(notices.line(
                    'to_fix', '%s %s' % (name, rule_id), wrong, build,
                    feature=name, rule=rule_id))
            elif word == 'no test':
                listed = [entry for entry in section.get('proofs') or ()
                          if entry.get('rule') == rule_id
                          and entry.get('id') != rule_id
                          and not entry.get('manual')]
                untested = []
                for entry in listed:
                    if not entry.get('test') and entry['id'] not in untested:
                        untested.append(entry['id'])
                wrong = (None if not untested
                         else NO_TEST_FOR_ONE % untested[0]
                         if len(untested) == 1
                         else NO_TEST_FOR_MANY % ', '.join(untested))
                lines.append(notices.line(
                    'no_test', '%s %s' % (name, rule_id), wrong, build,
                    feature=name, rule=rule_id))
    return lines


def missing_line(features, feature, marker_id, wrong, do):
    """One marker whose test left no result, as a line of the kind
    `evidence missing`: about the proof, `<spec> PROOF-N (RULE-N)`, or the
    rule where the marker names a rule."""
    if marker_id.startswith('RULE-'):
        about, rule, proof = '%s %s' % (feature, marker_id), marker_id, None
    else:
        about, rule = notices.about_proof(features.get(feature), feature,
                                          marker_id)
        proof = marker_id
    return notices.line('evidence_missing', about, wrong, do,
                        feature=feature, rule=rule, proof=proof)


def work_paths(scan, features, selected):
    """What the first commit of `--commit` holds, sorted.

    The spec of each feature run, the test files carrying a marker of one,
    and the settings file.
    """
    wanted = set(selected)
    paths = {(features.get(name) or {}).get('spec_path') for name in selected}
    paths.update(path for path, found in scan.items()
                 if found.features() & wanted)
    paths.add('.purlin/config.json')
    return sorted(path for path in paths if path)


def commit_the_work(project_root, paths, head=None):
    """The first of the two commits: its sha, or `head`, HEAD now, where
    nothing changed."""
    return evidence_writer.commit_work(project_root, paths, head)


# The first commit's subject where the work names no feature.
WORK_SUBJECT_NO_FEATURE = 'purlin: specs, tests and settings'


def commit_all_work(project_root, features, suites):
    """The first commit of a `--commit` run that selected nothing, or None.

    Every spec, every test file carrying a marker and the settings file,
    where any changed, go into one commit, so nothing of Purlin's is left
    uncommitted. Its subject names each feature whose spec or marked tests
    it holds, or no feature where it holds only the settings. Returns the
    new commit's sha, or None where nothing changed.
    """
    scan = markers_module.scan(project_root, suites)
    changed = changed_paths(project_root,
                            work_paths(scan, features, sorted(features)))
    if not changed:
        return None
    named = {name for name in features
             if (features[name] or {}).get('spec_path') in changed}
    for path in changed:
        if path in scan:
            named.update(scan[path].features() & set(features))
    if named:
        specs = [features[name].get('spec_path') for name in named]
        return commit_the_work(project_root,
                               sorted(set(changed) | set(filter(None, specs))))
    if evidence_writer.commit_paths(project_root, changed,
                                    WORK_SUBJECT_NO_FEATURE) \
            != evidence_writer.COMMITTED:
        return None
    sha = head_commit(project_root)
    print(evidence_writer.WORK_COMMITTED % sha[:7])
    for path in changed:
        print('  %s' % path)
    return sha


# What a `--commit` run stops on where the repair leaves something for a
# person, after the repair's own lines: `test` or `audit`.
NUMBERS_LEFT = ('Nothing was run and nothing was committed. Do what the lines '
                'above say, then run purlin:%s --commit again.')


def repair_numbers(project_root, names):
    """What `scripts/spec/renumber.py --all --against --yes` does, before a
    `--commit` run starts any test: the specs it then runs, and commits, are
    the ones its results describe. `names` are the features named, every spec
    where none is. `(its output, True where the run stops)`, `('', False)`
    where no number moves (`renumber.before_commit`)."""
    folder = os.path.join(os.path.dirname(_HERE), 'spec')
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import renumber
    return renumber.before_commit(project_root, names)


def changed_paths(project_root, paths):
    """Those of `paths` git sees a change in, sorted; none outside git."""
    if not paths:
        return []
    entries = projects_module.status_entries(
        project_root, '--no-renames', '--untracked-files=all', paths=paths)
    return sorted({path for _code, path in entries or ()})


def commit_the_evidence(project_root, work, removed=(), carried=()):
    """The second commit, naming the first, or HEAD where nothing was.
    `carried` is the files a section was reused in."""
    evidence_writer.commit_local(
        project_root, work or head_commit(project_root), removed, carried)


def _prune(project_root, features):
    """Delete the evidence of every feature no spec defines, one line for
    all of it. The paths."""
    removed = evidence_writer.prune(project_root, features)
    if removed:
        print(evidence_writer.removed_line(project_root, removed))
    return removed


def failed_rules(project_root):
    """How many rules under specs/ read `failed` in the evidence they stand on.

    Each rule is counted once, under the feature that owns it, and the
    project is counted rather than the run: this is what a run that ran no
    test answers with.
    """
    payload = payload_module.build_payload(project_root, generated_by='run')
    return sum(1 for feature in payload.get('features') or ()
               for rule in feature.get('rules') or ()
               if rule.get('feature') == feature.get('name')
               and ((rule.get('cells') or {}).get('passed') or {}).get('word')
               == 'failed')


def broken_specs(features):
    """The features whose spec writes a number twice or holds a line left
    from a merge conflict: every rule of such a spec reads `failed`, so the
    run exits 1 on it and the audit reads none of its rules.

    The reasons are the spec reader's `broken_reasons`.
    """
    return {name for name, info in features.items()
            if specs_module.broken_reasons(info)}


# ---------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------

@projects_module.held
def main(argv=None):
    # UTF-8 so the table's glyphs survive a cp1252 console, line buffering
    # so a pipeline's log shows where a long run got to.
    console_module.force_utf8_stdio(line_buffering=True)
    argv = list(sys.argv[1:] if argv is None else argv)
    args = parse_args(argv)
    if args.help:
        print(USAGE)
        return 0
    if args.error:
        # Each refusal is one `purlin:` line, ending on a full stop unless
        # it ends on the command to run.
        print(args.error if args.error.startswith('purlin: ')
              else 'purlin: %s.' % args.error, file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2

    project_root = os.path.abspath(args.project_root)
    if not os.path.isdir(project_root):
        print('purlin: %s is not a directory.' % args.project_root,
              file=sys.stderr)
        return 2
    if args.project:
        # `--project`: the run is the one this command line asks for, in
        # the project below of that name or path.
        try:
            project_root = projects_module.named_project(project_root,
                                                         args.project)
        except projects_module.RouteError as error:
            print(str(error), file=sys.stderr)
            return 2
        # Its output names each command as this session runs it, with
        # ` --project <name>`. The object `--json` prints is left as it is.
        with projects_module.commands_for(
                None if args.json
                else projects_module.project_label(project_root)):
            return main(project_argv(argv, project_root))
    if args.from_report:
        # The reports a build already wrote, recorded: nothing is started.
        projects = None
        if args.all_projects:
            # Deepest first, then here, as `all_projects` runs them.
            projects = projects_below(project_root) + [project_root]
        stopped = settings_stop(project_root) or next(
            filter(None, (status_module.older_plugin(folder, True)
                          for folder in projects or [project_root])), None)
        if stopped:
            print(stopped)
            return 1
        import intake
        return intake.run(project_root, args, os.getcwd(), projects)
    if args.list and not args.features:
        import listing
        return listing.run(project_root, args)
    if args.all_projects and not args.list:
        return all_projects(project_root, argv)
    if args.features:
        # A feature `<name>:<spec>`, or a spec name this project lacks and
        # one project below holds, runs in that project (`projects.route`).
        try:
            homes = [projects_module.route(project_root, name)
                     for name in args.features]
        except projects_module.RouteError as error:
            print(str(error), file=sys.stderr)
            return 2
        folders = sorted({folder for folder, _name in homes})
        if folders != [project_root]:
            if len(folders) > 1:
                print(FEATURES_APART % projects_module._joined(
                    [projects_module.place(folder) for folder in folders]),
                    file=sys.stderr)
                return 2
            for name in dict.fromkeys(name for _folder, name in homes):
                # Under `--json` stdout holds the one object alone.
                print(projects_module.routed_line(project_root, folders[0],
                                                  name),
                      file=sys.stderr if args.json else sys.stdout)
            with projects_module.commands_for(
                    None if args.json
                    else projects_module.project_label(folders[0])):
                return main(feature_argv(project_argv(argv, folders[0]),
                                         [name for _folder, name in homes]))
        if args.list:
            import listing
            return listing.run(project_root, args)

    stopped = settings_stop(project_root) \
        or status_module.older_plugin(project_root, True)
    if stopped:
        print(stopped)
        return 1
    with locks_module.running(project_root):
        return _run_here(project_root, args)


def _run_here(project_root, args):
    """The run `args` asks for, in this project alone. The exit code."""
    config = resolve_config(project_root)

    features = specs_module.scan_specs(project_root)
    if not features and projects_module.children(project_root):
        # A root with no spec of its own and projects below it has nothing
        # to run; its status, the projects' table, is the run's answer.
        print(status_module.sync_status(project_root))
        return 0
    if not features:
        for line in status_module.no_spec_lines(project_root):
            print(line)
        return 1
    if args.commit and args.action != 'ci' \
            and not unknown_specs(args, features):
        said, stopped = repair_numbers(project_root, args.features)
        if said:
            print(said, end='')
        if stopped:
            print(NUMBERS_LEFT % args.action)
            return 1
        if said:
            features = specs_module.scan_specs(project_root)
    suites, suite_problems = markers_module.read_suites(project_root, config)
    for problem in suite_problems:
        print(SUITE_PROBLEM % problem)
    if not suites:
        if not write_tests_setting(project_root, args):
            for line in no_test_command_lines(project_root):
                print(line)
            return 1
        config = resolve_config(project_root)
        suites, suite_problems = markers_module.read_suites(project_root,
                                                            config)
        for problem in suite_problems:
            print(SUITE_PROBLEM % problem)
        if not suites:
            return 1

    os_name = host_os()
    selected, carry, rows = run_selection(project_root, args, features,
                                          os_name)
    if args.features:
        unknown = unknown_specs(args, features)
        for line in unknown:
            print(line, file=sys.stderr)
        if unknown:
            return 2
        # A rule named with `--settle` that the feature's spec does not have
        # is named before anything runs.
        import ai_audit
        owned = (features.get(selected[0]) or {}).get('rule_order') or ()
        strangers = [rule for rule in args.settle if rule not in owned]
        for rule in strangers:
            print(ai_audit.not_a_rule(selected[0], rule))
        if strangers:
            return 1
        # A proof named with `--sound` that no rule being settled has, or
        # that keeps no bug as `survived`, is named before anything runs.
        if args.sound:
            import audit_run
            refusals = audit_run.sound_refusals(
                project_root, features, selected[0], args.settle, args.sound)
            for line in refusals:
                print(line)
            if refusals:
                return 1
    elif rows is not None:
        print_selection(rows)
        for line in wide_lines(project_root, features, selected, suites):
            print(line)
            print('')
        if not selected:
            return _nothing_to_run(project_root, args, features, suites)

    # A `--ci` run answers only for the proofs tagged for this machine's
    # system: a feature with none of them is not run, and only their markers
    # count for missing evidence and for the exit code.
    remote_proofs = None
    if args.action == 'ci':
        remote_proofs = tagged_here(features, selected, os_name)
        selected = [name for name in selected
                    if any(feature == name for feature, _p in remote_proofs)]
    foreign = foreign_env_proofs(features, selected, os_name)
    foreign_ids = {(feature, proof_id) for feature, proof_id, _env in foreign}
    # Every run gives each suite the files that carry a marker of a feature
    # it runs, and a suite with none of those is not started. A `--ci` run
    # gives each suite the files that carry a marker of a proof it answers
    # for.
    scan = markers_module.scan(project_root, suites)
    # `--all`, `--clean` and `--ci` start every test of the features they
    # run; any other run leaves out the tests of the proofs tagged `@slow`.
    # A settle starts the slow proofs of the rules it names: the person
    # asked for exactly those rules. An AI proof's test is left out of the
    # suites by every run: a run that starts slow proofs starts it on its
    # own, after the suites, once per model and per run.
    every = args.all or args.action == 'ci'
    settled = settled_proofs(features, selected, args.settle)
    ai_started = ai_proofs_started(features, selected, every, settled,
                                   foreign_ids, remote_proofs)
    plan = slow_plan(features, scan, suites, settled, only_ai=every)
    # The code the sections describe where `--commit` makes no commit.
    started = head_commit(project_root)
    # What the tests are about to run over, read before the first of them.
    before = fingerprints(project_root, features, selected)
    stood = set(uncommitted_paths(project_root))

    log = []
    failures = []
    runs = []
    given = {}
    crowded = []
    for suite in suites:
        # A file every test of which is left out is not handed over.
        files = [path for path in marked_files(scan, suite, selected,
                                               remote_proofs)
                 if not plan.all_held(path, scan[path])]
        if not files:
            continue
        if suite.format != 'exit' and len(suite_command(
                suite, files, plan.options.get(suite.name, ''))) \
                > COMMAND_LIMIT:
            crowded.append(TOO_MANY_FILES % (suite.name, len(files)))
            files = []
        given[suite.name] = files
    said = crowded + slow_lines(plan, selected, given, ai_started)
    for line in said:
        print(line)
    if said:
        print('')
    held_files = {path for path, line in plan.held if line is None}
    for suite in suites:
        if suite.name not in given:
            continue
        files = given[suite.name]
        # One line per suite before it starts, so a job log says where a run
        # is while it is still running.
        print(running_line(project_root, suite, files,
                           plan.options.get(suite.name, ''), held_files),
              flush=True)
        done = run_suite(project_root, suite, files, log, args.arm_timeout,
                         scan, 'audit' if args.action == 'audit' else 'test',
                         plan.options.get(suite.name, ''), held_files,
                         keep=True)
        runs.append(done)
        failures.extend(done.failures)
        if done.failures or done.failed_tests:
            print_arm_output(suite.name, done.output)
        for problem in done.problems:
            print(problem)

    index = marker_results(scan, suites, runs, plan.held)
    ran_suites = {done.suite.name for done in runs}
    # Whatever stopped a suite loading may stop every test of it: each other
    # feature it proves is recorded as this run left it, with no result.
    not_loaded = {done.suite.name for done in runs if done.not_loaded}
    unproven = []
    if not_loaded and args.action != 'ci':
        unproven = sorted({
            marker.feature for path, found in scan.items()
            for marker in found.markers if marker.feature in features
            and markers_module.suite_of(path, suites) is not None
            and markers_module.suite_of(path, suites).name in not_loaded}
            - set(selected))
        index.update(
            (key, entries) for key, entries in marker_results(
                scan, suites, runs + [SuiteRun(suite) for suite in suites
                                      if suite.name not in ran_suites],
                plan.held).items() if key[0] in unproven)
        carry = [dict(row, run=True, carry=[
            item for item in row['carry'] if item != ('local', os_name)])
            if row['feature'] in unproven else row for row in carry]

    def of(path, names):
        suite = markers_module.suite_of(path, suites)
        return suite.name if suite is not None and suite.name in names \
            else None
    cut = {done.suite.name: set() for done in runs if done.cut}
    for (feature, marker_id), entries in index.items():
        for entry in entries:
            if entry['status'] != reports_module.NOT_RUN \
                    or entry.get('reported'):
                continue
            stopped = of(entry['test_file'], cut)
            if of(entry['test_file'], not_loaded):
                # What was recorded stays recorded, and none of it counts,
                # a slow test's included.
                entry.update(held=True, keep='load')
            elif stopped and not entry['held']:
                entry.update(held=True, keep='cut')
                if feature in selected:
                    cut[stopped].add((entry['test_file'],
                                      entry['test_name']))
    missing = []
    hold_ai_results(features, index)
    ai_files = []
    if ai_started:
        # A model that holds a complete result in the section this run
        # replaces, pass or fail, is kept; `--clean` and `--ci` start every
        # model, and keep what the section held as `earlier`.
        kept, replaced = {}, {}
        source = 'ci' if args.action == 'ci' else 'local'
        dirty = working_tree_dirty(project_root)

        def kept_for(name):
            if args.clean or args.action == 'ci':
                return {}, {}
            if name not in kept:
                kept[name] = kept_results(project_root, name, os_name,
                                          before[name], dirty=dirty)
            return kept[name]

        def replaced_for(name):
            if name not in replaced:
                replaced[name] = replaced_results(
                    project_root, name, os_name, before[name], source)
            return replaced[name]
        unseen, ai_files = run_ai_proofs(
            project_root, features, index, ai_started, kept_for, replaced_for,
            outputs_module.runs_setting(project_root), args.arm_timeout, log)
        for feature, marker_id, why in unseen:
            missing.append(missing_line(
                features, feature, marker_id, why,
                STOPPED_DO if why.endswith(evidence_reader.STOPPED[-20:])
                else NO_RESULT_DO))
    for (feature, marker_id), entries in sorted(index.items()):
        if feature not in selected or (feature, marker_id) in foreign_ids:
            continue
        if remote_proofs is not None \
                and (feature, marker_id) not in remote_proofs:
            continue
        anchor = (features.get(feature) or {}).get('is_anchor')
        for entry in entries:
            if entry['status'] in (reports_module.PASS, reports_module.FAIL):
                continue
            if entry.get('held'):
                # A slow proof's test this run left out: `purlin:test --all`
                # runs it, and the status says so.
                continue
            if anchor and nothing_to_check(entry):
                continue
            if entry.get('ran_as'):
                # The test ran: the report holds it under another spelling.
                missing.append(missing_line(
                    features, feature, marker_id,
                    RAN_AS % (entry['test_file'], entry['line'],
                              entry['ran_as']), RAN_AS_DO))
                continue
            missing.append(missing_line(
                features, feature, marker_id,
                evidence_reader.NO_RESULT % (entry['test_file'],
                                             entry['line']),
                NO_RESULT_DO))
    untied = 0
    tied = 0
    for path, found in sorted(scan.items()):
        suite = markers_module.suite_of(path, suites)
        tied += len(found.markers) - len(found.untied)
        untied += len(found.untied)
        if suite is None or suite.name not in ran_suites:
            continue
        for marker in found.untied:
            if marker.feature in selected and (
                    remote_proofs is None or marker.key() in remote_proofs):
                missing.append(missing_line(
                    features, marker.feature, marker.id,
                    evidence_reader.NO_RESULT % (path, marker.line),
                    NO_RESULT_DO))
    # A marker naming nothing a spec has fails the run, whatever the tests did.
    wrong = reports_module.marker_problems(scan, features, project_root)
    # A run over every feature says how many test files it left out for
    # carrying no marker; a `--ci` run answers for its own proofs alone.
    unmarked = (unmarked_line(project_root, suites, scan, given)
                if args.all and args.action != 'ci' else None)
    if scan or unmarked:
        print('')
    if scan:
        print(TIED_LINE % (tied, untied))
    if unmarked:
        print(unmarked)
    if scan:
        for line in reports_module.untied_lines(scan):
            print(line)
        # A test comment to correct changes no exit code: it is work left,
        # which the status counts. Three or more of them fold into one line
        # (`notices.folded`), as the status folds them.
        stale = ([] if args.action == 'ci' else
                 [entry['text'] for entry in wording_module.stale_comments(
                     project_root, features, scanned=scan)])
        for line in notices.folded(wrong + stale):
            print(line)
    # Loud failure B: a marker of a feature this run covers has no result.
    failures.extend(missing)
    ran = [done.suite.name for done in runs]
    for path in ai_files:
        suite = markers_module.suite_of(path, suites)
        if suite is not None and suite.name not in ran:
            ran.append(suite.name)

    print(ran_line(ran, len(selected),
                   sum(1 for row in carry if not row['run'])))
    needs = [] if remote_proofs is not None else needs_lines(foreign, index,
                                                             os_name)
    if needs:
        print('')
        for line in needs:
            print(line)

    # A failing test is a result the evidence records, so it fails the run
    # without being called missing; only a suite that left nothing to read,
    # or a marker with no result, is missing evidence. A `--ci` run
    # starts a file of mixed tests whole, and only the tests tied to the
    # proofs it answers for can fail it.
    if remote_proofs is None:
        tests_failed = bool(
            failures or any(done.failed_tests for done in runs)
            or any(entry['status'] == reports_module.FAIL
                   for key in ai_started for entry in index.get(key) or ()))
    else:
        tests_failed = bool(failures or any(
            entry['status'] == reports_module.FAIL
            for key in remote_proofs for entry in index.get(key) or ()))
    # A broken spec fails the run whichever features it ran, once every test
    # has run and printed.
    exit_code = 1 if (tests_failed or wrong or broken_specs(features)) else 0
    if failures:
        print('')
        for failure in notices.folded(failures):
            print(failure)
    for name in sorted(cut):
        if cut[name]:
            print(CUT_KEPT % (name, len(cut[name])))

    # A `--ci` run commits its `ci/` files alone: the specs, tests and
    # settings it ran are the commit it was started on.
    work, now = None, head_commit(project_root)
    if args.commit and args.action != 'ci':
        print('')
        # A run over every feature commits every spec and marked test,
        # those of the features it reuses too.
        mine = work_paths(scan, features,
                          sorted(features) if args.all else selected)
        stood = {path for path in stood if path not in mine and not (
            path.endswith('/') and any(own.startswith(path) for own in mine))}
        work = commit_the_work(project_root, mine, now)
    # The code the results describe: the commit the tests started on where
    # another one came in while they ran.
    ran_on, moved_on = evidence_writer.ran_on(project_root, started, now, work)
    if moved_on:
        if not args.commit or work != now:
            print('')
        print(MOVED_ON % (ran_on[:7], head_commit(project_root)[:7]))
    before.update(fingerprints(project_root, features, unproven))
    sections = build_sections(project_root, args, features,
                              selected + unproven, index, os_name,
                              ran_on, before,
                              bool(stood or moved_on and work and work != now),
                              remote_proofs)
    moved = changed_lines(project_root, before, selected)
    if moved:
        print('')
        for line in notices.folded(moved):
            print(line)
    problems = rule_problems(features, sections, index)
    if problems:
        print('')
        for line in notices.folded(problems):
            print(line)

    if args.action == 'ci':
        # Called whatever the suites found: a run that reports missing
        # evidence still writes what it saw, which is where a reader finds
        # out what went missing. Only the tests decide the exit code.
        _ci(project_root, args, features, sections, log, os_name, started)
        outputs_module.prune(project_root)
        print('')
        print(status_module.sync_status(project_root))
        return 1 if tests_failed else 0

    print('')
    paths = write_sections(project_root, features, sections, os_name, 'local')
    # A result kept from before stays where it is recorded if another commit
    # came in: this run has nothing newer to say of it.
    carried, carried_by_os = carry_forward(
        project_root, features, [] if moved_on else carry, ran_on)
    removed = _prune(project_root, features)
    # The reports no evidence file names any longer are not kept.
    outputs_module.prune(project_root)
    for line in carried_system_lines(carried_by_os, os_name):
        print(line)
    written = paths + [
        path for path in carried
        if path.startswith('%s/local/' % evidence_writer.EVIDENCE_DIR)
        and path not in paths]
    if written:
        # A run that carried every feature and found each section already
        # recorded on this commit wrote no file.
        print(evidence_writer.written_line(written))
    if args.action == 'test' and args.all \
            and not os.environ.get(ALL_PROJECTS_ENV):
        # A run over every feature in a child proves the parts of the
        # anchors it inherits that its own commits put out of date.
        carried = carried + prove_inherited_parts(
            project_root, os_name, ran_on, log, args.arm_timeout)
    if args.action == 'test' and args.all:
        # A run over every feature has just run every anchor's tests: the
        # spot tests read again each rule of an anchor audited before.
        import audit_run
        again = audit_run.read_anchors_again(project_root, features, selected)
        if again:
            print(again)
    if args.action == 'audit':
        # The tests ran on the selection; the audit reads every feature's
        # rules unless features were named.
        _write_log(project_root, log)
        exit_code = _audit(project_root, args, features,
                           selected if args.features else sorted(features),
                           exit_code)
    if args.commit:
        commit_the_evidence(project_root, ran_on, removed, carried)
        left = uncommitted_lines(project_root)
        if left:
            print('')
            for line in left:
                print(line)

    print('')
    print(status_module.sync_status(project_root))
    return exit_code


# ---------------------------------------------------------------------------
# Projects below: --project and --all-projects
# ---------------------------------------------------------------------------

# What a run over every project sets for each run below it that a run over
# every feature of the project above will follow: that run proves every
# part of its anchors, so the one below proves none of them.
ALL_PROJECTS_ENV = 'PURLIN_ALL_PROJECTS'

# One line per project below, after `--all-projects` ran each: its name,
# `met` or `not met`, how many features it ran and how many it reused.
PROJECT_LINE = '%s: %s, %s run, %d reused'
# The line that opens the whole output `--all-projects` shows of a project
# below: its name.
PROJECT_OUTPUT = '%s:'
# A test command a project below set, where its output is not shown whole.
PROJECT_SAID = '%s: %s'

# The `Ran` line a run prints, read back for that count.
_RAN_RE = None


def project_argv(argv, folder):
    """`argv` for a run in the project `folder`: `--project`,
    `--all-projects` and `--project-root` taken out, `--project-root
    folder` put in."""
    out = []
    index = 0
    while index < len(argv):
        token = argv[index]
        if token in ('--project', '--project-root'):
            index += 2
            continue
        if token != '--all-projects':
            out.append(token)
        index += 1
    return out + ['--project-root', folder]


def feature_argv(argv, names):
    """`argv` with each `--feature` value replaced, in order, by `names`."""
    out = list(argv)
    names = list(names)
    for index, token in enumerate(out[:-1]):
        if token == '--feature' and names:
            out[index + 1] = names.pop(0)
    return out


def run_counts(text):
    """`(features run, carried)` from a run's output: what its `Ran` line
    says, `(0, 0)` where it printed none."""
    import re
    global _RAN_RE
    if _RAN_RE is None:
        _RAN_RE = re.compile(r'^Ran .* on (\d+) features?'
                             r'(?:\.| and reused the results of (\d+)\.)', re.M)
    found = _RAN_RE.search(text or '')
    if not found:
        return 0, 0
    return int(found.group(1)), int(found.group(2) or 0)


def tests_met(text):
    """True where a run's output ends on the status line `Tests: met`,
    whether or not it goes on to count results reused from earlier runs."""
    from purlin import summary as summary_module
    lines = [line.strip() for line in (text or '').splitlines()]
    met = summary_module.TESTS_LINE % 'met'
    return any(line == met or line.startswith(met + ', ') for line in lines)


def project_line(name, text):
    """`<name>: met, <n> features run, <m> reused` for one project's run."""
    ran, carried = run_counts(text)
    return PROJECT_LINE % (name, 'met' if tests_met(text) else 'not met',
                           '1 feature' if ran == 1 else '%d features' % ran,
                           carried)


# A project's output as the run that started above it shows it: each command
# its lines name ends ` --project <name>` (`projects.with_project`).
with_project = projects_module.with_project


def keep_project_log(folder, text, started):
    """A project's whole output, added to its `.purlin/runtime/run.log`
    after what the run wrote there, or in place of a log an earlier run
    left."""
    path = os.path.join(folder, LOG_PATH)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fresh = os.path.isfile(path) and os.path.getmtime(path) >= started
        with open(path, 'a' if fresh else 'w', encoding='utf-8') as handle:
            handle.write(text if text.endswith('\n') else text + '\n')
    except (IOError, OSError):
        pass


def projects_below(project_root):
    """Each project folder below `project_root`, deepest first."""
    return sorted(projects_module.descendants(project_root),
                  key=lambda folder: (-folder.count(os.sep), folder))


def all_projects(project_root, argv):
    """`--all-projects`: the run this command line asks for, in each
    project below `project_root`, deepest first, then in `project_root`.
    The exit code is the highest of the runs'.

    Each project below runs in its own process, with its own settings and,
    under `--commit`, its own commits; its whole output goes to its
    `.purlin/runtime/run.log`. Then one line per project
    (`project_line`), with the test command it set where it had none, then
    the whole output of each that is not met or
    exited non-zero, then this project's own run as it prints.
    """
    import time
    below = projects_below(project_root)
    environment = dict(os.environ)
    if '--all' in argv or '--clean' in argv:
        environment[ALL_PROJECTS_ENV] = '1'
    worst = 0
    lines, shown = [], []
    for folder in below:
        started = time.time()
        done = subprocess.run(
            [sys.executable, os.path.abspath(__file__)]
            + project_argv(argv, folder), cwd=folder,
            stdin=subprocess.DEVNULL, capture_output=True, text=True,
            encoding='utf-8', errors='replace', env=environment)
        text = (done.stdout or '') + (done.stderr or '')
        keep_project_log(folder, text, started)
        name = projects_module.project_label(folder)
        lines.append(project_line(name, text))
        if done.returncode or not tests_met(text):
            # Opened on the project's name, so what it says, as of its tests
            # setting, names the project it is about.
            shown.append(PROJECT_OUTPUT % name + '\n'
                         + with_project(text.rstrip('\n'), name))
        else:
            wrote = frameworks_module.WRITTEN.split('%s')[0]
            lines += [PROJECT_SAID % (name, line)
                      for line in text.splitlines() if line.startswith(wrote)]
        worst = max(worst, done.returncode)
    for line in lines:
        print(line)
    for text in shown:
        print('')
        print(text)
    if lines:
        print('')
    sys.stdout.flush()
    return max(worst, main(project_argv(argv, project_root)))


# ---------------------------------------------------------------------------
# The anchors a child inherits: the parts its commits put out of date
# ---------------------------------------------------------------------------

# What a child's run over every feature says of each anchor of a project
# above it whose part over the child it proved: the anchor, where it is,
# the part's folder from the git top and the result.
PROVED_PART = 'Ran the tests of %s, an anchor of %s, over %s: %s.'
# An anchor above whose part over this child is out of date and that this
# run cannot prove alone: its results there are not all passes, or its
# spec or tests changed since.
PART_NEEDS_RUN = ('%s, an anchor of %s, is out of date beyond this project. '
                  'Run purlin:test --all in %s.')


def _part_of(ancestor, project_root):
    """The direct child of `ancestor` at or above `project_root`, as its
    path from `ancestor`, `/` separated."""
    rel = os.path.relpath(os.path.realpath(project_root),
                          os.path.realpath(ancestor)).replace(os.sep, '/')
    base = os.path.realpath(ancestor)
    for child in projects_module.children(ancestor):
        mine = os.path.relpath(os.path.realpath(child),
                               base).replace(os.sep, '/')
        if rel == mine or rel.startswith(mine + '/'):
            return mine
    return None


def prove_inherited_parts(project_root, os_name, commit, log,
                          timeout=ARM_TIMEOUT_DEFAULT):
    """Prove the parts over this project of the anchors it inherits that
    are out of date. The evidence files written, as paths from
    `project_root`, for the run's evidence commit.

    For each project above, each of its anchors whose code is split in
    parts (`fingerprint.anchor_parts`) and whose `local` section for this
    system holds another part for the folder of its child this project
    lies in: where the results that project's own runs took there all
    passed or found nothing to check, was taken with nothing uncommitted,
    its spec and tests are as they are now and the command that took it is
    the one that runs its tests now, the anchor's
    tests run once, from the project above with its own suites and their
    `cwd`, with `PURLIN_PARTS` the folder from the git top. The section is
    written again with that one part as it is now, that project's own results
    kept and what this one saw put beside them (`evidence.part_section`). Any
    other such anchor is named with the run it needs.
    """
    written = []
    for found in inherited_parts(project_root, os_name):
        for line in found['lines']:
            print(line)
        if found['due']:
            written += _prove_part(project_root, found['ancestor'],
                                   found['features'], found['due'],
                                   found['key'], found['part'], os_name,
                                   commit, log, timeout, found['sections'])
    return written


def inherited_parts(project_root, os_name):
    """What `prove_inherited_parts` proves and what it only names, one
    entry per project above holding an anchor: `ancestor`, its `features`,
    the `key` and the `part` over this project, `sections`, `{name: the
    section the part is proven beside}`, `due`, `[(name, stored
    fingerprint, command)]`, `commits`, `{name: the commit its results name}`, and
    `lines`, one per anchor it cannot prove here. An ancestor a newer
    Purlin set up is not written to: its one line is `status.older_plugin`'s.
    """
    entries = []
    for ancestor in projects_module.ancestors(project_root):
        key = _part_of(ancestor, project_root)
        if key is None:
            continue
        features = specs_module.scan_specs(ancestor)
        anchors = sorted(name for name, info in features.items()
                         if info.get('is_anchor'))
        if not anchors:
            continue
        cache = {}
        parts = fingerprint_module.anchor_parts(ancestor, cache)
        if not parts or key not in parts:
            continue
        found = {'ancestor': ancestor, 'features': features, 'key': key,
                 'part': parts[key], 'due': [], 'commits': {}, 'lines': [],
                 'sections': {}}
        entries.append(found)
        older = status_module.older_plugin(ancestor)
        if older:
            found['lines'].append(older)
            continue
        index = fingerprint_module.marker_index(ancestor)
        place = projects_module.place(ancestor)
        for name in anchors:
            section = ((evidence_reader.load(ancestor, name)['files']
                        .get('local') or {}).get('platforms') or {}).get(
                os_name)
            stored = section.get('fingerprint') if isinstance(
                section, dict) else None
            if not isinstance(stored, dict) or not isinstance(
                    stored.get('parts'), dict) \
                    or stored['parts'].get(key) == parts[key]:
                continue
            now = fingerprint_module.fingerprint(ancestor, name, features,
                                                 index, cache)
            stale = fingerprint_module.stale_parts(stored, now)
            if key not in stale:
                continue
            if not _proves_beside(section, now, os_name):
                found['lines'].append(PART_NEEDS_RUN % (name, place, place))
                continue
            # Spec and tests, and each part that is current, are the ones
            # taken now: the section written holds them as taken now,
            # `version` included.
            found['due'].append((name, dict(
                stored, tests=now['tests'], version=now['version'],
                parts=dict(stored['parts'], **{
                    folder: value for folder, value in now['parts'].items()
                    if folder not in stale})), now.command))
            found['commits'][name] = section.get('commit')
            found['sections'][name] = section
    return entries


def _proves_beside(section, now, os_name):
    """True for a section of an inherited anchor a child's part can be proven
    beside: its spec and tests are as they are now, the command that took it
    runs its tests now, nothing was uncommitted, and the results of the
    project that owns the anchor (`evidence.own_results`) all passed or found
    nothing to check. What another run saw over a child decides nothing."""
    return (not [part for part in fingerprint_module.differing_parts(
                section['fingerprint'], now) if part != 'code']
            and fingerprint_module.same_command(section, now.command)
            and section.get('dirty') is not True
            and all(entry.get('manual')
                    or entry.get('env') and entry['env'] != os_name
                    or evidence_reader.entry_result(entry) in (
                        'pass', evidence_reader.NOTHING_TO_CHECK)
                    for entry in evidence_writer.own_results(section)))


def _prove_part(project_root, ancestor, features, due, key, part, os_name,
                commit, log, timeout, before):
    """Run the tests of the anchors `due`, `[(name, stored fingerprint,
    command)]`,
    of the project `ancestor` over its part `key`, and write each one's
    section with that part as `part`, beside the results of `before`,
    `{name: section}`. With changes not committed there nothing is written:
    a section taken so would stand in place of one a sign-off counts. The
    files written, as paths from `project_root`."""
    suites = markers_module.read_suites(ancestor)[0]
    scan = markers_module.scan(ancestor, suites)
    names = [name for name, _stored, _command in due]
    folder = projects_module.git_prefix(ancestor) + key
    environment = {'PURLIN_PARTS': folder}
    runs = []
    for suite in suites:
        files = marked_files(scan, suite, names)
        if not files:
            continue
        print(running_line(ancestor, suite, files), flush=True)
        done = run_suite(ancestor, suite, files, log, timeout, scan,
                         environment=environment)
        runs.append(done)
        if done.failures or done.failed_tests:
            print_arm_output(suite.name, done.output)
    index = marker_results(scan, suites, runs)
    dirty = working_tree_dirty(ancestor)
    runner = runner_name(ancestor)
    machine = evidence_writer.local_machine()
    place = projects_module.place(ancestor)
    written = []
    for name, stored, command in due:
        info = features.get(name) or {}
        entries = {}
        for marker_id in sorted(info.get('proofs') or {}):
            found = index.get((name, marker_id), [])
            if found:
                entries[marker_id] = found
        made = fingerprint_module.Fingerprint(stored)
        made.command = command
        made['parts'] = dict(stored['parts'])
        made['parts'][key] = part
        made['code'] = fingerprint_module.parts_hash(made['parts'])
        section = evidence_writer.build_section(
            info, entries, os_name, commit, dirty, runner, made,
            machine=machine)
        rules = section.get('rules') or {}
        word = ('passed' if rules and all(
            states_passes(value) for value in rules.values()) else 'failed')
        print(PROVED_PART % (name, place, folder, word))
        if dirty:
            continue
        path = evidence_writer.write_section(
            ancestor, 'local', name, info, os_name,
            evidence_writer.part_section(info, before[name], section, key,
                                         os_name))
        written.append(os.path.relpath(
            os.path.join(os.path.realpath(ancestor), *path.split('/')),
            os.path.realpath(project_root)).replace(os.sep, '/'))
    return written


def states_passes(word):
    """True for a rule's word in a section that is a pass."""
    return states_module.passes(word) or word == 'checked at sign-off'


def nothing_to_check(entry):
    """True for a result whose test skipped with a reason starting
    `nothing to check:`, which an anchor's rule reads as its answer."""
    return (entry.get('status') == reports_module.NOT_RUN
            and (entry.get('reason') or '').startswith(NOTHING_TO_CHECK))


def settings_stop(project_root):
    """The line a run stops on before anything runs, or None.

    No settings file, a settings file that cannot be read, or a project an
    older Purlin set up that was not upgraded: each names what puts it
    right. A file that cannot be read is named before the older Purlin is
    looked for, since that look reads the file.
    """
    if not os.path.isfile(os.path.join(project_root, SETTINGS_PATH)):
        return NO_SETTINGS
    problem = config_problem(project_root)
    if problem:
        return problem
    if set_up_by_095(project_root):
        return SET_UP_BY_AN_OLDER_PURLIN
    return None


def set_up_by_095(project_root):
    """True when Purlin 0.9.5 set this project up and it was not upgraded
    (`project.set_up_by_095`): the one piece of 0.9.5 the run keeps."""
    return project_module.set_up_by_095(project_root)


def write_tests_setting(project_root, args):
    """Write the entry of the one test tool detected as the `tests` setting
    and say so, or of every one with `--write-tests`. False, and nothing
    written, where none is detected, and without that flag where several are
    or the run is `--ci`."""
    entries = frameworks_module.suggest(project_root)
    if not entries or not args.write_tests and (
            len(entries) > 1 or args.action == 'ci'):
        return False
    update_config(project_root, 'tests', entries)
    for line in frameworks_module.written_lines(project_root, entries):
        print(line)
    return True


def no_test_command_lines(project_root):
    """What a run with no suite prints: the setting to add, or where to get one.

    Where test tools Purlin knows are detected, each tool's command, then
    what that tool needs added before it can write its report where it
    needs something, then every entry as one JSON array on one line, the
    `tests` setting to write, and how; otherwise the line saying to write one.
    """
    entries = frameworks_module.suggest(project_root)
    if not entries:
        return [NO_TEST_TOOL]
    lines = [NO_TEST_COMMAND]
    for entry in entries:
        lines.append(SUGGESTED_FOR % (entry['name'], entry['run']))
        needs = frameworks_module.needs(project_root, entry['name'])
        if needs:
            lines.append(needs)
    return lines + [SUGGESTED_SETTING % json.dumps(entries), SET_THEM]


# ---------------------------------------------------------------------------
# The selection a run with no feature named makes
# ---------------------------------------------------------------------------

SELECTED = 'Selected %d of %d %s: %s.'
SKIPPED_FEATURES = ('Skipped %d %s whose spec, code and tests match %s '
                    'evidence: %s. purlin:test --clean runs them too.')
NOTHING_TO_RUN = ("Nothing to run: every feature's spec, code and tests match "
                  'its evidence. purlin:test --clean runs them anyway.')
NOT_TRACKED_LINE = ('%s is beside %s and is not tracked, so its content is '
                    'not part of the evidence.')

# How many skipped features the line names before it counts the rest.
SKIPPED_SHOWN = 10


def run_selection(project_root, args, features, os_name):
    """`(selected, carry, rows)`: the features a run runs, in the order it
    names them, and why. A run and `--list` both ask here.

    `carry` is `fingerprint.carry_plan`'s rows for a run over every feature
    that reuses results, as `evidence.carried_plan` leaves them,
    else empty. `rows` is
    `fingerprint.selection`'s for a run with no feature named, else None. A
    name no spec has is left out: `unknown_specs` words it.
    """
    if args.all and args.action != 'ci' and not args.clean:
        carry = evidence_writer.carried_plan(
            project_root, fingerprint_module.carry_plan(
                project_root, features, os_name), os_name)
        return [row['feature'] for row in carry if row['run']], carry, None
    if args.all or (not args.features and args.action == 'ci'):
        return sorted(features), [], None
    if args.features:
        return [name for name in args.features if name in features], [], None
    rows = fingerprint_module.selection(project_root, features, os_name)
    return [row['feature'] for row in rows if row['selected']], [], rows


def unknown_specs(args, features):
    """One line per feature named that no spec has."""
    return [NO_SUCH_SPEC % name for name in args.features
            if name not in features]


def print_selection(rows):
    """Print what a run with no feature named selected and why. The names.

    `rows` is `fingerprint.selection`'s answer. Nothing is printed when
    nothing was selected: `_nothing_to_run` says so.
    """
    chosen = [row for row in rows if row['selected']]
    skipped = [row['feature'] for row in rows if not row['selected']]
    if not chosen:
        return []
    print(SELECTED % (len(chosen), len(rows),
                      _plural(len(rows), 'feature', 'features'),
                      ', '.join('%s (%s)' % (row['feature'],
                                             '; '.join(row['reasons']))
                                for row in chosen)))
    if skipped:
        shown = ', '.join(skipped[:SKIPPED_SHOWN])
        if len(skipped) > SKIPPED_SHOWN:
            shown += ', and %d more' % (len(skipped) - SKIPPED_SHOWN)
        print(SKIPPED_FEATURES % (len(skipped),
                                  _plural(len(skipped), 'feature', 'features'),
                                  _plural(len(skipped), 'its', 'their'),
                                  shown))
    for line in untracked_lines(chosen):
        print(line)
    print('')
    return [row['feature'] for row in chosen]


# A run with no feature named that would run far more than the change touched.
WIDE = ('This runs %d features, and your change touches %d of them. '
        'To run %s: purlin:test %s --commit')
WIDE_NAMED = 10
WIDE_TIMES = 3


def wide_lines(project_root, features, selected, suites):
    """One line where a run with no feature named selected more than
    `WIDE_NAMED` features and more than `WIDE_TIMES` as many as the change
    touches, with the command for those alone; none otherwise, and none
    where the change touches no feature. The change is what
    `collisions.changed_here` names; it touches a feature by its spec, its
    `> Scope:` or a test file that carries its marker."""
    if len(selected) <= WIDE_NAMED:
        return []
    paths = collisions_module.changed_here(project_root)
    touched = covering_module.specs_of(project_root, features, paths)
    for path, found in markers_module.scan(project_root, suites).items():
        if path in paths:
            touched.update(marker.key()[0] for marker in found.markers)
    touched = sorted(touched.intersection(selected))
    if not touched or len(selected) <= WIDE_TIMES * len(touched):
        return []
    return [WIDE % (len(selected), len(touched),
                    'it alone' if len(touched) == 1 else 'those alone',
                    ' '.join(touched) if len(touched) <= WIDE_NAMED
                    else '<feature> ...')]


def untracked_lines(rows):
    """One line per untracked file beside the tests of the features it
    selected, sorted by path."""
    by_path = {}
    for row in rows:
        for path in row.get('untracked') or ():
            by_path.setdefault(path, set()).add(row['feature'])
    lines = []
    for path, found in sorted(by_path.items()):
        names = sorted(found)
        lines.append(NOT_TRACKED_LINE % (path, (
            "%s's tests" % names[0] if len(names) == 1 else
            'the tests of %s and %s' % (', '.join(names[:-1]), names[-1]))))
    return lines


def _nothing_to_run(project_root, args, features, suites):
    """A run with no feature named that selected nothing. The exit code.

    No test runs. `--commit` still commits every changed spec, marked test
    and the settings in one commit, then the evidence an earlier run wrote,
    so the hand-off to a sign-off is one command. `--audit` goes on to the
    audit of every feature's rules. The tests this run answers with are the
    ones the evidence already holds: a rule whose tests fail there exits 1.
    """
    print(NOTHING_TO_RUN)
    exit_code = 1 if (failed_rules(project_root)
                      or broken_specs(features)) else 0
    work = None
    if args.commit:
        print('')
        work = commit_all_work(project_root, features, suites)
    if args.action == 'audit':
        exit_code = _audit(project_root, args, features, sorted(features),
                           exit_code)
    if args.commit:
        commit_the_evidence(project_root, work)
    print('')
    print(status_module.sync_status(project_root))
    return exit_code


def _write_log(project_root, log):
    """The run's console log, written once to `.purlin/runtime/run.log`."""
    path = os.path.join(project_root, LOG_PATH)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write('\n'.join(log) + '\n')
    except (IOError, OSError):
        return None
    return LOG_PATH.replace(os.sep, '/')


# ---------------------------------------------------------------------------
# The audit
# ---------------------------------------------------------------------------

def _plural(count, one, many):
    return one if count == 1 else many


def _audit(project_root, args, features, selected, exit_code):
    """The `--audit` arm, after the tests have written their evidence.

    `audit_run.run` reads the rules of `selected` (`ai_audit RULE-1`), every
    passing one again under `--all`, or the rules `--settle` names alone,
    writes what it found under `audit` in each feature's local evidence and
    prints it. The exit code is the tests'
    (`run_script RULE-48`), or 1 where the audit stopped because the project
    changed while the audit ran.
    """
    import audit_run
    print('')
    stopped = audit_run.run(project_root, features, selected, again=args.all,
                            out=sys.stdout, settle=args.settle,
                            sound=args.sound)
    sys.stdout.flush()
    return 1 if stopped == 1 else exit_code


# ---------------------------------------------------------------------------
# CI
# ---------------------------------------------------------------------------

def _ci(project_root, args, features, sections, log, os_name, started):
    """The `--ci` arm: this system's sections, written and, when asked,
    committed.

    The run writes only its own operating system's section of
    `.purlin/evidence/ci/<feature>.json`, on whatever branch it is on. With
    `--commit` it makes one commit of the files under `ci/` and of any
    evidence file it removed, naming `started`, HEAD when the run began; it
    commits no spec, test or settings file, and nothing here pushes. The
    audit is not called here: `purlin:audit` runs on a person's machine.
    """
    _write_log(project_root, log)
    print('')
    paths = write_sections(project_root, features, sections, os_name, 'ci')
    removed = _prune(project_root, features)
    print(evidence_writer.written_line(paths, 'ci'))
    if args.commit:
        evidence_writer.commit_ci(project_root, started, removed)


if __name__ == '__main__':
    sys.exit(main())
