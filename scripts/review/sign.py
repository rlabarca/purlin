#!/usr/bin/env python3
"""Sign the evidence package for a version, as a signed commit.

    sign.py [--version <version>] [--project-root DIR]
    sign.py --show [--version <version>] [--project-root DIR]
    sign.py --answers FILE [--version <version>] [--project-root DIR]
    sign.py --check FILE | FOLDER

Any project may run it whenever it chooses. It reads the evidence committed
at HEAD, builds the evidence package for the version and walks it with a
person: who ran the tests, where and when, which results an earlier run
took and a later one reused, and each model the AI proofs ran on,
with how many proofs and how many runs each; an overview counting per system
the rules that pass their tests and the hand checks, the proofs a model
graded, per grader, what the audit found, how many last changes name a
co-author and how many test reports and AI outputs are kept with the
package; a
list to read before signing, which the signer may open: the audit's
findings, each proof settled with its test unchanged after them, then each
graded proof's runs with the grader and its reason; then one stop per hand check,
which shows the rule's last note where a sign-off holds one, and where the
person answers pass, fail or not done, and after a pass types what they saw or
presses Enter for no note. Any result but a pass ends the walk with nothing
signed, naming the check. On yes to
the last question it writes one file in one signed commit:

    .purlin/evidence/package/<version>.signoffs/<signer-slug>.json

The first sign-off of a version commits the package with it,
`.purlin/evidence/package/<version>.json`, and under
`.purlin/evidence/package/<version>.outputs/` each test report and each
folder of what an AI produced that the package lists and this machine
keeps, and writes the signed tag
`signed/<version>` on that commit; a later sign-off adds its own file alone
and the tag does not move. Where git could not write the tag, the next run
writes it on that commit, and a signer who already signed gets the tag alone.
`references/formats/signature_format.md` holds the sign-off field by field,
and `package_format.md` the package.

**A child project**, one with a parent project or a `name` in its
`.purlin/config.json`, writes `signed/<name>/<version>` and opens its
commit's subject on `<name>: `. **A project with projects below it** is
refused while a direct child is not signed at its code, naming the child;
the walk first offers each project below that must sign, deepest first,
`Sign <name> (<path>) first? yes / no`, and walks it on yes. `--show`
shows each such walk, then this project's. `--answers` reads each one's answers under
`projects`, by its name. `--project <name or path>` runs in the project of
that name or folder below `--project-root`. `references/projects.md` is the
one home of nested projects.

**Refusals**, in this order, each one line with nothing written and exit 1:
tracked files outside the evidence are changed and not committed; the
evidence is written and not committed; a test still carries a marker from
Purlin 0.9.5; no version is stated or named;
`signed/<version>` is on a commit this checkout does not hold, or the code
changed since it; the committed package does not match its fingerprint; a
result is not recorded on this version of the code, or a model an AI proof
names holds no counting result on it; a report a build wrote gave a result and
the evidence does not name its environment in full, the time the report holds
among it; a result was taken while files were changed and not committed; a
rule has no test; a rule does not pass; the branch's copy on the host, as this
checkout last fetched it, holds commits HEAD lacks; the signer already signed
this package. Then, for the walk and `--answers`, no key to sign with. A
direct child project not signed at its code is refused before the version is
read. Nothing is fetched and nothing is pushed.

**The key that signed** is read from the sign-off's commit once it is made.
Where it is not the key `user.signingkey` names, as when a global
`gpg.ssh.program` signs with a key of its own, the commit is taken back, no
tag is written, and one line names both keys.

`--show` prints what the walk shows, asks nothing, writes nothing and needs
no key. `--answers FILE` walks with the answers a JSON file gives, for an
agent whose shell has no terminal to ask in; it signs only where the file's
`sign` holds the signer's email address. `--check FILE` checks a package
against its fingerprint, then the test reports and the AI outputs beside it
against the sha256 the package lists for each; `--check FOLDER` checks every
package the project at that folder and each project below it hold. `--version <version>` names the version in place of
the one the project states.

Exit codes: 0 signed, shown, checked and matching, stopped, or declined; 1
refused, a hand check that is no pass, no key, the package or the commit
not written, the commit signed with another key, the tag not written, or not matching; 2 the command line
was wrong.
"""

import json
import math
import os
import re
import subprocess
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = os.path.dirname(_HERE)
for _path in (os.path.join(_SCRIPTS, 'mcp'), os.path.join(_SCRIPTS, 'export'),
              _HERE):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import audit_run                                               # noqa: E402
import config_engine                                           # noqa: E402
import package as package_module                               # noqa: E402
from purlin import facts as facts_module                       # noqa: E402
from purlin import projects as projects_module                 # noqa: E402
from purlin import report_data                                 # noqa: E402
from purlin import (console as console_module,                 # noqa: E402
                    evidence as evidence_module,
                    notices as notices_module,
                    outputs as outputs_module,
                    payload as payload_module,
                    signatures as signatures_module,
                    states as states_module,
                    status as status_module,
                    summary as summary_module)

SCHEMA = 'purlin-signoff/1'
USAGE = ('Usage: sign.py [--version <version>] [--show | --answers FILE | '
         '--check FILE] [--project-root DIR]')

# The refusals, in the order they are read.
NO_SIGNOFF_WORK_ONE = ('No sign-off: 1 file is changed and not committed. Commit it or '
                       'set it aside, then run purlin:sign again.')
NO_SIGNOFF_WORK_MANY = ('No sign-off: %d files are changed and not committed. Commit them '
                        'or set them aside, then run purlin:sign again.')
NO_SIGNOFF_EVIDENCE = ('No sign-off: the evidence is written and not committed. Run '
                       'purlin:test --commit, then purlin:sign.')
# Tests that still carry a marker from Purlin 0.9.5, as the status counts them.
NO_SIGNOFF_OLD_MARKER_ONE = ('No sign-off: 1 test still carries a marker from Purlin '
                             '0.9.5, which is not read. Run purlin:status to see it, '
                             'rewrite it, then purlin:sign.')
NO_SIGNOFF_OLD_MARKER_MANY = ('No sign-off: %d tests still carry a marker from Purlin '
                              '0.9.5, which is not read. Run purlin:status to see each, '
                              'rewrite them, then purlin:sign.')
NO_VERSION = ('No version: nothing in this project states one. Run purlin:sign --version '
              '<version>, or write it to a VERSION file.')
NO_SIGNOFF_ELSEWHERE = ('No sign-off: %s is at %s, which this checkout does not hold. '
                        'Pull, then run purlin:sign.')
NO_SIGNOFF_MOVED = ('No sign-off: %s is at %s, and the code has changed since. To sign this '
                    'code, name a new version: purlin:sign --version <version>.')
# The same two refusals for a project below, in its stop of the walk of a
# project above or run with --project: its path from the git top folder,
# then its name, as `purlin:sign --project <name>` names it. A version the
# project above is given is not this project's.
CHILD_NO_VERSION = ('%s: no version: nothing in this project states one. Write it to '
                    '%s/VERSION, or run purlin:sign --project %s --version <version>.')
CHILD_MOVED = ('No sign-off: %s is at %s, and the code has changed since. To sign this '
               'code, name a new version: write it to %s/VERSION, or run purlin:sign '
               '--project %s --version <version>.')
# A tag for this version that purlin:sign did not write: the tag, the version,
# the tag, and HAND_TAG_PUSHED where the checkout has a remote.
NO_SIGNOFF_HAND_TAG = ('No sign-off: %s names a commit that holds no evidence package '
                       'for %s, so purlin:sign did not write it. Delete it: git tag -d '
                       '%s%s. Then run purlin:sign again.')
HAND_TAG_PUSHED = ', and git push %s --delete %s if it was pushed'   # the remote, the tag
NO_SIGNOFF_PACKAGE = ('No sign-off: %s does not match its fingerprint: %s. Restore it as it '
                      'was signed, or name a new version: purlin:sign --version <version>.')
NO_SIGNOFF_NOT_THIS_CODE = ('No sign-off: these results are not recorded on this version '
                            'of the code, %s: %s. Run %s, then purlin:sign.')
NO_SIGNOFF_REPORT = ('No sign-off: these results were recorded from a report with no '
                     '%s: %s. Run %s, then purlin:sign.')
NO_SIGNOFF_DIRTY = ('No sign-off: these results were taken while files were changed and '
                    'not committed: %s. Run %s, then purlin:sign.')
NO_SIGNOFF_NO_TEST = 'No sign-off: %s at %s: %s. Run purlin:build %s, then purlin:sign.'
NO_SIGNOFF_FAILING = ('No sign-off: %s at %s: %s. Run purlin:status to see what is left, '
                      'then purlin:sign.')
NO_SIGNOFF_BEHIND = ('No sign-off: %s holds %s that %s does not, as this checkout last '
                     'fetched it. Pull, then run purlin:sign.')
ALREADY_SIGNED = '%s has already signed %s over this package; nothing was written.'
NOT_MADE = 'The sign-off commit was not made: %s. Nothing was signed; run purlin:sign again.'
NOT_WRITTEN = ('The evidence package was not written: %s. Nothing was signed; run '
               'purlin:sign again.')
NO_TAG_GIT = ('No tag: git could not write %s: %s. Fix that, then run purlin:sign again '
              'to write it.')
# What `--show` prints where the signer has signed and the tag is missing:
# the tag, the signer, the version, the sha7 of the signed commit.
TAG_NOT_WRITTEN = ('%s is not written yet: %s signed %s at %s. Run purlin:sign to write '
                   'the tag.')

# What runs a result again, by the source it came from. `%s` is the systems
# of the `ci` results named.
RUN_AGAIN = {'local': 'purlin:test --all --commit', 'ci': 'purlin:test on %s'}

# The key a signer signs with, and the commands that set one up.
NO_KEY = 'No key to sign with. These commands set one up:'
DEFAULT_KEY = '~/.ssh/id_ed25519'
KEYGEN = 'ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519 -N ""'
SIGNING_SETUP = (
    'git config gpg.format ssh',
    'git config user.signingkey ~/.ssh/id_ed25519.pub',
)

