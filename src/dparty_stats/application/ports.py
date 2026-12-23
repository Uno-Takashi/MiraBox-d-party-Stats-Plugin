"""Ports: what the application needs from the outside, as protocols the adapters implement."""

from __future__ import annotations

import datetime as dt
import threading
from dataclasses import dataclass
from typing import Protocol

from ..domain.stats import Count, Resource, Series


@dataclass(frozen=True)
class Fetched:
    """A good answer: a reading, or None for 304 Not Modified; the validators to send back next time."""

    reading: Count | Series | None
    etag: str | None = None
    last_modified: str | None = None


class FetchFailed(Exception):
    """A failed read. `reason` is safe to log (a status code or an error kind, never an address or a body)."""

    def __init__(self, reason: str, retry_after: str | None = None):
        super().__init__(reason)
        self.reason = reason
        self.retry_after = retry_after  # the raw Retry-After header of a 429 or 503, if any


class StatsSource(Protocol):
    def fetch(self, resource: Resource, etag: str | None, last_modified: str | None) -> Fetched:
        """Read one resource; raise FetchFailed on any failure."""


class Clock(Protocol):
    def monotonic(self) -> float:
        """Seconds that only go forward and keep counting while the computer sleeps (intervals, ages)."""

    def now(self) -> dt.datetime:
        """The wall clock in UTC (for Retry-After dates)."""

    def wait(self, event: threading.Event, seconds: float) -> bool:
        """Block until `event` is set or `seconds` of this clock have passed; whether the event was set."""


class Browser(Protocol):
    def open(self, url: str) -> bool:
        """Open a page; whether a browser was started."""


class Log(Protocol):
    def info(self, message: str) -> None: ...
    def warning(self, message: str) -> None: ...
    def error(self, message: str) -> None: ...
