"""The SHAPES half of the bench: frames, seams, pills, joins, data, type.

Each page shows one family of the shape vocabulary, at the size the screen
gives it. The drawing that used to live in ``dashboard/tools/*_demo.py`` is
here now, inside a bench frame, so a shape is seen with real chrome around it.
"""
from __future__ import annotations

from typing import List, Set

from .. import labels
from ..geometry import Rect
from ..interaction import on_click
from ..layouts import Placement, _rail_for
from ..palette import (DIM_VIOLET, GOLD, LILAC, ORANGE, PERIWINKLE, SAGE, SKY,
                       TEXT, accent)
from ..segments import (Chip, ChipStyle, LyingSeam, Painter, Panel, PanelStyle,
                        Pill, RailBlock, UprightSeam, draw_bracket,
                        draw_lying_bracket, draw_meter, draw_pill,
                        draw_pill_grid, draw_rail, draw_sparkline)
from ..widgets import OrreryWidget, PlaceholderWidget, WidgetChrome
from ..widgets.pill_cluster import CODE_NUMBERS
from . import SHAPES, BenchPage
from .parts import Bench, DrawingPart, ImagePart, TextPart, caption

#: The gallery's segment proportions, for brackets drawn without a layout.
BRACKET_BLOCKS = tuple(RailBlock(weight=weight) for weight in (3, 1, 5, 1.5))


class ShapesPage(BenchPage):
    group = SHAPES
    frame_color = PERIWINKLE


# -- frames ------------------------------------------------------------------


class FramesPage(ShapesPage):
    """The two frame families: C-brackets that face each other, and bracket
    frames, upright and lying, around a picture."""

    name = "frames"
    display_name = "FRAMES"
    rail_name = "FRAMES"
    description = "C-bracket panels facing each other; bracket frames round the moon"

    #: Wide enough for a four-letter rail word and its margin. _rail_for scales
    #: with the panel and comes out at three columns here, too narrow for any.
    RAIL_WIDTH = 6

    def __init__(self) -> None:
        super().__init__()
        self.left = TextPart(
            ("RAIL LEFT, CAPS RIGHT.", "EVERY LAYOUT USES THIS."),
            title="LEFT FACING", color=ORANGE,
            chips=(Chip("01-STANDARD", GOLD, ChipStyle.COLOR),))
        self.right = TextPart(
            ("THE MIRROR: RAIL RIGHT,", "CAPS LEFT. SAME ASSETS."),
            title="RIGHT FACING", color=PERIWINKLE,
            chips=(Chip("02-MIRRORED", LILAC, ChipStyle.COLOR),))
        self.upright = ImagePart(title="UPRIGHT")
        self.lying = ImagePart(title="LYING")
        self.widgets = [self.left, self.right, self.upright, self.lying]

    def place(self, content: Rect) -> List[Placement]:
        upper, lower = content.split_vertical(0.5, 0.5)
        left, right = upper.split_horizontal(0.5, 0.5, gap=3)
        upright, lying = lower.split_horizontal(0.5, 0.5)
        return [
            Placement(self.left, left, facing="left",
                      rail_width=self.RAIL_WIDTH,
                      rail_blocks=(RailBlock("SCAN", PERIWINKLE, 2.0),
                                   RailBlock("NAV", GOLD, 1.0))),
            Placement(self.right, right, facing="right",
                      rail_width=self.RAIL_WIDTH,
                      rail_blocks=(RailBlock("HELM", ORANGE, 1.6),
                                   RailBlock("OPS", LILAC, 1.0))),
            Placement(self.upright, upright,
                      style=PanelStyle.BRACKET_FRAME_UPRIGHT, color=ORANGE,
                      seam=UprightSeam.LOWER_ONE_EIGHTH),
            Placement(self.lying, lying,
                      style=PanelStyle.BRACKET_FRAME_LYING, color=ORANGE,
                      seam=LyingSeam.LEFT_ONE_EIGHTH),
        ]


# -- seams -------------------------------------------------------------------


def _seam_label(seam) -> str:
    return "%04X %s" % (ord(seam.value), seam.value)


