# Test Analysis Tools

<!-- Read this doc when: you have a capture or a live session and need to answer a question about it —
     which cell a thing rendered in, what color a cell actually is, how wide a line is. -->

The tools that answer questions about rendered output: cell colors, cell
coordinates, and line widths. For running tests see [`docs/testing.md`](testing.md);
for driving the kitty/nvim harness see [`docs/test-harness.md`](test-harness.md).

---

## Measuring rendered output (width and content assertions)

**`block_record.lines` are raw PTY bytes, including ANSI.** baleia strips the
escape sequences only when writing into the buffer (`frame_buffer.append_line`
calls `baleia.buf_set_lines`). So `#line` / `len(line)` over `rec.lines` counts
escape bytes and wildly overstates the rendered width — a colorized `ls` line
that renders as 118 cols measures 203.

Pick the right source for what you are asserting:

| Asserting about | Read | Measure with |
|-----------------|------|--------------|
| what the PTY emitted | `rec.lines` | strip ANSI first |
| what is on screen | `nvim_buf_get_lines` | `vim.fn.strdisplaywidth` |
| what the terminal model holds | `get_cell_grid.py` | cell records |

A regex that works for the stripping case:

```python
ANSI = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
```

When comparing a max buffer line width against frame geometry, remember that
header/footer rows are one char wider than a full-width content line (the
trailing pad space past the bar). See "Frame geometry and coordinate systems"
in `docs/nvim-terminal-frame.md` for the exact numbers.

## Pixel and semantic color tools

### Coordinate systems

Three coordinate systems appear in the tools. Keep them straight:

- **Device pixels** — raw pixels in the PNG, on both backends. (On a Retina Mac that is 2× logical pixels; on the sway backend it is whatever `LCARCAT_SWAY_SCALE` makes it.)
- **Terminal cells** — a grid of rows × cols. Cell `(row, col)` covers device pixels `(col * cellw, row * cellh)` to `((col+1) * cellw - 1, (row+1) * cellh - 1)`, where `cellw`/`cellh` are the measured device-pixel size from `LABEL.json`. There is no separate scale factor.
- **Semantic colors** — the SGR `\e[48;2;r;g;b;m` values nvim wrote, independent of pixels.

The pixel tool (`analyze_gutter_cells.py`) works in device pixels, anchored to the terminal content top. The semantic tool (`get_cell_grid.py`) works in cell rows, anchored to row 0 of the terminal buffer. Both skip the same number of rows at the bottom by default (1 for the nvim statusline).

### The one-lattice assumption — kitty splits break it

**Every pixel→cell tool here (`overlay_grid.py`, `crop_grid.py`, `analyze_gutter_cells.py`, `analyze_left_edge.py`) assumes the whole screenshot is one cell lattice: a single origin plus a uniform cell size.** That assumption holds for exactly one situation, which is also the only situation the capture scripts produce:

> **One kitty pane, filling the window.** Then cell (0,0) is at pixel (0,0), the cell size is uniform, and any remainder pixels land at the right and bottom edges.

It is false the moment the capture contains **more than one kitty window (pane)**. Measured against a live kitty on 2026-09-11 (`lcarcat-qbg`) — same vertical split, three OS window widths, on the Mac (19×38px cells):

```
1700px wide   gap 10px (0.53 cell)   pane-2 lattice offset  9px   MISALIGNED
1705px wide   gap 15px (0.79 cell)   pane-2 lattice offset 14px   MISALIGNED
1710px wide   gap 20px (1.05 cell)   pane-2 lattice offset  0px   aligned
```

Stacked splits behave identically: panes of exactly 28.000 rows separated by a 21px gap and offset by 21px of a 38px row. kitty gives each pane a whole number of **cells**, then splits the leftover sub-cell pixels — roughly half into the inter-pane gap, half to the far edge. Alignment happens only when that arithmetic lands on a multiple of the cell size, which is a coincidence and not a rule. Do not generalise from a capture that happens to line up; the first measurement taken of this was the aligned case and it nearly established the opposite conclusion.

**The failure is silent and looks like a rendering bug.** Only the top-left pane has origin (0,0). Overlay one grid across a split capture and every other pane is labelled with cell indices that are off by a *fraction* of a cell, so the grid lines cut through glyphs instead of between them. Nothing errors; the numbers are simply wrong.

**Rules:**

1. **Do not run `overlay_grid.py` or `crop_grid.py` on a capture containing kitty splits.** Their output is not merely approximate there, it is wrong.
2. **nvim windows inside one kitty pane are fine.** nvim owns that pane's grid, so all of its splits, separators and floats share one lattice exactly. This is the common case — all chrome, block-frame and split testing lives here.
3. **For a genuinely multi-pane question, use `get_cell_grid.py`.** It reads `kitty @ get-text --ansi` for a *named* window (`--window N`), so it is the per-window cell model and the question of cross-pane alignment never arises.
4. **If you must inspect pixels in a non-first pane,** capture that pane alone, or derive its origin by measurement (fill the pane with a solid color and find its bounding box) and pass `--term-left/--term-top` explicitly. Per-pane support is tracked in `lcarcat-bc1`.

