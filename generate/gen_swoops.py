#!/usr/bin/env python3
"""Generate LCARS "swoop" elbows as PNGs for the kitty graphics protocol.

Shape (top swoop), matching the LCARS elbow:

  .------------------------------   <- 2-row-tall horizontal bar,
  |                                     rounded outer top-left corner
  |  \\  <- inner fillet
  |                                 <- 1-column-wide stem drops down
  |                                    from the left end; content
  |                                    (prompt, timestamps) nests to
                                       the right of the stem.

  orientation top     bar on top, stem descends   (header)
  orientation bottom  vertical mirror: bar on bottom, stem ascends (footer)

Every PNG is named for the inputs that shape it via asset_name() -- kind, orientation,
facing edge, bar color, optional baked background, and size in cells + pixels -- so
distinct variants coexist instead of overwriting one fixed name, e.g.
  swoop-top-left-9999ff-48x3cells-19x38pixels.png

Drawn supersampled from an explicit outline (arcs sampled to points) so the outer
corner and the inner fillet are smooth. Placed by kitty scaled to r=(2+stem) rows
x c=cols cells, so the source is rendered at the cell aspect ratio to avoid distortion.

Run via uv:
  uv run --with pillow ~/.config/kitty/lcars/gen_swoops.py

Options:
  --color HEX     bar color               (default ff9900)
  --cols N        total cell columns wide (default 48)
  --stem-rows N   rows the stem descends  (default 2)
  --cellw PX      cell width  px   (default 19) — MUST match kitty's cell.width from CSI 16t
  --cellh PX      cell height px   (default 38) — MUST match kitty's cell.height from CSI 16t
  --outdir DIR    output dir (default: alongside this script)

The horizontal bar is fixed at 2 rows tall and the stem at 1 column wide, per design.

IMPORTANT: cellw/cellh MUST match kitty's actual cell dimensions. When kitty renders a
Unicode-placeholder (U=1) image whose PNG dimensions don't exactly match cols*cellw x
rows*cellh, it aspect-fits the image into the cell box and centers on the constraining
axis. That centering produces a sub-cell inset (a 1-2 device-pixel gap between the image
and any plain bg cell at the same column). Match the dimensions exactly and the inset is
zero. See kitty/graphics.c:grman_put_cell_image for the arithmetic.
"""
import argparse
import math
import os

from PIL import Image, ImageDraw

SS = 4  # supersample factor
BAR_ROWS = 2
STEM_COLS = 1

#: Elbow corner radii. Chosen by Seth on 2026-09-22 from the reference
#: measurements in `lcarcat-2cc.7`; the bands those measurements support are in
#: docs/lcars-design.md. Both are knobs, and the references bound rather than
#: fix them: across five canon elbows the outer radius sat between the two arm
#: widths (1.0-2.9x the thin arm, 0.37-0.91x the thick one) and the inner at
#: 0.48-0.85 of the outer. The outer radius here is the THICK arm's own width,
#: which is a shade past the measured maximum and is a deliberate look.
ELBOW_OUTER_RADIUS_OVER_THICK_ARM = 1.0
ELBOW_INNER_OVER_OUTER_RADIUS = 0.48


