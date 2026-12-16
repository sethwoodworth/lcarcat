# LCARS Dashboard

A landing page for a kitty pane: work queues on one side, the solar system on the
other. Built on the same rule as the rest of lcarcat — flat chrome is terminal
cells, curves are small PNGs placed with the kitty graphics protocol.

![the astrometrics layout: an orrery with its key beneath, the moon and the sun beside it](images/dashboard-astrometrics.png)

*astrometrics, the default layout. The work layouts are not pictured anywhere in
this repo: their panes carry real Jira tickets and real pull requests.*

```
dashboard/run.sh                      # default layout, redrawing once a second
dashboard/run.sh --layout stellar-cartography
dashboard/run.sh --once               # paint one frame and leave it
dashboard/run.sh --list-layouts
```

Bound to `ctrl+a>d` (and `ctrl+a>shift+d` for the ambient layout) in
`kitty/lcarcat.keybindings.conf`.

**Dependencies** — `run.sh` supplies all three through `uv`, so nothing needs
installing: **Pillow** draws the curve PNGs and scales fetched images,
**astropy** supplies the ephemeris, **blessed** handles terminal modes and mouse
decoding. Running `python -m dashboard.app` directly works only if all three
happen to be importable.

---

## Layers

Each layer knows only about the one below it. That is the whole design: a widget
cannot reach the terminal, a segment cannot reach a data source, and a layout
cannot reach a widget's internals.

| Module | Holds | Knows nothing about |
|--------|-------|---------------------|
| `palette.py` | the LCARS colors | everything else |
| `geometry.py` | `Rect`, splits, terminal measurement | colors, cells |
| `canvas.py` | the cell grid and its ANSI serialiser | LCARS, widgets |
| `diacritics.py` | kitty's row/column placeholder table | everything else |
| `assets.py` | curve PNGs at the probed cell size | what they are used for |
| `images.py` | kitty transmission, image ids | shapes, layout |
| `segments.py` | bar, elbow, cap, chip, rail, panel, meter | what goes inside them |
| `sources/` | Jira, GitHub, ephemeris, system telemetry | colors, layout, drawing |
| `widgets/` | what fills a panel | where the panel is |
| `layouts.py` | which widgets exist and where they go | how they draw |
| `app.py` | the render loop and CLI | all of the above, individually |

### Why a canvas rather than printed lines

The dashboard is absolutely positioned — widgets write cells at screen
coordinates instead of printing in order. Two things fall out of that:

- **One write per frame.** A dashboard painted pane by pane tears visibly. The
  canvas serialises once, so a redraw lands as a single `write`.
- **Images and cells interleave correctly.** Image escapes must reach kitty
  before the placeholder cells that reference them. Batching both into one string
  makes the ordering a property of the string, not of terminal scheduling.

---

## Interaction

Clicks are dispatched against a **hit map** rebuilt every frame. Anything that
draws may claim a rectangle:

```python
painter.claim(rect, handler, label="WHAT IT IS")
```

Segments already do it where it makes sense — `RailBlock`, `Chip` and
`draw_pill` all take an `action`, so a rail block, a header chip or a pill
becomes a button by passing one. A widget wanting something finer (a single row
of a list, a marker on a plot) calls `painter.claim` directly.

Two properties worth relying on:

- **Later registration wins.** Rendering nests outermost-first — frame, panel,
  widget — so a widget's own regions beat the chrome underneath them, matching
  what is visually on top.
- **Regions never outlive a frame.** The map is cleared and rebuilt rather than
  diffed, so a pane that moved, shrank or vanished cannot leave a stale
  clickable rectangle behind.

Navigation is the first use: `Layout.navigation_blocks()` returns one rail block
per layout with the current one lit and inert. It is deliberately **not** tied to
the outer frame — if the frame goes away, those blocks move elsewhere unchanged.
Layouts customise `decorative_rail_blocks()`, *not* `frame_rail_blocks()`;
overriding the latter would silently drop navigation, and a test pins that.

Keyboard: `q` quits, `r` forces a refresh, digits `1`–`n` select a layout in the
same order the rail draws them.

### What mouse reporting costs

Turning on SGR mouse mode means kitty sends clicks to the dashboard instead of
selecting text. **Hold shift** for the terminal's own behaviour, or run with
`--no-mouse`.

The modes must be turned off again or the shell is left emitting escapes on every
mouse movement. `blessed`'s context managers cover the ordinary paths and
`TerminalInput` adds SIGTERM/SIGHUP handlers for the ones they cannot reach — a
context manager does not run on a signal. Interactive mode is off automatically
for `--once`, `--frames` and `--hold`, where there is nobody to click and the
terminal should not be touched.

---

## Segments

