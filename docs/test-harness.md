# Test Harness Mechanics

<!-- Read this doc when: you are writing or debugging a scenario script — driving the detached kitty,
     capturing screenshots, or hitting a timing/scripted-input gotcha. -->

How the kitty screenshot harness works and how to write a scenario against it.
For which tests exist and how to run them see [`docs/testing.md`](testing.md);
for the analysis tools see [`docs/test-tools.md`](test-tools.md); for nvim
interaction patterns specifically see [`docs/nvim-harness.md`](nvim-harness.md).

---

## Capture backend on Linux

On Linux the harness runs the test kitty inside a **private headless sway** and photographs it with **grim**. Nothing appears on your desktop and nothing depends on focus. The reasoning and the alternatives it beat are in [`docs/architecture-decisions.md`](architecture-decisions.md). The macOS path (`screencapture -l`) is described in the rest of this file.

| Variable | Default | Purpose |
|----------|---------|---------|
| `LCARCAT_CAPTURE_BACKEND` | `sway` on Linux, `macos` on macOS | which capture path to use |
| `LCARCAT_SWAY_SIZE` | `1600x1000` | virtual output size, in device pixels |
| `LCARCAT_SWAY_SCALE` | `1` | output scale (integer). Cells measure 12x26 px at 1 and 25x51 at 2 with the test config's 18 pt font |
| `LCARCAT_SWAY_RENDERER` | `pixman` | `pixman` = software, needs no GPU. `gles2` = use the GPU render node, and kitty then renders on the GPU too |

**Cell size is measured, not assumed.** Every `snapshot LABEL` also writes `LABEL.json` (`test/cellgeom.py`) with the cell size, grid, tab-bar rows and image size. The pixel tools (`overlay_grid.py`, `crop_grid.py`, `analyze_gutter_cells.py`) read it and refuse to run without it. Do not carry a cell size over from another machine; 19x38 was the Mac's.

**GPU and software rendering agree to within one colour level** (lcarcat-axe.7, 2026-12-11). Same kitty, same config, same scene, compared with `test/diff_captures.py`:

| | scale 1 | scale 2 |
|---|---|---|
| software vs software, GPU vs GPU | 0 pixels differ | 0 pixels differ |
| software vs GPU | 1,591 px, max channel delta 1 | 3,509 px, max channel delta 1 |

Each renderer is perfectly repeatable, so a capture can be compared byte for byte against one taken with the same renderer. Across renderers the only differences are one-level rounding in the blend of antialiased text edges, never a shifted edge. An assertion that allows a delta of 1 per channel holds on either. The default (`pixman`) is what references should be made with.

**What a capture can't pin down:** the zsh prompt prints a clock with seconds (`02026-12-11T18:46:11Z`), so the prompt's top line differs between any two captures. Mask that cell range in prompt comparisons, or compare with `--tolerance` over a region that excludes it.

**Inspecting a live session.** The headless output has no window to look at. `LCARCAT_KEEP_ALIVE=1` (or `test/run_all.sh --keep-alive`) leaves it up, and you drive it from a terminal: `kitty @ --to unix:/tmp/lcarcat-test.sock get-text` for the screen as text, `ls` for windows, `send-text` to type. For a picture: `WAYLAND_DISPLAY=$(sed -n 2p /tmp/lcarcat-test.sock.sway) grim out.png`. Stop it with `test/screenshot_harness.sh teardown`.

**Photographing the user's own kitty instead.** Sometimes the thing to look at
is a split of the kitty the user is already watching: a live preview
(`docs/dashboard.md`, "Iterating on a shape"). That is the user's desktop, not
the harness's headless one, and on the Linux machine the desktop is KDE Plasma.
Three facts, learned 2026-12-12:

- **`grim` does not work there.** It fails with "compositor doesn't support
  wlr-screencopy-unstable-v1". That protocol belongs to wlroots compositors such
  as sway, not KDE.
- **Use spectacle.** `spectacle -b -n -a -o out.png` captures the *active
  window* in the background, with no notification.
- **Check focus first.** The active window is whatever has focus at that
  moment. If the user has switched to a browser, that is what gets captured,
  and a picture of their browsing is not something to take. Check first:
  `kitty @ ls` gives `is_focused` for each OS window. If kitty is not focused,
  skip the picture. Read the screen as text with `kitty @ get-text` instead, or
  ask.

None of this is a gate. For anything that has to pass or fail, use the headless
harness above.

---

## test/screenshot_harness.sh

