#!/usr/bin/env bash
# Run the Purlin dev tests and print a summary. The shell suites run first,
# then one pytest session over every dev/test_*.py; pooling the pytest files
# is a speed choice, not a correctness one. This is the maintainer's sweep; the
# evidence path is `purlin_run.py`, which runs the suites `.purlin/config.json`
# names.
#
# `--fast` holds out the shell suites and the dashboard's browser suites
# (scripts/report/tests/). `--held` runs what `--fast` holds out, alone.
#
# `--part N/M` runs the Nth of M parts of the pytest files, dealt by size, and
# nothing else: all M parts and `--held` together are the whole sweep. This is
# how `.github/workflows/tests.yml` splits it over several machines.
#
# dev/test_install.py is held out of both: it installs the plugin with the real
# `claude` program and sends one prompt to a model. `--install` runs it, alone.
set -euo pipefail

USAGE="usage: $0 [--fast | --held | --part N/M | --install]"
MODE=all
PART=1
PARTS=1
case "${1:-}" in
  "") ;;
  --fast) MODE=fast ;;
  --held) MODE=held ;;
  --install) MODE=install ;;
  --part)
    MODE=part
    if ! [[ "${2:-}" =~ ^[1-9][0-9]*/[1-9][0-9]*$ ]]; then
      echo "$USAGE" >&2; exit 2
    fi
    PART="${2%%/*}"
    PARTS="${2##*/}"
    if [[ $PART -gt $PARTS ]]; then echo "$USAGE" >&2; exit 2; fi
    shift ;;
  *) echo "$USAGE" >&2; exit 2 ;;
esac
if [[ $# -gt 1 ]]; then echo "$USAGE" >&2; exit 2; fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
# The shell suites call python3 by name; put the repository venv first so
# that name carries pytest.
if [[ -x "$ROOT/.venv/bin/python3" ]]; then export PATH="$ROOT/.venv/bin:$PATH"; fi
cd "$ROOT"

PASS=0; FAIL=0

run_suite() {
  local name="$1"
  shift
  printf '\n━━━ %s ━━━\n' "$name"
  if "$@"; then
    echo ">>> $name: PASSED"
    PASS=$((PASS + 1))
  else
    echo ">>> $name: FAILED"
    FAIL=$((FAIL + 1))
  fi
}

# ── Shell suites first ───────────────────────────────────────────────
# Held out by `--fast`: these invocations are most of the sweep's wall clock.
if [[ $MODE == install ]]; then
  run_suite "The install the docs give" pytest "$SCRIPT_DIR/test_install.py" -v -rs
  printf '\n━━━━━━━━━━━━━━━━━━━━━━━━━\nSuites: %d passed, %d failed\n━━━━━━━━━━━━━━━━━━━━━━━━━\n' "$PASS" "$FAIL"
  if [[ $FAIL -eq 0 ]]; then exit 0; else exit 1; fi
fi

if [[ $MODE == all || $MODE == held ]]; then
# The dog-food external reference repo; idempotent, creates it once.
bash "$SCRIPT_DIR/setup-external-refs.sh"
run_suite "E2E External Refs" bash "$SCRIPT_DIR/test_e2e_external_refs.sh"
run_suite "E2E Anchor Rules" bash "$SCRIPT_DIR/test_e2e_anchor_rules.sh"
run_suite "E2E Anchor Authority" bash "$SCRIPT_DIR/test_e2e_anchor_authority.sh"
else
  echo "--$MODE: skipping the shell suites"
fi

# ── All pytest tests in a single session ─────────────────────────────
# One session for speed. Correctness does not depend on it.
# Every dev/test_*.py, found rather than listed, so a new test file joins the
# sweep. test_install.py runs under `--install` alone. Dealt from the largest
# down, each to the part with the least so far.
PYTEST_FILES=()
while read -r name; do
  PYTEST_FILES+=("$SCRIPT_DIR/$name")
done < <(cd "$SCRIPT_DIR" && wc -c test_*.py | sort -k1,1nr -k2 |
  awk -v part="$PART" -v parts="$PARTS" '
    $2 == "total" || $2 == "test_install.py" { next }
    { least = 1
      for (i = 2; i <= parts; i++) if (sum[i] < sum[least]) least = i
      sum[least] += $1
      if (least == part) print $2 }' | sort)
if [[ $MODE != held ]]; then
  run_suite "All Pytest Tests" pytest "${PYTEST_FILES[@]}" -v -rs
fi

# ── The dashboard, a project of its own at scripts/report/ ───────────
# Its suites drive a headless browser and add roughly 80s. They run from its
# own folder, as its tests setting runs them. --fast and --part hold them out.
if [[ $MODE == all || $MODE == held ]]; then
  run_suite "Dashboard (scripts/report)" \
    bash -c 'cd "$1/scripts/report" && python3 -m pytest -v -rs -p no:cacheprovider tests/' _ "$ROOT"
else
  echo "--$MODE: skipping the dashboard's browser suites (scripts/report/tests/)"
fi

printf '\n━━━━━━━━━━━━━━━━━━━━━━━━━\nSuites: %d passed, %d failed\n━━━━━━━━━━━━━━━━━━━━━━━━━\n' "$PASS" "$FAIL"
[[ $FAIL -eq 0 ]]