# The walk.
OVERVIEW = 'Signing %s at %s.'
OVERVIEW_RULES = '  %s on %s: %s, %s.'
# Under the run lines, where results come from tests an earlier run ran.
REUSED_ONE = ('1 result is reused from an earlier run: its test did not run on '
              'this version of the code. Before a release, stop and run '
              'purlin:test --clean --commit.')
REUSED_MANY = ('%d results are reused from earlier runs: their tests did not '
               'run on this version of the code. Before a release, stop and run '
               'purlin:test --clean --commit.')
OVERVIEW_AUDIT = '  The audit: %s.'             # summary.audit_words
# What git holds of a co-author, such as an AI: the rules, the proofs and the
# tests whose last change the package's `authors` give a co-author for.
OVERVIEW_CO_AUTHORS = ('  A co-author is named on the last change of %s, %s '
                       'and %s.')
# The test reports the package lists, and how many are committed with it.
OVERVIEW_REPORTS = '  Test reports kept with the package: %d of %d.'
# After it, where the first sign-off finds some missing: `1 is` or `<n> are`.
REPORTS_NOT_HERE = ' %s not on this machine, so %s not kept.'
OVERVIEW_NO_REPORTS = '  No test report is kept: no result names one.'
# The same for the folders holding what an AI produced, where the package
# lists one; REPORTS_NOT_HERE follows it too.
OVERVIEW_AI_OUTPUTS = '  AI outputs kept with the package: %d of %d.'
# A model the package's AI proofs name: the model, `<n> proofs`, then the
# runs each proof holds on it, `5 runs` or `3 to 10 runs`.
MODEL_LINE = 'AI proofs run on %s: %s, %s each.'
# The proofs a model grades: `<n> proofs`, the grader.
OVERVIEW_GRADED = '  Graded by an AI: %s, by %s.'
# What a signer reads of the AI proofs by themselves: each with a pass bar,
# with the pass rates its count fits, and each that kept a result a later set
# of runs replaced: the feature, RULE-N, PROOF-N, its word, the count and
# the model; then a graded proof's grader against a person.
AI_PROOF = '%s %s: %s %s %s.'
AI_PROOF_AT_BAR = ('%s %s: %s %s %s. %d of %d model runs failed, which '
                   'fits a true pass rate from %d%% to %d%%.')
AI_EARLIER = ' Earlier on the same inputs: %s.'
AI_GRADER = '%s %s: %s, %s.'
AUDIT_ASK = "To read before you sign: %s. list / go on: "
AUDIT_SHOWN = "To read before you sign: %s."
AUDIT_LIST = '  %s %s   %s'
# A proof settled with its test unchanged: the feature, RULE-N, and the
# sentence its rule's `no_bug` holds, `audit_run.UNCHANGED`.
AUDIT_JUDGED = '  %s %s: %s'
JUDGED_ONE = '1 proof settled with its test unchanged'
JUDGED_MANY = '%d proofs settled with their tests unchanged'
# One graded run: the feature, RULE-N, PROOF-N, the model, the run of how
# many, GRADE_WORDS, the grader, its reason.
AUDIT_GRADED = '  %s %s: %s on %s, run %d of %d, %s by %s: %s'
GRADE_WORDS = {True: 'accepted', False: 'rejected'}
GRADED_ONE = '1 proof graded by an AI'
GRADED_MANY = '%d proofs graded by an AI'
AUDIT_AGAIN = 'go on: '
STOP_HEAD = '%s %s   hand check'
HAND_ASK = '%s %s   result: pass, fail or not done, or stop: '
HAND_NOTE_ASK = '%s %s   what did you see, in one line, or Enter for no note, or stop: '
NO_NOTE = 'no note'
# A hand check that is no pass: the feature, RULE-N.
NOT_PASSED = {
    signatures_module.FAIL: (
        'No sign-off: the hand check %s %s reads fail. Nothing was signed. After the fix, '
        'run purlin:test --all --commit, then purlin:sign.'),
    signatures_module.NOT_DONE: (
        'No sign-off: the hand check %s %s reads not done. Nothing was signed. Make the '
        'check, then run purlin:sign.')}
STOPPED = ('Stopped at %s %s: nothing was signed. After the fix, run purlin:test --all '
           '--commit, then purlin:sign.')
SIGN_ASK = 'Sign the evidence package for %s as %s? [y/N] '
NOT_SIGNED = 'Nothing was signed.'
# The last question as an answers file is asked it, and where its `sign` is
# not the signer's address: the file, the address.
SIGN_ASK_TYPED = 'Sign the evidence package for %s as %s? Type that address to sign: '
NOT_SIGNED_ANSWERS = 'Nothing was signed: "sign" in %s must hold %s, typed by the person signing.'
# The commit was signed with another key than the one `user.signingkey`
# names: KEY_ENDING or NO_SSH_KEY, then the ending of the key named.
WRONG_KEY = ('No sign-off: the commit was signed with %s, not the key this checkout names, '
             'ending ...%s, so it was taken back and no tag was written. A global '
             'gpg.ssh.program or signing key is the usual cause. Run git config '
             'gpg.ssh.program ssh-keygen, then purlin:sign again.')
KEY_ENDING = 'the key ending ...%s'
NO_SSH_KEY = 'no SSH key this checkout can read'
SIGNED_AS = 'Signed %s as %s with the key ending ...%s.'
TAGGED = 'Tagged %s at %s.'
SIGNED_PUSH = 'Push the branch and the tag: git push origin %s'
TAG_STAYS = '%s stays at %s; this sign-off is added after it. Push it: git push origin%s'
SHOW_NEXT = 'Answer each stop, then run purlin:sign --answers <file>.'
# A project below that must sign first: its name, then its path from the git
# top folder, as the root's table shows them; the path alone where the name
# is the path (`first_words`).
SIGN_FIRST = 'Sign %s first? yes / no'
SIGN_FIRST_ASK = SIGN_FIRST + ' '
# `--check FOLDER`: each package's path from the folder, then what the check
# says of it.
CHECKED_AT = '%s: %s'
NO_PACKAGE_HERE = 'No evidence package in the project at %s or below it.'
MATCHES = 'The package matches its fingerprint.'
# What `--check` says of the reports the package lists: how many are beside
# it with the sha256 it records, of how many it lists.
REPORTS_MATCH = 'Reports beside the package that match their sha256: %d of %d.'
REPORT_DIFFERS = ('A report beside the package does not match it: %s gives the '
                  'sha256 %s, and the package records %s.')
AI_OUTPUTS_MATCH = 'AI outputs beside the package that match their sha256: %d of %d.'
AI_OUTPUT_DIFFERS = ('An AI output beside the package does not match it: %s gives '
                     'the sha256 %s, and the package records %s.')
# What `--check` says of each kind of output: the count line, then the line
# for one that differs.
CHECKED = {outputs_module.REPORT: (REPORTS_MATCH, REPORT_DIFFERS),
           outputs_module.AI_OUTPUT: (AI_OUTPUTS_MATCH, AI_OUTPUT_DIFFERS)}
NO_MATCH = 'The package does not match its fingerprint: %s.'

# A stop.
RESULT = '  %s: %s on %s'
NOTHING = '; nothing to check for %s: %s'
# The proofs whose result a run reused, and the sha7 of the commit
# the result was taken at.
CARRIED = '; %s reused from %s'
TIED_TO = '    tied to %s'
TIED_TO_NONE = '    tied to no test'
AUDIT_WEAK = 'What the audit found'
LAST_NOTE = 'Last note'
NO_TEST_RUNS = '  No test runs for this rule: you check it here.'
# What was reworded since a hand check's last note, by `hand_notes`' `changed`.
NOTE_CHANGED = {('rule',): "  The rule's wording changed since this note.",
                ('proof',): "  The proof's wording changed since this note.",
                ('rule', 'proof'): "  The rule's and the proof's wording changed since this note."}

# The agent's walk.
ANSWERS_MISSING = ('No sign-off: %s has no result in %s. Answer every stop pass, '
                   'fail, not done or stop, then run purlin:sign --answers %s again.')
ANSWERS_UNREAD = 'No sign-off: %s cannot be read: %s.'

NOT_A_DIRECTORY = 'sign.py: %s is not a directory.'

# The records a sign-off does not count as changed files.
EVIDENCE_DIR = '.purlin/evidence/'

EXIT_OK = 0
EXIT_NOTHING = 1
EXIT_BAD_INVOCATION = 2


class Stopped(Exception):
    """The person stopped the walk at a hand check; nothing is written."""

    def __init__(self, stop):
        Exception.__init__(self, '%s %s' % (stop['feature'], stop['rule']))
        self.stop = stop


# ---------------------------------------------------------------------------
# git
# ---------------------------------------------------------------------------

def _git(project_root, *args):
    try:
        return subprocess.run(['git'] + list(args), capture_output=True,
                              text=True,
                              encoding='utf-8', errors='replace', cwd=project_root, timeout=60)
    except (subprocess.SubprocessError, OSError) as error:
        return subprocess.CompletedProcess(args, 1, '', str(error))


def _git_out(project_root, *args):
    """What a git command prints, stripped, or '' when it fails."""
    result = _git(project_root, *args)
    return result.stdout.strip() if result.returncode == 0 else ''


_GIT_ERRORS = ('fatal: ', 'error: ')


def _first_line(result):
    """The first line of git's own message for a failed command.

    The first line that starts `fatal:` or `error:` answers, with that word
    cut; otherwise the first line printed. The closing stop is cut, since the
    line that carries it adds its own.
    """
    lines = [line.strip() for text in (result.stderr, result.stdout)
             for line in str(text or '').splitlines() if line.strip()]
    for line in lines:
        if line.startswith(_GIT_ERRORS):
            return line.split(': ', 1)[1].rstrip('.')
    if lines:
        return lines[0].rstrip('.')
    return 'git exited with %d' % result.returncode


