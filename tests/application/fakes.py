"""In-memory stand-ins for the ports."""

from __future__ import annotations

import datetime as dt
import threading
from collections.abc import Callable

from dparty_stats.application.ports import Fetched, FetchFailed
from dparty_stats.domain.stats import Count, Resource, Series

START = dt.datetime(2026, 12, 24, 3, 0, 0, tzinfo=dt.UTC)


class FakeClock:
    def __init__(self) -> None:
        self.t = 1000.0

    def monotonic(self) -> float:
        return self.t

    def now(self) -> dt.datetime:
        return START + dt.timedelta(seconds=self.t - 1000.0)

    def advance(self, seconds: float) -> None:
        self.t += seconds

    def wait(self, event: threading.Event, seconds: float) -> bool:
        return event.wait(0.001)


class FakeSource:
    """Answers from a table: a reading, a FetchFailed, or a callable (resource, etag, last_modified) -> Fetched."""

    def __init__(self, clock: FakeClock | None = None) -> None:
        self.answers: dict[str, object] = {}
        self.calls: list[tuple[str, str | None, str | None, float | None]] = []
        self.clock = clock
        self.during: Callable[[], None] | None = None  # runs inside fetch (to change things mid-request)

    def fetch(self, resource: Resource, etag: str | None, last_modified: str | None) -> Fetched:
        self.calls.append((resource.key, etag, last_modified, self.clock.monotonic() if self.clock else None))
        if self.during:
            self.during()
        answer = self.answers.get(resource.key, FetchFailed("no answer"))
        if callable(answer):
            return answer(resource, etag, last_modified)
        if isinstance(answer, FetchFailed):
            raise answer
        if isinstance(answer, Fetched):
            return answer
        assert isinstance(answer, Count | Series)
        return Fetched(answer)

    def keys(self) -> list[str]:
        return [key for key, *_ in self.calls]


class FakeLog:
    def __init__(self) -> None:
        self.lines: list[tuple[str, str]] = []

    def info(self, message: str) -> None:
        self.lines.append(("info", message))

    def warning(self, message: str) -> None:
        self.lines.append(("warning", message))

    def error(self, message: str) -> None:
        self.lines.append(("error", message))


class FakeBrowser:
    def __init__(self, works: bool = True) -> None:
        self.opened: list[str] = []
        self.works = works

    def open(self, url: str) -> bool:
        self.opened.append(url)
        return self.works
