"""The SHAPES half of the bench: frames, seams, pills, columns, joins, data, type.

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
from ..palette import (DIM_VIOLET, GOLD, LILAC, ORANGE, PERIWINKLE,
                       SAGE, SKY, TEXT, accent)
from ..segments import (Chip, ChipStyle, ColumnForm, LyingSeam, Painter,
                        Panel, PanelStyle, Pill, RailBlock, Segment,
                        UprightSeam,
                        draw_bracket, draw_button_column, draw_lying_bracket,
                        draw_meter, draw_pill, draw_pill_grid,
                        draw_progress_pill, draw_rail, draw_sparkline)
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
    description = "Segmented C-bracket panels facing each other; bracket frames round the moon"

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
            # Both headers segmented (C2), on the default quarter seam: the
            # run starts at each elbow, so the mirror runs it leftward.
            Placement(self.left, left, facing="left",
                      rail_width=self.RAIL_WIDTH, segments=SEGMENTS,
                      rail_blocks=(RailBlock("SCAN", PERIWINKLE, 2.0),
                                   RailBlock("NAV", GOLD, 1.0))),
            Placement(self.right, right, facing="right",
                      rail_width=self.RAIL_WIDTH, segments=SEGMENTS,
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


#: The gallery's C2 run, outward from the elbow: the frame colour carried on
#: from the elbow, then three accents, the last a sliver.
SEGMENTS = (Segment(6), Segment(3, LILAC), Segment(8, GOLD), Segment(2, SKY))

#: One sample bar per row of this table: facing, seam, and its caption. The
#: default quarter seam is the panel's own header, so it is not repeated here.
SEGMENT_SAMPLES = (
    ("right", LyingSeam.LEFT_HALF, "HALF SEAM"),
    ("left", LyingSeam.FULL, "FULL SEAM"),
)
#: Each sample's elbow is three rows, then a blank row, so one elbow's stem
#: never meets the next bar's cap.
SEGMENT_SAMPLE_PITCH = 4
#: The segmented section: a caption row and every sample, the last without
#: its blank row.
SEGMENTED_ROWS = 1 + SEGMENT_SAMPLE_PITCH * len(SEGMENT_SAMPLES) - 1


def draw_segmented_seams(painter: Painter, rect: Rect) -> None:
    """Segmented header bars (C2), one per seam, each with its title at the
    cap end; as many as the rect has rows for."""
    rect = caption(painter, rect, "SEGMENTED BAR SEAMS  (1/4 IS ON FRAMES)")
    y = rect.y
    for facing, seam, label in SEGMENT_SAMPLES:
        if y + 3 > rect.bottom:
            return
        # Four rows is the least a Panel draws in; a header-only panel paints
        # only the first three.
        Panel(rect=Rect(rect.x, y, rect.width, 4), title=label,
              color=PERIWINKLE, style=PanelStyle.HEADER, facing=facing,
              rail_width=1, segments=SEGMENTS, seam=seam).draw(painter)
        y += SEGMENT_SAMPLE_PITCH


class SeamsPage(ShapesPage):
    """Every block-element seam a bracket can take, upright and lying, and
    the seams of a segmented bar (C2)."""

    name = "seams"
    display_name = "SEAMS"
    rail_name = "SEAMS"
    description = "Every block-element seam, upright and lying; segmented bar seams"

    def __init__(self) -> None:
        super().__init__()
        self.upright = DrawingPart(draw_upright_seams)
        self.lying = DrawingPart(draw_lying_seams)
        self.segmented = DrawingPart(draw_segmented_seams)
        self.widgets = [self.upright, self.lying, self.segmented]

    def place(self, content: Rect) -> List[Placement]:
        # The segmented bars take the rows they need at the foot; the brackets
        # share the rest as before.
        rows = min(SEGMENTED_ROWS, content.height)
        brackets = Rect(content.x, content.y, content.width,
                        max(0, content.height - rows - 1))
        segmented = Rect(content.x, content.bottom - rows, content.width, rows)
        upper, lower = brackets.split_vertical(0.45, 0.55, gap=1)
        return [Placement(self.upright, upper, style=PanelStyle.PLAIN),
                Placement(self.lying, lower, style=PanelStyle.PLAIN),
                Placement(self.segmented, segmented, style=PanelStyle.PLAIN)]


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


# -- columns ----------------------------------------------------------------

#: The gallery's labels (section A). The weighted column's labels carry its
#: weights, so a block's height can be checked against the number on it.
BLOCK_LABELS = (("01-4471", 1), ("02-1138", 1), ("03-2290", 1), ("04-7706", 1),
                ("05-0042", 1), ("06-3315", 1), ("07-9921", 1), ("08-5160", 1),
                ("09-2807", 1), ("10-6634", 1), ("11-0419", 1))
#: Short enough for three-row block letters in the A2 column's width.
PILL_LABELS = (("SENSORS", 1), ("COMMS", 1), ("NAV", 1), ("OPS", 1),
               ("LIBRARY", 1), ("WARP", 1), ("HELM", 1))
HALF_PILL_LABELS = (("MAIN", 1), ("AUX", 1), ("WARP", 1), ("IMPULSE", 1),
                    ("THRUST", 1), ("RCS", 1), ("TRIM", 1), ("DOCK", 1),
                    ("NAV", 1), ("SHIELD", 1), ("TRACTOR", 1))
WEIGHTED_LABELS = (("JIRA 12", 12), ("", 3), ("PRS 7", 7), ("", 3),
                   ("ALERTS 5", 5))

#: Each sample: caption, form, labels, width, and options. Every form is
#: shown on its defaults: blocks and weighted blocks butted with a seam at the
#: top of each block, three-row pills in block letters, half-pills butted.
COLUMN_SAMPLES = (
    ("A1 BLOCKS", ColumnForm.BLOCKS, BLOCK_LABELS, 12, {}),
    # SENSORS is 20 columns in three-row letters at 19x38-pixel cells and 22
    # at the capture harness's 12x26, between two 3-column caps.
    ("A2 PILLS", ColumnForm.PILLS, PILL_LABELS, 28, {}),
    ("A3 HALF-PILLS", ColumnForm.HALF_PILLS, HALF_PILL_LABELS, 14, {}),
    ("A4 WEIGHTED", ColumnForm.WEIGHTED, WEIGHTED_LABELS, 14, {}),
)


class ButtonColumns(Bench):
    """The button column forms side by side. Clicking a block lights it.

    Fixed-height forms drop what does not fit whole, so a short screen shows
    fewer blocks; the caption under each says how many of how many.
    """

    def __init__(self) -> None:
        super().__init__()
        self.lit: Set[str] = set()
        self.last = ""

    def toggle(self, key: str) -> None:
        self.lit ^= {key}
        self.last = key.split("/", 1)[1] or key.split("/", 1)[0]

    def render(self, painter: Painter, rect: Rect) -> None:
        rect = caption(painter, rect, "LAST CLICK  %s   LIT  %d"
                       % (self.last or "NONE", len(self.lit)), ORANGE)
        # Sections share the width in proportion to the columns they hold, so
        # the spare width falls between columns rather than inside them.
        sections = rect.split_horizontal(
            *(float(sample[3]) for sample in COLUMN_SAMPLES), gap=2)
        for section, (title, form, samples, width, options) in zip(
                sections, COLUMN_SAMPLES):
            if section.height < 4:
                continue
            area = caption(painter, section, title)
            width = min(width, area.width)
            column = Rect(area.x, area.y, width, area.height - 1)
            blocks = []
            for index, (label, weight) in enumerate(samples):
                key = "%s/%s" % (title, label or index)
                blocks.append(RailBlock(
                    label, ORANGE if key in self.lit else None, weight,
                    action=on_click(lambda key=key: self.toggle(key))))
            drawn = draw_button_column(painter, column, blocks, form,
                                       color=PERIWINKLE, **options)
            painter.canvas.text(area.x, area.bottom - 1, "%d OF %d"
                                % (drawn, len(blocks)), foreground=TEXT,
                                max_width=area.width)


class ColumnsPage(ShapesPage):
    """Button columns (A1-A4): blocks, pills, half-pills on a spine, and
    weighted blocks ending in a foot. Click a block to light it."""

    name = "columns"
    display_name = "COLUMNS"
    rail_name = "COLUMNS"
    description = "Button columns: blocks, pills, half-pills, weighted with a foot"

    def __init__(self) -> None:
        super().__init__()
        self.columns = ButtonColumns()
        self.widgets = [self.columns]

    def place(self, content: Rect) -> List[Placement]:
        return [Placement(self.columns, content, style=PanelStyle.PLAIN)]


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


#: The progress pill (lcarcat-cjf) on its defaults, chosen by Seth 2026-12-16:
#: the round end on a dim track. A row per fill; 5% is below the cap pair at
#: every bench width, so it shows the cap pair alone, as 0% does.
PROGRESS_FILLS = (0.0, 0.05, 0.25, 0.5, 0.75, 1.0)
#: A colour per row, none repeated. Examples only: the caller picks the colour.
PROGRESS_COLORS = (PERIWINKLE, GOLD, LILAC, SKY, SAGE, ORANGE)


def draw_progress_samples(painter: Painter, rect: Rect) -> None:
    """The progress pill at six fills, two rows tall a row apart."""
    canvas = painter.canvas
    label_width = 5
    y = rect.y
    for fraction, color in zip(PROGRESS_FILLS, PROGRESS_COLORS):
        if y + 2 > rect.bottom:
            return
        canvas.text(rect.x, y + 1, "%3d%%" % round(fraction * 100),
                    foreground=TEXT)
        draw_progress_pill(painter, rect.x + label_width, y,
                           rect.width - label_width, fraction, color)
        y += 3


class DataPage(ShapesPage):
    """Readout shapes: the quantized meter and sparkline, the progress pill
    (F1), and a place held for the data cascade (G1)."""

    name = "data"
    display_name = "DATA"
    rail_name = "DATA"
    description = "Meters, sparkline, progress pills; cascade to come"

    def __init__(self) -> None:
        super().__init__()
        self.samples = DrawingPart(draw_data_samples, title="METERS",
                                   color=GOLD)
        self.progress = DrawingPart(draw_progress_samples,
                                    title="PROGRESS PILLS", color=SAGE)
        self.cascade = PlaceholderWidget("G1 data cascade", "lcarcat-42a")
        self.widgets = [self.samples, self.progress, self.cascade]

    def place(self, content: Rect) -> List[Placement]:
        left, progress = content.split_horizontal(0.45, 0.55, gap=3)
        samples, cascade = left.split_vertical(0.6, 0.4)
        return [
            Placement(self.samples, samples, style=PanelStyle.HEADER,
                      color=GOLD),
            Placement(self.progress, progress, style=PanelStyle.HEADER,
                      color=SAGE),
            # Its own header is segmented too, as a layout's frame would be.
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


PAGES = (FramesPage, SeamsPage, PillsPage, ColumnsPage, JoinsPage, DataPage,
         TypePage)
