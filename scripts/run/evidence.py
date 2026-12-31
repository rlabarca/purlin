"""Write the evidence a run leaves behind, and commit it.

    .purlin/evidence/<source>/<feature>.json   one file per feature per source

`references/formats/evidence_format.md` is the shape of the file and the one
home of the merge rules this module follows:

- A test run reads the file from disk and replaces `platforms[<this os>]`
  whole. Every other section and `audit` stay as they are.
- A run over every feature reuses each section taken over the
  spec, code and tests as they are now: `carry_section` marks each result
  `carried` and names the run's own `commit` where the code moved on.
- An audit run makes the same test-run write, then replaces
  `audit.rules[<rule>]` for each rule it read.
- Every write drops the `rules` and `audit.rules` entries of rules the spec
  no longer carries.
- Every run deletes the files under `local/` and `ci/` whose feature has no
  spec, and says which, on its own line and in the commit it makes.

A run that saw the same thing over the same fingerprint on the same machine,
with the same `dirty`, leaves the file as it was where every commit since the one its section names
changes only Purlin's records under `.purlin/evidence/` and
`.purlin/runtime/`, so running the tests twice has nothing new to commit.

**Written, and committed when asked.** `purlin:test` and `purlin:audit`
write the files and do not commit them. `--commit` makes two commits under
the person's own identity, and nothing here pushes: first the specs, the
marked tests and the settings the results describe, as
`purlin: specs, tests and settings for <feature>, ...`, then the `local/`
files as `purlin: evidence at <sha7>`, naming the first. A project's own run
on another system, `--ci`, writes that system's section of the `ci/` files
the same way and, with `--commit`, makes one commit of those files alone,
under the git identity set in that checkout.
"""

import functools
import json
import os
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone

_RUN_DIR = os.path.dirname(os.path.abspath(__file__))
_MCP_DIR = os.path.join(os.path.dirname(_RUN_DIR), 'mcp')
if _MCP_DIR not in sys.path:
    sys.path.insert(0, _MCP_DIR)

from purlin import evidence as reader                           # noqa: E402
from purlin import locks as locks_module                         # noqa: E402
from purlin import projects as projects_module                  # noqa: E402
from purlin import report_data as report_data_module             # noqa: E402
from purlin import specs as spec_reader                          # noqa: E402
from purlin import states as states_module                      # noqa: E402

SCHEMA = reader.SCHEMA
EVIDENCE_DIR = reader.EVIDENCE_DIR
_EXPORT_DIR = os.path.join(os.path.dirname(_RUN_DIR), 'export')

COMMIT_SUBJECT = 'purlin: evidence at %s'
WORK_SUBJECT = 'purlin: specs, tests and settings for %s'
# Over `WORK_SUBJECT_NAMES` features the subject counts them and the body
# lists them, one per line.
WORK_SUBJECT_COUNT = 'purlin: specs, tests and settings for %d features'
WORK_SUBJECT_NAMES = 5
WORK_COMMITTED = 'Committed %s, the work these results describe:'
WRITTEN_ONE = 'Evidence written to %s.'
WRITTEN_MANY = 'Evidence written to %s/%s/ for %d features.'
COMMITTED = 'Evidence committed.'
UNCHANGED = 'Evidence unchanged.'
# What a run removed: the features no spec of this project defines.
REMOVED_ONE = 'Removed the evidence of 1 feature this project has no spec for: '
REMOVED_MANY = ('Removed the evidence of %d features this project has no spec '
                'for: ')
NO_REPOSITORY = ('Evidence written; there is no git repository to commit it '
                 'to.')


def now_iso():
    """The current time, ISO 8601 UTC with `Z`."""
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def runner_slug(email):
    """The `runner` a section carries: the email's local part, `-` safe."""
    local = str(email or '').split('@')[0].lower()
    slug = re.sub(r'[^a-z0-9]+', '-', local).strip('-')
    return slug or 'unknown'


def local_machine():
    """The `machine` a section carries: the host's name, or `unknown`."""
    return platform.node() or 'unknown'


def git_email(project_root):
    """The `email` a section carries: `git config user.email`, or `unknown`."""
    return (_git(project_root, ['config', 'user.email']) or '').strip() or 'unknown'


def full_path(project_root, rel):
    return os.path.join(project_root, *rel.split('/'))


# ---------------------------------------------------------------------------
# One section
# ---------------------------------------------------------------------------

def rule_word(proof_ids, proofs, observed, host_os):
    """The word one rule reads in a section, from this run alone.

    `observed` holds each proof's worst test: `fail`, then `not run`, then
    `pass`, so a rule reads `passed` only when every test tied to every
    proof that could run here ran and passed. In order: `failed` where a
    test of a proof that could run here failed; `no test` where a proof that
    is not `@manual`, tagged or not, has no test tied to it; `not run` where
    a tied test did not run or a proof another operating system owns waits
    on it; else `passed`. A `@manual` proof declares that no test is written
    for it, so a rule whose proofs are all manual has nothing for a run to
    observe and reads `checked at sign-off`, as its passed cell does until a
    sign-off notes it.
    """
    written = list(proof_ids or ())
    if not written:
        return 'no test'
    runnable = [pid for pid in written
                if not (proofs.get(pid) or {}).get('manual')]
    if not runnable:
        return states_module.CHECKED_AT_SIGNOFF
    foreign = [pid for pid in runnable
               if (proofs.get(pid) or {}).get('env')
               and (proofs.get(pid) or {}).get('env') != host_os]
    here = [pid for pid in runnable if pid not in foreign]
    # A test tied to a proof another system owns proves nothing here,
    # whatever it did, so only a proof that could run here can fail the rule.
    if any(observed.get(pid) == 'fail' for pid in here):
        return 'failed'
    # A proof with no test tied to it, here or on another system, waits on
    # a test to be written, and running again never clears it.
    if any(pid not in observed for pid in runnable):
        return 'no test'
    if here and all(observed.get(pid) == 'pass' for pid in here):
        return 'passed' if not foreign else 'not run'
    return 'not run'


