# Classify each rule

Purlin is a tool that records what software must do (rules), ties each rule to a test, records
test results as evidence, and lets a person sign off a version. These are the rules of Purlin's
own specs. Its owner now holds that a spec should list only what may never break; the code is
the permanent record of how the system works. Label every rule with exactly one label.

MUST      Breaking it would harm a user or their project: lost, corrupted or wrongly changed
          files, commits or history; a result, status or sign-off that reads better than the
          truth (anything that would let unproven or stale work read as passed, met, current or
          signed); a security hole; a broken contract that another program, an older or newer
          Purlin, a consumer project or a documented file format depends on (field names and
          meanings in evidence, package, signature, spec and marker formats; exit codes a script
          or hook reads; a command line a consumer calls). Also: a promise that a command writes
          nothing, fetches nothing or never pushes.
WORDING   The rule's substance is the exact text of a message, line, label or page a person
          reads: it quotes the sentence and the behaviour behind it is stated elsewhere or is
          trivial. If the rule both states a real MUST and quotes the text, label MUST and put
          `+wording` in the note.
MECHANISM How the code currently does something, where another implementation would serve the
          user equally: which git command is run, caching, ordering, internal steps, performance
          technique, which helper is called, layout of output that no program parses.
CASE      One more input case or variant of a behaviour another rule of the same spec already
          states (the singular form, one more file type, one more platform, one more flag
          combination).
PROCESS   A rule about this repository's own maintenance, docs, release or tests (what a doc
          must say, a growth limit on a skill file, a version number propagating), not about
          the product's behaviour for a user.

Be strict about MUST: if you would not be alarmed to see it break in a release, it is not MUST.
When torn between MUST and another label, choose the other label and say why in the note.

Output: one line per rule, tab-separated, nothing else in the file:
<spec>\t<RULE-N>\t<LABEL>\t<note of at most 12 words>
Every rule in your input must appear exactly once.
