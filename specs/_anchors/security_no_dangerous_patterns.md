# Anchor: security_no_dangerous_patterns

> Type: security
> Description: The dangerous patterns no executable file under `scripts/` may carry, in
>   the form each language `scripts/` holds, Python, shell and JavaScript, spells them,
>   plus the argv hardening that keeps a repository-supplied string out of git's option
>   position. Its tests read every file under `scripts/`, where all of Purlin's executable
>   code lives, or, where a run sets `PURLIN_PARTS`, those in the folders it names.
> Highest-Rule: 9
> Highest-Proof: 94

## Rules

- RULE-1: No file under `scripts/` executes a string as code or as a command line, in the form its language spells it: `eval(` and `exec(` in Python; `eval` and backtick substitution in shell; `eval(`, `new Function(`, `execSync(` and `child_process.exec(` in JavaScript; and none starts a program through a shell or from one command string: no `shell=True` or `os.system(` in Python, no `shell: true` in JavaScript, and a program's arguments always given as a list
- RULE-4: No file under `scripts/` assigns a credential literal: no quoted value of one character or more is given to a name containing `password`, `secret`, `api_key` or `token`, in any casing, with `=`, or with `:` as a field in JavaScript, outside a file whose name begins `test_`
- RULE-6: No repository-supplied string reaches git in option position: `--end-of-options` precedes an anchor's `> Source:` address and every revision argument that comes from outside Purlin, such as a commit read from git or from a spec, and the fixed word `HEAD`, which Purlin writes itself, needs none
- RULE-8: A `> Source:` value that begins with `-` or names an `ext::` or `fd::` transport is refused before any subprocess starts, with the status line saying which
- RULE-9: Every Python call under `scripts/` that starts a program and reads its output as text names `encoding='utf-8'`, so what a program prints is read the same on Windows as on macOS and Linux

## Proof

- PROOF-1 (RULE-1): Every file under `scripts/` ending `.py`, `.sh` or `.js` is read with its comment-only lines set aside and checked for each form this rule names for its file type, as the proofs below find them; 0 are found
- PROOF-14 (RULE-1): A planted `.py` file holding `x = eval(src)` is found, and the finding names its file and the form `eval(`
- PROOF-22 (RULE-1): A planted `.py` file whose one line is the comment `# eval(src) is never called` is not counted
- PROOF-4 (RULE-4): Every file under `scripts/` ending `.py`, `.sh` or `.js`, other than one whose name begins `test_`, is read with its comment-only lines set aside and checked for a quoted value given to a credential name, as the proofs below find one; 0 are found
- PROOF-7 (RULE-4): A planted `.py` file holding `API_KEY = "abc"` is found, and the finding names its file and the name that matched, `API_KEY`
- PROOF-34 (RULE-4): A planted file named `test_a.py` holding `password = "x"` is not counted
- PROOF-9 (RULE-6): A project holds an anchor whose `> Source:` is a local repository holding one commit, and its status is read. `git ls-remote` is run on that repository at least once, and each time `--end-of-options` stands immediately before the repository's path
- PROOF-10 (RULE-6): A project on a branch whose two commits change a spec has its drift read. Drift hands git a commit in a `rev-list`, a `diff` and a `show`, and every git command carrying a commit, a range or a `<commit>:<path>` carries `--end-of-options` immediately before the first; the fixed word `HEAD` alone is not held to it
- PROOF-6 (RULE-8): A project holds one anchor, `evil_policy`, whose `> Source:` is `--upload-pack=/bin/echo /tmp/policy.git`, and its status is read. The status carries the line `evil_policy: anchor source refused. Its > Source: line begins with "-". Run purlin:spec evil_policy.`, and no command started while it is read carries the value
- PROOF-47 (RULE-8): A project holds one anchor, `ext_policy`, whose `> Source:` is `ext::sh -c "touch /tmp/purlin-pwned" /tmp/policy.git`, and its status is read. The status carries the line `ext_policy: anchor source refused. Its > Source: line names an ext:: transport. Run purlin:spec ext_policy.`, and no command started while it is read carries the value
- PROOF-48 (RULE-8): A project holds one anchor, `fd_policy`, whose `> Source:` is `fd::7/policy.git`, and its status is read. The status carries the line `fd_policy: anchor source refused. Its > Source: line names an fd:: transport. Run purlin:spec fd_policy.`, and no command started while it is read carries the value
- PROOF-92 (RULE-9): Every file under `scripts/` ending `.py` is read and each `subprocess.run`, `subprocess.Popen`, `subprocess.check_output` and `subprocess.call` given `text=True` or `universal_newlines=True` is checked for `encoding='utf-8'`; 0 lack it
- PROOF-93 (RULE-9): A planted `.py` file holding `subprocess.run(argv, capture_output=True, text=True)` is found, and the finding names its file and line
- PROOF-94 (RULE-9): A planted `.py` file holding `subprocess.run(argv, capture_output=True, text=True, encoding='utf-8')` is not counted
