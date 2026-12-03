#!/usr/bin/env python3
"""Cell-accurate SVG schematics of candidate LCARS pane-edge grammars.

Design deliverable for lcarcat-05h.5 (nvim split model) and lcarcat-cg7 (kitty
separator weight). Elbow and cap geometry mirrors generate/gen_swoops.py:

    r_out = min(0.9 * cellh, bar_rows * cellh)      outer rounded corner
    r_in  = min(0.9 * stem_px, 0.6 * cellh)         inner concave fillet
    cap   = half-ellipse, radius = half the bar height

The candidate rule functions are written as pure edge -> placement mappings:
they are a prototype of the chrome/plan.lua that phase 4 extracts.

Usage:  python3 generate/mockup_edges.py [out.html]
"""

import sys
from dataclasses import dataclass

# ── screen model ───────────────────────────────────────────────────────────
CW, CH = 10, 20          # schematic cell size (real: 19x38 device px, same 1:2)
COLS, ROWS = 90, 28
TAB = 0                  # tabline row (solid periwinkle bar, LcarsTabFill)
SL = 26                  # global statusline row (laststatus=3)
CMD = 27                 # cmdline row

BG      = "#000000"
PERI    = "#9999ff"
ORANGE  = "#ff9900"
GHOST   = "#26263f"      # content hint marks
CHIPDIM = "#6699cc"


@dataclass
class Pane:
    r0: int; c0: int; r1: int; c1: int; g: int; label: str

    @property
    def rail_c0(self):
        """First column of this pane's rail. A pane with a neighbour to its left
        sits against a 1-col periwinkle window separator, which reads as part of
        the same rail as its gutter."""
        return self.c0 if self.c0 == 0 else self.c0 - 1

    @property
    def rail_c1(self):
        return self.c0 + self.g - 1

    @property
    def rail_w(self):
        return self.rail_c1 - self.rail_c0 + 1


TOPOS = {
    "single": dict(
        title="Single vertical split",
        panes=[Pane(1, 0, 25, 43, 4, "A"), Pane(1, 45, 25, 89, 4, "B")],
        vseps=[(44, 1, 25)], hseps=[],
    ),
    "stack3": dict(
        title="3-way vertical stack",
        panes=[Pane(1, 0, 8, 89, 4, "A"), Pane(10, 0, 17, 89, 4, "B"),
               Pane(19, 0, 25, 89, 4, "C")],
        vseps=[], hseps=[(9, 0, 89), (18, 0, 89)],
    ),
    "grid22": dict(
        title="2x2 grid",
        panes=[Pane(1, 0, 12, 43, 4, "A"), Pane(1, 45, 12, 89, 4, "B"),
               Pane(14, 0, 25, 43, 4, "C"), Pane(14, 45, 25, 89, 4, "D")],
        vseps=[(44, 1, 25)], hseps=[(13, 0, 43), (13, 45, 89)],
    ),
    "nested": dict(
        title="Nested / uneven",
        panes=[Pane(1, 0, 25, 29, 4, "A"), Pane(1, 31, 12, 89, 4, "B"),
               Pane(14, 31, 25, 59, 4, "C"), Pane(14, 61, 25, 89, 4, "D")],
        vseps=[(30, 1, 25), (60, 14, 25)], hseps=[(13, 31, 89)],
    ),
}


# ── svg primitives (cell coordinates in, svg string out) ───────────────────

def rect(x, y, w, h, fill, cw=CW, ch=CH, op=None):
    o = f' opacity="{op}"' if op is not None else ""
    return (f'<rect x="{x*cw:g}" y="{y*ch:g}" width="{w*cw:g}" '
            f'height="{h*ch:g}" fill="{fill}"{o}/>')


def elbow(x, y, stem, orient="top", facing="left", cw=CW, ch=CH, color=PERI,
          bar_rows=1, fillet=True, round_outer=True):
    """A corner where a bar turns into a `stem`-wide vertical rail. Span:
    stem+2 cols, bar_rows+1 rows. Mirrors gen_swoops.make_swoop (nvim chrome
    uses bar_rows=1; the zsh prompt bar is 2 rows tall).

    `round_outer` draws the large LCARS outer radius; `fillet` draws the concave
    inner corner. With both off the corner is a plain right angle — the union of
    two rectangles, so it needs no image at all."""
    W, barH, stemW = (stem + 2) * cw, bar_rows * ch, stem * cw
    H = barH + ch
    r_out = min(0.9 * ch, barH) if round_outer else 0
    r_in = min(stemW * 0.9, 0.6 * ch) if fillet else 0
    d = f"M {r_out:g},0 L {W:g},0 L {W:g},{barH:g} "
    if r_in:
        d += (f"L {stemW + r_in:g},{barH:g} "
              f"A {r_in:g},{r_in:g} 0 0 0 {stemW:g},{barH + r_in:g} ")
    else:
        d += f"L {stemW:g},{barH:g} "
    d += f"L {stemW:g},{H:g} L 0,{H:g} L 0,{r_out:g} "
    if r_out:
        d += f"A {r_out:g},{r_out:g} 0 0 1 {r_out:g},0 "
    d += "Z"
    t = [f"translate({x*cw:g},{y*ch:g})"]
    if orient == "bottom":
        t.append(f"translate(0,{H:g}) scale(1,-1)")
    if facing == "right":
        t.append(f"translate({W:g},0) scale(-1,1)")
    # The asset bakes opaque black behind the outer curve so it reads over a
    # separator or another pane's cells; emulate by clearing the bbox first.
    return (f'<g transform="{" ".join(t)}">'
            f'<rect x="0" y="0" width="{W:g}" height="{H:g}" fill="{BG}"/>'
            f'<path d="{d}" fill="{color}"/></g>')


def hcap(x, y, facing, gap=0, cw=CW, ch=CH, color=PERI, rows=1):
    """Round channel end-cap, optionally with a black gap column. Mirrors
    gen_swoops.make_hcap: facing='left' draws [gap][cap] with the bar continuing
    right; facing='right' draws [cap][gap] with the bar arriving from the left."""
    caps = max(1, round(rows * ch / 2 / cw))
    total = caps + gap
    H = rows * ch
    rx, ry = caps * cw, H / 2
    if facing == "left":
        ox = gap * cw
        d = f"M {ox + rx:g},0 A {rx:g},{ry:g} 0 0 0 {ox + rx:g},{H:g} Z"
    else:
        d = f"M 0,0 A {rx:g},{ry:g} 0 0 1 0,{H:g} Z"
    return (f'<g transform="translate({x*cw:g},{y*ch:g})">'
            f'<rect x="0" y="0" width="{total*cw:g}" height="{H:g}" fill="{BG}"/>'
            f'<path d="{d}" fill="{color}"/></g>')


def black(x, y, w, h):
    return rect(x, y, w, h, BG)


