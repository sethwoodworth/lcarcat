# Asset Pipeline

How LCARS PNG assets are generated, named, cached, and regenerated at runtime.

Two generators, because this codebase draws a PNG only where cells cannot do the
job: `gen_swoops.py` for the shapes that curve (elbow, cap, swoop, corner), and
`gen_block_text.py` for labels taller than one cell. Everything else is terminal
cells.

---

## gen_swoops.py

`generate/gen_swoops.py` (deployed to `~/.config/kitty/lcars/gen_swoops.py`) generates all LCARS curve images using Pillow. Run via:

```bash
uv run --with pillow generate/gen_swoops.py [options]
```

### gen_block_text.py

`generate/gen_block_text.py` renders a label at bar height — Antonio at weight
700 by default, sized by CAP height rather than line height so an all-caps label
sits centred instead of riding high, letterspaced, supersampled 4x, and rounded
to an exact multiple of the cell box. The caller chooses the colours: a label cut
into a bar takes the LCARS void as its ground and the bar's accent for the
glyphs. `PAD_COLUMNS` keeps a whole cell of ground either side of the letters.

```bash
uv run --with pillow generate/gen_block_text.py --text "STELLAR CARTOGRAPHY"
```

It costs about two columns per character against one for cell text, which is why
callers shorten rather than clip — see `dashboard/labels.py`.

### Shape types produced

| Shape | Description |
|-------|-------------|
| `swoop` | Legacy wide swoop — the full bar + elbow baked into one PNG (kept for backward compatibility) |
| `elbow` | Small left elbow cap: rounded outer corner + inner fillet + 1-row stem stub. The bar fill between elbow and cap is drawn as terminal cells. Left-facing and right-facing (mirrored) variants. |
| `cap` | Right half-round end cap for a vertical bar (2 rows). Left-facing mirror also generated. |
| `corner` | Short-bar elbow for nvim chrome: 1 bar row (tabline height) + 1 stem row, with `--corner-bg` baked black behind the outer curve. Width = `stem + 2` cols. |
| `hcap` | 1-row end cap for horizontal channel separators. Four variants: left/gap1 (off the left rail), right/gap0 (far-right terminus), left/gap0 (gutterless edge), right/gap1 (before a vsplit elbow). |

### Key flags

```
--color HEX      bar color hex (default ff9900)
--cellw PX       cell width  in device px (default 19) — MUST match kitty's CSI 16t reply
--cellh PX       cell height in device px (default 38) — MUST match kitty's CSI 16t reply
--cols N         total columns for legacy swoop (default 48)
--elbow-cols N   width of the small elbow cap (default 5)
--stem-rows N    rows the stem descends below the 2-row bar (default 1)
--bar-rows N     bar height for nvim corner elbows (default 2; nvim uses 1)
--stem-cols N    gutter width for nvim corner elbows (default 1; nvim passes textoff)
--corner-bg HEX  bake opaque fill behind the outer curve (use 000000 for nvim corners)
--outdir DIR     output directory
```

---

## Elbow stem geometry invariants

- `STEM_COLS = 1` is fixed for all `elbow` and `swoop` assets. The `--stem-cols` flag only
  applies to `corner` assets. This invariant is not exposed as a parameter — legacy elbows
  always have a 1-cell-wide stem.

- The inner fillet arc occupies approximately image cols `1` to `ELBOW_W - 1` at the stub row
  (image row 2 for top elbows; row 0 for bottom elbows). For the default 5×3-cell elbow,
  the fillet is visible at cols 1–3 from the image's left edge. Fillet radius in the Python source:
  `r_in = min(stemW * 0.9, ch * 0.6)` device px — approximately 17 px at 19×38 px/cell.

- **The 1-col bar overlap rule:** start the `LcarsTermBar` highlight 1 col *inside* the elbow
  (`bar_x0 = lp + ELBOW_W - 1`) to close the 1-px antialiased-edge gap visible at the bar/image
  seam. The overlapping col is covered by solid bar pixels in the image; visually seamless.

