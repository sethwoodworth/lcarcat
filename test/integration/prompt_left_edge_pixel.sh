#!/usr/bin/env bash
# requires: uv
# Integration test: no sub-cell inset at the prompt's left edge (lcarcat-6cn).
# Runs a NOP so the STARDATE line appears, snapshots, and asserts with
# test/check_prompt_left_edge.py. For a row-by-row dump of the same capture, feed
# the PNG to test/analyze_left_edge.py.

set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
H="$REPO/test/screenshot_harness.sh"
SHOT_DIR="${LCARCAT_SHOT_DIR:-$REPO/test/screenshots/$(basename "${BASH_SOURCE[0]}" .sh)}"
export LCARCAT_SHOT_DIR="$SHOT_DIR"

mkdir -p "$SHOT_DIR"
trap '"$H" teardown >/dev/null 2>&1 || true' EXIT INT TERM

"$H" launch
sleep 2.0

# Execute a NOP so preexec fires and the STARDATE line appears.
"$H" send-text $':\n'
sleep 1.0

"$H" snapshot "prompt-left-edge"

uv run --quiet --script "$REPO/test/check_prompt_left_edge.py" "$SHOT_DIR/prompt-left-edge.png" --stardate
