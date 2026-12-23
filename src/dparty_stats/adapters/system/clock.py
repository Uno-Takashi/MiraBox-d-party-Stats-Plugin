"""The system clock, optionally sped up for the end-to-end test (DPARTY_STATS_TIME_SCALE).

The time scale is honoured only with the simulator or a loopback base, never against d-party.net, so the real
plugin can never poll the real service faster than once a minute per resource (constitution II).
"""

from __future__ import annotations

import datetime as dt
import threading
import time

TIME_SCALE_ENV = "DPARTY_STATS_TIME_SCALE"
MAX_SCALE = 1000.0


class SystemClock:
    def __init__(self, scale: float = 1.0):
        self.scale = scale
        self._origin = time.monotonic()

    def monotonic(self) -> float:
        return self._origin + (time.monotonic() - self._origin) * self.scale

    def now(self) -> dt.datetime:
        return dt.datetime.now(dt.UTC)

    def wait(self, event: threading.Event, seconds: float) -> bool:
        return event.wait(max(0.0, seconds) / self.scale)


def time_scale(configured: str | None, allowed: bool) -> tuple[float, str | None]:
    """The scale to use and a warning to log."""
    if not configured:
        return 1.0, None
    if not allowed:
        return 1.0, f"{TIME_SCALE_ENV} ignored: only with the simulator or a loopback base"
    try:
        scale = float(configured)
    except ValueError:
        return 1.0, f"{TIME_SCALE_ENV} ignored: not a number"
    if not 1.0 <= scale <= MAX_SCALE:
        return 1.0, f"{TIME_SCALE_ENV} ignored: not between 1 and {MAX_SCALE:g}"
    return scale, None
