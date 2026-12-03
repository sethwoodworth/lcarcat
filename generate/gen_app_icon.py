#!/usr/bin/env python3
"""Draw the kitty-lcars application icon: the kitty logo inside an LCARS frame.

    uv run --no-project --with pillow generate/gen_app_icon.py OUTPUT.png [KITTY_LOGO.png]

Writes a 1024x1024 PNG on the macOS icon grid (an 824px rounded square with a
100px transparent margin). kitty/install_kitty_lcars.sh turns it into the
.icns the app bundle uses.
"""
import os
import sys

from PIL import Image, ImageDraw

SIZE = 1024
SUPERSAMPLE = 4

BLACK = '#000000'
TANGERINE = '#ff9900'
GOLD = '#ffcc66'
PERIWINKLE = '#9999ff'
PINK = '#cc6699'
SKY = '#99ccff'

# The frame, in 1024-grid units.
LEFT, TOP, RIGHT, BOTTOM = 160, 160, 864, 864
RAIL_RIGHT = 280          # the left rail spans LEFT..RAIL_RIGHT
BAR_HEIGHT = 56           # top and bottom bars
OUTER_RADIUS = 90
INNER_RADIUS = 50
GAP = 12


def scaled(*values: float) -> tuple[int, ...]:
    return tuple(round(value * SUPERSAMPLE) for value in values)


def main() -> None:
    output = sys.argv[1]
    logo_path = sys.argv[2] if len(sys.argv) > 2 else os.path.expanduser('~/code/kitty/logo/kitty.png')

    canvas = Image.new('RGBA', scaled(SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    def block(left: float, top: float, right: float, bottom: float, color: str, radius: float = 0, corners=None) -> None:
        draw.rounded_rectangle(scaled(left, top, right, bottom), radius=radius * SUPERSAMPLE, fill=color, corners=corners)

    inner_top = TOP + BAR_HEIGHT
    inner_bottom = BOTTOM - BAR_HEIGHT
    pill = BAR_HEIGHT / 2 - 1  # Pillow rejects a radius of exactly half the height

    # Top elbow and the bar it hands off to.
    block(LEFT, TOP, 560, 455, TANGERINE, OUTER_RADIUS, corners=(True, False, False, False))
    block(560 + GAP, TOP, 700, inner_top, GOLD)
    block(700 + GAP, TOP, RIGHT, inner_top, PERIWINKLE, pill, corners=(False, True, True, False))

    # Left rail segments.
    block(LEFT, 455 + GAP, RAIL_RIGHT, 600, PERIWINKLE)
    block(LEFT, 600 + GAP, RAIL_RIGHT, 700, PINK)

    # Bottom elbow and its bar.
    block(LEFT, 700 + GAP, 520, BOTTOM, SKY, OUTER_RADIUS, corners=(False, False, False, True))
    block(520 + GAP, inner_bottom, 700, BOTTOM, TANGERINE)
    block(700 + GAP, inner_bottom, RIGHT, BOTTOM, GOLD, pill, corners=(False, True, True, False))

    # One black cutout gives both elbows their concave inner corner.
    block(RAIL_RIGHT, inner_top, SIZE, inner_bottom, BLACK, INNER_RADIUS, corners=(True, False, False, True))

    # The kitty logo, in the display area the frame encloses.
    logo = Image.open(logo_path).convert('RGBA')
    logo = logo.crop(logo.getchannel('A').getbbox())
    box_left, box_top, box_right, box_bottom = scaled(RAIL_RIGHT + 60, inner_top + 45, RIGHT - 20, inner_bottom - 45)
    scale = min((box_right - box_left) / logo.width, (box_bottom - box_top) / logo.height)
    logo = logo.resize((round(logo.width * scale), round(logo.height * scale)), Image.LANCZOS)
    position = ((box_left + box_right - logo.width) // 2, (box_top + box_bottom - logo.height) // 2)

    # Composite onto the black rounded square of the macOS icon grid.
    icon = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(icon).rounded_rectangle(scaled(100, 100, 924, 924), radius=185 * SUPERSAMPLE, fill=BLACK)
    shape = icon.getchannel('A')
    icon.alpha_composite(canvas)
    icon.alpha_composite(logo, position)
    icon.putalpha(shape)
    icon.resize((SIZE, SIZE), Image.LANCZOS).save(output)


if __name__ == '__main__':
    main()
