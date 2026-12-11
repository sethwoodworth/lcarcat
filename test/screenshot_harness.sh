#!/usr/bin/env bash
# screenshot_harness.sh — launch and drive a test kitty instance for visual evaluation.
#
# Subcommands:
#   launch                  Start a detached test kitty instance
#   snapshot LABEL          Capture the kitty window to $SHOT_DIR/LABEL.png (+ LABEL.json, the
#                           measured cell size); prints the PNG path
#   wait-for-text PAT [SEC] Block until the pane's text matches PAT (default 30s)
#   launch-nvim-vsplit FILE Open nvim with FILE in a vsplit (left pane); focus goes to new window
#   launch-cmd-buffer       Open the nvim command buffer split (replicates ctrl+a>b)
#   send-text TEXT          Send text to the most recently focused window
#   focus-shell             Move focus to the first (shell) window
#   teardown                Close all windows and remove the socket

set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOCK="${LCARCAT_TEST_SOCK:-unix:/tmp/lcarcat-test.sock}"
SOCK_PATH="${SOCK#unix:}"
PID_FILE="${LCARCAT_TEST_PID_FILE:-${SOCK_PATH}.pid}"
SHOT_DIR="${LCARCAT_SHOT_DIR:-/tmp/lcarcat-screenshots}"
TEST_CONF="${LCARCAT_TEST_CONF:-$REPO/test/kitty_test.conf}"

# Capture backend. "macos" uses screencapture on the live desktop; "sway" runs the
# test kitty inside a private headless sway and captures it with grim (the Linux
# default; rationale in docs/architecture-decisions.md). Override with
# LCARCAT_CAPTURE_BACKEND=macos|sway.
if [ -n "${LCARCAT_CAPTURE_BACKEND:-}" ]; then
    BACKEND="$LCARCAT_CAPTURE_BACKEND"
elif [ "$(uname -s)" = "Darwin" ]; then
    BACKEND=macos
else
    BACKEND=sway
fi
# The headless output. grim returns device pixels, so these are the PNG's size
# divided by nothing: size is the PNG size, scale only changes the cell size.
SWAY_SIZE="${LCARCAT_SWAY_SIZE:-1600x1000}"
SWAY_SCALE="${LCARCAT_SWAY_SCALE:-1}"
# pixman = software compositing (default; no GPU needed). gles2 = use the GPU render
# node, which also lets kitty render on the GPU (see lcarcat-axe.7).
SWAY_RENDERER="${LCARCAT_SWAY_RENDERER:-pixman}"
SWAY_STATE="${SOCK_PATH}.sway"   # lines: sway pid, wayland display name

_kitty_at() { kitty @ --to "$SOCK" "$@"; }

# Start a private headless sway and record its pid and wayland display.
_sway_start() {
    for tool in sway grim; do
        command -v "$tool" >/dev/null 2>&1 || {
            echo "ERROR: '$tool' not found; the Linux backend needs: sudo apt install sway grim" >&2
            exit 1
        }
    done
    : "${XDG_RUNTIME_DIR:?XDG_RUNTIME_DIR must be set for the sway backend}"
    local conf="${SOCK_PATH}.sway.conf" log="${SOCK_PATH}.sway.log" pid disp=""
    printf 'output HEADLESS-1 mode %s scale %s\ndefault_border none\n' \
        "$SWAY_SIZE" "$SWAY_SCALE" > "$conf"
    # -V makes sway log the display name it picked; no guessing among wayland-N.
    WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WLR_RENDERER="$SWAY_RENDERER" \
        sway -V -c "$conf" > "$log" 2>&1 &
    pid=$!
    for i in $(seq 1 40); do
        disp="$(grep -o "wayland display '[^']*'" "$log" 2>/dev/null | head -n1 | cut -d"'" -f2 || true)"
        [ -n "$disp" ] && [ -S "$XDG_RUNTIME_DIR/$disp" ] && break
        disp=""
        kill -0 "$pid" 2>/dev/null || break
        sleep 0.25
    done
    if [ -z "$disp" ]; then
        echo "ERROR: headless sway did not come up; see $log" >&2
        kill "$pid" 2>/dev/null || true
        exit 1
    fi
    printf '%s\n%s\n' "$pid" "$disp" > "$SWAY_STATE"
}

# Write LABEL.json next to a capture: the measured cell size the pixel tools use
# (test/cellgeom.py). Runs AFTER the capture, because it opens a short-lived
# overlay window in kitty. Best effort: a failure warns, it does not fail the
# snapshot, but the tools will then refuse to guess a cell size.
_write_geom() {
    python3 "$REPO/test/cellgeom.py" write --sock "$SOCK" --png "$1" --backend "$BACKEND" >/dev/null \
        || echo "WARN: could not measure the cell size for $1; pass --cellw/--cellh to the tools" >&2
}