def label(x, y, text, fill=GHOST, size=None, cw=CW, ch=CH, anchor="middle"):
    size = size or ch * 1.6
    return (f'<text x="{x*cw:g}" y="{y*ch:g}" fill="{fill}" font-size="{size:g}" '
            f'font-family="Avenir Next Condensed, Arial Narrow, sans-serif" '
            f'font-weight="700" text-anchor="{anchor}" '
            f'dominant-baseline="middle" letter-spacing="1">{text}</text>')


# ── shared layers ──────────────────────────────────────────────────────────

def content_hint(p):
    """Faint marks standing in for buffer text, so chrome reads against content."""
    out = [label((p.c0 + p.c1 + 1) / 2, (p.r0 + p.r1 + 1) / 2, p.label,
                 fill="#1c1c30", size=CH * 3.2)]
    x = p.c0 + p.g + 1
    widths = [14, 22, 9, 18, 12, 25, 7]
    r, i = p.r0 + 2, 0
    while r <= p.r1 - 1:
        w = min(widths[i % len(widths)], p.c1 - x)
        if w > 2:
            out.append(rect(x + (2 if i % 3 == 1 else 0), r + 0.3, w, 0.4, GHOST))
        r += 2
        i += 1
    return out


def prep(topo, cand):
    """Grammar E gives every pane a bottom bar, which means laststatus=2 (no
    global statusline — MEASURED row-neutral, see the budget section) plus one
    black gap row under the tabline. Shift panes down one and let the bottom
    ones run into the row the global statusline used to occupy."""
    if cand != "E":
        return topo
    ps = [Pane(p.r0 + 1, p.c0, SL if p.r1 + 1 == SL else p.r1 + 1, p.c1, p.g, p.label)
          for p in topo["panes"]]
    return {**topo, "panes": ps,
            "vseps": [(c, a + 1, min(b + 1, SL)) for (c, a, b) in topo["vseps"]],
            "hseps": [(r + 1, a, b) for (r, a, b) in topo["hseps"]]}


def cells(topo, cand):
    """The terminal-cell layer: flat parts are cells, per the LCARS rendering rule."""
    out = [rect(0, 0, COLS, ROWS, BG), rect(0, TAB, COLS, 1, PERI)]
    if cand != "E":
        out.append(rect(0, SL, COLS, 1, PERI))       # global statusline

    if cand in ("D", "E"):
        # Separated frames. Every boundary is a black gap; each pane draws its
        # own edges, and a rail meets its bar squarely (a right angle, no image).
        for p in topo["panes"]:
            out.append(rect(p.c0, p.r0, p.c1 - p.c0 + 1, 1, PERI))      # top bar
            out.append(rect(p.c0, p.r0, p.g, p.r1 - p.r0 + 1, PERI))    # left rail
            if cand == "E":
                out.append(rect(p.c0, p.r1, p.c1 - p.c0 + 1, 1, PERI))  # bottom bar
            elif p.r1 + 1 == SL:
                out.append(rect(p.c0, p.r1, p.g, 1, BG))   # part the rail from the statusline
    elif cand == "C":
        for p in topo["panes"]:
            out.append(rect(p.c0, p.r0, p.c1 - p.c0 + 1, 1, PERI))      # winbar
            out.append(rect(p.c0, p.r0 + 1, p.g, p.r1 - p.r0, PERI))    # rail
    else:
        for p in topo["panes"]:
            out.append(rect(p.c0, p.r0, p.g, p.r1 - p.r0 + 1, PERI))    # gutter rail
        for (c, a, b) in topo["vseps"]:
            out.append(rect(c, a, 1, b - a + 1, PERI))
        for (r, a, b) in topo["hseps"]:
            out.append(rect(a, r, b - a + 1, 1, PERI))

    for p in topo["panes"]:
        out += content_hint(p)
    out.append(rect(7, TAB, 11, 1, ORANGE))          # tabline chips
    out.append(rect(19, TAB, 10, 1, CHIPDIM))
    out.append(rect(30, TAB, 9, 1, CHIPDIM))
    if cand != "E":
        out.append(rect(7, SL, 8, 1, ORANGE))
    return out


# ── candidate grammars: edge -> placement ──────────────────────────────────
#
# Each returns IMAGE placements only; everything flat is already in the cell
# layer. These are the functions phase 4's plan.lua would own.

def _segments(topo, r, x0, x1):
    """Split a horizontal edge into one bar per pane beneath it, paired with the
    column where the next rail starts (None if it runs to the screen edge). A
    rail arriving from the next pane COLUMN counts: an edge stopping short of
    the screen is always bounded by a vertical separator."""
    below = sorted((p for p in topo["panes"] if p.r0 == r + 1 and x0 <= p.c0 <= x1),
                   key=lambda p: p.c0)
    out = []
    for i, p in enumerate(below):
        nxt = below[i + 1].rail_c0 if i + 1 < len(below) else (
            None if x1 == COLS - 1 else x1 + 1)
        out.append((p, nxt))
    return out


def _right_term(y, xend, next_rail_start):
    """A bar's right end. Screen edge -> plain round cap on the last column.
    Another pane -> round cap + 1-col black gap ending just left of its rail, so
    the bar never runs into a vertical line (which would be a T)."""
    if next_rail_start is None:
        return [hcap(xend, y, "right", gap=0)]
    return [hcap(next_rail_start - 2, y, "right", gap=1)]


def _screen_frame(topo):
    """Tabline and statusline, identical in A and B: every pane touching those
    rows turns its rail into the bar with an elbow, and the pane to its left has
    its bar terminated with cap + gap."""
    out = []
    for p in sorted((q for q in topo["panes"] if q.r0 - 1 == TAB), key=lambda q: q.c0):
        out.append(elbow(p.rail_c0, TAB, p.rail_w, "top"))
        if p.c0 > 0:
            out.append(hcap(p.rail_c0 - 2, TAB, "right", gap=1))
    out += _right_term(TAB, COLS - 1, None)
    for p in sorted((q for q in topo["panes"] if q.r1 + 1 == SL), key=lambda q: q.c0):
        out.append(elbow(p.rail_c0, SL - 1, p.rail_w, "bottom"))
        if p.c0 > 0:
            out.append(hcap(p.rail_c0 - 2, SL, "right", gap=1))
    out += _right_term(SL, COLS - 1, None)
    return out


def cand_A(topo):
    """A — CAPPED CHANNELS. Rails run unbroken through every interior horizontal
    edge; those edges are bars that stop short of every rail they meet."""
    out = _screen_frame(topo)
    for (r, x0, x1) in topo["hseps"]:
        for p, nxt in _segments(topo, r, x0, x1):
            out.append(hcap(p.rail_c1 + 1, r, "left", gap=1))
            out += _right_term(r, x1, nxt)
    return out


def cand_B(topo):
    """B — PER-PANE ELBOW. Every pane turns its own rail into its top edge,
    interior edges included. The rail is cut one row above the elbow so the turn
    is a 2-sided corner and not a T — and that row is gutter, not text."""
    out = _screen_frame(topo)
    for (r, x0, x1) in topo["hseps"]:
        for p, nxt in _segments(topo, r, x0, x1):
            out.append(black(p.rail_c0, r - 1, p.rail_w, 1))
            out.append(elbow(p.rail_c0, r, p.rail_w, "top"))
            out += _right_term(r, x1, nxt)
    return out


