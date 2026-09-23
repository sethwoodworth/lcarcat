# lcarcat — state & roadmap

Compacted state of the project (extracted from a personal kitty + zsh LCARS setup).
See `README.md` for nomenclature.

## Done

- **Kitty LCARS theme** — `kitty/lcars.conf`: 16-color palette (sage green slot
  `#88bb88`/`#99cc99`, cyan `#99ccff`, hot br-red `#ff3300`; `#ff9900` reserved for chrome),
  black tab strip with orange active / periwinkle inactive **pills** (rounded caps), LCARS
  borders. Switchable by `include`-ing it from `kitty.conf` after your base colorscheme.
- **Swoop asset generator** — `generate/gen_swoops.py` (Pillow, run via `uv`): produces the
  `elbow-top/bottom` left caps (rounded corner + stem + inner fillet), their horizontal
  `-mirror` twins (stem on the right), the `cap-right`/`cap-left` round caps, and legacy wide
  `swoop-top/bottom`. Recolor/resize via flags.
- **Cell-based LCARS prompt** — `zsh/prompt_lcars.zsh`: bar = colored terminal cells, only
  the elbow + cap are images. **Color chips** with combed 1-col gaps — error (red, no glyph),
  venv (lilac), python (sky), and git (gold **branch** + `NN-WORD` chips: `NN-STAGED`/
  `NN-MODIFIED`/`NN-UNTRACKED`) — plus the path as a **label chip** on the bottom bar row.
  Input on the **stem** (orange bg cell + space, no symbol; continued via `PROMPT2`). Commands
  are bracketed by dim scrollback lines with a **1-col LED cell** (sky start / green-ok /
  red-fail) carrying `STARDATE <JDN>` + UTC datetime + duration. Toggle `lcarsprompt on|off`;
  guards for kitty/tmux/ssh; reserves rows so it renders at the screen bottom.
- **Deploy** — `deploy.sh` copies repo → `~/.config` and verifies each file (`--dry-run` to
  preview); destinations hardcoded for now (see *Packaging*).
- **Scrollback navigation** — `kitty/keybindings.snippet.conf`: `scroll_to_prompt` binds
  over the OSC 133 marks kitty shell-integration already emits.
- **Demos** — `demos/*.sh`: palette swatches, swoop shapes, cell-bar styles, prompt layout,
  timestamp styles.

- **`:LcarsTerm` — neovim terminal frame** — `nvim/lua/lcars/`: a replacement for `:terminal`
  that renders each shell command as an LCARS **block**. `pty_session.lua` runs the shell under
  `jobstart(pty=true)` and parses OSC 133 A/B/C/D out of the raw byte stream into block
  lifecycle events; `block_record`/`frame_buffer` hold the model; `frame_renderer` draws the
  header bar, chips, stem and footer. Header chips come from the shell over **OSC 7447**
  (`docs/osc-7447.md`) — the shell names what a chip *means*, nvim maps meaning to color. Exit
  status is nvim's own, derived from OSC 133;D. Working prototype: blocks, chips and outcome
  render live, with unit suites plus kitty screenshot harnesses. Not yet complete — full-screen
  programs need alternate-screen passthrough, and block navigation/folding are queued.
- **Prompt data/render split** — `zsh/lcars_prompt_data.zsh` is a headless layer that gathers
  prompt state and emits the OSC feed while drawing nothing; `zsh/prompt_lcars.zsh` renders on
  top. One source of truth for prompt *data*, and the feed became testable without a terminal.

- **LCARS dashboard** — `dashboard/`: a full-screen landing page for a kitty pane, built from
  the same segment library as the prompt (panels, rails, chips, meters, block-letter titles).
  Five layouts, switched from the navigation rail or `--layout`: the sky ones (orrery with its
  key, moon, sun, sky readout, clock) and the work ones (Jira tickets assigned to you, your
  open GitHub pull requests), fetched through `acli`/`gh` and cached to disk. Screenshots in
  the README show only the sky layouts — the work panes carry real tickets.
- **Custom kitty tab bar** — `kitty/tab_bar.py` draws the whole strip rather than filling in a
  title template: a rail stub, a capped pill per tab, and a right-aligned stardate and clock.
  That strip cannot show images at all, so the rounded ends are powerline glyphs; the reason,
  and the rest of what kitty allows there, is in `docs/kitty-tab-bar.md`.
- **Block-letter labels** — `generate/gen_block_text.py` bakes a label in Antonio at bar height,
  which a terminal cell cannot do, and the dashboard sets every frame and panel title in it.

## Won't build (and why)

