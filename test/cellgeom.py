#!/usr/bin/env python3
"""Measured capture geometry: where the cell size comes from.

No tool in test/ may assume a cell size. The cell size depends on the platform
(macOS points vs Linux 96-dpi), the output scale and the font, so it is measured
from the running kitty at snapshot time and written next to the PNG as
LABEL.json. The pixel tools read that sidecar. Explicit --cellw/--cellh still
win, for a PNG that did not come from the harness.

Measurement: a throwaway overlay window runs `kitten icat --print-window-size`
(the window's text area in device pixels, as kitty reports it) and `stty size`
(its cells). cell = pixels / cells; both divisions are exact by construction,
and a remainder is reported as an error rather than rounded away.

Library:   resolve(png, cellw, cellh, term_left, term_top) -> (cw, ch, left, top)
CLI:       cellgeom.py write --sock unix:/tmp/x.sock --png shot.png [--backend B]
           cellgeom.py show shot.png

Stdlib only (no Pillow), so the harness can call it on any machine.

Sidecar fields:
  cell_w, cell_h        device px per cell (measured)
  image_w, image_h      the PNG's size
  grid_cols, grid_rows  image size // cell size: the whole lattice, tab bar included
  window_cols/lines     the probed window's cells (excludes the tab bar)
  tab_bar_rows          grid_rows - window_lines (0 when there is no tab bar;
                        meaningful for a single pane with the tab bar on top)
  term_left, term_top   device px of grid col 0 / row 0 (0,0: the image corner,
                        valid for a single fullscreen pane; see test-tools.md for splits)
  backend               the capture backend that produced the PNG
"""
import argparse
import json
import os
import struct
import subprocess
import sys
import tempfile


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: not a PNG")
    return struct.unpack(">II", head[16:24])


def sidecar_path(png):
    return os.path.splitext(png)[0] + ".json"


def probe(sock):
    """Return (px_w, px_h, cols, lines) of the active window, measured by kitty."""
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "probe.txt")
        script = (f"( kitten icat --print-window-size 2>&1; echo; stty size ) > '{out}'; "
                  "sleep 0.1")
        r = subprocess.run(
            ["kitty", "@", "--to", sock, "launch", "--type=overlay",
             "--wait-for-child-to-exit", "sh", "-c", script],
            capture_output=True, text=True, timeout=20)
        if r.returncode != 0:
            raise RuntimeError(f"kitty @ launch failed: {r.stderr.strip()}")
        text = open(out).read().split()
    # "1596x962" then "37 133" (stty prints rows then cols)
    try:
        px_w, px_h = (int(v) for v in text[0].split("x"))
        lines, cols = int(text[1]), int(text[2])
    except (IndexError, ValueError):
        raise RuntimeError(f"unparseable probe output: {text!r}")
    return px_w, px_h, cols, lines


def measure(sock, png, backend=""):
    px_w, px_h, cols, lines = probe(sock)
    if px_w % cols or px_h % lines:
        raise RuntimeError(
            f"window {px_w}x{px_h}px is not a whole number of {cols}x{lines} cells; "
            "padding or a non-integer cell size? refusing to guess")
    cw, ch = px_w // cols, px_h // lines
    iw, ih = png_size(png)
    geom = {
        "cell_w": cw, "cell_h": ch,
        "image_w": iw, "image_h": ih,
        "grid_cols": iw // cw, "grid_rows": ih // ch,
        "window_cols": cols, "window_lines": lines,
        "tab_bar_rows": max(0, ih // ch - lines),
        "term_left": 0, "term_top": 0,
        "backend": backend,
    }
    return geom


def load(png):
    p = sidecar_path(png)
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)


def resolve(png, cellw=None, cellh=None, term_left=None, term_top=None):
    """Cell size and origin for a PNG: explicit values win, then the sidecar.

    Exits with an actionable message when neither is available; there is no
    built-in default, by design.
    """
    meta = load(png) or {}
    cw = cellw if cellw is not None else meta.get("cell_w")
    ch = cellh if cellh is not None else meta.get("cell_h")
    if cw is None or ch is None:
        sys.exit(
            f"error: no cell size for {png}.\n"
            f"  No {os.path.basename(sidecar_path(png))} next to it and no --cellw/--cellh given.\n"
            "  Take the capture with test/screenshot_harness.sh snapshot (it writes the\n"
            "  sidecar), or pass the measured device-pixel cell size explicitly.")
    tl = term_left if term_left is not None else meta.get("term_left", 0)
    tt = term_top if term_top is not None else meta.get("term_top", 0)
    return cw, ch, tl, tt


def add_args(ap):
    """The shared --cellw/--cellh/--term-left/--term-top options (no defaults)."""
    ap.add_argument("--cellw", type=int, default=None,
                    help="Device px per cell width (default: measured, from LABEL.json)")
    ap.add_argument("--cellh", type=int, default=None,
                    help="Device px per cell height (default: measured, from LABEL.json)")
    ap.add_argument("--term-left", type=int, default=None,
                    help="X of col 0 in device px (default: from LABEL.json, else 0)")
    ap.add_argument("--term-top", type=int, default=None,
                    help="Y of row 0 in device px (default: from LABEL.json, else 0)")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write", help="measure the running kitty, write LABEL.json")
    w.add_argument("--sock", required=True)
    w.add_argument("--png", required=True)
    w.add_argument("--backend", default="")
    s = sub.add_parser("show", help="print a PNG's sidecar")
    s.add_argument("png")
    a = ap.parse_args()
    if a.cmd == "write":
        geom = measure(a.sock, a.png, a.backend)
        with open(sidecar_path(a.png), "w") as f:
            json.dump(geom, f, indent=2)
            f.write("\n")
        print(f"{geom['cell_w']}x{geom['cell_h']}")
    else:
        print(json.dumps(load(a.png), indent=2))


if __name__ == "__main__":
    main()