The reusable vocabulary, following `docs/lcars-design.md`. Segments enforce the
design laws so callers cannot break them: bars meet stems only through two-sided
elbows, caps appear only where a bar terminates, and at least two bar-color
columns precede every cap.

**What shows behind an image.** Elbow, cap and foot PNGs are transparent
outside their curve, so the cell background shows through the cut-out.
`Canvas.place_image` leaves those cells black by default, which is the LCARS
void. Its `background=` puts a colour there instead, so a cap can sit on a
coloured run without black notches; the progress pill's fill end does this,
over the track. Elbows take `corner_background` in the generator for the same
purpose.

| Segment | What it is | Cells or image |
|---------|-----------|----------------|
| `Bar` | a horizontal accent band with terminators and chips | cells + 2 images |
| `Chip` | a labeled segment in a bar (color / hole / notch) | cells |
| `Segment` | an unlabelled color chip of a set width, for a segmented bar (C2): `Bar(segments=...)`, `Panel(segments=...)` | cells |
| `draw_rail` | a vertical stem, optionally split into labeled blocks | cells |
| `Panel` | header bar + rail + footer bar, returning a content `Rect` | composite |
| `draw_meter` | a segmented LCARS bar meter | cells |
| `draw_sparkline` | one row of block glyphs tracking a series | cells |
| `draw_pill` | a segment capped at both ends; optionally a button | cells + 2 images |
| `draw_pill_grid` | free-standing `Pill`s in equal-width columns, filled row by row; each may carry a click action | cells + 2 images per pill |
| `draw_bracket` | a thin bracket: a segmented stem turning inward through an elbow at each end | cells + 2 images |
| `draw_lying_bracket` | the same bracket on its side, stubs pointing down (top) or up (bottom) | cells + 2 images |
| `draw_button_column` | a free-standing stack of `RailBlock`s in one of four `ColumnForm`s (A1–A4); each block may carry a click action | cells; + caps (pills, half-pills); + a foot (weighted, half-pill spine) |

Chip gaps follow `docs/lcars-design.md`: a colored chip carries a black column
on **both** sides, a label chip takes the cap side with `[1 black][1 bar]`
before it and nothing after, and two bar-color columns always precede a cap.
`chips_width` and `draw_chips` share that arithmetic, so the size a group
reserves and the size it draws cannot drift apart. Chips are given in reading
order, left to right, and the group is right-aligned as a whole.

