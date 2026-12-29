> Format-Version: 21

# Signature Format

A sign-off is one person's signature over a version's evidence package. It is
a committed file, added in a signed commit, carrying the package's
`fingerprint`, what the signer was shown in the sign-off walk, and the result
and the note they gave each hand check. Who signed which package and when is in git history. A run writes
no sign-off, ever: every file in the folder was written by a person, through
`purlin:sign`.

## File name

```
.purlin/evidence/package/<version>.signoffs/<signer-slug>.json
```

| Part | What it is |
|---|---|
| `<version>` | the version of the package it signs, `.purlin/evidence/package/<version>.json` beside it |
| `<signer-slug>` | the signer's email local part, lowercased, every non-alphanumeric character replaced by `-`; then `-2`, `-3` and on where `HEAD` holds that name for another signer |

One file per signer per version, so two signers never conflict. Two signers
whose addresses differ and whose local parts are the same each keep a file:
after `jane@acme.com` signs as `jane.json`, `jane@labs.org` signs as
`jane-2.json`, and the first file is left as it was. Addresses are compared
with their case set aside. A signer who already signed the committed package
is refused; a signer whose earlier sign-off was over another package for the
same version writes over it.

## Fields

```json
{
  "schema": "purlin-signoff/1",
  "version": "0.1.0",
  "package": ".purlin/evidence/package/0.1.0.json",
  "package_hash": "<the package's fingerprint field>",
  "commit": "<the commit the package describes>",
  "signer": "quinn.qa@example.com",
  "signer_name": "Quinn QA",
  "key_fingerprint": "SHA256:vrDM+WX4Ab76HvBbinAXOjKHP5EQjT33PqbnJT6Xy4Q",
  "timestamp": "2026-10-02T09:14:00Z",
  "shown": {
    "overview": {
      "systems": [{"os": "linux", "rules": 19, "passing": 18,
                   "hand_checks": 1}],
      "audit": {"strong": 17, "weak": 1, "spot_checked": 0, "out_of_date": 0,
                "not_audited": 0},
      "graded": [{"grader": "claude-haiku-4-5-20251001", "proofs": 6}],
      "co_authors": {"rules": 2, "proofs": 5, "tests": 14},
      "reports": {"named": 3, "kept": 2},
      "ai_outputs": {"named": 36, "kept": 36}
    },
    "runs": [{"at": "2026-10-01T12:17:13Z", "by": "dana.dev@example.com",
              "carried": false, "commit": "<40 hex>",
              "commits": [{"at": "2026-10-01T12:17:13Z",
                           "commit": "<40 hex>", "results": 24}],
              "machine": "dana-laptop", "os": "linux",
              "rules": 19, "source": "local"}],
    "models": [{"model": "claude-opus-5-5", "proofs": 12, "runs": [3, 3]}],
    "hand_checks": [{"feature": "accession_screen", "rule": "RULE-1"}],
    "audit_list_opened": false
  },
  "notes": [{"feature": "accession_screen", "rule": "RULE-1",
             "result": "pass",
             "note": "the tube colour is red on an expired sample"}]
}
```

Every field is REQUIRED, in this order, but for `shown.ai_proofs`.

| Field | Type | What it holds |
|---|---|---|
| `schema` | string | `purlin-signoff/1` |
| `version`, `package` | string, string | the version signed, and the package file's path, `/` separated |
| `package_hash` | string | the package's own `fingerprint` field, as `package_format.md` gives it: the fingerprint computed over the package `HEAD` holds for the version once the sign-off is committed |
| `commit` | string | the full sha the package describes, its own `commit` field |
| `signer` | string | the signer's email as git holds it |
| `signer_name` | string or null | git's `user.name` |
| `key_fingerprint` | string | `SHA256:` and the unpadded base64 of the sha256 of the key that signed the sign-off's commit, as `ssh-keygen -l` prints it |
| `timestamp` | string | ISO 8601 UTC with `Z`, when the file was written |
| `shown` | object | what the walk showed the signer. See below |
| `notes` | array | one per hand check walked, in the order walked: `{feature, rule, result, note}`. `result` is `pass`: a check answered `fail` or `not done` ends the walk with nothing written. `note` is what the signer typed, an empty line recorded as `no note`. `signer` and `timestamp` say who gave the result and when |

`shown`:

