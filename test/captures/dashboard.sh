#!/usr/bin/env bash
# requires: uv
# Capture: the LCARS dashboard, one screenshot per layout.
#
# Reference shots for human evaluation, not an assertion — the questions this
# answers are "do the elbows meet their bars", "is the chrome inside its panel",
# "does the orrery read as a solar system", and none of those have a pass/fail
# the harness could compute.
#
# Runs each layout with --frames 1 so the dashboard paints once and exits,
# leaving the frame on screen for the snapshot. Pass a layout name to capture
# just that one, or bench/PAGE for a bench page (bench/index is in the default set).
# Each is captured at both target sizes, as NAME-120x40.png and NAME-181x57.png.
#
#   bash test/captures/dashboard.sh                 # every layout
#   bash test/captures/dashboard.sh bridge          # one layout
#   LCARCAT_KEEP_ALIVE=1 bash test/captures/dashboard.sh bridge   # leave kitty up

set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
H="$REPO/test/screenshot_harness.sh"
SHOT_DIR="${LCARCAT_SHOT_DIR:-$REPO/test/screenshots/dashboard}"
export LCARCAT_SHOT_DIR="$SHOT_DIR"

# The target sizes (docs/dashboard.md, "Testing"). Each screen is captured once
# per size with --size, inside a headless window big enough for the largest:
# the harness default (1600x1000 px, ~123x38 cells) would scroll anything
# larger, which looks like a layout bug and is not. LCARCAT_SIZES=native skips
# --size and captures at whatever the window is.
SIZES=(${LCARCAT_SIZES:-120x40 181x57})
export LCARCAT_SWAY_SIZE="${LCARCAT_SWAY_SIZE:-2400x1600}"

LAYOUTS=("$@")
if [ ${#LAYOUTS[@]} -eq 0 ]; then
  LAYOUTS=(bridge operations astrometrics stellar-cartography viewscreen bench/index)
fi

mkdir -p "$SHOT_DIR"
if [ -z "${LCARCAT_KEEP_ALIVE:-}" ]; then
  trap '"$H" teardown >/dev/null 2>&1 || true' EXIT INT TERM
fi

"$H" launch
sleep 1.5

for layout in "${LAYOUTS[@]}"; do
  # --hold is load-bearing. A dashboard that EXITS cannot be screenshotted
  # honestly: on the alternate screen the frame is torn down on the way out, and
  # on the normal screen the shell prompt printed afterwards scrolls the top rows
  # — including the outer frame's header bar — into scrollback before the capture
  # runs. --hold paints once and then waits, so what is captured is what a
  # running dashboard actually looks like.
  # A name of the form bench/PAGE captures a bench page instead of a layout.
  if [[ "$layout" == bench/* ]]; then
    args="--bench ${layout#bench/}"; name="bench-${layout#bench/}"
  else
    args="--layout $layout"; name="layout-$layout"
  fi
  for size in "${SIZES[@]}"; do
  if [ "$size" = native ]; then
    size_args=""; shot="$name"
  else
    size_args="--size $size"; shot="$name-$size"
  fi
  "$H" send-text "$REPO/dashboard/run.sh $args $size_args --frames 1 --hold"$'\n'
  # The first run of a layout generates any curve PNGs it needs, which is slower
  # than the redraw; give it room before capturing. Bench pages wait longer:
  # --frames 1 waits for every fixture's first computation, and a page of four
  # orreries computes four ephemerides before it draws (about 5 s).
  if [[ "$layout" == bench/* ]]; then sleep "${LCARCAT_BENCH_WAIT:-9}"; else sleep 4; fi
  "$H" snapshot "$shot"
  # Ctrl-C leaves the alternate screen and restores the shell for the next layout.
  "$H" send-text $'\x03'
  sleep 1
  done
done
