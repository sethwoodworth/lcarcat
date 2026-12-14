"""A pane held for something not built yet.

Says what will go there and which bead tracks it, so a bench layout can be laid
out at its final proportions before every widget exists.
"""
from __future__ import annotations

from ..geometry import Rect
from ..palette import DIM_VIOLET, TEXT, Color
from ..segments import Painter
from .base import Widget


class PlaceholderWidget(Widget):
    """A name and a bead id, centred in the pane."""

    def __init__(self, name: str, bead: str = "", color: Color = DIM_VIOLET) -> None:
        super().__init__(title=name, color=color)
        self.name = name
        self.bead = bead

    def render(self, painter: Painter, rect: Rect) -> None:
        if not rect:
            return
        canvas = painter.canvas
        lines = [self.name.upper(), self.bead, "PENDING"]
        lines = [line for line in lines if line]
        top = rect.y + max(0, (rect.height - len(lines)) // 2)
        for index, line in enumerate(lines):
            if top + index >= rect.bottom:
                break
            canvas.text_center(rect, top + index, line,
                               foreground=TEXT if index == 0 else self.color)