def uncommitted_work(project_root):
    """How many tracked files outside `.purlin/evidence/` are changed and not
    committed, the settings file among them.

    A file git does not track is not counted: it is in no commit, so it is
    in nothing the sign-off signs. The evidence has its own refusal.
    """
    result = _git(project_root, 'status', '--porcelain', '-z',
                  '--untracked-files=no', '--', '.')
    if result.returncode != 0:
        return 0
    prefix = projects_module.git_prefix(project_root)
    count = 0
    fields = result.stdout.split('\0')
    while fields:
        field = fields.pop(0)
        if len(field) < 4:
            continue
        if field[0] in 'RC' and fields:
            fields.pop(0)
        path = projects_module.strip_prefix(prefix, field[3:])
        if path and not projects_module.is_record(path, (EVIDENCE_DIR,)):
            count += 1
    return count


def behind_host(project_root):
    """`(ref, count)` when the branch's copy on the host holds commits HEAD lacks.

    The ref is the checked-out branch's upstream, else `origin/<branch>`
    where that exists; the count is `git rev-list --count HEAD..<ref>`, as
    this checkout last fetched it. None when there is no such ref, when HEAD
    names no branch, or when the copy holds nothing HEAD lacks. Nothing is
    fetched.
    """
    ref = _git_out(project_root, 'rev-parse', '--abbrev-ref', '@{upstream}')
    if not ref:
        branch = _branch(project_root)
        if not branch:
            return None
        ref = 'origin/%s' % branch
        if not _git_out(project_root, 'rev-parse', '--verify', '--quiet',
                        'refs/remotes/%s' % ref):
            return None
    count = _git_out(project_root, 'rev-list', '--count', 'HEAD..%s' % ref)
    if not count.isdigit() or int(count) == 0:
        return None
    return ref, int(count)


def behind_words(count):
    """`1 commit` or `<n> commits`."""
    return '%d commit%s' % (count, '' if count == 1 else 's')


def _branch(project_root):
    """The checked-out branch's short name, or '' on a detached HEAD."""
    return _git_out(project_root, 'symbolic-ref', '--quiet', '--short', 'HEAD')


def _remote(project_root):
    """`origin` where the checkout has it, else its first remote, else ''."""
    names = _git_out(project_root, 'remote').split()
    return 'origin' if 'origin' in names else (names[0] if names else '')


def tag_exists(project_root, name):
    """True when the repository already carries this tag."""
    return _git(project_root, 'rev-parse', '--verify', '--quiet',
                'refs/tags/%s' % name).returncode == 0


def write_tag(project_root, name, message, at):
    """Write a signed annotated tag on the commit `at`. `(ok, git's first line)`."""
    made = _git(project_root, 'tag', '-s', name, '-m', message, at)
    if made.returncode != 0:
        return False, _first_line(made)
    return True, ''


def tag_message(version, package):
    """What the tag says: the version, and the commit the package describes."""
    return 'Signed %s.\n\nCommit: %s\n' % (version, package.get('commit')
                                         or 'unknown')


def signing_configured(project_root):
    """True when this checkout names an SSH key to sign a commit with."""
    return (_git_out(project_root, 'config', '--get', 'gpg.format') == 'ssh'
            and signatures_module.key_fingerprint(project_root) is not None)


def no_key_lines():
    """The lines to print when there is no key to sign with.

    `ssh-keygen` is named only while the key it would write does not exist.
    """
    lines = [NO_KEY]
    if not os.path.exists(signatures_module.expand_home(DEFAULT_KEY)):
        lines.append('  %s' % KEYGEN)
    lines.extend('  %s' % command for command in SIGNING_SETUP)
    return lines


# ---------------------------------------------------------------------------
# The refusals
# ---------------------------------------------------------------------------

def _count(one, many, count):
    return one if count == 1 else many % count


def _rule_number(rule_id):
    digits = str(rule_id).rsplit('-', 1)[-1]
    return int(digits) if digits.isdigit() else 0


def failing_fill(package):
    """`(count words, rules)` for what stops a sign-off, or None.

    The rules whose work left is in `summary.BLOCKING`, by feature then
    number, as `sample_age RULE-2, RULE-3; stability RULE-1`, then the test
    comments to correct, as `1 test comment to correct`.
    """
    named = {}
    for feature in package.get('features') or ():
        for rule in feature.get('rules') or ():
            if rule.get('left') in summary_module.BLOCKING:
                named.setdefault(feature.get('name'), []).append(rule.get('id'))
    corrections = sum(int(item.get('count') or 0)
                      for item in package.get('left') or ()
                      if item.get('kind') == 'to_correct')
    if not named and not corrections and package.get('met'):
        return None
    count = sum(len(rules) for rules in named.values())
    parts = ['%s %s' % (name, ', '.join(sorted(rules, key=_rule_number)))
             for name, rules in sorted(named.items())]
    if corrections:
        parts.append(_count('1 test comment to correct',
                            '%d test comments to correct', corrections))
    if not parts:
        parts = ['%s: %s' % (item.get('text'), item.get('command'))
                 for item in package.get('left') or ()
                 if item.get('kind') in summary_module.BLOCKING]
    return (_count('1 rule does not pass', '%d rules do not pass', count),
            '; '.join(parts))


def no_test_fill(package):
    """`(count words, rules, feature)` for the rules with no test, or None.

    The rules whose work left is `no_test`, a rule with no proof and no test
    among them, named as `failing_fill` names rules; `feature` is the first
    of them, which `purlin:build` is run for.
    """
    named = {}
    for feature in package.get('features') or ():
        for rule in feature.get('rules') or ():
            if rule.get('left') == 'no_test':
                named.setdefault(feature.get('name'), []).append(rule.get('id'))
    if not named:
        return None
    count = sum(len(rules) for rules in named.values())
    parts = ['%s %s' % (name, ', '.join(sorted(rules, key=_rule_number)))
             for name, rules in sorted(named.items())]
    return (_count('1 rule has no test', '%d rules have no test', count),
            '; '.join(parts), sorted(named)[0])


def off_code_fill(package, project_root):
    """`(what, commands)` for the results not recorded on this code, or
    None: a result whose section names other code, then a model an AI proof
    names that holds no counting result on this commit, named as a system
    is."""
    return _results_fill(package_module.off_code(package, project_root)
                         + package_module.models_not_run(package))


def dirty_fill(package, project_root):
    """`(what, commands)` for the results taken while files were changed and
    not committed, or None."""
    return _results_fill(package_module.taken_dirty(package, project_root))


def _results_fill(found):
    """`(what, commands)` for `[(system words, source, [features])]`, or None."""
    if not found:
        return None
    by_system, sources, elsewhere = [], set(), []
    for words, source, names in found:
        sources.add(source)
        if source == 'ci' and words not in elsewhere:
            elsewhere.append(words)
        known = next((item for item in by_system if item[0] == words), None)
        if known is None:
            by_system.append((words, list(names)))
        else:
            known[1].extend(name for name in names if name not in known[1])
    what = '; '.join('%s on %s' % (', '.join(sorted(names)), words)
                     for words, names in by_system)
    fill = {'local': RUN_AGAIN['local'],
            'ci': RUN_AGAIN['ci'] % ' and '.join(elsewhere)}
    commands = ' and '.join(fill[source] for source in ('local', 'ci')
                            if source in sources)
    return what, commands


def _signer(project_root):
    return _git_out(project_root, 'config', '--get', 'user.email')


def committed_package(project_root, version):
    """`(package, why)` for the package HEAD's tree holds for `version`.

    `(None, None)` where HEAD holds none; `(None, why)` where the one it
    holds does not match its own fingerprint, as `package.check_bytes` reads
    its bytes.
    """
    held = _git_bytes(project_root, 'show', projects_module.show_spec(
        'HEAD', signatures_module.package_rel(version)))
    if held is None:
        return None, None
    why = package_module.check_bytes(held)
    if why:
        return None, why
    return json.loads(held.decode('utf-8')), None


def _git_bytes(project_root, *args):
    """What a git command prints, as bytes, or None when it fails."""
    try:
        done = subprocess.run(['git'] + list(args), capture_output=True,
                              cwd=project_root, timeout=60)
    except (subprocess.SubprocessError, OSError):
        return None
    return done.stdout if done.returncode == 0 else None


def unwritten_tag_at(project_root, version):
    """The commit a missing `signed/<version>` belongs on, or None.

    That is the commit that added the package HEAD holds for the version,
    where the code has not changed since: a sign-off was committed there and
    git could not write its tag.
    """
    rel = signatures_module.package_rel(version)
    if _git(project_root, 'cat-file', '-e',
            projects_module.show_spec('HEAD', rel)).returncode != 0:
        return None
    at = _git_out(project_root, 'log', '-n', '1', '--diff-filter=A',
                  '--format=%H', '--', rel)
    if not at or not package_module.only_records_between(project_root, at,
                                                         'HEAD'):
        return None
    return at


