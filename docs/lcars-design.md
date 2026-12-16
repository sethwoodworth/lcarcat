# LCARS Design Reference

Star Trek's Library Computer Access/Retrieval System UI for the terminal. This document covers terminology, rendering philosophy, visual rules, and the glyph kit.

---

## Rendering philosophy

LCARS chrome is split into two kinds of pieces:

- **Flat parts are terminal cells** — `\e[48;2;R;G;Bm` background-colored spaces. They cost nothing, flex to `$COLUMNS`, and scroll natively. This is the bulk of every panel.
- **Curved parts are images** — small PNGs placed with the kitty graphics protocol, used only where a corner or cap actually curves.

**Use the minimum viable image.** PNGs are drawn *only* where a shape actually curves — the elbow corner and the right round cap. Everything else is cells. When adding a visual element, ask "can this be a background cell?" first. It almost always can.

---

## Terminology

```
  swoop                    color chip    color chip          fill      label chip    cap
 ┌──╮ ┌──────────────────────────────────────────────────────────────────────────────╮
 │  │ │ ███ venv ███ py 3.11 ███ ······· orange bar ······· ███▏black▕ ~/PROJ ▕███    ◗│
 │  │ └──────────────────────────────────────────────────────────────────────────────╯
 │  │   ← stem                                        (no notch drawn here — see cap)
 │  •  nested content (input line, timestamps) sits beside the stem
```

| Term | What it is | Rendered as |
|------|-----------|-------------|
| bar | Horizontal accent band, 2 rows tall | Terminal cells |
| swoop | Left elbow + stem | PNG (elbow) + cell (stem) |
| elbow | Rounded outer corner + inner fillet, 3 rows (bar 2 + stem 1) | PNG |
| stem | 1-cell-wide vertical drop from the elbow | Terminal cells |
| cap | Right half-round end cap | PNG |
| pill | Segment capped on both ends (dashboard: `draw_pill`, `draw_pill_stack`, `draw_pill_grid`; not in zsh) | Cells + 2 caps |
| half-pill | Segment flat on one side and capped on the other | Cells + 1 cap |
| chip | Labeled segment in a bar: a *color* chip or a *label* chip | Terminal cells |
| segmented bar | Bar cut by seams into unlabelled color chips, laid out from the elbow end | Terminal cells, block-element seams |
| seam | Black separation between two segments: a whole black cell, or a black block-element glyph drawn on a segment's own colour | Terminal cells, or block-element glyphs |
| notch | One-column accent stripe standing before a cap | Terminal cells |
| pre-cap buffer | The 2 bar-color cells immediately before a cap (bar color, never a seam) | Terminal cells |
| bracket frame | Stem cut into segments by seams, ending in a thin elbow and inward stub at both ends; used in mirrored pairs | Elbow PNGs + cells |
| sweep | Two elbows facing opposite ways, joined by a bar | Elbow PNGs + cells |
| button column | Blocks or half-pills stacked as a free-standing control | Cells (+ caps) |
| foot | Rounded outer corner on the last block of a spine or column | Cells + corner PNG |
| wrist | Where a bar steps down from 2 rows to 1, marked by a seam | Cells + 1-row cap PNG |
| progress pill | Capped track with a capped fill; below one cap pair's width, the cap pair alone | Cells + caps |
| data cascade | Grid of right-aligned numbers updated on the redraw tick | Terminal cells |

### bar
Full-width, dynamic to `$COLUMNS`; 2 rows tall by convention. The bar is the canvas that chips, notches and caps sit on.

### swoop / elbow
The L-corner where a horizontal bar turns into a vertical stem. Two variants: **top swoop** (bar on top, stem descends) and **bottom swoop** (vertical mirror).

The **elbow** image is 3 rows tall (bar 2 + stem 1) and contains the rounded outer corner plus the inner concave fillet. The stem continues below as a background cell (via `PROMPT2`).

### cap
The half-round end of a bar — punctuation, like a period. Only at bar termination points, never mid-bar. There must always be a **pre-cap buffer** of at least 2 bar-color cells immediately before the cap. It is bar color, not a seam: it lets the round end read as a natural continuation of the bar rather than a blob stuck to the last chip. Chips and text must never run up to the cap's edge.

#### notch — the vertical highlight before a cap
A **notch** is not a kind of chip. It is a *one-column vertical accent stripe*
standing in the bar just before the cap, held apart from its neighbours by a
seam on each side:

```
[ … bar … ][seam][accent][seam][accent accent][cap]
                    ↑notch              ↑pre-cap buffer
```