- **Bar highlight must extend under the cap:** use `bar_w = (lp + bw) - bar_x0` rather than
  stopping at `cap_x`. The 2×2 cap image has transparent outer corners; if the cells behind them
  are black (not bar-colored), the corners appear as sharp black right-angles instead of a smooth
  round end. Painting periwinkle under the full cap area lets the transparent pixels blend correctly.

---

## Filename format (`asset_name()`)

Every PNG is named for the inputs that change its rendered shape, so distinct variants coexist instead of overwriting one fixed name:

```
{kind}-{orient}-{facing}-{color}[-background{hex}]-{cols}x{rows}cells-{cellw}x{cellh}pixels[-gap{n}].png
```

Examples:
```
elbow-top-left-9999ff-5x3cells-19x38pixels.png
cap-round-right-9999ff-2x2cells-19x38pixels.png
corner-top-left-9999ff-background000000-3x2cells-19x38pixels.png
hcap-round-left-9999ff-background000000-1x1cells-19x38pixels-gap1.png
```

**This format is a contract shared by three places:**
1. `generate/gen_swoops.py` — writes the files with this name
2. `zsh/prompt_lcars.zsh` (`_lcars_set_asset_paths`) — builds expected filenames for the prompt
3. `nvim/lua/lcars/chrome.lua` (`asset_name()`) — Lua mirror of the Python function

If you change the format in one place, change it in all three.

---

## The `--cellw`/`--cellh` contract

`--cellw` and `--cellh` **MUST** match kitty's actual `cell.width × cell.height` reported by CSI 16t (device pixels on HiDPI). Any mismatch causes kitty to aspect-fit the PNG into the cell box and center on the constraining axis, producing a 1–2 device-pixel inset between the image and the plain background cell at the same column.

Default values (19×38) are correct for font_size 18 Fantasque Sans Mono. They change with font size, font face, or display DPI. Do not hard-code a single cell-size filename anywhere.

See `docs/kitty-graphics.md` for the full aspect-fit math and why this matters.

---

## Runtime cell-probe and on-demand regen (zsh)

The zsh prompt probes kitty's actual cell dimensions at enable time and after every `SIGWINCH` (font zoom, display change, split resize). Key functions in `zsh/prompt_lcars.zsh`:

**`_lcars_probe_cell_size`** — sends CSI 16t, reads the reply, updates `_LCARS_CW`/`_LCARS_CH`, rebuilds filename constants via `_lcars_set_asset_paths`, clears `_LCARS_IMAGES_SENT` if dims changed.

**`_lcars_set_asset_paths`** — rebuilds `_LCARS_ELBOW_LEFT`, `_LCARS_ELBOW_RIGHT`, `_LCARS_CAP_LEFT`, `_LCARS_CAP_RIGHT` from the current `_LCARS_CW`/`_LCARS_CH` and color. It first calls `_lcars_cap_cols`, which recomputes the cap's column count with the generator's own formula, so the cap filename the prompt asks for is the one `gen_swoops.py` writes at any cell aspect.

**`_lcars_ensure_assets`** — checks if the four prompt-used PNGs exist for the current dims. If any are missing, invokes:

```bash
uv run --with pillow $_LCARS_GEN_PY \
  --color "$_LCARS_COLOR" --outdir "$_LCARS_DIR" \
  --cellw "$_LCARS_CW" --cellh "$_LCARS_CH"
```

This is cheap when assets already exist. It only runs `gen_swoops.py` on a cache miss.

