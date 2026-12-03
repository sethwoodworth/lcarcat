"""Bake the images the two-row kitty tab bar places, for kitty/tab_bar_images.py.

kitty's own Python has no Pillow, so the tab bar cannot draw a block-letter
label itself. It runs this instead, and gets back the paths of PNGs made by the
same AssetLibrary the dashboard uses -- so a tab title and a dashboard panel
title are the same letterforms at the same size.

    echo '{"labels": [{"prefix": "01-", "text": "ZSH", "colors": ["ff9900"]}], "caps": ["ff9900"]}' \\
      | uv run --quiet --with pillow python -m dashboard.tools.tab_bar_assets 19 38 /tmp/cache

Each label comes back as its whole abbreviation ladder (dashboard/labels.py),
widest first, so the tab bar can pick the widest one that fits its budget
without calling back here.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from ..assets import Asset, AssetLibrary, CellSize
from ..labels import ladder
from ..palette import CANVAS, from_hex

ROWS = 2


def _describe(asset: Asset, text: str = "") -> dict:
    return {"path": str(asset.path), "columns": asset.columns, "rows": asset.rows, "text": text}


def main() -> None:
    cell_size = CellSize(int(sys.argv[1]), int(sys.argv[2]))
    library = AssetLibrary(cell_size, Path(sys.argv[3]))
    request = json.load(sys.stdin)

    labels: dict = {}
    for label in request.get("labels", ()):
        # The prefix (a tab's "NN-" index) is not abbreviated with the name: the
        # ladder would otherwise read "01-ZSH" as one word and shorten the name
        # away before the number.
        prefix = label.get("prefix", "")
        by_color = labels.setdefault(prefix + label["text"], {})
        for color in label["colors"]:
            by_color[color] = [
                _describe(library.block_text(prefix + candidate, from_hex(color), CANVAS, rows=ROWS),
                          prefix + candidate)
                for candidate in ladder(label["text"].upper())
            ]

    caps = {
        color: {
            facing: _describe(library.cap(from_hex(color), rows=ROWS, facing=facing))
            for facing in ("left", "right")
        }
        for color in request.get("caps", ())
    }
    json.dump({"labels": labels, "caps": caps}, sys.stdout)


if __name__ == "__main__":
    main()