**Segmented bars (C2).** `segments=` on a `Bar`, `Panel` or `Placement` (or a
layout's `frame_segments()`, for its outer frame) cuts the header into
unlabelled `Segment`s, each a fixed number of columns, listed outward from the
elbow. The run starts at the elbow with no seam there, so a first segment with
no colour carries the frame colour straight on from the corner; a seam follows
every segment, the last one handing over to plain bar fill. The seam is a
`LyingSeam` glyph, a quarter column (`SEGMENT_SEAM`) unless the panel's `seam`
names another; `LyingSeam.FULL` is a whole black column. Segments are
decoration: the title and chips at the cap end keep their places, and the run
stops `SEGMENT_CLEARANCE` (2) bar columns short of them, dropping whole
segments from the cap end. Fixed widths, not weights, so the two target sizes
differ only in how much plain bar shows (Seth, 2026-12-16).

Segments carry no information: a chip has a reading or a click, a title names
the panel, and a segment is only a differently sized, unlabelled chip. So they
lose every contest for room, and a header too narrow for any shows none, which
is fine (the FRAMES bench panels at 120x40). Use them sparingly; they are not
meant for every header (Seth, 2026-12-16).

**Glyph seams.** A bracket's stem segments touch, and an optional seam glyph
marks each boundary and each end against the elbows. The choices are enums, so
a layout picks a glyph by name and a stray character is rejected:
`UprightSeam` (U+2580–U+2588) for `draw_bracket`, `LyingSeam` (U+2588–U+2590)
for `draw_lying_bracket`. The rules for which side of a boundary each glyph
goes on, and why only block elements work, are in `docs/lcars-design.md` under
"seam". `draw_rail` takes the same glyph internally when its blocks butt
together with `gap=0`. A seam needs a matching mirror glyph to be drawn against
the elbows. Only ▁ ▔ ▄ ▀ ▏ ▕ ▌ ▐ █ have one. The others leave the elbow ends
unseamed: ▂ ▃ ▅ ▆ ▇ across an upright stem, ▉ ▊ ▋ ▍ ▎ across a lying one.

**Pill grids.** Columns share the width equally, and any remainder is left
blank at the right, so no pill is wider than its neighbours. A row that would
not fit whole is dropped, as in `draw_pill_stack`. Rows are separated by one
blank row. A glyph seam cannot replace that row: it stops at the caps, and
touching caps make the pills read as joined.

**Button columns.** `draw_button_column(painter, rect, blocks, form=...)`
takes the same `RailBlock`s as a rail. `draw_rail`, `draw_pill_stack` and the
column all place their segments with `_stack`. Colours run `ACCENT_SEQUENCE`
unless a block names its own, and a block's `action` makes it clickable. The
four forms:

| `ColumnForm` | Gallery | Height | Between blocks | Shape |
|--------------|---------|--------|----------------|-------|
| `BLOCKS` | A1 | `rows` each (at least 2) | butted, ⅛-row seam at the top of each block | square-cornered cells, labelled bottom-right |
| `PILLS` | A2 | `rows` each, 3 by default (at least 2) | a blank row | `draw_pill`, labels centred in pill-height block letters |
| `HALF_PILLS` | A3 | `rows` each (at least 2) | butted | a 1-column spine (`color`), a gap column, then a `Bar` flat on the spine side and capped on the far side; label on the bottom row, two bar columns before the cap |
| `WEIGHTED` | A4 | shared by `weight`, at least one row each | butted, ¼-row seam at the top of each block | blocks as A1, the last ending in a foot |

The fixed-height forms drop a block that does not fit whole, as the pill stack
does; the weighted form shows every block, with a one-row floor so a small
value does not round away. `facing` is the outer side: the spine's side for
half-pills, the foot's for weighted blocks, whose labels move to the other side.

**Defaults.** The table's defaults are Seth's picks (2026-12-15): seams in
`COLUMN_SEAMS`, and `rows`, `gap` and `label_blocks` per form in
`COLUMN_DEFAULTS`. Every one can be overridden per call.

**Seams.** `seam=UprightSeam.X` picks another thickness. By default
(`seam_at_top=True`) the seam goes at the top of the block below each boundary,
because a label sits on its block's bottom row. Unicode has top-inked blocks
only for ½ (▀) and ⅛ (▔), which are drawn black on the block's colour (▁ is
drawn as its mirror ▔). Any other thickness is drawn inverted: the
complementary lower block in the block's colour on black (▆ for the ¼ seam),
which leaves the same black band at the top of the cell. `seam_at_top=False`
draws ▂ ▃ ▅ ▆ ▇ the plain way instead, black in the bottom row of the block
above, and lifts that block's label a row clear of it; glyphs with a top-inked
mirror look the same either way. The pill forms take no seam, because a glyph
seam stops at a cap. `seam=None` spaces blocks and weighted blocks with `gap`
blank rows instead, between them and at both ends; `gap=0` butts any form with
nothing between. The spine and its half-pills always have one black column
between them (`SPINE_GAP`).

**The foot** is `AssetLibrary.foot`, drawn by `make_foot` in
`generate/gen_swoops.py`: a rectangle with one corner rounded at radius
min(width, height), one row tall and at most `cap_columns(2)` wide, so its curve
matches a 2-row cap. It is not an elbow with no bar: an elbow's radius follows
its thicker arm and it has an inner fillet (`lcarcat-2cc.9.5`). It is drawn
only with images enabled; without them the corner stays square, because a
placeholder cell is black and a black notch reads worse than a square corner.

**Progress pills.** `draw_progress_pill(painter, x, y, width, fraction, color,
empty_color=DIM_VIOLET, end=FillEnd.X)` is F1: a capped track in
`empty_color` holding a capped fill in `color`. It sits beside `draw_meter`
and does not replace it, and the choice is made per meter, not globally. It
draws the shape only; the caller writes labels and values. `fraction` is
clamped as the meter clamps it. The fill moves in whole columns and never
shows less than the cap pair, a dot at the left, so 0% still reads as a meter.
It fills the track only at 100%, so 99% never looks full. Short of full it
leaves the track room for its own cap (`progress_fill_columns`). A pill
narrower than three caps and a column is not drawn.

`FillEnd` is how the fill ends short of the track's end. `CAP` is the default
(Seth, 2026-12-16); `GAP` and `SQUARE` stay as options but are off the bench:

| `FillEnd` | Fill's end | Then |
|-----------|------------|------|
| `CAP` | a round cap, placed with `corner_color` behind its corners (`place_image(background=...)`) | the track, straight on |
| `GAP` | a round cap | one black column, then the track |
| `SQUARE` | cut square (the minimum fill stays a round dot) | one black column, then the track |

**Colours.** The track is dim violet throughout, the fill's round end sitting
on it (Seth, 2026-12-16). `empty_color` is the track's body, `end_color` its
right cap and `corner_color` what shows behind the fill's round end; the last
two default to `empty_color`, and a `CANVAS` end cap is not drawn. Black
versions were tried and rejected: black behind the fill's cap, a black track
with a dim end cap, and no track. The parameters remain for a caller that
wants one. Colour is always the caller's.

## The key travels with the plot