_WORST = {'fail': 2, 'not run': 1, 'pass': 0}


def _observed(entries_by_id):
    """`{id: 'fail' | 'not run' | 'pass'}`, the worst test tied to each id.

    A tied test that neither passed nor failed reads `not run`.
    """
    observed = {}
    for marker_id, entries in entries_by_id.items():
        for entry in entries:
            status = entry.get('status')
            word = status if status in ('pass', 'fail') else 'not run'
            known = observed.get(marker_id)
            if known is None or _WORST[word] > _WORST[known]:
                observed[marker_id] = word
    return observed


def _nothing_to_check(seen):
    """The reasons, one per tied test, where every test tied to a proof
    skipped with a reason starting `nothing to check:`; else None."""
    reasons = [reader.nothing_reason(entry.get('reason'))
               if entry.get('status') not in ('pass', 'fail') else None
               for entry in seen]
    if seen and all(reason is not None for reason in reasons):
        return reasons
    return None


def build_section(info, entries_by_proof, host_os, commit, dirty, runner,
                  fingerprint, at=None, machine=None, only=None, reports=None):
    """One platform section for one feature this run covered.

    `entries_by_proof` is `{id: [entry, ...]}`, what the run tied to each
    marker of this feature, where `id` is a `PROOF-N`, or a `RULE-N` for a
    rule with no proof whose test is marked by the rule's own id. Each entry
    is `{status, test_file, test_name, line, reason}`, `reason` the text a
    skipped test's tool gave or None, and `carried` where the result is one
    an earlier run took and this run reused: the `commit`, `at`,
    `machine` and `email` of that run, written on the entry as it is given.
    An entry's `reported`, what the suite's report holds for the test, is
    written on each result the test gave on this system, as it is given.
    One `proofs` entry is written per
    (id, test) pair, and one with an empty `test` for a proof nothing
    observed. A tied test that neither passed nor failed is `missing`, a
    proof tagged for another operating system reads `not run` whatever its
    tied test did here, and so does a slow proof's test the run left out,
    its entry carrying `held`. An entry's `models`, the runs of an AI
    proof's test on each model its tag names, is written as it is given,
    with its `carried` where the entry holds one, whatever the entry reads.
    An entry's `kept`, an earlier result that no longer counts, is written
    beside the `not run` it reads.

    A proof whose every tied test skipped with a reason starting `nothing to
    check:` reads `nothing to check`, each entry carrying the `reason` after
    those words; its rule reads it as passed in an anchor's section and as
    not run in any other.

    `only`, under `--ci`, is the proofs tagged for this machine's system:
    the section then lists those proofs alone and the rules they prove, and
    each rule is read from those proofs alone.

    `machine` is where the tests ran, the host's name, and defaults to this
    host's. The section's `email` is added where it is written, by
    `write_section`. `reports`, for a section recorded from reports a build
    wrote (`intake`), is `[{path, sha256}]`, each report file read; a
    section a run wrote carries none.

    `fingerprint` is `fingerprint.fingerprint`'s answer; the `command` it
    carries, how the feature's tests are run, is written beside it, but for
    a section recorded from reports: no command of the `tests` setting took
    its results.
    """
    proofs = info.get('proofs') or {}
    by_rule = info.get('proofs_by_rule') or {}
    observed = _observed(entries_by_proof)
    for proof_id in proofs:
        if _nothing_to_check(entries_by_proof.get(proof_id) or []):
            observed[proof_id] = 'pass' if info.get('is_anchor') else 'not run'
    rules = {}
    listed = []
    for rule_id in info.get('rule_order') or ():
        proof_ids = by_rule.get(rule_id) or []
        if only is not None:
            proof_ids = [pid for pid in proof_ids if pid in only]
            if not proof_ids:
                continue
        if not proof_ids:
            # No proof: a test marked with the rule's own id answers for it.
            seen = entries_by_proof.get(rule_id) or []
            rules[rule_id] = _rule_marked_word(observed.get(rule_id), seen)
            for entry in seen:
                status = entry.get('status')
                listed.append(_with_reported({
                    'id': rule_id, 'rule': rule_id, 'env': None,
                    'manual': False, 'result': (
                        status if status in ('pass', 'fail')
                        else 'missing'),
                    'test': '%s::%s' % (entry.get('test_file', ''),
                                        entry.get('test_name', ''))}, entry))
            continue
        rules[rule_id] = rule_word(proof_ids, proofs, observed, host_os)
        for proof_id in proof_ids:
            proof = proofs.get(proof_id) or {}
            env = proof.get('env')
            seen = entries_by_proof.get(proof_id) or []
            base = {'id': proof_id, 'rule': rule_id, 'env': env,
                    'manual': bool(proof.get('manual'))}
            foreign = bool(env and env != host_os)
            unseen = 'not run' if foreign else 'missing'
            nothing = None if foreign else _nothing_to_check(seen)
            for index, entry in enumerate(seen):
                status = entry.get('status')
                test = '%s::%s' % (entry.get('test_file', ''),
                                   entry.get('test_name', ''))
                if nothing is not None:
                    listed.append(_with_reported(_with_carried(dict(
                        base, result=reader.NOTHING_TO_CHECK,
                        reason=nothing[index], test=test), entry), entry))
                    continue
                # A test carrying a Mac proof's marker and a Windows proof's
                # marker runs on the Mac and proves the Mac proof alone.
                took = status in ('pass', 'fail') and not foreign
                made = dict(base, result=(
                    status if took
                    else 'not run' if entry.get('held') else unseen),
                    test=test)
                models = None if foreign else entry.get('models')
                if took or isinstance(models, list):
                    made = _with_carried(made, entry)
                if isinstance(models, list):
                    # An AI proof: its runs on each model, as the run
                    # handed them.
                    made['models'] = json.loads(json.dumps(models))
                if entry.get('kept') and not foreign and not took:
                    made['kept'] = dict(entry['kept'])
                # A test another system's proof is tied to proves nothing
                # here, and one the run left out gave no result.
                listed.append(made if foreign or entry.get('held')
                              else _with_reported(made, entry))
            if not seen:
                listed.append(dict(base, result=unseen, test=''))
    section = {
        'commit': commit or '',
        'dirty': bool(dirty),
        'at': at or now_iso(),
        'runner': runner,
        'machine': machine or local_machine(),
        'fingerprint': dict(fingerprint),
        'rules': rules,
        'proofs': listed,
    }
    if reports is None and getattr(fingerprint, 'command', None):
        section['command'] = fingerprint.command
    if reports is not None:
        section['reports'] = [{'path': item['path'],
                               'sha256': item['sha256']}
                              for item in reports]
    return section


