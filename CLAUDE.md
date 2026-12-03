# Project Instructions for AI Agents

Agent instructions, behavioral rules, and architecture documentation are in `AGENTS.md`.

## Knowledge goes in `docs/`, not in a memory store

**This overrides the "use `bd remember` for persistent knowledge" line in the
managed Beads block below.** Beads memories fragment across accounts and are
invisible to anyone reading the repository, so a finding worth keeping is
written up as prose:

1. Put it in the `docs/` file that owns the subject, or a new one if none does.
2. Index it — the "Task routing" table in `AGENTS.md` **and** the matching table
   in `docs/codebase-overview.md`. A doc nothing points at is a doc nobody reads.
3. Point the bead at the doc, rather than repeating the finding in bead notes.

Beads remain the issue tracker: what to do, and what was decided about a
specific piece of work. `docs/` is what the project knows.

Existing `bd remember` entries are still readable context; do not add to them.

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

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; there is no JSONL export (retired 2026-12-02). Pull before you start, push before you leave a machine: `bd dolt pull` / `bd dolt push` — see `docs/beads-sync.md`.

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