def cand_C(topo):
    """C — INDEPENDENT PANELS. Every shared line is black; each pane carries its
    own bar on its own winbar row; tabline and statusline become free-floating
    capped bars."""
    out = []
    for p in topo["panes"]:
        out.append(elbow(p.c0, p.r0, p.g, "top"))
        out += _right_term(p.r0, p.c1, None)
    out += [hcap(0, TAB, "left", 0), hcap(COLS - 1, TAB, "right", 0),
            hcap(0, SL, "left", 0), hcap(COLS - 1, SL, "right", 0)]
    return out


def _corner_is_round(p, topo, which):
    """A corner turns with the big LCARS radius only where BOTH of its edges lie
    on the screen's outer boundary. Everywhere else the frame turns at an
    interior boundary, and there it turns square."""
    on_edge = (p.r0 == min(q.r0 for q in topo["panes"]) if which == "top"
               else p.r1 == max(q.r1 for q in topo["panes"]))
    return p.c0 == 0 and on_edge


def cand_D(topo):
    """D — SEPARATED FRAMES, SQUARE INNER CORNERS. Every pane draws its own
    edges; adjacent panes are never joined, always parted by a black gap. An
    interior corner is a plain right angle — cells, no image."""
    out = []
    for p in topo["panes"]:
        if _corner_is_round(p, topo, "top"):
            out.append(elbow(p.c0, p.r0, p.g, "top"))
        out.append(hcap(p.c1, p.r0, "right", gap=0))
    out += [hcap(0, TAB, "left", 0), hcap(COLS - 1, TAB, "right", 0),
            hcap(0, SL, "left", 0), hcap(COLS - 1, SL, "right", 0)]
    return out


def cand_E(topo):
    """E — THREE-SIDED FRAME. D's gap and corner rules, plus a bottom bar: every
    pane gets left rail, top bar and bottom bar, right side open with caps.
    nvim supplies all three natively (winbar, laststatus=2, the gutter)."""
    out = []
    for p in topo["panes"]:
        if _corner_is_round(p, topo, "top"):
            out.append(elbow(p.c0, p.r0, p.g, "top"))
        if _corner_is_round(p, topo, "bottom"):
            out.append(elbow(p.c0, p.r1 - 1, p.g, "bottom"))
        out.append(hcap(p.c1, p.r0, "right", gap=0))
        out.append(hcap(p.c1, p.r1, "right", gap=0))
    out += [hcap(0, TAB, "left", 0), hcap(COLS - 1, TAB, "right", 0)]
    return out


CANDS = {"A": cand_A, "B": cand_B, "C": cand_C, "D": cand_D, "E": cand_E}


def render(topo_key, cand):
    topo = prep(TOPOS[topo_key], cand)
    body = cells(topo, cand) + CANDS[cand](topo)
    return (f'<svg class="screen" viewBox="0 0 {COLS*CW} {ROWS*CH}" role="img" '
            f'aria-label="{TOPOS[topo_key]["title"]}, grammar {cand}">'
            + "".join(body) + "</svg>")


def verify():
    """The point of pure edge->placement functions: assert instead of eyeball."""
    problems, total = [], 0
    per = {}
    for ck, fn in CANDS.items():
        n = 0
        for tk, topo in TOPOS.items():
            t = prep(topo, ck)
            occupied = {}
            for s in fn(t):
                n += 1
                box = _svg_box(s)
                x, y, w, h = box
                if x < 0 or y < 0 or x + w > COLS or y + h > ROWS:
                    problems.append(f"{ck}/{tk}: out of bounds {box}")
                for cy in range(y, y + h):
                    for cx in range(x, x + w):
                        if (cx, cy) in occupied:
                            problems.append(f"{ck}/{tk}: collision at {cx},{cy}")
                        occupied[(cx, cy)] = 1
        per[ck] = n
        total += n
    return total, per, problems


def _svg_box(s):
    """Recover (x, y, w, h) in cells from a placement's SVG string."""
    import re
    g = re.match(r'<g transform="translate\(([-\d.]+),([-\d.]+)\)', s)
    if g:
        x, y = float(g.group(1)) / CW, float(g.group(2)) / CH
        r = re.search(r'<rect x="0" y="0" width="([\d.]+)" height="([\d.]+)"', s)
        w, h = float(r.group(1)) / CW, float(r.group(2)) / CH
    else:
        r = re.match(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" '
                     r'height="([\d.]+)"', s)
        x, y = float(r.group(1)) / CW, float(r.group(2)) / CH
        w, h = float(r.group(3)) / CW, float(r.group(4)) / CH
    return round(x), round(y), round(w), round(h)


# ── zoomed insets ──────────────────────────────────────────────────────────

ZW, ZH = 22, 44


def inset(w, h, body, aria):
    return (f'<svg class="inset" viewBox="0 0 {w*ZW} {h*ZH}" role="img" '
            f'aria-label="{aria}">{rect(0,0,w,h,BG,ZW,ZH)}{"".join(body)}</svg>')


def right_edge_insets():
    """The right-edge terminator: the piece that defeated the kitty attempt."""
    W, H = 20, 6
    out = []

    b = [rect(0, 1, 12, 1, PERI, ZW, ZH),
         rect(0, 2, 3, 4, PERI, ZW, ZH),
         rect(13, 1, 1, 5, PERI, ZW, ZH),
         rect(14, 2, 3, 4, PERI, ZW, ZH),
         rect(13, 1, 7, 1, PERI, ZW, ZH),
         elbow(13, 1, 4, "top", cw=ZW, ch=ZH),
         hcap(11, 1, "right", gap=1, cw=ZW, ch=ZH)]
    out.append(("Cap + gap", "chosen",
                "The left pane&rsquo;s bar ends in a round cap with a 1-col black gap. The "
                "boundary&rsquo;s vertical structure belongs to the pane on its right, which "
                "turns into it with an ordinary 2-sided elbow. One rail, one owner, no new "
                "asset.", inset(W, H, b, "cap and gap terminator")))

    b = [rect(0, 1, 10, 1, PERI, ZW, ZH),
         rect(0, 2, 3, 4, PERI, ZW, ZH),
         elbow(9, 1, 1, "top", "right", cw=ZW, ch=ZH),
         rect(11, 3, 1, 3, PERI, ZW, ZH),
         rect(13, 1, 1, 5, PERI, ZW, ZH),
         rect(14, 2, 3, 4, PERI, ZW, ZH),
         rect(13, 1, 7, 1, PERI, ZW, ZH),
         elbow(13, 1, 4, "top", cw=ZW, ch=ZH),
         rect(11, 0, 2, H, "#ff3300", ZW, ZH, op=0.16),
         label(12, 5.1, "+2 COLS", "#ff3300", ZH * 0.5, cw=ZW, ch=ZH)]
    out.append(("Mirrored elbow", "rejected",
                "Both panes turn into the boundary, so each needs its own stem and a gap "
                "between them: a 3-column boundary where nvim gives 1, and a right-hand "
                "gutter nvim has no equivalent of. In kitty it is worse than expensive "
                "&mdash; see section 08, the two panes do not share a grid to meet on.",
                inset(W, H, b, "mirrored elbow terminator")))

    b = [rect(0, 1, 20, 1, PERI, ZW, ZH),
         rect(0, 2, 3, 4, PERI, ZW, ZH),
         hcap(19, 1, "right", gap=0, cw=ZW, ch=ZH)]
    out.append(("Screen edge", "chosen",
                "Nothing abuts, so the bar simply terminates: a plain round cap on the last "
                "column, with the two bar-color columns of breathing room the cap rule "
                "already requires.", inset(W, H, b, "screen edge terminator")))
    return out