The orrery's legend used to be its own widget in its own panel, which put a
second rail, a second header bar and a cap between a picture and the names of
the things in it. It is now a strip inside the orrery's own pane: the plot takes
the upper area, the key the bottom few rows, and nothing is drawn between them —
the space is the separation.

The key is **centred on the plot's midline**. Both take the pane's full width,
and the key centres itself within it, so a line through the sun passes through
the middle of the key. Centre on the columns that *fit* rather than the columns
the entries *fill* and the box comes out nearly pane-wide, which puts the key
flush left; `OrreryWidget.key_bounds(rect)` reports the box it will actually
occupy. On the bench's JOINS page, the GUIDES chip in the orrery's header
draws that box against a rule through the sun.

`show_key=False` leaves the plot alone in its pane.

## Block-letter titles

A panel's title is a label chip set in bar-height block letters — an image,
because a cell holds one glyph at the terminal's own font size and this label
has to be as tall as the bar. It is the third thing in this codebase that earns
a PNG, after the elbow and the cap.

```
generate/gen_block_text.py   renders the label: Antonio at weight 700, cap-height
                             sized, 4x supersampled, exact multiple of the cell box
AssetLibrary.block_text()    caches it like any other asset (the text travels as
                             a digest in the filename)
dashboard/labels.py          shortens it when the bar is narrow
Bar.title_blocks             draws it instead of a row of cell text
```

**Colors.** The image is the LCARS void with the bar's own accent as the
letters, matching a label chip exactly — the same colors, the same slot.

**Placement.** Cap-side: the end away from the elbow, inside the pre-cap
buffer, with the chip group ending beside it. On a mirrored panel that is the
*left* end of the bar.

**Fitting.** Roughly two columns per character against one for cell text, so a
long title on a narrow bar is shortened rather than clipped, by the ladder in
`dashboard/labels.py`:

- **Agreed short forms first.** `labels.SHORT_FORMS` lists names with
  hand-picked forms, following Trek usage where there is one:
  `OPERATIONS` → `OPS`, `STELLAR CARTOGRAPHY` → `CARTOGRAPHY` → `STR`,
  `PULL REQUESTS` → `PRS`. A name that shortens badly gets an entry there.
- **Otherwise, drop words.** Leading words go first, so the last word (usually
  the noun) stays: `WORK QUEUE` → `QUEUE`. A single word then takes its first
  three letters: `QUE`.
- **Never disemvowel.** `PLL RQSTS` reads as a typo (Seth, 2026-12-15).

If no form fits, the bar falls back to one row of cell text, and below that it
leaves the title off. It never shows an ellipsis.

**Turning it off.** `LCARCAT_BLOCK_TITLES=0` renders every title as cell text —
which is also what a terminal without the graphics protocol would show.

**Pill labels.** `draw_pill(label_blocks=True)` and `draw_pill_grid` set a
pill's label the same way: black letters on the pill's colour, as tall as the
pill. `PillClusterWidget` turns this on. A pill needs this many columns:

```
AssetLibrary.block_text_columns(label, rows) + 2 × AssetLibrary.cap_columns(rows)
```

A grid needs that for every column, plus its column gaps. Both terms are
measured in cells, so a label's column count changes with the font size:
a smaller font gives a narrower cell, and a label then needs more columns.
Measure; do not assume a label length.

- **Too long.** A label that does not fit whole falls back to one row of cell
  text, which marks a cut with an ellipsis.
- **Not shortened.** Unlike a title, a pill label is never run through the
  shortening ladder. The ladder turns `47-2210` into `47-` and `4722` into
  `472`: a different label, with nothing to show it was cut.

`Panel` is the unit a widget actually meets. It paints the chrome and hands back
the rectangle to draw inside, so no widget computes a chrome offset. Styles:

- `BRACKET` — elbow, rail down the left, footer elbow, caps on both bars. A C
  opening to the right, which is the classic LCARS pane and has no T junctions.
- `HEADER` — a header bar only, for panes too short to carry a rail.
- `PLAIN` — no chrome; the widget owns every cell.
- `BRACKET_FRAME_UPRIGHT` — a mirrored pair of `draw_bracket`s down the left and
  right edges, the widget between them. No title bar. Takes the panel's `seam`
  (an `UprightSeam`) and uses `rail_blocks` for the segments, or the gallery's
  proportions if there are none.
- `BRACKET_FRAME_LYING` — the same on its side: `draw_lying_bracket`s along the
  top and bottom, with a `LyingSeam`.

The bracket frames fall back to no chrome when the rect is too small to hold
them, rather than squash the brackets.

**The outer frame is a `Panel` too.** There is no separate frame concept — the
screen is a panel whose content area contains more panels. That is what keeps the
elbow, rail and cap rules identical at both levels.

