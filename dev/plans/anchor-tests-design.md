# Anchors that carry their tests: the full design

Design only, 2026-12-28. Checked against branch scale-followup and against 0.10.4 on throwaway projects in this folder.

## 1. In the anchor repository

One folder per anchor, named by one new author line. No manifest: the markers in the files say which test proves which rule.

    > Tests: anchors/refunds
    > Adapter: tests/refunds_adapter.py, a program that takes the amount paid and the amount asked, and prints the amount refunded

- `> Tests:` is a path inside the source, held to the checks `--path` has. The whole folder is taken: tests, helpers, data. A folder may hold tests in several languages. The consumer's own `tests` globs decide which run.
- `> Adapter:` is optional. The path is the file the consumer writes; the words after the comma are for the person or agent writing it.
- Markers are the usual ones: `# purlin: refunds RULE-1`, or `PROOF-N` where the rule has PROOF lines.
- Two anchors do not share a folder: a marker for an anchor the consumer did not pull would name no spec and fail its run. `add` and `sync` refuse such a folder and name the marker.
- A link, or a file whose committed bytes the consumer's git settings would rewrite (a source blob holding CRLF), is refused by name.
- Author guidance: give test files a distinctive name (`test_refunds_anchor.py`), and leave `specs/` out of whole-project scans. Both were hit in the experiments: pytest stops on two files both called `test_refunds.py` ("import file mismatch"), and a scan for `eval(` found itself.

## 2. In the consumer

`purlin:anchor add` and `sync` copy the folder, byte for byte, to `specs/_anchors/<name>/`. It is tracked. Reasons against running from an outside checkout: a build machine would need access to the private repository, the tests would show in no diff, and the `tests` fingerprint, which covers tracked files, would not see them.

`sync` writes one more line beside `> Pinned:`:

    > Pinned-Content: <sha256>

It covers the anchor's own text (tracking lines and `> Note:` aside) and one `<path> <git blob id>` line per copied file. It therefore also catches a reworded rule, which nothing catches offline today.

- Offline check at status, test, drift and sign-off: hash the copy, compare with the line. No network.
- True check at `purlin:anchor sync --check` and `purlin:sign`: fetch the pinned commit by its sha into `.purlin/runtime/anchors/`, compare blob ids with `git ls-tree -r`. This catches an edit that also rewrote the line. A fetch by sha worked from a local repository; the trial checks it on GitHub, with a full clone as the fallback.
- What it reads as: `refunds: anchor changed here. test_refunds_anchor.py is not as its source holds it at d8d4a92. Run purlin:anchor sync refunds.` Every rule of that anchor reads `not run`, whatever the evidence holds, `purlin:test` exits 1, and `purlin:sign` refuses. One new kind in `Left to do`, `anchor_changed`.
- `sync` with a current pin puts changed or missing files back and names them. It also removes files the source dropped. Today it stops at "the pin is current"; that early return moves below the content check. When the source has also moved on, sync advances the pin; `git restore` puts back an edit without moving it.
- `--name other`: inside `specs/_anchors/other/`, a marker naming the source file's own name is read as `other`.
- `specs/_anchors/<name>/` is skipped when specs are scanned, so a README.md in it is no spec.
- Files the consumer's `.gitignore` would drop are named by `sync`, with `git add -f`.
- No read-only file bits: git does not carry them and Windows treats them differently.
- Formatters and linters must leave the folder alone. The changed line says which file.

## 3. How a test finds the consumer's code

| Ecosystem | Who writes the glue | The glue |
|---|---|---|
| array-api-tests | consumer | one environment variable naming the module |
| OCI distribution conformance | consumer | environment variables with the address |
| Protobuf conformance | consumer | one program over stdin and stdout, any language |
| Reactive Streams TCK | consumer | a subclass with factory methods; tests stay the TCK's |
| Pact | provider | setup of the states the contract names |
| Web Platform Tests | vendor | none for the test itself: a public interface, the browser |

Common point: the suite owns every assertion; the consumer owns one small named seam. Three shapes, lightest first:

