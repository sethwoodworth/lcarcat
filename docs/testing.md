# Testing

lcarcat has two complementary test layers:

- **Headless unit tests** (`test/unit/`) — pure-Lua logic tests, no nvim display, no kitty required. Fast, deterministic, CI-runnable. Currently cover `pty_session._parse_chunk` and `block_chips` + `frame_renderer`'s chip fitting.
- **Visual / screenshot tests** — kitty-harness-driven capture scripts and integration tests. Required for anything involving nvim rendering, image placement, or terminal interaction.

This document is the entry point: what exists, and how to run it. The detail
lives in two siblings:

| You need to… | Read |
|--------------|------|
| write or debug a scenario script; drive the detached kitty; timing and scripted-input gotchas | [`docs/test-harness.md`](test-harness.md) |
| answer a question about rendered output — cell colors, cell coordinates, line widths | [`docs/test-tools.md`](test-tools.md) |
| drive nvim itself via the kitty socket (tab nav, messages, image timing) | [`docs/nvim-harness.md`](nvim-harness.md) |

---

## Running the suite

```bash
test/run_all.sh                     # everything: unit, integration, captures
test/run_all.sh --kind unit         # one group (repeatable)
test/run_all.sh --only terminal_win # tests whose name contains this
test/run_all.sh --fail-fast         # stop at the first failure
test/run_all.sh --keep-alive        # --fail-fast, and leave that kitty up to inspect
test/run_all.sh --list              # names and requirements, runs nothing
```

It prints one line per test as that test finishes, and the last 15 lines of a
failing test's log under it. Full logs are in `test/screenshots/run_all/`.
Tests run one at a time because they share one kitty socket. The exit status is
non-zero only for failures.

| Result | Meaning |
|--------|---------|
| `PASS` | the test's assertions held |
| `FAIL` | non-zero exit, or it hit `--timeout` (default 300 s) |
| `RAN` | a capture finished. Captures assert nothing, so this says it ran, not that it looks right; see below |
| `SKIP` | a requirement is missing on this machine. The reason is printed |

A script declares what it needs, on top of what its group needs anyway (kitty,
nvim, and on Linux sway and grim), in a comment near the top:

```bash
# requires: uv pyright-langserver nvim-plugin:baleia.nvim
```

A plain word is a command on `PATH`; `nvim-plugin:NAME` is a lazy.nvim plugin.
Add the line when a new test depends on something not everyone has, so a missing
tool shows as `SKIP` instead of an unreadable failure. A script that prints
`SKIP: reason` and exits 0 is also reported as `SKIP`.

Integration tests and captures run the **deployed** nvim modules in
`~/.config`, not the repo's. The runner warns when they differ; run
`./deploy.sh`. Unit tests run the repo copy.

---

## Quick reference: which tool for which question

| Question | Tool |
|----------|------|
| Did nvim actually *set* periwinkle on those cells? | `get_cell_grid.py --expect-bg periwinkle` ← **prefer this for assertions** |
| Did the gutter render as periwinkle on screen? | `analyze_gutter_cells.py --expect-bg periwinkle` |
| Is the elbow image flush with the stem bg cell? | `analyze_left_edge.py` |
| Where is a color in the PNG, exactly? | `analyze_left_edge.py` (raw row scan) |
| Which cell column/row does a rendered element occupy? | `overlay_grid.py` — annotate screenshot with cell boundary grid (**single kitty pane only**) |
| Same, but the capture has **kitty splits** in it | `get_cell_grid.py --window N` — the pixel tools assume one lattice and kitty panes do not share one |
| Something renders wrong but cells look right | rendering bug — check CSI 16t / font size |
| Cells have the wrong color but nvim config looks right | logic bug — check highlight groups in `nvim/colors/lcars.lua` |

Full usage for each of these tools — flags, coordinate systems, caveats — is in
[`docs/test-tools.md`](test-tools.md).

**Subagent readings are evidence about *rendering*, not about *structure*.** The
`visual-inspector` agent answers "does this look right" — alignment, clipping,
colour, banding, whether a shape reads as the family it should. It is not a
reliable source for what is in the frame or how wide something is: in one
session it reported a reference elbow as "a rounded bar end with no inner
corner" (the array shows a 59px stem and a 10px bar meeting through a fillet)
and described the zsh prompt's chips as the contents of the kitty tab bar. Both
took one command to settle from the pixels. Cross-check any structural claim —
and see `docs/elbow-measurement.md` for the same rule stated for reference props.

