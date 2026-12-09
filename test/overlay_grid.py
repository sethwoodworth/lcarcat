#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.9"
# dependencies = ["pillow"]
# ///
"""Annotate a screenshot PNG with a cell-boundary grid and col/row numbers.

SINGLE KITTY PANE ONLY. This tool draws ONE lattice over the whole image: one
origin, one cell size. Adjacent kitty panes do NOT share a cell lattice — kitty
gives each pane a whole number of cells and splits the leftover sub-cell pixels
between the gap and the far edge, so every pane but the top-left one has its own
origin, offset by a fraction of a cell (measured: 9px and 14px of a 19px cell at
window widths 10px apart; see lcarcat-qbg and docs/test-tools.md). Run this on a
capture containing kitty splits and it will label those panes wrongly WITHOUT
ERRORING — the grid lines cut through glyphs instead of between them, which
reads as a rendering bug.

  nvim splits inside one kitty pane are fine: nvim owns that pane's grid, so all
  its windows share one lattice. That is the normal case for this repo.

  For a multi-pane question use test/get_cell_grid.py --window N, which reads
  kitty's per-window cell model and never touches pixels.

Per-pane support is tracked in lcarcat-bc1.

Cell boundaries are anchored to the terminal content area. Pass --term-left
and --term-top explicitly (measured from a calibration screenshot) for reliable
alignment. Fallback scanning is provided but unreliable — prefer explicit values.

Calibrated values for test/kitty_test.conf (fullscreen, placement_strategy top-left, window_padding_width 0):
  Harness captures: no flags needed; the cell size comes from LABEL.json

  Fullscreen + placement_strategy top-left, WITH NO SPLITS, means cell (0,0) is
  always at pixel (0,0). Any remainder pixels land at the right/bottom edges.
  With splits, roughly half the remainder lands BETWEEN the panes instead.

Usage:
  overlay_grid.py <input.png> <output.png>
      [--cellw PX]         device pixels per cell width  (default: measured, LABEL.json)
      [--cellh PX]         device pixels per cell height (default: measured, LABEL.json)
      [--term-left PX]     x of terminal col 0 left edge (default: 76)
      [--term-top PX]      y of terminal row 0 top edge (default: 108)
      [--label-every-n-cols N]   (default: 5)
      [--label-every-n-rows N]   (default: 3)
"""
import argparse
import cellgeom
from PIL import Image, ImageDraw, ImageFont


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input",  help="Input PNG path")
    ap.add_argument("output", help="Output PNG path")
    cellgeom.add_args(ap)
    ap.add_argument("--label-every-n-cols", type=int, default=5,   help="Label every Nth column (default: 5)")
    ap.add_argument("--label-every-n-rows", type=int, default=3,   help="Label every Nth row (default: 3)")
    args = ap.parse_args()

    cw, ch, term_left, term_top = cellgeom.resolve(
        args.input, args.cellw, args.cellh, args.term_left, args.term_top)

    img = Image.open(args.input).convert("RGBA")
    w, h = img.size

    print(f"Terminal origin: ({term_left}, {term_top})  cell: {cw}x{ch}px  image: {w}x{h}px")

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    grid_color = (0, 255, 255, 60)

    x = term_left
    while x <= w:
        draw.line([(x, term_top), (x, h - 1)], fill=grid_color, width=1)
        x += cw

    y = term_top
    while y <= h:
        draw.line([(term_left, y), (w - 1, y)], fill=grid_color, width=1)
        y += ch

    img = Image.alpha_composite(img, overlay)
    draw = ImageDraw.Draw(img)

    try:
        font = ImageFont.load_default(size=10)
    except TypeError:
        font = ImageFont.load_default()

    label_color = (0, 255, 255, 220)
    n_cols = (w - term_left) // cw
    n_rows = (h - term_top) // ch

    for ci in range(n_cols):
        if ci % args.label_every_n_cols == 0:
            draw.text((term_left + ci * cw + 2, term_top + 2), str(ci),
                      fill=label_color, font=font)

    for ri in range(n_rows):
        if ri % args.label_every_n_rows == 0:
            draw.text((term_left + 2, term_top + ri * ch + 2), str(ri),
                      fill=label_color, font=font)

    img.convert("RGB").save(args.output)
    print(f"Wrote {args.output}  ({n_cols}x{n_rows} cells)")


if __name__ == "__main__":
    main()
