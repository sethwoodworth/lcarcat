#!/usr/bin/env python3
"""Visual spike: the D1 bracket frame (lcarcat-13d, gallery section D1).

``--view seams`` (the default) lays out every seam option: the nine upright
ones (U+2580..U+2588) side by side on top, the nine lying ones (U+2588..U+2590)
stacked beneath, each labelled with its code point and name.

``--view frames`` draws the newest cached moon frame twice -- between a pair of
upright brackets, and between a lying bracket above and below -- with the seams
named by ``--upright-seam`` and ``--lying-seam``.

    uv run --with pillow python -m dashboard.tools.bracket_frame_demo --hold
    uv run --with pillow python -m dashboard.tools.bracket_frame_demo --hold \
        --view frames --upright-seam LOWER_ONE_EIGHTH --lying-seam LEFT_HALF
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from dashboard import plots  # noqa: E402
from dashboard.assets import AssetLibrary, probe_cell_size  # noqa: E402
from dashboard.canvas import (Canvas, enter_full_screen, frame,  # noqa: E402
                              leave_full_screen)
from dashboard.geometry import Rect, terminal_size  # noqa: E402
from dashboard.images import ImageTransmitter  # noqa: E402
from dashboard.palette import CANVAS, ORANGE, TEXT  # noqa: E402
from dashboard.segments import (LyingSeam, Painter, RailBlock,  # noqa: E402
                                UprightSeam, draw_bracket, draw_lying_bracket)

MOON_FRAMES = Path.home() / ".cache" / "lcarcat" / "dashboard" / "moon-frames"

#: The gallery's segment proportions.
BLOCKS = tuple(RailBlock(weight=weight) for weight in (3, 1, 5, 1.5))



def newest_moon() -> Path:
    frames = sorted(MOON_FRAMES.glob("*.jpg"), key=lambda path: path.stat().st_mtime)
    return frames[-1]


def place_moon(painter: Painter, key: str, x: int, y: int, rows: int) -> int:
    """Place the moon ``rows`` tall at ``x, y``; returns its width in columns."""
    cell = painter.assets.cell_size
    columns = plots.square_cell_box(rows, cell.width, cell.height)
    png = plots.render_fitted_image(newest_moon(), columns * cell.width,
                                    rows * cell.height)
    escapes, image_id = painter.images.dynamic_transmission(key, png, columns, rows)
    painter.queue_transmission(escapes)
    painter.canvas.place_image(x, y, image_id, columns, rows)
    return columns


def seam_label(seam) -> str:
    return "%04X %s" % (ord(seam.value), seam.value)


# -- every option ------------------------------------------------------------


def upright_options(painter: Painter, area: Rect, stem_columns: int,
                    stub_columns: int) -> None:
    """One upright bracket per seam, side by side, labelled beneath."""
    canvas = painter.canvas
    canvas.text(area.x, area.y, "UPRIGHT SEAMS  U+2580..U+2588", foreground=TEXT)
    width = stem_columns + stub_columns
    pitch = max(width + 2, 5)
    seams = list(UprightSeam)
    x = area.x + max(0, (area.width - pitch * len(seams)) // 2)
    for index, seam in enumerate(seams):
        left = x + index * pitch
        draw_bracket(painter, Rect(left, area.y + 1, width, area.height - 3),
                     ORANGE, BLOCKS, facing="left", stem_columns=stem_columns,
                     stub_columns=stub_columns, seam=seam)
        canvas.text(left, area.bottom - 2, seam.value, foreground=TEXT)
        canvas.text(left, area.bottom - 1, "%04X" % ord(seam.value),
                    foreground=TEXT)


def lying_options(painter: Painter, area: Rect, stub_columns: int) -> None:
    """One lying bracket per seam, in two columns, each labelled above."""
    canvas = painter.canvas
    canvas.text(area.x, area.y, "LYING SEAMS  U+2588..U+2590", foreground=TEXT)
    seams = list(LyingSeam)
    per_column = (len(seams) + 1) // 2
    columns = area.split_horizontal(0.5, 0.5, gap=2)
    for index, seam in enumerate(seams):
        column = columns[index // per_column]
        y = area.y + 1 + (index % per_column) * 4
        if y + 3 > area.bottom:
            break
        canvas.text(column.x, y, "%s %s" % (seam_label(seam), seam.name),
                    foreground=TEXT, max_width=column.width)
        draw_lying_bracket(painter, Rect(column.x, y + 1, column.width, 2),
                           ORANGE, BLOCKS, side="top",
                           stub_columns=stub_columns, seam=seam)


# -- one choice, around the moon ---------------------------------------------


def upright_frame(painter: Painter, area: Rect, seam: UprightSeam,
                  stem_columns: int, stub_columns: int) -> None:
    painter.canvas.text(area.x, area.y, "UPRIGHT  %s %s"
                        % (seam_label(seam), seam.name), foreground=TEXT)
    rows = area.height - 1
    cell = painter.assets.cell_size
    columns = plots.square_cell_box(rows, cell.width, cell.height)
    width = stem_columns + stub_columns
    total = 2 * (width + 1) + columns
    x = area.x + max(0, (area.width - total) // 2)
    for facing, left in (("left", x), ("right", x + total - width)):
        draw_bracket(painter, Rect(left, area.y + 1, width, rows), ORANGE,
                     BLOCKS, facing=facing, stem_columns=stem_columns,
                     stub_columns=stub_columns, seam=seam)
    place_moon(painter, "bracket-demo-upright-moon", x + width + 1,
               area.y + 1, rows)


def lying_frame(painter: Painter, area: Rect, seam: LyingSeam,
                stub_columns: int) -> None:
    painter.canvas.text(area.x, area.y, "LYING  %s %s"
                        % (seam_label(seam), seam.name), foreground=TEXT)
    cell = painter.assets.cell_size
    rows = area.height - 1 - 2 * (2 + 1)
    columns = plots.square_cell_box(rows, cell.width, cell.height)
    width = min(area.width, columns + 12)
    x = area.x + (area.width - width) // 2
    for side, y in (("top", area.y + 1), ("bottom", area.bottom - 2)):
        draw_lying_bracket(painter, Rect(x, y, width, 2), ORANGE, BLOCKS,
                           side=side, stub_columns=stub_columns, seam=seam)
    place_moon(painter, "bracket-demo-lying-moon", x + (width - columns) // 2,
               area.y + 4, rows)


def compose(canvas: Canvas, painter: Painter, arguments) -> None:
    area = canvas.rect.pad(1)
    top, bottom = area.split_vertical(0.5, 0.5, gap=1)
    if arguments.view == "frames":
        upright_frame(painter, top, UprightSeam[arguments.upright_seam],
                      arguments.stem, arguments.stub)
        lying_frame(painter, bottom, LyingSeam[arguments.lying_seam],
                    arguments.stem)
    else:
        upright_options(painter, top, arguments.stem, arguments.stub)
        lying_options(painter, bottom, arguments.stem)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--hold", action="store_true",
                        help="keep the frame on screen until interrupted")
    parser.add_argument("--stem", type=int, default=2, metavar="COLUMNS",
                        help="upright stem width; the lying stubs use it too")
    parser.add_argument("--stub", type=int, default=2, metavar="COLUMNS",
                        help="how far an upright stub reaches past the stem")
    parser.add_argument("--view", choices=("seams", "frames"), default="seams")
    parser.add_argument("--upright-seam", choices=[seam.name for seam in UprightSeam],
                        default=UprightSeam.LOWER_ONE_EIGHTH.name)
    parser.add_argument("--lying-seam", choices=[seam.name for seam in LyingSeam],
                        default=LyingSeam.LEFT_ONE_EIGHTH.name)
    arguments = parser.parse_args()

    columns, rows = terminal_size()
    canvas = Canvas(columns, rows)
    canvas.fill(canvas.rect, background=CANVAS)
    painter = Painter(canvas, AssetLibrary(probe_cell_size()), ImageTransmitter())
    compose(canvas, painter, arguments)

    sys.stdout.write(enter_full_screen())
    sys.stdout.write(painter.transmissions() + frame(canvas))
    sys.stdout.flush()
    try:
        while arguments.hold:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write(leave_full_screen())
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
