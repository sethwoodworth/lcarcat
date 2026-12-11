#!/usr/bin/env bash
# Run the test suite, printing one line per test as it finishes.
#
# Usage: test/run_all.sh [options]
#   --kind unit|integration|capture  run one group (repeatable)
#   --only PATTERN                   run tests whose name contains PATTERN (glob ok)
#   --fail-fast                      stop at the first failure
#   --keep-alive                     like --fail-fast, and leave the failing kitty
#                                    session running so it can be inspected
#   --timeout SECONDS                per-test limit (default 300)
#   --list                           print test names and requirements, run nothing
#
# PASS  an assertion held            FAIL  non-zero exit or timeout
# RAN   a capture finished; nobody has looked at its screenshot
# SKIP  a requirement is missing on this machine
#
# A script declares what it needs, beyond the basics for its group, in a comment:
#   # requires: uv pyright-langserver nvim-plugin:baleia.nvim
# A plain word is a command on PATH. nvim-plugin:NAME is a lazy.nvim plugin.
#
# Tests run one at a time: they all share one kitty socket. Integration tests and
# captures load the DEPLOYED nvim modules, so run ./deploy.sh after editing.

set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO" || exit 2
HARNESS="$REPO/test/screenshot_harness.sh"
LOG_DIR="$REPO/test/screenshots/run_all"
export PATH="$HOME/.local/bin:$PATH"   # uv, and tools installed by `uv tool`

KINDS=""
ONLY=""
FAIL_FAST=0
KEEP_ALIVE=0
LIMIT=300
LIST=0

usage() { sed -n '2,/^set -uo/p' "${BASH_SOURCE[0]}" | sed -e '$d' -e 's/^# \{0,1\}//'; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --kind)       KINDS="$KINDS ${2:?--kind needs a value}"; shift ;;
    --only)       ONLY="${2:?--only needs a pattern}"; shift ;;
    --fail-fast)  FAIL_FAST=1 ;;
    --keep-alive) KEEP_ALIVE=1; FAIL_FAST=1 ;;
    --timeout)    LIMIT="${2:?--timeout needs seconds}"; shift ;;
    --list)       LIST=1 ;;
    -h|--help)    usage; exit 0 ;;
    *)            printf 'unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done
for kind in $KINDS; do
  case "$kind" in
    unit|integration|capture) ;;
    *) printf 'unknown kind: %s\n' "$kind" >&2; exit 2 ;;
  esac
done
KINDS="${KINDS:-unit integration capture}"

tests_of_kind() {
  case "$1" in
    unit)        ls test/unit/run_*.sh test/unit/*_test.py ;;
    integration) ls test/integration/*.sh ;;
    capture)     ls test/captures/*.sh ;;
  esac
}

test_name() {  # test/unit/run_parser_tests.sh -> unit/run_parser_tests
  local name="${1#test/}"
  printf '%s' "${name%.*}"
}

requirements() {  # kind file
  if [[ "$1" != unit ]]; then
    printf 'kitty nvim '
    [[ "$(uname)" == Linux ]] && printf 'sway grim '
  fi
  sed -n 's/^# requires: *//p' "$2" | tr '\n' ' '
}

missing_requirement() {  # prints the first unmet requirement, if any
  local need
  for need in "$@"; do
    case "$need" in
      nvim-plugin:*)
        [[ -d "${XDG_DATA_HOME:-$HOME/.local/share}/nvim/lazy/${need#*:}" ]] ||
          { printf 'nvim plugin %s not installed' "${need#*:}"; return; } ;;
      *)
        command -v "$need" >/dev/null 2>&1 || { printf '%s not found' "$need"; return; } ;;
    esac
  done
}

TIMEOUT_CMD="$(command -v timeout || command -v gtimeout || true)"

run_test() {  # file
  local limit=()
  [[ -n "$TIMEOUT_CMD" ]] && limit=("$TIMEOUT_CMD" --kill-after=10 "$LIMIT")
  case "$1" in
    test/unit/tab_bar_test.py)
      # Imports kitty internals, so it runs under kitty's own Python.
      ${limit[@]+"${limit[@]}"} kitty +runpy \
        "import runpy; runpy.run_path('$1', run_name='__main__')" ;;
    test/unit/dashboard_test.py)
      ${limit[@]+"${limit[@]}"} uv run --quiet \
        --with astropy --with pillow --with blessed python "$1" ;;
    *)
      ${limit[@]+"${limit[@]}"} bash "$1" ;;
  esac
}

