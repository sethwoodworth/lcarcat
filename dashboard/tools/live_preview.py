#!/usr/bin/env python3
"""Rerun a screen whenever the dashboard's code changes.

Runs ``python -m <module> --hold`` and watches every ``.py`` file under
``dashboard/`` and ``generate/``. When one is saved, the screen is interrupted
-- so it leaves the alternate screen cleanly -- and started again. One that
crashes leaves its traceback on screen until the next save.

    uv run --with pillow --with astropy --with blessed \\
        python -m dashboard.tools.live_preview dashboard.app --bench pills

Ctrl-C stops the watcher and the demo together.
"""
from __future__ import annotations

import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
WATCHED = (REPO_ROOT / "dashboard", REPO_ROOT / "generate")
POLL_SECONDS = 0.4


def snapshot() -> Dict[Path, float]:
    times = {}
    for directory in WATCHED:
        for path in directory.rglob("*.py"):
            try:
                times[path] = path.stat().st_mtime
            except FileNotFoundError:
                pass
    return times


def start(module: str, arguments) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-m", module, "--hold", *arguments],
                            cwd=REPO_ROOT)


def stop(demo: subprocess.Popen) -> None:
    if demo.poll() is not None:
        return
    demo.send_signal(signal.SIGINT)
    try:
        demo.wait(timeout=3)
    except subprocess.TimeoutExpired:
        demo.kill()
        demo.wait()


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    module, arguments = sys.argv[1], sys.argv[2:]
    seen = snapshot()
    demo = start(module, arguments)
    try:
        while True:
            time.sleep(POLL_SECONDS)
            current = snapshot()
            if current == seen:
                continue
            seen = current
            stop(demo)
            demo = start(module, arguments)
    except KeyboardInterrupt:
        pass
    finally:
        stop(demo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
