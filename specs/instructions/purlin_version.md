# Feature: purlin_version

> Description: The version string lives in one file, `VERSION` at the project
>   root. Everything else either reads it at run time or is written from it by
>   `dev/bump_version.sh`, and `bash dev/bump_version.sh --check` is the check
>   that fails when a derived location disagrees, so the version a user installs
>   and the one Purlin reports are the same.
> Scope: VERSION, .claude-plugin/plugin.json, scripts/mcp/purlin/__init__.py, scripts/mcp/purlin/server.py, scripts/init/scaffold.py
> Stack: python/stdlib
> Highest-Rule: 17
> Highest-Proof: 41

## Rules

- RULE-2: The `purlin` package reads the version out of the `VERSION` file at import time and assigns it to `PURLIN_VERSION`, and the server reports that value rather than a literal of its own

## Proof

- PROOF-2 (RULE-2): A copy of the package sits in a temporary project whose `VERSION` file reads `9.8.7`. Loaded there in a fresh process, the package reports `9.8.7` and its server reports `9.8.7`, where a number written into either would read this checkout's release instead
- PROOF-16 (RULE-2): A client starts the server of a copied package beside a `VERSION` file reading `9.8.7` and sends the opening handshake; the answer names the server `purlin` at version `9.8.7`
