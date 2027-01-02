# Feature: specs

> Description: One walk of `specs/` turns every spec file into a feature
>   dictionary. This is where the rule text, the `@manual` and `@slow` tags, the `@env`
>   operating system, the anchor source and pin, and the two text hashes an
>   audit entry binds are all read. Every other surface reads what this module
>   returns rather than the markdown.
> Scope: scripts/mcp/purlin/specs.py, scripts/mcp/purlin/collisions.py
> Stack: python/stdlib, re, hashlib
> Highest-Rule: 28
> Highest-Proof: 61

## Rules

- RULE-22: The tags and fields 0.9.5 wrote that the format does not carry (a bare `@windows`, a stamped `@manual(...)`, `> Visual-Reference:` and `> Visual-Hash:`) are ignored rather than refused, a stamped `@manual(...)` still reading as `@manual`, and the status carries one warning naming those the update changes, how many specs carry them, the first of those files, and `purlin:init --update`
- RULE-9: A `> Source:` value is read two ways: a git URL followed by a path in that repository gives the two separately, and anything else comes back whole as the source rather than split on its first word
- RULE-10: A `> Path:` line supplies the path in the source repository when `> Source:` carries the URL alone
- RULE-11: A spec is an anchor when its path lies under an `_anchors/` directory or its first line opens `# Anchor:`, and an anchor carries its `> Source:` and its `> Pinned:` sha
- RULE-17: The rule and proof text hashes normalise runs of whitespace to one space, so reflowing a line returns the hash it already had
- RULE-20: A spec that cannot be read as UTF-8 text is never left out in silence: it is named as one to repair, each rule still legible in it reads `failed`, and the rest of the scan still answers
- RULE-23: A feature's `> Scope:` entry reaching into another project is warned of, naming the entry and that project, and the fingerprint leaves it out: an entry from the project folder whose path lies in a descendant's folder, and an entry written from the git top folder, `/<path>`, whose nearest project is a sibling, a sibling's descendant or this project's own descendant; a `/<path>` entry in no project, or in this project's or an ancestor's own files, is no mistake
- RULE-24: A folder under `specs/` holding `.purlin/config.json` is another project, and none of its specs is read as the parent's
- RULE-25: On a branch, the status names each rule or proof number the branch added since its merge base with the branch it joins, the `base` setting or else the default branch, that that branch holds with other text, `<spec> <id>: number taken on <ref>. Run purlin:spec <spec>.`, or has retired, `<spec> <id>: number retired on <ref>. Run purlin:spec <spec>.`; with no such branch, on that branch's commit, or with no merge base it names nothing
- RULE-26: That comparison reads git's objects alone: it fetches nothing and makes no network call
- RULE-27: Where `base` names a ref this clone lacks, the status prints `<base>: not found. Run git fetch.` among its warnings and compares no number
- RULE-28: A number is not taken where the ref, since the merge base, has held under that number a text this branch has held under it since then: the two are one rule or proof, reworded on one side

## Proof

