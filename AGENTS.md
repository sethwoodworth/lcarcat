# AGENTS.md — working rules for agents on lcarcat

**New to this repo?** Read `docs/codebase-overview.md` first — repo layout, subsystem map, and navigation to all specialist docs.

---

## Task routing

Load only the docs relevant to your task:

| Working on… | Read first |
|-------------|-----------|
| zsh LCARS prompt | `docs/zsh-prompt.md`, `docs/asset-pipeline.md` |
| kitty config or image rendering | `docs/kitty-graphics.md`, `docs/asset-pipeline.md` |
| nvim chrome (elbows, caps, frame) | `docs/nvim-chrome.md`, `docs/asset-pipeline.md` |
| nvim terminal frame (block_record, frame_renderer, frame_buffer, pty_session, term_input, terminal_win) | `docs/nvim-terminal-frame.md`, `docs/nvim-terminal-research.md` |
| shell block terminology (block, frame, stem, header, footer, gap, OSC 133) | `docs/terminal-block-terminology.md` |
| colors or palette | `docs/palette.md` |
| the LCARS dashboard (segments, widgets, layouts, Jira/GitHub panes) | `docs/dashboard.md` |
| bar titles, chips or rail blocks — what goes in a bar and where | `docs/lcars-design.md` (the rules), `docs/dashboard.md` (how they are drawn) |
| a shape, border or frame that would span two kitty panes | `docs/lcars-design.md` — rule 11, "No shape crosses a kitty pane boundary" (it can't; measured) |
| the kitty tab bar (`tab_bar_style custom`) | `docs/dashboard.md` — "The tab bar"; `docs/kitty-tab-bar.md` for what kitty allows there (no images), reloading, and sandbox testing; `docs/deployment.md` for the revert path |
| kitty-lcars, the patched kitty build (`kitty/kitty-lcars.patch`, image tab bar `kitty/tab_bar_images.py`) | `docs/kitty-tab-bar.md` — "kitty-lcars: the patched build" |
| nvim split / pane-edge model (lcarcat-05h epic, `generate/mockup_edges.py`) | `docs/pane-edge-design-plan.md`, then `docs/nvim-chrome.md` |
| beads sync between machines, setting up `bd` on a new machine, upgrading `bd` | `docs/beads-sync.md` |
| clickable regions, mouse input, terminal modes | `docs/dashboard.md` — "Interaction" |
| the bench (`--bench`): pages per shape and per widget on fixture data, adding a page | `docs/dashboard.md` — "The bench" (`dashboard/bench/`) |
| live-reloading a demo or layout in a kitty split while iterating on a shape | `docs/dashboard.md` — "Iterating on a shape" (`dashboard/tools/live_preview.py`) |
| seams between segments — whole black cells, or block-element glyphs | `docs/lcars-design.md` — "seam" (the rules); `docs/dashboard.md` — "Glyph seams" (the code) |
| screenshotting the user's own kitty (not the headless harness) | `docs/test-harness.md` — "Photographing the user's own kitty instead": check focus first |
| running the test suite, or screenshot tests or evaluating rendering | `docs/testing.md` (what to run; `test/run_all.sh`), then `docs/test-harness.md` (scenario mechanics) or `docs/test-tools.md` (analysis tools) |
| evaluating nvim gutter color | `docs/testing.md` — run `test/integration/nvim_eob_gutter.sh` |
| deploy or file mappings | `docs/deployment.md` |
| design or layout decisions | `docs/lcars-design.md` |
| what outside LCARS sources say, their terms, and where they disagree | `docs/lcars-references.md` |
| a new LCARS shape (bracket, sweep, half-pill, progress pill, cascade…) — what it should look like | `docs/lcars-gallery.html` (canvas source; header comment has the link) |
| measuring a shape off a reference prop (elbow radii, arm widths) | `docs/elbow-measurement.md` |
| any text output, glyphs, or symbols (shell scripts, hooks, prompts) | `docs/lcars-design.md` (glyph kit) |
| why a design decision was made under an epic | `docs/architecture-decisions.md` |
| writing ANSI output into a `modifiable=false` buffer (baleia) | `docs/spike-2-baleia-findings.md` |

---

## Invariants

**Minimum viable image.** PNGs only where a shape curves — the elbow corner and right round cap. Everything else is background-colored terminal cells. Ask "can this be a background cell?" first.

**Image sizing.** PNG pixel dimensions must equal `cols × cellw` by `rows × cellh` exactly, where `cellw`/`cellh` come from kitty's CSI 16t reply. Any mismatch causes a sub-cell aspect-fit inset. → `docs/kitty-graphics.md`, `docs/asset-pipeline.md`

**Glyphs and style.**
- No icon-font glyphs. Avoid `✘ ✓ ⚠ ⏱ →`.
- No T/+ junctions. Bars meet stems via 2-sided elbows; free ends get caps.
- Spell words out in full — no abbreviations without asking (`MODIFIED` not `MOD`).
- Chips use `NN-WORD` dashed form (e.g. `03-STAGED`); labels uppercase; Long-Now numbers.

→ `docs/lcars-design.md` for structural rules and glyph kit.

**One lattice per kitty pane.** The pixel→cell tools (`overlay_grid.py`, `crop_grid.py`) assume the whole screenshot is one cell grid with one origin. That is true of a single fullscreen kitty pane — and false across kitty splits, which have independent grid origins offset by sub-cell amounts (measured; `lcarcat-qbg`). Never overlay a grid on a split capture: it mislabels every pane but the first, silently. nvim's own splits inside one pane are fine — nvim owns that grid. For multi-pane questions use `get_cell_grid.py --window N`. → `docs/test-tools.md`

**Deployment.** Run `./deploy.sh` after every edit (`--dry-run` to preview). Changes must land in the repo and the deployed `~/.config` copy. → `docs/deployment.md`

---

## Context discipline

This project has visual debugging loops (screenshot → overlay → dump-grid → crop → re-shoot) that will exhaust context quickly if run inline. The main loop should stay lean and delegate.

**Delegate visual inspection to a subagent.** Never `Read` a PNG in the main loop. Spawn the `visual-inspector` subagent with the file path(s) and a specific question ("is the right cap rounded?" not "look at this"). A single PNG in main-loop context costs 3-10k tokens; a subagent's text finding costs ~200. This applies to screenshots, overlay outputs, and cropped zooms alike.

**Delegate cell-grid dumps to a subagent.** A full `test/get_cell_grid.py --dump-grid` is ~10k rows of ASCII — never let it land in the main loop. Spawn the `grid-inspector` subagent with the actual question ("is col 6 periwinkle on rows 4-16?"). It runs the query with bounded `--rows-from/--cols-from` flags and returns the answer, not the table.

**Read files with `offset`/`limit`.** Never Read a large module in full for a one-function tweak; grep the function name first, then read a 40-line window. This becomes doubly important around `/compact`: pre-compact full reads get re-injected as system-reminders on the next turn.

**Grep before Read.** For "where is X defined" or "who calls Y", `grep -n` gives file:line pointers you can jump to with `Read` + `offset`. Whole-file reads for symbol lookup are wasteful.

**Don't re-read after Edit.** The tool harness tracks file state — Edit only errors if the change failed. Re-reading to "verify" costs a full-file read for zero information.

**Prefer bead memories over inline recap.** When you learn something durable ("the global statuscolumn always contributes 1 col"), `bd remember` it. That way the next session picks it up via `bd prime` instead of you re-deriving it from a full file read.

## Agent session behavior

- **Track conversational decisions in beads as they happen.** When the user clarifies requirements, makes a design choice, or rules something out, add it to the relevant bead's `--notes` or `--design` field immediately.
- **Claim beads before starting work.** Run `bd update <id> --claim`.
- **For visual/rendering changes, run screenshot tests and show results before asking for sign-off.** Do not rely on deploy alone — run `test/integration/` tests for assertions; use `test/captures/` for reference shots.
- **Close beads only after the user explicitly confirms the change is working**, not just after deploying.
- **When closing a bead, create a git commit at the same time.** Close and commit are a single step.

<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal hash:6cd5cc61 -->
## Beads Issue Tracker

This project uses **bd (beads)** for issue tracking. Run `bd prime` to see full workflow context and commands.

### Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work
bd close <id>         # Complete work
```

### Rules

- Use `bd` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `bd prime` for detailed command reference and session close protocol
- Use `bd remember` for persistent knowledge — do NOT use MEMORY.md files

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; there is no JSONL export (retired 2026-12-02). Run `bd dolt push` at the end of a session, alongside `git push` — see `docs/beads-sync.md`.

## Agent Context Profiles

The managed Beads block is task-tracking guidance, not permission to override repository, user, or orchestrator instructions.

- **Conservative (default)**: Use `bd` for task tracking. Do not run git commits, git pushes, or Dolt remote sync unless explicitly asked. At handoff, report changed files, validation, and suggested next commands.
- **Minimal**: Keep tool instruction files as pointers to `bd prime`; use the same conservative git policy unless active instructions say otherwise.
- **Team-maintainer**: Only when the repository explicitly opts in, agents may close beads, run quality gates, commit, and push as part of session close. A current "do not commit" or "do not push" instruction still wins.

## Session Completion

This protocol applies when ending a Beads implementation workflow. It is subordinate to explicit user, repository, and orchestrator instructions.

1. **File issues for remaining work** - Create beads for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **Handle git/sync by active profile**:
   ```bash
   # Conservative/minimal/default: report status and proposed commands; wait for approval.
   git status

   # Team-maintainer opt-in only, unless current instructions forbid it:
   git pull --rebase
   git push
   git status
   ```
5. **Hand off** - Summarize changes, validation, issue status, and any blocked sync/commit/push step

**Critical rules:**
- Explicit user or orchestrator instructions override this Beads block.
- Do not commit or push without clear authority from the active profile or the current user request.
- If a required sync or push is blocked, stop and report the exact command and error.
<!-- END BEADS INTEGRATION -->

<!-- BEGIN BEADS CODEX SETUP: generated by bd setup codex -->
## Beads Issue Tracker

Use Beads (`bd`) for durable task tracking in repositories that include it. Use the `beads` skill at `.agents/skills/beads/SKILL.md` (project install) or `~/.agents/skills/beads/SKILL.md` (global install) for Beads workflow guidance, then use the `bd` CLI for issue operations.

### Quick Reference

```bash
bd ready                # Find available work
bd show <id>            # View issue details
bd update <id> --claim  # Claim work
bd close <id>           # Complete work
bd prime                # Refresh Beads context
```

### Rules

- Use `bd` for all task tracking; do not create markdown TODO lists.
- Run `bd prime` when Beads context is missing or stale. Codex 0.129.0+ can load Beads context automatically through native hooks; use `/hooks` to inspect or toggle them.
- Keep persistent project memory in Beads via `bd remember`; do not create ad hoc memory files.

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; there is no JSONL export (retired 2026-12-02). Run `bd dolt push` at the end of a session, alongside `git push` — see `docs/beads-sync.md`.
<!-- END BEADS CODEX SETUP -->