_sway_display() { sed -n 2p "$SWAY_STATE" 2>/dev/null; }

_sway_stop() {
    [ -f "$SWAY_STATE" ] || return 0
    local pid; pid="$(sed -n 1p "$SWAY_STATE" 2>/dev/null || true)"
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
        kill -TERM "$pid" 2>/dev/null || true
        for i in $(seq 1 20); do kill -0 "$pid" 2>/dev/null || break; sleep 0.1; done
        kill -KILL "$pid" 2>/dev/null || true
    fi
    rm -f "$SWAY_STATE" "${SOCK_PATH}.sway.conf" "${SOCK_PATH}.sway.log"
}

# Find the kitty process bound to our unique --listen-on socket.
# Returns empty string if none is running.
_find_kitty_pid() {
    # `|| true`: pgrep exits 1 when nothing matches, and under pipefail that
    # would abort `teardown` — the one subcommand that must never fail.
    pgrep -f "kitty.*--listen-on=$SOCK" 2>/dev/null | head -n1 || true
}

_get_window_id() {
    _kitty_at ls 2>/dev/null | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(data[0]['platform_window_id'])
"
}

cmd="${1:-}"

case "$cmd" in
  launch)
    if [ "$BACKEND" = sway ]; then
        _sway_start
        export WAYLAND_DISPLAY="$(_sway_display)"
    fi
    kitty \
      --title=LCARCAT-TEST \
      --listen-on="$SOCK" \
      --config="$TEST_CONF" \
      --override focus_on_window_creation=false \
      --start-as=fullscreen \
      --detach
    for i in $(seq 1 20); do
      [ -S "$SOCK_PATH" ] && break
      sleep 0.25
    done
    if [ ! -S "$SOCK_PATH" ]; then
      echo "ERROR: kitty socket never appeared at $SOCK_PATH" >&2
      [ "$BACKEND" = sway ] && _sway_stop
      exit 1
    fi
    # Wait for zsh to finish startup. The lcars precmd fires a CSI 16t cell-size
    # probe on the TRAPWINCH triggered by --start-as=fullscreen. Any keystroke
    # sent before that exchange completes lands in the zsh line editor as visible
    # garbage (^[[6;38;19t). The socket appearing is not enough — zsh needs more
    # time to complete precmd and render the first prompt.
    sleep 2.5
    # Record the kitty pid so teardown can force-kill if remote-control fails.
    pid="$(_find_kitty_pid)"
    if [ -n "$pid" ]; then
      echo "$pid" > "$PID_FILE"
    fi
    mkdir -p "$SHOT_DIR"
    # Move window to the external display if LCARCAT_TEST_DISPLAY=external is set.
    # The Dell P2715Q sits at NSScreen origin (-192, 1117) in logical points.
    # We move by PID rather than window title since kitty may override the title.
    if [[ "$BACKEND" == "macos" && "${LCARCAT_TEST_DISPLAY:-}" == "external" ]]; then
      sleep 0.5  # give the window time to appear before moving it
      move_pid="$(cat "$PID_FILE" 2>/dev/null || true)"
      if [[ -n "$move_pid" ]]; then
        osascript - "$move_pid" <<'APPLESCRIPT'
on run argv
  set targetPID to (item 1 of argv) as integer
  tell application "System Events"
    tell (first process whose unix id is targetPID)
      set position of window 1 to {-150, 1160}
    end tell
  end tell