def draw_upright_seams(painter: Painter, area: Rect) -> None:
    """One upright bracket per seam glyph, side by side, labelled beneath."""
    area = caption(painter, area, "UPRIGHT SEAMS  U+2580..U+2588")
    stem, stub = 2, 2
    width = stem + stub
    seams = list(UprightSeam)
    pitch = max(width + 2, 5)
    x = area.x + max(0, (area.width - pitch * len(seams)) // 2)
    for index, seam in enumerate(seams):
        left = x + index * pitch
        if left + width > area.right or area.height < 5:
            break
        draw_bracket(painter, Rect(left, area.y, width, area.height - 2),
                     ORANGE, BRACKET_BLOCKS, facing="left", stem_columns=stem,
                     stub_columns=stub, seam=seam)
        painter.canvas.text(left, area.bottom - 2, seam.value, foreground=TEXT)
        painter.canvas.text(left, area.bottom - 1, "%04X" % ord(seam.value),
                            foreground=TEXT)


def draw_lying_seams(painter: Painter, area: Rect) -> None:
    """One lying bracket per seam glyph, in as many columns as it takes."""
    area = caption(painter, area, "LYING SEAMS  U+2588..U+2590")
    seams = list(LyingSeam)
    per_column = max(1, area.height // 4)
    count = -(-len(seams) // per_column)
    count = max(1, min(count, area.width // 24))
    columns = area.split_horizontal(*([1.0] * count), gap=2)
    for index, seam in enumerate(seams):
        column_index, row = divmod(index, per_column)
        if column_index >= len(columns):
            break
        column = columns[column_index]
        y = area.y + row * 4
        # The name only when it fits whole: a clipped name reads worse than
        # the code point alone, which is the part that identifies the glyph.
        label = "%s %s" % (_seam_label(seam), seam.name)
        if len(label) > column.width:
            label = _seam_label(seam)
        painter.canvas.text(column.x, y, label, foreground=TEXT,
                            max_width=column.width)
        draw_lying_bracket(painter, Rect(column.x, y + 1, column.width, 2),
                           ORANGE, BRACKET_BLOCKS, side="top", stub_columns=2,
                           seam=seam)


class SeamsPage(ShapesPage):
    """Every block-element seam a bracket can take, upright and lying."""

    name = "seams"
    display_name = "SEAMS"
    rail_name = "SEAMS"
    description = "Every block-element seam, upright and lying"

    def __init__(self) -> None:
        super().__init__()
        self.upright = DrawingPart(draw_upright_seams)
        self.lying = DrawingPart(draw_lying_seams)
        self.widgets = [self.upright, self.lying]

    def place(self, content: Rect) -> List[Placement]:
        upper, lower = content.split_vertical(0.45, 0.55, gap=1)
        return [Placement(self.upright, upper, style=PanelStyle.PLAIN),
                Placement(self.lying, lower, style=PanelStyle.PLAIN)]


# -- pills -------------------------------------------------------------------


class PillGrids(Bench):
    """The same pills as grids of four, three and two columns, clickable."""

    LABELS = CODE_NUMBERS[:12]

    def __init__(self) -> None:
        super().__init__()
        self.lit: Set[str] = set()
        self.last = ""

    def toggle(self, label: str) -> None:
        self.lit ^= {label}
        self.last = label

    def render(self, painter: Painter, rect: Rect) -> None:
        rect = caption(painter, rect, "LAST CLICK  %s   LIT  %d"
                       % (self.last or "NONE", len(self.lit)), ORANGE)
        pills = [Pill(label, ORANGE if label in self.lit else accent(index),
                      on_click(lambda label=label: self.toggle(label)))
                 for index, label in enumerate(self.LABELS)]
        for section, columns in zip(rect.split_vertical(1.0, 1.0, 1.0, gap=1),
                                    (4, 3, 2)):
            if section.height < 2:
                continue
            grid = caption(painter, section, "%d COLUMNS" % columns)
            drawn = draw_pill_grid(painter, grid, pills, columns,
                                   label_blocks=True)
            painter.canvas.text_right(section.right, section.y, "%d OF %d"
                                      % (drawn, len(pills)), foreground=TEXT)


def draw_pill_column(painter: Painter, rect: Rect) -> None:
    """One-row pills in a column: the readout-row form, capped both ends."""
    rect = caption(painter, rect, "ONE ROW")
    for index, (label, color) in enumerate((
            ("14 SENSORS", GOLD), ("07 COMMS", LILAC), ("22 ROUTING", SKY),
            ("03 ALERT", ORANGE), ("19 DEFLECTOR", SAGE))):
        y = rect.y + index * 2
        if y >= rect.bottom:
            break
        draw_pill(painter, rect.x, y, min(24, rect.width), color, rows=1,
                  label=label)


class PillsPage(ShapesPage):
    """Free pill clusters (B2) and one-row pills. Click a pill to light it."""

    name = "pills"
    display_name = "PILLS"
    rail_name = "PILLS"
    description = "Pill clusters of four, three and two columns; one-row pills"

    def __init__(self) -> None:
        super().__init__()
        self.grids = PillGrids()
        self.column = DrawingPart(draw_pill_column)
        self.widgets = [self.grids, self.column]

    def place(self, content: Rect) -> List[Placement]:
        grids, column = content.split_horizontal(0.72, 0.28, gap=3)
        return [Placement(self.grids, grids, style=PanelStyle.PLAIN),
                Placement(self.column, column, style=PanelStyle.PLAIN)]


# -- joins -------------------------------------------------------------------


class GuidedOrrery(OrreryWidget):
    """The orrery with a GUIDES chip that overlays its alignment checks.

    The key is centred on the plot's midline. The guides draw the box
    ``key_bounds`` reports and a rule through the sun, so the claim can be
    checked by eye. Box-drawing glyphs are not LCARS and never ship; they exist
    only here.
    """

    def __init__(self, title: str = "") -> None:
        super().__init__(title=title)
        self.guides = False

    def toggle_guides(self) -> None:
        self.guides = not self.guides

    def chrome(self) -> WidgetChrome:
        chrome = super().chrome()
        chip = Chip("GUIDES", ORANGE if self.guides else DIM_VIOLET,
                    ChipStyle.COLOR, action=on_click(self.toggle_guides))
        return WidgetChrome(title=chrome.title, color=chrome.color,
                            chips=tuple(chrome.chips) + (chip,))

    def render(self, painter: Painter, rect: Rect) -> None:
        super().render(painter, rect)
        if self.guides and self.positions:
            box = self.key_bounds(rect)
            if box:
                draw_guides(painter, box, rect)


def draw_guides(painter: Painter, key_box: Rect, plot: Rect) -> None:
    """The key's box, its midline, and a rule down from the sun."""
    canvas = painter.canvas
    centre = plot.x + plot.width // 2
    for y in range(plot.y, key_box.y - 1):
        canvas.put(centre, y, "\u2502", foreground=SAGE)
    for x in range(key_box.x, key_box.right):
        canvas.put(x, key_box.y - 1, "\u2500", foreground=DIM_VIOLET)
        canvas.put(x, key_box.bottom, "\u2500", foreground=DIM_VIOLET)
    for y in range(key_box.y - 1, key_box.bottom + 1):
        canvas.put(key_box.x - 1, y, "\u2502", foreground=DIM_VIOLET)
        canvas.put(key_box.right, y, "\u2502", foreground=DIM_VIOLET)
    key_centre = key_box.x + key_box.width // 2
    for y in range(key_box.y - 1, key_box.bottom + 1):
        canvas.put(key_centre, y, "\u2502", foreground=SAGE)


class JoinsPage(ShapesPage):
    """Ways two readouts share a frame. Today: a plot and its key in one panel,
    with only space between them; click GUIDES to check the key is centred.
    Next: the sweep (E1) and the wrist (C3)."""

    name = "joins"
    display_name = "JOINS"
    rail_name = "JOINS"
    description = "Two readouts in one panel; sweep and wrist to come"

    def __init__(self) -> None:
        super().__init__()
        self.orrery = GuidedOrrery(title="PLOT AND KEY")
        self.sweep = PlaceholderWidget("E1 sweep", "lcarcat-vu6")
        self.wrist = PlaceholderWidget("C3 wrist", "lcarcat-2cc.9.3")
        self.widgets = [self.orrery, self.sweep, self.wrist]

    def place(self, content: Rect) -> List[Placement]:
        split, pending = content.split_horizontal(0.62, 0.38, gap=3)
        sweep, wrist = pending.split_vertical(0.5, 0.5)
        return [
            Placement(self.orrery, split, rail_width=_rail_for(split),
                      rail_blocks=(RailBlock("PLOT", weight=2.6),
                                   RailBlock("KEY", weight=1.0))),
            Placement(self.sweep, sweep, style=PanelStyle.PLAIN),
            Placement(self.wrist, wrist, style=PanelStyle.PLAIN),
        ]


# -- data --------------------------------------------------------------------

#: A fixed series for the sparkline, so the page draws the same every run.
SPARK_SERIES = (3, 4, 4, 6, 5, 7, 9, 8, 6, 5, 6, 8, 11, 10, 7, 6, 5, 4, 6, 7,
                9, 12, 13, 11, 9, 8, 7, 7, 8, 10)


def draw_data_samples(painter: Painter, rect: Rect) -> None:
    """The quantized meter at five fills, and a sparkline."""
    canvas = painter.canvas
    label_width = 10
    meter_x = rect.x + label_width
    meter_width = max(0, rect.width - label_width - 6)
    y = rect.y
    for fraction, color in ((0.0, SAGE), (0.25, SAGE), (0.5, GOLD),
                            (0.75, ORANGE), (1.0, ORANGE)):
        if y >= rect.bottom:
            return
        canvas.text(rect.x, y, "METER %3d%%" % round(fraction * 100),
                    foreground=TEXT)
        draw_meter(painter, meter_x + 1, y, meter_width, fraction, color,
                   empty_color=DIM_VIOLET)
        y += 2
    if y < rect.bottom:
        canvas.text(rect.x, y, "SPARKLINE", foreground=TEXT)
        draw_sparkline(painter, meter_x + 1, y, meter_width, SPARK_SERIES, SKY)


class DataPage(ShapesPage):
    """Readout shapes: the quantized meter and sparkline today, with places held
    for the progress pill (F1), segmented bar (C2) and data cascade (G1)."""

    name = "data"
    display_name = "DATA"
    rail_name = "DATA"
    description = "Meters and sparkline; progress pill, segmented bar, cascade to come"

    def __init__(self) -> None:
        super().__init__()
        self.samples = DrawingPart(draw_data_samples, title="METERS",
                                   color=GOLD)
        self.progress = PlaceholderWidget("F1 progress pill", "lcarcat-cjf")
        self.segmented = PlaceholderWidget("C2 segmented bar", "lcarcat-2cc.9.2")
        self.cascade = PlaceholderWidget("G1 data cascade", "lcarcat-42a")
        self.widgets = [self.samples, self.progress, self.segmented,
                        self.cascade]

    def place(self, content: Rect) -> List[Placement]:
        samples, pending = content.split_horizontal(0.55, 0.45, gap=3)
        progress, segmented, cascade = pending.split_vertical(1.0, 1.0, 1.0)
        return [
            Placement(self.samples, samples, style=PanelStyle.HEADER,
                      color=GOLD),
            Placement(self.progress, progress, style=PanelStyle.PLAIN),
            Placement(self.segmented, segmented, style=PanelStyle.PLAIN),
            Placement(self.cascade, cascade, style=PanelStyle.PLAIN),
        ]


# -- type --------------------------------------------------------------------

#: Names long enough to need the short forms, for the naming ladder.
LADDER_NAMES = ("STELLAR CARTOGRAPHY", "OPERATIONS", "ASTROMETRICS",
                "PULL REQUESTS")


def draw_titles(painter: Painter, rect: Rect) -> None:
    """A bar title in block letters, the same in one row, and both chip styles."""
    upper, lower = rect.split_vertical(0.5, 0.5, gap=1)
    Panel(rect=upper, title="BLOCK LETTERS", color=ORANGE,
          style=PanelStyle.HEADER, title_blocks=True,
          chips=(Chip("COLOR CHIP", GOLD, ChipStyle.COLOR),
                 Chip("07-COUNT", SKY, ChipStyle.COLOR))).draw(painter)
    Panel(rect=lower, title="ONE ROW TITLE", color=LILAC,
          style=PanelStyle.HEADER, title_blocks=False,
          chips=(Chip("COLOR CHIP", SAGE, ChipStyle.COLOR),)).draw(painter)


def draw_rail_sample(painter: Painter, rect: Rect) -> None:
    """Rail blocks at different weights, labelled, as the outer frame uses them."""
    rect = caption(painter, rect, "RAIL")
    draw_rail(painter, Rect(rect.x, rect.y, min(10, rect.width), rect.height),
              PERIWINKLE, (RailBlock("SENSORS", weight=2.0),
                           RailBlock("COMMS", weight=1.4),
                           RailBlock("NAV", weight=1.8),
                           RailBlock("LIBRARY", weight=2.4)))


def draw_ladder(painter: Painter, rect: Rect) -> None:
    """Each name's ladder of forms, widest first: the order labels.fit tries."""
    rect = caption(painter, rect, "SHORT AND LONG NAMES  (labels.ladder)")
    y = rect.y
    for name in LADDER_NAMES:
        if y >= rect.bottom:
            return
        painter.canvas.text(rect.x, y, "  >  ".join(labels.ladder(name)),
                            foreground=TEXT, max_width=rect.width)
        y += 1


class TypePage(ShapesPage):
    """Lettering: block-letter and one-row bar titles, chips, rail labels, and
    the ladder of short forms a label falls back through."""

    name = "type"
    display_name = "TYPE"
    rail_name = "TYPE"
    description = "Bar titles, chips, rail labels, short and long names"

    def __init__(self) -> None:
        super().__init__()
        self.titles = DrawingPart(draw_titles)
        self.rail = DrawingPart(draw_rail_sample)
        self.ladder = DrawingPart(draw_ladder)
        self.widgets = [self.titles, self.rail, self.ladder]

    def place(self, content: Rect) -> List[Placement]:
        titles, lower = content.split_vertical(0.5, 0.5, gap=1)
        rail, ladder = lower.split_horizontal(0.2, 0.8, gap=3)
        return [Placement(self.titles, titles, style=PanelStyle.PLAIN),
                Placement(self.rail, rail, style=PanelStyle.PLAIN),
                Placement(self.ladder, ladder, style=PanelStyle.PLAIN)]


PAGES = (FramesPage, SeamsPage, PillsPage, JoinsPage, DataPage, TypePage)