def refusal(project_root, name=None, children=True, below=None):
    """What stands in the way of a sign-off: `(lines, exit, info)`.

    With `children` false a direct child project not signed at its code
    refuses nothing: the walk offers to sign it first. `below`, `(path,
    name)`, is a project below the one the session is in: its refusals for
    the version name it (`CHILD_NO_VERSION`, `CHILD_MOVED`).

    `lines` is empty when nothing does, and `info` then holds what the walk
    reads: `version`, `tag`, `first` (no tag is written yet), `package`,
    `written` (the package is to be written with the sign-off), `head`,
    `email`, `tag_at` (the commit a tag git could not write belongs on, or
    None), `tag_only` (the signer already signed, and only the tag is
    left to write) and `kept`, how many of the outputs the package lists
    are kept with it, by kind: on this machine where the package is to be
    written, in HEAD's tree where it is committed.
    """
    changed = uncommitted_work(project_root)
    if changed:
        return ([_count(NO_SIGNOFF_WORK_ONE, NO_SIGNOFF_WORK_MANY, changed)],
                EXIT_NOTHING, None)
    if package_module.uncommitted_evidence(project_root):
        return [NO_SIGNOFF_EVIDENCE], EXIT_NOTHING, None
    # Read once nothing tracked is changed, so the files read are the commit's.
    old = len(status_module.old_markers(project_root))
    if old:
        return ([_count(NO_SIGNOFF_OLD_MARKER_ONE, NO_SIGNOFF_OLD_MARKER_MANY,
                        old)], EXIT_NOTHING, None)
    if children:
        child = package_module.child_refusal(project_root)
        if child:
            return [child], EXIT_NOTHING, None
    version = (str(name or '').strip()
               or package_module.project_version(project_root))
    if not version:
        return ([CHILD_NO_VERSION % (below[0], below[0], below[1]) if below
                 else NO_VERSION], EXIT_NOTHING, None)
    head = _git_out(project_root, 'rev-parse', 'HEAD')
    tag = package_module.tag_name(version, project_root)
    first = not tag_exists(project_root, tag)
    tag_at = None
    if first:
        tag_at = unwritten_tag_at(project_root, version)
    else:
        at = _git_out(project_root, 'rev-parse', '%s^{commit}' % tag)
        if signatures_module.package_at(project_root, version, at) is None:
            # No sign-off writes a tag without the package beside it: this
            # one was typed by hand, and signing after it would count for
            # nothing while it stands.
            remote = _remote(project_root)
            pushed = HAND_TAG_PUSHED % (remote, tag) if remote else ''
            return ([NO_SIGNOFF_HAND_TAG % (tag, version, tag, pushed)],
                    EXIT_NOTHING, None)
        if _git(project_root, 'merge-base', '--is-ancestor', at,
                'HEAD').returncode != 0:
            return [NO_SIGNOFF_ELSEWHERE % (tag, at[:7])], EXIT_NOTHING, None
        if not package_module.only_records_between(project_root, at, 'HEAD'):
            return ([CHILD_MOVED % (tag, at[:7], below[0], below[1]) if below
                     else NO_SIGNOFF_MOVED % (tag, at[:7])], EXIT_NOTHING,
                    None)
    package = None
    if tag_at or not first:
        package, why = committed_package(project_root, version)
        if why:
            return ([NO_SIGNOFF_PACKAGE % (
                signatures_module.package_rel(version), why)],
                EXIT_NOTHING, None)
    written = package is None
    if written:
        try:
            package = package_module.build(project_root, version)
        except (package_module.PackageError, IOError, OSError) as error:
            return [NOT_WRITTEN % str(error).rstrip('.')], EXIT_NOTHING, None
    off = off_code_fill(package, project_root)
    if off:
        return ([NO_SIGNOFF_NOT_THIS_CODE % (head[:7], off[0], off[1])],
                EXIT_NOTHING, None)
    missing, given = package_module.report_gaps(package, project_root)
    if given:
        return ([NO_SIGNOFF_REPORT % ((', '.join(missing),)
                                      + _results_fill(given))],
                EXIT_NOTHING, None)
    dirty = dirty_fill(package, project_root)
    if dirty:
        return [NO_SIGNOFF_DIRTY % dirty], EXIT_NOTHING, None
    no_test = no_test_fill(package)
    if no_test:
        return ([NO_SIGNOFF_NO_TEST % (no_test[0], head[:7], no_test[1],
                                       no_test[2])], EXIT_NOTHING, None)
    failing = failing_fill(package)
    if failing:
        return ([NO_SIGNOFF_FAILING % (failing[0], head[:7], failing[1])],
                EXIT_NOTHING, None)
    behind = behind_host(project_root)
    if behind:
        ref, count = behind
        return ([NO_SIGNOFF_BEHIND % (ref, behind_words(count), head[:7])],
                EXIT_NOTHING, None)
    email = _signer(project_root)
    signed = already_signed(project_root, version, email, package)
    if signed and not tag_at:
        return [ALREADY_SIGNED % (email, version)], EXIT_NOTHING, None
    return [], EXIT_OK, {'version': version, 'tag': tag, 'first': first,
                         'package': package, 'written': written,
                         'head': head, 'email': email, 'tag_at': tag_at,
                         'tag_only': bool(signed and tag_at),
                         'reused': payload_module.reused_results(project_root),
                         'kept': kept_outputs(project_root, package, written)}


def _of_kind(package, kind):
    """The entries of the package's `outputs` of one kind."""
    return [item for item in package.get('outputs') or ()
            if item.get('kind') == kind]


def kept_outputs(project_root, package, written):
    """`{kind: count}`: how many of the outputs a package lists are kept
    with it, the reports and the AI outputs counted apart.

    For a package this sign-off is to write, the ones this machine keeps,
    which the sign-off commits; for a committed one, the ones HEAD's tree
    holds at the paths it lists.
    """
    counts = {}
    for kind in CHECKED:
        listed = _of_kind(package, kind)
        if written:
            counts[kind] = outputs_module.on_this_machine(project_root,
                                                          listed)
        else:
            counts[kind] = sum(
                1 for item in listed
                if _git(project_root, 'cat-file', '-e',
                        projects_module.show_spec(
                            'HEAD', str(item.get('file') or ''))
                        ).returncode == 0)
    return counts