# What a carried result's `carried` names of the run that took it.
CARRIED_KEYS = ('commit', 'at', 'machine', 'email')


def _with_carried(listed, entry):
    """`listed` holding `carried` where the run handed the entry one."""
    carried = entry.get('carried')
    if isinstance(carried, dict):
        listed['carried'] = {key: carried.get(key) or ''
                             for key in CARRIED_KEYS}
    return listed


def _with_reported(listed, entry):
    """`listed` holding `reported` where the run handed the entry what the
    suite's report holds for its test, and `from_report` where a recording
    from reports took its result, now (`intake`) or in the section it is
    kept from."""
    reported = entry.get('reported')
    if isinstance(reported, dict) and reported.get('cases'):
        listed['reported'] = json.loads(json.dumps(reported))
        if isinstance(entry.get('from_report'), dict):
            given = entry['from_report']
            listed['from_report'] = dict(
                {'at': given.get('at') or ''},
                **{key: given[key] for key in ('commit', 'machine')
                   if key in given})
    return listed


def kept_result(listed, taken, why):
    """What an entry's `kept` holds of the result `listed` recorded, where
    this run has nothing newer to say of its test and that result no longer
    counts: the result, the `commit`, `at`, `machine` and `email` of the run
    that took it, and `why`, what moved since. None where it held no result.
    One kept before keeps its own, with what moved since added."""
    before = listed.get('kept')
    if isinstance(before, dict):
        return dict(before, why=[word for word in reader.KEPT_WHY if word in
                                 set(before.get('why') or ()) | set(why)])
    if listed.get('result') not in ('pass', 'fail', reader.NOTHING_TO_CHECK):
        return None
    earlier = listed.get('carried')
    return dict({key: (earlier if isinstance(earlier, dict)
                       else taken).get(key) or '' for key in CARRIED_KEYS},
                result=listed['result'],
                why=[word for word in reader.KEPT_WHY if word in why])


def carried_models(models, taken):
    """A copy of a proof entry's `models`, each marked `carried`: the one
    it already holds, else `taken`, the run that took its runs."""
    out = []
    for model in models or ():
        if isinstance(model, dict):
            model = dict(json.loads(json.dumps(model)), carried=(
                dict(model['carried'])
                if isinstance(model.get('carried'), dict) else dict(taken)))
        out.append(model)
    return out


def earlier_sets(model, taken):
    """What a set of runs that takes the place of `model`, one entry of a
    proof's `models`, keeps under `earlier`: the sets `model` itself keeps
    there, oldest first, then `model`'s own where it is a complete result
    (`evidence.complete`), as `{passed, of, at, commit}` with `bar` where
    it had one. `taken` is the run that wrote its section, which
    `model`'s own `carried` wins over. `[]` for None."""
    if not isinstance(model, dict):
        return []
    sets = json.loads(json.dumps(
        [one for one in model.get('earlier') or () if isinstance(one, dict)]))
    if reader.complete(model):
        where = (model['carried'] if isinstance(model.get('carried'), dict)
                 else taken or {})
        one = {'passed': sum(1 for run in model['runs']
                             if run.get('result') == 'pass'),
               'of': len(model['runs']), 'at': where.get('at') or '',
               'commit': where.get('commit') or ''}
        if reader.bar_of(model) is not None:
            one['bar'] = model['bar']
        sets.append(one)
    return sets


def history_alone(models, taken):
    """A proof entry's `models` where none of their runs can be kept: each
    that holds or makes an `earlier` (`earlier_sets`), with no run of its
    own. `[]` where none does."""
    out = []
    for model in models or ():
        sets = earlier_sets(model, taken)
        if sets:
            out.append(dict(
                {key: model[key] for key in ('model', 'of', 'graded', 'bar')
                 if key in model}, passed=0, runs=[], earlier=sets))
    return out


def taken_by(section):
    """What `carried` names of the run that took a section's results."""
    return {key: (section or {}).get(key) or '' for key in CARRIED_KEYS}


def carry_section(section, commit):
    """`section` as a run that did not take it records it again on `commit`.

    The `commit` is the run's. Each proof entry holds `carried`, the
    `commit`, `at`, `machine` and `email` of the run that took its result:
    the ones it already held, else the section's own. So does each model
    under an AI proof's `models`. Everything else is as
    it was, `at`, `machine` and `email` included, so the section still says
    who took it and when. Returns a new dict.
    """
    carried = json.loads(json.dumps(section))
    taken = taken_by(section)
    for entry in carried.get('proofs') or ():
        if not isinstance(entry, dict):
            continue
        if not isinstance(entry.get('carried'), dict):
            entry['carried'] = dict(taken)
        if isinstance(entry.get('models'), list):
            entry['models'] = carried_models(entry['models'], taken)
    carried['commit'] = commit or ''
    return carried


