"""The WIDGETS half of the bench: one page per widget, and a states page.

A widget page shows the widget in each panel style the layouts put it in, and
at two sizes: its main form large on the left, and down the right the same form
small, then the other forms the layouts use (Jira's columnar catalogue, the
pull requests as right-facing pills, the moon between brackets). That is the
question no single layout answers: how does this widget take a narrower pane,
or a different frame?

All data comes from :mod:`dashboard.bench.samples`, so nothing fetches.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..geometry import Rect
from ..layouts import BRACKET_CHROME_ROWS, Placement, _rail_for
from ..palette import GOLD, LILAC, ORANGE, PERIWINKLE, SAGE, SKY, Color
from ..segments import PanelStyle, UprightSeam
from ..sources import cache
from ..widgets import JiraWidget, Widget
from . import WIDGETS, BenchPage
from . import samples


@dataclass(frozen=True)
class Variant:
    """One way a layout presents the widget."""

    #: Panel title, saying which form this is.
    title: str
    options: Dict[str, Any] = field(default_factory=dict)
    style: PanelStyle = PanelStyle.BRACKET
    facing: str = "left"
    color: Optional[Color] = None
    seam: Any = None


class WidgetPage(BenchPage):
    """A widget's main form large, then a small copy and its other forms."""

    group = WIDGETS
    frame_color = GOLD
    #: The samples registry name.
    sample = ""
    #: The main form first; it is drawn large, then again small.
    variants: Sequence[Variant] = ()

    #: Content rows a right-hand panel needs, beyond its chrome, to be worth
    #: drawing. A variant that would get fewer is left out.
    MINIMUM_CONTENT_ROWS = 4

    def __init__(self) -> None:
        super().__init__()
        main = self.variants[0]
        self.large = samples.build(self.sample, title=main.title, **main.options)
        self.others: List[Tuple[Variant, Widget]] = [
            (variant, samples.build(self.sample, title=variant.title,
                                    **variant.options))
            for variant in (main,) + tuple(self.variants[1:])]
        self.widgets = [self.large] + [widget for _, widget in self.others]

    def place(self, content: Rect) -> List[Placement]:
        large, column = content.split_horizontal(0.6, 0.4, gap=3)
        placements = [self._placement(self.variants[0], self.large, large)]
        minimum = BRACKET_CHROME_ROWS + max(4, self.MINIMUM_CONTENT_ROWS)
        count = min(len(self.others), max(0, (column.height + 1) // (minimum + 1)))
        if count:
            rects = column.split_vertical(*([1.0] * count))
            for (variant, widget), rect in zip(self.others, rects):
                placements.append(self._placement(variant, widget, rect))
        return placements

    def _placement(self, variant: Variant, widget: Widget, rect: Rect) -> Placement:
        return Placement(widget, rect, style=variant.style, facing=variant.facing,
                         rail_width=_rail_for(rect), color=variant.color,
                         seam=variant.seam)


def widget_page(name: str, display_name: str, rail_name: str, sample: str,
                variants: Sequence[Variant], description: str,
                minimum_content_rows: int = 4) -> type:
    return type("%sPage" % rail_name.title(), (WidgetPage,), {
        "name": name, "display_name": display_name, "rail_name": rail_name,
        "sample": sample, "variants": tuple(variants),
        "description": description,
        "MINIMUM_CONTENT_ROWS": minimum_content_rows,
    })


PAGES: List[type] = [
    widget_page("orrery", "ORRERY", "ORRERY", "orrery", (
        Variant("SOL SYSTEM", color=PERIWINKLE),
        Variant("FACING RIGHT", facing="right", color=PERIWINKLE),
        Variant("INNER PLANETS", {"inner_only": True}, color=SKY),
    ), "The orrery, its key, facing either way",
        # OrreryWidget draws nothing under 7 rows; a blank panel reads as a bug.
        minimum_content_rows=8),
    widget_page("sky", "SKY", "SKY", "sky", (
        Variant("SKY", color=SKY),
        Variant("VISIBLE ONLY", {"visible_only": True}, color=SKY),
        Variant("BODIES", {"include_minor_planets": True}, color=SKY),
    ), "Bodies from the ground; visible-only and minor-planet forms"),
    widget_page("moon", "MOON", "MOON", "moon", (
        Variant("LUNA", color=LILAC),
        Variant("BRACKETED", style=PanelStyle.BRACKET_FRAME_UPRIGHT,
                color=ORANGE, seam=UprightSeam.LOWER_ONE_EIGHTH),
        Variant("STACKED", {"framed": False}, color=LILAC),
    ), "The moon frame and readouts; between brackets; stacked"),
    widget_page("sol", "SOL", "SOL", "sol", (
        Variant("SOL", color=GOLD),
        Variant("STACKED", {"framed": False}, color=GOLD),
    ), "The solar disc and space weather; stacked"),
    widget_page("jira", "WORK ITEMS", "WORK", "jira", (
        Variant("WORK ITEMS", color=GOLD),
        Variant("ACTIVE WORK", {"columnar": True}, color=GOLD),
        Variant("WORK QUEUE", style=PanelStyle.HEADER, color=GOLD),
    ), "Work items as chips, as a columnar catalogue, under a header"),
    widget_page("pull-requests", "PULL REQUESTS", "REVIEW", "pull-requests", (
        Variant("PULL REQUESTS", color=LILAC),
        Variant("AS PILLS", {"pill_style": True}, facing="right", color=LILAC),
        Variant("UNDER A HEADER", style=PanelStyle.HEADER, color=LILAC),
    ), "Pull requests as chip rows, as right-facing pills, under a header"),
    widget_page("stardate", "STARDATE", "CLOCK", "stardate", (
        Variant("CHRONOMETER", {"pixel_width": 3}, color=ORANGE),
        Variant("STANDARD", color=ORANGE),
    ), "The clock at viewscreen size and standard size"),
    widget_page("telemetry", "TELEMETRY", "METERS", "telemetry", (
        Variant("TELEMETRY", color=SAGE),
    ), "Load, memory, disk and battery meters"),
]


# -- states --------------------------------------------------------------------


def _stale(widget: JiraWidget, hours: float = 3.0) -> JiraWidget:
    """The same data, as if it came from a cache ``hours`` old."""
    queue = widget.queue
    if queue is not None:
        widget.queue = type(queue)(
            items=queue.items, jql=queue.jql, live=False,
            cached=cache.CachedValue(payload=None,
                                     fetched_at=time.time() - hours * 3600))
    return widget


def _offline(widget: JiraWidget) -> JiraWidget:
    """A refresh that raised: the pane keeps its data and says OFFLINE."""
    widget._error = "acli: command not found"
    return widget


def _acquiring(widget: JiraWidget) -> JiraWidget:
    """No data yet, and the first fetch never lands."""
    widget.queue = None
    widget._has_data = False
    return widget


class StatesPage(BenchPage):
    """One widget in each data state: live, stale, offline, acquiring."""

    name = "states"
    display_name = "STATES"
    rail_name = "STATES"
    description = "The work-items pane live, stale, offline and acquiring"
    group = WIDGETS
    frame_color = GOLD

    #: (pane title, state). The titles are short on purpose: a panel title
    #: wins its bar's width over chips, and the chip is what this page shows.
    #: Titled "ACQUIRING", the acquiring pane lost its ACQUIRING chip.
    STATES = (("LIVE", lambda widget: widget),
              ("STALE", _stale),
              ("DOWN", _offline),
              ("NEW", _acquiring))

    def __init__(self) -> None:
        super().__init__()
        self.panes = [(label, change(samples.build("jira", title=label)))
                      for label, change in self.STATES]
        self.widgets = [widget for _, widget in self.panes]

    def place(self, content: Rect) -> List[Placement]:
        if content.width >= 160:
            rects = content.split_horizontal(1.0, 1.0, 1.0, 1.0, gap=2)
        else:
            top, bottom = content.split_vertical(0.5, 0.5)
            rects = (top.split_horizontal(0.5, 0.5, gap=3)
                     + bottom.split_horizontal(0.5, 0.5, gap=3))
        # Periwinkle, not the page's gold: the ACQUIRING chip is gold, and on a
        # gold bar it disappears.
        return [Placement(widget, rect, rail_width=_rail_for(rect),
                          color=PERIWINKLE)
                for (_, widget), rect in zip(self.panes, rects)]


PAGES.append(StatesPage)