def save_atomic(img, path):
    """Save a PNG via a sibling temp + rename(2).

    Image.save() opens the destination O_TRUNC, leaving it zero bytes while the
    encoder writes. A process holding the old file mmap'd — kitty decoding a
    t=f PNG handed to it by the zsh prompt or image.nvim — then faults past a
    truncated EOF and dies with SIGBUS. rename(2) is atomic and swaps the
    directory entry, so existing mappings keep the old inode (lcarcat-46w).

    The temp keeps a .png suffix: PIL infers the format from the extension.
    """
    tmp = "{}.{}.tmp.png".format(path, os.getpid())
    try:
        img.save(tmp)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def hex_rgba(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def round_cap_cols(rows, cellw, cellh):
    """Cell columns a half-round cap spans: radius (= half its pixel height) divided
    by the cell width. Shared by make_cap / make_hcap and the naming, so a filename's
    declared width always matches the image actually drawn. (The SS supersample factor
    cancels, so this equals the in-image `round(r / (cellw*SS))`.)"""
    return max(1, round(rows * cellh / (2 * cellw)))


def asset_name(kind, color, cols, rows, cellw, cellh,
               orient="round", facing="left", gap=None, bg=None):
    """Build a self-describing, collision-free PNG filename encoding every input that
    changes the rendered image, so distinct variants coexist instead of overwriting one
    fixed name. Words are spelled out (no abbreviations) and greppable:

      {kind}-{orient}-{facing}-{color}[-background{hex}]-{cols}x{rows}cells-{cellw}x{cellh}pixels[-gap{n}].png

    - kind    : swoop | elbow | cap | corner | foot | hcap
    - orient  : top | bottom (vertical flip); round for the horizontal/round caps
    - facing  : left | right — which edge carries the stem (elbow/corner) or the round side (cap)
    - color   : 6-hex bar color, no '#'
    - background: 6-hex opaque fill baked behind the outer curve (corners/hcaps); omitted if none
    - cols/rows : size in terminal cells; cellw/cellh: pixels per cell
    - gap     : leading black gap columns (channel caps only); omitted if none

    The exact same string is reproduced by the zsh prompt, nvim's chrome.lua, and the
    deploy mappings, so keep this format and the Lua mirror in chrome.lua in lock-step.
    """
    parts = [kind, orient, facing, color]
    if bg is not None:
        parts.append("background" + bg.lstrip("#"))
    parts.append(f"{cols}x{rows}cells")
    parts.append(f"{cellw}x{cellh}pixels")
    if gap is not None:
        parts.append(f"gap{gap}")
    return "-".join(parts) + ".png"


def arc(cx, cy, r, deg0, deg1, n=48):
    pts = []
    for i in range(n + 1):
        a = math.radians(deg0 + (deg1 - deg0) * i / n)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def make_swoop(path, color, cols, stem_rows, cellw, cellh, flip, mirror=False,
               bar_rows=BAR_ROWS, stem_cols=STEM_COLS, corner_bg=None):
    cw, ch = cellw * SS, cellh * SS
    W = cols * cw
    barH = bar_rows * ch
    stemW = stem_cols * cw
    stemH = stem_rows * ch
    H = barH + stemH
    # One corner, not two independent ones: the inner radius is a fraction of the
    # outer, and the outer follows the thicker arm. Clamped so the drawing stays
    # inside the image -- the outer sweep cannot exceed either side, and the
    # inner fillet has to finish within the stem's own rows and the bar's width.
    thick_arm = max(barH, stemW)
    r_out = min(ELBOW_OUTER_RADIUS_OVER_THICK_ARM * thick_arm, W, H)
    r_in = min(ELBOW_INNER_OVER_OUTER_RADIUS * r_out, H - barH, W - stemW)

    # PIL's polygon() fills the pixel its boundary lies on, so a right- or
    # bottom-facing edge drawn at coordinate N covers pixel N as well: one
    # supersampled pixel (a quarter of a real one at SS=4) too far out. Left of
    # the stem and above the bar the edge starts at pixel 0 and is exact. Pull
    # the interior edges in by that pixel (`IN`) so they end on the cell boundary
    # the prompt's plain background cells end on; otherwise the downscale leaves a
    # ~25% pixel past the bar's bottom edge and past the stem's right edge
    # (lcarcat-3zf).
    IN = 1
    pts = []
    pts.append((r_out, 0))                 # top edge start
    pts.append((W, 0))                     # top edge -> right
    pts.append((W, barH - IN))             # right edge down
    pts.append((stemW + r_in, barH - IN))  # bottom edge of bar -> toward stem
    pts += arc(stemW + r_in - IN, barH + r_in - IN, r_in, 270, 180)  # inner concave fillet
    pts.append((stemW - IN, H))            # stem right edge down
    pts.append((0, H))                     # stem bottom -> left
    pts.append((0, r_out))                 # left edge up
    pts += arc(r_out, r_out, r_out, 180, 270)              # outer rounded corner

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Bake an opaque backdrop into ONLY the outer rounded-corner sliver (the transparent
    # cut-out above/left of the outer arc). This lets the elbow show its curve against
    # its own backdrop wherever it's placed — over periwinkle window separators or other
    # windows' cells that we can't paint. The inner fillet and the buffer side of the
    # image stay transparent so real content shows through there.
    if corner_bg is not None:
        draw.rectangle([0, 0, r_out, r_out], fill=corner_bg)
    draw.polygon(pts, fill=color)
    # BOX, not LANCZOS: an exact area average. Lanczos rings on a hard edge and
    # leaves ~6% wrong on both sides of it, so an edge that is pixel-exact in the
    # drawing still comes out slightly soft next to a plain background cell.
    img = img.resize((cols * cellw, (bar_rows + stem_rows) * cellh), Image.BOX)
    if flip:
        img = img.transpose(Image.FLIP_TOP_BOTTOM)
    if mirror:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)   # stem moves to the right edge
    save_atomic(img, path)
    return path


def make_cap(path, color, rows, cellw, cellh, mirror=False):
    """A right half-round cap (flat left edge, rounded right) for the end of a bar.

    Width is chosen so the semicircle (radius = half the bar height) isn't squashed;
    the chosen cell-column count is returned so the caller knows how wide to place it.
    With mirror=True the cap faces left instead (flat right edge, rounded left) — used
    when the stem/elbow moves to the right end and the cap swaps to the left.
    """
    ch = cellh * SS
    H = rows * ch
    cols = round_cap_cols(rows, cellw, cellh)
    W = cols * cellw * SS
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # circle centered on the left edge, keep the right half (angles -90..90)
    ImageDraw.Draw(img).pieslice([-W, 0, W, H], -90, 90, fill=color)
    img = img.resize((cols * cellw, rows * cellh), Image.LANCZOS)
    if mirror:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    save_atomic(img, path)
    return path, cols


def make_foot(path, color, cols, rows, cellw, cellh, flip=False, mirror=False):
    """A foot: the rounded outer corner on the last block of a column or spine.

    A filled cols x rows rectangle with ONE corner rounded, at radius
    min(width, height): top-left as drawn, bottom-left with flip, the right-hand
    corners with mirror. Not an elbow with no bar: an elbow's radius follows its
    thicker arm and it carries an inner fillet, and a block corner has neither.
    The rest of the block is plain cells, so the image is only the corner's cells.
    """
    W, H = cols * cellw * SS, rows * cellh * SS
    r = min(W, H)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    if r < W:
        draw.rectangle([r, 0, W - 1, H - 1], fill=color)   # right of the corner square
    if r < H:
        draw.rectangle([0, r, W - 1, H - 1], fill=color)   # below it
    draw.pieslice([0, 0, 2 * r, 2 * r], 180, 270, fill=color)
    # BOX, as for the elbow: the flat edges meet plain cells exactly.
    img = img.resize((cols * cellw, rows * cellh), Image.BOX)
    if flip:
        img = img.transpose(Image.FLIP_TOP_BOTTOM)
    if mirror:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    save_atomic(img, path)
    return path


def make_hcap(path, color, cellw, cellh, side, gap_cols=0, bg=None, rows=1):
    """A 1-row (default) end-cap for a horizontal LCARS channel (e.g. a split
    separator). The flat run of the channel is drawn as terminal cells; this image
    is only the rounded end (+ an optional black gap) so the cell bar reads as a
    capped segment.

      side='l': [gap][round-left cap]. The bar continues to the RIGHT of the cap, so
                its flat side faces right. Use `gap_cols` for the black offset that
                separates the segment from a rail to its left.
      side='r': [round-right cap]. The bar arrives from the LEFT; its flat side faces
                left. No gap (the segment ends here).

    `bg` (opaque) is baked around the semicircle so the cap's rounded edge shows even
    when it sits over a solid periwinkle separator we can't otherwise paint. Returns
    (path, total_cols).
    """
    ch = cellh * SS
    H = rows * ch
    capcols = round_cap_cols(rows, cellw, cellh)
    wcap = capcols * cellw * SS
    wgap = gap_cols * cellw * SS
    W = wgap + wcap
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if bg is not None:
        d.rectangle([0, 0, W, H], fill=bg)  # gap + the cap's outer corners
    if side == "l":
        # left semicircle centered on the cap's RIGHT edge (flat side faces right)
        cx = wgap + wcap
        d.pieslice([cx - wcap, 0, cx + wcap, H], 90, 270, fill=color)
    else:
        # right semicircle centered on the cap's LEFT edge (flat side faces left)
        d.pieslice([-wcap, 0, wcap, H], -90, 90, fill=color)
    total = gap_cols + capcols
    img = img.resize((total * cellw, rows * cellh), Image.LANCZOS)
    save_atomic(img, path)
    return path, total, capcols


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--color", default="ff9900")
    p.add_argument("--cols", type=int, default=48)
    p.add_argument("--elbow-cols", type=int, default=5,
                   help="width of the small left elbow caps (cell-based bar fills the rest)")
    p.add_argument("--stem-rows", type=int, default=1,
                   help="rows the stem (with inner fillet) descends below the 2-row bar. "
                        "MUST match the prompt's _LCARS_FRAME = bar(2) + stem-rows. Default 1.")
    p.add_argument("--cellw", type=int, default=19)
    p.add_argument("--cellh", type=int, default=38)
    p.add_argument("--bar-rows", type=int, default=BAR_ROWS,
                   help="rows the horizontal bar is tall for the CORNER elbow "
                        "(nvim tabline is 1). Legacy swoops/elbows stay 2.")
    p.add_argument("--stem-cols", type=int, default=STEM_COLS,
                   help="columns the stem is wide for the CORNER elbow "
                        "(nvim: number-gutter width). Legacy swoops/elbows stay 1.")
    p.add_argument("--outdir", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "assets"))
    p.add_argument("--corner-bg", default=None,
                   help="HEX fill baked into the CORNER elbows' outer rounded-corner "
                        "sliver (e.g. 000000). Lets the elbow show its curve over window "
                        "separators / other panes we can't paint. Default: transparent.")
    a = p.parse_args()

    os.makedirs(a.outdir, exist_ok=True)
    color = hex_rgba(a.color)
    chex = a.color.lstrip("#").lower()
    bghex = a.corner_bg.lstrip("#").lower() if a.corner_bg else None

    # Legacy wide swoops (whole bar baked into the PNG) -- kept for the current prompt.
    for orient, flip in (("top", False), ("bottom", True)):
        name = asset_name("swoop", chex, a.cols, BAR_ROWS + a.stem_rows,
                          a.cellw, a.cellh, orient=orient, facing="left")
        print("wrote:", make_swoop(os.path.join(a.outdir, name), color,
                                   a.cols, a.stem_rows, a.cellw, a.cellh, flip))

    # Cell-based approach: a small left elbow cap (rounded corner + inner fillet + a
    # 1-row stem stub) + a right round cap; the flat bar fill is drawn as terminal cells
    # by the prompt, and the stem continues below the image as a background cell.
    for orient, flip in (("top", False), ("bottom", True)):
        name = asset_name("elbow", chex, a.elbow_cols, BAR_ROWS + a.stem_rows,
                          a.cellw, a.cellh, orient=orient, facing="left")
        print("wrote:", make_swoop(os.path.join(a.outdir, name), color,
                                   a.elbow_cols, a.stem_rows, a.cellw, a.cellh, flip))

    # Divider elbows: horizontal mirror of the above (outer rounded corner + stem on the
    # RIGHT edge). Used at a pane's divider-facing edge so the bar sweeps down into the
    # kitty border (set to the bar color), forming a double swoop across a vsplit.
    for orient, flip in (("top", False), ("bottom", True)):
        name = asset_name("elbow", chex, a.elbow_cols, BAR_ROWS + a.stem_rows,
                          a.cellw, a.cellh, orient=orient, facing="right")
        print("wrote:", make_swoop(os.path.join(a.outdir, name), color,
                                   a.elbow_cols, a.stem_rows, a.cellw, a.cellh, flip,
                                   mirror=True))

    # 1-row footer elbow (bar_rows=1, stem_rows=1 = 2 rows total): bottom-left only.
    # The extra stem row provides the inner concave fillet; it overlaps 1 row into content.
    for orient, flip in (("bottom", True),):
        name = asset_name("elbow", chex, a.elbow_cols, 2,
                          a.cellw, a.cellh, orient=orient, facing="left")
        print("wrote:", make_swoop(os.path.join(a.outdir, name), color,
                                   a.elbow_cols, 1, a.cellw, a.cellh, flip,
                                   bar_rows=1))

    # Round vertical bar caps — 2-row (header/top) and 1-row (footer).
    for cap_rows in (2, 1):
        cap_cols = round_cap_cols(cap_rows, a.cellw, a.cellh)
        for facing, mirror in (("right", False), ("left", True)):
            name = asset_name("cap", chex, cap_cols, cap_rows, a.cellw, a.cellh,
                              orient="round", facing=facing)
            path, cols = make_cap(os.path.join(a.outdir, name), color, cap_rows,
                                  a.cellw, a.cellh, mirror=mirror)
            print(f"wrote: {path}  (cap width = {cols} cols)")

    # Corner elbow for the nvim chrome: a short bar (default 1 row) whose left end
    # rounds down into a wide stem (= number-gutter width). Width = stem + 2 cols so
    # the inner fillet (bar bottom meeting the buffer area, right of the stem) is
    # captured; everything below/right of the fillet is transparent so the tabline
    # pills and gutter show through. corner-tl = top-left, corner-bl = bottom-left.
    corner_cols = a.stem_cols + 2
    corner_bg = hex_rgba(a.corner_bg) if a.corner_bg else None
    for orient, flip in (("top", False), ("bottom", True)):
        name = asset_name("corner", chex, corner_cols, a.bar_rows + a.stem_rows,
                          a.cellw, a.cellh, orient=orient, facing="left", bg=bghex)
        print("wrote:", make_swoop(os.path.join(a.outdir, name), color,
                                   corner_cols, a.stem_rows, a.cellw, a.cellh, flip,
                                   bar_rows=a.bar_rows, stem_cols=a.stem_cols,
                                   corner_bg=corner_bg))

    # 1-row channel end-caps for split separators (the flat run between them is drawn as
    # periwinkle cells). Four variants distinguished by facing + leading gap:
    #   left/gap1  : off the left rail (was hcap-l)
    #   right/gap0 : rounds the far-right end (was hcap-r)
    #   left/gap0  : gutterless editor-edge cap, no gap (was cap-left1)
    #   right/gap1 : left-pane terminator before a vsplit neighbour's elbow (was cap-r-gap)
    hcap_cols = round_cap_cols(1, a.cellw, a.cellh)
    for side, facing, gap in (("l", "left", 1), ("r", "right", 0),
                              ("l", "left", 0), ("r", "right", 1)):
        name = asset_name("hcap", chex, hcap_cols, 1, a.cellw, a.cellh,
                          orient="round", facing=facing, gap=gap, bg=bghex)
        path, total, capcols = make_hcap(os.path.join(a.outdir, name), color,
                                         a.cellw, a.cellh, side, gap_cols=gap, bg=corner_bg)
        print(f"wrote: {path}  ({total} cols, cap {capcols})")


if __name__ == "__main__":
    main()