One trap has now cost two round trips, so it is worth naming: **a round cap is
solid colour through the middle of its bar.** Sample a header bar at its centre
row and the cap is indistinguishable from the bar fill beside it, so "is there a
pre-cap buffer?" and "where does the cap start?" both come back wrong — twice
reported as a title sitting flush against a cap that in fact had three bar
columns before it. Measure cap geometry at the bar's TOP or BOTTOM row, where
the curve leaves partially-filled cells.

And before trusting any capture at all, read `docs/test-harness.md`,
"Taking a capture that is worth looking at" — an unpainted frame, a failed
a failed capture, and a cold asset cache all produce screenshots that look
like rendering bugs.

**Prefer the semantic check (`get_cell_grid.py`) for programmatic assertions.** It reads kitty's terminal model directly and does not depend on screenshot timing. The pixel check (`analyze_gutter_cells.py`) is useful for visual confirmation and diagnosing rendering bugs downstream of the terminal model, but screenshot timing makes it unreliable as a pass/fail gate — a screenshot taken a few milliseconds before nvim finishes painting will silently show the wrong color.

A pixel check passing with a semantic check failing means the right color reached the screen despite wrong SGR state (possible with compositor caching, but unlikely). Pixel failing with semantic passing is a rendering or anti-aliasing bug, not a logic bug.

---

## Headless unit tests

> **Run these with `nvim --clean`, never `nvim -u NONE`.** `-u NONE` skips config
> *files* but leaves `~/.config/nvim` on `'runtimepath'`, and nvim's package loader
> searches rtp `lua/` dirs **before** `package.path`. Since `deploy.sh` copies
> `lcars/*.lua` there, `require("lcars.X")` resolves to the *deployed* copy and the
> suite silently tests whatever was last deployed instead of the working tree. This
> bit us: newly added code appeared to do nothing at all. `package.searchpath` still
> reports the repo path, because the rtp loader is a different searcher — so that is
> not a reliable check either.

### test/unit/run_parser_tests.sh

Tests `lcars.pty_session._parse_chunk` — the pure OSC 133 parser and carry-buffer logic.

```bash
bash test/unit/run_parser_tests.sh
```

Runs under `nvim --headless -u NONE`. No kitty, no display, no plugin dependencies. Exit 0 = all pass.

**Test convention** (pattern for future headless tests):
- Minimal pure-Lua runner in `test/unit/<module>_test.lua` — no busted or plenary.

### test/unit/run_chips_tests.sh

```bash
bash test/unit/run_chips_tests.sh
```

Covers `lcars.block_chips` (OSC 7447 chip kind → highlight group, duration
formatting and its `CMD_DURATION_THRESHOLD` knob, footer outcome chips) and
`frame_renderer`'s chip geometry (`chips_width`, `chips_avail`, `fit_chips`
drop-priority).

Note the standing gap: `chips_width()` asserts against hand-computed numbers, not
against `chip_run()`'s actual placement. The two are documented as mirrors and
nothing enforces it — see `lcarcat-qm0.10`.

### test/unit/run_prompt_data_tests.sh

```bash
bash test/unit/run_prompt_data_tests.sh
```

Covers `zsh/lcars_prompt_data.zsh`: the OSC 7447 envelope (version before the
message type), percent-escaping of `%` and `;` in labels, chip assembly order and
the kinds each state produces, hook installation order, and the emitted byte
sequence across a full prompt cycle.

The only suite that needs **no nvim** — it runs plain zsh and asserts on emitted
bytes. That is the property the data/render split was made to get: before it,
the chip payload was produced in an environment where nothing could show you it
had broken.

Two conventions worth copying if you add zsh tests:

- Run under `setopt no_unset warn_create_global`. It caught three real bugs while
  this suite was being written, including one that would have shipped.
- Assertions print to **fd 3**, not stdout. Once the hooks are installed, zsh
  fires `preexec_functions` before every command in the script too, so each
  subsequent line emits an OSC `133;C` onto stdout. Reporting on fd 3 leaves
  stdout free to redirect around those sections.