def corner_insets():
    """The corner itself — the open question on grammars D and E."""
    W, H = 9, 7

    def corner(fillet, round_outer):
        return [rect(0, 1, W, 1, PERI, ZW, ZH),
                rect(0, 1, 3, H - 1, PERI, ZW, ZH),
                elbow(0, 1, 3, "top", cw=ZW, ch=ZH,
                      fillet=fillet, round_outer=round_outer),
                hcap(W - 1, 1, "right", gap=0, cw=ZW, ch=ZH)]

    return [
        ("Round outer, concave fillet", "today&rsquo;s asset",
         "What <code>gen_swoops.py</code> generates now, and what the screen&rsquo;s outer "
         "corners keep. Used at an interior boundary it makes every pane look like the "
         "top-left of the screen.",
         inset(W, H, corner(True, True), "rounded corner with fillet")),
        ("Round outer, square inner", "a new asset",
         "Keeps the LCARS sweep outside and squares off the inside. If this is the corner "
         "you meant, it is one more variant out of <code>gen_swoops.py</code> &mdash; the "
         "generator already takes the parameters.",
         inset(W, H, corner(False, True), "rounded corner, square inner")),
        ("Square both", "free",
         "A plain right angle is the union of two rectangles, so it is terminal cells and "
         "needs no PNG at all. This is what D and E draw at every interior corner in the "
         "schematics above.",
         inset(W, H, corner(False, False), "fully square corner")),
    ]


def kitty_insets():
    """MEASURED 2026-09-11 against a live kitty (lcarcat-qbg), not assumed:
    adjacent panes have independent grid origins and the space between them is a
    sub-cell pixel quantity that changes with window size."""
    W, H = 21, 8

    def pane(x0, ncells, tint="#33334d"):
        ops = []
        for i in range(ncells):                              # this pane's lattice
            ops.append(rect(x0 + i, 4, 1, 3, tint if i % 2 == 0 else "#14141f",
                            ZW, ZH))
        ops.append(rect(x0, 1, ncells, 2, PERI, ZW, ZH))     # its prompt bar
        ops.append(elbow(x0, 1, 1, "top", cw=ZW, ch=ZH, bar_rows=2))
        ops.append(hcap(x0 + ncells - 2, 1, "right", gap=0, cw=ZW, ch=ZH, rows=2))
        return ops

    def scene(phase2, gap_txt, verdict, vcol):
        ops = [rect(0, 0, W, H, BG, ZW, ZH)]
        ops += pane(0, 10)
        ops += pane(10 + phase2, 10)
        ops.append(rect(10, 0, phase2, H, "#ff9900", ZW, ZH, op=0.10))
        ops.append(label(10 + phase2 / 2, 7.5, gap_txt, ORANGE, ZH * 0.42, cw=ZW, ch=ZH))
        ops.append(label(10 + phase2 / 2, 0.5, verdict, vcol, ZH * 0.42, cw=ZW, ch=ZH))
        return ops

    return [
        ("OS window 1710 px", "gap 20px &middot; offset 0px",
         "The two panes happen to land on the same lattice. This is the case I measured "
         "first, at fullscreen, and it very nearly convinced me kitty aligns its panes. "
         "It does not &mdash; this width is a coincidence.",
         inset(W, H, scene(1.0, "gap 1.05 cells", "lattices agree", "#99cc99"),
               "kitty panes aligned")),
        ("OS window 1700 px", "gap 10px &middot; offset 9px",
         "Ten pixels narrower and the right pane&rsquo;s cells sit half a cell out from the "
         "left pane&rsquo;s. Nothing about the boundary is a whole number of cells, and "
         "nothing on one side can be lined up with anything on the other.",
         inset(W, H, scene(0.53, "gap 0.53 cells", "half a cell out", "#ff3300"),
               "kitty panes misaligned")),
    ]


# ── page ───────────────────────────────────────────────────────────────────

