#!/usr/bin/env bash
# requires: uv
# Integration test: the zsh prompt's elbow/stem is flush with the left edge (lcarcat-6cn).
# Each capture is checked by test/check_prompt_left_edge.py; exit 0 if all pass.
#
# Captures:
#   01-shell-baseline        — initial shell prompt, check elbow-to-first-cell alignment
#   02-multiline-entry       — PS2 continuation prompt visible during multi-line input
#   03-after-nop-execution   — prompt redrawn after executing a multi-line NOP command

set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
H="$REPO/test/screenshot_harness.sh"
SHOT_DIR="${LCARCAT_SHOT_DIR:-$REPO/test/screenshots/$(basename "${BASH_SOURCE[0]}" .sh)}"
export LCARCAT_SHOT_DIR="$SHOT_DIR"

mkdir -p "$SHOT_DIR"

trap '"$H" teardown >/dev/null 2>&1 || true' EXIT INT TERM

"$H" launch
sleep 1.5

"$H" snapshot "01-shell-baseline"

# Type a multi-line NOP: `: \` then continuation lines, then execute
"$H" send-text ": \\"$'\n'
sleep 0.5
"$H" snapshot "02-multiline-entry"

"$H" send-text "  nothing \\"$'\n'
sleep 0.3
"$H" send-text "  nothing"$'\n'
sleep 0.8

"$H" snapshot "03-after-nop-execution"

failed=0
for shot in 01-shell-baseline 02-multiline-entry 03-after-nop-execution; do
  flag=""; [ "$shot" = 03-after-nop-execution ] && flag="--stardate"
  echo "=== $shot"
  uv run --quiet --script "$REPO/test/check_prompt_left_edge.py" "$SHOT_DIR/$shot.png" $flag || failed=1
done
[ "$failed" -eq 0 ] && echo "PASS: all checks passed" || { echo "FAIL: see above"; exit 1; }