end run
APPLESCRIPT
      fi
      sleep 0.3
    fi
    ;;

  snapshot)
    label="${2:-unlabeled}"
    outfile="$SHOT_DIR/${label}.png"
    rm -f "$outfile"
    if [ "$BACKEND" = sway ]; then
      # The sway output holds only the fullscreen test kitty, so the whole output
      # is the window: origin (0,0) = cell (0,0), in device pixels. Same
      # retry-until-non-empty discipline as the macOS path.
      disp="$(_sway_display)"
      if [ -z "$disp" ]; then
        echo "ERROR: no headless sway recorded at $SWAY_STATE; run 'launch' first" >&2
        exit 1
      fi
      sleep 0.4
      for attempt in 1 2 3; do
        WAYLAND_DISPLAY="$disp" grim "$outfile" 2>/dev/null || true
        if [ -s "$outfile" ]; then
          _write_geom "$outfile"
          echo "$outfile"
          exit 0
        fi
        [ "$attempt" -lt 3 ] && sleep 1
      done
      echo "ERROR: grim produced nothing after 3 attempts (display $disp)." >&2
      exit 1
    fi
    # screencapture fails intermittently with "could not create image from
    # window" — sometimes a stale window id from a previous kitty, sometimes the
    # Screen Recording permission, and sometimes nothing identifiable that a
    # retry does not cure. It also exits 0 on some of those failures, so the
    # file's existence is the only trustworthy check.
    for attempt in 1 2 3; do
      win_id="$(_get_window_id)"
      if [ -z "$win_id" ]; then
        echo "ERROR: could not read platform_window_id from kitty @ ls" >&2
        exit 1
      fi
      sleep 0.4
      # In fullscreen mode there is no OS chrome — screencapture -l gives us the
      # terminal content at device pixel resolution, origin (0,0) = cell (0,0).
      screencapture -l"$win_id" -x "$outfile" 2>/dev/null || true
      if [ -s "$outfile" ]; then
        _write_geom "$outfile"
        echo "$outfile"
        exit 0
      fi
      [ "$attempt" -lt 3 ] && sleep 2
    done
    echo "ERROR: screencapture produced nothing after 3 attempts (window $win_id)." >&2
    echo "       If it never succeeds, check Screen Recording permission for your terminal." >&2
    exit 1
    ;;

  wait-for-text)
    # Block until the pane's text matches, so a capture is never taken of a
    # frame that has not been painted yet. A dashboard needs several seconds on
    # a cold asset cache, and a screenshot taken early is a black rectangle that
    # looks exactly like a rendering bug.
    pattern="${2:-}"
    timeout="${3:-30}"
    if [ -z "$pattern" ]; then
      echo "ERROR: wait-for-text needs a pattern" >&2
      exit 1
    fi
    waited=0
    while [ "$waited" -lt "$timeout" ]; do
      if _kitty_at get-text 2>/dev/null | grep -qiE "$pattern"; then
        echo "matched after ${waited}s"
        exit 0
      fi
      sleep 2
      waited=$((waited + 2))
    done
    echo "ERROR: '$pattern' never appeared in the pane within ${timeout}s" >&2
    exit 1
    ;;

  launch-nvim-vsplit)
    file="${2:-}"
    _kitty_at launch \
      --location=vsplit --bias=50 --cwd=current \
      nvim "${file:+$file}"
    ;;

  launch-cmd-buffer)
    _kitty_at launch \
      --location=hsplit --bias=6 --cwd=current \
      --env LCARCAT_COMMAND_BUFFER=1 \
      nvim \
        -c "set buftype=nofile bufhidden=hide noswapfile showtabline=0 laststatus=0" \
        -c "lua require('lcars.command_buffer')" \
        -c "startinsert"
    ;;

  send-text)
    text="${2:-}"
    _kitty_at send-text --match "recent:0" "$text"
    ;;

  focus-shell)
    _kitty_at focus-window --match "recent:1"
    ;;

  remote)
    shift
    _kitty_at "$@"
    ;;

  teardown)
    # Idempotent: safe to run when no test kitty is up. Never fails the caller.
    pid=""
    if [ -f "$PID_FILE" ]; then
      pid="$(cat "$PID_FILE" 2>/dev/null || true)"
    fi
    if [ -z "$pid" ]; then
      pid="$(_find_kitty_pid)"
    fi

    # Politely close every window; kitty exits when the last window is gone,
    # which SIGHUPs child processes (nvim, shells) and takes them down too.
    _kitty_at close-window --all-windows 2>/dev/null || true

    # If kitty is still alive after a short grace period, kill it and its children.
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      for i in $(seq 1 20); do
        kill -0 "$pid" 2>/dev/null || break
        sleep 0.1
      done
      if kill -0 "$pid" 2>/dev/null; then
        # SIGTERM the whole process tree, then SIGKILL any stragglers.
        pkill -TERM -P "$pid" 2>/dev/null || true
        kill -TERM "$pid" 2>/dev/null || true
        sleep 0.3
        pkill -KILL -P "$pid" 2>/dev/null || true
        kill -KILL "$pid" 2>/dev/null || true
      fi
    fi

    _sway_stop
    rm -f "$SOCK_PATH" "$PID_FILE"
    ;;

  *)
    echo "Usage: $0 {launch|snapshot LABEL|wait-for-text PATTERN [SECONDS]|launch-nvim-vsplit [FILE]|launch-cmd-buffer|send-text TEXT|focus-shell|remote CMD...|teardown}" >&2
    exit 1
    ;;
esac