- Capture hook output through a **file**, not `$(...)`. The hook functions mutate
  shell state as well as emitting bytes, and command substitution runs them in a
  subshell that throws the mutations away.

### test/unit/tab_bar_test.py

```bash
kitty +runpy "import runpy; runpy.run_path('test/unit/tab_bar_test.py', run_name='__main__')"
```

The custom kitty tab bar, driven through **kitty's real `TabBar.update`**
(measure pass, then draw pass) on an off-screen `Screen`. No window opens. It
must run inside kitty's Python because `kitty/tab_bar.py` imports kitty
internals. Asserts that every tab is drawn with the active one orange, for each
tab being active and at several strip widths, and that the status readout gives
way to tabs. Set `LCARCAT_TAB_BAR_UNDER_TEST=<path>` to run it against another
copy, e.g. `git show HEAD~1:kitty/tab_bar.py`, to prove a case fails without its
fix.

The test builds a `TabBar` with `object.__new__` and sets only the attributes
`update` reads, so a kitty upgrade that reads a new one fails every case with
`AttributeError: 'TabBar' object has no attribute ...`. Add the attribute in
`render()`. Kitty 0.51 added `draw_func_is_custom`, `tab_drop_insert_before`,
`window_drop_insert_before` and `apply_selection`. This is not a sign that the
patched kitty is needed.

### test/unit/run_osc_roundtrip_tests.sh

```bash
bash test/unit/run_osc_roundtrip_tests.sh
```

Cross-language: bytes from the **real zsh emitter**, through the **real Lua
parser**. Neither side's idea of the wire format is hand-written.

This exists because the other two suites each prove one side agrees with
*itself*. Both can pass while the halves disagree — which is exactly the failure
the split was made to prevent, since the emitter runs where nobody can see the
payload and the parser runs where nobody can see the shell. It also asserts the
emitter's protocol version matches the parser's, so the two halves of the repo
cannot silently drift apart.
- Call `vim.cmd("cq 1")` on any failure so nvim exits nonzero.
- Expose the function under test as `M._function_name` in the module (Lua convention for semi-private testable functions).

---

### test/unit/dashboard_test.py

```bash
uv run --quiet --with astropy --with pillow --with blessed python test/unit/dashboard_test.py
```

Three label tests skip when no block-letter font is installed (Antonio; see
`lcarcat-6yz.7`).

Covers the dashboard's pure logic: rectangle splits (every split must fill its
rect exactly, at every width), column-accurate text measurement and truncation,
the ANSI serialiser, the Jira parser across all four input shapes it accepts, and
the ephemeris against facts independent of the implementation — equinox dates,
the earth-sun distance range, perihelion falling in early January, Kepler's
equation actually being satisfied, and a new moon being close to the sun.

Plus a smoke test that composes every layout at five terminal sizes, which is the
cheap way to catch a layout that divides by zero on a narrow window.

---

## Test hierarchy

Scripts are split into two directories based on whether they have machine-verifiable exit codes.

### test/integration/ — pass/fail, CI-runnable

Each script exits 0 on pass, 1 on failure. Safe to run in CI or as a pre-commit gate.

| Script | What it asserts |
|--------|-----------------|
| `nvim_eob_gutter.sh` | Column 0 is periwinkle for all rows (short file, no scroll) |
| `nvim_eob_gutter_scrolled.sh` | Column 0 stays periwinkle after `G`+`zt` scroll to EOF |
| `cmd_buffer_target_pane.sh` | Submitted text reaches RIGHT pane; LEFT pane is clean (regression: lcarcat-08g.1) |
| `terminal_win.sh` | `:LcarsTerm` round-trips real commands through the PTY; session reuse and teardown (lcarcat-2z9) |
| `terminal_win_pty_width.sh` | PTY `COLUMNS` equals the frame's content width; wide output stays inside the bar (regression: lcarcat-wve) |
| `prompt_input_line.sh` | The prompt's input line: cursor clear of the elbow's fillet, stem unbroken, at two output scales (lcarcat-5qq) |
| `prompt_elbow_alignment.sh` | Elbow/stem flush with the left edge at the baseline prompt, a multi-line (PS2) entry, and after a command (`check_prompt_left_edge.py`) |
| `prompt_left_edge_pixel.sh` | No sub-cell inset at the left edge once the STARDATE line is up. For a row-by-row dump use `analyze_left_edge.py` |
| `prompt_resize_regen.sh` | The same left-edge checks at baseline, after a font zoom (cell size must really change, and is re-measured), and restored |
| `alternate_screen.sh` | A full-screen program gets an emulator float and its keystrokes; quitting it returns to the frame leaving an empty block; `:LcarsTermExitAlternateScreen` recovers from one that never restores the screen (lcarcat-biv) |

