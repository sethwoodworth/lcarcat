#!/usr/bin/env bash
# Try the EXPERIMENTAL two-row image tab bar (kitty/tab_bar_images.py) in
# kitty-lcars, the patched build, against an isolated config directory.
#
#   bash test/tab_bar_images_sandbox.sh [TAB_COUNT]   # start, or restart after an edit
#   bash test/tab_bar_images_sandbox.sh stop
#
# Touches neither the deployed kitty config nor any running kitty: the config
# is built in the state directory, the socket is its own, and only kitty
# processes listening on that socket are ever stopped.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KITTY_LCARS="${KITTY_LCARS:-$HOME/Applications/kitty-lcars.app/Contents/MacOS/kitty}"
STATE_DIR="${LCARCAT_TAB_BAR_IMAGES_DIR:-/tmp/lcarcat-tab-bar-images}"
CONFIG_DIR="$STATE_DIR/config"
SOCKET="unix:$STATE_DIR/kitty.sock"

sandbox_pids() {
  pgrep -f "kitty.*--listen-on=$SOCKET" 2>/dev/null || true
}

stop_sandbox() {
  local pids
  pids="$(sandbox_pids)"
  [ -z "$pids" ] || kill -TERM $pids 2>/dev/null || true
  for _ in $(seq 1 30); do
    [ -n "$(sandbox_pids)" ] || break
    sleep 0.1
  done
  rm -f "${SOCKET#unix:}"
}

argument="${1:-3}"
stop_sandbox
[ "$argument" != "stop" ] || exit 0

[ -x "$KITTY_LCARS" ] || { echo "ERROR: no kitty-lcars at $KITTY_LCARS (kitty/install_kitty_lcars.sh)" >&2; exit 1; }

rm -rf "$CONFIG_DIR"
mkdir -p "$CONFIG_DIR"
cp "$REPO/kitty/tab_bar_images.py" "$CONFIG_DIR/tab_bar.py"
cp "$REPO/kitty/lcars.conf" "$CONFIG_DIR/lcars.conf"
{
  sed 's|^include .*/lcars\.conf$|include lcars.conf|' "$REPO/test/kitty_test.conf"
  echo "tab_bar_rows 2"
} > "$CONFIG_DIR/kitty.conf"

LCARCAT_REPO="$REPO" LCARCAT_TAB_BAR_ASSET_DIR="$STATE_DIR/assets" \
KITTY_CONFIG_DIRECTORY="$CONFIG_DIR" "$KITTY_LCARS" \
  --title=LCARCAT-TAB-BAR-IMAGES \
  --listen-on="$SOCKET" \
  --config="$CONFIG_DIR/kitty.conf" \
  --directory="$REPO" \
  --detach

for _ in $(seq 1 20); do
  [ -S "${SOCKET#unix:}" ] && break
  sleep 0.25
done
[ -S "${SOCKET#unix:}" ] || { echo "ERROR: sandbox socket never appeared" >&2; exit 1; }

directories=("$REPO/kitty" "$REPO/test" "$REPO/docs" "/tmp" "$HOME")
for ((index = 1; index < argument; index++)); do
  "$KITTY_LCARS" @ --to "$SOCKET" launch --type=tab \
    --cwd="${directories[$(((index - 1) % ${#directories[@]}))]}" >/dev/null
done

echo "image tab bar sandbox up with $argument tab(s) on $SOCKET"
echo "log, if it fell back to text: $CONFIG_DIR/tab_bar_images.log"
