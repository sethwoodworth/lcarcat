"""EXPERIMENTAL two-row LCARS tab bar, drawn with images. Needs kitty-lcars.

Stock kitty cannot do this: its tab bar is one row and cannot display
graphics-protocol images. The patched build (docs/kitty-tab-bar.md,
kitty/install_kitty_lcars.sh) adds ``tab_bar_rows`` and lets the strip upload
images, so a tab can be what every dashboard panel title already is -- a
bar-height block-letter label between two round caps, baked to PNG.

This is NOT deployed by deploy.sh and must not replace kitty/tab_bar.py while
the stock kitty is in use. Run it with ``bash test/tab_bar_images_sandbox.sh``,
which starts kitty-lcars against an isolated config directory.

Layout, left to right, every element two rows tall::

    [rail stub] (01-ZSH)(02-NVIM)  ...  (STARDATE)(18:42)

The images are made by ``dashboard/tools/tab_bar_assets.py``, run through uv
because kitty's own Python has no Pillow. That costs a subprocess the first
time a title is seen; afterwards the answer is cached here and on disk.

If anything fails -- the helper, a missing font, an unpatched kitty -- the strip
falls back to plain text titles rather than going blank, and the reason is
appended to ``tab_bar_images.log`` beside this file.
"""
from __future__ import annotations

import base64
import datetime
import json
import os
import shutil
import subprocess
import traceback

from kitty.boss import get_boss
from kitty.fast_data_types import Screen
from kitty.tab_bar import DrawData, ExtraData, TabBarData, as_rgb

# --- palette (docs/palette.md), as the hex the asset helper takes ----------
CANVAS = 0x000000
ORANGE = "ff9900"        # active tab, and the rail stub
PERIWINKLE = "9999ff"    # inactive tabs
GOLD = "ffcc66"          # stardate
SKY = "6699cc"           # clock

ROWS = 2
RAIL_COLUMNS = 2
STARDATE_EPOCH_YEAR = 2000

# The lcarcat checkout, for the asset helper. kitty-lcars loads this file
# through a symlink into the checkout, so the link's target says where it is;
# the sandbox, which copies the file, passes LCARCAT_REPO instead.
REPOSITORY = os.environ.get("LCARCAT_REPO") or os.path.dirname(
    os.path.dirname(os.path.realpath(__file__)))
ASSET_DIRECTORY = os.environ.get(
    "LCARCAT_TAB_BAR_ASSET_DIR", os.path.expanduser("~/.cache/lcarcat/tab-bar"))
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tab_bar_images.log")

PLACEHOLDER = "\U0010EEEE"

_diacritics: tuple = ()   # Unicode-placeholder row/column marks, loaded on first use
_labels: dict = {}        # (cell size, title key, color) -> [asset, ...] widest first
_caps: dict = {}          # (cell size, color) -> {"left": asset, "right": asset}
_image_ids: dict = {}     # asset path -> image id
_sent: set = set()        # (id(screen), image id)
_cell_sizes: dict = {}    # id(screen) -> (width, height)
_failed = False


def _log(message: str) -> None:
    with open(LOG, "a") as stream:
        stream.write("%s %s\n" % (datetime.datetime.now().isoformat(timespec="seconds"), message))


def _diacritic(index: int) -> str:
    global _diacritics
    if not _diacritics:
        import sys
        if REPOSITORY not in sys.path:
            sys.path.insert(0, REPOSITORY)
        from dashboard.diacritics import DIACRITICS
        _diacritics = DIACRITICS
    return _diacritics[index]


def _cell_size(screen: Screen) -> tuple:
    """The pixel size of a cell on the strip this screen belongs to."""
    known = _cell_sizes.get(id(screen))
    if known is None:
        for tab_manager in get_boss().os_window_map.values():
            tab_bar = tab_manager.tab_bar
            if tab_bar.screen is screen:
                known = _cell_sizes[id(screen)] = (tab_bar.cell_width, tab_bar.cell_height)
                break
        else:
            raise RuntimeError("tab bar screen belongs to no OS window")
    return known


def _bake(cell_size: tuple, request: dict) -> dict:
    uv = shutil.which("uv") or os.path.expanduser("~/.local/bin/uv")
    completed = subprocess.run(
        [uv, "run", "--quiet", "--with", "pillow", "python", "-m",
         "dashboard.tools.tab_bar_assets", str(cell_size[0]), str(cell_size[1]), ASSET_DIRECTORY],
        input=json.dumps(request), capture_output=True, text=True, cwd=REPOSITORY, timeout=30,
    )
    if completed.returncode != 0:
        raise RuntimeError("tab_bar_assets failed: %s" % completed.stderr.strip())
    return json.loads(completed.stdout)


def _label_assets(screen: Screen, prefix: str, text: str, color: str) -> list:
    """The abbreviation ladder for one label, widest first."""
    cell_size = _cell_size(screen)
    key = (cell_size, prefix + text, color)
    if key not in _labels:
        # Tabs switch between the two tab colors constantly, so a tab title is
        # baked in both at once rather than paying for a second subprocess.
        colors = [ORANGE, PERIWINKLE] if color in (ORANGE, PERIWINKLE) else [color]
        missing_caps = [c for c in (ORANGE, PERIWINKLE, GOLD, SKY) if (cell_size, c) not in _caps]
        reply = _bake(cell_size, {
            "labels": [{"prefix": prefix, "text": text, "colors": colors}], "caps": missing_caps})
        for baked_color, assets in reply["labels"][prefix + text].items():
            _labels[(cell_size, prefix + text, baked_color)] = assets
        for cap_color, caps in reply["caps"].items():
            _caps[(cell_size, cap_color)] = caps
    return _labels[key]


