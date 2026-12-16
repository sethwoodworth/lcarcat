"""Reusable LCARS segments.

Everything a widget needs to draw LCARS chrome, and nothing about what the
chrome contains. A segment takes a :class:`Painter`, a position, and its own
parameters; it never consults a widget, a layout, or a data source. That is what
makes the same elbow serve a Jira pane, an orrery, and the outer frame.

The vocabulary follows ``docs/lcars-design.md``:

``bar``     a horizontal accent band, two rows tall by convention
``elbow``   the rounded corner where a bar turns into a stem -- an image
``stem``    the vertical drop below an elbow; also called a rail when wide
``cap``     a half-round bar terminator -- an image
``chip``    a labeled segment sitting in a bar
``notch``   a black inset holding accent-colored text
``pill``    a segment capped on both ends

The design laws these functions enforce so callers cannot break them: bars meet
stems only through two-sided elbows (never a T or a + junction), caps appear only
where a bar terminates, and at least two bar-color columns precede every cap.
"""
from __future__ import annotations

import os

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Sequence, Tuple

from .assets import Asset, AssetLibrary
from .canvas import Canvas, text_width, truncate
from . import labels
from .geometry import Rect
from .images import ImageTransmitter
from .interaction import Click, Handler, HitMap, on_click
from .palette import CANVAS, DIM_VIOLET, TEXT, Color, accent

# A cap needs clear air before it or it reads as a blob stuck to the last chip.
PRE_CAP_COLUMNS = 2
# Colored chips are separated from their neighbours by explicit black columns.
CHIP_GAP = 1


class Painter:
    """Canvas, asset library and image transmitter bundled into one handle.

    Segments need all three -- cells to write, PNGs to generate, ids to reference
    them by -- and passing one object keeps their signatures about geometry.
    """

    def __init__(
        self,
        canvas: Canvas,
        assets: AssetLibrary,
        images: ImageTransmitter,
        hits: Optional[HitMap] = None,
        images_enabled: bool = True,
    ) -> None:
        self.canvas = canvas
        self.assets = assets
        self.images = images
        #: False when the caller will not emit the transmissions (--no-images,
        #: or a terminal without the graphics protocol). Placeholder cells are
        #: black, so anything that has a cell-drawn alternative must use it
        #: rather than leave a hole where the image would have been.
        self.images_enabled = images_enabled
        #: Clickable regions claimed during this frame. Anything that draws may
        #: register one; nothing is required to.
        self.hits = hits if hits is not None else HitMap()
        self._transmissions: List[str] = []

    def claim(self, rect: Rect, handler: Optional[Handler], label: str = "",
              wants_wheel: bool = False) -> None:
        """Mark a rectangle as interactive. A ``None`` handler claims nothing."""
        if handler is not None:
            self.hits.add(rect, handler, label, wants_wheel)

    def register(self, asset: Asset) -> int:
        """Queue ``asset`` for transmission and return the id placeholders will use."""
        escape = self.images.transmission(asset)
        if escape:
            self._transmissions.append(escape)
        return self.images.image_id(asset)

    def queue_transmission(self, escape: str) -> None:
        """Queue an image escape a widget produced itself (see dashboard.plots).

        Segments register cached assets through :meth:`register`; a widget drawing
        its own plot has already built the escape and only needs it emitted before
        the cells.
        """
        if escape:
            self._transmissions.append(escape)

    def transmissions(self) -> str:
        """Every image escape queued this render, to write before the cells."""
        queued = "".join(self._transmissions)
        self._transmissions.clear()
        return queued


# --------------------------------------------------------------------------
# chips
# --------------------------------------------------------------------------


class ChipStyle(Enum):
    """How a chip sits in its bar.

    ``COLOR``  a solid segment in its own accent, with a dark label
    ``LABEL``  a black inset holding accent-colored text -- the bar's own colour
               on the LCARS void, cut into the bar rather than printed on it

    ``LABEL`` is for a frame or panel's own title and nothing else -- it is the
    most assertive thing in a bar, so it takes the CAP SIDE: the end away from
    the elbow, which is where the bar turns into the rest of the frame. A
    reading, a count or a state belongs in a ``COLOR`` chip, whatever colour it
    carries.
    """

    COLOR = "color"
    LABEL = "label"


@dataclass(frozen=True)
class Chip:
    label: str
    color: Optional[Color] = None
    style: ChipStyle = ChipStyle.COLOR
    label_color: Optional[Color] = None
    padding: int = 1
    #: Makes the chip clickable wherever it is drawn -- in a bar's header, in a
    #: row of a list, anywhere draw_chip or draw_chips places it.
    action: Optional[Handler] = None

    @property
    def width(self) -> int:
        return text_width(self.label) + 2 * self.padding


def chip_colors(chip: Chip, bar_color: Color) -> Tuple[Color, Color]:
    """``(fill, label)`` for a chip sitting in a bar of ``bar_color``.

    A label chip cuts to black and writes in the bar's colour; a color chip
    fills with its own accent and writes in black.
    """
    if chip.style is ChipStyle.LABEL:
        return (CANVAS, chip.label_color or bar_color)
    return (chip.color or bar_color, chip.label_color or CANVAS)


def draw_chip(
    painter: Painter,
    x: int,
    y: int,
    rows: int,
    chip: Chip,
    bar_color: Color,
) -> int:
    """Draw one chip with its left edge at ``x``. Returns the column after it.

    The left-anchored counterpart to :func:`draw_chips`. Bars right-align their
    chips as a group, but a list of rows inside a panel wants each row's chip to
    start at the same column, so it places them one at a time.
    """
    fill, label_color = chip_colors(chip, bar_color)
    for row in range(rows):
        painter.canvas.horizontal_run(x, y + row, chip.width, fill)
    painter.canvas.text(x + chip.padding, y + rows - 1, chip.label,
                        foreground=label_color)
    painter.claim(Rect(x, y, chip.width, rows), chip.action, chip.label)
    return x + chip.width


def chip_gap_before(chip: Chip, previous: Optional[Chip]) -> int:
    """Black columns between ``previous`` and ``chip``.

    From ``docs/lcars-design.md``: a colored chip is *preceded and followed* by
    a one-column black gap, and the gaps are explicit black cells rather than
    bar fill. A label chip is separated from the chip beside it by a black
    column and a bar-color column -- two columns of separation, of which only
    the left is black -- so the black part is the same one column and the
    caller leaves the extra bar column by not drawing over it.
    """
    return CHIP_GAP


def chip_bar_before(chip: Chip, previous: Optional[Chip]) -> int:
    """Bar-colored columns between the black gap and ``chip``.

    Only a label chip has one: two columns separate it from its neighbour, and
    only the column nearer that neighbour is black. The bar keeps showing
    through the other one.
    """
    return 1 if (chip.style is ChipStyle.LABEL and previous is not None) else 0


def chips_width(chips: Sequence[Chip]) -> int:
    """Columns a chip group occupies, gaps included.

    A trailing black gap is counted for a group ending in a colored chip,
    because that chip needs black on its right as much as on its left. A group
    ending in a label chip does not: it is already black, and the pre-cap
    buffer follows it directly.
    """
    if not chips:
        return 0
    total = 0
    previous: Optional[Chip] = None
    for chip in chips:
        total += chip_gap_before(chip, previous) + chip_bar_before(chip, previous)
        total += chip.width
        previous = chip
    if chips[-1].style is not ChipStyle.LABEL:
        total += CHIP_GAP
    return total