Things that were built or attempted and then shown to be impossible, kept here so the
reasoning is not rediscovered.
- **Swoop bars in scrollback do not survive a width change** — and cannot. A bar drawn at one
  width keeps it: scrollback is immutable text and a shell cannot repaint a prompt it has
  already emitted, so after a resize every earlier bar has the wrong fill and the wrong chip
  set. Not an image problem — the flat cell bar is wrong by the same amount; the elbow and cap
  only make it legible. Unicode placeholders fixed the *scrolling* case and cannot touch this
  one. It is a structural reason the terminal frame moved into nvim, where `terminal_frame`
  repaints from its block records on `VimResized`/`WinResized`. → `docs/zsh-prompt.md`

- **Split-aware double swoop** — the prompt read its pane's `neighbors` from `kitty @ ls`
  (cached; refreshed on first prompt + `SIGWINCH`) and drew an elbow on every side that abuts
  another pane, a round cap on the outer side, so adjacent panes' elbows would meet over the
  kitty border as a double swoop across a vsplit. It never fully drew the right-edge
  stem/fillet, and measurement in 2026-09 said why: **adjacent kitty panes do not share a cell
  lattice.** Each pane gets whole cells and the leftover sub-cell pixels go *between* the
  panes, so the two elbows are separated by a seam of continuously varying width and never
  meet (`lcarcat-qbg`; design rule 11 in `docs/lcars-design.md`). Not a bug and not a cost
  problem — the shape cannot be specified in cells. The code stays in `prompt_lcars.zsh`
  behind `_LCARS_SPLIT_SWOOP` (empty), because pane adjacency is still the right input for a
  **per-pane, self-framing** grammar (`lcarcat-05h.5`) — frame each pane inside its own grid
  and cross nothing. With the flag off the bar is always left-elbow + right-cap.

## Pending / ideas

- `RPROMPT`-anchored **cap** on the **input line** (today only the bar rows carry the cap).
- **Pill element** — a segment with a round cap on *both* ends, as a discrete widget (e.g. a
  status badge). Previewed in `demos/timestamps_preview.sh`; not yet built in zsh.
