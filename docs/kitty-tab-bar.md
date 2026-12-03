# kitty tab bar — what kitty allows, and how to work on it

What we know about kitty's **custom tab bar** (`tab_bar_style custom`,
`kitty/tab_bar.py`) as a platform: what it can and cannot draw, how it reloads,
and how to test it without breaking your own terminal. What *our* strip looks
like and why is in `docs/dashboard.md` — "The tab bar"; its revert path is in
`docs/deployment.md`.

Verified against kitty **0.48.2** source (tag `v0.48.2`) and kitty `master` as of
2026-09-16, plus a live test, except where marked *source only*.

Everything below describes **stock kitty**. A locally patched build,
**kitty-lcars**, removes the two limits this page is mostly about: no images on
the strip, and the double reload. It is experimental, macOS-only so far, and not
what `deploy.sh` targets. See [kitty-lcars: the patched build](#kitty-lcars-the-patched-build).

---

## Images: not possible on the strip

The tab bar **cannot display kitty graphics-protocol images** — not by direct
placement and not by Unicode placeholders. The rounded caps therefore stay as
powerline half-circle glyphs, and block lettering has to come from a font
(lcarcat-6ac), not a PNG.

### Why

kitty creates the tab bar's screen with no window:

```python
# kitty/tab_bar.py, TabBar.apply_options
self.screen = s = Screen(None, 1, 10, 0, self.cell_width, cell_height)   # window_id defaults to 0
```

and refuses to upload a texture for a screen without one:

```c
// kitty/graphics.c, upload_to_gpu
if (!self->context_made_current_for_this_command) {
    if (!self->window_id) return;          // <- the tab bar always stops here
    if (!make_window_context_current(self->window_id)) return;
    ...
```

So a transmission into the tab bar screen is **accepted** (the reply is
`i=N;OK`), placeholder cells are written correctly, and the placement is
computed — but the texture never reaches the GPU and nothing is drawn. A live
test showed exactly that: the strip row was solid black while the prompt
below it rendered normally.

### Everything short of that step works

Worth knowing in case kitty ever changes:

- **Escape codes can be fed into the tab bar screen** from `tab_bar.py`, using
  the same methods kitty's own test suite uses (`parse_bytes` in
  `kitty_tests/__init__.py`):

  ```python
  def feed(screen, data: bytes) -> None:
      view = memoryview(data)
      while view:
          destination = screen.test_create_write_buffer()
          count = screen.test_commit_write_buffer(view, destination)
          view = view[count:]
          screen.test_parse_written_data()
  ```

  Never call `test_create_write_buffer` twice without committing and parsing in
  between — kitty aborts the whole process with *"called with an already
  existing write buffer"*.

- **Placeholder cells draw correctly**: `screen.cursor.fg = as_rgb(image_id)`
  then `screen.draw('\U0010EEEE' + row_diacritic + column_diacritic)` produces
  the expected cells.
- **The renderer handles the tab bar's images**: `draw_cells` and
  `cell_prepare_to_render` run the same image-layer code for the tab bar as for
  a window.

### Upstream status

