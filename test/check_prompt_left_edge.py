#!/usr/bin/env -S uv run --quiet --script
# /// script
# dependencies = ["pillow"]
# ///
"""Assert the zsh prompt's left edge is flush with the terminal edge (lcarcat-6cn).

    check_prompt_left_edge.py CAPTURE.png [--stardate]

The prompt's elbow/stem images and the plain background cells beside them must
meet the window's left edge exactly: no black sliver (an "inset") between x=0 and
the stem, and the stem the full width of a cell. Cell size comes from
CAPTURE.json (test/cellgeom.py), so the same checks hold at every font size, which
is what lets prompt_resize_regen.sh assert after a zoom without knowing the size.

Checks, each reported with its measurement (rows below the tab bar only):

  width    on every row where x=0 is periwinkle/sky, x=0..cw-1 is that same colour:
           the stem is a whole cell wide, not clipped or shifted.
  stem     a periwinkle run at x=0 at least one cell tall exists. An inset (the stem
           starting at x>0, leaving a black sliver) leaves no such run, so this is
           also the inset check; the elbow's curve legitimately has black at x=0.
  stardate (only with --stardate) a sky-blue run at x=0 at least one cell tall
           exists: the STARDATE line's background cell.

Exit 0 if all pass, 1 if any fails, 2 if the capture can't be read.
"""
import json
import sys

from PIL import Image

PERIWINKLE = (153, 153, 255)
SKY = (102, 153, 204)


def near(pixel, target, tolerance=14):
    return all(abs(a - b) <= tolerance for a, b in zip(pixel[:3], target))


def runs(flags):
    """Longest run of True in an iterable of bools."""
    best = cur = 0
    for flag in flags:
        cur = cur + 1 if flag else 0
        best = max(best, cur)
    return best


def main(path: str, want_stardate: bool) -> int:
    try:
        image = Image.open(path).convert("RGB")
        geom = json.load(open(path.rsplit(".", 1)[0] + ".json"))
    except (OSError, ValueError) as error:
        print(f"cannot read {path} or its .json: {error}")
        return 2
    cw, ch = geom["cell_w"], geom["cell_h"]
    top = geom.get("tab_bar_rows", 0) * ch
    px = image.load()
    height = image.size[1]
    rows = range(top, height)
    failures = []

    narrow = []
    for y in rows:
        for color in (PERIWINKLE, SKY):
            if near(px[0, y], color) and not all(near(px[x, y], color) for x in range(cw)):
                narrow.append(y)
    peri_run = runs(near(px[0, y], PERIWINKLE) for y in rows)
    sky_run = runs(near(px[0, y], SKY) for y in rows)
    print(f"cell {cw}x{ch}; tab bar {top}px; periwinkle run at x=0: {peri_run}px; "
          f"sky run: {sky_run}px; narrow rows: {len(narrow)}")

    if narrow:
        failures.append(f"width: {len(narrow)} stem rows are not a solid {cw}px "
                        f"(first at y={narrow[0]})")
    if peri_run < ch:
        failures.append(f"stem: longest periwinkle run at x=0 is {peri_run}px (need >= {ch})")
    if want_stardate and sky_run < ch:
        failures.append(f"stardate: longest sky-blue run at x=0 is {sky_run}px (need >= {ch})")

    for failure in failures:
        print("FAIL", failure)
    if not failures:
        print("PASS: prompt is flush with the left edge")
    return 1 if failures else 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--stardate"]
    if len(args) != 1:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(args[0], "--stardate" in sys.argv[1:]))