- **Chip** inter-segment gap: done as combed **1-col** black gaps. A true sub-cell (1px)
  gap is still impossible on a character grid (won't fix).
- **2-row Pillow label words** (Impact/condensed font baked to PNG) for block-letter labels.
- **Side command panel** navigating scrollback (capture commands in `preexec` → overlay
  driving `scroll_to_prompt`).
- **nvim** dark editor theme — **colorscheme + statusline + image chrome working.**
  `nvim/colors/lcars.lua` (legacy + treesitter groups, shared `nvim/lua/lcars/palette.lua`),
  a **lualine** statusline + LCARS pill buffer row (`nvim/lua/lcars/statusline.lua`,
  `tabline.lua`, `nvim/lua/lualine/themes/lcars.lua`), and the **image chrome**
  (`nvim/lua/lcars/chrome.lua`, opt-in `:LcarsCorner`). Migrated off lightline. Deployed
  via `deploy.sh`. **Full engineering notes: see `AGENTS.md` → "nvim chrome".**
  **Done (image chrome):** kitty-image elbows/caps drawn by **image.nvim** as **windowless**
  absolute-screen images (the float path's `+1` row offset can't reach the tabline row; the
  windowless path can, and stays fixed on scroll). Outer-frame model: one top-left + one
  bottom-left elbow on the leftmost gutter (the left rail into the global tabline/statusline);
  gutterless windows (netrw, `textoff 0`) get a rounded left **cap** instead of an elbow;
  horizontal split separators are **capped channels** (flat periwinkle cells + a left cap with
  a black gap off the rail + a right cap). The outer-curve negative space is **baked black**
  into the PNG (`--corner-bg`) so curves show over separators/panes we can't paint. Window
  separators are solid periwinkle (`WinSeparator fg=bg=stem`). Assets regenerate at the exact
  physical cell size, cached by `<cellw>x<cellh>-<gutter>`.
  - **TODO — vertical (left/right) split separators.** Apply the same capped-channel
    treatment to vertical separators (caps at top just under the tabline, bottom just above
    the statusline). Only horizontal separators are done so far.
  - **TODO — reuse one in-memory image per shape.** image.nvim already assigns an id per
    `from_file` and won't resend unchanged bytes, but we recreate image objects on every
    refresh; key the placement by id and skip re-render when geometry/asset is unchanged, and
    delete stale ids. (See kitty graphics-protocol docs on displaying one image at multiple
    locations.)
  - **TODO — anchor the prompt swoops the same way.** The zsh prompt still places swoops
    cursor-anchored (`a=T,C=1`). It could reuse the windowless / transmit-once-by-id machinery
    to be redraw/resize-robust. (Raw Unicode placeholders — proven in
    `demos/placeholder_preview.py` — are the alternative for cells we fully control; note they
    do NOT render inside nvim's own tabline/statusline strings.)
  - **TODO — soften the corner radius.** The `corner-tl` outer radius currently fills the bar
    height (fairly tight); try a gentler/larger radius. `demos/corner_preview.py` shows the
    confirmed shape (1-row bar, inner fillet kept).
  - **TODO — dynamic gutter width (partially handled).** `chrome.lua` reads `textoff` live and
    regenerates per width on `OptionSet`/layout events, and the tabline/statusline pad by
    `chrome.width()`. Still to verify: the gutter growing mid-session as line count crosses a
    digit boundary (does it fire `OptionSet numberwidth`? may need a cheaper poll).
  - **TODO — chip backgrounds for the bar segments.** Give each top- and bottom-bar
    segment its own LCARS chip background (like the prompt's color chips) with
    black gaps between. Right now the bottom bar's `branch` and `filename` share one
    periwinkle field and blend together; distinct chip bg colors (and combed 1-col
    gaps) would separate them the way the kitty tab pills and prompt chips do.
- **Impact tab-bar font** (PUA-remapped font + custom `tab_bar.py`) — deferred.
- **Packaging / distribution** — `deploy.sh` currently **hardcodes** Seth's `~/.config`
  destinations and the exact asset list. Before publishing: drive destinations from a small
  config (or `$XDG_CONFIG_HOME` + flags), glob the asset list instead of enumerating it,
  make the kitty-keybindings snippet append idempotent (marker-guarded) instead of a manual
  step, and add an uninstall/revert path.
- Package as an installable toolkit; stabilize the helper API for reuse.

## LCARS glyph kit (reference)

LCARS vocabulary is **solid geometric shapes** — filled triangles for direction/flow,
blocks and bars for status/separators, dots for discrete indicators. Avoid outlined,
hairline, or "icon-font" glyphs (`✘ ✓ ⚠ ⏱ ↩`) — they break the aesthetic. Prefer the
Geometric Shapes and Block Elements Unicode ranges, which render as bold monospace cells.
Current direction: **lean on chip colors** as the primary signal; use glyphs sparingly.

| Purpose | Candidates |
|---------|-----------|
| Directional / flow | `▸ ▹ ▶ ◀ ◂ ▲ ▼` |
| Status dots | `● ○ ◉ ◍` |
| Blocks / bars / separators | `■ ▪ ▮ █ ▌ ▐ ▬ ▭` |
| Chevrons (lighter motion) | `» « › ‹` |
| Diamonds (accent points) | `◆ ◇ ◈` |
| Progress / segmented | `▰▱ ▮▯` |

Per-slot picks when a glyph is warranted:
- **command start / done** — `▸` / `◂` (mirrored filled triangles) instead of `→` / `↩`.
- **error** — no glyph; the **red chip color** is the signal. Chip reads just ` <exit> `.
- **duration** — no glyph; bare bracket label `[+142ms]` instead of `⏱`.
- **git indicators** — ASCII `! ? +` are fine (terse, unfussy). If geometric is wanted:
  modified `▲`, untracked `◇` (hollow = not-yet-tracked), staged `◆` (filled = ready).

## Key decisions

- Flat parts = terminal cells; only curves (elbow, cap) are images. See `AGENTS.md`.
- Two chip styles: **A** (accent words in a black notch, far-right only), **B** (dark text
  on a color chip, bottom row, right-justifiable).
- Stem = 1 col; bar = 2 rows. Dropped the continuous vertical rail (dynamic height + col-0
  occlusion) and the bottom bar (looked bad against the next top bar).
- Everything is opt-in/switchable via `$LCARS`; the default light setup is untouched.

## Install (into ~/.config)

- **Everything at once:** `./deploy.sh` copies the prompt, generator, `lcars.conf`, and the
  PNG assets into `~/.config` (destinations hardcoded for now — see *Packaging* above).
  `./deploy.sh --dry-run` previews. Then do the one-time keybindings append + prompt source
  it prints.
- **Colors/tabs:** `include ~/.config/kitty/lcars.conf` in `kitty.conf` (after your base
  colorscheme); comment it out to revert.
- **Keybindings:** append `kitty/keybindings.snippet.conf`.
- **Prompt:** copy `zsh/prompt_lcars.zsh` *and* `zsh/lcars_prompt_data.zsh` to `~/.config/zsh/`, `source` the former after your default
  prompt, then `lcarsprompt on` (or `export LCARS=1` for new shells). The prompt expects the
  PNGs at `~/.config/kitty/lcars/` — adjust `_LCARS_DIR` if you install elsewhere.
- **Assets:** `uv run --with pillow generate/gen_swoops.py [--color HEX] [--cols N]
  [--stem-rows N] [--outdir DIR]` (defaults to `assets/`).
