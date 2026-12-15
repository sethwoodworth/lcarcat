"""Shortening a label so it still reads when it will not fit.

A block-letter title costs about two columns per character, so on a narrow bar
the choice is not "label or no label" but "which shorter label". LCARS panels
abbreviate rather than truncate, and never with an ellipsis, which is a
typographic mark LCARS does not use.

The ladder, widest first, comes from one of two places:

1. **The agreed short forms** in :data:`SHORT_FORMS`, chosen by hand and
   following Trek usage where there is one: ``OPERATIONS -> OPS``. A name listed
   there takes exactly those forms, in that order.
2. **Otherwise, dropping words.** A name of several words loses its leading
   words one at a time, so the last word, usually the noun, is what remains:
   ``WORK QUEUE -> QUEUE``. A single word then falls back to its first three
   letters: ``QUEUE -> QUE``.

Words are never disemvowelled (``PLL RQSTS``). Seth's call, 2026-12-15: a word
with its vowels gone reads as a typo, not as LCARS.

``fit`` tries each rung and returns the first that fits, or ``None``. A caller
with ``None`` leaves the label off; it never clips one.
"""
from __future__ import annotations

from typing import Callable, Dict, Iterator, Optional, Tuple

#: Full name -> its shorter forms, widest first. Add to this rather than to the
#: rules: a name that shortens badly gets an entry here.
SHORT_FORMS: Dict[str, Tuple[str, ...]] = {
    "STELLAR CARTOGRAPHY": ("CARTOGRAPHY", "STR"),
    "PULL REQUESTS": ("PRS",),
    "ASTROMETRICS": ("ASTRO", "AST"),
    "HELIOCENTRIC": ("HELIO", "HEL"),
    "OPERATIONS": ("OPS",),
    "VIEWSCREEN": ("SCREEN", "SCR"),
    "SOL SYSTEM": ("SOL",),
    "STARDATE": ("SD",),
    "SENSORS": ("SEN",),
    "LIBRARY": ("LIB",),
    "METRICS": ("MET",),
    "ENGINEERING": ("ENG",),
    "TACTICAL": ("TAC",),
    "COMMUNICATIONS": ("COMMS",),
    "SCIENCE": ("SCI",),
}


def computed_forms(text: str) -> Iterator[str]:
    """The shorter forms of a name not in :data:`SHORT_FORMS`, widest first."""
    words = text.split()
    for start in range(1, len(words)):
        yield " ".join(words[start:])
    last = words[-1] if words else ""
    if len(last) > 3:
        yield last[:3]


def ladder(text: str) -> Iterator[str]:
    """The candidate labels, widest first, each distinct from the last."""
    text = text.strip()
    forms = SHORT_FORMS.get(text.upper())
    seen = set()
    for candidate in (text,) + (forms if forms is not None
                                else tuple(computed_forms(text))):
        candidate = candidate.strip()
        if candidate and candidate not in seen:
            seen.add(candidate)
            yield candidate


def fit(text: str, width_of: Callable[[str], int], available: int) -> Optional[str]:
    """The widest candidate that fits ``available``, or None if none does.

    ``width_of`` is whatever measures the label in the medium being drawn --
    cell columns for text, image columns for block letters.
    """
    for candidate in ladder(text):
        if width_of(candidate) <= available:
            return candidate
    return None