---

### test/analyze_gutter_cells.py

**What it answers:** "Did this column of cells actually render as the expected color in the screenshot?"

Samples the **center pixel** of each cell in a named column. This avoids false positives from anti-aliasing and sub-pixel rendering at cell boundary edges — the root cause of the prior LineNo gutter false positives when scanning `x=0`.

```
analyze_gutter_cells.py <png>
    [--cellw PX]         device px per cell, width  (default: measured, from <png>.json)
    [--cellh PX]         device px per cell, height (default: measured, from <png>.json)
    [--term-left PX] [--term-top PX]   origin of cell (0,0) (default: from <png>.json)
    [--gutter-col 0]     which terminal column to check (default: 0)
    [--skip-rows 0]      skip N cell rows from the top (e.g. nvim winbar)
    [--skip-bottom 1]    skip N rows from the bottom (default: nvim statusline)
    [--expect-bg COLOR]  assert all sampled cells match this bg color
    [--verbose]          print per-cell color table

Exit 0 = pass, 1 = assertion failed.
```

**Color names understood:** `periwinkle` (#9999ff), `stem` (same), `orange` (#ff9900), `black`, `sky` / `sky-blue` (#6699cc), `gold`, `sage`, `red`, `lilac`, `stem-dim`. Also accepts `#rrggbb` hex.

**Cell center formula:**

```
cx = col * cellw + cellw // 2
cy = terminal_top + row * cellh + cellh // 2
```

`terminal_top` is detected by scanning for the first near-black pixel at `x=0` (terminal chrome is above; content starts at first black row).

**When to use:** Assertion after a snapshot. Use it when you want to confirm the final rendered color of a gutter, bar, or bg cell region.

**When not to use:** If you need to detect fine horizontal alignment (e.g. elbow flush with stem), use `analyze_left_edge.py` instead — it scans raw pixel rows and can detect sub-cell insets that cell-center sampling would miss.

---

### test/get_cell_grid.py

**What it answers:** "Did nvim (or the shell) actually write the expected color into kitty's terminal model for this column?"

Calls `kitty @ get-text --ansi --extent screen` and parses the full SGR state machine — including `38;2;r;g;b` 24-bit truecolor (what nvim emits with `termguicolors = true`). Outputs one record per cell: `(char, fg_rgb, bg_rgb)`.

```
get_cell_grid.py
    --socket unix:/tmp/lcarcat-test.sock  (required)
    [--window N]       kitty window id from `kitty @ ls .windows[].id`
    [--col 0]          terminal column to inspect (default: 0)
    [--skip-rows 0]    skip N rows from the top
    [--skip-bottom 1]  skip N rows from the bottom (default: nvim statusline)
    [--expect-bg COLOR] assert all sampled cells have this bg color
    [--verbose]        print per-row table of char, fg, bg

Exit 0 = pass, 1 = assertion failed, 2 = tool error (kitty unreachable).
```

**What it parses:** SGR sequences from `get-text --ansi`: reset (`0m`), 24-bit color (`38;2;r;g;b` / `48;2;r;g;b`), 256-color (`38;5;n` / `48;5;n`), classic 8-color (`30–37` / `40–47`), bright (`90–97` / `100–107`), default (`39`/`49`), bold/italic/underline (ignored for color purposes). Non-CSI sequences (APC kitty graphics, OSC) are skipped.

**Getting the window id:** `kitty @ ls` returns JSON. The window id for a specific pane:

```bash
WIN_ID=$(kitty @ --to "$SOCK" ls | python3 -c '
import sys, json
d = json.load(sys.stdin)
wins = []
for osw in d:
  for t in osw.get("tabs", []):
    for w in t.get("windows", []):
      wins.append(w["id"])
print(wins[-1])
')
```

For a scenario with multiple panes, parse by `is_self`, `is_focused`, or position in `t["windows"]` rather than assuming `wins[-1]`.

**Caveat — the `Grid: N rows x M cols` header.** `M` is
`max(len(row) for row in grid)`, the longest *parsed* row, not the terminal
width. Rows holding kitty graphics placeholders parse long, so a 181-col
terminal can report `362 cols`. This does not mean column indexing is skewed:
`--col N` still maps to terminal col `N` for ordinary text rows. Do not
"correct" for it.

**When to use:** When you want to confirm the terminal *model* has the right color — i.e., that the highlight group chain in nvim actually emitted the right SGR. Use this alongside a pixel check when debugging a gutter color regression.

**When not to use:**
- When kitty is no longer running (snapshot-only workflows). The tool needs a live socket.
- When testing zsh prompt colors. The prompt outputs raw escape sequences and the cells may change on the next prompt redraw. Capture a snapshot instead, then use `analyze_gutter_cells.py`.
- When the cell content is a kitty graphics placeholder (U+10EEEE). The `get-text` output for those cells is the raw placeholder codepoint with the image-id foreground color, not the visible rendered color.

---

### test/diff_captures.py

**What it answers:** "Are these two captures the same, and if not, which cells differ and by how much?"

```
diff_captures.py A.png B.png [--tolerance N]
```

Prints how many pixels differ, the largest per-channel delta, and the differing cells grouped by row (cell size from `A.json`). Exit 0 if every pixel is within `--tolerance` (default 0), 1 if not, 2 on a size mismatch. Use it to check that a capture is repeatable (two runs, tolerance 0 on the same renderer) or that a change moved only what it should. Mask the prompt's clock cell range in any prompt comparison, since the timestamp has seconds. How it showed GPU and software rendering agree to one colour level: [`docs/test-harness.md`](test-harness.md#capture-backend-on-linux).

---

### test/overlay_grid.py

**What it answers:** "Which cell column and row does this rendered element occupy?"

Annotates a screenshot PNG with semi-transparent cyan grid lines at every cell boundary, labelling every Nth column and row with its index. Creates a shared coordinate vocabulary between user and agent — feedback like "the cap arc starts at col 7, one cell too late" becomes unambiguous.

```
overlay_grid.py <input.png> <output.png>
    [--cellw PX]              device px per cell width  (default: measured, from <input>.json)
    [--cellh PX]              device px per cell height (default: measured, from <input>.json)
    [--term-left PX]          x of col 0 left edge (default: from <input>.json, 0)
    [--term-top PX]           y of row 0 top edge (default: from <input>.json, 0)
    [--label-every-n-cols 5]  label every Nth column  (default: 5)
    [--label-every-n-rows 3]  label every Nth row     (default: 3)
```

**Cell size and origin come from the capture, not from this file.** `snapshot` writes `LABEL.json` beside every PNG (`test/cellgeom.py`); the tools read it and refuse to run without it, so for a harness capture you pass only the PNGs:

```bash
uv run --quiet --script test/overlay_grid.py input.png output.png
python3 test/cellgeom.py show input.png      # what it will use
```

With fullscreen launch (`--start-as=fullscreen`), `placement_strategy top-left` and `window_padding_width 0`, cell (0,0) is at pixel (0,0) — no partial-cell leading gap. The PIL tools carry inline `uv` script headers, so `uv run --script` supplies Pillow.

**That holds for a single kitty pane only.** If the capture contains a kitty split, only the top-left pane starts at (0,0) — every other pane has its own origin, offset by a sub-cell amount, and this tool will label them wrongly without erroring. See [The one-lattice assumption](#the-one-lattice-assumption--kitty-splits-break-it) above; use `get_cell_grid.py --window N` for multi-pane questions.

**Cell dimensions depend on font, size, platform and output scale** (12×26, 25×51 and 19×38 have all been measured for the same font config), which is why there is no default. A PNG that did not come from `snapshot` has no `LABEL.json`: pass `--cellw`/`--cellh` explicitly, with values from a CSI 16t probe (`ESC[16t` → reply `ESC[6;<height>;<width>t`) or `kitten icat --print-window-size`.

**When to use:**
- When debugging geometry issues: which cell does the LCARS elbow image start at? Does the periwinkle bar span the expected columns?
- When reporting or diagnosing issues with LCARS block frame rendering — add a grid overlay to the screenshot before filing a bead so cell positions are unambiguous.
- After any image placement or highlight group change, overlay the grid on the before/after screenshots to confirm the change landed at the right cell.

**When not to use:**
- For programmatic pass/fail assertions — `get_cell_grid.py --expect-bg` is the right tool.
- When you need rendered pixel colors — `analyze_gutter_cells.py` samples the actual screenshot pixels.

**Screenshot harness integration:** The `snapshot` subcommand in `screenshot_harness.sh` captures at device pixel resolution with no OS chrome (fullscreen mode). Pass the captured PNG directly to `overlay_grid.py` — no scale factor needed.

```bash
./test/screenshot_harness.sh snapshot my-tab
python3 test/overlay_grid.py \
  "$SHOT_DIR/my-tab.png" \
  "$SHOT_DIR/my-tab-grid.png"
```

---

### test/analyze_left_edge.py

**What it answers:** "Is the elbow image visually flush with the plain stem bg cell to its right?"

Scans raw pixel rows at the leftmost 80 device pixels of a screenshot. Reports per-row: first non-black pixel x-offset, color at x=0, color at x=2. Identifies the STARDATE row (sky-blue at x=0) and periwinkle stem rows (elbow area).

No `--expect` mode — output is a diagnostic text table for human or agent evaluation.

**When to use:** Diagnosing horizontal alignment of the zsh prompt elbow. Not suited for cell-level gutter color assertions (use `analyze_gutter_cells.py` instead).

---

