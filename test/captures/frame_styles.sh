#!/usr/bin/env bash
# requires: uv
# Capture: frame styles the segment library can express.
#
# The bench FRAMES page: a left-facing bracket panel beside a right-facing one,
# and the bracket frames, upright and lying, around a fixture moon.
# Reference shot for the question "can we build the LCARS panel arrangements from
# the show" — the answer is visual, so this is a capture rather than an assertion.

set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
H="$REPO/test/screenshot_harness.sh"
SHOT_DIR="${LCARCAT_SHOT_DIR:-$REPO/test/screenshots/frame_styles}"
export LCARCAT_SHOT_DIR="$SHOT_DIR"

mkdir -p "$SHOT_DIR"
if [ -z "${LCARCAT_KEEP_ALIVE:-}" ]; then
  trap '"$H" teardown >/dev/null 2>&1 || true' EXIT INT TERM
fi

"$H" launch
sleep 1.5
"$H" send-text "$REPO/dashboard/run.sh --bench frames --frames 1 --hold"$'\n'
sleep 4
"$H" snapshot "frame-styles"
"$H" send-text $'\x03'
