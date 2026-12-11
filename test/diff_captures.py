#!/usr/bin/env -S uv run --quiet --script
# /// script
# dependencies = ["pillow"]
# ///
"""Compare two same-size captures and say WHERE they differ, in terminal cells.

    test/diff_captures.py A.png B.png [--tolerance N]

Prints the number of differing pixels, the largest per-channel delta, and the
differing cells grouped by row. Cells come from A's LABEL.json (the measured cell
size, see cellgeom.py), so the output reads as "row 4, cols 18-21", not as a
pixel box.

Exit status: 0 when every pixel differs by at most --tolerance (default 0),
1 otherwise, 2 for a size mismatch. Used for the GPU-vs-software comparison
(lcarcat-axe.7) and for checking that a capture is repeatable.
"""
import argparse
import collections
import json
import sys

from PIL import Image, ImageChops


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--tolerance", type=int, default=0,
                    help="ignore per-channel deltas up to this value (default 0)")
    args = ap.parse_args()

    a = Image.open(args.a).convert("RGB")
    b = Image.open(args.b).convert("RGB")
    if a.size != b.size:
        print(f"size mismatch: {a.size} vs {b.size}")
        return 2
    geom = json.load(open(args.a.rsplit(".", 1)[0] + ".json"))
    cw, ch = geom["cell_w"], geom["cell_h"]

    diff = ImageChops.difference(a, b).load()
    width, height = a.size
    cells = collections.defaultdict(lambda: [0, 0])
    total = peak = 0
    for y in range(height):
        for x in range(width):
            delta = max(diff[x, y])
            if delta > args.tolerance:
                total += 1
                peak = max(peak, delta)
                cell = cells[(x // cw, y // ch)]
                cell[0] += 1
                cell[1] = max(cell[1], delta)

    print(f"{width}x{height}, cell {cw}x{ch}: {total} pixels differ "
          f"(max channel delta {peak}) in {len(cells)} cells")
    rows = collections.defaultdict(list)
    for (col, row), (count, delta) in sorted(cells.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        rows[row].append(f"c{col}:{count}px/d{delta}")
    for row, items in rows.items():
        print(f"  row {row}: " + "  ".join(items[:12]) + (" ..." if len(items) > 12 else ""))
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