def own_results(section):
    """The entries of a section that the project holding it took over the
    whole of it: each but those a child's run added for its own part."""
    return [entry for entry in (section or {}).get('proofs') or ()
            if isinstance(entry, dict) and not entry.get('part')]


def part_section(info, before, over, key, os_name):
    """The section of an anchor after a child's run proved the part `key`.

    `before` is the section the owning project's own run left and `over` what
    the child's run saw over its part alone. Every result of `before` stays,
    `carried` from the run that took it. Of `over`, each result that is
    neither a pass nor nothing to check is added as an entry of its own,
    `part` naming the child, in place of what `key` held before; so a
    violation in the child fails the rule, and its repair needs no run of the
    owning project. Everything else of the section is `over`'s: its run, its
    commit and the fingerprint with that part as it is now.
    """
    kept = [entry for entry in carry_section(before, '')['proofs']
            if isinstance(entry, dict) and entry.get('part') != key]
    for entry in over.get('proofs') or ():
        if entry.get('manual') or not entry.get('test') \
                or entry.get('env') and entry['env'] != os_name \
                or reader.entry_result(entry) in ('pass',
                                                  reader.NOTHING_TO_CHECK):
            continue
        kept.append(dict(entry, part=key))
    order = {proof: at for at, proof in enumerate(
        proof for rule in info.get('rule_order') or ()
        for proof in ((info.get('proofs_by_rule') or {}).get(rule)
                      or [rule]))}
    kept.sort(key=lambda entry: order.get(entry.get('id'), len(order)))
    return dict(over, proofs=kept, rules=dict(
        over.get('rules') or {}, **_rules_of(info, kept, os_name)))


def _rules_of(info, entries, os_name):
    """`{rule: word}` read from the entries of a section."""
    seen = {}
    for entry in entries:
        word = reader.entry_result(entry)
        if word == reader.NOTHING_TO_CHECK:
            word = 'pass' if info.get('is_anchor') else 'not run'
        if entry.get('test'):
            seen.setdefault(entry.get('id'), []).append({'status': word})
    observed = _observed(seen)
    by_rule = info.get('proofs_by_rule') or {}
    return {rule: rule_word(by_rule[rule], info.get('proofs') or {},
                            observed, os_name) if by_rule.get(rule)
            else _rule_marked_word(observed.get(rule), seen.get(rule) or [])
            for rule in info.get('rule_order') or ()}


def carried_plan(project_root, plan, os_name):
    """`fingerprint.carry_plan`'s rows less each section holding a report's
    result whose environment it does not name in full (`report_gaps`), a
    report with no time of its own among them: it is not carried, and where
    it is this machine's own the feature runs."""
    out = []
    for row in plan:
        dropped = set()
        if row['carry']:
            files = reader.load(project_root, row['feature'])['files']
            dropped = {
                (source, system) for source, system in row['carry']
                if reader.report_gaps((
                    (files.get(source) or {}).get('platforms')
                    or {}).get(system))}
        out.append(dict(
            row, run=row['run'] or ('local', os_name) in dropped,
            carry=[item for item in row['carry'] if item not in dropped])
            if dropped else row)
    return out


def can_carry(section, now):
    """True for a section a run may reuse: taken over the
    fingerprint `now`, by the command it carries, with nothing
    uncommitted."""
    from purlin import fingerprint as fingerprint_module
    return (isinstance(section, dict)
            and fingerprint_module.same(section.get('fingerprint'), now)
            and fingerprint_module.same_command(
                section, getattr(now, 'command', None))
            and section.get('dirty') is not True)


def _one_at_a_time(write):
    """`write(project_root, ...)`, which reads an evidence file, changes it
    and writes it back, held to one run of the project at a time."""
    @functools.wraps(write)
    def holding(project_root, *args, **kwargs):
        with locks_module.held(project_root, 'evidence.lock'):
            return write(project_root, *args, **kwargs)
    return holding


@_one_at_a_time
def write_carried(project_root, source, feature, info, os_name, commit):
    """Record one section again on `commit`. The file's path, or None.

    A section that already counts on `commit`, naming it or a commit from
    which every commit up to it changes only Purlin's own records, keeps
    the commit it names. None where the file holds no such section, and
    where nothing of it changes: each result was marked `carried` already.
    """
    data = read_file(project_root, source, feature)
    platforms = (data or {}).get('platforms')
    section = platforms.get(os_name) if isinstance(platforms, dict) else None
    if not isinstance(section, dict):
        return None
    if _same_code(section.get('commit') or '', commit or '',
                  same_code_in(project_root)):
        commit = section.get('commit')
    platforms[os_name] = carry_section(section, commit)
    if platforms[os_name] == section:
        return None
    return write_file(project_root, source, feature, drop_removed_rules(
        data, info.get('rule_order') or ()))


def _reported_seen(entry):
    """`{reported: [...]}` for what `_same_observation` compares of an
    entry's `reported`: each case without its `duration`; `{}` where the
    entry holds none."""
    reported = entry.get('reported')
    if not isinstance(reported, dict):
        return {}
    return {'reported': [
        {key: value for key, value in case.items() if key != 'duration'}
        if isinstance(case, dict) else case
        for case in reported.get('cases') or ()]}


# What says when a model ran, what it took or what it replaced, not what the
# run saw.
_HOW_LONG = ('earlier', 'tokens', 'seconds')


