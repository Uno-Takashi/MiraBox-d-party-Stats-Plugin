"""The system clock, optionally sped up for the end-to-end test (DPARTY_STATS_TIME_SCALE).

Its monotonic time keeps counting while the computer sleeps, so the 60 s rule, Retry-After holds and the ages of
figures count a sleep: on Windows Python's time.monotonic already does (GetTickCount64); on macOS it does not
(mach_absolute_time), so CLOCK_MONOTONIC is used there, which Apple documents as continuing to increment while the
system is asleep (upstream: Apple's clock_gettime manual page; not tried on a Mac).

The time scale is honoured only with the simulator or a loopback base, never against d-party.net, so the real
plugin can never poll the real service faster than once a minute per resource (constitution II).
"""

from __future__ import annotations

import datetime as dt
import sys
import threading
import time
from collections.abc import Callable

TIME_SCALE_ENV = "DPARTY_STATS_TIME_SCALE"
MAX_SCALE = 1000.0


def sleep_counting_clock(platform: str = sys.platform) -> Callable[[], float]:
    if platform == "darwin":
        return lambda: time.clock_gettime(time.CLOCK_MONOTONIC)
    return time.monotonic


class SystemClock:
    def __init__(self, scale: float = 1.0, source: Callable[[], float] | None = None):
        self.scale = scale
        self._source = source or sleep_counting_clock()
        self._origin = self._source()

    def monotonic(self) -> float:
        return self._origin + (self._source() - self._origin) * self.scale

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
