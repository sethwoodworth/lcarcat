"""Small widgets the bench pages are built from.

A bench page is a layout, and a layout places widgets. These are the widgets
that exist only to show something on the bench: fixed text, a fixture picture,
or an arbitrary drawing. Real dashboard widgets are not here; pages use them
directly.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional, Sequence

from .. import plots
from ..geometry import Rect
from ..palette import PERIWINKLE, TEXT, Color
from ..segments import Chip, Painter
from ..widgets.base import Widget, WidgetChrome

FIXTURES = Path(__file__).resolve().parent / "fixtures"

#: NASA SVS Dial-A-Moon frame (public domain), checked in so pages that frame a
#: picture never need the network or the cache.
MOON_IMAGE = FIXTURES / "moon.jpg"


class Bench(Widget):
    """Base for bench parts: nothing to fetch, so never acquiring."""

    def __init__(self, title: str = "", color: Color = PERIWINKLE,
                 chips: Sequence[Chip] = ()) -> None:
        super().__init__(title=title, color=color)
        self.chips = tuple(chips)
        self._has_data = True

    def chrome(self) -> WidgetChrome:
        return WidgetChrome(title=self.title, color=self.color, chips=self.chips)


class TextPart(Bench):
    """Lines of text, top left of the pane, clipped to it."""

    def __init__(self, lines: Sequence[str], title: str = "",
                 color: Color = PERIWINKLE, chips: Sequence[Chip] = (),
                 text_color: Color = TEXT) -> None:
        super().__init__(title=title, color=color, chips=chips)
        self.lines = tuple(lines)
        self.text_color = text_color

    def render(self, painter: Painter, rect: Rect) -> None:
        for index, line in enumerate(self.lines[:rect.height]):
            painter.canvas.text(rect.x, rect.y + index, line,
                                foreground=self.text_color,
                                max_width=rect.width)


class ImagePart(Bench):
    """A square picture, as large as the pane allows, centred in it."""

    def __init__(self, source: Path = MOON_IMAGE, title: str = "",
                 color: Color = PERIWINKLE) -> None:
        super().__init__(title=title, color=color)
        self.source = source
        self.image_key = "bench-image-%d" % id(self)

    def render(self, painter: Painter, rect: Rect) -> None:
        if not rect or not painter.images_enabled:
            return
        cell = painter.assets.cell_size
        rows = rect.height
        columns = plots.square_cell_box(rows, cell.width, cell.height)
        if columns > rect.width:
            columns = rect.width
            rows = max(1, int(columns * cell.width / float(cell.height)))
        png = plots.render_fitted_image(self.source, columns * cell.width,
                                        rows * cell.height)
        if not png:
            return
        escapes, image_id = painter.images.dynamic_transmission(
            self.image_key, png, columns, rows)
        if escapes:
            painter.queue_transmission(escapes)
        painter.canvas.place_image(rect.x + (rect.width - columns) // 2,
                                   rect.y + (rect.height - rows) // 2,
                                   image_id, columns, rows)


class DrawingPart(Bench):
    """Whatever ``draw(painter, rect)`` draws: for shapes no widget owns."""

    def __init__(self, draw: Callable[[Painter, Rect], None], title: str = "",
                 color: Color = PERIWINKLE, chips: Sequence[Chip] = ()) -> None:
        super().__init__(title=title, color=color, chips=chips)
        self.draw = draw

    def render(self, painter: Painter, rect: Rect) -> None:
        if rect:
            self.draw(painter, rect)


def caption(painter: Painter, rect: Rect, text: str,
            color: Optional[Color] = None) -> Rect:
    """One row of caption at the top of ``rect``; returns what is left below."""
    painter.canvas.text(rect.x, rect.y, text, foreground=color or TEXT,
                        max_width=rect.width)
    return Rect(rect.x, rect.y + 1, rect.width, max(0, rect.height - 1))
