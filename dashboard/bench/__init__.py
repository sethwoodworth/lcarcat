"""The bench: one page per shape and per widget, on fixture data.

``dashboard/run.sh --bench`` opens the index; ``--bench PAGE`` opens one page.
A page is a :class:`~dashboard.layouts.Layout` like any other, drawn by the same
loop, so what the bench shows is exactly what a layout would draw. What differs
is the data and the navigation:

* **Fixture data only.** No page touches the network, so the bench starts at
  once and draws the same thing every run. That is what makes visual-inspector
  captures at 80x24, 120x40 and 181x57 comparable from one run to the next.
* **Its own navigation.** The rail lists the index and the pages of the
  current page's group, not the dashboard's layouts. The index itself is a pill
  cluster, one pill per page, in two groups: SHAPES and WIDGETS.

A page still to be built is registered as a :func:`planned` page, a placeholder
naming the bead that will build it, so the index shows the whole bench from the
start. Building the page means replacing its ``planned(...)`` entry with a class.
"""
from __future__ import annotations

from typing import Callable, Dict, List, Mapping, Sequence, Type

from ..geometry import Rect
from ..layouts import Layout, Placement
from ..palette import GOLD, ORANGE, PERIWINKLE, Color
from ..segments import PanelStyle, RailBlock
from ..widgets import PillClusterWidget, PlaceholderWidget

INDEX = "index"
SHAPES = "SHAPES"
WIDGETS = "WIDGETS"

#: Group -> frame colour, so a page's group shows before its title is read.
GROUP_COLORS: Dict[str, Color] = {SHAPES: PERIWINKLE, WIDGETS: GOLD}


class BenchPage(Layout):
    """A bench page. Navigates within the bench, never to the layouts."""

    #: SHAPES or WIDGETS; the index puts the page's pill in that group.
    group = ""

    @property
    def frame_title(self) -> str:
        return "BENCH %s" % self.display_name

    def navigation_registry(self) -> Mapping[str, Callable[[], Layout]]:
        return PAGES

    def navigation_names(self) -> List[str]:
        return [INDEX] + [name for name in names()
                          if PAGES[name].group == self.group and name != INDEX]

    def decorative_rail_blocks(self) -> Sequence[RailBlock]:
        # Without input (live preview, captures) the rail still says where this
        # page sits: the same blocks, none of them clickable.
        return self.navigation_blocks()