- PROOF-24 (RULE-22): A spec's proof line reads `Look at it @manual(a@b.c, 2026-03-31, abc1234)`; the spec is read rather than refused, the proof's text is `Look at it`, the proof is manual, and the spec's unknown tags are exactly `@manual(...)`
- PROOF-25 (RULE-22): A spec carrying `> Visual-Reference: ./mock.png` and the one rule `It renders` is read rather than refused, with exactly that rule, and its unknown tags are exactly `> Visual-Reference:`
- PROOF-9 (RULE-22): A project holds `specs/auth/login.md`, whose proof ends with a bare `@windows`, and `specs/auth/mockup.md`, whose proof ends `@manual(a@b.c, 2026-03-31, abc1234)`; the status report carries exactly two warnings, `mockup PROOF-1 (RULE-1): tag not read. @manual takes nothing in brackets. It is read as @manual. Run purlin:spec mockup.` and `@windows: tag not read. Found in specs/auth/login.md. Run purlin:init --update.`
- PROOF-10 (RULE-9): An anchor carrying `> Source: https://github.com/acme/p.git specs/no_eval.md` is read with the source `https://github.com/acme/p.git` and the path `specs/no_eval.md`
- PROOF-31 (RULE-9): An anchor carrying `> Source: --upload-pack=touch x specs/a.md`, whose first word is not a git URL, is read with the source `--upload-pack=touch x specs/a.md` whole and no path, rather than split on a space
- PROOF-11 (RULE-10): An anchor carrying `> Source: https://github.com/acme/p.git`, the URL alone, and `> Path: specs/no_eval.md` is read with the source `https://github.com/acme/p.git` and the path `specs/no_eval.md`
- PROOF-12 (RULE-11): The spec `specs/_anchors/policy.md`, opening `# Anchor: policy` and carrying `> Source: https://github.com/acme/p.git specs/no_eval.md` and `> Pinned: abc1234def`, is read as an anchor with the source `https://github.com/acme/p.git`, the path `specs/no_eval.md` and the pin `abc1234def`
- PROOF-33 (RULE-11): The spec `specs/_anchors/ruleset.md`, opening `# Feature: ruleset`, is read as an anchor, by its folder alone
- PROOF-34 (RULE-11): The spec `specs/schema/shared.md`, opening `# Anchor: shared`, is read as an anchor, by its first line alone
- PROOF-19 (RULE-17): The rule `Tokens expire after 24 hours`, written again broken across a line break after `expire`, gives the same rule text hash
- PROOF-17 (RULE-17): The rule `Tokens expire after 12 hours`, one word changed from `Tokens expire after 24 hours`, gives a different rule text hash
- PROOF-39 (RULE-20): Beside `login`, `latin.md` is written in Latin-1 and `wide.md` in UTF-16, each with one rule; the three are read, `RULE-1` of each of the two is broken with the reason `the spec is not UTF-8 text`, and the status line of each says to save it as UTF-8
- PROOF-61 (RULE-20): Beside `login`, `gone.md` is a link to no file; both are read, and `gone: spec to repair. Its file cannot be opened.` names it
- PROOF-44 (RULE-23): A root spec `reach` scoped to `components/a/src/alpha.py, src/integration.py` is warned of with exactly `reach: scope reaches into another project. components/a/src/alpha.py is in the project at components/a; its files are that project's. Run purlin:spec reach.`, and its scope reaches `src/integration.py` alone
- PROOF-45 (RULE-23): A spec of `components/a` scoped to `src/alpha.py, /components/b/src/**` is warned of naming `/components/b/src/**` and `components/b`, and a commit changing `components/b/src/beta.py` leaves its code part as it was
- PROOF-46 (RULE-23): In a repository whose top folder is no project, a spec of `components/a` scoped to `src/alpha.py, /libs/common/**` is not warned of, and `/libs/common/**` reaches `../../libs/common/util.py`
- PROOF-47 (RULE-24): `specs/vendor/lib/` holds `.purlin/config.json` and a spec `vendored`; the root reads no spec `vendored` and still reads `integration`
- PROOF-48 (RULE-25): In a clone of the `login` project, on `feature`, which added `RULE-3: B` while `origin/main`, fetched, added `RULE-3: A`, `purlin:status` prints `login RULE-3: number taken on origin/main. Run purlin:spec login.`, and a branch that added `RULE-3: A` too gets no such line
- PROOF-49 (RULE-25): In the `login` project with no remote, after a commit adding `RULE-3`, the status prints no such line
- PROOF-57 (RULE-25): In a repository with no remote, `main` added `RULE-3: A` and a worktree on `feature`, made before that, added `RULE-3: B`; the worktree's status prints `login RULE-3: number taken on main. Run purlin:spec login.` and `main`'s names no number
- PROOF-50 (RULE-26): Run under a `PATH` whose `git` logs each subcommand, the status of the branch of PROOF-48 logs no `fetch`, `ls-remote`, `pull` or `push`
- PROOF-51 (RULE-25): In a clone of the `login` project whose settings hold `"base": "origin/integration"`, on `feature`, which added `RULE-3: B` while `origin/integration`, fetched, added `RULE-3: A` and `origin/main` added nothing, the status prints `login RULE-3: number taken on origin/integration. Run purlin:spec login.`
- PROOF-52 (RULE-27): The `login` project with no remote and `"base": "origin/nope"` in its settings prints the line `origin/nope: not found. Run git fetch.`, and with `base` taken out the status names no ref
- PROOF-53 (RULE-28): `feature` adds `RULE-3: A` and `PROOF-3 (RULE-3): X`, is squash-merged into `origin/main`, then rewords its rule to `A better`; the status names no number taken
- PROOF-54 (RULE-28): `feature` adds `RULE-3: A`, is squash-merged, and `origin/main` then rewords the rule to `A better`; on `feature` the status names no number taken
- PROOF-55 (RULE-28): `second`, branched from `first`, which added `RULE-3: A`, rewords it to `A better` after `first` is squash-merged; on `second` the status names no number taken
- PROOF-56 (RULE-28): `feature` adds `RULE-3: B`, then rewords it to `B better`, and `origin/main` adds `RULE-3: A`; the status prints `login RULE-3: number taken on origin/main. Run purlin:spec login.`
