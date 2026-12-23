"""A simulated d-party with invented figures (DPARTY_STATS_SIMULATOR=1): screenshots, the fake-Stream-Dock run and
trying the plugin without the network. It answers every resource with the shape of the real answer."""

from __future__ import annotations

import datetime as dt
import time
from collections.abc import Callable

from ...application.ports import Fetched
from ...domain.stats import Count, Resource, Series

_TOTALS = {  # invented: users, rooms, reactions per period
    1: (120, 40, 2_100),
    7: (900, 260, 15_400),
    30: (4_100, 1_150, 66_000),
    365: (52_827, 9_214, 486_301),
}
_ENTRIES = (70, 82, 95, 60, 110, 130, 90, 75, 88, 102, 140, 120, 66, 80, 99, 105, 118, 92, 70, 84, 96, 140, 120,
            88, 152, 171, 133, 110, 96, 64)  # fmt: skip
_ROOMS = tuple(10 + (i * 13) % 25 for i in range(29)) + (12,)


class SimulatedDParty:
    def __init__(self, minute: Callable[[], int] | None = None):
        self.minute = minute or (lambda: int(time.time() // 60))

    def fetch(self, resource: Resource, etag: str | None, last_modified: str | None) -> Fetched:
        wobble = self.minute() % 5
        if resource.key == "user-alive":
            return Fetched(Count(8 + wobble))
        if resource.key == "room-alive":
            return Fetched(Count(5 + wobble // 2))
        if resource.kind == "series":
            counts = _ENTRIES if resource.key == "entries-per-day" else _ROOMS
            today = dt.date.today()
            days = tuple((today - dt.timedelta(days=len(counts) - 1 - i), c) for i, c in enumerate(counts))
            return Fetched(Series(days))
        users, rooms, reactions = _TOTALS[resource.days or 365]
        name = resource.key.split(":", 1)[0]
        return Fetched(Count({"user-all": users, "room-all": rooms, "reaction-all": reactions}[name]))
