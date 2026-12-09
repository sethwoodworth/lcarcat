#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.9"
# dependencies = ["pillow"]
# ///
"""Crop a screenshot to a cell-grid region and optionally zoom it up.

SINGLE KITTY PANE ONLY. --col/--row are resolved against ONE lattice anchored at
--term-left/--term-top. Adjacent kitty panes do not share a cell lattice (each
gets whole cells, and the leftover sub-cell pixels go between them), so on a
split capture every pane but the top-left one is offset by a fraction of a cell
and this tool will crop the wrong region without erroring. nvim splits inside one
kitty pane are fine — nvim owns that grid. See docs/test-tools.md, lcarcat-qbg;
per-pane support is lcarcat-bc1.

Usage:
  crop_grid.py <input.png> <output.png>
    --col C      left cell column (0-indexed)
    --row R      top cell row    (0-indexed)
    --cols W     width in cells  (default: 10)
    --rows H     height in cells (default: 6)
    [--cellw PX] [--cellh PX]  device px per cell (default: measured, read from the
                 capture's LABEL.json written by the harness's snapshot; no built-in
                 default; the tool refuses to guess)
    [--term-left PX] [--term-top PX]  origin of col/row 0 (default: LABEL.json, else 0)
    [--zoom N]   integer zoom factor (default: auto — each cell at least 40px wide)

Grid lines and col/row labels are drawn on the output at every cell boundary.
"""
import argparse
import cellgeom
from PIL import Image, ImageDraw, ImageFont


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--col",       type=int, required=True,  help="Left cell column")
    ap.add_argument("--row",       type=int, required=True,  help="Top cell row")
    ap.add_argument("--cols",      type=int, default=10,     help="Width in cells (default: 10)")
    ap.add_argument("--rows",      type=int, default=6,      help="Height in cells (default: 6)")
    cellgeom.add_args(ap)
    ap.add_argument("--zoom",      type=int, default=0,      help="Zoom factor (default: auto)")
    args = ap.parse_args()

    cw, ch, tl, tt = cellgeom.resolve(
        args.input, args.cellw, args.cellh, args.term_left, args.term_top)

    # Pixel bounds of the requested region in the source image
    x0 = tl + args.col  * cw
    y0 = tt + args.row  * ch
    x1 = x0 + args.cols * cw
    y1 = y0 + args.rows * ch

    img = Image.open(args.input).convert("RGB")
    iw, ih = img.size
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(iw, x1), min(ih, y1)

    crop = img.crop((x0, y0, x1, y1))

    # Zoom: auto-pick so each cell is at least 40px wide
    zoom = args.zoom
    if zoom <= 0:
        zoom = max(1, 40 // cw)

    if zoom > 1:
        crop = crop.resize((crop.width * zoom, crop.height * zoom), Image.NEAREST)

    # Draw grid lines and labels on the zoomed crop
    zcw = cw * zoom
    zch = ch * zoom
    out_w, out_h = crop.size

    overlay = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    grid_color = (0, 255, 255, 80)

    for ci in range(args.cols + 1):
        x = ci * zcw
        draw.line([(x, 0), (x, out_h - 1)], fill=grid_color, width=1)

    for ri in range(args.rows + 1):
        y = ri * zch
        draw.line([(0, y), (out_w - 1, y)], fill=grid_color, width=1)

    crop = Image.alpha_composite(crop.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(crop)

    label_color = (0, 255, 255, 220)
    try:
        font = ImageFont.load_default(size=max(10, zcw // 2))
    except TypeError:
        font = ImageFont.load_default()

    for ci in range(args.cols):
        draw.text((ci * zcw + 2, 2), str(args.col + ci), fill=label_color, font=font)

    for ri in range(args.rows):
        draw.text((2, ri * zch + 2), str(args.row + ri), fill=label_color, font=font)

    crop.save(args.output)
    print(f"Cropped cols {args.col}–{args.col + args.cols - 1}, "
          f"rows {args.row}–{args.row + args.rows - 1}  "
          f"zoom {zoom}×  →  {args.output}")


if __name__ == "__main__":
    main()
