#!/usr/bin/env bash
# Build the patched kitty in ~/code/kitty and install it as kitty-lcars.app,
# a separately named app that sits beside the stock kitty rather than
# replacing it. See docs/kitty-tab-bar.md — "kitty-lcars: the patched build".
#
#   bash kitty/install_kitty_lcars.sh
#
# The bundle is a launcher only: it runs the Python and compiled modules in
# the kitty source tree, so that tree has to stay where it is.
set -euo pipefail

KITTY_SOURCE="${KITTY_SOURCE:-$HOME/code/kitty}"
APPLICATION="${KITTY_LCARS_APPLICATION:-$HOME/Applications/kitty-lcars.app}"
NAME="kitty-lcars"
IDENTIFIER="net.kovidgoyal.kitty-lcars"

(cd "$KITTY_SOURCE" && ./dev.sh build)

rm -rf "$APPLICATION"
mkdir -p "$(dirname "$APPLICATION")"
cp -R "$KITTY_SOURCE/kitty/launcher/kitty.app" "$APPLICATION"

rename_bundle() {
  local property_list="$1" name="$2" identifier="$3"
  plutil -replace CFBundleName -string "$name" "$property_list"
  plutil -replace CFBundleDisplayName -string "$name" "$property_list"
  plutil -replace CFBundleIdentifier -string "$identifier" "$property_list"
}
rename_bundle "$APPLICATION/Contents/Info.plist" "$NAME" "$IDENTIFIER"
rename_bundle "$APPLICATION/Contents/kitty-quick-access.app/Contents/Info.plist" \
  "$NAME-quick-access" "$IDENTIFIER-quick-access"

# The LCARS icon. Assets.car and CFBundleIconName have to go: macOS prefers
# them over the .icns, and they hold the stock kitty icon.
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
uv run --quiet --no-project --with pillow "$REPO/generate/gen_app_icon.py" \
  "$WORK/icon.png" "$KITTY_SOURCE/logo/kitty.png"
mkdir "$WORK/kitty.iconset"
for points in 16 32 128 256 512; do
  sips -z "$points" "$points" "$WORK/icon.png" \
    --out "$WORK/kitty.iconset/icon_${points}x${points}.png" >/dev/null
  sips -z "$((points * 2))" "$((points * 2))" "$WORK/icon.png" \
    --out "$WORK/kitty.iconset/icon_${points}x${points}@2x.png" >/dev/null
done
iconutil --convert icns --output "$APPLICATION/Contents/Resources/kitty.icns" "$WORK/kitty.iconset"
rm -f "$APPLICATION/Contents/Resources/Assets.car"
for property_list in "$APPLICATION/Contents/Info.plist" \
  "$APPLICATION/Contents/kitty-quick-access.app/Contents/Info.plist"; do
  plutil -remove CFBundleIconName "$property_list" 2>/dev/null || true
done

# Its own config directory, so that it can carry the two-row image tab bar
# without the stock kitty ever seeing it. kitty takes tab_bar.py from the config
# directory, and stock kitty rejects tab_bar_rows, so neither can live in the
# shared one. Everything else is the shared config, included rather than copied.
# Launch Services hands KITTY_CONFIG_DIRECTORY to the app; running the binary
# directly from a shell does not go through it and gets the stock config.
CONFIG="${KITTY_LCARS_CONFIG:-$HOME/.local/share/kitty-lcars/config}"
SHARED_CONFIG="${KITTY_SHARED_CONFIG:-$HOME/.config/kitty/kitty.conf}"
mkdir -p "$CONFIG"
ln -sfn "$REPO/kitty/tab_bar_images.py" "$CONFIG/tab_bar.py"
if [ ! -e "$CONFIG/kitty.conf" ]; then
  cat > "$CONFIG/kitty.conf" <<CONF
# kitty-lcars only. The shared config first, then what the patched build adds.
# Written once by lcarcat's kitty/install_kitty_lcars.sh; yours to edit.
include $SHARED_CONFIG

tab_bar_style custom
tab_bar_rows  2
CONF
fi
# Added to the LSEnvironment the build wrote, not in place of it: kitty's own
# KITTY_LAUNCHED_BY_LAUNCH_SERVICES entry is what makes a Finder or Dock launch
# start in the home directory instead of /.
plutil -replace LSEnvironment.KITTY_CONFIG_DIRECTORY \
  -string "$CONFIG" "$APPLICATION/Contents/Info.plist"

# Editing Info.plist invalidates the signature the build made.
codesign --force --deep --sign - "$APPLICATION"

# Finder and the Dock cache icons by path; a new modification time refreshes
# them. Launch Services has to re-read the bundle to pick up LSEnvironment.
touch "$APPLICATION"
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister \
  -f "$APPLICATION"

"$APPLICATION/Contents/MacOS/kitty" --version
echo "installed $APPLICATION"