---

## Naming, short and long

A layout answers to three names, and they are not interchangeable:

| | example | used by |
|---|---|---|
| `name` | `stellar-cartography` | `--layout`, the registry, `--list-layouts` |
| `display_name` | `STELLAR CARTOGRAPHY` | the outer frame's own title, in block letters |
| `rail_name` | `STELLAR` | the navigation rail, which is a stem a few columns wide |

The rail names are short **by construction**, not by truncation — a rail that
clipped `STELLAR CARTOGRAPHY` to `STELL` would be naming nothing. Below that the
rail shortens with the same ladder the bar titles use (`STELLAR` → `STE`), so a
narrow stem still reads. A rail block where no form fits has no label: no
ellipsis.

The frame wears the layout's own name because the frame *is* the screen. It used
to say `LCARCAT` and carry the layout name again as a chip beside it, which was
the same word twice in one bar.

## Widgets

A widget renders into a `Rect` and knows nothing about its neighbours. `refresh`
talks to data sources and may be slow; `render` is pure drawing. The loop calls
them on different schedules, so a slow Jira query cannot stall the clock. A
failing `refresh` marks that widget, and only that widget, offline.

### Startup: cache first, then live

The first frame never waits for the network. Before it, the dashboard calls each
widget's `prime()`: a synchronous read of the widget's on-disk cache, which must
not touch the network or start a process. Jira, pull requests, the moon and the
sun prime from the caches their sources already write, so they draw last-known
data with its age chip (`CACHED-4M`). The live fetches start at the same moment
on background threads and replace that data in a later frame.

A pane with nothing cached shows `ACQUIRING` in its header until its first
refresh lands; a failed refresh shows `OFFLINE`. Both come from
`Widget.status_chips()`, as do Jira's and the pull requests' `CACHED-3H` and
`NO-SOURCE`. `Placement` puts status chips at the **cap end** of the header's
chip group: a header too narrow for every chip drops them from the elbow end,
and the state of the data is the last thing a pane should lose. A widget's
other chips come from `chrome()`; anything that says whether the data can be
trusted belongs in `status_chips()`.

Only renders with no later frame wait for the fetches: `--once`, `--hold` and
`--frames`, which is what the captures use. For the same reason `render` never
fetches or computes. A widget with no data yet draws nothing, and its header
says `ACQUIRING`.

The ephemeris widgets (orrery, sky, moon) refresh in the background too: the
first pass costs most of a second. `dashboard/sources/ephemeris.py` imports
astropy on first use, not at import (0.6 s warm, 2 s cold), so a layout or
bench page without them never loads it. Its two entry points, `_time()` and
`_location()`, do the import; a new astropy path must go through one of them.

| Name | Shows |
|------|-------|
| `jira` | assigned work items, in-flight and blocked ranked above the backlog |
| `pull-requests` | my open PRs and PRs awaiting my review, with CI and review state |
| `orrery` | the planets plotted top-down on their orbits, with its key as a centred strip beneath the plot |
| `sky` | where each body is from the ground, and whether it is up |
| `moon` | NASA's hourly Dial-A-Moon frame, with libration and eclipse data |
| `sol` | SDO's latest solar disc (AIA 304Å + PFSS field lines by default) with NOAA space weather |
| `pill-cluster` | a grid of free-standing pills that light when clicked; placeholder labels |
| `stardate` | local time in block digits, date, stardate |
| `telemetry` | load, memory, disk, battery as LCARS meters |

Negative space is left empty. There is no background layer and no decorative
fill: LCARS reads as flat shapes on black, and anything painted into the gaps
competes with the chrome that is supposed to carry the design.

---

## Layouts

| Name | Shape |
|------|-------|
| `bridge` | orrery and sky across the top, work column on the right |
| `operations` | work only, holodeck-panel style — Jira as a three-column catalogue, PRs as capped pills |
| `astrometrics` | *(default)* facing frames — large orrery left with a right-facing elbow, moon and sun right |
| `stellar-cartography` | the sky alone — full-height orrery, sky readout, moon, clock; no work panes |
| `viewscreen` | ambient — an oversized clock, the sky above the horizon, and queue counts, for a screen across the room |

A layout is the only place that decides which widgets exist, where they go, and
what color their chrome is. Adding a fifth layout means adding a class; it does
not mean touching a widget.

---

## Data sources

Every source tries live access, falls back to a cache, and reports the cache's
age so the pane can mark itself stale rather than quietly showing yesterday's
work. None of them raise into the render loop.

### GitHub

One `gh api graphql` call covering both queues. GraphQL rather than two
`gh search prs` calls because the REST search `gh` exposes through `--json`
cannot report a review decision or a CI rollup, and those are the two facts that
decide whether a pull request needs attention. `gh` owns authentication, so there
is nothing to configure.