| Field | Type | What it holds |
|---|---|---|
| `overview` | object | the overview's numbers: `systems`, one `{os, rules, passing, hand_checks}` per operating system the package holds results for, in the order `linux`, `macos`, `windows`, `passing` counting the rules that pass their tests, a rule checked by hand alone not among them; and `audit`, `{strong, weak, spot_checked, out_of_date, not_audited}` as the package counts them, or null where the audit read no rule. The walk prints them as `  The audit: 34 strong, 4 weak, 2 spot-checked.`, a count of zero left out but `strong`; and `co_authors`, `{rules, proofs, tests}`, how many rules, proofs and tests the package's `authors` give a co-author for on the last change, a test counted once, printed as `  A co-author is named on the last change of 2 rules, 5 proofs and 14 tests.`; and `reports`, `{named, kept}`, how many test reports the package lists and how many are committed with it, printed as `  Test reports kept with the package: 2 of 3.`; and `graded`, one `{grader, proofs}` per model that grades a proof, in the order the package first names them, printed after the systems as `  Graded by an AI: 6 proofs, by claude-haiku-4-5-20251001.`, `[]` where no proof is graded; and `ai_outputs`, `{named, kept}`, how many folders of what an AI produced the package lists and how many are committed with it, printed last, where the package lists one, as `  AI outputs kept with the package: 36 of 36.` |
| `runs` | array | the package's `runs`, as the walk's opening lines named them. Under the line of a run whose `commits` holds more than one, the walk prints `  Its results were taken at 2 commits: 58 results at 1cf829e, 3 results at 7ab3e1d.` |
| `models` | array | one `{model, proofs, runs}` per model the package's AI proofs name, in the order it first names them: how many proofs ran on it, and `runs`, the least and the most model runs one of them holds on it. The walk prints each after the run lines, as `AI proofs run on claude-opus-5-5: 12 proofs, 3 runs each.`, or `3 to 10 runs each` where the two differ. `[]` where the package holds no AI proof |
| `ai_proofs` | array of strings | optional: what the walk said of the AI proofs by themselves, one string per line as printed, without its indent. Present only where it printed one. See below |
| `hand_checks` | array | every hand check walked, in the order walked: `{feature, rule}` |
| `audit_list_opened` | bool | whether the signer opened the list to read before signing: the audit's findings, each proof settled with its test unchanged and each graded proof's model runs, with the grader and its reason |

**The lines on the AI proofs**, printed after the overview's line on graders:

| The line | When |
|---|---|
| `review RULE-4: PROOF-4 passed 19 of 24, bar 18, on claude-opus-5-5. 5 of 24 model runs failed, which fits a true pass rate from 59% to 91%.` | for each proof with a pass bar, once per model |
| the same, or `review RULE-4: PROOF-4 passed 3 of 3 on claude-opus-5-5.`, then ` Earlier on the same inputs: 2 of 3.` | where the evidence keeps a result a later one replaced |
| `review RULE-5: PROOF-5, grader not checked against a person.` or `review RULE-5: PROOF-5, grader agreed with a person on 18 of 20 outputs: 9 of 10 passes, 9 of 10 fails.` | for each graded proof |
| `claude-opus-5-5: model changed. The newest run was answered by <new>; review PROOF-4 holds results <old> gave. purlin:test --clean starts them again.` | where two provider-reported models answered under one name |

The two rates are the ends of the 95% Wilson score interval of the count, the low one rounded
down to a whole percentage and the high one up. None of these lines stops the walk.

The file records what was shown, each hand check's result and what was typed.
It holds no other answer word and no judgment of the package.

**A sign-off Purlin 0.10 made** holds no `result` in `notes`. It still counts,
and its note is shown as `noted at the sign-off of 0.1.0 by
quinn.qa@example.com, 4 commits since, before hand checks had a result: the
tube is red`. Purlin 0.10.4 reads a sign-off that holds results: it counts
there, and the note is shown without its result.

## The commit and the tag

`purlin:sign` adds the file in one signed commit whose subject is
`sign(<version>): <signer email>`. The first sign-off of a version carries
the package, `.purlin/evidence/package/<version>.json`, the outputs kept
with it (`package_format.md`, "Outputs") and its own file in that commit, and
writes the signed tag `signed/<version>` on it. A later sign-off carries its
own file alone, after the tag, which does not move.

**In a child project** the subject opens on the child's name,
`<name>: sign(<version>): <signer email>`, and the tag is
`signed/<name>/<version>`. A child is a project with a parent project, or one
whose `.purlin/config.json` holds `name`; `<name>` is its config's `name`, else its
manifest's name, else its path from the git top folder. Each project reads
as its own only the `signed/` tags whose rest after its own prefix holds no
`/`. Everywhere below, `signed/<version>` stands for the project's own tag.
`references/projects.md`, "Commits and tags in a child", is the one home of
the rule.

Where git cannot write the tag, the commit stands and `purlin:sign` prints
`No tag: git could not write signed/<version>: <git's reason>. Fix that, then
run purlin:sign again to write it.` and exits 1. The next `purlin:sign` writes
the tag on the commit that added the package, while the code has not changed
since. A signer who already signed gets the tag alone and no second sign-off;
`purlin:sign --show` then prints `signed/<version> is not written yet: <signer>
signed <version> at <sha7>. Run purlin:sign to write the tag.`

Once the commit is made, `purlin:sign` reads the key that signed it from the
commit's own signature. Where that is not the key `user.signingkey` names,
as when a global `gpg.ssh.program` signs with a key of its own, the commit is
taken back, the files are left as they were, no tag is written, and
`purlin:sign` prints `No sign-off: the commit was signed with the key ending
...<4 characters>, not the key this checkout names, ending ...<4 characters>,
so it was taken back and no tag was written. A global gpg.ssh.program or
signing key is the usual cause. Run git config gpg.ssh.program ssh-keygen,
then purlin:sign again.` and exits 1. The `key_fingerprint` a sign-off records
is therefore the key on its commit.

## When a sign-off counts

`references/evidence_and_signoff.md`, "When a sign-off counts", is the one
home of which sign-off counts: the signature on the commit, the
`package_hash`, the reason given where one does not count, and where the
status reads `signed`. "What `signed/<version>` means", there, gives the
tag's message and meaning.