def _place(screen: Screen, asset: dict) -> None:
    """Draw ``asset`` at the cursor, sending it to this screen first if needed."""
    image_id = _image_ids.setdefault(asset["path"], len(_image_ids) + 1)
    if (id(screen), image_id) not in _sent:
        _sent.add((id(screen), image_id))
        screen.process_bytes(b"\x1b_Ga=T,U=1,q=2,f=100,t=f,i=%d,c=%d,r=%d;%s\x1b\\" % (
            image_id, asset["columns"], asset["rows"],
            base64.standard_b64encode(asset["path"].encode())))
    left = screen.cursor.x
    screen.cursor.fg = as_rgb(image_id)
    screen.cursor.bg = as_rgb(CANVAS)
    for row in range(asset["rows"]):
        screen.cursor.x, screen.cursor.y = left, row
        screen.draw("".join(
            PLACEHOLDER + _diacritic(row) + _diacritic(column)
            for column in range(asset["columns"])))
    screen.cursor.y = 0


def _fill(screen: Screen, columns: int, color: int) -> None:
    """A run of plain cells, on every row of the strip."""
    left = screen.cursor.x
    screen.cursor.fg = screen.cursor.bg = as_rgb(color)
    for row in range(min(ROWS, screen.lines)):
        screen.cursor.x, screen.cursor.y = left, row
        screen.draw(" " * columns)
    screen.cursor.y = 0


def _pill_columns(screen: Screen, label: dict, color: str) -> int:
    caps = _caps[(_cell_size(screen), color)]
    return caps["left"]["columns"] + label["columns"] + caps["right"]["columns"]


def _draw_pill(screen: Screen, label: dict, color: str) -> None:
    caps = _caps[(_cell_size(screen), color)]
    _place(screen, caps["left"])
    _place(screen, label)
    _place(screen, caps["right"])


def _stardate(now: datetime.datetime) -> float:
    start = datetime.datetime(now.year, 1, 1)
    end = datetime.datetime(now.year + 1, 1, 1)
    elapsed = (now - start).total_seconds() / (end - start).total_seconds()
    return 1000 * (now.year - STARDATE_EPOCH_YEAR) + 1000 * elapsed


def _status_pills(screen: Screen) -> list:
    now = datetime.datetime.now()
    return [
        (_label_assets(screen, "", text, color)[0], color)
        for text, color in (("%.1f" % _stardate(now), GOLD), (now.strftime("%H:%M"), SKY))
    ]


def _status_width(screen: Screen, pills: list) -> int:
    # Each pill is preceded by a black separator column.
    return sum(_pill_columns(screen, label, color) + 1 for label, color in pills)


def _tab_name(title: str) -> str:
    """The last path segment of a kitty title; a chip is a label, not a location."""
    cleaned = (title or "").strip()
    for separator in ("/", "\\"):
        if separator in cleaned:
            cleaned = cleaned.rsplit(separator, 1)[-1] or cleaned
    return cleaned.replace("~", "").strip() or "SHELL"


def _draw_image_tab(screen: Screen, tab: TabBarData, max_title_length: int, index: int,
                    is_last: bool, for_layout: bool) -> None:
    if index == 1:
        _fill(screen, RAIL_COLUMNS, int(ORANGE, 16))
        _fill(screen, 1, CANVAS)
    # As in the one-row strip, the rail stub is chrome and not charged to the
    # first tab's budget.
    pill_start = screen.cursor.x

    color = ORANGE if tab.is_active else PERIWINKLE
    ladder = _label_assets(screen, "%02d-" % index, _tab_name(tab.title), color)

    def room_beside(pills: list) -> int:
        free_columns = screen.columns - screen.cursor.x - _status_width(screen, pills)
        return min(max_title_length - (screen.cursor.x - pill_start), free_columns) - 1

    # The tabs need the room more than the readout does: give up status pills,
    # leftmost first, before abbreviating the last tab's title.
    status = [] if for_layout or not is_last else _status_pills(screen)
    while status and _pill_columns(screen, ladder[0], color) > room_beside(status):
        status = status[1:]
    room = room_beside(status)
    # The widest rung that fits; the narrowest regardless, because a tab that
    # draws nothing cannot be clicked.
    label = next((rung for rung in ladder if _pill_columns(screen, rung, color) <= room), ladder[-1])

    _draw_pill(screen, label, color)
    _fill(screen, 1, CANVAS)

    if status:
        start = screen.columns - _status_width(screen, status)
        if start > screen.cursor.x:
            _fill(screen, start - screen.cursor.x, CANVAS)
            for status_label, status_color in status:
                _fill(screen, 1, CANVAS)
                _draw_pill(screen, status_label, status_color)


def _draw_text_tab(screen: Screen, tab: TabBarData, index: int) -> None:
    """The fallback: a legible one-row title, so a failure is never a blank strip."""
    screen.cursor.y = 0
    screen.cursor.fg = as_rgb(CANVAS)
    screen.cursor.bg = as_rgb(int(ORANGE if tab.is_active else PERIWINKLE, 16))
    screen.draw(" %02d-%s " % (index, _tab_name(tab.title).upper()))
    screen.cursor.bg = as_rgb(CANVAS)
    screen.draw(" ")


def draw_tab(
    draw_data: DrawData,
    screen: Screen,
    tab: TabBarData,
    before: int,
    max_title_length: int,
    index: int,
    is_last: bool,
    extra_data: ExtraData,
) -> int:
    global _failed
    if not _failed:
        try:
            _draw_image_tab(screen, tab, max_title_length, index, is_last, extra_data.for_layout)
            return screen.cursor.x
        except Exception:
            _failed = True
            _log(traceback.format_exc())
            screen.cursor.x, screen.cursor.y = before, 0
    _draw_text_tab(screen, tab, index)
    return screen.cursor.x
