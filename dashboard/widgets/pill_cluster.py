"""A cluster of free-standing pills (gallery B2).

Labels rather than readouts: rounded at both ends, attached to nothing, laid out
as an equal-width grid. Each pill is a button that lights when clicked and goes
out when clicked again -- a stand-in for whatever the pills will eventually do.
What they say is still open (lcarcat-42a); until then they carry code numbers.
"""
from __future__ import annotations

from typing import Callable, Optional, Sequence, Set

from ..geometry import Rect
from ..interaction import on_click
from ..palette import ORANGE, Color, accent
from ..segments import PILL_GAP, PILL_ROWS, Painter, Pill, draw_pill_grid
from .base import Widget

#: Placeholder labels, for looks.
CODE_NUMBERS = ("47-2210", "03-1188", "92-0415", "61-7734",
                "18-3092", "55-6601", "29-4470", "74-0938",
                "06-5521", "83-1167", "40-8823", "12-9054",
                "38-6120", "71-2093", "59-4817", "24-7365")


class PillClusterWidget(Widget):
    """``labels`` as a grid of ``columns`` pills, clickable."""

    def __init__(self, labels: Sequence[str] = CODE_NUMBERS, columns: int = 4,
                 title: str = "", color: Optional[Color] = None,
                 lit_color: Color = ORANGE, label_blocks: bool = True,
                 on_select: Optional[Callable[[str], object]] = None) -> None:
        super().__init__(title=title, color=color or accent(0))
        self.labels = tuple(labels)
        self.columns = columns
        self.lit_color = lit_color
        #: Set labels in pill-height block letters rather than one cell row.
        self.label_blocks = label_blocks
        self.lit: Set[str] = set()
        #: Called with a pill's label when it is clicked, in place of lighting
        #: it: the pills become a menu.
        self.on_select = on_select

    def rows_needed(self) -> int:
        """Cell rows the whole grid takes, so a layout can size its rect."""
        pill_rows = -(-len(self.labels) // self.columns)
        return pill_rows * PILL_ROWS + max(0, pill_rows - 1) * PILL_GAP

    def toggle(self, label: str) -> None:
        self.lit ^= {label}

    def select(self, label: str) -> None:
        if self.on_select is not None:
            self.on_select(label)
        else:
            self.toggle(label)

    def render(self, painter: Painter, rect: Rect) -> None:
        pills = [Pill(label,
                      self.lit_color if label in self.lit else accent(index),
                      on_click(lambda label=label: self.select(label)))
                 for index, label in enumerate(self.labels)]
        draw_pill_grid(painter, rect, pills, self.columns,
                       label_blocks=self.label_blocks)
