#!/usr/bin/env -S uv run --quiet --script
# /// script
# dependencies = ["pillow"]
# ///
"""Assert the zsh prompt's input line is drawn cleanly (lcarcat-6cn, lcarcat-5qq).

    check_prompt_input_line.py CAPTURE.png

Looks at the line the cursor is on, in a harness capture of a fresh prompt. Cell
size comes from CAPTURE.json (test/cellgeom.py), never from a constant, so the
same checks hold at every font size and output scale.

Checks, each reported with its measurement:

  cursor     the cursor is visible (a pink pixel exists). Run with the cursor
             blink off (test/kitty_test.conf does this) or this check is a coin flip.
  clearance  the gap between the elbow's inner fillet and the cursor's left edge
             is at least max(2, cell_width // 4) pixels, and no fillet pixel lies
             inside the cursor's own cell. The fillet's tail is the right-most
             thing on this line; a gap of 0 reads as the cursor overlapping it.
  stem       the stem column, from the middle of the elbow's second row down to
             this line, is solid periwinkle: no seam where the input line's
             image row joins the bar above it.

Exit 0 if all pass, 1 if any fails, 2 if the capture can't be read.
"""
import json
import sys

from PIL import Image

PERIWINKLE = (153, 153, 255)
CURSOR = (204, 102, 153)  # kitty/lcars.conf: cursor #cc6699


def near(pixel, target, tolerance=14):
    return all(abs(a - b) <= tolerance for a, b in zip(pixel[:3], target))


def main(path: str) -> int:
    try:
        image = Image.open(path).convert("RGB")
        geom = json.load(open(path.rsplit(".", 1)[0] + ".json"))
    except (OSError, ValueError) as error:
        print(f"cannot read {path} or its .json: {error}")
        return 2
    cw, ch = geom["cell_w"], geom["cell_h"]
    px = image.load()
    width, height = image.size
    failures = []

    cursor = [(x, y) for y in range(height) for x in range(width) if near(px[x, y], CURSOR, 6)]
    if not cursor:
        print("FAIL cursor: no cursor-coloured pixel in the capture (is it hidden or blinking?)")
        return 1
    cx0 = min(x for x, _ in cursor)
    cx1 = max(x for x, _ in cursor)
    cy0 = min(y for _, y in cursor)
    row = cy0 // ch
    band = range(row * ch, (row + 1) * ch)
    cursor_col = cx0 // cw
    print(f"cell {cw}x{ch}; cursor top-left ({cx0},{cy0}) = cell col {cursor_col}, "
          f"image row {row}; cursor x {cx0}..{cx1}")

    # Fillet = anything on this line that is not black and not the cursor.
    def is_fillet(pixel):
        return max(pixel) > 24 and not near(pixel, CURSOR, 30)

    left = [x for y in band for x in range(0, cx0) if is_fillet(px[x, y])]
    inside = [(x, y) for y in band for x in range(cx0, min(cx0 + cw, width))
              if is_fillet(px[x, y])]
    if not left:
        failures.append("clearance: found no elbow pixels left of the cursor on its line")
    else:
        gap = cx0 - max(left) - 1
        need = max(2, cw // 4)
        print(f"fillet right-most x={max(left)}; gap to cursor = {gap}px (need >= {need})")
        if gap < need:
            failures.append(f"clearance: only {gap}px between the fillet and the cursor (need {need})")
    if inside:
        failures.append(f"clearance: {len(inside)} fillet pixels lie inside the cursor's cell")

    # Stem: the current prompt's own elbow is three cell rows ending on this line.
    # From the middle of its second row (below the outer curve) to the bottom of
    # this line, the stem column must be solid periwinkle.
    sx = cw // 2
    top, bottom = (row - 1) * ch + ch // 2, band[-1]
    broken = [y for y in range(top, bottom + 1) if not near(px[sx, y], PERIWINKLE)]
    print(f"stem x={sx}: y={top}..{bottom}; {len(broken)} non-periwinkle rows")
    if broken:
        failures.append(f"stem: {len(broken)} non-periwinkle rows between y={top} and y={bottom} "
                        f"(first at y={broken[0]})")

    for failure in failures:
        print("FAIL", failure)
    if not failures:
        print("PASS: input line is clear of the cursor")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else print(__doc__) or 2)