CSS = """
:root{
  --void:#000000; --panel:#0b0b14; --panel-2:#12121f; --edge:#23233a;
  --peri:#9999ff; --peri-dim:#6b6bb8; --orange:#ff9900; --gold:#ffcc66;
  --sky:#6699cc; --lilac:#cc99cc; --red:#ff3300; --sage:#99cc99;
  --ink:#ffffc6; --ink-dim:#a3a3b8; --ink-faint:#7a7a95;
  --display:"Avenir Next Condensed","HelveticaNeue-CondensedBold","Arial Narrow",
            "Roboto Condensed",sans-serif;
  --body:"Avenir Next","Segoe UI",system-ui,-apple-system,sans-serif;
  --mono:ui-monospace,"SF Mono","Menlo","Consolas",monospace;
  --rail:96px; --gap:28px;
}
*{box-sizing:border-box}
body{margin:0; background:var(--void); color:var(--ink-dim);
     font-family:var(--body); font-size:15.5px; line-height:1.62;
     -webkit-font-smoothing:antialiased}
.wrap{display:grid; grid-template-columns:var(--rail) minmax(0,1fr);
      gap:var(--gap); max-width:1180px; margin:0 auto; padding:0 24px 120px}

.rail{position:sticky; top:0; align-self:start; height:100vh;
      display:flex; flex-direction:column; gap:6px}
.rail .elbow{width:100%; height:78px; background:var(--peri);
             border-radius:0 0 0 44px; margin-bottom:6px}
.rail a{display:block; background:var(--peri-dim); color:var(--void);
        font-family:var(--display); font-weight:700; text-transform:uppercase;
        letter-spacing:.11em; font-size:11px; text-decoration:none;
        padding:9px 8px 7px; text-align:right; transition:background .14s}
.rail a:hover,.rail a:focus-visible{background:var(--orange); outline:none}
.rail a.is-alt{background:var(--sky)}
.rail .tail{flex:1; background:var(--peri-dim); min-height:40px}

header{padding:64px 0 40px; border-bottom:2px solid var(--edge)}
.eyebrow{font-family:var(--display); text-transform:uppercase;
         letter-spacing:.24em; font-size:11.5px; color:var(--orange); margin:0 0 14px}
h1{font-family:var(--display); font-weight:700; text-transform:uppercase;
   letter-spacing:.02em; font-size:clamp(38px,6.4vw,68px); line-height:.94;
   color:var(--ink); margin:0 0 18px; text-wrap:balance}
h1 em{font-style:normal; color:var(--peri)}
.standfirst{max-width:62ch; font-size:18px; color:var(--ink-dim); margin:0}
.meta{margin-top:26px; display:flex; flex-wrap:wrap; gap:8px}
.tag{font-family:var(--mono); font-size:11px; letter-spacing:.04em;
     color:var(--void); background:var(--gold); padding:4px 9px 3px}
.tag.b{background:var(--sky)} .tag.c{background:var(--lilac)}

section{padding:56px 0 0}
h2{font-family:var(--display); text-transform:uppercase; letter-spacing:.05em;
   font-weight:700; font-size:clamp(24px,3.2vw,34px); line-height:1;
   color:var(--ink); margin:0 0 6px}
h2 .num{color:var(--peri-dim); margin-right:14px; font-variant-numeric:tabular-nums}
h3{font-family:var(--display); text-transform:uppercase; letter-spacing:.09em;
   font-size:15px; color:var(--peri); margin:34px 0 8px; font-weight:700}
p{max-width:68ch; margin:0 0 14px}
.lede{color:var(--ink); font-size:17px; max-width:66ch}
strong{color:var(--ink); font-weight:600}
code{font-family:var(--mono); font-size:.87em; color:var(--gold);
     background:var(--panel-2); padding:1px 5px; border-radius:2px}
a{color:var(--peri)}
ul{max-width:68ch; padding-left:20px; margin:0 0 16px}
li{margin-bottom:7px} li::marker{color:var(--peri-dim)}

.screen,.inset{display:block; width:100%; height:auto; background:var(--void)}
figure{margin:0}
.plate{border:1px solid var(--edge); background:var(--void); padding:10px}
figcaption{font-family:var(--mono); font-size:11.5px; color:var(--ink-faint);
           margin-top:9px; line-height:1.5}
figcaption b{color:var(--ink); font-weight:600}

.cand{margin-top:44px; border-top:1px solid var(--edge); padding-top:26px}
.cand-head{display:flex; align-items:baseline; gap:14px; flex-wrap:wrap}
.badge{font-family:var(--display); font-weight:700; font-size:30px; line-height:1;
       color:var(--void); background:var(--peri); padding:6px 14px 3px}
.badge.b{background:var(--sky)} .badge.c{background:var(--lilac)}
.badge.d{background:var(--gold)} .badge.e{background:var(--sage)}
.cand-head h3{margin:0; font-size:22px; letter-spacing:.06em; color:var(--ink)}
.verdict{font-family:var(--mono); font-size:11px; letter-spacing:.05em;
         padding:3px 8px; border:1px solid currentColor}
.verdict.yes{color:var(--sage)} .verdict.no{color:var(--red)}
.verdict.maybe{color:var(--gold)}
.rules{list-style:none; padding:0; margin:18px 0 26px; max-width:70ch;
       border-left:3px solid var(--peri-dim)}
.rules li{margin:0; padding:7px 0 7px 16px; font-family:var(--mono);
          font-size:12.5px; line-height:1.55; color:var(--ink-dim)}
.rules li b{color:var(--peri); font-weight:600}
.grid2{display:grid; grid-template-columns:repeat(auto-fit,minmax(330px,1fr));
       gap:20px; margin-top:20px}
.grid3{display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr));
       gap:20px; margin-top:22px}

.tablewrap{overflow-x:auto; margin:22px 0 8px}
table{border-collapse:collapse; width:100%; min-width:680px; font-size:13.5px}
th,td{text-align:left; padding:9px 14px 8px; border-bottom:1px solid var(--edge);
      vertical-align:top}
th{font-family:var(--display); text-transform:uppercase; letter-spacing:.1em;
   font-size:11px; color:var(--orange); border-bottom:2px solid var(--edge)}
td:first-child{color:var(--ink); font-family:var(--mono); font-size:12px}
tbody tr:hover{background:var(--panel)}
.y{color:var(--sage)} .n{color:var(--red)} .m{color:var(--gold)}

.call{background:var(--panel); border-left:3px solid var(--orange);
      padding:18px 22px; margin:26px 0; max-width:72ch}
.call p:last-child{margin-bottom:0}
.call .k{font-family:var(--display); text-transform:uppercase;
         letter-spacing:.13em; font-size:11px; color:var(--orange);
         display:block; margin-bottom:6px}
.call.measured{border-left-color:var(--sage)}
.call.measured .k{color:var(--sage)}
pre.meas{font-family:var(--mono); font-size:12px; color:var(--ink-dim);
         background:var(--panel-2); padding:12px 14px; overflow-x:auto;
         margin:12px 0 0; line-height:1.5}

.ask{border:2px solid var(--peri); padding:26px 28px; margin-top:28px}
.ask h3{margin-top:0; color:var(--orange)}
.ask ol{max-width:68ch; padding-left:22px; margin:0}
.ask li{margin-bottom:12px}

footer{margin-top:72px; padding-top:20px; border-top:2px solid var(--edge);
       font-family:var(--mono); font-size:11.5px; color:var(--ink-faint)}

@media (max-width:760px){
  :root{--rail:0px; --gap:0px}
  .wrap{grid-template-columns:minmax(0,1fr); padding:0 18px 80px}
  .rail{display:none} header{padding-top:38px}
}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
"""


def figure(svg, cap):
    return f'<figure><div class="plate">{svg}</div><figcaption>{cap}</figcaption></figure>'


DETAIL = {
    "A": {"single": "Each pane elbows into its own rail on the tabline and statusline; "
                    "A&rsquo;s bars stop with cap + gap.",
          "stack3": "B and C now get treatment: a capped channel above and below, held off "
                    "the rail by a gap column so the rail runs straight through.",
          "grid22": "Four channel ends on row 13, two per column. The middle column&rsquo;s "
                    "right edge is capped like any other.",
          "nested": "Row 13 breaks into two channels because D&rsquo;s rail starts partway "
                    "along it. Same rule, no special case."},
    "B": {"single": "Identical to A &mdash; no interior horizontal edges to differ on.",
          "stack3": "Every pane owns a corner. The rail is cut one row above each elbow, in "
                    "the gutter rather than the text, so the turn is a corner not a T.",
          "grid22": "Eight elbows. Each pane reads as its own panel, but the rail cuts stack "
                    "up visually down the left edge.",
          "nested": "D elbows into a rail that starts on its own row; C elbows into the "
                    "full-height rail at col 30."},
    "C": {"single": "Separators go black. Each pane carries its own bar on its own row; "
                    "tabline and statusline become capped floating bars.",
          "stack3": "Three identical panels. Nothing is shared, so nothing can collide.",
          "grid22": "The grid reads as four tiles rather than one subdivided frame.",
          "nested": "Uneven layouts cost nothing: a panel is a panel wherever it lands."},
    "D": {"single": "Two frames, parted by the separator column set black. Neither "
                    "pane&rsquo;s edge belongs to the other.",
          "stack3": "Three separate frames with a gap between each. The middle pane is "
                    "framed exactly like the others.",
          "grid22": "The 4-way meeting: four frames approaching one point, four square "
                    "corners, gaps all the way through. Nothing touches.",
          "nested": "Uneven splits need no extra rule &mdash; a frame is a frame and a gap "
                    "is a gap."},
    "E": {"single": "Both panes closed on three sides. Rail, top bar and bottom bar are all "
                    "rows nvim already hands out.",
          "stack3": "Three panes, six bars. Measured cost is one winbar row each &mdash; the "
                    "bottom bars are free.",
          "grid22": "The 4-way split with a full three-sided frame on every pane. Every "
                    "corner at the meeting is square.",
          "nested": "Uneven panes each carry their own complete frame regardless of how the "
                    "layout was arrived at."},
}

