# Beads sync — where the issues live and how they reach GitHub

Issues live in a Dolt database inside `.beads/` on the development machine.
They leave it **only** through `bd dolt push`, to a hidden ref on the GitHub
repo. `git push` does not carry them, and there is no JSONL export any more.

**One development machine.** Since 2026-12-02 lcarcat is developed only on the
Debian laptop, which also deploys and runs it; the Mac only deploys and never runs `bd` (see
"The Mac" below). So the GitHub copy is the off-machine backup and the way to
set up a replacement machine, not a channel between two working copies.

Set up 2026-12-02, when development moved from the Mac to the laptop. bd 1.3.4,
embedded mode.

---

## The routine

```sh
# ... work: bd create / update / close ...
bd dolt push      # at the end of a session, alongside git push
```

`bd dolt pull` is only needed after setting up a new machine from GitHub, or
if anything else ever pushes.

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

## A new (or replacement) development machine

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

From beads' README: push first (`bd dolt push`), upgrade the binary, then
`bd version` and `bd info --whats-new`. If an upgrade carries a schema
migration, run `bd migrate schema` and `bd dolt push`. (With more than one
clone, exactly one migrates and the rest run `bd bootstrap`.)

## The Mac

Deployment only: `git pull && ./deploy.sh`. It needs no `bd`, and **should not
run it** — its local beads database stopped at its 2026-12-02 push, and any
write there would fork the history. If it ever must, start from a fresh clone
with `bd bootstrap`. One more trap if so: the committed `sync.remote` uses
plain `github.com`, while the Mac's SSH setup reached GitHub through a
`github.com-personal` alias, presumably for a different key.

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
