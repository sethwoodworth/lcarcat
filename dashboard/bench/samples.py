"""Every dashboard widget, built on fixture data, for the bench.

``build(name, **options)`` returns the widget the registry calls ``name``,
holding data from ``bench/fixtures/`` and frozen so nothing replaces it: no
cache priming, no live refresh. ``options`` go to the widget's constructor, so a
page can ask for the columnar Jira list or the pill-style pull requests.

The fixtures, and what each one is chosen to show:

* ``jira.json``: invented work items. One each of in progress, blocked, in
  review, an epic, and backlog, plus one summary too long for any pane.
* ``pull-requests.json``: invented pull requests. Approved, changes requested
  with failing checks, a draft, a pending build, and one long title.
* ``dialamoon.json`` + ``moon.jpg``: a real NASA Dial-A-Moon frame and its data
  (public domain), for 2026-12-15 20:00 UTC.
* ``solar-conditions.json`` + ``sun.jpg``: a real NOAA space-weather payload and
  SDO frame (public domain), shrunk to 512 px.
* The orrery, sky and moon compute at :data:`MOMENT`, the moon frame's own
  time, from :data:`OBSERVER`, so the three agree with each other.
* The stardate shows :data:`CLOCK`, chosen for its wide digits.
* Telemetry shows one low meter, one near full, and no battery.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, TypeVar

from ..sources import dialamoon, ephemeris, github, jira, solar, system
from ..widgets import (JiraWidget, MoonWidget, OrreryWidget,
                       PullRequestWidget, SkyWidget, SolWidget, StardateWidget,
                       TelemetryWidget, Widget)
from .parts import FIXTURES, MOON_IMAGE

SUN_IMAGE = FIXTURES / "sun.jpg"

#: When the fixture sky is computed: the moon frame's own timestamp.
MOMENT = datetime(2026, 12, 15, 20, 0, tzinfo=timezone.utc)
#: Where it is computed from. A public landmark, not anyone's location.
OBSERVER = ephemeris.Observer("GREENWICH", 51.4769, -0.0005)
#: What the stardate shows: 23:58:47 has the widest digits.
CLOCK = datetime(2026, 12, 15, 23, 58, 47)


def _load(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


#: The widgets that compute from an observer at a moment.
Ephemeris = TypeVar("Ephemeris", OrreryWidget, SkyWidget, MoonWidget)


def _at_moment(widget: Ephemeris) -> Ephemeris:
    """An ephemeris widget computing once, in the background, at MOMENT.

    Not frozen: the computation is the point. It is fixed by the moment and
    place, so it comes out the same every run.
    """
    widget.observer = OBSERVER
    widget.fixed_julian_day = ephemeris.julian_day(MOMENT)
    widget.refresh_interval = None
    return widget


def build_jira(**options: Any) -> JiraWidget:
    document = _load("jira.json")
    widget = JiraWidget(allow_live=False, **options)
    items = [item for item in (jira.parse_item(row) for row in document["items"])
             if item]
    widget.queue = jira.WorkItemQueue(items=items, jql=document["jql"], live=True)
    return widget.freeze()


def build_pull_requests(**options: Any) -> PullRequestWidget:
    document = _load("pull-requests.json")
    widget = PullRequestWidget(allow_live=False, **options)
    widget.queues = github.PullRequestQueues(
        mine=[github.PullRequest(**row) for row in document["mine"]],
        awaiting_my_review=[github.PullRequest(**row)
                            for row in document["awaiting_my_review"]],
        live=True)
    return widget.freeze()


def build_moon(**options: Any) -> MoonWidget:
    widget = MoonWidget(**options)
    frame = dialamoon._from_payload(_load("dialamoon.json"), live=True)
    widget.frame = frame.with_image(MOON_IMAGE) if frame else None
    # The frame is the fixture; the refresh only computes the local state.
    widget.use_nasa_image = False
    return _at_moment(widget)


def build_sol(**options: Any) -> SolWidget:
    widget = SolWidget(allow_live=False, **options)
    widget.conditions = solar._parse(_load("solar-conditions.json"),
                                     widget.channel, image_path=SUN_IMAGE,
                                     live=True)
    return widget.freeze()


def build_stardate(**options: Any) -> StardateWidget:
    widget = StardateWidget(**options)
    widget.moment = CLOCK
    return widget.freeze()


#: A load curve with a rise and a fall in it, so the sparkline has a shape.
LOAD_HISTORY: List[float] = [0.12, 0.14, 0.13, 0.18, 0.22, 0.31, 0.45, 0.52,
                             0.48, 0.40, 0.36, 0.33, 0.29, 0.35, 0.41, 0.38,
                             0.27, 0.21, 0.19, 0.16, 0.15, 0.17, 0.14, 0.12]


def build_telemetry(**options: Any) -> TelemetryWidget:
    widget = TelemetryWidget(**options)
    gigabyte = 1024 ** 3
    widget.reading = system.Telemetry(
        load_average=(1.1, 1.6, 1.4), cpu_count=8,
        memory_used_bytes=4 * gigabyte, memory_total_bytes=32 * gigabyte,
        disk_used_bytes=471 * gigabyte, disk_total_bytes=500 * gigabyte,
        battery_percent=None, battery_charging=None,
        uptime_seconds=3 * 86400 + 4 * 3600, hostname="BENCH")
    for value in LOAD_HISTORY:
        widget.load_history.push(value)
    return widget.freeze()


SAMPLES: Dict[str, Callable[..., Widget]] = {
    "orrery": lambda **options: _at_moment(OrreryWidget(**options)),
    "sky": lambda **options: _at_moment(SkyWidget(**options)),
    "moon": build_moon,
    "sol": build_sol,
    "jira": build_jira,
    "pull-requests": build_pull_requests,
    "stardate": build_stardate,
    "telemetry": build_telemetry,
}


def build(name: str, **options: Any) -> Widget:
    try:
        factory = SAMPLES[name]
    except KeyError:
        raise KeyError("no bench sample for widget %r; available: %s"
                       % (name, ", ".join(SAMPLES)))
    return factory(**options)


def names() -> List[str]:
    return list(SAMPLES)
