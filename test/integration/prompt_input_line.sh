#!/usr/bin/env bash
# requires: uv
# Integration test: the zsh prompt's input line is clear of the cursor.
# (lcarcat-6cn: the prompt captures had no assertions; lcarcat-5qq: the cursor's
# top-left corner touches the elbow's inner fillet.)
#
# For each output scale (two different cell sizes) and each prompt state (a fresh
# shell; the prompt redrawn after a command ran), take a capture and run
# test/check_prompt_input_line.py on it. The checker measures the gap between the
# fillet and the cursor, and that the stem is unbroken, in pixels, from the
# capture's measured cell size.
#
# Pass/fail: exit 0 if every capture passes.

set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
H="$REPO/test/screenshot_harness.sh"
SHOT_DIR="${LCARCAT_SHOT_DIR:-$REPO/test/screenshots/prompt_input_line}"
export LCARCAT_SHOT_DIR="$SHOT_DIR"
SCALES="${LCARCAT_PROMPT_SCALES:-1 2}"

mkdir -p "$SHOT_DIR"
trap '"$H" teardown >/dev/null 2>&1 || true' EXIT INT TERM

failed=0
for scale in $SCALES; do
  export LCARCAT_SWAY_SCALE="$scale"
  "$H" teardown >/dev/null 2>&1 || true
  "$H" launch
  sleep 1.5

  "$H" snapshot "scale${scale}-1-fresh"
  "$H" send-text "true"$'\n'
  sleep 1.5
  "$H" snapshot "scale${scale}-2-after-command"

  for state in 1-fresh 2-after-command; do
    png="$SHOT_DIR/scale${scale}-${state}.png"
    echo "=== scale $scale, $state"
    uv run --quiet --script "$REPO/test/check_prompt_input_line.py" "$png" || failed=1
  done
done

[ "$failed" -eq 0 ] && echo "PASS: all checks passed" || { echo "FAIL: see above"; exit 1; }