1. **Nothing.** The test reads the project's files. This is most anchors in use today.
2. **An environment variable**, for a URL or a command, set in the `run` line of the consumer's `tests` entry. That works today. It suits an anchor whose consumers use several languages.
3. **An adapter file**, named by `> Adapter:`.

Purlin fixes no protocol. It does three things: says when the adapter is missing (`refunds: adapter to write. It needs tests/refunds_adapter.py, a program that ... Run purlin:build refunds.`), names it when it changed under an unchanged rule, and records it in the package. The run sets one variable, `PURLIN_PROJECT`, the project folder, which a test reads with `.` as its default: with a suite `cwd` at the git top the working folder is not the project.

If no `tests` entry matches the copied files, `add` prints the entry to add, from `supported_frameworks.md`. A C# consumer adds one `Compile Include` line for the folder or the folder carries its own test project. Go found the folder with `go test ./...`.

The adapter is where trust is thinnest: a dishonest one returns canned answers. So is the consumer's test configuration: a six-line root `conftest.py` turned a failing anchor test into a pass in the experiment. Neither can be prevented. The adapter is shown. The configuration is an ordinary tracked file, and the docs say so.

## 4. Records

**Evidence: no change.** An entry already names `specs/_anchors/refunds/test_refunds_anchor.py::<test>`, and an anchor's `code` and `tests` parts cover every tracked file. Whether the copy is the anchor's own is worked out from the committed files when read, so an old result cannot vouch for an edited test.

**Package:** the feature entry of a remote anchor gains an optional `remote`:

    "remote": {
      "source": "https://github.com/acme/policies.git",   (user and password taken out)
      "path": "anchors/refunds.md",
      "pinned": "<40 hex>",
      "tests": "anchors/refunds",
      "files": [{"path": "test_refunds_anchor.py", "blob": "<git blob id>"}],
      "adapter": {"path": "tests/refunds_adapter.py", "blob": "...", "changed_by": "...", "changed_commit": "...", "changed_co_authors": []},
      "run": ["python3 -m pytest {files} --junitxml={report}"]
    }

Today the package does not even name an anchor's source or pin. `tests` is null where the anchor carries none or they are not pulled. Each result already names its test file, which is or is not in `files`.

**Sign-off:** `shown.anchors`, optional: `{anchor, pinned, compared: true|false}`. It lives here because the same commit must always give the same package bytes, and this depends on the network.

**An auditor verifies:** `purlin:sign --check <package>`; then in the anchor repository `git ls-tree -r <pinned> anchors/refunds` shows the same ids as `files`; then the rule's result names a test in one of those files and holds what the test tool reported.

| File | Now | After | Older reader |
|---|---|---|---|
| anchor_format | 12 | 13 | ignores the new lines (checked) |
| marker_format | 8 | 9 | the copied files are ordinary marked tests (checked) |
| package_format | 21 | 22 | schema stays `purlin-package/5`; 0.10.4's check accepted a package with `remote` in a feature entry (checked) |
| signature_format | 20 | 21 | schema stays; the older reader does not look inside `shown` |
| spec_format | n | n+1 | for the one-line rule, not for this |
| evidence_format | 21 | 21 | nothing new |

## 5. The project's own tests for the same rule

Allowed, and additive. A rule passes when every tied test passes, as today. New: where the copied folder holds a test for the rule, that test must be among them; the project's own can make the rule fail and never make it pass alone. A rule the folder holds no test for is proven by the project, as today.

## 6. Compatibility

See the report's matrix. Two rules for an anchor repository that adopts:

- **Keep every existing PROOF line.** Folding `PROOF-1` into its rule breaks each consumer's `refunds PROOF-1` marker: "names it, and no spec has it", in old and new versions alike. The one-line form is for new rules.
- Add the folder and the `> Tests:` line in one commit. Nothing else.

A 0.10.x sync over a copy 0.11 wrote drops `> Pinned-Content:`, moves the pin and leaves the folder as it was. 0.11 reads `> Tests:` without that line as "tests not pulled at this pin. Run purlin:anchor sync refunds." The project's own tests keep proving the rule until then.

Nested projects: the root pulls, the root's tests run, `PURLIN_PARTS` works as before. On the current branch, with the folder copied by hand, a child's `purlin:test --all` ran the copied tests over the child and reported the violation planted there. The adapter is a file of the project that holds the anchor.