Drives a detached kitty instance via `kitty @ --to SOCK` remote control. Captures screenshots with `grim` on a private headless sway (Linux, the default there) or macOS `screencapture -l <CGWindowID>` (macOS). See "Capture backend on Linux" above for the Linux knobs.

### Subcommands

```bash
./test/screenshot_harness.sh launch             # start a detached test kitty
./test/screenshot_harness.sh snapshot LABEL     # capture to /tmp/lcarcat-screenshots/LABEL.png
./test/screenshot_harness.sh launch-nvim-vsplit [FILE]  # open nvim with vsplit
./test/screenshot_harness.sh launch-cmd-buffer  # open the nvim command buffer pane
./test/screenshot_harness.sh send-text TEXT     # send text to most recently focused window
./test/screenshot_harness.sh focus-shell        # focus the first (shell) window
./test/screenshot_harness.sh remote CMD...      # pass raw kitty @ commands
./test/screenshot_harness.sh teardown           # close all windows, remove socket
```

### Environment variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `LCARCAT_TEST_SOCK` | `unix:/tmp/lcarcat-test.sock` | kitty remote-control socket |
| `LCARCAT_TEST_PID_FILE` | `<sock_path>.pid` | PID for teardown |
| `LCARCAT_SHOT_DIR` | `/tmp/lcarcat-screenshots` | Screenshot output directory |
| `LCARCAT_TEST_DISPLAY` | (unset) | macOS backend only: set to `external` to move the window to an external display. Ignored on Linux, where the virtual output is the whole screen |
| `TEST_CONF` | `test/kitty_test.conf` | kitty config for the test instance |
| `LCARCAT_SKIP_SCREENSHOTS` | (unset) | Set to `1` to skip every `snapshot` call. Honored by the `test/integration/` scripts that capture (`term_input.sh`, `terminal_win.sh`, `terminal_win_pty_width.sh`, `alternate_screen.sh`) |
| `LCARCAT_KEEP_ALIVE` | (unset) | Set to `1` to suppress the teardown trap in `nvim_harness_setup`, leaving kitty up for post-run probing |

### How it works

1. `launch` starts kitty with `--detach`, waits up to 5s for the socket to appear, writes the PID.
2. `snapshot` waits 0.4s for the window to settle, then captures. **Linux:** `grim` photographs the headless sway output (the whole output is the kitty window, so no window id is needed). **macOS:** it reads the CGWindowID from `kitty @ ls` (the `platform_window_id` field) and calls `screencapture -l<id> -x <outfile>`. Both retry up to three times until the file is non-empty. Afterwards it writes `LABEL.json` with the measured cell size.
3. `teardown` is idempotent — safe to run when no test kitty is up. Politely closes windows first; force-kills if kitty is still alive after 2s.

### When `snapshot` fails

**Linux.** `ERROR: headless sway did not come up` means sway could not start; its log is `<sock>.sway.log` (default `/tmp/lcarcat-test.sock.sway.log`). Usual causes: `sway` or `grim` not installed (`sudo apt install sway grim`), `XDG_RUNTIME_DIR` unset, or a leftover sway from a killed run (`screenshot_harness.sh teardown` stops it). `grim` itself has no permission prompt, so a capture that returns nothing after three tries is a harness bug, not a setting.

**macOS: `could not create image from window`.** That message is from macOS `screencapture`, and it has **two** causes worth
telling apart before chasing the wrong one.

**Permanent — missing permission.** The terminal hosting the test run lacks
**Screen Recording** permission (System Settings → Privacy & Security → Screen
Recording). Every capture fails, including a bare
`screenshot_harness.sh snapshot`, and it keeps failing until the permission is
granted. Not a harness or kitty bug.

**Transient — a stale window id.** Captures succeed, then start failing, then
succeed again with no permission change. `snapshot` resolves the CGWindowID from
`kitty @ ls`; if a previous run's kitty is still around, or the window has been
torn down between the lookup and the capture, `screencapture -l<id>` is handed an
id that no longer names a window. The fix is a full teardown before retrying:

```bash
bash test/screenshot_harness.sh teardown
sleep 2
bash test/captures/<scenario>.sh
```

Observed repeatedly on 2026-09-14/16 while shooting the dashboard: a run failed
twice consecutively, then succeeded on the first attempt after a teardown. If
the permission were missing, the retry would have failed too.

It matters more than it looks: scenario scripts run under `set -euo pipefail`,
so a failed snapshot aborts the whole run before the assertions execute. Run
assertion-bearing tests with `LCARCAT_SKIP_SCREENSHOTS=1` when the host lacks
the permission — the pass/fail checks do not depend on the PNGs.

### `id:N` vs `recent:N` lesson