### Jira

Two ways in, tried in order:

1. **`acli`** — Atlassian's CLI. The live path. Needs a one-time login:

   ```
   acli jira auth login
   ```

2. **Cache** — `~/.cache/lcarcat/dashboard/jira-work-items.json`. An agent with
   Jira access (or any script) can fill this without a credential ever reaching
   the terminal:

   ```
   dashboard/tools/refresh_jira_cache.py search-result.json
   some-command-producing-json | dashboard/tools/refresh_jira_cache.py -
   ```

The parser accepts the REST `/search` shape, the MCP server's shape, a bare list,
and its own cache format — producers spell the same field three different ways
(`issuetype`, `issueType`, `issue_type`) and a dashboard pane is not worth
breaking over which one wrote the file.

Set a different query with `JiraWidget(jql=...)` in a layout; the default is
everything assigned to you that is not Done, freshest first.

### The sun

No NASA SVS equivalent of Dial-A-Moon exists — `/api/dialamoon/` is the only
endpoint of that shape; `dialasun`, `sun` and `solar` all 404. So the sun pane
pairs two sources:

- **SDO** publishes its latest frames as plain JPEGs at fixed URLs
  (`sdo.gsfc.nasa.gov/assets/img/latest/latest_1024_<channel>.jpg`). No key, no
  metadata, and Pillow reads them directly. SDO publishes **33** channels; half
  carry a `pfss` suffix, meaning the frame includes a Potential Field Source
  Surface overlay — the computed coronal magnetic field lines drawn arcing off
  the limb. Default is `0304pfss`: AIA 304Å chromosphere plus field lines.
  `SolWidget(channel=...)` takes any key from `CHANNELS`, so different layouts
  can show different views.
- **NOAA SWPC** publishes the numbers as small JSON documents: X-ray flare
  class, F10.7 radio flux, solar wind speed, planetary K index, and the R/S/G
  severity scales.

Helioviewer offers a genuine timestamped API over the same imagery and is the
better source for a *specific moment* — but `getJP2Image` returns JPEG 2000,
which Pillow cannot decode without OpenJPEG, and its PNG path goes through a
heavy screenshot call. Worth revisiting to flip between AIA wavelengths.

### Ephemeris

`astropy` supplies the sun, the moon and the eight planets.

An earlier version computed them from Keplerian elements, justified by astropy's
import cost. That justification did not survive being measured properly:

| | |
|---|---|
| warm import | 0.30–0.50 s, once |
| first query | 0.34 s, once |
| **nine bodies, subsequently** | **0.02–0.04 s per refresh** |

The figure that drove the original decision — 3.8 s — came from
`uv run --with astropy`, which folds environment resolution into the
measurement, taken once on cold bytecode. Four hundredths of a second per
refresh on a background thread is not worth trading accuracy for.

**Minor planets are still computed locally**, because no ephemeris astropy can
reach contains them. Its `builtin` covers the sun, the moon and the eight
planets and nothing else — not even Pluto — and Ceres, Haumea, Makemake and Eris
appear in no DE kernel at all. Those five use osculating elements from JPL's
Small-Body Database with a two-body propagation.

Their *frame* conversions still go through astropy. One trap worth knowing:
convert to `ICRS` rather than `GCRS` and Ceres lands 22° wrong, because ICRS is
barycentric and a body at 2.7 au has a large parallax from Earth's 1 au offset.

`astropy.utils.iers.conf.auto_download` is switched **off**. Earth-orientation
data is fetched on demand by default, which makes the first query depend on the
network and can stall startup; the bundled table is far better than anything
this dashboard displays.

Set the observing site — altitude and azimuth are meaningless without one:

```
export LCARCAT_OBSERVER="40.7128,-74.0060,new york"
```

The default is New York, labeled on screen so it is obvious when it is wrong.

---

## The tab bar

`kitty/tab_bar.py`, loaded by `tab_bar_style custom` in `kitty/lcars.conf`,
deployed to `~/.config/kitty/tab_bar.py`.

A title template describes **one tab**. The LCARS strip needs a left rail stub, a
right-aligned stardate and clock, and titles rewritten into chip form — all
properties of the whole bar, none expressible in a template. The custom hook gets
every cell of the strip.

The strip is one row, so it follows one-row bar rules: flat runs are colored
cells, the rounded ends are the powerline half-circle glyphs (kitty cannot
display graphics-protocol images on that strip — see `docs/kitty-tab-bar.md`),
and pills are separated by explicit
black columns. Tab backgrounds stay black in the config so the cap glyphs render
on black — a cap drawn over a colored background fills its own rounded notch and
squares the corner.