def draw_chips(
    painter: Painter,
    y: int,
    rows: int,
    chips: Sequence[Chip],
    bar_color: Color,
    span_start: int,
    span_end: int,
    cap_side: str = "right",
) -> Optional[Tuple[int, int]]:
    """Draw a chip group inside ``[span_start, span_end)``, in reading order.

    ``chips`` is given LEFT TO RIGHT, as it reads on screen. An earlier version
    consumed the sequence right-to-left, which silently reversed every caller's
    list and put label chips -- which belong on the cap side -- at the wrong end.

    The group packs against the **cap side** of the bar, because that is the end
    away from the elbow, where the bar stops rather than turns. On a mirrored
    bar, whose cap is on the left, the group packs left.

    Returns the columns the group occupies, or None if nothing fit. Chips are
    dropped from the ELBOW side when the group will not fit, keeping the ones
    nearest the cap: those are the ones the eye reaches first, and the ones
    callers put their most specific information in.
    """
    canvas = painter.canvas
    label_row = y + rows - 1
    available = max(0, span_end - span_start)

    visible = list(chips)
    while visible and chips_width(visible) > available:
        # Drop whole chips rather than clipping one: half a label in a colored
        # box reads as a rendering fault, a missing chip reads as a narrow pane.
        visible.pop(0 if cap_side == "right" else -1)
    if not visible:
        return None

    width = chips_width(visible)
    start = span_start if cap_side == "left" else span_end - width
    column = start
    previous: Optional[Chip] = None

    for chip in visible:
        gap = chip_gap_before(chip, previous)
        bar = chip_bar_before(chip, previous)
        if gap:
            for row in range(rows):
                canvas.horizontal_run(column, y + row, gap, CANVAS)
        column += gap
        # The bar-colored column before a label chip is already bar-colored; it
        # is skipped rather than painted, so a label chip laid over a segment of
        # another color would still show what is underneath.
        column += bar

        fill, label_color = chip_colors(chip, bar_color)
        for row in range(rows):
            canvas.horizontal_run(column, y + row, chip.width, fill)
        canvas.text(column + chip.padding, label_row, chip.label,
                    foreground=label_color)
        painter.claim(Rect(column, y, chip.width, rows), chip.action, chip.label)

        column += chip.width
        previous = chip

    if visible[-1].style is not ChipStyle.LABEL:
        for row in range(rows):
            canvas.horizontal_run(column, y + row, CHIP_GAP, CANVAS)

    return (start, start + width)


# --------------------------------------------------------------------------
# bars, elbows, caps
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Segment:
    """An unlabelled color chip in a **segmented bar** (gallery C2).

    A chip is as wide as its label; a segment has no label, so it says how
    many columns it takes. ``color=None`` is the bar's own colour, which is how
    the first segment carries straight on from the elbow.
    """

    columns: int
    color: Optional[Color] = None



#: Bar-colored columns kept clear between a segment run and the title or chips,
#: so the run never fuses with the label at the cap end.
SEGMENT_CLEARANCE = 2


def segment_run(segments: Sequence[Segment], available: int) -> List[Segment]:
    """The segments that fit in ``available`` columns, elbow end first.

    A segment that does not fit is dropped with every one after it, from the
    cap end: the run is read outward from the elbow, so the ones nearest the
    corner are kept.
    """
    kept: List[Segment] = []
    used = 0
    for segment in segments:
        if segment.columns <= 0:
            continue
        # The run's trailing seam lies in, or just past, its last column.
        if used + segment.columns + 1 + SEGMENT_CLEARANCE > available:
            break
        kept.append(segment)
        used += segment.columns
    return kept


def draw_segments(
    painter: Painter,
    y: int,
    rows: int,
    segments: Sequence[Segment],
    bar_color: Color,
    start: int,
    available: int,
    direction: int = 1,
    seam: Optional["LyingSeam"] = None,
) -> int:
    """Lay ``segments`` out from the elbow edge at ``start``, in ``direction``
    (+1 rightward from a left elbow, -1 leftward from a right one).

    ``start`` is the first column after the elbow, or, going left, the column
    just past the last one before it. Seams go between segments and after the
    last, where the plain bar takes over; none at the elbow, which the first
    segment continues. Returns the columns the run took, seams excluded.
    """
    run = segment_run(segments, available)
    if not run:
        return 0
    canvas = painter.canvas
    glyph = LyingSeam(seam).value if seam else ""
    boundaries = []
    edge = start
    for segment in run:
        x = edge if direction > 0 else edge - segment.columns
        for row in range(rows):
            canvas.horizontal_run(x, y + row, segment.columns,
                                  segment.color or bar_color)
        edge += direction * segment.columns
        boundaries.append(edge)
    if glyph:
        # After every fill, as in draw_rail: a start-inked glyph sits in the
        # first column past its boundary, which the next segment paints.
        for boundary in boundaries:
            column = boundary if glyph in SEAMS_INKED_AT_START else boundary - 1
            for row in range(rows):
                canvas.text(column, y + row, glyph, foreground=CANVAS)
    return abs(edge - start)


class End(Enum):
    """What terminates one end of a bar.

    ``CAP``    a half-round terminator -- the bar stops here
    ``ELBOW``  the bar turns into a stem -- something continues below or above
    ``FLAT``   the bar runs to the edge of its rect and is continued by something
               else the caller is drawing
    """

    CAP = "cap"
    ELBOW = "elbow"
    FLAT = "flat"


@dataclass
class Bar:
    """A horizontal accent band with terminators and chips.

    The flat run is terminal cells; only the elbow and cap are images. Drawing
    returns the columns the flat fill actually occupied, which callers use to place
    a title without colliding with the chips.
    """

    rect: Rect
    color: Color
    rows: int = 2
    left_end: End = End.ELBOW
    right_end: End = End.CAP
    orientation: str = "top"
    stem_columns: int = 1
    elbow_columns: int = 5
    chips: Sequence[Chip] = field(default_factory=tuple)
    #: Unlabelled color chips laid out from the elbow end (a segmented bar),
    #: listed outward from the elbow. They take what the title and chips leave.
    segments: Sequence[Segment] = field(default_factory=tuple)
    #: The seam between segments; None for :data:`SEGMENT_SEAM`.
    seam: Optional["LyingSeam"] = None
    title: Optional[str] = None
    title_color: Optional[Color] = None
    #: Draw the title as bar-height block letters (an image) rather than as a
    #: row of cells. Costs about two columns per character against one, and
    #: falls back to cell text when the bar has no room for the image.
    title_blocks: bool = field(default_factory=lambda: BLOCK_TITLES)

    def draw(self, painter: Painter) -> Rect:
        canvas = painter.canvas
        x, y = self.rect.x, self.rect.y
        right = self.rect.right
        flat_start, flat_end = x, right

        if self.left_end is End.ELBOW:
            asset = painter.assets.elbow(
                self.color, self.orientation, facing="left",
                columns=max(self.elbow_columns, self.stem_columns + 2),
                bar_rows=self.rows, stem_rows=1, stem_columns=self.stem_columns,
            )
            image_id = painter.register(asset)
            elbow_y = y if self.orientation == "top" else y - 1
            canvas.place_image(x, elbow_y, image_id, asset.columns, asset.rows)
            flat_start = x + asset.columns
        elif self.left_end is End.CAP:
            asset = painter.assets.cap(self.color, rows=self.rows, facing="left")
            image_id = painter.register(asset)
            canvas.place_image(x, y, image_id, asset.columns, asset.rows)
            flat_start = x + asset.columns

        if self.right_end is End.CAP:
            asset = painter.assets.cap(self.color, rows=self.rows, facing="right")
            image_id = painter.register(asset)
            canvas.place_image(right - asset.columns, y, image_id,
                               asset.columns, asset.rows)
            flat_end = right - asset.columns
        elif self.right_end is End.ELBOW:
            asset = painter.assets.elbow(
                self.color, self.orientation, facing="right",
                columns=max(self.elbow_columns, self.stem_columns + 2),
                bar_rows=self.rows, stem_rows=1, stem_columns=self.stem_columns,
            )
            image_id = painter.register(asset)
            elbow_y = y if self.orientation == "top" else y - 1
            canvas.place_image(right - asset.columns, elbow_y, image_id,
                               asset.columns, asset.rows)
            flat_end = right - asset.columns

        for row in range(self.rows):
            canvas.horizontal_run(flat_start, y + row, flat_end - flat_start, self.color)

        # The cap side is where the bar STOPS rather than turns, so it is where
        # the panel's name and its chips belong. The elbow side is a corner, and
        # anything against it reads as part of that corner.
        title_on_left = self.right_end is End.ELBOW
        cap_side = "left" if title_on_left else "right"
        # Design rule 6, symmetrically: content keeps two bar columns clear of a
        # cap, on whichever side the cap is.
        left_bound = flat_start + (PRE_CAP_COLUMNS if self.left_end is End.CAP else 0)
        right_bound = flat_end - (PRE_CAP_COLUMNS if self.right_end is End.CAP else 0)

        label_span: Optional[Tuple[int, int]] = None
        if self.title:
            available = max(0, right_bound - left_bound - 1)
            if self.title_blocks and self.rows >= 2 and painter.images_enabled:
                label = labels.fit(
                    self.title.upper(),
                    lambda text: painter.assets.block_text_columns(text, rows=self.rows),
                    available,
                )
                if label:
                    asset = painter.assets.block_text(
                        label, CANVAS, self.title_color or self.color, rows=self.rows,
                    )
                    image_id = painter.register(asset)
                    start = left_bound if title_on_left else right_bound - asset.columns
                    canvas.place_image(start, y, image_id, asset.columns, asset.rows)
                    label_span = (start, start + asset.columns)
            if label_span is None:
                # No image, or none that fits: the same label in cells, on the
                # same side, abbreviated by the same ladder.
                text = labels.fit(self.title.upper(), text_width, available)
                if text:
                    width = text_width(text)
                    start = left_bound if title_on_left else right_bound - width
                    canvas.text(start, y + self.rows - 1, text,
                                foreground=self.title_color or CANVAS)
                    label_span = (start, start + width)

        if self.chips:
            # One bar column between the title and the chip group; draw_chips
            # supplies the black gap on the chip's own side.
            if title_on_left:
                chip_start = label_span[1] + 1 if label_span else left_bound
                chip_end = right_bound
            else:
                chip_start = left_bound
                chip_end = label_span[0] - 1 if label_span else right_bound
            chip_span = draw_chips(painter, y, self.rows, self.chips, self.color,
                                   span_start=chip_start, span_end=chip_end,
                                   cap_side=cap_side)
        else:
            chip_span = None

        if self.segments:
            # The run starts at the elbow, or at the left end of a bar with
            # none, and stops short of whatever the cap side holds.
            spans = [span for span in (label_span, chip_span) if span]
            if title_on_left:
                limit = max([left_bound] + [span[1] for span in spans])
                draw_segments(painter, y, self.rows, self.segments, self.color,
                              start=flat_end, available=flat_end - limit,
                              direction=-1, seam=self.seam or SEGMENT_SEAM)
            else:
                limit = min([right_bound] + [span[0] for span in spans])
                draw_segments(painter, y, self.rows, self.segments, self.color,
                              start=flat_start, available=limit - flat_start,
                              direction=1, seam=self.seam or SEGMENT_SEAM)

        return Rect(flat_start, y, max(0, flat_end - flat_start), self.rows)


