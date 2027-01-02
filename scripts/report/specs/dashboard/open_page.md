# Feature: open_page

> Description: The opener `purlin:status --open` runs once the status has written the
>   dashboard page: it hands `purlin-report.html` to the default browser by its `file:`
>   address, on Windows, macOS and Linux alike. Where no browser can be reached, as on a
>   CI runner or over SSH, it prints the page's path instead and fails nothing.
> Scope: open_page.py
> Stack: python/stdlib, webbrowser, pathlib
> Highest-Rule: 4
> Highest-Proof: 5

## Rules

- RULE-1: The opener hands the project's `purlin-report.html` to the default browser and prints `Opened <path> in the default browser.`, `<path>` the page's absolute path, and exits 0

## Proof

- PROOF-1 (RULE-1): A project holding its page runs the opener with a browser that reports it opened the address; the browser is given exactly one address, the opener prints `Opened <path> in the default browser.` and exits 0