Run all integration tests:
```bash
for f in test/integration/*.sh; do echo "--- $f ---"; bash "$f" && echo PASS || echo FAIL; done
```

**Prefer a synthetic program to a real one when asserting on behaviour rather
than on integration.** `test/fixtures/alternate_screen_program.sh` is the
pattern: it enters the alternate screen, draws, leaves, and exits with a status
passed as `$1`. Driving a real pager instead means a terminfo lookup, an
inherited `$LESS` that can disable the very path under test, a keystroke to make
it quit, and an exit code you hope for rather than choose. Keep one real program
in the test for the genuine end-to-end round-trip, and assert the rest against
the fixture.

### test/captures/ — reference screenshots, human-evaluated

These produce PNGs in `test/screenshots/<name>/` but have no programmatic assertion. Run them when you want a reference capture or are evaluating a visual change.

| Script | What it captures |
|--------|-----------------|
| `dashboard.sh` | The LCARS dashboard, one shot per layout. Uses `--hold`: a dashboard that *exits* cannot be shot honestly — the alternate screen tears the frame down on the way out, and on the normal screen the shell prompt that follows scrolls the outer header bar into scrollback before the capture runs |
| `tab_bar.sh` | The custom LCARS tab bar at one, two and three tabs. Builds an **isolated** kitty config directory from the repo — a `tab_bar.py` that raises takes the strip down in every window, so it must not be tested by deploying it first. To try it by hand with no screenshots, use `test/tab_bar_sandbox.sh` (below) |
| `frame_buffer.sh` | frame_buffer lifecycle: done/live/failed blocks via open_block→append_line→close_block |
| `cmd_buffer_theme.sh` | Orange gutter in command buffer; periwinkle above |
| `rich_demo.sh` | Full 3-pane README hero layout |
| `terminal_frame.sh` | LCARS swoop prompt inside a full-window nvim `:terminal` |
| `trivial_image_alignment.sh` | 1-cell image vs plain bg cell (uses `test/fixtures/trivial_align_test.py`) |
| `vsplit_nvim_command_buffer.sh` | Side-by-side nvim + command buffer layout |

**Trying the tab bar by hand.** `test/tab_bar_sandbox.sh [TAB_COUNT]` opens the same isolated tab bar config in a separate, normal kitty window — no screenshots, no Screen Recording permission, and your own kitty is never touched. A running kitty caches `tab_bar.py`, so re-run the script after each edit: it kills the previous sandbox by pid (waiting until it is gone) and opens a fresh one from the working tree. Each launch listens on its own socket under `/tmp/lcarcat-tab-bar-sandbox/`, because with one fixed socket an instance that survived its close keeps the path and the next kitty cannot listen on it. `test/tab_bar_sandbox.sh stop` closes it.

---

## Verification after asset changes

When changing cell dimensions, font, or `gen_swoops.py` output:

1. Run `prompt_left_edge_pixel.sh` and `prompt_resize_regen.sh` → they assert zero sub-cell inset, at the baseline and across a mid-session font zoom.
2. Run `nvim_eob_gutter.sh` → confirm the gutter assertion still passes at the new cell dims.
3. Inspect screenshots manually against the checklist in `docs/lcars-design.md`.

Pass `--cellw` and `--cellh` explicitly to `analyze_gutter_cells.py` if you've changed the test font size:

```bash
uv run --quiet --script test/analyze_gutter_cells.py test/screenshots/nvim_eob_gutter/01-eob-gutter.png \
  --expect-bg periwinkle --verbose
```

The cell size comes from the capture's `01-eob-gutter.json`, written by `snapshot`. For a PNG that did not come from the harness, pass `--cellw`/`--cellh` explicitly.