## 7. Smallest version

In: the two author lines, the copy, `> Pinned-Content:`, the two checks, required anchor test, `PURLIN_PROJECT`, package and sign-off fields, docs and skill text.

Out: any new command; a manifest; a protocol for adapters; signed anchor commits; running in a container; tests the builder cannot read; pulling the test tool's own dependencies; planted bugs for anchors; choosing a branch or tag at the source.

The audit: `ai_audit` shows the model an anchor's tests as today, plus the adapter's text. A weak finding on a test the project cannot change is a matter for the anchor's owners: the line names the source and is not counted as work in this project.

## 8. The fixture and the trial

Private repository `purlin-fixtures-anchor`:

    README.md
    anchors/refunds.md
    anchors/refunds/test_refunds_anchor.py   RULE-1 behaviour through the adapter; RULE-2 whole-project scan;
                                             RULE-3 has two PROOF lines, one skipping with "nothing to check:"
    anchors/refunds/cases.json               a helper with no marker
    sample/good/  sample/bad/                the anchor's tests must pass on one and fail on the other

Three commits: v1, the anchor in the old form with no tests; v2, adds `> Tests:`, `> Adapter:` and the folder; v3, rewords RULE-1 and changes its test. The source is always read at its head, so the trial pushes v1, v2 and v3 in turn.

Trial, in a throwaway consumer:
1. v1 on 0.10.4: add, write own test, pass. Open with 0.11: same result, no new work.
2. Push v2. 0.10.4 syncs: still passes with its own test. 0.11 syncs: folder arrives, adapter named as missing, written, passes.
3. Break the code: the anchor's test fails. Repair.
4. Edit the test: status, test and sign-off all say so. Edit it and rewrite `> Pinned-Content:`: `sync --check` and `purlin:sign` still say so. Edit a helper; reword a rule; delete a file: same. `sync` puts them back.
5. Edit only the adapter: named in status and drift.
6. Push v3: "pin behind"; sync shows the rule and files moved; run.
7. Root plus child: the child's run proves its part; a violation in the child fails there.
8. Windows runner with `core.autocrlf=true`: reads unchanged, passes.
9. Sign; a second person with the package and the anchor repository alone does the three checks. 0.10.4 checks the package. Sign again with the source unreachable: says not compared.

The same steps run in the suite against a local bare repository, so no regression test needs the network or a token.

## 9. Size and order

Code: `scripts/anchor/upstream.py` (copy, record, compare), `specs.py`, `markers.py`, `states.py`, `status.py`, `payload.py`, `notices.py`, `drift.py`, `purlin_run.py`, `ai_audit.py`, `sign.py`, `scripts/export/package.py`. An estimate, not a measurement: 450 to 600 lines, 20 to 25 tests.
Text: four format files, `skills/anchor`, `skills/build`, `skills/sign`, `evidence_and_signoff.md`, `spec_quality_guide.md`, `review_criteria.md`, `glossary.md`, `docs/specs-and-anchors.md`, `docs/sign-off.md`, `docs/working-together.md`.

Rules, 8:
1. (upstream) `add` and `sync` copy the folder the anchor names, each file's git id equal to the source's at the pin, and nothing outside `specs/_anchors/<name>/` and the anchor file is written.
2. (upstream) `sync` puts back a changed, missing or added file, and `--check` names it even where `> Pinned-Content:` was rewritten to match.
3. (states) No rule of an anchor whose copy differs from its record reads passed.
4. (states) Where the anchor carries a test for a rule, the rule passes only with that test passing.
5. (sign) No sign-off is written over an anchor that differs from its source at the pin; one whose source could not be read says so in the sign-off.
6. (package) A remote anchor's entry names its source, pin, each test file with its git id, and the adapter.
7. (specs) An anchor written in the old form, and a copy an older version pulled, give the results they gave before.
8. (run) The anchor's tests get the project's folder in `PURLIN_PROJECT`.

Order: the one-line rule in the parser; upstream copy and record; states and status; sign and package; nested, rename and old-version cases; words and docs; the private repository and the trial; the Windows run.
