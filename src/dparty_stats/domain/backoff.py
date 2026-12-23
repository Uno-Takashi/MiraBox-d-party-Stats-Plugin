"""The 60-second interval, the back-off after failures and the Retry-After clamp (constitution II)."""

from __future__ import annotations

import datetime as dt
import math
import re
from email.utils import parsedate_to_datetime

INTERVAL = 60.0  # seconds between two reads of one resource, at the least
SCHEDULE = (60.0, 120.0, 240.0, 480.0, 900.0)  # after the 1st, 2nd, ... consecutive failure
MAX_RETRY_AFTER = 3600.0

_SECONDS = re.compile(r"^\s*[0-9]+\s*$")


def delay_after(failures: int) -> float:
    """Seconds before the next read after `failures` consecutive failures (0: the normal interval)."""
    if failures <= 0:
        return INTERVAL
    return SCHEDULE[min(failures, len(SCHEDULE)) - 1]


def retry_after_seconds(header: str | None, now: dt.datetime) -> float | None:
    """A Retry-After header (seconds or an HTTP date) as seconds from `now`, clamped; None when unreadable."""
    if not header or not header.strip():
        return None
    if _SECONDS.match(header):
        return min(float(int(header)), MAX_RETRY_AFTER)
    try:
        when = parsedate_to_datetime(header.strip())
    except (TypeError, ValueError, IndexError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.UTC)
    return float(min(max(0, math.ceil((when - now).total_seconds())), MAX_RETRY_AFTER))


def wait_after(failures: int, retry_after: float | None) -> float:
    """The wait after a failure: the back-off, or longer when the service asked for it."""
    delay = delay_after(failures)
    if retry_after is None:
        return delay
    return max(delay, min(retry_after, MAX_RETRY_AFTER))