One column of bar color, a seam on each side of it, then the pre-cap
buffer and the cap. It reads as a tick mark closing the bar — the same role a
tally stroke plays at the end of a run — and it is the only place a single
isolated column of accent is allowed.

### rail block (vertical chip)
A stacked segment in a vertical rail — a chip stood on end. Labeled in black,
sized by proportional weight rather than by content, and clickable where a rail
carries navigation.

- **Spaced like chips**: a seam between neighbours, *and a seam at both
  ends*. Without the end seams the first and last blocks fuse with the
  elbows above and below, and the rail reads as a stem that changes colour
  instead of as a stack of segments.
- **Coloured by position**, from `palette.ACCENT_SEQUENCE`, so every rail in
  every layout runs the same progression instead of each one picking its own.
- A block that carries **meaning** — the active tab, an alert — departs from the
  sequence and takes its own colour. What marks it is the break in the
  progression, not the particular hue.
- A rail with **no** blocks is a plain stem: one solid run, continuous with the
  elbows, and no seams.

### chip
Two kinds, and the difference is what the label sits on.

**Color chip**: a solid segment in its own accent, different from the bar's,
carrying a dark label. Chips of different accents sit side by side separated by
seams, and each is preceded and followed by one: explicit black cells, not bar
fill. A color chip may carry no label; a bar of unlabelled color chips is a
**segmented bar**. Its chips (segments) run outward from the elbow, the first
carrying the bar colour on from the corner with no seam there; thin glyph seams
cut them apart, and the label chip and pre-cap buffer keep the cap end. It is
pure decoration: segments are the first thing dropped for room, and are used
sparingly, not on every bar. See
`docs/dashboard.md`, "Segmented bars".

**Label chip**: the bar's own accent color as *text*, cut into black. The chip's
cells are the LCARS void and the letters are the accent, so the label reads as
cut **into** the bar rather than printed on it. It is reserved for a frame or
panel's **own title** — the most assertive thing in the bar, not ambient
decoration. A reading, a count or a state is a color chip, never this. Layout
rules:

- **Cap-side, always.** It takes the end of the bar *away from the elbow*: the
  right of a left-elbow bar, the left of a right-elbow (mirrored) one. The elbow
  is where the bar turns into the rest of the frame, and a label against it
  reads as part of the corner instead of as the panel's name.
- Separated from the chip beside it by `[1 black][1 bar-color]` — two columns,
  of which only the one nearer the chip is explicitly black.
- No seam between it and the pre-cap buffer: the chip is already black, and the
  2-col buffer follows it directly.
- At least one column of black padding inside the chip on each side of the
  label, so the letters never touch the bar color.
- Spans the full height of the bar.

A label chip may be set in **cell text** on its bottom row, or in
**bar-height block letters** as an image — see `docs/dashboard.md`, "Block-letter
titles". Same slot, same colors, same rules; the image form costs about two
columns per character against one and abbreviates rather than truncates when the
bar is narrow.

Text alignment: chips are laid out as a group ending at the bar's cap side;
generally cell-text labels sit on the bottom row of the 2-row bar.

### seam
The black that separates two segments. It is not the pre-cap buffer, which is
bar color. A seam comes in two forms:

- **Cell seam**: one whole black cell, a column across a bar or a row down a
  rail. Chips, rail blocks, the notch and button columns part their segments
  this way.
- **Glyph seam**: a black block-element glyph drawn on a segment's own colour,
  so the seam is thinner than a cell. Bracket stems use these today, upright and
  lying. Nothing rules them out for bars, rails or chips; nobody has tried them
  there yet.

A glyph seam relies on three facts:

- **kitty draws block elements itself.** It does not take them from the font,
  so the black band meets both cell edges exactly, with no side bearings.
- **Only block elements work.** Their ink hugs a cell edge, so the black can sit
  on the boundary. Box-drawing lines (─ ━ ═) sit mid-cell and cut through a
  segment instead of separating two. They were tried and rejected (`lcarcat-13d`).
- **The glyph goes on whichever side of the boundary puts its ink on the
  boundary.** A lower or right block goes in the last cell of the earlier
  segment. An upper or left block goes in the first cell of the later one.

The usable sets are U+2580–U+2588 across an upright stem and U+2588–U+2590
across a lying one. In code they are `UprightSeam` and `LyingSeam` in
`dashboard/segments.py`. Which one looks right is a matter of taste, so it is an
option rather than a rule (`lcarcat-bsc.1`). `lcarcat-8qo`, which closed
sub-cell gaps as impossible, predates this. Its conclusion holds only for whole
cells.

