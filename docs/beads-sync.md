# Beads sync — how issues move between machines

Issues live in a Dolt database inside `.beads/` on each machine. They reach the
other machine **only** through `bd dolt push` and `bd dolt pull`, by way of a
hidden ref on the GitHub repo. `git push` does not carry them, and there is no
JSONL export any more.

Set up 2026-12-02, when lcarcat moved from the Mac to a Debian laptop. bd
1.3.4, embedded mode.

---

## The routine

```sh
bd dolt pull      # when you sit down at a machine
# ... work: bd create / update / close ...
bd dolt push      # before you leave it
```

Check what is on GitHub with `git ls-remote origin refs/dolt/data` — one hash,
which moves on every push.

bd has some automatic pushing (its `--sandbox` flag says it "disables Dolt
auto-push"), but nothing documents when it fires. **Do not rely on it**: push
explicitly. The bd git hooks in `.beads/hooks/` do not help either — per
`bd hooks --help` they only run other chained hooks, and a fresh clone does not
have them installed (`bd hooks install`).

## Where the data is

| What | Where |
|------|-------|
| The database (embedded Dolt — no `dolt` binary or server needed) | `.beads/embeddeddolt/`, gitignored |
| The shared copy | `refs/dolt/data` on `origin`. Not a branch, so GitHub's UI does not show it, but anyone who can clone the repo can fetch it |
| A marker Dolt writes beside it | branch `__dolt_remote_info__` (one `DOLT_REMOTE.md`). Leave it alone |
| Which remote bd syncs with | `sync.remote` in `.beads/config.yaml`: `git+ssh://git@github.com/sethwoodworth/lcarcat.git` |
| Local backups, every 15 minutes, automatic | `.beads/backup/`, gitignored; `bd backup status` |

In git under `.beads/`: `metadata.json` (`"dolt_mode": "embedded"`),
`config.yaml`, `.gitignore`, `README.md` and the `hooks/` shims. No issue data.

## A new machine

```sh
curl -fsSL https://raw.githubusercontent.com/gastownhall/beads/main/scripts/install.sh | bash
git clone git@github.com:sethwoodworth/lcarcat.git && cd lcarcat
bd bootstrap      # finds refs/dolt/data on origin, clones it, wires the remote
bd ready
```

The install script puts `bd` in `/usr/local/bin` if writable, else
`~/.local/bin`; re-run it to upgrade.

**Never `bd init` in a clone of this repo.** It starts a new, unrelated
history, and Dolt cannot merge two of those. `bd bootstrap` never destroys data
and picks the right source itself.

## Upgrading bd

From beads' README: sync first (`bd dolt pull`, `bd dolt push`), upgrade the
binary, then `bd version` and `bd info --whats-new`. If an upgrade carries a
schema migration, **one** machine runs `bd migrate schema` and `bd dolt push`;
the others upgrade and run `bd bootstrap`. Upgrade both machines close
together.

## Known rough edge: the Mac's SSH alias

When the Mac first pushed, bd wrote `sync.remote` with the host
`github.com-personal` — an SSH alias that exists only in the Mac's
`~/.ssh/config`, presumably choosing a personal key. The committed value uses
plain `github.com`, which works on the laptop (no `~/.ssh/config` at all).
**Unverified on the Mac**: if `github.com` there authenticates as a different
GitHub account, its `bd dolt push` will be refused. Check with
`bd dolt remote list` and one push before working there.

## Why there is no JSONL export

Until 2026-12-02 `export.auto: true` rewrote `.beads/issues.jsonl` after every
change, and commits carried it to GitHub. Before the Dolt remote existed that
was the only way issues left the Mac — and it is not sync: two machines that
each import it and both edit diverge silently. Once `refs/dolt/data` existed
it was redundant, nothing in the repo read it, and it was 74 of 140 commits
(38 of them `chore(beads): re-export`). So `export.auto` is now `false` and
both `issues.jsonl` and `interactions.jsonl` are deleted and gitignored.

What went with it: reading issues on GitHub without bd. For a snapshot, run
`bd export -o <file>` (or `bd export --all` for everything) — and keep it out
of git. For a real backup, `bd backup` is Dolt-native and keeps history.
