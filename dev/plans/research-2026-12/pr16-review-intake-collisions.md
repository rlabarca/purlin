# Review of PR 16: report intake, number collisions, docs

CONFIRMED means I reproduced it in a throwaway repo. READ means I only read the code. The PR checkout is unchanged.

## Blocking

**1. `scripts/mcp/purlin/links.py:130`: `--links --against` in a pre-commit hook corrupts the user's commit. CONFIRMED**
- `_at_base` runs `git worktree add` with the hook's environment. Git sets an absolute `GIT_INDEX_FILE` for `git commit -a`, and for any commit in a linked worktree. The base checkout then overwrites the index being committed.
- **Main checkout:** the branch adds `code.py`, then `git commit -am "edit code"` with the check in `pre-commit`. The commit deletes `code.py`, and the file is left untracked.
- **Linked worktree:** a staged new file was left out of its commit.
- The check printed "no problems" both times. `docs/monorepos.md:843` says to add this command "to your own hook or check". A pre-push hook left the commit and tree intact.
- **Fix:** strip `GIT_INDEX_FILE`, `GIT_DIR`, `GIT_WORK_TREE` and similar from the environment of every git call on the base tree, `check(folder)` included. Or read the base with `git archive`/`cat-file`. Add a hook test; there is none.

**2. `scripts/run/intake.py` `record`: nothing binds a report to the code. CONFIRMED**
- The section stamps today's `HEAD` and fingerprint on whatever the file says. Report time, commit and origin are never checked.
- **Scenario:** pytest passes and writes `out/r.xml`. I then broke the source, added `assert False` to the test file and committed. `--from-report out/r.xml --commit` recorded 3 passes, `dirty` false. `purlin:test --all --commit` then "carried 1 forward", ran nothing, and printed `Tests: met` and the offer to sign.
- A report from another checkout or written by hand takes the same path. The sha256 only identifies the file. The binding is the operator's word.
- `references/evidence_and_signoff.md:190` says "There is no way to record a report against another commit". That is false.
- **Fix:** refuse, or record as not signable, a report older than the HEAD commit or than any file in the feature's fingerprint. State in the docs that this check is weak. Consider having `--all` rerun sections that carry `reports`.

**3. `skills/spec/SKILL.md:261`: `--against origin/main` is hard-coded. CONFIRMED for no remote**
- With no remote it prints `origin/main: not found. Run git fetch.` and exits 1. The skill then says **Stop and ask**, so a solo developer is stopped at every spec commit and every build commit.
- A `master` or `trunk` repo hits the same path unless the agent acts on "naming the default branch". The skill's own proof (`skill_spec` PROOF-68) requires the literal `origin/main`.
- **Fix:** let the script resolve it with `drift.default_branch()`, and exit 0 silently when there is none.

**4. `scripts/spec/renumber.py:547` and `_comments`: rules move but their test markers stay. CONFIRMED**
- **Uncommitted tests, the normal `purlin:build` state:** the spec is rewritten to `PROOF-3`, the marker still says `PROOF-2`, exit 1. A second run says "Nothing to renumber" and exits 0.
- **Committed marker, proof reworded later:** `then != text` skips it silently and exits 0.
- After merging the default branch, the leftover marker names the other branch's `PROOF-2`, so its passing test counts for the wrong proof (this last step READ).
- `docs/working-together.md:81` promises the move happens "with its test comments, without asking".
- **Fix:** an uncommitted marker on a number absent from the merge base belongs to this branch, so move it. For committed markers, compare authorship against the merge base, not exact text. Never exit 0 with an unmoved marker.

## High

**5. `collisions.py` `collisions`: a branch's own squash-merged number counts as taken. CONFIRMED**
- The branch adds `RULE-2: A` and is squash-merged. The branch then rewords it to `A better`. The unattended run makes it `RULE-3`, exit 0.
- `PROOF-2 (RULE-2)` stays, because that line is already on main, so it now names a rule the spec lacks.
- Rewording on main after the merge, and stacked branches, should do the same (READ).
- **Fix:** if the ref's history ever held this branch's earlier text under that number, treat it as the same rule. At minimum, refuse a move that leaves a proof naming a missing rule.