Use stable `id:N` window addressing rather than `recent:N`. The `recent:N` index shifts when windows are opened or closed, causing commands to target the wrong window. Get window IDs once via `kitty @ ls` and reuse them throughout a scenario.

### `enabled_layouts splits` is mandatory in `kitty_test.conf`

Without it, `kitty @ launch --location=vsplit` (and `hsplit`) silently falls
back to the stacked layout: the new window is created, every command that
targets it succeeds, and the scenario passes its own plumbing checks — but the
panes are on top of one another rather than side by side, so any geometry or
adjacency assertion is measuring a layout that isn't there. `test/kitty_test.conf`
sets it; keep it there, and set it in any new test config.

### Fullscreen capture and pixel coordinates

The test kitty launches fullscreen (`--start-as=fullscreen`) with `window_padding_width 0` and `placement_strategy top-left`. This means:

- Cell (0,0) is at pixel (0,0) in every screenshot — no OS title bar, no partial-cell leading gap. The test kitty shows a one-row tab bar, so the shell's first row is image row 1 (`tab_bar_rows` in `LABEL.json`).
- Screenshots are device pixels on both backends. At the standard test font (Fantasque Sans Mono 18 pt) a cell is **12×26 px at sway scale 1, 25×51 at scale 2, and 19×38 on the Mac's Retina display**. Nothing may assume one of these: read `LABEL.json`.
- Any remainder pixels from display-size ÷ cell-size land at the right and bottom edges, not the top-left.
- Pass screenshots directly to `overlay_grid.py` and `crop_grid.py`; they read the cell size and origin from `LABEL.json`.

