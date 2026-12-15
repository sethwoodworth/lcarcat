# lcarcat — Codebase Overview

LCARS-themed terminal chrome for kitty + zsh + neovim. Curved elbows and caps are small PNGs placed with the kitty graphics protocol; everything else is colored terminal cells.

---

## Repo layout

```
lcarcat/
├── zsh/
│   ├── lcars_prompt_data.zsh   — headless: prompt state + OSC 133/7/7447 feed, no rendering
│   └── prompt_lcars.zsh        — LCARS swoop prompt (renders on top of the above)
├── kitty/
│   ├── lcars.conf              — kitty color theme + font config
│   ├── tab_bar.py              — custom LCARS tab bar (tab_bar_style custom)
│   ├── lcarcat.keybindings.conf — keybindings
│   ├── kitty-lcars.patch       — kitty source changes for the patched build (experimental)
│   ├── install_kitty_lcars.sh  — builds and installs kitty-lcars.app (macOS only)
│   └── tab_bar_images.py       — experimental two-row image tab bar; kitty-lcars only, not deployed
├── nvim/
│   ├── colors/lcars.lua        — nvim colorscheme
│   └── lua/lcars/
│       ├── chrome.lua          — outer frame elbows/caps via image.nvim
│       ├── command_buffer.lua  — LCARS-styled ex-mode buffer
│       ├── statusline.lua      — statusline segments
│       ├── tabline.lua         — tabline segments
│       └── palette.lua         — color table (runtime source of truth)
├── dashboard/                  — LCARS landing page for a kitty pane (see docs/dashboard.md)
│   ├── canvas.py               — absolutely-positioned cell grid + ANSI serialiser
│   ├── segments.py             — reusable LCARS pieces: bar, elbow, cap, chip, rail, panel
│   ├── widgets/                — what fills a panel (jira, pull requests, orrery, sky, …)
│   ├── bench/                  — `--bench`: a page per shape and per widget, fixture data
│   ├── sources/                — Jira, GitHub, ephemeris, system telemetry
│   └── layouts.py              — named arrangements of widgets into panels
├── generate/
│   ├── gen_swoops.py           — curve PNGs (elbows, caps, swoops); deployed to ~/.config/kitty/lcars/
│   ├── gen_block_text.py       — bar-height block-letter labels, baked to PNG
│   ├── measure_elbow.py        — measures a reference elbow's radii (docs/elbow-measurement.md)
│   ├── mockup_edges.py         — SVG/HTML mockups of pane-edge grammars (lcarcat-05h.5)
│   └── gen_app_icon.py         — kitty-lcars app icon
├── assets/                     — pre-built PNGs for zsh prompt at 19×38 device px per cell
├── docs/                       — engineering reference docs (this directory)
├── test/
│   ├── screenshot_harness.sh   — drive kitty via remote control, capture screenshots
│   ├── analyze_left_edge.py    — raw pixel row scan for elbow/stem alignment
│   ├── analyze_gutter_cells.py — cell-center pixel sampler; asserts gutter column bg color
│   ├── get_cell_grid.py        — kitty @ get-text parser; asserts semantic SGR bg color
│   └── scenarios/              — named test scripts (prompt alignment, resize, nvim)
├── demos/                      — preview scripts for visual elements
├── deploy.sh                   — copy repo files to ~/.config; run after every edit
└── AGENTS.md                   — agent invariants and task routing (start here)
```

---

## Three subsystems

| Subsystem | Key files | Shared asset store |
|-----------|-----------|-------------------|
| **zsh** | `zsh/lcars_prompt_data.zsh` (data), `zsh/prompt_lcars.zsh` (render) | `assets/` (19×38 px) |
| **kitty** | `kitty/lcars.conf`, `kitty/lcarcat.keybindings.conf` | (theme only, no PNGs) |
| **nvim** | `nvim/lua/lcars/chrome.lua` + siblings | `stdpath('cache')/lcars/` (generated at runtime) |

All three subsystems share `generate/gen_swoops.py` for PNG generation and the asset filename format (see below).

---

## Core rendering principle

PNGs are drawn only where a shape actually curves — the elbow corner and the right round cap. Every flat run is colored terminal cells (`\e[48;2;R;G;Bm` background). When adding a visual element, ask "can this be a background cell?" first.

---

## Asset filename contract

Every PNG is named for the inputs that change its rendered shape. The format is shared by `gen_swoops.py`, `zsh/prompt_lcars.zsh` (`_lcars_set_asset_paths`), and `nvim/lua/lcars/chrome.lua` (`asset_name()`). If you change it in one place, change it in all three.

```
{kind}-{orient}-{facing}-{color}[-background{hex}]-{cols}x{rows}cells-{cellw}x{cellh}pixels[-gap{n}].png
```

Examples:
```
elbow-top-left-9999ff-5x3cells-19x38pixels.png
cap-round-right-9999ff-2x2cells-19x38pixels.png
corner-top-left-9999ff-background000000-3x2cells-19x38pixels.png
```

`cellw`/`cellh` must match kitty's CSI 16t reply exactly. See `docs/asset-pipeline.md` for the full spec.

---

## Where to go next

