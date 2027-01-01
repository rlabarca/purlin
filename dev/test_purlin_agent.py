"""What every skill and the agent definition, `agents/purlin.md`, tell an
agent to run and to read.

The tests with a comment above them prove `purlin_agent`. The other two, that
every command and option named exists and that no flow loads more words than
under Purlin 0.10.4, are plain tests: `bash dev/run_tests.sh` and the workflow
`tests.yml` run them. The readers are in `dev/skill_checks.py`; they read the
pages as they stand, so a page that names what is not there fails here with the
file and what it named.
"""

import re
import subprocess

import pytest

from skill_checks import (AGENT, ROOT, absent_paths, dev_paths, flat, read,
                          reference_files, skill_files, skill_path,
                          unknown_commands, unknown_flags, unknown_options)

# --- what the skills tell an agent to run -------------------------------------

def _found(files, check):
    """`{file: what the check lists}` for each file where it lists anything."""
    return {rel: check(read(rel)) for rel in files if check(read(rel))}


# purlin: purlin_agent PROOF-52
def test_every_flag_a_skill_passes_is_one_its_script_takes():
    assert _found(skill_files(), unknown_flags) == {}
    copy, changed = re.subn(r'(scripts/run/purlin_run\.py"?)', r'\1 --nonesuch',
                            read(skill_path('test')), count=1)
    assert changed == 1
    assert unknown_flags(copy) == [('scripts/run/purlin_run.py', '--nonesuch')]


def bare_references(text):
    """Each reference the text names without the plugin's folder before it."""
    return re.findall(
        r'(?<!\$\{CLAUDE_PLUGIN_ROOT\}/)\breferences/\w[^\s`]*', text)


READ_BY_AN_AGENT = skill_files() + [AGENT]
DEV_LINE = 'Run `dev/test_x.py` to see it.'


# purlin: purlin_agent PROOF-69
@pytest.mark.parametrize('files, check, page, old, new, listed', [
    # A reference named without the plugin's folder before it.
    (skill_files(), bare_references, skill_path('spec'),
     '`${CLAUDE_PLUGIN_ROOT}/references/musts.md` first',
     '`references/musts.md` first', ['references/musts.md']),
    # A path that is not there, in any folder, letter for letter.
    (READ_BY_AN_AGENT, absent_paths, skill_path('sign'),
     'scripts/review/sign.py', 'scripts/review/signoff.py',
     ['scripts/review/signoff.py']),
    (READ_BY_AN_AGENT, absent_paths, AGENT, 'references/glossary.md',
     'references/Glossary.md', ['references/Glossary.md']),
    # A path only this repository has.
    (READ_BY_AN_AGENT + reference_files(), dev_paths, skill_path('build'),
     '# purlin:build\n',
     '# purlin:build\n\n> /dev/null is not one\n' + DEV_LINE + '\n',
     [DEV_LINE]),
], ids=['bare', 'absent', 'another case', 'dev'])
def test_every_page_a_skill_names_is_where_it_says(files, check, page, old,
                                                   new, listed):
    assert len(skill_files()) == 10
    assert _found(files, check) == {}
    # A copy of one page with one path changed is listed, and that alone.
    assert old in read(page)
    assert check(read(page).replace(old, new)) == listed


def test_every_command_and_option_named_exists():
    pages = READ_BY_AN_AGENT + ['templates/agent-rules.md']
    for check in (unknown_commands, unknown_options, unknown_flags,
                  absent_paths):
        assert _found(pages, check) == {}, check.__name__
    assert unknown_commands('Run `purlin:specs`.') == ['purlin:specs']
    assert unknown_options('Run `purlin:test --all --comit`, or `--nonesuch`'
                           ) == ['--nonesuch', 'purlin:test --comit']


# --- the words an agent loads --------------------------------------------------

# The commit Purlin 0.10.4 was released at.
RELEASED = 'b0f401334'


def _released(rel):
    done = subprocess.run(['git', 'show', '%s:%s' % (RELEASED, rel)],
                          cwd=str(ROOT), capture_output=True, text=True,
                          encoding='utf-8')
    assert done.returncode == 0, done.stderr
    return done.stdout


# The three flows, each a list of what an agent loads for it: the agent
# definition, the words setup leaves in the project, each skill the flow runs,
# and each reference those skills say to read every time, once each. A
# reference a skill reads only for a case ("read it only for a form not shown
# here") counts for none. `CEILINGS` are the same sums over the files of
# commit b0f401334, Purlin 0.10.4, counted once with
# `git show b0f401334:<path> | wc -w`, over what its skills said to read: its
# spec skill read the spec format and the quality guide every time, and it
# left no words in the project.
AGENT_WORDS = (AGENT, 'templates/agent-rules.md')
MUSTS, COMMITS = 'references/musts.md', 'references/commit_conventions.md'
FLOWS = {
    'record a rule and build it': (
        skill_path('spec'), skill_path('build'), MUSTS, COMMITS),
    'fix a bug': (skill_path('build'), MUSTS, COMMITS),
    'finish and look at the status': (skill_path('test'),
                                      skill_path('status')),
}
RELEASED_FLOWS = {
    'record a rule and build it': (
        AGENT, skill_path('spec'), skill_path('build'),
        'references/formats/spec_format.md',
        'references/spec_quality_guide.md', COMMITS),
    'fix a bug': (AGENT, skill_path('build'), COMMITS),
    'finish and look at the status': (AGENT, skill_path('test'),
                                      skill_path('status')),
}
CEILINGS = {'record a rule and build it': 16179, 'fix a bug': 5617,
            'finish and look at the status': 6213}


def test_no_flow_loads_more_words_than_under_the_released_version():
    now = {flow: sum(len(read(rel).split()) for rel in AGENT_WORDS + held)
           for flow, held in FLOWS.items()}
    print('%-32s %9s %6s' % ('Words an agent loads to', 'released', 'now'))
    for flow, words in now.items():
        print('%-32s %9d %6d' % (flow, CEILINGS[flow], words))
    assert {flow: sum(len(_released(rel).split()) for rel in held)
            for flow, held in RELEASED_FLOWS.items()} == CEILINGS
    assert {flow: words for flow, words in now.items()
            if words > CEILINGS[flow]} == {}, now
    # Each reference counted is one a skill of the flow names.
    for held in FLOWS.values():
        texts = ' '.join(read(rel) for rel in held if rel.startswith('skills'))
        assert [rel for rel in held
                if rel.startswith('references') and rel not in texts] == []


# --- projects in one repository ------------------------------------------------

# purlin: purlin_agent PROOF-64
def test_the_agent_says_the_boundary_and_what_it_reads_of_an_inherited_anchor():
    sentences = re.split(r'(?<=\.)\s+(?=[A-Z`*])', flat(read(AGENT)))
    found = [index for index, sentence in enumerate(sentences)
             if 'scripts/mcp/purlin/projects.py --owner' in sentence
             and 'stop' in sentence]
    assert len(found) == 1, found
    after = sentences[found[0] + 1]
    assert all(name in after for name in ('## Rules', 'inherited', 'proofs')), after


# purlin: purlin_agent PROOF-66
def test_a_repository_of_one_project_is_asked_for_no_owner():
    parts = [flat(part) for part in read(AGENT).split('\n\n')]
    owner = [part for part in parts if '--owner' in part]
    assert len(owner) == 1, owner
    assert owner[0].startswith(
        'Where the status shows `Projects:` or `Part of:`'), owner
    facts = [part for part in parts
             if part.startswith('The status returns the two facts')]
    assert len(facts) == 1 and '`out of date`' in facts[0], facts
