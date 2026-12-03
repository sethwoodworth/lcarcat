# Deployment

Edits must land in the repo **and** in `~/.config` — the live kitty/zsh/nvim config loads from there.

## Machines

Since 2026-12-02 lcarcat is **developed on one machine, a Debian laptop**,
which is also a **deployment target**: it runs the deployed config day to day,
and `./deploy.sh` after every edit applies there as everywhere. The Mac, where
lcarcat was first written, is a **deployment target only**: `git pull &&
./deploy.sh`, no development and no `bd` (`docs/beads-sync.md` — "The Mac").

| Machine | Develops | Deploys | Runs `bd` |
|---------|----------|---------|-----------|
| Debian laptop | yes | yes | yes |
| Mac | no | yes | no |

Both are places lcarcat runs, so it has to keep working on both:

- `deploy.sh` and the zsh files run under macOS's BSD userland as well as GNU —
  no GNU-only flags.
- macOS code paths stay. Where something only knows macOS (the dashboard's
  `vm_stat`/`pmset` fallbacks, macOS-only font paths), the fix is to **add** the
  Linux path beside it, not replace it (lcarcat-6yz.7, lcarcat-6yz.8).
- Changes are verified on the laptop. A change whose Mac behaviour could
  differ (a BSD/GNU tool difference, a macOS path) needs a deploy on the Mac
  before it counts as working there.

## deploy.sh

Run from the repo root:

```bash
./deploy.sh           # copy and verify all files
./deploy.sh --dry-run # preview without touching anything
```

Destinations are hardcoded for `$XDG_CONFIG_HOME` (defaults `~/.config`). See `ROADMAP.md` → "Packaging" for the plan to make them configurable.

## Two kinds of mapping

Most entries are one line per file. The **dashboard is copied as a tree**
instead, by `deploy_tree`: listing every module would mean editing `deploy.sh`
for each new widget, and a widget missed there fails at runtime rather than at
deploy time. Only `.py` and `.sh` are copied — no caches, no bytecode.

`kitty/tab_bar.py`'s destination is load-bearing. kitty resolves `tab_bar.py`
relative to its **config directory**, and `lcars.conf` sets
`tab_bar_style custom`; if the file is missing or raises, kitty drops the tab bar
in every window at once. Recovery is one line — set `tab_bar_style powerline` in
`~/.config/kitty/lcars.conf` and reload with `ctrl+a>f`; the original title
templates are still there, commented, directly below it.

A running kitty also **caches the tab_bar module**, so a single `ctrl+a>f` does
not pick up a changed `tab_bar.py`; a second `ctrl+a>f` does (a kitty bug,
confirmed on 0.48.2). Why: `docs/kitty-tab-bar.md`.

## Generated PNGs after a shape change

`./deploy.sh` copies the checked-in 19×38 assets. It does **not** touch the PNGs
the prompt and nvim generate at other cell sizes, and their filenames do not
encode the shape — so a geometry change in `gen_swoops.py` would keep rendering
the old corner at every other font size. Use `./deploy.sh --prune-assets` to
delete those and the nvim/dashboard caches, so each regenerates on next use.
Details: `docs/asset-pipeline.md`.

## File mappings