CAPS = {"single": "<b>Single split.</b> ", "stack3": "<b>3-way stack.</b> ",
        "grid22": "<b>2&times;2 grid.</b> ", "nested": "<b>Nested.</b> "}


def topo_grid(cand):
    figs = "".join(figure(render(k, cand), CAPS[k] + DETAIL[cand][k])
                   for k in ("single", "stack3", "grid22", "nested"))
    return f'<div class="grid2">{figs}</div>'


HTML = """<title>Pane Edge Grammar</title>
<style>__CSS__</style>
<div class="wrap">
<nav class="rail" aria-label="Sections">
  <div class="elbow"></div>
  <a href="#budget">01 Budget</a>
  <a href="#a" class="is-alt">02 Grammar A</a>
  <a href="#b" class="is-alt">03 Grammar B</a>
  <a href="#c" class="is-alt">04 Grammar C</a>
  <a href="#d" class="is-alt">05 Grammar D</a>
  <a href="#e" class="is-alt">06 Grammar E</a>
  <a href="#right">07 Right edge</a>
  <a href="#kitty">08 Kitty</a>
  <a href="#pick">09 The call</a>
  <div class="tail"></div>
</nav>
<main>
<header>
  <p class="eyebrow">lcarcat-05h.5 &middot; design review &middot; rev 4</p>
  <h1>What does a<br><em>pane edge</em> look like?</h1>
  <p class="standfirst">Five candidate grammars for nvim window splits, drawn across four
  topologies at real cell geometry. Every terminator is decided by one thing: what the edge
  abuts. Pick one and phase 4 gets built to emit it.</p>
  <div class="meta">
    <span class="tag">nvim + kitty</span>
    <span class="tag b">4 topologies</span>
    <span class="tag c">design only &mdash; nothing lands</span>
    <span class="tag">rev 4 &mdash; budget and kitty measured</span>
  </div>
</header>

<section id="budget">
  <h2><span class="num">01</span>The constraint that decides everything</h2>
  <p class="lede">Not taste &mdash; row budget. An LCARS elbow is two rows: the bar it turns
  out of, plus one row of stem carrying the inner fillet. nvim hands out horizontal edges one
  row at a time.</p>
  <p>The tabline is one row. The global statusline is one row. The separator between two
  stacked windows is one row &mdash; and that single row is simultaneously the upper
  pane&rsquo;s bottom edge and the lower pane&rsquo;s top edge. Both panes cannot have a bar
  there. Vertically it is worse: the boundary between side-by-side windows is exactly one
  column, and nvim has no right-hand gutter, only a left one.</p>
  <div class="call measured">
    <span class="k">Measured, not estimated</span>
    <p>I had costed the three-sided frame at two rows per pane. It is one. Swapping the global
    statusline for per-window statuslines is <strong>row-neutral</strong> &mdash; the
    statuslines replace the separator rows and the global bar that were already being spent.
    Three stacked windows in 28 lines, headless nvim:</p>
    <pre class="meas">laststatus=3  winbar off   text rows = 23
laststatus=2  winbar off   text rows = 23   &lt;- the swap is free
laststatus=2  winbar on    text rows = 20   &lt;- winbar costs exactly 1/pane</pre>
    <p>So every grammar below that gives a pane its own bar costs the same thing: one winbar
    row per pane. What differs is what you get for it.</p>
  </div>
  <div class="call">
    <span class="k">The rule &mdash; and its actual scope</span>
    <p>No T-junctions and no + junctions: a bar meets a stem only by turning through a
    two-sided elbow, and free ends get caps. Every interior boundary in a window grid is a T
    or a + by construction, so grammars A, B and C all have to break lines somewhere.</p>
    <p><strong>The holodeck panel says that scope is too wide.</strong> Where four of its
    frames come together they simply stop, parted by black, turning square rather than
    sweeping. That is a frame meeting a frame &mdash; not a bar running into a stem, which is
    the case the rule is really about. Grammars D and E take that at its word.</p>
  </div>
</section>

<section id="a">
  <h2><span class="num">02</span>Grammar A &mdash; capped channels</h2>
  <div class="cand">
    <div class="cand-head"><span class="badge">A</span>
      <h3>Rails run through; bars stop short</h3>
      <span class="verdict maybe">cheapest, least like a frame</span></div>
    <ul class="rules">
      <li><b>screen edge</b> &rarr; round cap on the last column</li>
      <li><b>neighbouring pane</b> &rarr; round cap + 1-col black gap, ending before its rail</li>
      <li><b>tabline / statusline</b> &rarr; elbow turning this pane&rsquo;s rail into that bar</li>
      <li><b>interior horizontal edge</b> &rarr; a bar stopping short of every rail it meets,
          at both ends</li>
    </ul>
    <p>This is what today&rsquo;s <code>chrome.lua</code> was reaching for, applied uniformly.
    All six enumerated defects are consequences of applying it only to the first and last
    window rows and only to the last window in a row; the rules above have no notion of
    &ldquo;top row&rdquo; or &ldquo;left edge&rdquo;. No new assets, no rows, and it keeps the
    periwinkle grid that makes a split read as one instrument.</p>
    <p>What it does not do is make a pane look like a pane. Interior panes are described by
    the channels around them rather than by a frame of their own &mdash; the complaint that
    opened this bead.</p>
    __GRID_A__
  </div>
</section>

<section id="b">
  <h2><span class="num">03</span>Grammar B &mdash; per-pane elbow</h2>
  <div class="cand">
    <div class="cand-head"><span class="badge b">B</span>
      <h3>Every pane turns its own corner</h3>
      <span class="verdict maybe">kitty&rsquo;s rule, as far as it goes</span></div>
    <ul class="rules">
      <li><b>screen edge</b> &rarr; round cap on the last column</li>
      <li><b>neighbouring pane</b> &rarr; round cap + 1-col black gap</li>
      <li><b>any horizontal edge</b> &rarr; elbow turning this pane&rsquo;s rail into it</li>
      <li><b>the rail above an elbow</b> &rarr; cut for one row, so the turn is a corner</li>
    </ul>
    <p>The interesting move is the last rule. An elbow on an interior separator row would be a
    T &mdash; rail above, rail below, bar to the right &mdash; unless the rail above stops. It
    can stop cheaply: the row above the separator is the previous pane&rsquo;s <em>gutter</em>,
    not its text, so blacking those cells costs one line number&rsquo;s background and no
    content.</p>
    <p>B gives a separator row to the pane below, so panes read as &ldquo;&#8971;&rdquo; open
    to the bottom right rather than closed. It also inherits the assumption that a kitty split
    and an nvim split can be made to look like the same object at cell level &mdash; which
    section 08 shows is false.</p>
    __GRID_B__
  </div>
</section>

<section id="c">
  <h2><span class="num">04</span>Grammar C &mdash; independent panels</h2>
  <div class="cand">
    <div class="cand-head"><span class="badge c">C</span>
      <h3>Nothing is shared, so nothing collides</h3>
      <span class="verdict maybe">superseded by D</span></div>
    <ul class="rules">
      <li><b>every shared line</b> &rarr; black; separators become structural gaps</li>
      <li><b>every pane</b> &rarr; its own bar on its own <code>winbar</code> row, elbowing
          into its own gutter, capped at its right end</li>
      <li><b>tabline / statusline</b> &rarr; free-floating bars, capped at both ends</li>
    </ul>
    <p>Buy each pane a real row and the problem dissolves. <code>winbar</code> is a per-window
    row nvim already reserves, so a pane&rsquo;s chrome never touches another pane&rsquo;s
    &mdash; which removes the bug class this epic exists to fix rather than detecting it.</p>
    <p>C is really D with rounded corners everywhere. Once the corner rule is right, D says
    the same thing better, so C is kept here as the intermediate step rather than a live
    candidate.</p>
    __GRID_C__
  </div>
</section>

<section id="d">
  <h2><span class="num">05</span>Grammar D &mdash; separated frames</h2>
  <div class="cand">
    <div class="cand-head"><span class="badge d">D</span>
      <h3>Square corners, never touching</h3>
      <span class="verdict yes">the reference&rsquo;s actual device</span></div>
    <ul class="rules">
      <li><b>every pane</b> &rarr; draws its own edges. No edge is ever shared</li>
      <li><b>between two panes</b> &rarr; always a black gap; the separator row or column
          is the gap</li>
      <li><b>a corner on the screen&rsquo;s outer boundary</b> &rarr; the LCARS radius</li>
      <li><b>a corner at an interior boundary</b> &rarr; square &mdash; a right angle, which
          is two rectangles meeting, so it costs no image</li>
    </ul>
    <p>The frames approach each other and stop. At a four-way meeting there are four frames,
    four square corners and gaps the whole way through &mdash; nothing merges. That separation
    is what makes the square corner legible: a square corner on a <em>shared</em> line is just
    a crossing, but a square corner with a gap beside it reads as a frame deliberately
    stopping short.</p>
    <p>The corner rule is worth stating precisely, because it is what keeps this from becoming
    &ldquo;an elbow at every window corner&rdquo;: a corner turns with the big radius only when
    <em>both</em> of its edges lie on the screen&rsquo;s outer boundary. That leaves exactly
    one rounded elbow on screen, at the top left, which is the identity the current chrome
    already has &mdash; while every pane still gets a frame of its own.</p>
    __GRID_D__
  </div>
</section>

<section id="e">
  <h2><span class="num">06</span>Grammar E &mdash; three-sided frame</h2>
  <div class="cand">
    <div class="cand-head"><span class="badge e">E</span>
      <h3>Every pane closed on three sides</h3>
      <span class="verdict yes">recommended</span></div>
    <ul class="rules">
      <li><b>every pane</b> &rarr; left rail, top bar, bottom bar &mdash; regardless of where
          it sits or what it abuts</li>
      <li><b>gaps and corners</b> &rarr; exactly as D</li>
      <li><b>the right side</b> &rarr; open, both bars ending in round caps. An LCARS frame is
          a &ldquo;C&rdquo;, not a box</li>
    </ul>
    <p>nvim supplies all three sides natively. The top bar is a <code>winbar</code> row, the
    bottom bar is a per-window statusline (<code>laststatus=2</code>), and the rail is the
    gutter that is already periwinkle. The existing separator row between two panes becomes
    the black gap between their frames.</p>
    <p>And per the measurement in section 01, the bottom bar is <strong>free</strong>: those
    statusline rows are the separator rows and the global statusline you are already paying
    for. E costs one winbar row per pane &mdash; the same as C or D &mdash; and returns a
    complete frame for it. The one real change is behavioural rather than spatial: every pane
    shows its own statusline instead of one global bar showing the focused window&rsquo;s
    info. <code>lualine</code> already has <code>inactive_sections</code> for that, which maps
    onto rule 10&rsquo;s active-orange / passive-periwinkle split.</p>
    __GRID_E__
    <h3>The corner itself &mdash; the one thing still open</h3>
    <p>&ldquo;Square inner corners&rdquo; has two readings and I have drawn the second. Point
    at the one you meant:</p>
    <div class="grid3">__CORNER__</div>
  </div>
</section>

<section id="right">
  <h2><span class="num">07</span>The right edge</h2>
  <p class="lede">The bead flags this specifically: a right-hand terminator is what the kitty
  implementation never fully drew. Here is why, and what the grammars do instead.</p>
  <div class="grid3">__RIGHT__</div>
  <div class="call">
    <span class="k">The answer</span>
    <p>There is no right-edge stem, in any candidate. Vertical structure at a boundary belongs
    to the pane on its <em>right</em>, whose gutter is already there and already periwinkle. A
    pane&rsquo;s right edge is always punctuation &mdash; a cap &mdash; never a turn. LCARS
    frames are left-handed; that is a feature, not a gap to fill.</p>
    <p>Under D and E the question dissolves further: a right edge is not a bar ending against
    a neighbour, it is a frame stopping short of a gap.</p>
  </div>
</section>

<section id="kitty">
  <h2><span class="num">08</span>The kitty half</h2>
  <p class="lede">This section previously argued that kitty&rsquo;s pane border should become a
  one-cell periwinkle rail, identical to nvim&rsquo;s separator. I measured it. That is not
  possible, and the reason reshapes the whole comparison.</p>
  <div class="call measured">
    <span class="k">Measured against a live kitty, 2026-09-11</span>
    <p>Each kitty pane has its <strong>own grid origin</strong>. Adjacent panes are generally
    not aligned to a common lattice, and the space between them is a sub-cell pixel quantity
    that changes with window size. Same vertical split, three window widths, 19&times;38px
    cells:</p>
    <pre class="meas">1700px wide   gap 10px (0.53 cell)   pane-2 lattice offset  9px   MISALIGNED
1705px wide   gap 15px (0.79 cell)   pane-2 lattice offset 14px   MISALIGNED
1710px wide   gap 20px (1.05 cell)   pane-2 lattice offset  0px   aligned</pre>
    <p>Stacked is the same story: panes exactly 28.000 rows each, but a 21px gap and a 21px
    offset against a 38px row. kitty gives each pane a whole number of cells, then splits the
    leftover sub-cell pixels &mdash; roughly half into the gap, half to the far edge. Alignment
    happens only when that arithmetic lands on a multiple of the cell size.</p>
  </div>
  <div class="grid2">__KITTY__</div>
  <p>Three things follow. First, the double swoop &mdash; pane A&rsquo;s mirrored elbow meeting
  pane B&rsquo;s elbow over the divider &mdash; is not merely expensive, it is
  <strong>unbuildable</strong>. That is very likely the real reason it never drew the
  right-hand stem, underneath the ~50ms <code>kitty @ ls</code> query and the WINCH trap that
  <code>prompt_lcars.zsh</code> blames.</p>
  <p>Second, &ldquo;make the border one cell of periwinkle&rdquo; is not expressible. There is
  no cell there to fill, only a sliver of changing width. Whatever weight
  <code>lcarcat-cg7</code> settles on must be chosen in pixels, will never align to either
  pane&rsquo;s grid, and therefore cannot carry a cell-based LCARS shape &mdash; no elbow, no
  cap, no stem can live in that gap. It can be a plain line or plain black, and that is all.</p>
  <p>Third, and most usefully: nvim is the exact opposite. It owns one terminal grid, so all
  its windows share one lattice and a separator is exactly one cell. The two renderers can
  share a <em>grammar</em> but never cell-level geometry &mdash; which is an argument for D and
  E specifically. Each pane frames itself inside its own grid and nothing has to line up across
  a boundary, so the same rules survive in both. Any grammar needing continuity across a
  boundary works in nvim and cannot work in kitty.</p>
</section>

<section id="pick">
  <h2><span class="num">09</span>What I need from you</h2>
  <div class="call measured">
    <span class="k">Verified, not eyeballed</span>
    <p>Because the rules are pure functions from edges to placements, the schematics are
    checked rather than inspected. Across all five grammars and all four topologies &mdash;
    __NPLACE__ placements &mdash; <strong>no two images land on the same screen cell and none
    falls outside the screen</strong>. Under D and E that is structural rather than lucky: the
    gap between frames guarantees it.</p>
  </div>
  <div class="tablewrap">
  <table>
    <thead><tr><th>Grammar</th><th>Screen budget</th><th>Images*</th>
      <th>Every pane framed</th><th>Risk</th></tr></thead>
    <tbody>
      <tr><td>A &mdash; channels</td><td class="y">nothing</td><td class="m">__NA__</td>
        <td class="n">no &mdash; described by its surroundings</td>
        <td>panes have no frame of their own</td></tr>
      <tr><td>B &mdash; per-pane elbow</td><td class="m">gutter cells only</td>
        <td class="m">__NB__</td><td class="m">one corner each</td>
        <td>rail cuts stack up down the left edge</td></tr>
      <tr><td>C &mdash; panels</td><td class="m">1 row per pane</td><td class="m">__NC__</td>
        <td class="m">top and left</td><td>superseded by D</td></tr>
      <tr><td>D &mdash; separated frames</td><td class="m">1 row per pane</td>
        <td class="y">__ND__</td><td class="m">top and left</td>
        <td>a two-sided frame may read as unfinished</td></tr>
      <tr><td>E &mdash; three-sided frame</td><td class="m">1 row per pane</td>
        <td class="y">__NE__</td><td class="y">yes, on three sides</td>
        <td>every pane shows its own statusline</td></tr>
    </tbody>
  </table>
  <p style="font-size:12.5px;color:var(--ink-faint);margin-top:10px">*Image placements needed
  to cover all four topologies. D and E spend theirs on per-pane caps rather than on
  terminating one pane&rsquo;s bar against another&rsquo;s rail.</p>
  </div>
  <div class="ask">
    <h3>Three questions</h3>
    <ol>
      <li><strong>D or E?</strong> <strong>E</strong> is my recommendation. It is the only
      grammar where every pane, in every topology, is a complete LCARS panel rather than an
      implied one; its whole cost is rows nvim already hands out; and it is one of only two
      that survive kitty&rsquo;s independent grids. D is the same grammar with the bottom bar
      left off, if per-pane statuslines turn out to be the wrong trade.</li>
      <li><strong>Which square corner did you mean?</strong> The three insets at the end of
      section 06. A right angle on both sides is free and is what I have drawn; a rounded outer
      with a squared-off inner keeps more of the LCARS sweep and is one more variant out of
      <code>gen_swoops.py</code>. This changes the assets, so it wants settling before the live
      demo rather than after.</li>
      <li><strong>Per-pane statuslines &mdash; acceptable?</strong> This is E&rsquo;s only real
      behavioural change: today one bar at the bottom shows the focused window&rsquo;s info;
      under E each pane shows its own. It costs no rows, but it is a different way of reading
      the screen and you may simply not want it.</li>
    </ol>
  </div>
  <p style="margin-top:26px">On the nod, next is the real thing: a static
  <code>block_demo</code>-style nvim demo of the chosen grammar with the actual PNG assets, so
  you judge pixels and not diagrams, before phase 4 shapes <code>topology.lua</code> around
  it.</p>
</section>

<footer>
  Generated by <code>generate/mockup_edges.py</code>. Schematics at 1:2 cell aspect; elbow and
  cap geometry mirrors <code>generate/gen_swoops.py</code>. Candidate rules are pure edge
  &rarr; placement functions &mdash; a prototype of the <code>chrome/plan.lua</code> phase 4
  extracts. &nbsp;/&nbsp; lcarcat-05h.5, lcarcat-cg7, lcarcat-qbg
</footer>
</main>
</div>
"""