**All four bullets above assume a single kitty pane.** They hold for `launch` and every `test/captures/` script. They do **not** hold once you use `launch-nvim-vsplit`, `launch-cmd-buffer`, or `kitty @ launch --location=vsplit|hsplit`: each kitty pane gets its own grid origin, and roughly half the remainder pixels move *between* the panes rather than to the edges, leaving every pane but the top-left one offset by a fraction of a cell. `overlay_grid.py` and `crop_grid.py` will mislabel those panes without erroring. Use `get_cell_grid.py --window N` instead. Measured in `lcarcat-qbg`; the full rule is in [`docs/test-tools.md`](test-tools.md#the-one-lattice-assumption--kitty-splits-break-it).

Note this is about *kitty* panes only — nvim's own splits inside one pane share one lattice, because nvim owns that pane's grid.

---

## Taking a capture that is worth looking at

Three ways a screenshot lies, all of which cost a round trip before they were
written down here. The harness now handles the first two; the third is on you.

**A frame that has not been painted yet.** `send-text` returns as soon as the
keystrokes are delivered, not when the program has drawn. Snapshot then and you
get the shell prompt, or a black rectangle, which reads exactly like a rendering
bug. Wait on the pane's own text instead of guessing a `sleep`:

```bash
bash test/screenshot_harness.sh send-text "dashboard/run.sh --frames 2 --hold"$'\n'
bash test/screenshot_harness.sh wait-for-text 'bodies|luna' 40
bash test/screenshot_harness.sh snapshot my-shot
```

`wait-for-text PATTERN [SECONDS]` polls `kitty @ get-text` and exits non-zero if
the pattern never arrives, so a broken run fails loudly instead of capturing
something wrong.

**macOS `screencapture` failing at random.** "could not create image from window"
happens intermittently — sometimes a stale window id, sometimes the Screen
Recording permission, sometimes nothing identifiable. It also exits 0 on some of
those failures, so the file's existence is the only trustworthy check.
`snapshot` now retries three times and checks the file each time, and reports
what to look at if all three fail.

**A cold asset cache.** The first run of a layout generates every curve PNG it
needs, which takes seconds; a capture taken during that is genuinely dark
because the images really are missing. It looks like a regression and is not.
Either warm the cache with a throwaway run first, or use `--frames 2` and wait
for the second frame. If you have just cleared `~/.cache/lcarcat/`, expect this.

## test/kitty_test.conf

Minimal kitty config for test runs. Loads the LCARS theme and uses Fantasque Sans Mono at font_size 18, which produces 12×26 px cells at sway scale 1, 25×51 at scale 2, and 19×38 on the Mac's Retina display (device pixels). Kept minimal to reduce variables.

The `rich_demo.sh` scenario uses `test/kitty_demo.conf` instead — 1600×900 with tab bar enabled.

---

## Known gotchas for scripted nvim/PTY tests

The first four were found while building `test/integration/term_input.sh`
(lcarcat-lyz), the fifth and sixth while building
`test/integration/alternate_screen.sh` (lcarcat-biv). All apply to any future
test that drives nvim via `kitty @ send-text` and/or submits to a
`pty_session`-backed shell.

**`:startinsert` doesn't stick across a scripted Ex-command sequence.**
Calling `vim.cmd('startinsert')` at the end of a `:luafile`-executed fixture
— even deferred via `vim.schedule` — does not reliably leave the buffer in
Insert mode by the time a *later* command in the driving shell script sends
its own leading-`:` Ex command (e.g. `nvim_check_messages`'s
`:redir! > file | messages | redir END`). If the buffer is still in Insert
mode when that arrives, the `:` and the rest of the command get typed as
**literal text into the buffer** instead of executing — corrupting whatever
the fixture set up, with no error printed anywhere. Don't have a fixture put
itself into Insert mode and then rely on timing; instead, have the *driving
script* send its own explicit `<Esc>` before any Ex-command helper call, and
explicit `<Esc>` + `i` right before typing buffer content. This is fully
deterministic and doesn't depend on how long some prior step took.

**`_nvim_focused_window_id` (in `nvim_harness_helpers.sh`) requires real OS
focus, which a background/non-interactive job never gets.** A kitty window
launched via `screenshot_harness.sh launch` from a background Claude Code
job shows `is_focused: false` for both the OS window and its pane — nothing
in that context can click to focus it. Every helper built on
`is_focused` silently returns nothing. When a test only ever has one window
(true for most capture/integration scripts), resolve it by id instead:

```bash
WIN="$(kitty @ --to "$SOCK" ls | python3 -c '
import sys, json
d = json.load(sys.stdin)
for osw in d:
    for t in osw["tabs"]:
        for w in t["windows"]:
            print(w["id"])
' | tail -1)"
```

**On macOS, screenshot capture is unreliable from a background job, independent of
Screen Recording permission.** `screencapture -l<id>` fails with "could not
create image from window" for the unfocused window above, even after Screen
Recording permission is granted to the terminal app — most likely because
an unfocused fullscreen window isn't actually composited by macOS in that
context, not a TCC denial. There is no known workaround from a background
job. Guard screenshot calls behind a skippable flag (see
`LCARCAT_SKIP_SCREENSHOTS` in `term_input.sh`) so the hard pass/fail
assertion can still run standalone, and note in the handoff that visual
confirmation needs an interactive foreground session.

**A `pty_session`-backed shell needs several seconds of cold-start before it
drains PTY input, even though `jobstart`/`chansend` both return success
immediately.** This repo's zsh prompt renders LCARS elbow images via kitty
graphics on every prompt draw, which is slow on a cold first prompt.
Sending `pty_session.send(...)` right after `pty_session.start(...)`
appeared to silently do nothing (no error — `chansend` to a job whose shell
hasn't reached a read-loop yet just doesn't get processed in time). Wait at
least ~4 seconds between starting the PTY and depending on a command having
executed, or trigger off an actual event (e.g. the first OSC 133;A) instead
of a fixed sleep once `terminal_win.lua` wires that up.

**A full-screen program eats your Ex commands.** Once alternate-screen
passthrough is active, nvim is in terminal mode inside the emulator float, so
every keystroke — including the leading `:` — goes to the program, not to nvim.
A `:lua ...` state dump sent while a pager is up simply never runs, and the
symptom is a missing output file rather than an error. Send `<C-\><C-n>`
(`$'\x1c\x0e'`) to drop to normal mode before driving nvim, and `i` to go back
to terminal mode before typing at the program. Leaving terminal mode does not
close the float, so `active()` assertions still hold either side of it.

**`less -X` and a `-X` in `$LESS` disable the alternate screen outright.** A
test that runs a pager to exercise passthrough will silently exercise the plain
line path instead, and pass its unrelated assertions while proving nothing.
`alternate_screen.sh` runs `LESS= less …` to neutralize the inherited setting.

---

## Writing a new test or capture

**Integration test** (`test/integration/`) — use when you have a machine-verifiable assertion. Exit 0/1 must reflect pass/fail. Use `get_cell_grid.py --expect-bg` or `get-text` + grep for assertions. See existing scripts for patterns.

**Capture script** (`test/captures/`) — use when the question is "does this look right" and there is no programmatic signal. Name the shots clearly; a subagent can evaluate the PNGs independently.

### Integration test template

```bash
#!/usr/bin/env bash
# Integration test: <one-line description>
# Pass/fail: <what exit 0 means>

set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$REPO/test/nvim_harness_helpers.sh"

H="$REPO/test/screenshot_harness.sh"
SOCK="${LCARCAT_TEST_SOCK:-unix:/tmp/lcarcat-test.sock}"
SHOT_DIR="${LCARCAT_SHOT_DIR:-$REPO/test/screenshots/$(basename "${BASH_SOURCE[0]}" .sh)}"
export LCARCAT_SHOT_DIR="$SHOT_DIR"

nvim_harness_setup "$H" "$SOCK" "$SHOT_DIR"
"$H" launch && sleep 1.5
WIN="$(_nvim_focused_window_id "$SOCK")"

nvim_open "$SOCK" "$WIN" "$FIXTURE"
nvim_check_messages "$SOCK" "$WIN" "my-test"
"$H" snapshot "01-label"

# Hard assertion — exits 1 on failure
python3 "$REPO/test/get_cell_grid.py" \
  --socket "$SOCK" --window "$WIN" \
  --col 0 --skip-rows 1 --skip-bottom 1 \
  --expect-bg periwinkle --verbose

[[ $EXIT -eq 0 ]] && echo "PASS" || { echo "FAIL"; exit 1; }
```

### Rules

- Always wrap `launch` and `teardown` with the `EXIT INT TERM` trap. Teardown is idempotent.
- Use `sleep` after `launch` (1.5s), after opening nvim (2.0s), and after interactions (0.2–0.4s). These are not negotiable — kitty and nvim need wall-clock time to settle.
- Use `set +e` / `set -e` around assertion commands that exit nonzero on failure, so the failure is captured in a variable rather than killing the script before the final verdict.
- Get window IDs via `kitty @ ls` once after `launch`, not inline at every command.
- Use `id:N` addressing for all `focus-window` and `send-text` calls. Never use `recent:N`.
- **Check nvim messages before every screenshot.** After any Lua command sent to nvim, query
  `:messages` via `kitty @ send-text` → `\r` and capture the output before taking the snapshot.
  An error printed to the nvim message area (e.g. E5108 Lua errors, E474 invalid argument)
  means the command failed silently from the harness's perspective. If messages contain "Error"
  or "E[0-9]", abort the test and print the message rather than capturing a misleading screenshot.
  Practical pattern:
  ```bash
  kitty @ --to "$SOCK" send-text --match "id:$WIN" ":LcarsTerm\r"
  sleep 0.5
  # Capture messages to a temp file; fail fast if nvim reported an error
  kitty @ --to "$SOCK" send-text --match "id:$WIN" ":redir! > /tmp/nvim_messages.txt | messages | redir END\r"
  sleep 0.3
  if grep -qiE '^E[0-9]+:|Error' /tmp/nvim_messages.txt 2>/dev/null; then
    echo "ABORT: nvim reported errors before screenshot:" >&2
    cat /tmp/nvim_messages.txt >&2
    exit 1
  fi
  "$H" snapshot "label"
  ```

### Adding a programmatic assertion to an existing scenario

Prefer the semantic check. The pixel check is optional and useful only for diagnosing rendering bugs.

1. After the `snapshot` call, add a semantic check (the test kitty must still be running — teardown happens via the EXIT trap):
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
   python3 "$REPO/test/get_cell_grid.py" \
     --socket "$SOCK" --window "$WIN_ID" \
     --col <N> --skip-rows 1 --skip-bottom 1 \
     --expect-bg <color> --verbose
   ```
   `--skip-rows 1` skips the kitty tab bar (row 0 of the terminal buffer is outside the nvim window). `--skip-bottom 1` skips the nvim statusline.

2. Optionally add a pixel check for rendered-color confirmation:
   ```bash
   python3 "$REPO/test/analyze_gutter_cells.py" "$SHOT_DIR/<label>.png" \
     --gutter-col <N> --expect-bg <color> --verbose
   ```

3. Exit the script nonzero on any failure.

### Which column to check

- **Column 0** — the nvim LineNr gutter. Background should be `periwinkle` (#9999ff) in normal buffers and `orange` (#ff9900) in command buffers.
- **Column 1+** — the text area. Background should be `black` (#000000).
- The gutter is always one cell wide (`signcolumn=number` merges signs into the LineNr column).

### Choosing `--skip-rows` and `--skip-bottom`

- `--skip-rows` defaults to 0. If the nvim window has a winbar (`WinBar` set), the first cell row is the winbar — pass `--skip-rows 1`.
- `--skip-bottom` defaults to 1 to skip the nvim statusline. For a shell-only window with no statusline, pass `--skip-bottom 0`.
- For `get_cell_grid.py`, the same parameters apply to the terminal buffer row count. The last row of a full-screen nvim window is the statusline — skip it.

---