**6. `intake.py` `record` with `keep_stale`: a dirty run becomes clean. CONFIRMED**
- Run `purlin:test` with an uncommitted edit outside the feature's scope (`conftest.py`): `dirty` true. Revert it, then record a report covering one proof. The section becomes `dirty` false with the other two proofs carried from the dirty run. `--all --commit` then reports `Tests: met`.
- **Fix:** do not carry from a dirty section, or keep `dirty` per entry.

**7. `renumber.py:760`: `--all` is far too slow to run before every commit. CONFIRMED**
- 45 s wall on Purlin itself (45 specs) with nothing to renumber; one spec takes 1.1 s. Each spec repeats the marker scan and the blame pass.
- **Fix:** scan once and share it. Skip specs unchanged since the merge base.

**8. `skills/spec/SKILL.md:186`: `timeout` is not on stock macOS. CONFIRMED on this machine (`timeout not found`)**
- The fetch never runs and the skill says to go on, so `--next` uses stale refs. `dev/test_skill_spec.py:86` only checks that the text is present.
- **Fix:** fetch inside `renumber.py --next` using a subprocess timeout.

**9. `links.py:142`: `git worktree prune` removes other worktrees' metadata. CONFIRMED**
- With another worktree's folder temporarily away (unmounted disk, moved), one `--links --against` deleted its registration. Once restored it gave `fatal: not a git repository`.
- **Fix:** drop the prune and remove only the worktree this call created.

## Medium

**10. `intake.py:183`: an unreadable report in a folder is skipped silently. CONFIRMED**
- A truncated `b.xml` holding a failure was ignored, and the proof kept its old pass with exit 0. Subfolders are not searched either.
- **Fix:** name every `.xml`, `.trx` or `.json` that fails to parse, and exit 1.

**11. `renumber.py` `_moves` breaks RULE-20 (`specs/spec/renumber.md:38`). CONFIRMED**
- A number already written twice on `main` is renumbered on an unrelated branch by `--all --against main --yes`. The rule allows only lines this branch added.
- **Fix:** with `--against`, skip duplicates the merge base already held.

**12. `intake.py` `sniff`: valid reports are rejected. CONFIRMED**
- One plain line (`FAIL b [build failed]`) in a `go test -json` stream rejects the file, though `read_gotest` tolerates it. UTF-16 XML is rejected too.
- **Fix:** accept a stream with any `Action` line, and parse XML from bytes.

**13. `links.py` `_at_base`: cost and silent fallback. READ**
- It checks out the whole tree even with no problems to compare. If the checkout fails or passes 60 s, the entire old backlog counts as this branch's, with no message.
- "Writes nothing" is untrue here: it writes `.git/worktrees`, and a kill leaves that behind.
- **Fix:** return early on no problems, and say when the base could not be read.

**14. `references/evidence_and_signoff.md:187`: contradicts the other docs. READ**
- It says a kept result reads `not run` once stale. RULE-5, `docs/running-and-evidence.md` and the code say `out of date`.

## Tests weaker than their claims (READ)

- `links` PROOF-11 ("writes nothing") never uses `--against`, the only path that writes. It checks only `git status`.
- `renumber` PROOF-25 and PROOF-30 cover only committed markers with unchanged wording, which is why finding 4 passes.
- `renumber` PROOF-30 has no pre-existing duplicate, so RULE-20's "only" is untested.
- `report_intake` has no proof with a stale report or a dirty previous section.
- `skill_spec` PROOF-68 checks a string, not behaviour without a remote.

## Looked for and found sound

- Duplicate cases, one pass and one fail, read `fail`. A parametrized test with one skipped case reads `missing`.
- A proof with two tests and only one reported does not pass.
- An entity bomb and an external entity are both rejected.
- A rerun of `renumber` after a move is stable. Detached HEAD with nothing to move exits 0.
- An old backlog is discounted correctly from a linked-worktree pre-push hook.
- The new flags shown in the docs match the argument parsers (READ).