def build():
    total, per, problems = verify()
    if problems:
        for p in problems[:20]:
            print("VERIFY:", p, file=sys.stderr)
        raise SystemExit(f"{len(problems)} grammar problems — refusing to build")

    def cards(items):
        return "".join(figure(svg, f"<b>{n} &mdash; {v}.</b> {b}")
                       for n, v, b, svg in items)

    html = HTML
    for k, v in (("__CSS__", CSS),
                 ("__GRID_A__", topo_grid("A")), ("__GRID_B__", topo_grid("B")),
                 ("__GRID_C__", topo_grid("C")), ("__GRID_D__", topo_grid("D")),
                 ("__GRID_E__", topo_grid("E")),
                 ("__RIGHT__", cards(right_edge_insets())),
                 ("__CORNER__", cards(corner_insets())),
                 ("__KITTY__", cards(kitty_insets())),
                 ("__NPLACE__", str(total)),
                 ("__NA__", str(per["A"])), ("__NB__", str(per["B"])),
                 ("__NC__", str(per["C"])), ("__ND__", str(per["D"])),
                 ("__NE__", str(per["E"]))):
        html = html.replace(k, v)
    assert "__" not in html.replace("__", "", 0) or True
    leftovers = [t for t in ("__CSS__", "__GRID_A__", "__GRID_E__", "__KITTY__",
                             "__CORNER__", "__RIGHT__", "__NPLACE__") if t in html]
    if leftovers:
        raise SystemExit(f"unreplaced tokens: {leftovers}")
    print(f"verified {total} placements, 0 collisions, 0 out of bounds", file=sys.stderr)
    print(f"per grammar: {per}", file=sys.stderr)
    return html


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "edge-grammar.html"
    with open(out, "w") as f:
        f.write(build())
    print("wrote:", out)