def _entry_seen(entry):
    """What `_same_observation` compares of one proof entry: all of it but
    `carried`, and of `reported` the cases without their durations. Each
    model under `models` is compared the same way, without its `carried`
    and its `earlier`, and so is each of its runs, without the `tokens` and
    the `seconds` it took, its grade's included."""
    if not isinstance(entry, dict):
        return entry
    seen = dict({key: value for key, value in entry.items()
                 if key not in ('carried', 'reported') + _HOW_LONG},
                **_reported_seen(entry))
    if isinstance(seen.get('grade'), dict):
        seen['grade'] = {key: value for key, value in seen['grade'].items()
                         if key not in _HOW_LONG}
    for key in ('models', 'runs'):
        if isinstance(seen.get(key), list):
            seen[key] = [_entry_seen(item) for item in seen[key]]
    return seen


def _carried_keys(section):
    """What a section holds as carried: `(id, test)` for each such proof
    entry, and `(id, test, model)` for each such model of one."""
    found = set()
    for entry in (section or {}).get('proofs') or ():
        if not isinstance(entry, dict):
            continue
        key = (entry.get('id'), entry.get('test'))
        if 'carried' in entry:
            found.add(key)
        for model in entry.get('models') or ():
            if isinstance(model, dict) and 'carried' in model:
                found.add(key + (model.get('model'),))
    return found


def _rule_marked_word(status, seen):
    """The word a rule with no proof reads from the tests marked with its id."""
    if status == 'fail':
        return 'failed'
    if status == 'pass' and all(entry.get('status') == 'pass'
                                for entry in seen):
        return 'passed'
    if seen:
        return 'not run'
    return 'no test'


def _same_observation(one, other):
    """True when the section on disk, `one`, saw what the new one, `other`,
    saw over the same fingerprint.

    `commit` and `at` say when a run happened, not what it saw, and `email`
    is kept and never compared. A run on another `machine`, or over a tree
    whose `dirty` differs, replaces the section. A proof entry's `carried`
    is left out, since a result this run reused is the result the
    other run took; but a result the new run took itself replaces one the
    section on disk holds as carried. Of an entry's `reported`, how long
    each case took and which report file it was read from are left out as
    well: they say when the run happened. The cases, their outcomes and
    their texts are compared. An AI proof's `models` are compared the same
    way: each model without its `carried` and `earlier`, each run without
    the durations and the report file of its `reported`, its `tokens` and
    its `seconds`, and everything else of it, its `result`, `output`,
    `made`, `why`, `answered_by` and `grade` included. A model the new
    run took itself replaces one the section on disk holds as carried.
    """
    def seen(section):
        found = {key: value for key, value in (section or {}).items()
                 if key not in ('commit', 'at', 'email')}
        found['dirty'] = bool(found.get('dirty'))
        if isinstance(found.get('proofs'), list):
            found['proofs'] = [_entry_seen(entry)
                               for entry in found['proofs']]
        return found

    if _carried_keys(one) - _carried_keys(other):
        return False
    return json.loads(json.dumps(seen(one))) == json.loads(json.dumps(
        seen(other)))


# ---------------------------------------------------------------------------
# Reading and merging one file
# ---------------------------------------------------------------------------

def read_file(project_root, source, feature):
    """The file on disk for one source, when it is one this writer may merge into.

    A file that is not JSON, is not an object, carries another schema or
    names another source is not merged into: the reader ignores it, so the
    writer starts that file afresh rather than carrying what nobody reads.
    """
    path = full_path(project_root, reader.evidence_path(source, feature))
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            data = json.load(handle)
    except (IOError, OSError, UnicodeDecodeError, ValueError):
        return None
    return parse(data, source)


def conflict_sides(text):
    """The two sides of a file a merge left conflicted, as their two texts.

    The lines outside every hunk belong to both sides. Within a hunk the
    lines after `<<<<<<<` make one side and those after `=======` the
    other; a `|||||||` base belongs to neither. [] when the text holds no
    conflict line.
    """
    ours, theirs = [], []
    where = 'both'
    seen = False
    for line in text.splitlines():
        if spec_reader.CONFLICT_RE.match(line):
            seen = True
            where = {'<': 'ours', '|': 'base', '=': 'theirs',
                     '>': 'both'}[line[0]]
            continue
        if where in ('both', 'ours'):
            ours.append(line)
        if where in ('both', 'theirs'):
            theirs.append(line)
    return ['\n'.join(ours), '\n'.join(theirs)] if seen else []


def read_conflicted(project_root, source, feature):
    """Each side of the feature's file that parses, where a merge left it
    conflicted; [] for a file that reads as JSON or holds no conflict."""
    path = full_path(project_root, reader.evidence_path(source, feature))
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            text = handle.read()
        json.loads(text)
        return []
    except (IOError, OSError, UnicodeDecodeError):
        return []
    except ValueError:
        pass
    sides = []
    for side in conflict_sides(text):
        try:
            data = parse(json.loads(side), source)
        except ValueError:
            continue
        if data is not None:
            sides.append(data)
    return sides


def kept_audits(sides, current):
    """The entries a write over a conflicted file keeps: `{rule: entry}`.

    `sides` are the file's parsed sides, `current` is `{rule: (rule_hash,
    proof_hash, test_hash)}` for the rule as it stands. Every `audit.rules`
    entry whose three hashes equal the current ones is kept, the newer `at`
    where both sides hold one.
    """
    entries = {}
    for side in sides:
        audit = side.get('audit')
        if not isinstance(audit, dict):
            continue
        rules = audit.get('rules')
        for rule_id, entry in (rules.items() if isinstance(rules, dict)
                               else ()):
            if not isinstance(entry, dict) or rule_id not in current:
                continue
            if (entry.get('rule_hash'), entry.get('proof_hash'),
                    entry.get('test_hash')) != tuple(current[rule_id]):
                continue
            kept = entries.get(rule_id)
            if kept is None or str(entry.get('at') or '') > str(
                    kept.get('at') or ''):
                entries[rule_id] = entry
    return entries