class IndexPage(BenchPage):
    """Every bench page as a pill, SHAPES above WIDGETS. Clicking one opens it."""

    name = INDEX
    display_name = "INDEX"
    rail_name = "INDEX"
    description = "Every bench page as a pill, grouped SHAPES and WIDGETS"
    frame_color = ORANGE

    #: Narrowest pill worth drawing.
    MINIMUM_PILL_WIDTH = 10
    #: Cells a pill needs beyond its label: a cap and a clear cell each side.
    PILL_LABEL_MARGIN = 4
    #: A HEADER panel's chrome: the two-row bar and the gap beneath it.
    HEADER_ROWS = 3
    #: Blank rows between the SHAPES group and the WIDGETS group.
    GROUP_GAP = 2

    def __init__(self) -> None:
        super().__init__()
        self.clusters: Dict[str, PillClusterWidget] = {}
        self._targets: Dict[str, str] = {}
        for group in (SHAPES, WIDGETS):
            pages = [name for name in names() if PAGES[name].group == group]
            labels = [PAGES[name].display_name for name in pages]
            self._targets.update(zip(labels, pages))
            self.clusters[group] = PillClusterWidget(
                labels=labels, title=group, color=GROUP_COLORS[group],
                on_select=self._open)
        self.widgets = list(self.clusters.values())

    def navigation_names(self) -> List[str]:
        return [INDEX]

    def _open(self, label: str) -> None:
        if self.on_navigate is not None:
            self.on_navigate(self._targets[label])

    def _fit_columns(self, cluster: PillClusterWidget, width: int) -> int:
        """As many columns as fit the longest label whole, then balanced.

        A menu pill that truncates its label ("PULL RE…") is a button nobody
        can read, so the widest label sets the pill width. Balancing then
        evens out the rows: nine pills at most seven across come out five and
        four, not seven and a lone two.
        """
        count = len(cluster.labels)
        pill = max(self.MINIMUM_PILL_WIDTH,
                   max(len(label) for label in cluster.labels)
                   + self.PILL_LABEL_MARGIN)
        widest = max(1, min(count, (width + 1) // (pill + 1)))
        rows = -(-count // widest)
        return -(-count // rows)

    def place(self, content: Rect) -> List[Placement]:
        # Each group gets the rows its grid needs and no more, stacked from the
        # top; spare height stays black at the bottom rather than opening gaps
        # inside a group, where it would read as a missing row of pills.
        placements = []
        remainder = content
        for group, cluster in self.clusters.items():
            cluster.columns = self._fit_columns(cluster, content.width)
            rect, remainder = remainder.take_top(
                self.HEADER_ROWS + cluster.rows_needed(), gap=self.GROUP_GAP)
            placements.append(Placement(cluster, rect, style=PanelStyle.HEADER,
                                        color=GROUP_COLORS[group]))
        return placements


def planned(name: str, display_name: str, rail_name: str, group: str,
            bead: str) -> Type[BenchPage]:
    """A page not built yet: a placeholder naming the bead that builds it."""

    def __init__(self) -> None:
        BenchPage.__init__(self)
        self.widgets = [PlaceholderWidget(display_name.lower(), bead)]

    def place(self, content: Rect) -> List[Placement]:
        return [Placement(self.widgets[0], content, style=PanelStyle.PLAIN)]

    return type("Planned%sPage" % name.title().replace("-", ""), (BenchPage,), {
        "name": name, "display_name": display_name, "rail_name": rail_name,
        "group": group, "frame_color": GROUP_COLORS[group],
        "description": "%s (planned, %s)" % (display_name.title(), bead),
        "__init__": __init__, "place": place,
    })


#: name -> page class, in index order within each group.
PAGES: Dict[str, Type[BenchPage]] = {INDEX: IndexPage}
for _spec in (
    ("frames", "FRAMES", "FRAMES", SHAPES, "lcarcat-nx5.2"),
    ("pills", "PILLS", "PILLS", SHAPES, "lcarcat-nx5.2"),
    ("joins", "JOINS", "JOINS", SHAPES, "lcarcat-nx5.2"),
    ("data", "DATA", "DATA", SHAPES, "lcarcat-nx5.2"),
    ("type", "TYPE", "TYPE", SHAPES, "lcarcat-nx5.2"),
    ("orrery", "ORRERY", "ORRERY", WIDGETS, "lcarcat-nx5.4"),
    ("sky", "SKY", "SKY", WIDGETS, "lcarcat-nx5.4"),
    ("moon", "MOON", "MOON", WIDGETS, "lcarcat-nx5.4"),
    ("sol", "SOL", "SOL", WIDGETS, "lcarcat-nx5.4"),
    ("jira", "WORK ITEMS", "WORK", WIDGETS, "lcarcat-nx5.4"),
    ("pull-requests", "PULL REQUESTS", "REVIEW", WIDGETS, "lcarcat-nx5.4"),
    ("stardate", "STARDATE", "CLOCK", WIDGETS, "lcarcat-nx5.4"),
    ("telemetry", "TELEMETRY", "METERS", WIDGETS, "lcarcat-nx5.4"),
    ("states", "STATES", "STATES", WIDGETS, "lcarcat-nx5.4"),
):
    PAGES[_spec[0]] = planned(*_spec)
del _spec


def build(name: str) -> BenchPage:
    try:
        return PAGES[name]()
    except KeyError:
        raise KeyError("unknown bench page %r; available: %s"
                       % (name, ", ".join(names())))


def names() -> List[str]:
    """Page names in index order -- registration order, not alphabetical."""
    return list(PAGES)