**A glyph seam cannot cross an image.** It stops at a cap or an elbow. That is
why stacked pills keep a whole blank row: with the rows touching and a glyph
seam along each body, the round caps of neighbouring pills met, and the pills
read as joined (`lcarcat-2cc.9.1`).

### half-pill
A cap at one end only. The flat side always meets something: a spine, a stem or
another segment. A half-pill standing free is a mistake. Use a pill, or attach it.

### button column
A vertical stack used as controls or readouts, standing on its own rather than
forming a frame's rail. Two forms:

- **Blocks**: square, labelled bottom-right.
- **Half-pills on a spine**: flat against a 1-column spine, capped on the far
  side, labelled right-aligned before the cap.

Two more arrangements of the same stack:

- **Pill stack**: free-standing pills, three rows tall, labels centred in
  block letters.
- **Weighted blocks**: block heights share the column by value, as
  `RailBlock.weight` does, and the last block ends in a foot.

Colour order follows the rail block rules. Blocks and weighted blocks butt
together with a glyph seam at the top of each block (⅛ of a row for blocks, ¼
for weighted), clear of the labels on the bottom row. Pills keep a whole blank
row, because a glyph seam cannot cross a cap. Half-pills butt, with nothing
between them. A column that navigates follows
the navigation-rail rules. In code all four are
`draw_button_column` with a `ColumnForm` (`docs/dashboard.md`, "Button
columns").

### foot
Only the last block of a spine or column is rounded, on its outer corner. It ends
the column the way a cap ends a bar. A column has at most one foot, at the end
that attaches to nothing.

### wrist
A bar that drops from 2 rows to 1, aligned to the top, with a seam at the step.
Past the wrist the bar stays 1 row through to a 1-row cap. A bar has at most one
wrist, and it only steps down. The label chip stays on the 2-row part.

### bracket frame
The frame for a single picture. A stem runs down one side, made of segments of
different heights in sequence colours. At each end it turns through a *thin
elbow* (a 1-row stub) into a stub that points at the picture. Two brackets,
mirrored, face each other across the image, carrying the same segments in the
same order. The thin elbow keeps the dashboard elbow's ratios (`R_inner = 0.48 ×
R_outer`, rule 3) at its own size. It is drawn as its own image, never a scaled
copy. Where a bracket cannot fit, the panel falls back to no chrome rather than a
squashed bracket.

- **Stem width.** The stem is 1 or 2 columns. On a cell about twice as tall as
  it is wide, a 2-column stem comes out nearly as thick in pixels as the 1-row
  stub; a 1-column stem looks spindly beside it. 2 is the default.
- **Segments touch.** They meet the elbows and each other with no black cell
  between them. A glyph seam, if one is chosen, marks each boundary instead.
- **Lying form.** The same shape on its side: a bracket above the picture with
  its stubs pointing down, and a mirrored one below pointing up. It uses the
  same elbow images.

### sweep
An S or reverse S: elbow, bar, elbow, carrying one frame's rail into another's.
It is one continuous shape ending at its two elbows, so it is not a T junction
(rule 4). It always stays inside one kitty pane (rule 11; the cross-pane
*double swoop* is impossible). A sweep is drawn after both panels, from where
their rails and bars actually landed, never from where they were expected to be.

### progress pill
A capped track in a dim colour holding a capped fill in an accent. The fill moves
in whole columns. When it is shorter than a cap pair, it shows the cap pair
alone, a dot, even at 0%. The empty track is `DIM_VIOLET` by default. It sits
alongside the segmented meter (`draw_meter`) and does not replace it. How the
fill's round end sits on the track, its corners in the track colour. See
`docs/dashboard.md`, "Progress pills". The segmented meter stays the default
for a one-row reading.

### data cascade
Columns of right-aligned numbers that change on the redraw tick. Most cells use
the accent sequence, and a few are lit in the frame colour. A widget draws it,
never a background layer. Where it is allowed is undecided (`lcarcat-42a`); until
then, `docs/dashboard.md`'s rule that negative space stays empty holds.

---

## Structural design rules

### 1. Flat vector only
No gradients, no emboss, no drop shadows. Shapes are solid-fill geometric on black.

### 2. Thick-to-thin rule
A frame always changes thickness at each turn. Never the same thickness on two consecutive turns. Bars meeting stems must visibly change width at the elbow. Two panels sharing a split have independent parallel stems — they never merge into one spine.

### 3. The swoop is sacred
The LCARS elbow shape is identity-defining. Do not distort, flatten, or deform it. Large-radius outer corner; perpendicular inner corner.

**Radius measured 2026-09-17 from the reference props; the per-elbow numbers are
in `lcarcat-2cc.7`, and the method and its traps in
`docs/elbow-measurement.md`.** Five elbows across four references were fitted
(both arcs, sub-pixel residuals), and they support bounds rather than a formula. Name the arms by width, not by
direction: every elbow has a **thick arm** and a **thin arm**.

| Property | Measured across the references |
|----------|-------------------------------|
| `R_outer` | between the two arm widths, always: 1.0–2.9× the thin arm, 0.37–0.91× the thick arm |
| `R_inner` | 0.48–0.85× `R_outer`, and never below ~0.8× the thin arm |
| Both arcs | circles tangent to their own two edges (one outer corner is an ellipse at 1.5:1) |
| The turn | never pinches: the narrowest colour across the corner equals the thin arm (0.91–1.02×) |

Two rules previously recorded here are **disproved** and must not be reinstated:

- `R_inner = R_outer − W` fails on four of the five elbows, by up to 18px. It
  came from a single elbow whose bar thickness was never measured but *inferred
  from the rule*; measured directly, that bar is 9.9px, not 16px.
- **Centres share a height** fails too: the vertical offsets measured −15, +4,
  −5, +25 and +26px. The arcs are independent, so `R_outer` need not exceed
  either arm, and nothing forces a negative inner radius.

**Settled 2026-09-22 — this is what `gen_swoops.py` draws.** Seth's call, after
comparing the range in the elbow tuner:

```
R_outer = 1.0 × the THICK arm's width      ELBOW_OUTER_RADIUS_OVER_THICK_ARM
R_inner = 0.48 × R_outer                   ELBOW_INNER_OVER_OUTER_RADIUS
outer sweep is always a circle             (no ellipse; msd-1 is the only elliptical reference)
```

For our elbow (thin arm = 1-column stem = 19px, thick arm = 2-row bar = 76px)
that is `R_outer` 76px and `R_inner` 36.5px, against 34px and 17px before. The
fillet ends 112.5px down a 114px-tall image, so the 5×3-cell asset still holds.

Both constants live at the top of `gen_swoops.py` and are meant to be tuned.
Note where the choice sits against the references: `R_outer` at 1.0× the thick
arm is a shade past the measured maximum (0.91×), and `R_inner` at 0.48× is the
bottom of the measured band — a deliberate look, not a measurement.

### 4. No T/+ junctions
**This is the design law.** Bars meet stems only via 2-sided elbows. Free ends get caps. T (3-way) and + (4-way) junctions do not exist in LCARS. Where a stem would cross a bar, one must terminate in a cap or turn in an elbow.

Consequence: "an elbow at every window corner" is wrong for nvim — interior windows make their gutters cross the global tabline/statusline → T-junctions. Use the outer-frame-only model instead. See `docs/nvim-chrome.md`.

### 5. Caps are termination points
A rounded cap marks the end of a bar — punctuation, like a period. Caps belong only at bar termination points, never mid-bar.

### 6. Pre-cap buffer columns
At least 2 bar-color columns must precede every cap. Chips and text must stop no closer than 3 cols from the cap's edge (2 bar cols + the cap itself). This applies to header bars, footer bars, and split-separator bars, and it is symmetric: a mirrored bar whose cap is on the *left* keeps the same clearance on that side.

### 7. Two spacing constants
All elements align to one of two grid values: Main Frame Spacing and Frame Spacing. Breaking the grid produces the "disjointed amateur LCARS" look.

### 8. Three font sizes only
Main Title, Sub Header, Normal Data. No mixing beyond these three. All chrome text is ALL-CAPS (this is flexible on implementation).

### 9. Color discipline
Maximum ~5 colors, each semantically assigned. Every color means something specific — no decorative variation. See `docs/palette.md`.

### 10. Input vs display panel semantics
- **Input panels** (user types): orange structural color
- **Display panels** (read-only, status, output): periwinkle structural color
- Active split border: orange; inactive: muted periwinkle

### 11. No shape crosses a kitty pane boundary
**Each kitty pane is its own cell lattice.** kitty gives a pane a whole number of
cells and then splits the leftover sub-cell pixels — roughly half into the gap
between the panes, half to the far edge. So every pane but the top-left one has
its own grid origin, offset from its neighbour's by a fraction of a cell, and
that fraction changes continuously as the window is resized. Measured against a
live kitty (`lcarcat-qbg`): at OS-window widths 1700/1705/1710px the second
pane's lattice offset was 9px, 14px, then 0px of a 19px cell. The 0px case is a
coincidence, not a rule — do not generalise from a split that happens to line up.

Two things follow, and they are structural, not cosmetic:

- **A shape cannot be continued from one pane into the next.** Pane A's mirrored
  elbow meeting pane B's elbow over the divider — the *double swoop* — is not
  merely expensive to compute, it is unbuildable in the general case: the two
  halves are separated by a sliver of changing sub-cell width, so they never meet
  and the joint can never be specified in cells. This is very likely the real
  reason the zsh prompt's split-swoop "never fully drew the right-edge
  stem/fillet". → `docs/zsh-prompt.md`
- **The inter-pane gap cannot carry LCARS.** It is a sliver of varying width
  plus a border line, not a cell. No elbow, cap, stem or block of structural
  colour can live there; "make the kitty border one cell of periwinkle" is not
  expressible. Whatever weight `lcarcat-cg7` settles on is a pixel choice and
  will align to neither pane's grid.

**nvim is the exact opposite.** It owns one terminal grid, so every nvim window
shares one lattice exactly and a separator is exactly one cell. The two
renderers can share a *grammar* but never cell-level geometry — which is the
argument for per-pane, self-framing grammars: each pane frames itself inside its
own grid and nothing has to line up across a boundary, so the same rules survive
in both. **Any grammar that needs continuity across a boundary works in nvim and
cannot work in kitty.**

The same lattice fact breaks the pixel→cell test tools on split captures; the
tooling half of it is in
[`docs/test-tools.md`](test-tools.md#the-one-lattice-assumption--kitty-splits-break-it).

### 12. Shapes stay on the cell grid
Every edge of a shape lands on a cell boundary. An image fills its cell box
exactly, as kitty requires, and the shape drawn inside it fills it too: an
elbow's arm is whole rows or columns thick, never a band drawn thinner inside a
taller cell. Thinner-than-a-cell detail comes only from glyphs kitty draws to
the cell edge, the glyph seams above.

Tried and rejected (`lcarcat-13d`): drawing a bracket's stub at the stem's pixel
width inside a full-height row. It looked balanced, but it took the shape off
the grid the rest of the frame is on. It also exposed how fragile that is: the
generator scaled the drawing to the image size, which stretched the thin band
back out by a third. A 2-column stem against a 1-row stub gets the balance on
whole cells instead.

---

## Glyph kit

LCARS vocabulary is solid geometric shapes — filled triangles, blocks and bars, dots — not icon-font glyphs. Avoid `✘ ✓ ⚠ ⏱ →`. Use chip colors as the primary signal; glyphs sparingly.

| Purpose | Candidates |
|---------|-----------|
| Directional / flow | `▸ ▹ ▶ ◀ ◂ ▲ ▼` |
| Status dots | `● ○ ◉ ◍` |
| Blocks / bars / separators | `■ ▪ ▮ █ ▌ ▐ ▬ ▭` |
| Chevrons (lighter motion) | `» « › ‹` |
| Diamonds (accent points) | `◆ ◇ ◈` |
| Progress / segmented | `▰▱ ▮▯` |

Per-slot picks when a glyph is warranted:
- **command start / done** — `▸` / `◂` (mirrored filled triangles)
- **error** — no glyph; the red chip color is the signal
- **duration** — bare bracket label `[+142ms]` not `⏱`
- **git indicators** — ASCII `! ? +` are fine; geometric: modified `▲`, untracked `◇`, staged `◆`

---

## Screenshot evaluation checklist

**Geometry**
- [ ] Background is pure black everywhere
- [ ] Each bar changes thickness at its elbow turn (thick-to-thin)
- [ ] Parallel stems are independent — never merged
- [ ] Swoops are clean and undeformed
- [ ] Rounded caps appear only at bar termination points, not mid-bar
- [ ] Elements appear to align to a consistent grid

**Color and semantic correctness**
- [ ] Input/active panes show orange structural elements
- [ ] Display/passive panes show periwinkle structural elements
- [ ] Active split border is orange; inactive is muted periwinkle
- [ ] Text is pale canary (`#ffffc6`), not white
- [ ] No color bleed

**Typography**
- [ ] Chrome labels are ALL-CAPS
- [ ] No more than three distinct font sizes visible

**Anti-patterns to flag**
- Gradients, glows, or emboss effects
- Two swoops of identical size meeting symmetrically (merging stems)
- Rounded caps in the middle of a bar
- Pure white text
- More than ~5 distinct colors in the chrome
- Inner fillet with only vertical structure above and below it and no horizontal bar — a fillet marks where a bar turns into a stem; a fillet mid-stem with no bar is a broken elbow
- Pane separator only 1 physical pixel wide — borders must carry enough visual weight to read as structural LCARS stems
- Pills whose top/bottom edges are flush with the bar they sit in — pills need clear space above and below