> **Edges are pixel-exact on purpose.** `make_swoop` draws at 4x and shrinks with a
> box filter, and pulls its right- and bottom-facing interior edges in by one
> supersampled pixel, because PIL's `polygon()` fills its boundary pixel. Without
> both, the bar's bottom edge and the stem's right edge carried a ~25% pixel past
> the cell boundary (a faint line under the bar, a stem a quarter pixel too wide
> next to a plain background cell), and Lanczos left ~6% ringing on either side
> (`lcarcat-3zf`). Measure an edge as the alpha across it: `[255, 255, 0, 0, 0]`
> is right.
>
> **A geometry change does not invalidate anything.** Asset filenames encode the
> kind, colour, cell count and cell pixel size — never the corner radii. So after
> editing a shape in `gen_swoops.py` (say the elbow radius constants), every
> cached PNG still *looks* current to the existence check above, and the prompt,
> nvim and the dashboard all go on using the old drawing. Regenerating the repo's
> `assets/` fixes only the checked-in 19×38 set. To push a shape change
> everywhere, prune the caches so the runtime regenerates them:
>
> ```bash
> uv run --with pillow generate/gen_swoops.py --color 9999ff   # repo assets/
> ./deploy.sh --prune-assets                                   # deploy, then bin the rest
> ```
>
> `--prune-assets` deletes the generated PNGs in `~/.config/kitty/lcars` that
> this deploy did not write (the font-size variants the prompt made at runtime),
> plus `~/.cache/nvim/lcars` and `~/.cache/lcarcat/dashboard-assets`. Each comes
> back on demand: the prompt on its next `SIGWINCH` or new shell, nvim on its
> next start, the dashboard on its next run. Add `--dry-run` to list first.

---

## Runtime regen in nvim chrome

`nvim/lua/lcars/chrome.lua` does the same via `image.nvim`'s `term.get_size()`:

```lua
local sz = require('image.utils.term').get_size()
local cw = math.ceil(sz.cell_width)
local ch = math.ceil(sz.cell_height)
```

Assets are cached per `(cellw, cellh, gutter_width)` in `stdpath('cache')/lcars/<cw>x<ch>-<stem>/`. A cell-size change invalidates `state.gen` (the generated-widths set), triggering a fresh regen.

---

## Never rewrite an asset PNG in place

Every PNG write goes through a sibling temp file and `rename(2)` — `save_atomic()`
in `gen_swoops.py`, and the temp-plus-`mv` in `deploy.sh`'s `deploy_one()`. Do not
add a bare `img.save(path)` or a plain in-place copy onto a deployed asset.

Why: the zsh prompt transmits images with `t=f` (`_lc_transmit`, `prompt_lcars.zsh`),
so kitty is handed a *path* and reads/mmaps the file asynchronously, on its own
schedule. image.nvim does the same for the nvim-side assets. An in-place write opens
the destination `O_TRUNC`, so the file is momentarily zero bytes — and a reader with
it mmap'd faults past a truncated EOF, which is SIGBUS, not a recoverable I/O error.
That crashed kitty on 2026-08-26 (lcarcat-46w).

`rename(2)` is atomic on APFS and swaps the directory entry instead: an existing
mapping keeps the old inode, alive until the reader closes it. The temp must be a
sibling (same filesystem) and, for PIL, must keep a `.png` suffix — `Image.save()`
infers the format from the extension.

## Supersampling

`gen_swoops.py` draws at 4x supersample (`SS = 4`) then downscales with `Image.LANCZOS` to the final pixel dimensions. This makes the outer corner and inner fillet smooth despite being small shapes. The supersample factor cancels out of the `round_cap_cols` formula, so the declared column width always matches the image actually drawn.

---

## Baked negative space (`--corner-bg`)

For nvim corner elbows and hcaps, pass `--corner-bg 000000`. This bakes an opaque black rectangle into the outer-curve sliver (the transparent area above/left of the outer arc). The inner fillet and buffer side stay transparent.

This lets the elbow show its curved edge over anything — periwinkle window separators, other windows' cells — that we can't paint via highlight groups. Without baked negative space, the transparent corner reveals whatever is behind it (often periwinkle, which blends the curve away).

---

## Verification after (re)generating

Before deploying a new asset set:

```bash
sips -g pixelWidth -g pixelHeight path/to/elbow.png
```

Verify that `pixelWidth == cols * cellw` and `pixelHeight == rows * cellh` exactly. A wrong-sized asset is the classic regression.
