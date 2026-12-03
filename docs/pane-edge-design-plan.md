# Pane-edge design plan (lcarcat-05h) — next steps

Handoff for picking up `lcarcat-05h.5` (LCARS pane-edge model for nvim window
splits) and the beads around it. Written 2026-09-01; it lived uncommitted at the
repo root as `05h-layout-design-next-steps.md` until 2026-12-02.

The beads carry the detail. This file carries the **sequence** and the
**prompts** — the parts that aren't in the tracker.

## Status, 2026-12-02 — parked at step 1, waiting on a design decision

What has happened since this was written, so the rest can be read in context.
The body below is left as written.

- **Step 1 is mostly done.** The mockup generator is `generate/mockup_edges.py`
  (committed 2026-12-02; `05h.5`'s rev-4 note already called it in-repo). It
  renders candidate grammars A–E across split topologies as an HTML page and
  refuses to emit it if any grammar produces a same-cell collision or an
  out-of-bounds placement:

  ```
  python3 generate/mockup_edges.py /tmp/lcars-mockup/edge-grammar.html
  ```

  Rev 4 (2026-09-11) recommends **grammar E**. Open questions are in `05h.5`'s
  notes: D or E; which square corner; whether per-pane statuslines are
  acceptable. Step 1 ends when Seth answers them.
- **kitty panes do not share a cell lattice** (lcarcat-qbg, measured
  2026-09-11; `docs/lcars-design.md` rule 11). The mirrored-elbow double swoop
  is unbuildable, not just disabled, and grammar B's "nvim and kitty splits
  become the same object" premise is gone. "Trap 2" below and the closing line
  of the step-5 prompt predate this.
- **lcarcat-cg7 changed shape.** Its kitty half is no longer "pick a cell
  weight from the grammar": the gap between kitty panes is a variable sub-cell
  pixel sliver, so the separator can only be a plain line or plain black, set
  in pixels (`window_border_width`).
- **Line references** re-checked 2026-12-02: the `chrome.lua`,
  `terminal_frame.lua:65`, `block_demo.lua:109` and `spike_placeholder.lua:48`
  ones still match. `_LCARS_SPLIT_SWOOP` has moved from `prompt_lcars.zsh:68`
  to `:87`.
- The sequence, the two traps' dependency order and the "what is broken today"
  list are otherwise unchanged; none of the `05h.1`–`05h.5` phases has started.

---

## Sequence

| # | Bead | What | Lands? |
|---|------|------|--------|
| 1 | `lcarcat-05h.5` | **Design only.** Mockup the edge grammar, get Seth's nod | no |
| 2 | `lcarcat-05h.1` | Registry: two placement addresses + `reconcile`. The big one | pure refactor |
| 3 | `lcarcat-05h.3` | `:LcarsImageMap` — make layer cell collisions visible | tool |
| 4 | `lcarcat-05h.4` | Split `compute_placements` into topology → plan → assets | pure refactor |
| 5 | `lcarcat-05h.5` | Implement the grammar, with `plan.lua` tests per topology | **visual change** |

`lcarcat-05h.2` (invalidation via dirty-specs) whenever — it hardens the
"re-place on your neighbour's events" rule for *new* layers, and step 5 adds
placements to the existing chrome layer rather than a new one. Insurance, not a
gate.

`lcarcat-cg7` (kitty pane separator is a 1-px hairline) is the kitty half of
step 1's decision, linked as `related` to `05h.5`. Settle the grammar, then pick
the separator weight from it.

### Why the design comes before the refactor

`05h.4` is a "pure refactor, no visual change", which means `topology.lua` gets
built to emit whatever model you think you need. Knowing the target is a
per-edge grammar means you build it to emit **edges**. Not knowing, the natural
move is to mirror today's structure — frames and corners — and then step 5 has
to rework `topology.lua` too, not just `plan.lua`'s policy. Hours of mockup
versus reworking a module.

### Why the refactor comes before the implementation

The epic exists because of a structural bug: two components writing the same
screen row with no arbitration, invisible to every state-dump assertion,
self-healing on `WinEnter` so it read as flakiness. Step 5 replaces one outer
frame with a terminator on *every pane edge* — several times as many images
sitting near each other on shared rows. It makes that exact risk worse, so it
wants the structure first.

`plan.lua` as a pure function is also the only way to assert the grammar across
a 2×2, a 3-way stack and nested splits without screenshotting each one.
Screenshots are what let the current breakage go unnoticed.

---

## Two traps

**1. Numeric order over-serves.** `.2` and `.3` hang off `.1` in parallel;
neither gates the split model. The path is `.1 → .4 → .5`.

```
05h.1 ─┬─ 05h.2   off-path
       ├─ 05h.3   off-path (P3)
       └─ 05h.4 ── 05h.5   the path
```

**2. kitty and nvim do not visibly disagree today.** `05h.5`'s description
argues "adopt kitty's per-pane rule because the two disagree" — but
`_LCARS_SPLIT_SWOOP` (`zsh/prompt_lcars.zsh:68`) is empty, i.e. disabled. Both
sides render left-elbow + right-cap right now. Opening a kitty split beside an
nvim split shows you the same thing twice.

The design argument survives and gets stronger; the full reasoning is in
**`05h.5`'s `design` field** — read it, don't re-derive it. Short version: the
costs that got it disabled in zsh (a ~50 ms `kitty @ ls` query per prompt, a
SIGWINCH trap) don't transfer to nvim, where `chrome.lua` has window topology
in-process for free. The one that does transfer is "the right-edge stem/fillet
it never fully drew" — the piece a per-edge grammar cannot skip.

---

## Prompts

### Step 1 — design

```
Work on lcarcat-05h.5, the LCARS pane-edge design for nvim window splits, plus
its kitty half lcarcat-cg7.

Read `bd show lcarcat-05h.5` in full INCLUDING its notes and design fields. A
previous session verified its diagnosis line-by-line against current chrome.lua
and corrected a false premise in the description. Both matter before you design
anything, and re-deriving them wastes an hour.

Design only. Do NOT start the 05h.1 -> 05h.4 refactor chain: that is a
prerequisite for implementing and testing the grammar across topologies, not for
deciding it, and 05h.5 explicitly wants a mockup reviewed before anything lands.

Deliverable is something I can look at: candidate edge grammars rendered across
split topologies, with the right-edge terminator worked out explicitly (that is
the piece that defeated the kitty implementation). block_demo.lua is the
precedent for a static visual-reference demo.

Ask me about scope before building — nvim-only vs nvim+kitty together, and which
topologies to cover. I have opinions and got interrupted before answering last
time.

Context: nvim/lua/lcars/chrome.lua (compute_placements, 138-310, is the current
outer-frame model), zsh/prompt_lcars.zsh (_lcars_detect_pane and the disabled
per-pane path), docs/lcars-design.md, docs/nvim-chrome.md.
```

### Step 2 — registry

```
Work on lcarcat-05h.1: make image_registry the only caller of image.nvim.

Pure refactor, no visual change. The blocker to fix first is that
registry.place() hardcodes window/buffer binding plus render_offset_top = -1,
and chrome needs windowless absolute-screen placement — so two placement
addresses and a declarative reconcile(layer, placements), per the bead.

Direct image.from_file callers to migrate: chrome.lua:349, terminal_frame.lua:65,
block_demo.lua:109. spike_placeholder.lua:48 also calls it — see lcarcat-qm0.2,
which asks whether those spike files should survive at all; don't migrate it
without settling that.

Verify with test/integration/terminal_win.sh and test/integration/alternate_screen.sh
(both exercise registry placements), plus a before/after screenshot of a split to
confirm nothing moved.
```

### Step 3 — collision visibility

```
Work on lcarcat-05h.3: :LcarsImageMap, dumping occupied screen cells per layer
and flagging inter-layer overlaps.

It is P3 and off the critical path, but it is being pulled forward deliberately:
lcarcat-05h.5 is about to replace one outer frame with a terminator on every pane
edge, multiplying the number of images sharing rows. This is the detector for the
exact bug class the epic exists to fix, and it gives the integration suite
something to assert on that is not a screenshot.
```

### Step 4 — topology / plan / assets

```
Work on lcarcat-05h.4: split compute_placements (chrome.lua:138-310) into
chrome/topology.lua, chrome/plan.lua, chrome/assets.lua.

Pure refactor, no visual change — plan.lua initially encodes today's outer-frame
policy, special cases and all, so the existing rendering is pinned by tests
before phase 5 changes it.

IMPORTANT: shape topology.lua around the edge grammar approved in step 1, not
around today's frames-and-corners model. Emitting edges is what makes phase 5 a
policy change inside plan.lua rather than a rewrite of both modules.

The win is plan.lua as a pure function: feed it a synthetic 2x2 grid, a 3-way
vertical stack and nested splits, and assert on the placement list.
```

### Step 5 — implement

```
Implement lcarcat-05h.5 using the grammar approved in step 1 and the pure
plan.lua from lcarcat-05h.4.

Every edge gets a terminator determined only by what it abuts — screen edge ->
elbow into the rail, neighbouring pane -> capped channel + gap, tabline/statusline
-> elbow into that bar. No "top row" or "left edge" special cases, no global
outer-frame concept.

Assert the grammar across topologies via plan.lua unit tests, not screenshots.
Then apply the settled separator weight to kitty in lcarcat-cg7.
```

---

## What is broken today (verified 2026-09-01 against current chrome.lua)

- `chrome.lua:155-160` — "Outer frame only" is the stated model.
- `chrome.lua:284` — `frame_panes` runs only for `a.row == top_row`.
- `chrome.lua:296` — and only for the bottom row. **A middle pane in a 3-way
  vertical stack therefore gets no corner treatment at all.**
- `chrome.lua:219` — `lx = (c0 == 0) and rail_width or c0` special-cases the
  screen's left edge, so interior and edge separators follow different rules.
- `chrome.lua:222` — the horizontal-separator loop `break`s after the first
  matching window below, emitting one segment per upper window regardless of how
  many panes sit beneath.
- `chrome.lua:274` — `far_right_cap` applies only to `wins[#wins]`, leaving a
  middle column's right edge uncapped.

Mirrored `elbow-top-right` and `cap-round-left` assets already exist and are
generated by `gen_swoops.py`; they are used only by the disabled split-swoop
path, so the art for a per-edge grammar is largely already there.

---

## Open scope questions for step 1

Both were about to be asked when the last session was interrupted:

1. **nvim only, or nvim + kitty together?** The whole point of `05h.5`'s
   proposal is that the two stop disagreeing, which argues for together.
2. **Which topologies?** The 3-way vertical stack is the provably-broken one
   (middle pane gets nothing). A 2×2 grid exercises interior edges in both axes
   including the uncapped middle-column right edge. A single split is the
   control. Nested/uneven splits are the hardest case for any edge rule and
   worth knowing about before committing to the grammar.

---

## Repo conventions the next session needs

`bd prime` loads these automatically, but in case it doesn't:

- Commits go **directly on `main`** — no feature branches.
- **Never Read PNGs in the main loop.** Delegate to the `visual-inspector`
  subagent (~200 tokens for a finding vs 3–10k for the image). Same for full
  grid dumps — use `grid-inspector`.
- Running the real kitty harnesses (`test/integration/*.sh`,
  `test/screenshot_harness.sh`) on Seth's display **is pre-authorized**. Don't
  ask, and don't defer it into a follow-up bead as a substitute for asking.
- `kitty @ get-text` is ground truth for *content* questions; the
  visual-inspector is for *rendering* questions. Don't ask the inspector what
  program is running in a pane.
- Read `docs/testing.md` and `docs/test-harness.md` before writing a test.