def parse(data, source):
    """`data` when it is a file of this format and this source, else None."""
    if (isinstance(data, dict) and data.get('schema') == SCHEMA
            and data.get('source') == source):
        return data
    return None


def empty_file(source, feature, spec_path):
    return {'schema': SCHEMA, 'feature': feature, 'source': source,
            'spec': spec_path or '', 'platforms': {}}


def merge_section(data, source, feature, spec_path, os_name, section,
                  rule_ids, same_code=None):
    """`data` with `platforms[os_name]` replaced and removed rules dropped.

    A section that saw the same results over the same fingerprint on the
    same machine, with the same `dirty`, as the one already there is left
    as it was, `at` and
    `commit` included, where it names the same commit or `same_code(<its
    commit>, <the new commit>)` holds: every commit between them changes
    only Purlin's own records. Returns a new dict.
    """
    merged = json.loads(json.dumps(data)) if data else empty_file(
        source, feature, spec_path)
    merged['spec'] = spec_path or merged.get('spec') or ''
    platforms = merged.get('platforms')
    if not isinstance(platforms, dict):
        platforms = {}
    kept = platforms.get(os_name)
    if not (isinstance(kept, dict) and _same_observation(kept, section)
            and _same_code(kept.get('commit'), section.get('commit'),
                           same_code)):
        platforms[os_name] = section
    merged['platforms'] = platforms
    return drop_removed_rules(merged, rule_ids)


def _same_code(older, newer, same_code):
    if older == newer:
        return True
    return bool(older and newer and same_code is not None
                and same_code(older, newer))


def same_code_in(project_root):
    """The `same_code` test a write in this checkout applies:
    `package.only_records_between`, which the sign-off reads as well."""
    def between(older, newer):
        if _EXPORT_DIR not in sys.path:
            sys.path.insert(0, _EXPORT_DIR)
        import package
        return package.only_records_between(project_root, older, newer)
    return between


def merge_audit(data, source, feature, spec_path, entries, rule_ids):
    """`data` with `audit.rules[R]` replaced for each entry given.

    `audit` holds `rules` alone. An entry that repeats the one there, with
    the same four hashes, `verdict`, `findings`, `no_bug`, `model` and
    `criteria`, keeps its `at` and `commit`, so reading a rule again finds
    nothing new to commit.
    """
    merged = json.loads(json.dumps(data)) if data else empty_file(
        source, feature, spec_path)
    audit = merged.get('audit')
    rules = audit.get('rules') if isinstance(audit, dict) else None
    if not isinstance(rules, dict):
        rules = {}
    for rule_id, entry in (entries or {}).items():
        kept = rules.get(rule_id)
        if isinstance(kept, dict) and _same_audit(kept, entry):
            continue
        rules[rule_id] = entry
    merged['audit'] = {'rules': rules}
    return drop_removed_rules(merged, rule_ids)


def audit_entry(rule, found, commit, at=None):
    """The `audit.rules` entry for one rule the audit read.

    `rule` is the payload's rule entry, whose three hashes key the entry
    with `found`'s `code_hash`, the `code` part of the feature's fingerprint
    when the audit read the rule. `found` holds code_hash, verdict, findings,
    no_bug, bugs, explanation, model, criteria, notes: the `verdict`
    (`strong`, `weak` or `spot-checked`), the `findings`, under `no_bug` one
    sentence for each proof no bug was caught for, the `bugs`, one per
    proof a bug was planted for, the model's reading as `explanation`, the
    `model` that answered, the sha256 of the `criteria` it was sent, and any
    `notes`, which enter no comparison and are written only when there are
    some.
    """
    entry = {'rule_hash': rule.get('rule_hash'),
             'proof_hash': rule.get('proof_hash'),
             'test_hash': rule.get('test_hash'),
             'code_hash': found.get('code_hash') or '',
             'verdict': found.get('verdict'),
             'findings': [str(line) for line in found.get('findings') or ()],
             'no_bug': [str(line) for line in found.get('no_bug') or ()],
             'bugs': {str(proof): dict(made) for proof, made
                      in (found.get('bugs') or {}).items()},
             'explanation': [str(line)
                             for line in found.get('explanation') or ()],
             'model': found.get('model') or 'unknown',
             'criteria': found.get('criteria') or '',
             'at': at or now_iso(), 'commit': commit or ''}
    notes = [str(line) for line in found.get('notes') or ()]
    if notes:
        entry['notes'] = notes
    return entry


def _same_audit(one, other):
    keys = ('rule_hash', 'proof_hash', 'test_hash', 'code_hash', 'verdict',
            'findings', 'no_bug', 'model', 'criteria')
    return all(one.get(key) == other.get(key) for key in keys)


def drop_removed_rules(data, rule_ids):
    """Drop the `rules` and `audit.rules` entries of rules the spec no longer has."""
    keep = set(rule_ids or ())
    for section in (data.get('platforms') or {}).values():
        if isinstance(section, dict) and isinstance(section.get('rules'), dict):
            section['rules'] = {rule: word for rule, word
                                in section['rules'].items() if rule in keep}
    audit = data.get('audit')
    if isinstance(audit, dict) and isinstance(audit.get('rules'), dict):
        audit['rules'] = {rule: entry for rule, entry
                          in audit['rules'].items() if rule in keep}
    return data


def dump(data):
    """The text a file holds: sorted keys, two-space indent, one newline."""
    return json.dumps(data, indent=2, sort_keys=True) + '\n'


