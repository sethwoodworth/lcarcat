#!/usr/bin/env python3
"""Visual spike: B2, a free-standing pill cluster (lcarcat-2cc.9.1).

Draws the same pills as grids of four, three and two columns, so the
equal-width rule and the drop-what-does-not-fit rule can be seen at once. Every
pill is a button: clicking one lights it orange and names it on the top line,
and clicking it again puts it out. The labels are code numbers, for looks --
what pills should really say is still open (see lcarcat-42a).

    uv run --with pillow --with blessed python -m dashboard.tools.pill_grid_demo --hold

Under the live preview, it redraws on every save:

    uv run --with pillow --with blessed python -m dashboard.tools.live_preview \\
        dashboard.tools.pill_grid_demo
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Set

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from dashboard.assets import AssetLibrary, probe_cell_size  # noqa: E402
from dashboard.canvas import (Canvas, enter_full_screen, frame,  # noqa: E402
                              leave_full_screen)
from dashboard.geometry import Rect, terminal_size  # noqa: E402
from dashboard.images import ImageTransmitter  # noqa: E402
from dashboard.interaction import HitMap, on_click  # noqa: E402
from dashboard.palette import CANVAS, ORANGE, TEXT, accent  # noqa: E402
from dashboard.segments import Painter, Pill, draw_pill_grid  # noqa: E402
from dashboard.terminal_input import TerminalInput  # noqa: E402

LABELS = ("47-2210", "03-1188", "92-0415", "61-7734", "18-3092", "55-6601",
          "29-4470", "74-0938", "06-5521", "83-1167", "40-8823", "12-9054")


class PillDemo:
    def __init__(self) -> None:
        self.assets = AssetLibrary(probe_cell_size())
        self.images = ImageTransmitter()
        self.hits = HitMap()
        self.lit: Set[str] = set()
        self.last = ""

    def toggle(self, label: str) -> None:
        self.lit ^= {label}
        self.last = label

    def pills(self):
        return [Pill(label,
                     ORANGE if label in self.lit else accent(index),
                     on_click(lambda label=label: self.toggle(label)))
                for index, label in enumerate(LABELS)]

    def render(self) -> str:
        columns, rows = terminal_size()
        canvas = Canvas(columns, rows)
        canvas.fill(canvas.rect, background=CANVAS)
        self.hits.clear()
        painter = Painter(canvas, self.assets, self.images, hits=self.hits)

        area = canvas.rect.pad(1)
        canvas.text(area.x, area.y, "LAST CLICK  %s   LIT  %d"
                    % (self.last or "NONE", len(self.lit)), foreground=ORANGE)
        _, grids = area.take_top(1, gap=1)
        sections = grids.split_vertical(1, 1, 1, gap=1)
        for section, count in zip(sections, (4, 3, 2)):
            canvas.text(section.x, section.y, "B2 PILL CLUSTER  %d COLUMNS" % count,
                        foreground=TEXT)
            grid = Rect(section.x, section.y + 1, section.width, section.height - 1)
            drawn = draw_pill_grid(painter, grid, self.pills(), count)
            canvas.text_right(section.right, section.y,
                              "%d OF %d" % (drawn, len(LABELS)), foreground=TEXT)
        return painter.transmissions() + frame(canvas)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--hold", action="store_true",
                        help="stay up, taking clicks, until interrupted")
    arguments = parser.parse_args()

    demo = PillDemo()
    sys.stdout.write(enter_full_screen() + demo.render())
    sys.stdout.flush()
    try:
        if arguments.hold:
            with TerminalInput() as source:
                while True:
                    _, click = source.poll(timeout=1.0)
                    if click is not None and demo.hits.dispatch(click):
                        sys.stdout.write(demo.render())
                        sys.stdout.flush()
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write(leave_full_screen())
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