| I want to… | Read |
|-----------|------|
| Work on the zsh LCARS prompt | [`docs/zsh-prompt.md`](zsh-prompt.md), [`docs/asset-pipeline.md`](asset-pipeline.md) |
| Work on kitty config or image rendering | [`docs/kitty-graphics.md`](kitty-graphics.md), [`docs/asset-pipeline.md`](asset-pipeline.md) |
| Work on nvim chrome (elbows, caps, frame) | [`docs/nvim-chrome.md`](nvim-chrome.md), [`docs/asset-pipeline.md`](asset-pipeline.md) |
| Work on colors or the palette | [`docs/palette.md`](palette.md) |
| Run the test suite (`test/run_all.sh`), run screenshot tests, or see which tests exist | [`docs/testing.md`](testing.md) |
| Write or debug a scenario script (kitty harness, timing, scripted input) | [`docs/test-harness.md`](test-harness.md) |
| Inspect rendered output (cell colors, cell coordinates, line widths) | [`docs/test-tools.md`](test-tools.md) |
| Drive nvim via kitty socket (tab nav, messages, image timing) | [`docs/nvim-harness.md`](nvim-harness.md) |
| Debug image.nvim placement/scroll quirks (buffer-bound images, off-by-one rows, horizontal scroll) | [`docs/nvim-harness.md`](nvim-harness.md) |
| Deploy changes to ~/.config | [`docs/deployment.md`](deployment.md) |
| Make design or layout decisions | [`docs/lcars-design.md`](lcars-design.md) |
| Check what outside LCARS sources say, or translate their terms | [`docs/lcars-references.md`](lcars-references.md) |
| See what a planned LCARS shape should look like | [`docs/lcars-gallery.html`](lcars-gallery.html) — design-canvas source; the link to view it is in its header comment |
| Draw a shape, border or frame that would span two kitty panes | [`docs/lcars-design.md`](lcars-design.md#11-no-shape-crosses-a-kitty-pane-boundary) — rule 11: it can't, and why (measured) |
| Measure a shape off a reference prop | [`docs/elbow-measurement.md`](elbow-measurement.md) |
| Use or define terms for shell/terminal structure (block, frame, stem, header, footer, rail, gap) | [`docs/terminal-block-terminology.md`](terminal-block-terminology.md) |
| Understand PNG generation or asset caching | [`docs/asset-pipeline.md`](asset-pipeline.md) |
| Work on the nvim terminal frame (blocks, PTY, frame_renderer/frame_buffer/term_input) | [`docs/nvim-terminal-frame.md`](nvim-terminal-frame.md) |
| Change what the shell tells nvim (chips, prompt metadata over the wire) | [`docs/osc-7447.md`](osc-7447.md) — the protocol spec, written to stand alone |
| Change what the prompt *knows*, or add a zsh precmd/preexec hook | [`docs/zsh-prompt.md`](zsh-prompt.md) — hook ordering is load-bearing; do not append blindly |
| Look up nvim API behaviour or plugin capability for the terminal frame | [`docs/nvim-terminal-research.md`](nvim-terminal-research.md) |
| Write ANSI output into a `modifiable=false` display buffer (baleia) | [`docs/spike-2-baleia-findings.md`](spike-2-baleia-findings.md) |
| Work on the LCARS dashboard, or reuse its segment library | [`docs/dashboard.md`](dashboard.md) |
| Put a title, chip or rail block in a bar | [`docs/lcars-design.md`](lcars-design.md) for the rules, [`docs/dashboard.md`](dashboard.md) for the drawing |
| Make something clickable, or read the mouse | [`docs/dashboard.md`](dashboard.md) — "Interaction" |
| See a shape or widget on the bench (`--bench`), or add a bench page | [`docs/dashboard.md`](dashboard.md#the-bench) — `dashboard/bench/` |
| Live-reload a demo or layout in a kitty split while iterating on a shape | [`docs/dashboard.md`](dashboard.md#iterating-on-a-shape) — `dashboard/tools/live_preview.py` |
| Separate segments with a seam: a whole black cell, or a block-element glyph | [`docs/lcars-design.md`](lcars-design.md#seam) for the rules, [`docs/dashboard.md`](dashboard.md) — "Glyph seams" for the code |
| Screenshot the user's own kitty rather than the headless harness | [`docs/test-harness.md`](test-harness.md) — "Photographing the user's own kitty instead": check focus first |
| Change the kitty tab bar | [`docs/dashboard.md`](dashboard.md) — "The tab bar"; [`docs/kitty-tab-bar.md`](kitty-tab-bar.md) for kitty's limits there (no images), reloading, and testing |
| Work on kitty-lcars, the patched kitty (images on the tab bar, single reload) | [`docs/kitty-tab-bar.md`](kitty-tab-bar.md#kitty-lcars-the-patched-build) — "kitty-lcars: the patched build" |
| Sync beads between machines, or set up `bd` on a new one | [`docs/beads-sync.md`](beads-sync.md) — `bd dolt pull` / `bd dolt push`; no JSONL export |
| Pick up the nvim split / pane-edge redesign (lcarcat-05h) | [`docs/pane-edge-design-plan.md`](pane-edge-design-plan.md) — sequence, prompts, current status |
| Understand why a design decision was made under an epic | [`docs/architecture-decisions.md`](architecture-decisions.md) |