def write_file(project_root, source, feature, data):
    """Write one file when its text changed. Its project-relative path.

    Every line ends in `\\n` on every system: a file written as text on
    Windows would otherwise end each line in `\\r\\n`, and the sections
    another system wrote would no longer be the bytes they were.
    """
    rel = reader.evidence_path(source, feature)
    path = full_path(project_root, rel)
    text = dump(data)
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            if handle.read() == text:
                return rel
    except (IOError, OSError, UnicodeDecodeError):
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # Written whole, out of git's sight, then moved into place: no reader
    # meets half a file, whatever stops this run.
    whole = full_path(project_root, '.purlin/runtime/evidence.%d.tmp'
                      % os.getpid())
    os.makedirs(os.path.dirname(whole), exist_ok=True)
    with open(whole, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)
    report_data_module.replace(whole, path)
    return rel


@_one_at_a_time
def write_section(project_root, source, feature, info, os_name, section):
    """Merge one section into the feature's file on disk. The path.

    A section given no `email` is written with `git_email`'s, whatever
    the source.
    """
    if 'email' not in section:
        section = dict(section, email=git_email(project_root))
    merged = merge_section(read_file(project_root, source, feature), source,
                           feature, info.get('spec_path', ''), os_name,
                           section, info.get('rule_order') or (),
                           same_code_in(project_root))
    return write_file(project_root, source, feature, merged)


@_one_at_a_time
def write_audit(project_root, source, feature, info, entries):
    """Merge one audit's entries into the feature's file on disk. The path."""
    merged = merge_audit(read_file(project_root, source, feature), source,
                         feature, info.get('spec_path', ''), entries,
                         info.get('rule_order') or ())
    return write_file(project_root, source, feature, merged)


@_one_at_a_time
def write_grader(project_root, feature, info, proof_id, entry):
    """Write one check of a proof's grader against a person into the
    feature's own file, as `graders.<proof_id>`, with when, at which commit
    and by whom. The path. The rest of the file stays as it is, and a file
    the feature does not have yet is begun."""
    data = read_file(project_root, 'local', feature) or empty_file(
        'local', feature, info.get('spec_path', ''))
    graders = data.get('graders')
    data['graders'] = dict(graders if isinstance(graders, dict) else {})
    data['graders'][proof_id] = dict(
        entry, at=now_iso(), email=git_email(project_root),
        commit=(_git(project_root, ['rev-parse', 'HEAD']) or '').strip())
    return write_file(project_root, 'local', feature, data)


def kept_graders(sides):
    """The `graders` a write over a conflicted file keeps, `sides` being its
    parsed sides: each proof's check, the newer `at` where both hold one."""
    kept = {}
    for side in sides:
        graders = side.get('graders')
        for proof_id, entry in (graders.items() if isinstance(graders, dict)
                                else ()):
            if isinstance(entry, dict) and (
                    proof_id not in kept or str(entry.get('at') or '')
                    > str(kept[proof_id].get('at') or '')):
                kept[proof_id] = entry
    return kept


@_one_at_a_time
def restore_graders(project_root, source, feature, graders):
    """Put `graders` back into the file written over a conflicted one."""
    data = read_file(project_root, source, feature)
    if data and graders:
        data['graders'] = graders
        write_file(project_root, source, feature, data)


# ---------------------------------------------------------------------------
# Removing the files whose feature has no spec
# ---------------------------------------------------------------------------

def prune(project_root, features):
    """Delete every evidence file whose feature no spec defines. The paths."""
    removed = []
    for source in reader.SOURCES:
        folder = full_path(project_root, '%s/%s' % (EVIDENCE_DIR, source))
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            continue
        for name in names:
            if not name.endswith('.json'):
                continue
            feature = name[:-len('.json')]
            if feature in features:
                continue
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                continue
            removed.append(reader.evidence_path(source, feature))
    return removed


def removed_line(project_root, removed):
    """The one line naming the features whose evidence `prune` removed and
    why, and for one a project below holds a spec of, that project."""
    names = sorted({path.rsplit('/', 1)[-1][:-len('.json')]
                    for path in removed})
    base = os.path.abspath(project_root)
    held = projects_module.children(project_root)
    said = []
    for name in names:
        owners = [folder for folder in projects_module.spec_owners(
            project_root, name) if folder != base] if held else []
        said.append('%s (now in %s)' % (name, ', '.join(
            projects_module.project_label(folder) for folder in owners))
            if owners else name)
    return (REMOVED_ONE if len(names) == 1 else REMOVED_MANY % len(names)
            ) + ', '.join(said) + '.'


def _removed_body(project_root, removed):
    """`removed_line` for a commit's body, or None: what this run removed and
    what one before it did and left uncommitted."""
    gone = set(removed or ()) | {
        path for path in (_git(project_root, [
            'ls-files', '--deleted', '--', '%s/local' % EVIDENCE_DIR])
            or '').splitlines()
        if path.endswith('.json') and os.path.abspath(project_root)
        not in projects_module.spec_owners(
            project_root, path.rsplit('/', 1)[-1][:-len('.json')])}
    return removed_line(project_root, gone) if gone else None


def written_line(paths, source='local'):
    """The one line naming what a run wrote: the file, or the folder and a count."""
    paths = [path for path in paths or ()]
    if len(paths) == 1:
        return WRITTEN_ONE % paths[0]
    return WRITTEN_MANY % (EVIDENCE_DIR, source, len(paths))


# ---------------------------------------------------------------------------
# The commits
# ---------------------------------------------------------------------------

def ran_on(project_root, started, head, work=None):
    """`(commit, moved_on)`: the commit a run's results describe, and whether
    another one came in while its tests ran.

    `started` is HEAD when the run began, `head` HEAD once the tests had run
    and `work` what `commit_work` then answered, None where it was not asked.
    The results describe the run's own commit only where nothing but Purlin's
    records changed between `started` and it. Otherwise no test ran over that
    code, and they describe `started`.
    """
    made = work if work and work != head else ''
    below = head
    if made:
        below = (_git(project_root, ['rev-parse', '--verify', '-q',
                                     made + '^']) or '').strip()
    if not started or _same_code(started, below, same_code_in(project_root)):
        return made or started, False
    return started, True