| Repo path | Deployed to |
|-----------|-------------|
| `zsh/lcars_prompt_data.zsh` | `~/.config/zsh/lcars_prompt_data.zsh` |
| `zsh/prompt_lcars.zsh` | `~/.config/zsh/prompt_lcars.zsh` |
| `generate/gen_swoops.py` | `~/.config/kitty/lcars/gen_swoops.py` |
| `kitty/lcars.conf` | `~/.config/kitty/lcars.conf` |
| `kitty/lcarcat.keybindings.conf` | `~/.config/kitty/lcarcat.keybindings.conf` |
| `kitty/tab_bar.py` | `~/.config/kitty/tab_bar.py` |
| `dashboard/**` *(tree)* | `~/.config/lcarcat/dashboard/**` |
| `assets/elbow-top-left-9999ff-5x3cells-19x38pixels.png` | `~/.config/kitty/lcars/` |
| `assets/elbow-bottom-left-9999ff-5x3cells-19x38pixels.png` | `~/.config/kitty/lcars/` |
| `assets/elbow-top-right-9999ff-5x3cells-19x38pixels.png` | `~/.config/kitty/lcars/` |
| `assets/elbow-bottom-right-9999ff-5x3cells-19x38pixels.png` | `~/.config/kitty/lcars/` |
| `assets/cap-round-right-9999ff-2x2cells-19x38pixels.png` | `~/.config/kitty/lcars/` |
| `assets/cap-round-left-9999ff-2x2cells-19x38pixels.png` | `~/.config/kitty/lcars/` |
| `assets/swoop-top-left-9999ff-48x3cells-19x38pixels.png` | `~/.config/kitty/lcars/` |
| `assets/swoop-bottom-left-9999ff-48x3cells-19x38pixels.png` | `~/.config/kitty/lcars/` |
| `nvim/colors/lcars.lua` | `~/.config/nvim/colors/lcars.lua` |
| `nvim/lua/lcars/palette.lua` | `~/.config/nvim/lua/lcars/palette.lua` |
| `nvim/lua/lcars/statusline.lua` | `~/.config/nvim/lua/lcars/statusline.lua` |
| `nvim/lua/lcars/tabline.lua` | `~/.config/nvim/lua/lcars/tabline.lua` |
| `nvim/lua/lcars/chrome.lua` | `~/.config/nvim/lua/lcars/chrome.lua` |
| `nvim/lua/lcars/command_buffer.lua` | `~/.config/nvim/lua/lcars/command_buffer.lua` |
| `nvim/lua/lualine/themes/lcars.lua` | `~/.config/nvim/lua/lualine/themes/lcars.lua` |

## Not deployed by deploy.sh

- **nvim corner/cap PNGs** — `chrome.lua` generates them at runtime into `stdpath('cache')/lcars/` using the deployed `gen_swoops.py`. Nothing to copy.
- **nvim init.lua / plugins.lua** — live in the user's own `~/.config/nvim` repo, not lcarcat.
- **Docs, demos, AGENTS.md, README.md, ROADMAP.md** — repo-only, no deployed counterpart.
- **kitty-lcars** (`kitty/kitty-lcars.patch`, `kitty/install_kitty_lcars.sh`,
  `kitty/tab_bar_images.py`) — the experimental patched kitty installs itself
  with its own config directory, and its `tab_bar.py` is a symlink into this
  repo. `tab_bar_images.py` must never be deployed over `kitty/tab_bar.py`: stock
  kitty cannot draw it. (`dashboard/tools/tab_bar_assets.py` is copied with the
  dashboard tree, harmlessly; kitty-lcars runs the repo copy.) See
  `docs/kitty-tab-bar.md` — "kitty-lcars: the patched build".

## One-time manual steps

`deploy.sh` prints these at the end:

1. **kitty.conf** — ensure it includes `lcarcat.keybindings.conf` (already done if you ran initial setup).
2. **Reload prompt** — `source ~/.config/zsh/prompt_lcars.zsh` (it sources
   `lcars_prompt_data.zsh` from alongside itself, so both halves reload together).

**Deploy both zsh halves together.** They are separate files but one unit: the
renderer reads state the data layer gathers, and the data layer speaks a
versioned protocol to nvim. A mismatched pair is now *detected* rather than
silent — nvim warns once when the OSC 7447 version on the wire is not the one it
speaks (see [`osc-7447.md`](osc-7447.md), "Compatibility") — but detected is not
the same as working. Copy both.

## Asset naming and the 19x38 default

The deployed asset set is named for `cellw=19, cellh=38` — kitty's actual cell pixel dimensions at font_size 18 Fantasque Sans Mono. If you change font or size, the zsh prompt will probe and regenerate automatically (see `docs/asset-pipeline.md`). The static list in `deploy.sh` only covers the default set; mismatched-size sets live in `~/.config/kitty/lcars/` alongside them.