Searched 2026-09-16: no kitty issue or GitHub Discussion asks for images in the
tab bar. "Share your tab bar style" (discussion #4447) is all glyphs and color.
The `window_id` guard predates commit `354d7c2` (2021-01-31), which only
restructured an existing `if (self->window_id && …)`. It exists because a
screen with no window has no GPU context to activate. Nobody asked for tab bar
images and nobody decided against them. The gap is a side effect, which makes
it a reasonable thing to propose upstream.

### The ways around it

1. **An upstream kitty change** letting the tab bar upload through its OS
   window's context. The only clean fix. Written and working locally as part of
   `kitty/kitty-lcars.patch`, not yet proposed upstream (lcarcat-bub.5) — see
   [kitty-lcars](#kitty-lcars-the-patched-build).
2. **Monkeypatching** the tab bar screen to borrow a real window's id. Not
   recommended: it depends on kitty internals, breaks when that window closes,
   and a mistake blanks the strip in every kitty window.
3. **Glyphs** — powerline caps now, a remapped block-letter font later (lcarcat-6ac).

---

## Reloading `tab_bar.py`: press `ctrl+a>f` twice

kitty ≥ 0.45 (commit `83f0d6b`, discussion #9221) clears the cached `tab_bar.py`
module on `load_config_file`. But `Boss.load_config_file` calls
`apply_new_options()` — which reads the **still-cached** `draw_tab` back into
`TabBar.draw_func` — *before* it calls `tab_bar.clear_caches()`:

```python
self.apply_new_options(opts)      # TabBar.apply_options -> load_custom_draw_tab()  (cached: old code)
...
from .tab_bar import clear_caches
clear_caches()                    # too late for this reload
```

So the first reload keeps the old `draw_tab`, and a **second** reload picks
up the edit. That explains the earlier observation that `ctrl+a>f` "does not
reliably" reload the tab bar. **Confirmed live on 0.48.2** (2026-09-17): in a
test kitty whose `draw_tab` logged a version marker, the marker was edited and
`kitty @ load-config` run twice. The log read VERSION-1 after the first reload
and VERSION-2 only after the second. The fix is to call
`tab_bar.clear_caches()` before `apply_new_options()`.

Upstream status (searched 2026-09-17): the only related thread is discussion
#9221. Its sole reply is the maintainer's link to `83f0d6b`, and nobody followed
up. No issue reports the double reload. The order was already wrong in
`83f0d6b` itself and is unchanged on `master`. `TabBar.draw_func` is assigned
only in `apply_options`, so nothing re-reads the module later.

The one-hunk fix is the `kitty/boss.py` part of `kitty/kitty-lcars.patch`; it is
not yet sent upstream (lcarcat-bub.4).

Reloading your own kitty is only for code that already works. Try untested code
in the sandbox (below): a `tab_bar.py` that raises takes the strip down in every
window that loaded it.

---

## kitty-lcars: the patched build

**State as of 2026-12-02: experimental, parked, macOS-only.** Written on the Mac
in September 2026. Nothing in this section is deployed or used by the stock
setup.

**Source of truth: the fork.** All the kitty changes are one commit,
[`8b2b726`](https://github.com/sethwoodworth/kitty/commit/8b2b726281c001e60e1e49ab5c0a6c584b90d201)
"patch kitty for images in tab bar", on `master` of
<https://github.com/sethwoodworth/kitty>. Its parent is upstream kitty `master`
at `62c73ac` (2026-10-01) — 120 commits after v0.49.0, before v0.50.0.
`kitty/kitty-lcars.patch` is that commit's diff, kept here so the repo stands
alone; if the two ever differ, the fork wins.

kitty-lcars is kitty built from a checkout of that fork (`~/code/kitty`)
with lcarcat's changes applied, installed as a separately named app beside the
stock kitty so the two never share a config. It exists to prototype what
lcarcat-bub.4 and lcarcat-bub.5 propose upstream, and to try a two-row,
image-drawn tab bar on top of them.

### The files

| File | What it is |
|------|-----------|
| `kitty/kitty-lcars.patch` | The kitty source changes: the diff of fork commit `8b2b726` against `62c73ac` (see below) |
| `kitty/install_kitty_lcars.sh` | Builds `~/code/kitty` (`./dev.sh build`) and installs `~/Applications/kitty-lcars.app` with its own config directory |
| `generate/gen_app_icon.py` | Draws the app icon (the kitty logo in an LCARS frame); the install script turns it into an `.icns` |
| `kitty/tab_bar_images.py` | **Experimental** two-row tab bar drawn with images. A `tab_bar.py` for kitty-lcars only |
| `dashboard/tools/tab_bar_assets.py` | Bakes that tab bar's PNGs (block-letter labels and caps) with the dashboard's `AssetLibrary`, run through uv because kitty's own Python has no Pillow |
| `test/tab_bar_images_sandbox.sh` | Starts kitty-lcars with `tab_bar_images.py` against an isolated config directory and socket, like `test/tab_bar_sandbox.sh` |

### What `kitty-lcars.patch` contains

Thirteen files in the kitty tree, three independent changes:

1. **Reload ordering** (`kitty/boss.py`) — calls `tab_bar.clear_caches()`
   before `apply_new_options()`, so one config reload picks up an edited
   `tab_bar.py`. The fix described under "Reloading `tab_bar.py`" above;
   lcarcat-bub.4.
2. **Images on window-less screens** (`graphics.c`, `graphics.h`, `screen.c`,
   `fast_data_types.pyi`, `tab_bar.py`, `window_title_bar.py`) — the change
   proposed in lcarcat-bub.5:
   - `GraphicsManager` gains an `os_window_id`, and `upload_to_gpu` falls back
     to making that OS window's context current when there is no `window_id`.
   - `Screen.set_os_window_id()` sets it; kitty's `TabBar` and
     `WindowTitleBar` call it on the screens they create.
   - `Screen.process_bytes()` is a supported way to feed escape codes into such
     a screen, replacing the test-only write-buffer dance described under
     "Everything short of that step works".
3. **A multi-row tab bar** (`options/definition.py`, `options/parse.py`,
   `options/to-c-generated.h`, `options/types.py`, `state.c`, `state.h`, and
   more of `tab_bar.py`) — a new `tab_bar_rows` option, default `1`, for top-
   or bottom-edge tab bars:
   - `os_window_regions` sizes the tab bar region at `tab_bar_rows` cell
     heights instead of one.
   - `TabBar.layout` resizes the strip's screen to that many lines (clamped to
     what fits), and the whole screen is erased before each redraw rather
     than one line.
   - The built-in styles still draw on row 0; a `custom` `draw_tab` may move
     `screen.cursor.y` to draw on the extra rows, and the cursor is put back on
     row 0 before every call.
   Stock kitty rejects `tab_bar_rows`, which is why `tab_bar_images.py` is
   kitty-lcars only. Change 3 has no bead about proposing it upstream.

Until 2026-12-02 the repo's patch held only changes 1 and 2; `tab_bar_rows`
existed only in the Mac's `~/code/kitty` (lcarcat-bub.6) until it was committed
to the fork.

### How the installed app is wired (macOS)

- The bundle is a launcher: it runs the Python and compiled modules **in the
  kitty source tree**, so that tree has to stay where it is.
- It is renamed `kitty-lcars` (bundle id `net.kovidgoyal.kitty-lcars`),
  re-iconed and ad-hoc re-signed, then registered with Launch Services.
- Its config directory is `~/.local/share/kitty-lcars/config`, passed through
  `LSEnvironment.KITTY_CONFIG_DIRECTORY`. Its `kitty.conf` (written once,
  then yours) `include`s the shared `~/.config/kitty/kitty.conf` and adds
  `tab_bar_style custom` + `tab_bar_rows 2`. Its `tab_bar.py` is a **symlink**
  to the repo's `kitty/tab_bar_images.py`, so edits take effect without a
  deploy.
- Only a Finder/Dock launch goes through Launch Services. Running the binary
  from a shell skips `LSEnvironment` and gets the stock config.

### `tab_bar_images.py` in brief

Every element is two rows tall: an orange rail stub, then one pill per tab —
round caps plus a block-letter `NN-NAME` label, baked to PNG and placed with
Unicode placeholders — and, right-aligned on the last tab, stardate and clock
pills. Labels come back from `tab_bar_assets.py` as an abbreviation ladder
(`dashboard/labels.py`); the widest rung that fits the budget is drawn, and
status pills are dropped before a tab title is shortened. Images are cached in
`~/.cache/lcarcat/tab-bar` (`LCARCAT_TAB_BAR_ASSET_DIR`).

If anything fails — uv, a font, an unpatched kitty — it falls back to one-row
text titles for the rest of the session rather than blanking the strip, and
appends the traceback to `tab_bar_images.log` beside the loaded `tab_bar.py`.

### On Linux

None of it runs as written: the install script uses `plutil`, `sips`,
`iconutil`, `codesign` and `lsregister`, and the sandbox looks for the binary
at `~/Applications/kitty-lcars.app` (override with `KITTY_LCARS`). A Linux
kitty-lcars needs a clone of the fork at `8b2b726`, `./dev.sh build`, and a
launcher that sets `KITTY_CONFIG_DIRECTORY`. `tab_bar_images.py` and `tab_bar_assets.py` are
platform-neutral Python, but the labels need a block-letter font, and
`generate/gen_block_text.py`'s `FONT_CANDIDATES` lists only macOS and Homebrew
paths. On a Linux machine without one, `tab_bar_assets.py` fails with *"no
block-letter font found"* (seen 2026-12-02) — and so does every other
block-letter label the dashboard bakes.

---

## `draw_tab` must respect kitty's budget

kitty draws the strip in two passes. The **measuring pass**
(`extra_data.for_layout`) calls `draw_tab` for each tab from column 0 with an
unlimited budget. kitty then shares the strip out as `max_title_length` per tab
and gives any spare width to the active tab. During the **drawing pass** it
stops, and paints a red `…`, as soon as the next tab's budget no longer fits.

Two consequences, both learned from a bug where the right-most tab vanished
whenever it was active:

- **Stay within `max_title_length`.** A tab that ignores its budget pushes the
  right-most tabs off the strip.
- **Draw nothing extra in the measuring pass.** Our last tab also draws the
  right-aligned status readout. Counted during measurement, that made the last
  tab measure as the whole strip; once it was active, kitty handed it that
  width, and the check before drawing it concluded it could not fit.

Also, the rail stub is chrome, so it is not charged to the first tab's budget.
`test/unit/tab_bar_test.py` covers all three.

## Testing without touching your own kitty

| Need | Run |
|------|-----|
| Does every tab still draw, whichever is active? | `kitty +runpy "import runpy; runpy.run_path('test/unit/tab_bar_test.py', run_name='__main__')"` |
| Try `tab_bar.py` by hand | `bash test/tab_bar_sandbox.sh [TAB_COUNT]` — re-run after each edit; `stop` to close |
| Reference screenshots at 1/2/3 tabs | `bash test/captures/tab_bar.sh` |
| Try the experimental image tab bar (kitty-lcars only) | `bash test/tab_bar_images_sandbox.sh [TAB_COUNT]`; `stop` to close |
| Call tab bar code directly, with no window | `kitty +runpy "import runpy; runpy.run_path('probe.py', run_name='__main__')"` (not `exec(open(...).read())`: functions defined that way cannot see the probe's imports) |

The two stock-kitty scripts build an isolated config directory
(`test/tab_bar_config.sh`) and never touch the deployed copy; the image sandbox
builds its own the same way. See `docs/testing.md`.

**Probing with `kitty +runpy`.** This runs code inside kitty's own Python, so
`kitty.fast_data_types.Screen` and `kitty.tab_bar` are importable. To see
graphics-protocol replies, which the real tab bar discards, pass a fake child as
the eighth argument:

```python
from kitty.fast_data_types import Screen

class Child:
    def write(self, data):
        print('REPLY', bytes(data))

screen = Screen(None, 1, 20, 0, 19, 38, 0, Child())
```

`str(screen.line(0))` and `screen.line(0).as_ansi()` show what was drawn.

**A blank strip does not mean `draw_tab` raised.** `kitty/lcars.conf` sets
the active and inactive tab foreground *and* background to black, because our
`tab_bar.py` paints every cell itself. Anything that falls back to kitty's stock
`draw_tab_with_*` functions draws black on black. To tell the difference, log
from `draw_tab` to a file; kitty's own error goes to stderr as *"Failed to load
custom tab_bar.py module"*.