teardown() { "$HARNESS" teardown >/dev/null 2>&1 || true; }

PASSED=0 RAN=0 SKIPPED=0 FAILED=0
FAILURES=""
CURRENT_KIND=""

summary() {
  printf '\n%d passed, %d ran (unchecked captures), %d skipped, %d failed in %ds\n' \
    "$PASSED" "$RAN" "$SKIPPED" "$FAILED" "$SECONDS"
  [[ -n "$FAILURES" ]] && printf 'failed:%s\n' "$FAILURES"
  [[ $LIST -eq 0 ]] && printf 'logs: %s\n' "$LOG_DIR"
}

interrupted() {
  printf '\ninterrupted\n'
  [[ -n "$CURRENT_KIND" && "$CURRENT_KIND" != unit ]] && teardown
  summary
  exit 130
}
trap interrupted INT TERM

if [[ $LIST -eq 0 ]]; then
  mkdir -p "$LOG_DIR"
  if [[ "$KINDS" != *unit* || "$KINDS" == *integration* || "$KINDS" == *capture* ]]; then
    for module in nvim/lua/lcars/*.lua; do
      if ! cmp -s "$module" "${XDG_CONFIG_HOME:-$HOME/.config}/$module"; then
        printf 'WARNING: deployed nvim modules differ from the repo (%s); run ./deploy.sh\n\n' "$module"
        break
      fi
    done
  fi
fi
[[ $KEEP_ALIVE -eq 1 ]] && export LCARCAT_KEEP_ALIVE=1

MATCHED=0
for kind in $KINDS; do
  for file in $(tests_of_kind "$kind"); do
    name="$(test_name "$file")"
    # shellcheck disable=SC2053  # ONLY is a glob on purpose
    [[ -z "$ONLY" || "$name" == *$ONLY* ]] || continue
    MATCHED=$((MATCHED + 1))
    CURRENT_KIND="$kind"
    needs="$(requirements "$kind" "$file")"

    if [[ $LIST -eq 1 ]]; then
      printf '%-45s %s\n' "$name" "$needs"
      continue
    fi

    # shellcheck disable=SC2086  # one word per requirement
    reason="$(missing_requirement $needs)"
    if [[ -n "$reason" ]]; then
      printf 'SKIP    -   %s  (%s)\n' "$name" "$reason"
      SKIPPED=$((SKIPPED + 1))
      continue
    fi

    log="$LOG_DIR/${name//\//-}.log"
    [[ "$kind" != unit ]] && teardown   # a leftover session would be reused
    start=$SECONDS
    run_test "$file" >"$log" 2>&1 </dev/null
    status=$?
    took=$((SECONDS - start))

    if [[ $status -eq 0 ]] && grep -q '^SKIP:' "$log"; then
      printf 'SKIP %4ds  %s  (%s)\n' "$took" "$name" "$(sed -n 's/^SKIP: *//p' "$log" | head -1)"
      SKIPPED=$((SKIPPED + 1))
    elif [[ $status -eq 0 && "$kind" == capture ]]; then
      printf 'RAN  %4ds  %s\n' "$took" "$name"
      RAN=$((RAN + 1))
    elif [[ $status -eq 0 ]]; then
      note="$(sed -n 's/^OK (\(skipped=[0-9]*\))$/\1/p' "$log")"
      printf 'PASS %4ds  %s%s\n' "$took" "$name" "${note:+  ($note)}"
      PASSED=$((PASSED + 1))
    else
      why="exit $status"
      [[ $status -eq 124 ]] && why="timed out after ${LIMIT}s"
      printf 'FAIL %4ds  %s  (%s)\n' "$took" "$name" "$why"
      tail -n 15 "$log" | sed 's/^/    | /'
      FAILED=$((FAILED + 1))
      FAILURES="$FAILURES $name"
      if [[ $FAIL_FAST -eq 1 ]]; then
        if [[ $KEEP_ALIVE -eq 1 && "$kind" != unit ]]; then
          printf '\nkitty left running; when done: %s teardown\n' "test/screenshot_harness.sh"
        elif [[ "$kind" != unit ]]; then
          teardown
        fi
        summary
        exit 1
      fi
    fi
    [[ "$kind" != unit ]] && teardown
  done
done

if [[ $MATCHED -eq 0 ]]; then
  printf 'no tests matched\n' >&2
  exit 2
fi
[[ $LIST -eq 1 ]] && exit 0
summary
[[ $FAILED -eq 0 ]]