> **If it breaks, the tab bar disappears in every window.** A `tab_bar.py` that
> raises takes the strip down everywhere. Try changes with
> `test/tab_bar_sandbox.sh` (by hand) or `test/captures/tab_bar.sh`
> (screenshots); both build an isolated kitty config directory from the repo
> rather than touching `~/.config`. See `docs/kitty-tab-bar.md`.

---

## The bench

`--bench` opens a separate set of screens: one page per shape and per widget,
drawn by the same loop as the layouts. It is where a new shape is seen first,
and where a widget can be seen in panel styles and sizes that no layout uses.

```
dashboard/run.sh --bench            # the index
dashboard/run.sh --bench frames     # one page
```

- **The index** is a pill cluster in two groups, SHAPES and WIDGETS: one pill
  per page, and clicking a pill opens that page.
- **The rail** on a page lists INDEX and the pages in the same group, with the
  current page lit. Digit keys follow the rail's order. The rail is drawn the
  same way without input, so live preview and captures still show where the
  page sits, but nothing can be clicked.
- **Fixture data only.** No page touches the network, so the bench starts at
  once and draws the same frame every run. That is what lets captures at the
  target sizes be compared from one run to the next.
- **Planned pages.** `planned(...)` registers a placeholder that names the
  bead that will build the page, so a page can appear on the index before it
  exists. Every page is built today.

| Shape page | Shows |
|------------|-------|
| `frames` | left- and right-facing C-bracket panels, their headers segmented (C2, default ¼ seam); upright and lying bracket frames around the fixture moon |
| `seams` | every block-element seam, upright (U+2580..U+2588) and lying (U+2588..U+2590); segmented bars (C2) with ½ seams (mirrored) and full seams |
| `pills` | pill clusters of four, three and two columns, clickable; one-row pills |
| `columns` | button columns A1–A4 side by side, each on its defaults: blocks and weighted blocks (with a foot) butted with seams at the top, three-row pills in block letters, half-pills butted against a spine; click a block to light it, and each says how many of its blocks fit |
| `joins` | the orrery and its key in one panel (GUIDES chip checks the centring); places held for E1 sweep and C3 wrist |
| `data` | the quantized meter at five fills, a sparkline; the F1 progress pill on its defaults at 0, 5, 25, 50, 75 and 100%, a colour per row; a place held for G1 |
| `type` | block-letter and one-row bar titles, chips, rail labels, the `labels.ladder` short forms |

| Widget page | Large (left) | Down the right: the same small, then |
|-------------|--------------|----------------------------------------|
| `orrery` | SOL SYSTEM | facing right; inner planets only |
| `sky` | SKY | visible only; with minor planets (BODIES) |
| `moon` | LUNA | between upright brackets; stacked |
| `sol` | SOL | stacked |
| `jira` | WORK ITEMS | columnar catalogue (operations); under a header (viewscreen) |
| `pull-requests` | PULL REQUESTS | right-facing pills (operations); under a header |
| `stardate` | viewscreen-size digits | standard size |
| `telemetry` | TELEMETRY | — |
| `states` | the work-items pane four ways: LIVE, STALE (`CACHED-3H`), DOWN (`OFFLINE`), NEW (`ACQUIRING`). Short titles, because a title wins its bar over chips | |

A right-hand variant is drawn only when it gets its chrome plus four rows, so at
120x40 a page shows the large form and some of the others, and at 181x57 all of
them.
The pages are `WidgetPage` subclasses in `dashboard/bench/widget_pages.py`: a
sample name and a list of `Variant`s (title, constructor options, panel style,
facing, colour, seam). A widget that gains a new form in a layout should gain a
`Variant` here.

### Widget fixtures

`dashboard/bench/samples.py` builds every dashboard widget on fixture data:
`samples.build("jira", columnar=True)`. Options go to the widget's
constructor. The data lives in `dashboard/bench/fixtures/`:

| Fixture | Chosen to show |
|---------|----------------|
| `jira.json` | invented items: in progress, blocked, in review, an epic, backlog, and one summary too long for any pane |
| `pull-requests.json` | invented PRs: approved, changes requested with failing checks, a draft, a pending build, one long title |
| `dialamoon.json`, `moon.jpg` | a real Dial-A-Moon frame and its data (NASA, public domain), 2026-12-15 20:00 UTC |
| `solar-conditions.json`, `sun.jpg` | a real NOAA payload and SDO frame (public domain), shrunk to 512 px. The frame is the discontinued `0304pfss` product; refresh it with lcarcat-3e2 |
| (computed) | orrery, sky and moon at the moon frame's moment, from Greenwich, so the three agree |
| (in code) | stardate at 23:58:47 for its wide digits; telemetry with one low meter, one near full, no battery |

Two widget hooks make this work, and neither knows about the bench:

- **`Widget.freeze()`** keeps the data a widget holds and stops it changing:
  no refresh, and no cache priming either. Without that, the dashboard's
  start-up `prime()` would load the real Jira cache over the fixture.
- **`fixed_julian_day`** on the orrery, sky and moon computes for that moment
  instead of now. Those widgets are not frozen: they still compute once, in the
  background, and the fixed moment and place make the answer the same each run.

Shape pages are built from `dashboard/bench/parts.py`: `TextPart`, `ImagePart`
(defaults to `bench/fixtures/moon.jpg`) and `DrawingPart` (any
`draw(painter, rect)`). They are placed with `Placement`, like any layout.

The code is `dashboard/bench/`. A page is a `BenchPage`, which is a `Layout`
whose `navigation_registry()` and `navigation_names()` point at the bench's
`PAGES` registry rather than at `LAYOUTS`. The app switches screens through
whatever the current screen names, so it never needs to know which set it is in.
Building a planned page means replacing its `planned(...)` entry in `PAGES` with
a class.

**Rule for new shapes:** every lcarcat-2cc.9 shape gets a bench page or a section
of one, and that is its acceptance. A real user in a layout is welcome but not
required (Seth, 2026-12-15).

Capture a bench page with `bash test/captures/dashboard.sh bench/PAGE`, or a
layout by name; `bench/index` is in the default set. Each screen is captured at
both target sizes, as `NAME-120x40.png` and `NAME-181x57.png`, inside a
2400x1600 px headless window (200x60 cells). That window size matters: the
harness default, 1600x1000 px (about 123x38 cells), scrolls anything larger,
which looks like a layout bug but isn't. `LCARCAT_SIZES="181x57"` captures one
size; `LCARCAT_SIZES=native` captures at the window's own size.

## Iterating on a shape

`dashboard/tools/live_preview.py` runs a bench page or a layout, and restarts
it whenever a `.py` file under `dashboard/` or `generate/` is saved:

```
uv run --with pillow --with astropy --with blessed python -m dashboard.tools.live_preview \
    dashboard.app --bench pills
uv run --with pillow --with astropy --with blessed python -m dashboard.tools.live_preview \
    dashboard.app --layout bridge
```

- **How it restarts.** It interrupts the running copy, which leaves the
  alternate screen cleanly, and starts a fresh one with `--hold`. Any module
  that accepts `--hold` and exits cleanly on Ctrl-C works.
- **When the code breaks.** A crash leaves its traceback on screen until the
  next save.
- **What a restart loses.** State, such as which pills are lit.
- **Clicks still work.** `--hold` on its own leaves input on, so pills, chips
  and the rail respond under live preview. Only `--once` and `--frames` turn
  input off.
- **The usual setup.** Run it in a kitty split beside the editor or agent.

The old `dashboard/tools/*_demo.py` scripts are gone. Their drawings are bench
pages now (see "The bench"):

| Was | Now |
|-----|-----|
| `frame_styles_demo` | `--bench frames`, upper half |
| `bracket_frame_demo --view frames` | `--bench frames`, lower half |
| `bracket_frame_demo` (seams) | `--bench seams` |
| `pill_grid_demo` | `--bench pills` |
| `panel_split_demo [--guides]` | `--bench joins` (GUIDES chip) |

## Testing

**Target sizes: 120x40 and 181x57.** 181x57 is Seth's kitty fullscreen at his
font (19x38-pixel cells); 120x40 stands for a smaller window or split. Visual
checks of layouts and bench pages capture at these two sizes. 80x24 was dropped
on 2026-12-15 (Seth): the whole dashboard is never drawn that small, so a layout
that looks poor there is not a defect. The unit tests still build every layout
at small sizes, down to 45x18, but only to catch crashes.

| Question | Run |
|----------|-----|
| Does the arithmetic hold — splits, truncation, parsing, ephemeris? | `uv run --with astropy --with pillow python test/unit/dashboard_test.py` |
| Do the elbows meet their bars? Does it look right? | `bash test/captures/dashboard.sh` |
| Does the tab bar render? | `bash test/captures/tab_bar.sh` |

The split is the usual one for this repo: anything with a computable answer is a
unit test, and anything whose answer is "does this look right" is a capture
evaluated by eye (or by the `visual-inspector` subagent). Screenshots land in
`test/screenshots/dashboard/` and `test/screenshots/tab_bar/`.

A check of cap corners, seams or anything else a pixel or two wide needs zoomed
crops. Ask the `visual-inspector` for them by name (`test/crop_grid.py`, which
takes cell coordinates and a zoom factor). From the full image it reports that a
one-pixel black notch could be missed, and it is right.

`--size COLUMNSxROWS` renders at a fixed geometry without resizing a window, and
`--frames N` exits after N frames, which is what the capture scripts use.
`--offline` renders from cache only, for testing without touching the network.