def _held_signoff(project_root, rel):
    """The sign-off HEAD's tree holds at a path: a dict, {} for a file that
    is not one, or None where HEAD holds no such file."""
    held = _git_bytes(project_root, 'show',
                      projects_module.show_spec('HEAD', rel))
    if held is None:
        return None
    try:
        data = json.loads(held.decode('utf-8'))
    except (UnicodeDecodeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def signoff_rel(project_root, version, email):
    """Where one signer's sign-off of `version` goes, `/` separated.

    `<slug>.json`, or `<slug>-2.json`, `-3` and on where HEAD holds that
    name for another `signer`, so two signers never share a file. Addresses
    are compared with their case set aside.
    """
    folder = signatures_module.signoffs_dir(version)
    slug = signatures_module.signer_slug(email)
    number = 1
    while True:
        rel = '%s/%s%s.json' % (folder, slug,
                                '' if number == 1 else '-%d' % number)
        held = _held_signoff(project_root, rel)
        if held is None or (str(held.get('signer') or '').lower()
                            == str(email or '').lower()):
            return rel
        number += 1


def already_signed(project_root, version, email, package):
    """True when HEAD holds this signer's sign-off over this very package."""
    earlier = _held_signoff(project_root,
                            signoff_rel(project_root, version, email))
    return bool(earlier) and (earlier.get('package_hash')
                              == package.get('fingerprint'))


# ---------------------------------------------------------------------------
# What the package shows
# ---------------------------------------------------------------------------

def package_rules(package):
    """Every rule of the package as `(feature, rule entry)`, by feature and number."""
    found = []
    for feature in sorted(package.get('features') or (),
                          key=lambda entry: str(entry.get('name'))):
        for rule in sorted(feature.get('rules') or (),
                           key=lambda entry: _rule_number(entry.get('id'))):
            found.append((feature.get('name'), rule))
    return found


def _hand_check(rule):
    return any(proof.get('manual') for proof in rule.get('proofs') or ())


def _by_hand_alone(rule):
    """True where the rule's every proof is `@manual`: no test runs for it."""
    proofs = rule.get('proofs') or ()
    return bool(proofs) and all(proof.get('manual') for proof in proofs)


def _weak(rule):
    """True where the rule's strong cell reads `weak`."""
    strong = (rule.get('statuses') or {}).get('strong') or {}
    return strong.get('word') == 'weak'


# The sentence `no_bug` holds for a proof settled with its test unchanged.
_JUDGED = re.compile('^%s$' % re.escape(audit_run.UNCHANGED).replace(
    re.escape('%s'), r'PROOF-\d+'))


def _judged(rule):
    """Each sentence of the rule's `no_bug` saying a proof was settled with
    its test unchanged, whatever the rule's verdict."""
    return [str(line) for line in (rule.get('audit') or {}).get('no_bug') or ()
            if _JUDGED.match(str(line))]


def _chosen_results(rule):
    """`{os: result}`: per system, a current result before one that is not,
    then one under the source `ci` before one under `local`."""
    chosen = {}
    for result in rule.get('results') or ():
        system = result.get('os')
        if not system:
            continue
        rank = (not result.get('current'), result.get('source') != 'ci')
        if system not in chosen or rank < chosen[system][0]:
            chosen[system] = (rank, result)
    return {system: pair[1] for system, pair in chosen.items()}


def _systems(names):
    return ([name for name in states_module.SYSTEM_ORDER if name in names]
            + sorted(name for name in names
                     if name not in states_module.SYSTEM_ORDER))


def last_notes(project_root):
    """`{(feature, rule): {'notes': [line], 'changed': [...]}}`: each hand
    check's last note, from the same source and in the same words as the
    dashboard shows it, and what was reworded since."""
    return signatures_module.hand_notes(project_root)


def plan(package, notes=None, kept=None):
    """What the walk shows: the models the AI proofs ran on, the overview's
    numbers, the AI proofs' own lines, the weak rules, the proofs settled with their test unchanged,
    the graded proofs and the stops.

    `notes` is what `last_notes` gives; each stop carries its rule's lines
    as `last_notes` and what was reworded since them as `changed`. `kept`
    is `kept_outputs`' answer."""
    notes = notes or {}
    kept = kept or {}
    rules = package_rules(package)
    per_system = {}
    weak, judged, graded, stops = [], [], [], []
    for feature, rule in rules:
        for system, result in _chosen_results(rule).items():
            counts = per_system.setdefault(system, {'rules': 0, 'passing': 0,
                                                    'hand_checks': 0})
            counts['rules'] += 1
            if states_module.passes(result.get('result')) \
                    and not _by_hand_alone(rule):
                counts['passing'] += 1
            if _hand_check(rule):
                counts['hand_checks'] += 1
        if _weak(rule):
            weak.append({'feature': feature, 'rule': rule.get('id'),
                         'entry': rule})
        judged.extend({'feature': feature, 'rule': rule.get('id'),
                       'sentence': sentence} for sentence in _judged(rule))
        graded.extend({'feature': feature, 'rule': rule.get('id'),
                       'proof': proof}
                      for proof in rule.get('proofs') or ()
                      if proof.get('graded'))
        if _hand_check(rule):
            noted = notes.get((feature, rule.get('id'))) or {}
            stops.append({'feature': feature, 'rule': rule.get('id'),
                          'entry': rule,
                          'last_notes': list(noted.get('notes') or ()),
                          'changed': list(noted.get('changed') or ())})
    audit = package.get('audit') or {}
    keys = [key for key, _word in summary_module.AUDIT_WORDS]
    audited = any(audit.get(key) for key in keys if key != 'not_audited')
    overview = {
        'systems': [dict(per_system[name], os=name)
                    for name in _systems(per_system)],
        'audit': ({key: audit.get(key) or 0 for key in keys}
                  if audited else None),
        'graded': grader_counts(graded),
        'co_authors': co_author_counts(rules),
        'reports': _kept_counts(package, kept, outputs_module.REPORT),
        'ai_outputs': _kept_counts(package, kept, outputs_module.AI_OUTPUT)}
    return {'models': model_counts(rules), 'overview': overview,
            'ai_proofs': ai_proof_lines(package, rules),
            'weak': weak, 'judged': judged, 'graded': graded, 'stops': stops}


# The normal value a 95% interval is taken at.
_Z95 = 1.959963984540054


def pass_rates(passed, of):
    """`(low, high)`: the true pass rates a count of `passed` in `of` runs
    fits, in whole percentages. The ends of the 95% Wilson score interval,
    the low one rounded down and the high one up, so the range is never said
    to be narrower than it is."""
    if not of:
        return 0, 100
    rate, square = passed / of, _Z95 ** 2
    middle = (rate + square / (2 * of)) / (1 + square / of)
    half = (_Z95 / (1 + square / of)) * math.sqrt(
        rate * (1 - rate) / of + square / (4 * of * of))
    # Rounded first at a place no reader sees, so 0 stays 0 and 1 stays 1.
    return (max(0, math.floor(round((middle - half) * 100, 9))),
            min(100, math.ceil(round((middle + half) * 100, 9))))


def ai_proof_lines(package, rules):
    """What the walk says of the AI proofs by themselves, no line where
    there is nothing to say: each proof with a pass bar or with a result a
    later one replaced, per model; each graded proof's grader against a
    person; then each name two models of the provider answered under."""
    counted, graders = [], []
    for feature, rule in rules:
        for proof in rule.get('proofs') or ():
            for model in proof.get('models') or ():
                line = _ai_proof_line(feature, rule.get('id'), proof, model)
                if line:
                    counted.append(line)
            if proof.get('graded'):
                graders.append(AI_GRADER % (
                    feature, rule.get('id'), proof.get('id'),
                    evidence_module.grader_agreed(proof.get('grader_check'))))
    return counted + graders + [
        notices_module.model_changed(*changed) for changed
        in states_module.changed_models(package.get('features'))]


def _ai_proof_line(feature, rule_id, proof, model):
    """One model's line, or None for one with no bar and nothing earlier."""
    earlier = model.get('earlier') or ()
    if not model.get('bar') and not earlier:
        return None
    named = (feature, rule_id, proof.get('id'), model.get('word'),
             states_module.count_on(model))
    if model.get('bar'):
        passed, of = model.get('passed') or 0, model.get('of') or 0
        line = AI_PROOF_AT_BAR % (named + (of - passed, of)
                                  + pass_rates(passed, of))
    else:
        line = AI_PROOF % named
    if earlier:
        line += AI_EARLIER % ', '.join(
            '%d of %d' % (one.get('passed') or 0, one.get('of') or 0)
            for one in earlier)
    return line


def _kept_counts(package, kept, kind):
    """`{named, kept}` for the outputs of one kind the package lists."""
    return {'named': len(_of_kind(package, kind)), 'kept': kept.get(kind, 0)}


def model_counts(rules):
    """`[{model, proofs, runs}]`: each model the package's AI proofs name,
    in the order it first names them, with how many proofs ran on it and
    `runs`, the least and the most runs one of those proofs holds on it.
    `rules` is `package_rules`' answer."""
    found = []
    for _feature, rule in rules:
        for proof in rule.get('proofs') or ():
            for model in proof.get('models') or ():
                count = len(model.get('runs') or ())
                known = next((item for item in found
                              if item['model'] == model.get('model')), None)
                if known is None:
                    found.append({'model': model.get('model'), 'proofs': 1,
                                  'runs': [count, count]})
                else:
                    known['proofs'] += 1
                    known['runs'] = [min(known['runs'][0], count),
                                     max(known['runs'][1], count)]
    return found


def grader_counts(graded):
    """`[{grader, proofs}]`: each grader, in the order the package first
    names it, with how many proofs it grades. `graded` is `plan`'s."""
    found = []
    for item in graded:
        grader = item['proof'].get('graded')
        known = next((one for one in found if one['grader'] == grader), None)
        if known is None:
            found.append({'grader': grader, 'proofs': 1})
        else:
            known['proofs'] += 1
    return found


def model_lines(models):
    """One line per model of `model_counts`' answer."""
    lines = []
    for item in models:
        least, most = item['runs']
        runs = ('1 run' if most == 1 else '%d runs' % most
                if least == most else '%d to %d runs' % (least, most))
        lines.append(MODEL_LINE % (
            item['model'], _count('1 proof', '%d proofs', item['proofs']),
            runs))
    return lines


def co_author_counts(rules):
    """`{rules, proofs, tests}`: how many of each the package's `authors`
    give a co-author for on the last change, a test counted once however
    many proofs it is tied to. `rules` is `package_rules`' answer."""
    counts = {'rules': 0, 'proofs': 0, 'tests': 0}
    tests = set()
    for _feature, rule in rules:
        authors = rule.get('authors') or {}
        if (authors.get('rule') or {}).get('co_authors'):
            counts['rules'] += 1
        counts['proofs'] += sum(1 for proof in authors.get('proofs') or ()
                                if proof.get('changed_co_authors'))
        tests.update((test.get('file'), test.get('name'))
                     for test in authors.get('tests') or ()
                     if test.get('changed_co_authors'))
    counts['tests'] = len(tests)
    return counts


def overview_lines(info, shown):
    """The run lines, how many results were reused from earlier runs where any
    were, a line per model the AI proofs ran on, then what is
    signed, the rules per system, the proofs a model graded, what is to be
    read of the AI proofs by themselves (`ai_proof_lines`), the audit, the
    last changes that name a co-author and the outputs kept."""
    package = info['package']
    lines = package_module.run_lines(package)
    if info['reused']:
        lines.append(REUSED_ONE if info['reused'] == 1
                     else REUSED_MANY % info['reused'])
    lines.extend(model_lines(shown['models']))
    lines.append(OVERVIEW % (info['version'],
                             str(package.get('commit') or '')[:7]))
    for system in shown['overview']['systems']:
        lines.append(OVERVIEW_RULES % (
            _count('1 rule', '%d rules', system['rules']),
            evidence_module.os_word(system['os']),
            _count('1 passes its tests', '%d pass their tests',
                   system['passing']),
            'no hand check' if not system['hand_checks']
            else _count('1 has a hand check', '%d have a hand check',
                        system['hand_checks'])))
    lines.extend(OVERVIEW_GRADED % (
        _count('1 proof', '%d proofs', item['proofs']), item['grader'])
        for item in shown['overview']['graded'])
    lines.extend('  %s' % line for line in shown['ai_proofs'])
    audit = shown['overview']['audit']
    if audit:
        lines.append(OVERVIEW_AUDIT % summary_module.audit_words(audit))
    named = shown['overview']['co_authors']
    lines.append(OVERVIEW_CO_AUTHORS % (
        _count('1 rule', '%d rules', named['rules']),
        _count('1 proof', '%d proofs', named['proofs']),
        _count('1 test', '%d tests', named['tests'])))
    lines.append(reports_line(shown['overview']['reports'], info['written']))
    if shown['overview']['ai_outputs']['named']:
        lines.append(reports_line(shown['overview']['ai_outputs'],
                                  info['written'], OVERVIEW_AI_OUTPUTS))
    return lines


def reports_line(reports, written, words=OVERVIEW_REPORTS):
    """The overview's line on the test reports, or with `words` on the AI
    outputs: how many of the ones the package lists are kept with it, and,
    where this sign-off writes the package, how many this machine does not
    hold."""
    named, kept = reports['named'], reports['kept']
    if not named:
        return OVERVIEW_NO_REPORTS
    line = words % (kept, named)
    if written and kept < named:
        line += REPORTS_NOT_HERE % (
            ('1 is', 'it is') if named - kept == 1
            else ('%d are' % (named - kept), 'they are'))
    return line


def audit_list_lines(weak, judged=(), graded=()):
    """One line per finding of each weak rule, the rule named on each; then
    one per proof settled with its test unchanged, of a rule of any verdict;
    then one per run of each graded proof that holds a grade, naming the
    model, the run, the grader and its reason."""
    lines = []
    for item in weak:
        findings = (item['entry'].get('audit') or {}).get('findings') or ()
        for finding in findings or ('',):
            lines.append((AUDIT_LIST % (item['feature'], item['rule'],
                                        finding)).rstrip())
    lines.extend(AUDIT_JUDGED % (item['feature'], item['rule'],
                                 item['sentence']) for item in judged)
    for item in graded:
        proof = item['proof']
        for model in proof.get('models') or ():
            runs = model.get('runs') or ()
            for index, run in enumerate(runs, 1):
                grade = run.get('grade') or {}
                if grade.get('accepted') not in GRADE_WORDS:
                    continue
                lines.append(AUDIT_GRADED % (
                    item['feature'], item['rule'], proof.get('id'),
                    model.get('model'), index, len(runs),
                    GRADE_WORDS[grade['accepted']], grade.get('model'),
                    grade.get('reason')))
    return lines


def _listed(shown):
    """True where the walk has findings to offer as a list."""
    return bool(shown['weak'] or shown['judged'] or shown['graded'])


def _proof_tags(proof):
    """` (@manual)`, ` (@env(windows))`, both, or '' for a proof with neither."""
    tags = []
    if proof.get('manual'):
        tags.append('@manual')
    if proof.get('env'):
        tags.append('@env(%s)' % proof['env'])
    return ' (%s)' % ' '.join(tags) if tags else ''


def tied_lines(entry, proof_id, manual=False):
    """Each test tied to a proof, as `file::name`; one line saying there is
    none where no test is tied. A `@manual` proof has no test to name."""
    if manual:
        return []
    lines = [TIED_TO % ('%s::%s' % (test.get('file'), test.get('name')))
             for test in entry.get('tests') or ()
             if test.get('proof') == proof_id]
    return lines or [TIED_TO_NONE]


def result_lines(entry):
    """One line per system: its words, the word its results read, the machine,
    each proof that found nothing to check, with its reason, and the proofs
    whose result was reused, with the commit it was taken at. A
    rule whose every proof is `@manual` has one line, saying no test runs
    for it."""
    if _by_hand_alone(entry):
        return [NO_TEST_RUNS]
    chosen = _chosen_results(entry)
    lines = []
    for system in _systems(chosen):
        result = chosen[system]
        line = RESULT % (evidence_module.os_word(system),
                         result.get('result') or 'not run',
                         result.get('machine') or result.get('runner')
                         or 'an unnamed machine')
        for item in result.get('nothing_to_check') or ():
            line += NOTHING % (item.get('proof'), item.get('reason'))
        for commit, proofs in _carried_from(result):
            line += CARRIED % (', '.join(proofs), commit[:7])
        lines.append(line)
    return lines


def _carried_from(result):
    """`[(commit, [proof])]` for a result's carried proofs, in the order the
    package lists them, the proofs of one commit together."""
    found = []
    for item in result.get('carried') or ():
        commit = str(item.get('commit') or '')
        known = next((pair for pair in found if pair[0] == commit), None)
        if known is None:
            found.append((commit, [item.get('proof')]))
        else:
            known[1].append(item.get('proof'))
    return found


def render_stop(stop):
    """One hand check's stop: its head, the rule, each proof with its tests,
    the results on each system, the audit's findings where it found the rule
    weak, and its last note where a sign-off holds one, under the line saying
    what was reworded since it."""
    entry = stop['entry']
    lines = [STOP_HEAD % (stop['feature'], stop['rule']),
             'Rule', '  %s' % (entry.get('text') or ''), 'Proof']
    for proof in entry.get('proofs') or ():
        lines.append('  %s%s: %s' % (proof.get('id'), _proof_tags(proof),
                                     proof.get('text')))
        lines.extend(tied_lines(entry, proof.get('id'),
                                bool(proof.get('manual'))))
    lines.append('Results')
    lines.extend(result_lines(entry))
    if _weak(entry):
        lines.append(AUDIT_WEAK)
        lines.extend('  %s' % finding for finding in
                     (entry.get('audit') or {}).get('findings') or ())
    if stop.get('last_notes'):
        lines.append(LAST_NOTE)
        changed = NOTE_CHANGED.get(tuple(stop.get('changed') or ()))
        if changed:
            lines.append(changed)
        lines.extend('  %s' % note for note in stop['last_notes'])
    return lines


# ---------------------------------------------------------------------------
# The walk
# ---------------------------------------------------------------------------

def terminal_ask(_kind, _key, prompt):
    """Read one line from the person at the terminal; the end of input stops."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        return None


def _say(lines, out):
    for line in lines:
        print(line, file=out)


def first_words(path, label):
    """`<name> (<path>)` for a project below that must sign first, or the
    path alone where its name is its path."""
    return path if not label or label == path else '%s (%s)' % (label, path)


def _child_out(out, label):
    """Where a project below prints in the walk of the project above: each
    command it names carries ` --project <label>`."""
    return projects_module.ProjectOutput(out, label)


def _first(project_root):
    """`[(folder, path, name)]` for each project below that must sign before
    this one, deepest first."""
    return [(child, package_module._top_path(child),
             projects_module.project_label(child))
            for child in package_module.must_sign_first(project_root)]


def show(project_root, name=None, out=None, below=None):
    """`sign.py --show`: the refusal, or what the walk shows, then the next step.
    Asks nothing, writes nothing and needs no key.

    Where projects below must sign first, each is shown under
    `Sign <name> (<path>) first? yes / no`, deepest first, then this
    project's walk, with no refusal for them."""
    out = sys.stdout if out is None else out
    first = _first(project_root)
    worst, walks = EXIT_OK, False
    for folder, path, label in first:
        print(SIGN_FIRST % first_words(path, label), file=out)
        code, shown = _show_one(folder, None, _child_out(out, label),
                                children=False, below=(path, label))
        if not shown:
            print('', file=out)
        worst, walks = max(worst, code), walks or shown
    code, shown = _show_one(project_root, name, out, children=not first,
                            below=below)
    worst, walks = max(worst, code), walks or shown
    if worst == EXIT_OK and walks:
        print(SHOW_NEXT, file=out)
    return worst


def _show_one(project_root, name, out, children=True, below=None):
    """One project's part of `--show`, with no closing line. `(exit, walk)`,
    `walk` true where it showed a walk to answer."""
    lines, code, info = refusal(project_root, name, children, below)
    if lines:
        _say(lines, out)
        return code, False
    if info['tag_only']:
        print(TAG_NOT_WRITTEN % (info['tag'], info['email'], info['version'],
                                 info['tag_at'][:7]), file=out)
        return EXIT_OK, False
    shown = plan(info['package'], last_notes(project_root), info['kept'])
    _say(overview_lines(info, shown), out)
    if _listed(shown):
        print(AUDIT_SHOWN % _findings_words(shown), file=out)
        _say(audit_list_lines(shown['weak'], shown['judged'],
                              shown['graded']), out)
    for stop in shown['stops']:
        print('', file=out)
        _say(render_stop(stop), out)
    print('', file=out)
    return EXIT_OK, True


def _findings_words(shown):
    """`1 weak`, `1 proof settled with its test unchanged`, `1 proof graded
    by an AI`, or those there are joined by `, `; a count of zero left
    out."""
    words = []
    if shown['weak']:
        words.append('%d weak' % len(shown['weak']))
    if shown['judged']:
        words.append(_count(JUDGED_ONE, JUDGED_MANY, len(shown['judged'])))
    if shown['graded']:
        words.append(_count(GRADED_ONE, GRADED_MANY, len(shown['graded'])))
    return ', '.join(words)


def walk(project_root, name=None, ask=None, out=None, below=None):
    """The sign-off walk. Returns the exit code.

    `ask(kind, key, prompt)` returns the line given, or None where input
    ended: `kind` is `audit`, `audit_again`, `hand`, `hand_note` or `sign`,
    and `key` is `<feature> <RULE-N>` at a hand check. The default reads the terminal.
    Nothing is written until the person says yes to the last question.
    """
    out = sys.stdout if out is None else out
    ask = terminal_ask if ask is None else ask
    for folder, path, label in _first(project_root):
        given = ask('project', label,
                    SIGN_FIRST_ASK % first_words(path, label))
        if str(given or '').strip().lower() not in ('y', 'yes'):
            print(package_module.CHILD_NOT_SIGNED % (path, label), file=out)
            return EXIT_NOTHING
        code = walk(folder, None, ask, _child_out(out, label),
                    below=(path, label))
        if package_module.signed_here(folder) is None:
            return code
    lines, code, info = refusal(project_root, name, below=below)
    if lines:
        _say(lines, out)
        return code
    if not signing_configured(project_root):
        _say(no_key_lines(), out)
        return EXIT_NOTHING
    if info['tag_only']:
        return _tag_alone(project_root, info, out)
    return _walk(project_root, info, ask, out)


def _walk(project_root, info, ask, out, answers_path=None):
    """The walk once nothing refuses. `answers_path` is the answers file an
    agent's walk reads: the last question then asks for the signer's
    address, and `ask` answers yes only where the file holds it."""
    shown = plan(info['package'], last_notes(project_root), info['kept'])
    _say(overview_lines(info, shown), out)
    list_opened = False
    if _listed(shown):
        given = _choose(ask, 'audit', AUDIT_ASK % _findings_words(shown),
                        ('list', 'go on'))
        if given == 'list':
            list_opened = True
            _say(audit_list_lines(shown['weak'], shown['judged'],
                                  shown['graded']), out)
            _choose(ask, 'audit_again', AUDIT_AGAIN, ('go on',))
    notes, walked = [], []
    try:
        for stop in shown['stops']:
            print('', file=out)
            _say(render_stop(stop), out)
            noted = _at_stop(ask, stop)
            if noted['result'] != signatures_module.PASS:
                print(NOT_PASSED[noted['result']] % (stop['feature'],
                                                     stop['rule']), file=out)
                return EXIT_NOTHING
            notes.append(noted)
            walked.append({'feature': stop['feature'], 'rule': stop['rule']})
    except Stopped as stopped:
        print(STOPPED % (stopped.stop['feature'], stopped.stop['rule']),
              file=out)
        return EXIT_OK
    print('', file=out)
    question = SIGN_ASK if answers_path is None else SIGN_ASK_TYPED
    given = ask('sign', None, question % (info['version'], info['email']))
    if str(given or '').strip().lower() not in ('y', 'yes'):
        print(NOT_SIGNED if answers_path is None
              else NOT_SIGNED_ANSWERS % (answers_path, info['email']),
              file=out)
        return EXIT_OK
    record = {'overview': shown['overview'],
              'runs': list(info['package'].get('runs') or ()),
              'models': shown['models'],
              'hand_checks': walked,
              'audit_list_opened': list_opened}
    if shown['ai_proofs']:
        record['ai_proofs'] = list(shown['ai_proofs'])
    return _sign(project_root, info, record, notes, out)


def _choose(ask, kind, prompt, answers):
    """One of `answers`, an empty line or the end of input reading as the last."""
    while True:
        given = ask(kind, None, prompt)
        if given is None:
            return answers[-1]
        given = given.strip().lower()
        if not given:
            return answers[-1]
        if given in answers:
            return given


def _at_stop(ask, stop):
    """Ask at one hand check: its result, and after a pass what the person
    saw. `{feature, rule, result, note}`, with no `note` where it is no pass.
    A line that is none of the three results is asked again, an empty one
    too. Raises `Stopped` on `stop` or the end of input."""
    about = (stop['feature'], stop['rule'])

    def line(kind, prompt):
        given = ask(kind, '%s %s' % about, prompt % about)
        if given is None or given.strip().lower() == 'stop':
            raise Stopped(stop)
        return given.strip()

    result = None
    while result not in signatures_module.HAND_RESULTS:
        result = ' '.join(line('hand', HAND_ASK).lower().split())
    noted = {'feature': stop['feature'], 'rule': stop['rule'],
             'result': result}
    if result == signatures_module.PASS:
        noted['note'] = line('hand_note', HAND_NOTE_ASK) or NO_NOTE
    return noted


# ---------------------------------------------------------------------------
# The sign-off, its commit and the tag
# ---------------------------------------------------------------------------

def signoff_body(project_root, info, record, notes):
    """The sign-off file's fields, in the order the format gives them."""
    return {
        'schema': SCHEMA,
        'version': info['version'],
        'package': signatures_module.package_rel(info['version']),
        'package_hash': info['package'].get('fingerprint'),
        'commit': info['package'].get('commit'),
        'signer': info['email'],
        'signer_name': _git_out(project_root, 'config', '--get',
                                'user.name') or None,
        'key_fingerprint': signatures_module.key_fingerprint(project_root),
        'timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'shown': record,
        'notes': notes,
    }


def _read_bytes(path):
    try:
        with open(path, 'rb') as handle:
            return handle.read()
    except (IOError, OSError):
        return None


def _files_under(project_root, rel):
    """`{path: bytes}` for every file under the folder `rel`, each path `/`
    separated from the project root; `{}` where there is no such folder."""
    found = {}
    top = os.path.join(project_root, *rel.split('/'))
    for dirpath, _dirnames, names in os.walk(top):
        for name in names:
            path = os.path.join(dirpath, name)
            found['%s/%s' % (rel, os.path.relpath(path, top).replace(
                os.sep, '/'))] = _read_bytes(path)
    return found


def _take_back(project_root, kept):
    """Leave each file as it was before a commit not made."""
    rels = list(kept)
    subprocess.run(['git', 'reset', '-q', '--'] + rels, capture_output=True,
                   cwd=project_root, timeout=30)
    for rel, earlier in kept.items():
        path = os.path.join(project_root, *rel.split('/'))
        if earlier is None:
            try:
                os.remove(path)
                # A folder this left empty goes with it.
                os.removedirs(os.path.dirname(path))
            except OSError:
                pass
        else:
            with open(path, 'wb') as handle:
                handle.write(earlier)


def _commit(project_root, rels, message):
    """Stage `rels` and commit them alone, signed. `(sha, None)` or `(None, why)`.

    Each is staged whatever the project's `.gitignore` holds: a file an AI
    wrote is kept under the name it gave it."""
    add = _git(project_root, 'add', '-f', '--', *rels)
    if add.returncode != 0:
        return None, _first_line(add)
    made = _git(project_root, 'commit', '-q', '-S', '-m', message, '--', *rels)
    if made.returncode != 0:
        return None, _first_line(made)
    return _git_out(project_root, 'rev-parse', 'HEAD') or None, None


def subject(project_root, version, email):
    """`sign(<version>): <email>`, opening on `<name>: ` in a child."""
    name = facts_module.signing_name(project_root)
    said = 'sign(%s): %s' % (version, email)
    return '%s: %s' % (name, said) if name else said


def _sign(project_root, info, record, notes, out):
    version, email = info['version'], info['email']
    if info['written']:
        # The package this sign-off writes says what each hand check gave.
        info = dict(info, package=package_module.with_results(
            info['package'], notes))
    package = info['package']
    rels = []
    kept = {}
    try:
        if info['written']:
            rel = signatures_module.package_rel(version)
            kept[rel] = _read_bytes(os.path.join(project_root, *rel.split('/')))
            package_module.write(project_root, package)
            rels.append(rel)
            # The outputs the package lists that this machine keeps, each
            # report and each folder of what an AI produced, go into the
            # same commit, beside the package.
            before = _files_under(project_root,
                                  outputs_module.outputs_dir(version))
            for kept_rel in outputs_module.copy_kept(
                    project_root, version, package.get('outputs')):
                kept[kept_rel] = before.get(kept_rel)
                rels.append(kept_rel)
    except (package_module.PackageError, IOError, OSError) as error:
        _take_back(project_root, kept)
        print(NOT_WRITTEN % str(error).rstrip('.'), file=out)
        return EXIT_NOTHING
    rel = signoff_rel(project_root, version, email)
    path = os.path.join(project_root, *rel.split('/'))
    try:
        kept[rel] = _read_bytes(path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as handle:
            json.dump(signoff_body(project_root, info, record, notes), handle,
                      indent=2, ensure_ascii=False)
            handle.write('\n')
    except (IOError, OSError) as error:
        _take_back(project_root, kept)
        print(NOT_WRITTEN % str(error).rstrip('.'), file=out)
        return EXIT_NOTHING
    rels.append(rel)
    sha, why = _commit(project_root, rels, subject(project_root, version, email))
    if not sha:
        _take_back(project_root, kept)
        print(NOT_MADE % why, file=out)
        return EXIT_NOTHING
    named = signatures_module.key_fingerprint(project_root) or ''
    key = signatures_module.signed_with(project_root, sha)
    if key != named:
        # Another key signed than the one the sign-off file records: the
        # branch goes back to where it stood and the files with it.
        _git(project_root, 'reset', '-q', '--soft', info['head'])
        _take_back(project_root, kept)
        print(WRONG_KEY % (KEY_ENDING % key[-4:] if key else NO_SSH_KEY,
                           named[-4:]), file=out)
        return EXIT_NOTHING
    print(SIGNED_AS % (version, email, key[-4:]), file=out)
    tag = info['tag']
    code = EXIT_OK
    if info['first']:
        code = _tag(project_root, info, info['tag_at'] or sha, out)
    else:
        branch = _branch(project_root)
        at = _git_out(project_root, 'rev-parse', '%s^{commit}' % tag)
        print(TAG_STAYS % (tag, at[:7], ' ' + branch if branch else ''),
              file=out)
    report_data.refresh(project_root)
    return code


def _tag(project_root, info, at, out):
    """Write `signed/<version>` on the commit `at` and say so. The exit code."""
    tag = info['tag']
    ok, said = write_tag(project_root, tag,
                         tag_message(info['version'], info['package']), at)
    if not ok:
        print(NO_TAG_GIT % (tag, said), file=out)
        return EXIT_NOTHING
    print(TAGGED % (tag, at[:7]), file=out)
    print(SIGNED_PUSH % ' '.join(part for part in (_branch(project_root), tag)
                                 if part), file=out)
    return EXIT_OK


def _tag_alone(project_root, info, out):
    """The signer already signed and git could not write the tag then: write
    it on the signed commit, and sign nothing twice."""
    code = _tag(project_root, info, info['tag_at'], out)
    report_data.refresh(project_root)
    return code


# ---------------------------------------------------------------------------
# The agent's walk
# ---------------------------------------------------------------------------

def read_answers(path):
    """`(answers, None)` from the JSON file, or `(None, why it cannot be read)`."""
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            data = json.load(handle)
    except (IOError, OSError) as error:
        return None, error.strerror or str(error)
    except (UnicodeDecodeError, ValueError) as error:
        return None, str(error)
    if not isinstance(data, dict):
        return None, 'it holds no JSON object'
    return data, None


def _stop_answer(answers, key):
    given = answers.get('stops')
    one = given.get(key) if isinstance(given, dict) else None
    return one if isinstance(one, dict) else {}


def _stop_word(answers, key):
    """What one stop's `answer` says: a result, `stop`, or None where it is
    neither, a note with no result among them."""
    said = ' '.join(str(_stop_answer(answers, key).get('answer') or '')
                    .lower().split())
    return said if said in signatures_module.HAND_RESULTS + ('stop',) else None


def missing_answer(answers, stops):
    """The first stop, as `<feature> <RULE-N>`, the answers give no result."""
    for stop in stops:
        key = '%s %s' % (stop['feature'], stop['rule'])
        if _stop_word(answers, key) is None:
            return key
    return None


def answers_ask(answers, out, email):
    """An `ask` that reads the answers file and prints each answer after its question.

    The last question is answered yes only where `sign` is a string equal to
    `email`, the signer's address, case and outer spaces set aside. What is
    printed after that question is what the file holds, as JSON writes it
    where it is no string."""
    signer = str(email or '').strip().lower()
    typed = answers.get('sign')
    signs = (isinstance(typed, str) and bool(signer)
             and typed.strip().lower() == signer)
    audit = str(answers.get('audit') or 'go on').strip().lower()

    def ask(kind, key, prompt):
        if kind == 'audit':
            given = 'list' if audit == 'list' else 'go on'
        elif kind == 'audit_again':
            given = 'go on'
        elif kind == 'hand':
            given = _stop_word(answers, key)
        elif kind == 'hand_note':
            given = str(_stop_answer(answers, key).get('note') or '')
        else:
            given = 'y' if signs else 'n'
            held = ('' if typed is None else typed if isinstance(typed, str)
                    else json.dumps(typed))
            print('%s%s' % (prompt, held), file=out)
            return given
        print('%s%s' % (prompt, given), file=out)
        return given
    return ask


def _child_answers(answers, label):
    """The answers a file gives for the project below named `label`, under
    `projects`, its `sign` the file's own where it names none. Its `version`,
    where it gives one, is the version that project signs."""
    given = answers.get('projects')
    one = given.get(label) if isinstance(given, dict) else None
    one = dict(one) if isinstance(one, dict) else {}
    one.setdefault('sign', answers.get('sign'))
    return one


def walk_with_answers(project_root, path, name=None, out=None, below=None):
    """`sign.py --answers FILE`: the walk, answered from the file.

    Each project below that must sign first is walked before this one,
    deepest first, with the answers under `projects` by its name; its
    `answer` must be `yes`, and its `version`, where given, the version it
    signs. Every walk's answers are read before any is signed."""
    out = sys.stdout if out is None else out
    first = _first(project_root)
    walks = []
    given, _why = read_answers(path)
    answers = None

    def version(label):
        if label is None:
            return name
        held = _child_answers(given or {}, label).get('version')
        return str(held).strip() or None if held is not None else None

    for folder, at, label in first + [(project_root, None, None)]:
        said = out if label is None else _child_out(out, label)
        lines, code, info = refusal(
            folder, version(label), children=not first,
            below=below if label is None else (at, label))
        if lines:
            _say(lines, said)
            return code
        if not signing_configured(folder):
            _say(no_key_lines(), out)
            return EXIT_NOTHING
        if answers is None:
            answers, why = read_answers(path)
            if answers is None:
                print(ANSWERS_UNREAD % (path, why), file=out)
                return EXIT_NOTHING
        own = answers if label is None else _child_answers(answers, label)
        if label is not None and str(own.get('answer') or '').strip().lower() \
                not in ('y', 'yes'):
            print('%s%s' % (SIGN_FIRST_ASK % first_words(at, label),
                            own.get('answer') or ''), file=out)
            print(package_module.CHILD_NOT_SIGNED % (at, label), file=out)
            return EXIT_NOTHING
        if not info['tag_only']:
            missing = missing_answer(own, plan(info['package'])['stops'])
            if missing:
                where = missing if label is None else '%s: %s' % (label,
                                                                  missing)
                print(ANSWERS_MISSING % (where, path, path), file=out)
                return EXIT_NOTHING
        walks.append((folder, at, label, own, info))
    for index, (folder, at, label, own, info) in enumerate(walks):
        if label is not None:
            print('%s%s' % (SIGN_FIRST_ASK % first_words(at, label),
                            own.get('answer')), file=out)
        said = out if label is None else _child_out(out, label)
        if index:
            # A sign-off before this one moved HEAD: read it again.
            lines, code, info = refusal(
                folder, version(label),
                below=below if label is None else (at, label))
            if lines:
                _say(lines, said)
                return code
        if info['tag_only']:
            code = _tag_alone(folder, info, said)
        else:
            code = _walk(folder, info, answers_ask(own, said, info['email']),
                         said, answers_path=path)
        if label is not None and package_module.signed_here(folder) is None:
            return code
        if label is not None:
            print('', file=out)
    return code


def package_files(folder):
    """Every package file the project at `folder` and each project below it
    hold, as absolute paths, by project then file name."""
    found = []
    for project in [folder] + projects_module.descendants(folder):
        here = os.path.join(project, *signatures_module.PACKAGE_DIR.split('/'))
        try:
            names = sorted(os.listdir(here))
        except OSError:
            continue
        found.extend(os.path.join(here, name) for name in names
                     if name.endswith('.json')
                     and os.path.isfile(os.path.join(here, name)))
    return found


def check_tree(folder, out=None):
    """`sign.py --check FOLDER`: each package of the tree, one line each
    opening on its path from `folder`, what the check of each file says
    under it, indented."""
    out = sys.stdout if out is None else out
    files = package_files(folder)
    if not files:
        print(NO_PACKAGE_HERE % folder, file=out)
        return EXIT_NOTHING
    code = EXIT_OK
    for path in files:
        said = _Lines()
        code = max(code, check(path, said))
        rel = os.path.relpath(path, folder).replace(os.sep, '/')
        lines = said.lines()
        print(CHECKED_AT % (rel, lines[0] if lines else ''), file=out)
        for line in lines[1:]:
            print('  %s' % line, file=out)
    return code


class _Lines(object):
    """Somewhere `check` prints, read back as lines."""

    def __init__(self):
        self.parts = []

    def write(self, text):
        self.parts.append(text)

    def flush(self):
        pass

    def lines(self):
        return ''.join(self.parts).splitlines()


def check(path, out=None):
    """`sign.py --check FILE`: whether the package matches its fingerprint."""
    out = sys.stdout if out is None else out
    why = package_module.check_file(path)
    if why:
        print(NO_MATCH % why, file=out)
        return EXIT_NOTHING
    print(MATCHES, file=out)
    checked = package_module.check_outputs(path)
    recorded = {}
    if any(differing for _kind, _listed, _kept, differing in checked):
        with open(path, 'rb') as handle:
            recorded = {item.get('file'): item.get('sha256') for item in
                        json.loads(handle.read().decode('utf-8'))['outputs']}
    code = EXIT_OK
    for kind, listed, kept, differing in checked:
        match, differs = CHECKED[kind]
        print(match % (kept, listed), file=out)
        for rel, gives in differing:
            print(differs % (rel, gives, recorded.get(rel)), file=out)
            code = EXIT_NOTHING
    return code


# ---------------------------------------------------------------------------
# The command line
# ---------------------------------------------------------------------------

class _Args(object):
    """One parsed invocation, or the reason it could not be parsed."""

    __slots__ = ('show', 'answers', 'check', 'version', 'project_root',
                 'project', 'error', 'help')

    def __init__(self):
        self.show = False
        self.answers = None
        self.check = None
        self.version = None
        self.project_root = '.'
        self.project = None
        self.error = None
        self.help = False


_NEEDS = {'--answers': ('answers', '--answers needs the file that holds them.'),
          '--check': ('check', '--check needs the package file to check.'),
          '--version': ('version', '--version needs the version to sign.'),
          '--project-root': ('project_root', '--project-root needs a directory.'),
          '--project': ('project', '--project needs the name or the folder of a project.')}


def _parse(argv):
    """The parsed command line, with `error` or `help` set when it is neither."""
    args = _Args()
    rest = list(argv)
    while rest:
        item = rest.pop(0)
        if item in ('-h', '--help'):
            args.help = True
            return args
        if item == '--show':
            args.show = True
        elif item in _NEEDS:
            field, why = _NEEDS[item]
            if not rest or not rest[0].strip() or rest[0].startswith('--'):
                args.error = why
                return args
            setattr(args, field, rest.pop(0))
        elif item.startswith('-'):
            args.error = 'unknown option %s' % item
            return args
        else:
            args.error = 'unexpected argument %s' % item
            return args
    if sum([args.show, args.answers is not None, args.check is not None]) > 1:
        args.error = '--show, --answers and --check are three steps; name one.'
    elif args.check is not None and args.version is not None:
        args.error = '--check reads a file and takes no version.'
    return args


def project_named(project_root, given):
    """The folder of the project `--project` names below `project_root`: a
    folder holding `.purlin/config.json`, from `project_root` or from the
    git top folder, else the one project below whose name is `given`."""
    top = projects_module.toplevel(project_root) or project_root
    for base in (project_root, top):
        folder = os.path.join(base, *given.replace('\\', '/').split('/'))
        if os.path.isfile(os.path.join(folder, *projects_module.CONFIG.split('/'))):
            return os.path.abspath(folder)
    named = [child for child in projects_module.descendants(project_root)
             if projects_module.project_label(child) == given]
    return named[0] if len(named) == 1 else None


def main(argv=None):
    console_module.force_utf8_stdio()
    args = _parse(sys.argv[1:] if argv is None else argv)
    if args.help:
        print(__doc__.strip())
        return EXIT_OK
    if args.error:
        print(USAGE, file=sys.stderr)
        print('sign.py: %s' % args.error, file=sys.stderr)
        return EXIT_BAD_INVOCATION
    if args.check is not None:
        if os.path.isdir(args.check):
            return check_tree(args.check)
        return check(args.check)
    project_root = args.project_root
    if not os.path.isdir(project_root or '.'):
        print(NOT_A_DIRECTORY % project_root, file=sys.stderr)
        return EXIT_BAD_INVOCATION
    below = None
    if args.project is not None:
        found = project_named(project_root, args.project)
        if found is None:
            print(projects_module.NO_SUCH_PROJECT % args.project,
                  file=sys.stderr)
            return EXIT_BAD_INVOCATION
        if os.path.realpath(found) != os.path.realpath(project_root):
            below = (package_module._top_path(found),
                     projects_module.project_label(found))
        project_root = found
    # A project below, run from the session above it, names each command as
    # that session runs it, with ` --project <name>`.
    with projects_module.commands_for(below and below[1]):
        return _run(project_root, args, below)


def _run(project_root, args, below):
    # A settings file that cannot be read stops the command before anything
    # else is read or written.
    problem = config_engine.config_problem(project_root)
    if problem:
        print(problem)
        return EXIT_NOTHING
    # A plugin older than this project, or than one below it whose
    # sign-off the package reads, signs nothing.
    for folder in [project_root] + projects_module.descendants(project_root):
        older = status_module.older_plugin(folder, True)
        if older:
            print(older)
            return EXIT_NOTHING
    if args.show:
        return show(project_root, args.version, below=below)
    if args.answers is not None:
        return walk_with_answers(project_root, args.answers, args.version,
                                 below=below)
    return walk(project_root, args.version, below=below)


if __name__ == '__main__':
    sys.exit(main())