def commit_work(project_root, paths, head=None):
    """Commit the work a run's results describe. The sha the evidence names.

    `paths` are the specs of the features run, the test files carrying
    their markers and `.purlin/config.json`. Those that changed are
    committed under the person's own identity as
    `purlin: specs, tests and settings for <feature>, ...`, the features
    being the specs named, or, over five of them, as `purlin: specs, tests
    and settings for <n> features` with the features in the body, and the
    commit and each path it changed are
    printed. Returns the new commit's full sha, `head`, HEAD's now where it
    is not given, when none of `paths` changed, and `''` outside a git
    repository.
    """
    if _git(project_root, ['rev-parse', '--git-dir']) is None:
        return ''
    head = head or (_git(project_root, ['rev-parse', '--verify', '-q',
                                        'HEAD']) or '').strip()
    paths = [path for path in _unique(paths) if _known(project_root, path)]
    if not paths:
        return head
    listed = _git(project_root, ['status', '--porcelain', '--'] + paths)
    if not (listed or '').strip():
        return head
    features = _unique(_feature_of(path) for path in paths
                       if _feature_of(path))
    if (_git(project_root, ['add', '--all', '--'] + paths) is None
            or _git(project_root, ['commit'] + work_message(
                features, project_root) + ['--'] + paths) is None):
        return head
    sha = (_git(project_root, ['rev-parse', 'HEAD']) or '').strip()
    changed = _git(project_root, ['show', '--no-renames', '--name-only',
                                  '--relative', '--format=',
                                  '--end-of-options', sha]) or ''
    print(WORK_COMMITTED % sha[:7])
    for path in changed.splitlines():
        if path.strip():
            print('  %s' % path.strip())
    return sha


def work_message(features, project_root=None):
    """The `-m` arguments of the work commit: its subject, and a body
    listing the features, one per line, where the subject counts them. In
    a child project the subject opens `<name>: ` (`projects.subject`)."""
    def said(text):
        return (projects_module.subject(project_root, text)
                if project_root else text)
    if len(features) <= WORK_SUBJECT_NAMES:
        return ['-m', said(WORK_SUBJECT % ', '.join(features))]
    return ['-m', said(WORK_SUBJECT_COUNT % len(features)),
            '-m', '\n'.join(features)]


def _feature_of(path):
    """The feature a spec path names, `specs/<category>/<feature>.md`, or None."""
    parts = str(path).split('/')
    if len(parts) >= 2 and parts[0] == 'specs' and parts[-1].endswith('.md'):
        return parts[-1][:-len('.md')]
    return None


def _unique(items):
    out = []
    for item in items or ():
        if item not in out:
            out.append(item)
    return out


def commit_local(project_root, work_sha, removed=(), carried=()):
    """Commit the `local/` files, what the run removed and the `ci/` files
    it reused a section in, `carried`.

    The second of a run's two commits. Its subject names `work_sha`, the
    commit `commit_work` made, or HEAD when it made none. The commit is the
    person's own, under their own identity, and nothing here pushes. A file
    a run removed from `ci/` because its feature has no spec is committed as
    that removal; nothing else under `ci/` is staged, because that folder is
    a `--ci` run's. The commit's body names what was removed. Prints `Evidence committed.`, `Evidence unchanged.`, or
    that there is no git repository to commit to.
    """
    print(commit_paths(
        project_root,
        ['%s/local' % EVIDENCE_DIR] + list(removed or ())
        + [path for path in carried or () if path not in (removed or ())],
        COMMIT_SUBJECT % (str(work_sha or '')[:7] or 'an unknown commit'),
        _removed_body(project_root, removed)))


def commit_ci(project_root, head_sha, removed=()):
    """Commit the `ci/` files and what the run removed, as
    `purlin: evidence at <sha7 of head_sha>`. Prints COMMITTED or UNCHANGED.

    The one commit of a `--ci --commit` run, under the git identity set in
    that checkout. `head_sha` is HEAD when the run started. Nothing else is
    staged, and nothing here pushes. Outside a git repository it prints that
    there is none to commit to.
    """
    print(commit_paths(
        project_root,
        ['%s/ci' % EVIDENCE_DIR] + list(removed or ()),
        COMMIT_SUBJECT % (str(head_sha or '')[:7] or 'an unknown commit'),
        _removed_body(project_root, removed)))


def commit_paths(project_root, paths, message, body=None):
    """Commit `paths` under the checkout's git identity, `body` below the
    subject where one is given. The line to print.
    In a child project `message` opens `<name>: ` (`projects.subject`)."""
    message = projects_module.subject(project_root, message)
    paths = [path for path in paths if _known(project_root, path)]
    if not paths:
        return UNCHANGED
    listed = _git(project_root, ['status', '--porcelain', '--'] + paths)
    if listed is None:
        return NO_REPOSITORY
    if not listed.strip():
        return UNCHANGED
    if _git(project_root, ['add', '--all', '--'] + paths) is None:
        return NO_REPOSITORY
    if _git(project_root, ['commit', '-m', message]
            + (['-m', body] if body else []) + ['--'] + paths) is None:
        return NO_REPOSITORY
    return COMMITTED


def _known(project_root, path):
    """True when git can be handed this pathspec without refusing it.

    A pathspec naming nothing on disk and nothing in the index makes git
    exit non-zero, which would read as "there is no repository here".
    """
    if os.path.exists(full_path(project_root, path)):
        return True
    listed = _git(project_root, ['ls-files', '--', path])
    return bool((listed or '').strip())


def _git(project_root, args):
    """One git command's stdout, or None when git could not do it."""
    try:
        result = subprocess.run(['git'] + list(args), capture_output=True,
                                text=True,
                                encoding='utf-8', errors='replace', cwd=project_root, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout if result.returncode == 0 else None