#: Bar titles as block letters (lcarcat-6ac). On by default;
#: ``LCARCAT_BLOCK_TITLES=0`` falls every bar back to one row of cell text,
#: which is what a terminal without the graphics protocol would show anyway.
BLOCK_TITLES = os.environ.get("LCARCAT_BLOCK_TITLES", "1") != "0"


#: A pill is at least two rows tall. At one row the round caps are a half-cell
#: wide and read as punctuation stuck to the text rather than as a capped
#: segment -- the shape only becomes a pill once the cap has height to curve
#: through. The reference LCARS panels never draw a one-row pill.
PILL_ROWS = 2

#: Blank rows between stacked pills. Without it the caps of adjacent pills touch
#: and the column reads as one lumpy bar.
PILL_GAP = 1


def draw_pill(
    painter: Painter,
    x: int,
    y: int,
    width: int,
    color: Color,
    rows: int = PILL_ROWS,
    label: str = "",
    label_color: Optional[Color] = None,
    align: str = "center",
    label_row_offset: Optional[int] = None,
    action: Optional[Handler] = None,
    label_blocks: bool = False,
) -> int:
    """A segment capped at BOTH ends. Returns the column after it.

    The shape the reference LCARS panels use for a row of buttons or readouts,
    and the one this vocabulary was missing an entry for -- though not a
    capability: a :class:`Bar` with a cap at each end already draws it, so this is
    a name for an arrangement rather than new machinery.

    ``width`` is the whole pill including both caps. A pill narrower than its two
    caps plus a column is not drawn at all, because a cap pair with no body
    between them reads as a dropped glyph rather than as a small pill.

    ``rows`` is clamped to :data:`PILL_ROWS` at the bottom. Callers asking for a
    one-row pill get a two-row one rather than a squashed shape.

    ``label_blocks`` sets the label in pill-height block letters, black on the
    pill's colour, as an image -- the way bar titles are set. Only a label that
    fits whole is set this way; anything longer falls back to one row of cell
    text. Bar titles are shortened instead, but the shortening ladder turns a
    code like ``47-2210`` into ``47-`` -- a different label, with nothing to
    show it was cut -- and a pill may carry codes.
    """
    rows = max(PILL_ROWS, rows)
    cap_columns = painter.assets.cap_columns(rows)
    if width < cap_columns * 2 + 1:
        return x + max(0, width)

    Bar(
        rect=Rect(x, y, width, rows),
        color=color,
        rows=rows,
        left_end=End.CAP,
        right_end=End.CAP,
    ).draw(painter)
    painter.claim(Rect(x, y, width, rows), action, label)

    if label and label_blocks and painter.images_enabled:
        body = Rect(x + cap_columns, y, width - 2 * cap_columns, rows)
        fitted = label.upper()
        if painter.assets.block_text_columns(fitted, rows=rows) <= body.width:
            asset = painter.assets.block_text(fitted, color,
                                              label_color or CANVAS, rows=rows)
            if align == "left":
                start = body.x
            elif align == "right":
                start = body.right - asset.columns
            else:
                start = body.x + (body.width - asset.columns) // 2
            painter.canvas.place_image(start, y, painter.register(asset),
                                       asset.columns, asset.rows)
            return x + width

    if label:
        body = Rect(x + cap_columns, y, width - 2 * cap_columns, rows)
        text = truncate(label, body.width)
        # Centre the label vertically in a tall pill; a label pinned to the last
        # row of a four-row pill looks like it fell out of the shape.
        offset = (label_row_offset if label_row_offset is not None
                  else (rows - 1) // 2)
        label_row = y + min(rows - 1, offset)
        if align == "left":
            painter.canvas.text(body.x, label_row, text,
                                foreground=label_color or CANVAS)
        elif align == "right":
            painter.canvas.text_right(body.right, label_row, text,
                                      foreground=label_color or CANVAS)
        else:
            painter.canvas.text_center(body, label_row, text,
                                       foreground=label_color or CANVAS)
    return x + width


def draw_pill_stack(
    painter: Painter,
    rect: Rect,
    pills: Sequence[Tuple[str, Color]],
    rows: int = PILL_ROWS,
    gap: int = PILL_GAP,
    align: str = "center",
) -> int:
    """Stack pills down ``rect``, separated by blank rows. Returns rows consumed.

    Stops when the next pill would not fit whole. A clipped pill has one cap and
    is worse than a missing one.

    No gap at the ends: this is a list filling its pane. The free-standing
    column of pills, gapped at both ends like a rail, is
    :func:`draw_button_column` with ``ColumnForm.PILLS``.
    """
    placed = _stack(rect.y, rect.height, len(pills), gap, ends=False, rows=rows)
    for (label, color), (y, _) in zip(pills, placed):
        draw_pill(painter, rect.x, y, rect.width, color, rows=rows,
                  label=label, align=align)
    return placed[-1][0] + rows - rect.y if placed else 0


@dataclass(frozen=True)
class Pill:
    """One pill in a grid: what it says, and optionally what clicking it does.

    ``color`` defaults to ``palette.ACCENT_SEQUENCE`` by position, as rail
    blocks do, so a grid that names no colours still runs the progression.
    """

    label: str
    color: Optional[Color] = None
    action: Optional[Handler] = None


def draw_pill_grid(
    painter: Painter,
    rect: Rect,
    pills: Sequence[Pill],
    columns: int,
    rows: int = PILL_ROWS,
    column_gap: int = 1,
    row_gap: int = PILL_GAP,
    align: str = "center",
    label_blocks: bool = False,
) -> int:
    """Lay pills out in a grid of ``columns`` equal-width columns. Returns the
    number of pills drawn.

    A cluster of free-standing pills, capped at both ends and attached to
    nothing, with black between the columns and a blank row between the rows.
    The grid fills ``rect`` row by row and stops at the first row that would
    not fit whole -- the same rule as :func:`draw_pill_stack`, for the same
    reason. Columns share the width equally; the remainder is left blank at
    the right rather than making one column wider, because pills of visibly
    different widths read as a ranking.

    A pill with an ``action`` claims its rectangle, so the grid doubles as a
    set of buttons.
    """
    if columns < 1 or not rect:
        return 0
    width = (rect.width - (columns - 1) * column_gap) // columns
    if width < 2 * painter.assets.cap_columns(rows) + 1:
        return 0
    drawn = 0
    for index, pill in enumerate(pills):
        row, column = divmod(index, columns)
        y = rect.y + row * (rows + row_gap)
        if y + rows > rect.bottom:
            break
        x = rect.x + column * (width + column_gap)
        draw_pill(painter, x, y, width, pill.color or accent(index), rows=rows,
                  label=pill.label, align=align, action=pill.action,
                  label_blocks=label_blocks)
        drawn += 1
    return drawn


def draw_stem(
    painter: Painter,
    x: int,
    y: int,
    height: int,
    color: Color,
    width: int = 1,
) -> None:
    """The vertical drop below (or above) an elbow. Always cells, never an image."""
    for column in range(width):
        painter.canvas.vertical_run(x + column, y, height, color)


# --------------------------------------------------------------------------
# rails
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class RailBlock:
    """One colored block in a vertical rail, optionally labeled.

    ``weight`` is proportional height within the rail; blocks are separated by a
    black gap so they read as distinct segments rather than one long bar.

    ``action`` makes the block clickable. A rail of labeled blocks is the most
    button-like thing LCARS has, so this is the obvious place to hang navigation
    -- but nothing here assumes that is what it is for.
    """

    label: str = ""
    color: Optional[Color] = None
    weight: float = 1.0
    label_color: Optional[Color] = None
    action: Optional[Handler] = None


def draw_rail(
    painter: Painter,
    rect: Rect,
    color: Color,
    blocks: Sequence[RailBlock] = (),
    gap: int = 1,
    align_labels: str = "right",
    seam: str = "",
) -> None:
    """Fill a vertical rail with stacked blocks.

    With no blocks the rail is one solid run -- a plain stem, continuous with
    the elbows above and below it. With blocks it becomes the LCARS sidebar:
    stacked segments, each labeled in black, which is where a dashboard puts
    section names without spending content width on them.

    A block is a chip stood on end, and it is spaced like one: a black gap
    between neighbours, and the same gap at BOTH ENDS, so the first and last
    blocks read as segments in the rail rather than as the elbows' stems
    growing thicker.

    Colors come from ``palette.ACCENT_SEQUENCE`` by position unless a block
    names its own. A rail that picks its own colors per layout drifts; taking
    them in order means every rail in every layout runs the same progression,
    and a block that carries meaning (the active tab, an alert) stands out by
    departing from it.
    """
    canvas = painter.canvas
    if not rect:
        return
    if not blocks:
        canvas.fill(rect, color)
        return

    placed = _stack(rect.y, rect.height, len(blocks), gap,
                    weights=[block.weight for block in blocks])

    seam_rows = []
    for index, (block, (y, height)) in enumerate(zip(blocks, placed)):
        if height <= 0:
            continue
        body = Rect(rect.x, y, rect.width, height)
        canvas.fill(body, block.color or accent(index))
        painter.claim(body, block.action, block.label)
        if seam and index < len(blocks) - 1:
            # A black glyph on a block's own colour: a seam thinner than the
            # row a gap would cost. It goes on whichever side of the boundary
            # puts its ink on the boundary itself -- for some glyphs that is
            # the next block's first row, so seams wait until every block is
            # filled.
            seam_rows.append(body.bottom if seam in SEAMS_INKED_AT_START
                             else body.bottom - 1)
        _block_label(painter, body, block, align_labels)
    for row in seam_rows:
        canvas.text(rect.x, row, seam * rect.width, foreground=CANVAS)


def _stack(
    top: int,
    height: int,
    count: int,
    gap: int,
    ends: bool = True,
    rows: Optional[int] = None,
    weights: Sequence[float] = (),
    floor: int = 0,
) -> List[Tuple[int, int]]:
    """Where each segment of a vertical stack goes: ``(y, height)`` apiece.

    The spacing every stack shares -- rails, pill stacks, button columns: a
    ``gap`` of black rows between segments and, with ``ends``, the same gap
    before the first and after the last.

    With ``weights`` the height is shared out in proportion, so every segment
    gets a place; one whose share rounds to nothing gets height 0, and takes no
    gap either. With ``rows`` every segment is that tall, and the stack stops at
    the first that would not fit whole -- a clipped segment is worse than a
    missing one -- so it may return fewer than ``count``.

    ``floor`` gives every weighted segment at least that many rows before the
    rest is shared, when there is room for it: a value too small for its share
    to round to a row still shows.
    """
    end = gap if ends else 0
    y, bottom = top + end, top + height - end
    if weights:
        weights = [max(0.01, weight) for weight in weights]
        room = height - gap * (len(weights) - 1) - 2 * end
        floor = floor if room >= floor * len(weights) else 0
        heights = [floor + size for size in
                   _proportional(room - floor * len(weights), weights)]
    else:
        heights = [max(1, rows or 1)] * count
    placed: List[Tuple[int, int]] = []
    for size in heights:
        if not weights and y + size > bottom:
            break
        placed.append((y, size))
        if size > 0:
            y += size + gap
    return placed


def _block_label(painter: Painter, body: Rect, block: RailBlock,
                 align: str = "right", reserve: int = 0,
                 lift: int = 0) -> None:
    """A block's label on its bottom row, a column in from the ``align`` side.

    Abbreviated rather than clipped: a rail is a few columns wide. Same ladder
    the bar titles use, and the same answer when no rung fits -- no label, never
    an ellipsis. ``reserve`` keeps that many columns clear at the other side,
    for a foot. ``lift`` raises the label that many rows, as far as the block
    allows, to leave its bottom row to a seam.
    """
    room = body.width - 1 - reserve
    if not block.label or body.width < 3 or room < 1:
        return
    label = labels.fit(block.label, text_width, room)
    if not label:
        return
    row = max(body.y, body.bottom - 1 - lift)
    color = block.label_color or CANVAS
    if align == "right":
        painter.canvas.text_right(body.right - 1, row, label, foreground=color)
    else:
        painter.canvas.text(body.x + 1, row, label, foreground=color)


# --------------------------------------------------------------------------
# button columns
# --------------------------------------------------------------------------


class ColumnForm(Enum):
    """The four forms of a button column (docs/lcars-design.md, gallery A).

    ``BLOCKS``      A1: square-cornered blocks, labelled bottom-right
    ``PILLS``       A2: free-standing pills, labels centred
    ``HALF_PILLS``  A3: half-pills flat against a one-column spine, capped on
                    the far side, labelled before the cap
    ``WEIGHTED``    A4: blocks whose heights share the column by weight, the
                    last one ending in a foot
    """

    BLOCKS = "blocks"
    PILLS = "pills"
    HALF_PILLS = "half-pills"
    WEIGHTED = "weighted"


#: A block in a fixed-height column is at least two rows. One row reads as a
#: bar segment, and leaves no room under a label for the block to be a block.
COLUMN_BLOCK_ROWS = 2

#: Each form's ``rows``, ``gap`` and ``label_blocks`` unless the caller names
#: them (Seth, 2026-12-15). Pills are three rows with block-letter labels and a
#: blank row between, since a glyph seam stops at a cap; half-pills butt.
COLUMN_DEFAULTS = {
    ColumnForm.BLOCKS: dict(rows=COLUMN_BLOCK_ROWS, gap=1, label_blocks=False),
    ColumnForm.PILLS: dict(rows=3, gap=PILL_GAP, label_blocks=True),
    ColumnForm.HALF_PILLS: dict(rows=PILL_ROWS, gap=0, label_blocks=False),
    ColumnForm.WEIGHTED: dict(rows=COLUMN_BLOCK_ROWS, gap=1, label_blocks=False),
}


#: ``seam=`` default: take the form's seam from :data:`COLUMN_SEAMS`.
FORM_SEAM = "form"


def draw_button_column(
    painter: Painter,
    rect: Rect,
    blocks: Sequence[RailBlock],
    form: ColumnForm = ColumnForm.BLOCKS,
    color: Optional[Color] = None,
    rows: Optional[int] = None,
    gap: Optional[int] = None,
    facing: str = "left",
    seam=FORM_SEAM,
    label_blocks: Optional[bool] = None,
    seam_at_top: bool = True,
) -> int:
    """A button column: a free-standing vertical stack of controls or readouts.

    Not a frame's rail -- it attaches to nothing -- but spaced like one:
    colours from ``palette.ACCENT_SEQUENCE`` by position unless a block names
    its own, and ``RailBlock.action`` making a block clickable. Returns the
    blocks drawn.

    ``BLOCKS``, ``PILLS`` and ``HALF_PILLS`` are ``rows`` tall apiece (at least
    two) and stop at the first that would not fit whole. ``WEIGHTED`` shares
    the whole height by ``RailBlock.weight``, as a rail does, so it shows every
    block and a block's height is its value.

    ``facing`` is the column's outer side, the one its foot rounds: the spine's
    side for ``HALF_PILLS`` (``color`` is the spine's, by default the next
    colour in the sequence after the blocks), the foot's for
    ``WEIGHTED``, whose labels move to the other side to keep clear of it.

    ``seam`` (``BLOCKS`` and ``WEIGHTED``) butts the blocks together and draws
    an :class:`UprightSeam` glyph in black at the top of each block below a
    boundary -- see :func:`_draw_column_seams`. It defaults to the form's entry
    in :data:`COLUMN_SEAMS`; ``seam=None`` spaces the blocks with ``gap``
    blank rows instead, between them and at both ends (``gap=0`` butts them
    with no seam). ``seam_at_top=False`` puts the seam on the boundary's other
    side, in the bottom row of the block above, and lifts that block's label a
    row clear of it.

    ``rows``, ``gap`` and ``label_blocks`` default by form, from
    :data:`COLUMN_DEFAULTS`: three-row pills in pill-height block letters (as
    :func:`draw_pill` sets them) with a blank row between, half-pills butted.
    """
    if not rect or not blocks:
        return 0
    defaults = COLUMN_DEFAULTS[form]
    rows = defaults["rows"] if rows is None else rows
    gap = defaults["gap"] if gap is None else gap
    label_blocks = (defaults["label_blocks"] if label_blocks is None
                    else label_blocks)
    if seam == FORM_SEAM:
        seam = COLUMN_SEAMS.get(form)
    glyph = ""
    if seam and form in (ColumnForm.BLOCKS, ColumnForm.WEIGHTED):
        glyph = UprightSeam(seam).value
        gap = 0
    if form is ColumnForm.WEIGHTED:
        placed = _stack(rect.y, rect.height, len(blocks), gap,
                        weights=[block.weight for block in blocks], floor=1)
    else:
        rows = max(PILL_ROWS if form is not ColumnForm.BLOCKS
                   else COLUMN_BLOCK_ROWS, rows)
        placed = _stack(rect.y, rect.height, len(blocks), gap, rows=rows)

    if form is ColumnForm.PILLS:
        if rect.width < 2 * painter.assets.cap_columns(rows) + 1:
            return 0
        for index, (block, (y, height)) in enumerate(zip(blocks, placed)):
            draw_pill(painter, rect.x, y, rect.width, block.color or accent(index),
                      rows=height, label=block.label,
                      label_color=block.label_color, action=block.action,
                      label_blocks=label_blocks)
        return len(placed)

    if form is ColumnForm.HALF_PILLS:
        return _draw_half_pill_column(painter, rect, blocks, placed, color,
                                      facing)

    drawn = [(index, block, Rect(rect.x, y, rect.width, height))
             for index, (block, (y, height)) in enumerate(zip(blocks, placed))
             if height > 0]
    foot_columns = 0
    if form is ColumnForm.WEIGHTED and drawn:
        foot_columns = min(rect.width, painter.assets.cap_columns(PILL_ROWS))
    align = "left" if form is ColumnForm.WEIGHTED and facing == "right" else "right"
    for position, (index, block, body) in enumerate(drawn):
        painter.canvas.fill(body, block.color or accent(index))
        painter.claim(body, block.action, block.label)
        last = position == len(drawn) - 1
        # A seam that sits in this block's bottom row takes the row, and the
        # label moves up one, so the seam is never broken round letters.
        lift = (1 if glyph and not last and not seam_at_top
                and not _seam_in_next_block(glyph) else 0)
        _block_label(painter, body, block, align,
                     reserve=foot_columns if last else 0, lift=lift)
    if glyph:
        _draw_column_seams(painter, [(body, block.color or accent(index))
                                     for index, block, body in drawn],
                           glyph, seam_at_top)
    if foot_columns:
        _, block, body = drawn[-1]
        _draw_foot(painter, body, block.color or accent(drawn[-1][0]), facing,
                   foot_columns)
    return len(drawn)


def _draw_column_seams(painter: Painter, bodies: Sequence[Tuple[Rect, Color]],
                       glyph: str, at_top: bool = True) -> None:
    """A black band of ``glyph``'s thickness on each boundary between butted
    blocks: at the top of the block below it, or with ``at_top=False`` where
    the glyph would sit by itself.

    At the top, because a label sits on its block's bottom row. Unicode has
    top-inked blocks only for a half (▀) and an eighth (▔), so those are
    drawn black on the block's colour: the glyph itself if it is top-inked, or
    its mirror (▁ becomes ▔). Any other thickness is drawn inverted: its
    complement (▂ lower quarter becomes ▆ lower three quarters) in the block's
    colour on black, which leaves the same black band at the top of the cell.
    A one-row block's label shares that row; the seam steps round its letters
    rather than overwrite them.

    Without ``at_top`` a glyph with a top-inked mirror still goes at the top
    (the same band either way), but ▂ ▃ ▅ ▆ ▇ go in the bottom row of the
    block above, black on its colour; the caller lifts that block's label.
    """
    canvas = painter.canvas
    upper_glyph = _seam_in_next_block(glyph)
    for (upper, _), (lower, lower_color) in zip(bodies, bodies[1:]):
        row = lower.y
        if upper_glyph:
            char, foreground, background = upper_glyph, CANVAS, None
        elif at_top:
            char, foreground, background = _complement(glyph), lower_color, CANVAS
        else:
            char, foreground, background = glyph, CANVAS, None
            row = upper.bottom - 1
        for x in range(upper.x, upper.right):
            cell = canvas.cell(x, row)
            if cell is not None and not cell.char.strip():
                canvas.put(x, row, char, foreground=foreground,
                           background=background)


#: The lower blocks, one eighth to full: U+2581..U+2588.
LOWER_EIGHTHS = "\u2581\u2582\u2583\u2584\u2585\u2586\u2587\u2588"


def _complement(glyph: str) -> str:
    """The lower block that inks what ``glyph`` leaves blank (" " for full)."""
    eighths = LOWER_EIGHTHS.index(glyph) + 1
    return LOWER_EIGHTHS[7 - eighths] if eighths < 8 else " "


def _seam_in_next_block(glyph: str) -> str:
    """The top-inked glyph that draws ``glyph``'s band from the block below the
    boundary, or "" if there is none."""
    if glyph in SEAMS_INKED_AT_START:
        return glyph
    mirror = SEAM_MIRRORS.get(glyph, "")
    return mirror if mirror in SEAMS_INKED_AT_START else ""


#: Black columns between a half-pill column's spine and its half-pills.
SPINE_GAP = 1


def _draw_half_pill_column(painter, rect, blocks, placed, color, facing):
    """``ColumnForm.HALF_PILLS``: the spine, a gap, and the half-pills."""
    rows = placed[0][1] if placed else PILL_ROWS
    cap_columns = painter.assets.cap_columns(rows)
    spine_x = rect.x if facing == "left" else rect.right - 1
    pill_x = rect.x + 1 + SPINE_GAP if facing == "left" else rect.x
    pill_width = rect.width - 1 - SPINE_GAP
    # The cap, the two bar columns rule 6 keeps before it, and a body column.
    if not placed or pill_width < cap_columns + PRE_CAP_COLUMNS + 1:
        return 0
    spine_top = placed[0][0]
    spine = Rect(spine_x, spine_top, 1, placed[-1][0] + rows - spine_top)
    spine_color = color or accent(len(blocks))
    painter.canvas.fill(spine, spine_color)
    _draw_foot(painter, spine, spine_color, facing, 1)

    for index, (block, (y, height)) in enumerate(zip(blocks, placed)):
        body = Rect(pill_x, y, pill_width, height)
        block_color = block.color or accent(index)
        Bar(rect=body, color=block_color, rows=height,
            left_end=End.FLAT if facing == "left" else End.CAP,
            right_end=End.CAP if facing == "left" else End.FLAT).draw(painter)
        painter.claim(body, block.action, block.label)
        if not block.label:
            continue
        room = pill_width - cap_columns - PRE_CAP_COLUMNS - 1
        label = labels.fit(block.label, text_width, room)
        if not label:
            continue
        row = y + height - 1
        label_color = block.label_color or CANVAS
        if facing == "left":
            painter.canvas.text_right(body.right - cap_columns - PRE_CAP_COLUMNS,
                                      row, label, foreground=label_color)
        else:
            painter.canvas.text(body.x + cap_columns + PRE_CAP_COLUMNS, row,
                                label, foreground=label_color)
    return len(placed)


def _draw_foot(painter: Painter, body: Rect, color: Color, facing: str,
               columns: int) -> None:
    """Round ``body``'s bottom corner on the ``facing`` side.

    Only with images: a placeholder cell is black, and a black notch where the
    foot should be reads worse than a square corner.
    """
    if not painter.images_enabled or not body or columns < 1:
        return
    columns = min(columns, body.width)
    asset = painter.assets.foot(color, columns=columns, rows=1, facing=facing)
    x = body.x if facing == "left" else body.right - columns
    painter.canvas.place_image(x, body.bottom - 1, painter.register(asset),
                               asset.columns, asset.rows)


class UprightSeam(Enum):
    """The black glyph drawn across an upright stem where two segments meet.

    U+2580..U+2588, the block elements whose ink spans the cell's full width.
    kitty draws block elements itself rather than from the font, so each band
    meets both cell edges exactly. Named for the Unicode character.
    """

    UPPER_HALF = "\u2580"
    LOWER_ONE_EIGHTH = "\u2581"
    LOWER_ONE_QUARTER = "\u2582"
    LOWER_THREE_EIGHTHS = "\u2583"
    LOWER_HALF = "\u2584"
    LOWER_FIVE_EIGHTHS = "\u2585"
    LOWER_THREE_QUARTERS = "\u2586"
    LOWER_SEVEN_EIGHTHS = "\u2587"
    FULL = "\u2588"


class LyingSeam(Enum):
    """The black glyph drawn across a lying stem where two segments meet.

    U+2588..U+2590, the block elements whose ink spans the cell's full height.
    """

    FULL = "\u2588"
    LEFT_SEVEN_EIGHTHS = "\u2589"
    LEFT_THREE_QUARTERS = "\u258a"
    LEFT_FIVE_EIGHTHS = "\u258b"
    LEFT_HALF = "\u258c"
    LEFT_THREE_EIGHTHS = "\u258d"
    LEFT_ONE_QUARTER = "\u258e"
    LEFT_ONE_EIGHTH = "\u258f"
    RIGHT_HALF = "\u2590"


#: A segmented bar's seam unless the caller names one (Seth, 2026-12-16): a
#: quarter of a column, nearest the gallery's thin black cuts. ``LyingSeam.FULL``
#: is a whole black column, as beside a chip.
SEGMENT_SEAM = LyingSeam.LEFT_ONE_QUARTER

#: Each form's seam unless the caller names one (Seth, 2026-12-15): blocks
#: butt with a black eighth of a row between them, weighted blocks with a
#: quarter. The pill forms keep a blank row: a glyph seam stops at a cap.
COLUMN_SEAMS = {
    ColumnForm.BLOCKS: UprightSeam.LOWER_ONE_EIGHTH,
    ColumnForm.WEIGHTED: UprightSeam.LOWER_ONE_QUARTER,
}

#: Seam glyphs whose ink hugs the START of the cell -- its top edge in an
#: upright stem, its left edge in a lying one. They are drawn in the cell after
#: a boundary; every other glyph in the cell before it, so the ink always lands
#: on the boundary itself.
SEAMS_INKED_AT_START = frozenset(
    "\u2580\u2594"                                       # upper half, upper 1/8
    "\u2589\u258a\u258b\u258c\u258d\u258e\u258f"    # left 7/8 .. left 1/8
)

#: Where a stem meets an elbow the seam must hug the other edge of its cell.
#: These are the glyphs whose mirror image is also a single code point; a
#: glyph missing here draws no seam against the elbows.
SEAM_MIRRORS = {
    "\u2581": "\u2594", "\u2594": "\u2581",   # lower 1/8 <-> upper 1/8
    "\u2584": "\u2580", "\u2580": "\u2584",   # lower half <-> upper half
    "\u258f": "\u2595", "\u2595": "\u258f",   # left 1/8 <-> right 1/8
    "\u258c": "\u2590", "\u2590": "\u258c",   # left half <-> right half
    "\u2588": "\u2588",                         # full block
}


def _end_seams(seam: str):
    """The glyphs for the stem's first and last cell, against the elbows."""
    if seam in SEAMS_INKED_AT_START:
        return seam, SEAM_MIRRORS.get(seam, "")
    return SEAM_MIRRORS.get(seam, ""), seam


def draw_bracket(
    painter: Painter,
    rect: Rect,
    color: Color,
    blocks: Sequence[RailBlock] = (),
    facing: str = "left",
    stem_columns: int = 1,
    stub_columns: int = 2,
    seam: Optional[UprightSeam] = None,
) -> None:
    """A thin segmented bracket: a stem whose ends turn inward through elbows.

    The stem runs down the ``facing`` edge of ``rect``; the stub reaches
    ``stub_columns`` past it, so the bracket is ``stem_columns + stub_columns``
    wide whatever ``rect`` says. Everything sits on whole cells: the elbows are
    images one stub row plus one fillet row tall, and the stem between them is
    a rail -- solid with no ``blocks``, segmented with them. The segments butt
    against each other with no black row between them; ``seam`` picks a glyph
    drawn in black on each boundary instead, and against both elbows.
    """
    glyph = UprightSeam(seam).value if seam else ""
    elbow_rows = 2
    width = stem_columns + stub_columns
    if not rect or rect.height < 2 * elbow_rows + 1 or stub_columns < 1:
        return
    x = rect.x if facing == "left" else rect.right - width
    for orientation, y in (("top", rect.y), ("bottom", rect.bottom - elbow_rows)):
        asset = painter.assets.elbow(
            color, orientation, facing=facing, columns=width,
            bar_rows=1, stem_rows=1, stem_columns=stem_columns,
        )
        painter.canvas.place_image(x, y, painter.register(asset),
                                   asset.columns, asset.rows)
    stem_x = x if facing == "left" else x + width - stem_columns
    draw_rail(painter,
              Rect(stem_x, rect.y + elbow_rows, stem_columns,
                   rect.height - 2 * elbow_rows),
              color, blocks, gap=0, seam=glyph)
    if glyph and blocks:
        first, last = _end_seams(glyph)
        if first:
            painter.canvas.text(stem_x, rect.y + elbow_rows,
                                first * stem_columns, foreground=CANVAS)
        if last:
            painter.canvas.text(stem_x, rect.bottom - elbow_rows - 1,
                                last * stem_columns, foreground=CANVAS)


def draw_lying_bracket(
    painter: Painter,
    rect: Rect,
    color: Color,
    blocks: Sequence[RailBlock] = (),
    side: str = "top",
    stub_columns: int = 2,
    seam: Optional[LyingSeam] = None,
) -> None:
    """:func:`draw_bracket` turned on its side: a bar whose ends turn through
    elbows into short stubs, which point down from a ``top`` bracket and up
    from a ``bottom`` one.

    ``rect`` is two rows tall -- the bar and the stub row -- and the bar's
    segments run left to right between the elbows. It uses the same elbow
    images as the upright bracket: their bar becomes this bracket's stem, and
    their stem its stub, ``stub_columns`` thick.
    """
    glyph = LyingSeam(seam).value if seam else ""
    elbow_columns = stub_columns + 2
    if not rect or rect.height < 2 or rect.width < 2 * elbow_columns + 1:
        return
    canvas = painter.canvas
    for facing, x in (("left", rect.x), ("right", rect.right - elbow_columns)):
        asset = painter.assets.elbow(
            color, side, facing=facing, columns=elbow_columns,
            bar_rows=1, stem_rows=1, stem_columns=stub_columns,
        )
        canvas.place_image(x, rect.y, painter.register(asset),
                           asset.columns, asset.rows)

    bar_y = rect.y if side == "top" else rect.y + 1
    bar_x = rect.x + elbow_columns
    bar_width = rect.width - 2 * elbow_columns
    if not blocks:
        canvas.fill(Rect(bar_x, bar_y, bar_width, 1), color)
        return
    widths = _proportional(bar_width, [max(0.01, b.weight) for b in blocks])
    seam_columns = []
    x = bar_x
    for index, (block, width) in enumerate(zip(blocks, widths)):
        if width <= 0:
            continue
        canvas.fill(Rect(x, bar_y, width, 1), block.color or accent(index))
        if glyph and index < len(blocks) - 1:
            # As in draw_rail: placed after every block is filled, because a
            # start-inked glyph sits in the next block's first column.
            seam_columns.append(x + width if glyph in SEAMS_INKED_AT_START
                                else x + width - 1)
        x += width
    for column in seam_columns:
        canvas.text(column, bar_y, glyph, foreground=CANVAS)
    if glyph:
        first, last = _end_seams(glyph)
        if first:
            canvas.text(bar_x, bar_y, first, foreground=CANVAS)
        if last:
            canvas.text(bar_x + bar_width - 1, bar_y, last, foreground=CANVAS)


def _proportional(total: int, weights: Sequence[float]) -> List[int]:
    if total <= 0:
        return [0] * len(weights)
    share = sum(weights)
    sizes = [int(total * weight / share) for weight in weights]
    leftover = total - sum(sizes)
    for index in sorted(range(len(sizes)), key=lambda i: -weights[i])[:leftover]:
        sizes[index] += 1
    return sizes


# --------------------------------------------------------------------------
# panels
# --------------------------------------------------------------------------


class PanelStyle(Enum):
    """The chrome wrapped around a widget's content.

    ``BRACKET``  header bar, rail down the left, footer bar -- a C opening right.
                 Both bars terminate in caps, so there are no T junctions.
    ``HEADER``   a header bar only, for panes too short to carry a rail.
    ``PLAIN``    no chrome; the widget owns every cell of its rect.
    ``BRACKET_FRAME_UPRIGHT``  a mirrored pair of thin segmented brackets down
                 the left and right edges (gallery D1). No title bar.
    ``BRACKET_FRAME_LYING``    the same pair on its side: one bracket along the
                 top edge, stubs pointing down, one along the bottom pointing up.
    """

    BRACKET = "bracket"
    HEADER = "header"
    PLAIN = "plain"
    BRACKET_FRAME_UPRIGHT = "bracket-frame-upright"
    BRACKET_FRAME_LYING = "bracket-frame-lying"


#: A bracket frame's stem and stub, in cells. Two columns of stem against one
#: row of stub is the pair that comes out nearly equal in pixels.
BRACKET_FRAME_STEM_COLUMNS = 2
BRACKET_FRAME_STUB_COLUMNS = 2
#: Segment proportions when the layout gives no blocks: the gallery's D1.
BRACKET_FRAME_BLOCKS = tuple(RailBlock(weight=weight) for weight in (3, 1, 5, 1.5))


@dataclass
class Panel:
    """LCARS chrome around a content area.

    ``draw`` paints the chrome and returns the :class:`Rect` the widget should
    render into. The widget never computes chrome offsets itself, which is what
    lets a layout swap a panel's style without touching any widget.
    """

    rect: Rect
    title: str = ""
    color: Color = TEXT
    style: PanelStyle = PanelStyle.BRACKET
    facing: str = "left"
    rail_width: int = 1
    header_rows: int = 2
    footer_rows: int = 1
    chips: Sequence[Chip] = field(default_factory=tuple)
    rail_blocks: Sequence[RailBlock] = field(default_factory=tuple)
    #: Header segments (a segmented bar), outward from the elbow.
    segments: Sequence[Segment] = field(default_factory=tuple)
    content_gap: int = 1
    #: Set the header title in bar-height block letters, as an image, instead
    #: of one row of cells. Defaults from LCARCAT_BLOCK_TITLES so a running
    #: dashboard can be compared both ways without an edit; a title that does
    #: not fit even abbreviated falls back to cell text.
    title_blocks: bool = field(default_factory=lambda: BLOCK_TITLES)
    #: The seam glyph for a bracket frame: an :class:`UprightSeam` for
    #: ``BRACKET_FRAME_UPRIGHT``, a :class:`LyingSeam` for the lying one. For
    #: ``BRACKET`` and ``HEADER``, a :class:`LyingSeam` between header
    #: segments, :data:`SEGMENT_SEAM` if None.
    seam: Optional[Enum] = None

    @property
    def mirrored(self) -> bool:
        """Whether the rail is on the right and the bars terminate on the left."""
        return self.facing == "right"

    def draw(self, painter: Painter) -> Rect:
        if self.style is PanelStyle.PLAIN:
            return self.rect
        if self.style is PanelStyle.BRACKET_FRAME_UPRIGHT:
            return self._draw_upright_frame(painter)
        if self.style is PanelStyle.BRACKET_FRAME_LYING:
            return self._draw_lying_frame(painter)
        if not self.rect or self.rect.height < self.header_rows + 2:
            return self.rect

        rect = self.rect
        # A mirrored panel is the same frame reflected: the elbow moves to the end
        # the rail is on, and the cap to the other. gen_swoops.py already draws
        # both facings of both shapes, so this is a choice of which asset to ask
        # for rather than new art. Two panels facing each other across a gap is
        # the arrangement the LCARS reference screens use most.
        left_end = End.CAP if self.mirrored else End.ELBOW
        right_end = End.ELBOW if self.mirrored else End.CAP

        header = Bar(
            rect=Rect(rect.x, rect.y, rect.width, self.header_rows),
            color=self.color,
            rows=self.header_rows,
            orientation="top",
            stem_columns=self.rail_width,
            elbow_columns=max(5, self.rail_width + 2),
            chips=self.chips,
            segments=self.segments,
            seam=self.seam if isinstance(self.seam, LyingSeam) else None,
            title=self.title,
            title_blocks=self.title_blocks,
            left_end=left_end,
            right_end=right_end,
        )
        header.draw(painter)

        # The elbow image carries one stem row below the bar (its inner fillet), so
        # the rail picks up immediately after it.
        rail_top = rect.y + self.header_rows + 1
        rail_x = (rect.right - self.rail_width) if self.mirrored else rect.x
        content_left = (rect.x if self.mirrored
                        else rect.x + self.rail_width + self.content_gap)
        content_width = max(0, rect.width - self.rail_width - self.content_gap)

        if self.style is PanelStyle.HEADER:
            return Rect(content_left, rail_top, content_width,
                        max(0, rect.bottom - rail_top))

        footer_top = rect.bottom - self.footer_rows
        footer = Bar(
            rect=Rect(rect.x, footer_top, rect.width, self.footer_rows),
            color=self.color,
            rows=self.footer_rows,
            orientation="bottom",
            stem_columns=self.rail_width,
            elbow_columns=max(5, self.rail_width + 2),
            left_end=left_end,
            right_end=right_end,
        )
        footer.draw(painter)

        # The bottom elbow's fillet row sits one row above its bar.
        rail_bottom = footer_top - 1
        draw_rail(
            painter,
            Rect(rail_x, rail_top, self.rail_width, max(0, rail_bottom - rail_top)),
            self.color,
            self.rail_blocks,
            align_labels="left" if self.mirrored else "right",
        )

        return Rect(content_left, rail_top, content_width,
                    max(0, rail_bottom - rail_top))

    def _draw_upright_frame(self, painter: Painter) -> Rect:
        """Brackets down both sides; the content sits between them, one clear
        column inside each stub."""
        rect = self.rect
        width = BRACKET_FRAME_STEM_COLUMNS + BRACKET_FRAME_STUB_COLUMNS
        if rect.width < 2 * (width + 1) + 1 or rect.height < 5:
            return rect
        blocks = self.rail_blocks or BRACKET_FRAME_BLOCKS
        for facing in ("left", "right"):
            draw_bracket(painter, rect, self.color, blocks, facing=facing,
                         stem_columns=BRACKET_FRAME_STEM_COLUMNS,
                         stub_columns=BRACKET_FRAME_STUB_COLUMNS,
                         seam=self.seam)
        return Rect(rect.x + width + 1, rect.y, rect.width - 2 * (width + 1),
                    rect.height)

    def _draw_lying_frame(self, painter: Painter) -> Rect:
        """Brackets along the top and bottom; the content sits between them,
        one clear row inside each stub."""
        rect = self.rect
        elbow_rows = 2
        if rect.height < 2 * (elbow_rows + 1) + 1:
            return rect
        blocks = self.rail_blocks or BRACKET_FRAME_BLOCKS
        for side, y in (("top", rect.y), ("bottom", rect.bottom - elbow_rows)):
            draw_lying_bracket(painter, Rect(rect.x, y, rect.width, elbow_rows),
                               self.color, blocks, side=side,
                               stub_columns=BRACKET_FRAME_STEM_COLUMNS,
                               seam=self.seam)
        return Rect(rect.x, rect.y + elbow_rows + 1, rect.width,
                    rect.height - 2 * (elbow_rows + 1))


# --------------------------------------------------------------------------
# meters and readouts
# --------------------------------------------------------------------------


def draw_meter(
    painter: Painter,
    x: int,
    y: int,
    width: int,
    fraction: float,
    color: Color,
    empty_color: Color = CANVAS,
    segment: int = 2,
    gap: int = 1,
) -> None:
    """A segmented LCARS bar meter.

    Segments rather than a smooth fill: LCARS reads as discrete lit blocks, and a
    segmented bar stays legible at one row tall where a partial block glyph would
    not. ``fraction`` is clamped, so a caller passing a ratio above one gets a full
    meter instead of an overrun.
    """
    fraction = min(1.0, max(0.0, fraction))
    stride = segment + gap
    count = max(1, (width + gap) // stride)
    lit = int(round(count * fraction))
    for index in range(count):
        start = x + index * stride
        painter.canvas.horizontal_run(
            start, y, segment, color if index < lit else empty_color)


class FillEnd(Enum):
    """How a progress pill's fill ends where it stops short of the track's end.

    ``CAP`` is the default (Seth, 2026-12-16, lcarcat-cjf); the others are kept
    as options.

    ``CAP``     a round cap sitting on the track, the gallery's F1: the cap's
                cut-out corners show the track colour, not black
    ``GAP``     a round cap, then one black column before the track carries on
    ``SQUARE``  cut square, then one black column; only the pill's two outer
                ends are round
    """

    CAP = "cap"
    GAP = "gap"
    SQUARE = "square"


def progress_fill_columns(width: int, fraction: float, cap_columns: int,
                          end: FillEnd = FillEnd.CAP) -> int:
    """How many columns of a ``width``-column progress pill the fill covers.

    Whole columns, never fewer than the cap pair (the fill shows the cap pair
    alone below that, at 0% included). Only a full reading fills the track: 99%
    does not round up to a full pill. Short of full, the track left over must
    still hold its own cap, after the black column the ``GAP`` and ``SQUARE``
    ends leave; a fill that would leave less stops at the last that leaves it.
    """
    fraction = min(1.0, max(0.0, fraction))
    if fraction >= 1.0:
        return width
    last = width - cap_columns - (0 if end is FillEnd.CAP else 1)
    fill = min(int(round(width * fraction)), last)
    return max(2 * cap_columns, fill)


def draw_progress_pill(
    painter: Painter,
    x: int,
    y: int,
    width: int,
    fraction: float,
    color: Color,
    empty_color: Color = DIM_VIOLET,
    rows: int = PILL_ROWS,
    end: FillEnd = FillEnd.CAP,
    end_color: Optional[Color] = None,
    corner_color: Optional[Color] = None,
) -> int:
    """A pill-capped track holding a pill-capped fill (F1). Returns the fill's
    width in columns, or 0 when nothing was drawn.

    Sits alongside :func:`draw_meter` and does not replace it. ``fraction`` is
    clamped as the meter clamps it. The fill moves in whole columns; below the
    cap pair's width it shows the cap pair alone, so even 0% reads as a meter
    with a dot at its start. Labels and values are the caller's to write.

    Colours: ``empty_color`` is the track's body,
    ``end_color`` its right cap and ``corner_color`` what shows behind the
    fill's round end (``FillEnd.CAP`` only); both default to ``empty_color``.
    ``CANVAS`` anywhere is black, and a black track cap is not drawn.

    ``width`` is the whole pill. One narrower than three caps and a column --
    the smallest fill, a black column, and the track's own cap -- is not drawn
    at all, as :func:`draw_pill` drops a pill with no body.
    """
    rows = max(PILL_ROWS, rows)
    cap = painter.assets.cap_columns(rows)
    if width < cap * 3 + 1:
        return 0
    canvas = painter.canvas
    fill = progress_fill_columns(width, fraction, cap, end)
    end_color = empty_color if end_color is None else end_color
    corner_color = empty_color if corner_color is None else corner_color

    def place_cap(column: int, cap_color: Color, facing: str,
                  background: Optional[Color] = None) -> None:
        asset = painter.assets.cap(cap_color, rows=rows, facing=facing)
        canvas.place_image(column, y, painter.register(asset),
                           asset.columns, asset.rows, background=background)

    def run(start: int, stop: int, run_color: Color) -> None:
        for row in range(rows):
            canvas.horizontal_run(start, y + row, max(0, stop - start),
                                  run_color)

    right = x + width
    fill_end = x + fill
    # The fill: a left cap, then a body, then a round or square end. The cap
    # pair alone (the smallest fill) is round under every end.
    place_cap(x, color, "left")
    round_end = end is not FillEnd.SQUARE or fill == 2 * cap or fill == width
    if round_end:
        run(x + cap, fill_end - cap, color)
        behind = corner_color if end is FillEnd.CAP and fill < width else None
        place_cap(fill_end - cap, color, "right", background=behind)
    else:
        run(x + cap, fill_end, color)

    # The track, after the fill: straight on for CAP, past one black column
    # otherwise. Its right cap ends the pill.
    if fill < width:
        track_start = fill_end if end is FillEnd.CAP else fill_end + 1
        run(track_start, right - cap, empty_color)
        if end_color != CANVAS:
            place_cap(right - cap, end_color, "right")
    return fill


def draw_readout(
    painter: Painter,
    x: int,
    y: int,
    label: str,
    value: str,
    width: int,
    label_color: Optional[Color] = None,
    value_color: Color = TEXT,
) -> None:
    """A label on the left and a right-aligned value, with the gap left black.

    The standard way this dashboard writes one line of data, so panes line up
    without each widget inventing its own spacing.
    """
    from .palette import DIM_VIOLET

    canvas = painter.canvas
    value = truncate(value, max(0, width - 2))
    value_start = x + width - text_width(value)
    label_room = max(0, value_start - x - 1)
    canvas.text(x, y, truncate(label, label_room),
                foreground=label_color or DIM_VIOLET)
    canvas.text(value_start, y, value, foreground=value_color)


def draw_status_dot(
    painter: Painter,
    x: int,
    y: int,
    color: Color,
    filled: bool = True,
) -> None:
    """A single status LED. Geometric, never an icon glyph."""
    painter.canvas.text(x, y, "●" if filled else "○", foreground=color)


def scale_to_columns(values: Sequence[float], width: int) -> List[int]:
    """Resample a series onto ``width`` columns, for sparklines in a panel."""
    if width <= 0 or not values:
        return []
    if len(values) == width:
        return [int(round(value)) for value in values]
    out = []
    for column in range(width):
        index = column * len(values) / width
        low = int(index)
        high = min(len(values) - 1, low + 1)
        blend = index - low
        out.append(int(round(values[low] * (1 - blend) + values[high] * blend)))
    return out


SPARK_GLYPHS: Tuple[str, ...] = (" ", "▁", "▂", "▃", "▄",
                                 "▅", "▆", "▇", "█")


def draw_sparkline(
    painter: Painter,
    x: int,
    y: int,
    width: int,
    values: Sequence[float],
    color: Color,
) -> None:
    """One row of block glyphs tracking a series. Cells only, no image."""
    if not values or width <= 0:
        return
    low, high = min(values), max(values)
    span = high - low or 1.0
    for column in range(min(width, len(values))):
        level = (values[column] - low) / span
        glyph = SPARK_GLYPHS[min(len(SPARK_GLYPHS) - 1,
                                 int(level * (len(SPARK_GLYPHS) - 1) + 0.5))]
        painter.canvas.put(x + column, y, glyph, foreground=color)
