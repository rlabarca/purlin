# Feature: purlin_version

> Description: The version string lives in one file, `VERSION` at the project
>   root. Everything else either reads it at run time or is written from it by
>   `dev/bump_version.sh`, and `bash dev/bump_version.sh --check` is the check
>   that fails when a derived location disagrees, so the version a user installs
>   and the one Purlin reports are the same.
> Scope: VERSION, .claude-plugin/plugin.json, .claude-plugin/marketplace.json, .purlin/config.json, scripts/mcp/purlin/__init__.py, scripts/mcp/purlin/server.py, dev/bump_version.sh, scripts/init/scaffold.py, docs/running-and-evidence.md
> Stack: python/stdlib for the reader, bash for the propagation script, json for the derived locations
> Highest-Rule: 17
> Highest-Proof: 41

## Rules

- RULE-1: A `VERSION` file at the project root holds one semver string and nothing else
- RULE-2: The `purlin` package reads the version out of the `VERSION` file at import time and assigns it to `PURLIN_VERSION`, and the server reports that value rather than a literal of its own
- RULE-3: A project `purlin:init` sets up is stamped with `VERSION`
- RULE-5: The `version` field of `.claude-plugin/plugin.json`, which is what the plugin loader reports and what a consumer installs against, equals the `VERSION` file
- RULE-6: Where `.purlin/config.json` exists, because the repository is itself a Purlin project, its `version` field equals the `VERSION` file: the project's own stamp never lags the framework it ships
- RULE-12: `dev/bump_version.sh <semver>` writes the `VERSION` file and sets the version in every derived location: the `version` field of the two JSON files, and the tag `signed/<version>` the example on `docs/running-and-evidence.md` clones at
- RULE-14: `dev/bump_version.sh --check` exits non-zero naming each location that disagrees while still reporting the ones that match
- RULE-16: The plugin's marketplace manifest, `.claude-plugin/marketplace.json`, is named `purlin` and lists one plugin, `purlin`, whose source is the repository root
- RULE-17: The dashboard, the project nested at `scripts/report/`, follows the repository's version: its `VERSION` file and the `version` field of its `.purlin/config.json` equal the `VERSION` file at the root, `dev/bump_version.sh <semver>` writes both, and `--check` names either when it disagrees

## Proof

- PROOF-1 (RULE-1): The `VERSION` file at the project root is read; with whitespace at either end set aside, it holds exactly three whole numbers joined by dots, such as `0.10.0`, and nothing else
- PROOF-14 (RULE-1): Read the same way, a `VERSION` file holding `v0.10.0` fails: the letter before the numbers is not part of a version
- PROOF-2 (RULE-2): A copy of the package sits in a temporary project whose `VERSION` file reads `9.8.7`. Loaded there in a fresh process, the package reports `9.8.7` and its server reports `9.8.7`, where a number written into either would read this checkout's release instead
- PROOF-16 (RULE-2): A client starts the server of a copied package beside a `VERSION` file reading `9.8.7` and sends the opening handshake; the answer names the server `purlin` at version `9.8.7`
- PROOF-21 (RULE-3): Setup, `purlin:init`, is run with `--yes` in a new git repository holding no files; it exits 0, and the new project's `.purlin/config.json` carries a `version` key reading exactly what this checkout's `VERSION` file reads
- PROOF-5 (RULE-5): The plugin manifest a consumer installs against, `.claude-plugin/plugin.json`, carries a `version` key whose value is exactly what the `VERSION` file reads
- PROOF-6 (RULE-6): This repository's own settings file, `.purlin/config.json`, carries a `version` key whose value is exactly what the `VERSION` file reads
- PROOF-7 (RULE-12): A temporary project holds its own copy of the bump script, a `VERSION` file, `.claude-plugin/plugin.json` and `.purlin/config.json`, all at `1.2.3`. The script run with `9.8.7` exits 0, and the `VERSION` file and both JSON files then read `9.8.7`
- PROOF-29 (RULE-14): In a temporary project with its own copy of the bump script, its `VERSION` file at `9.8.7` and `.purlin/config.json` at `1.2.3`, `--check` exits 1; its line for `.purlin/config.json` reads `DRIFT 1.2.3 (expected 9.8.7)`, and its line for `.claude-plugin/plugin.json` reads `ok 9.8.7`
- PROOF-38 (RULE-16): The plugin's marketplace manifest reads the name `purlin` and holds one plugin entry, named `purlin`, whose source is `./`, the repository root
- PROOF-39 (RULE-12): A temporary project at `1.2.3` also holds `docs/running-and-evidence.md` with a `git clone --branch signed/1.2.3`. The script run with `9.8.7` leaves the page reading `signed/9.8.7` and otherwise unchanged; with the page set back to `signed/1.2.3`, `--check` exits 1 and its line for the page reads `DRIFT 1.2.3 (expected 9.8.7)`
- PROOF-40 (RULE-17): The dashboard's `scripts/report/VERSION`, with whitespace at either end set aside, and the `version` key of `scripts/report/.purlin/config.json` each read exactly what the root's `VERSION` file reads
- PROOF-41 (RULE-17): A temporary project at `1.2.3` also holds `scripts/report/VERSION` reading `1.2.3` and `scripts/report/.purlin/config.json` at `1.2.3`. The script run with `9.8.7` leaves the file reading `9.8.7` and a newline and the config's `version` reading `9.8.7`; with the file set back to `1.2.3`, `--check` exits 1, its line for `scripts/report/VERSION` reads `DRIFT 1.2.3 (expected 9.8.7)` and its line for `scripts/report/.purlin/config.json` reads `ok 9.8.7`
