"""Resources (one statistic for one period) and the parsing of d-party's answers (data-model.md)."""

from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass

PERIODS = (1, 7, 30, 365)  # the totals periods, shortest first (the knob's order)
WINDOWS = (7, 30)  # the trend windows
SERIES_DAYS = 30  # the per-day series are always read for 30 days; 7 days are the last 7 of them
MAX_COUNT = 10**12
MAX_SERIES = 400

_PREFIX = "/api/v1/statistics/"
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


@dataclass(frozen=True)
class Resource:
    key: str
    path: str
    days: int | None
    kind: str  # "count" or "series"

    @property
    def target(self) -> str:
        """The path and query to request."""
        return self.path if self.days is None else f"{self.path}?days={self.days}"


USER_ALIVE = Resource("user-alive", _PREFIX + "user-alive-count", None, "count")
ROOM_ALIVE = Resource("room-alive", _PREFIX + "room-alive-count", None, "count")
ENTRIES_PER_DAY = Resource("entries-per-day", _PREFIX + "active-user-per-day", SERIES_DAYS, "series")
ROOMS_PER_DAY = Resource("rooms-per-day", _PREFIX + "active-room-per-day", SERIES_DAYS, "series")


def _period(name: str, endpoint: str, days: int) -> Resource:
    if days not in PERIODS:
        raise ValueError(f"no such period: {days}")
    return Resource(f"{name}:{days}", _PREFIX + endpoint, days, "count")


def user_all(days: int) -> Resource:
    return _period("user-all", "user-all-count", days)


def room_all(days: int) -> Resource:
    return _period("room-all", "room-all-count", days)


def reaction_all(days: int) -> Resource:
    return _period("reaction-all", "reaction-all-count", days)


def all_resources() -> list[Resource]:
    period = [make(days) for days in PERIODS for make in (user_all, room_all, reaction_all)]
    return [USER_ALIVE, ROOM_ALIVE, *period, ENTRIES_PER_DAY, ROOMS_PER_DAY]


class UnexpectedAnswer(ValueError):
    """An answer that is not what the contract says: a failed read, nothing drawn from it."""


@dataclass(frozen=True)
class Count:
    value: int


@dataclass(frozen=True)
class Series:
    days: tuple[tuple[dt.date, int], ...]  # oldest first; the last is d-party's today

    @property
    def today(self) -> int:
        return self.days[-1][1]

    def window(self, length: int) -> tuple[int, ...]:
        """The last `length` daily counts, with zeros before d-party's first day."""
        counts = tuple(count for _, count in self.days[-length:])
        return (0,) * (length - len(counts)) + counts


def _count(value: object) -> int:
    if type(value) is not int or not 0 <= value < MAX_COUNT:
        raise UnexpectedAnswer("a count is not a whole number from 0")
    return value


def _day(value: object) -> dt.date:
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        raise UnexpectedAnswer("a day is not YYYY-MM-DD")
    try:
        return dt.date.fromisoformat(value)
    except ValueError as e:
        raise UnexpectedAnswer("a day is not a date") from e


def parse(resource: Resource, body: bytes) -> Count | Series:
    """The reading in an answer's body; UnexpectedAnswer for anything else."""
    try:
        data = json.loads(body.decode("utf-8"))["data"]
    except (UnicodeDecodeError, ValueError, TypeError, KeyError) as e:
        raise UnexpectedAnswer("not the expected JSON") from e
    if resource.kind == "count":
        if not isinstance(data, dict):
            raise UnexpectedAnswer("no count")
        return Count(_count(data.get("count")))
    if not isinstance(data, list) or not 1 <= len(data) <= MAX_SERIES:
        raise UnexpectedAnswer("no series")
    days = []
    for item in data:
        if not isinstance(item, dict):
            raise UnexpectedAnswer("a series item is not an object")
        days.append((_day(item.get("day")), _count(item.get("count"))))
    if any(later <= earlier for (earlier, _), (later, _) in zip(days, days[1:], strict=False)):
        raise UnexpectedAnswer("the days are not in order")
    return Series(tuple(days))
