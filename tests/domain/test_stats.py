"""Resources and the parsing of d-party's answers (data-model.md Resource, Count, Series)."""

import datetime as dt
import json

import pytest

from dparty_stats.domain import stats
from dparty_stats.domain.stats import Count, Series, UnexpectedAnswer, parse


def test_the_live_resources():
    assert stats.USER_ALIVE.key == "user-alive" and stats.USER_ALIVE.days is None
    assert stats.USER_ALIVE.path == "/api/v1/statistics/user-alive-count"
    assert stats.ROOM_ALIVE.path == "/api/v1/statistics/room-alive-count"
    assert stats.USER_ALIVE.target == "/api/v1/statistics/user-alive-count"
    assert stats.USER_ALIVE.kind == stats.ROOM_ALIVE.kind == "count"


@pytest.mark.parametrize("days", stats.PERIODS)
def test_the_period_resources(days):
    assert stats.user_all(days).key == f"user-all:{days}"
    assert stats.room_all(days).key == f"room-all:{days}"
    assert stats.reaction_all(days).key == f"reaction-all:{days}"
    assert stats.user_all(days).target == f"/api/v1/statistics/user-all-count?days={days}"
    assert stats.reaction_all(days).path == "/api/v1/statistics/reaction-all-count"
    assert stats.room_all(days).kind == "count"


@pytest.mark.parametrize("days", [0, 2, 365 + 1, -7])
def test_only_the_plugin_periods_make_resources(days):
    with pytest.raises(ValueError):
        stats.user_all(days)


def test_the_series_are_always_read_for_thirty_days():
    assert stats.ENTRIES_PER_DAY.target == "/api/v1/statistics/active-user-per-day?days=30"
    assert stats.ROOMS_PER_DAY.target == "/api/v1/statistics/active-room-per-day?days=30"
    assert stats.ENTRIES_PER_DAY.kind == stats.ROOMS_PER_DAY.kind == "series"
    assert stats.ENTRIES_PER_DAY.key == "entries-per-day" and stats.ROOMS_PER_DAY.key == "rooms-per-day"


def test_every_resource_is_listed_once():
    keys = [r.key for r in stats.all_resources()]
    assert len(keys) == len(set(keys)) == 2 + 3 * 4 + 2


def _body(value) -> bytes:
    return json.dumps(value).encode()


@pytest.mark.parametrize("n", [0, 10, 52827, 10**12 - 1])
def test_a_count_is_parsed(n):
    assert parse(stats.USER_ALIVE, _body({"data": {"count": n}})) == Count(n)


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"<html>Bad gateway</html>",
        b"\xff\xfe",
        _body([]),
        _body({}),
        _body({"data": None}),
        _body({"data": {}}),
        _body({"data": {"count": "10"}}),
        _body({"data": {"count": 1.5}}),
        _body({"data": {"count": True}}),
        _body({"data": {"count": -1}}),
        _body({"data": {"count": 10**12}}),
        _body({"data": [{"day": "2026-12-24", "count": 1}]}),
        _body({"message": "days must be an integer from 1 to 365"}),  # the shape of d-party's 400 answer
    ],
)
def test_an_unexpected_count_is_refused(body):
    with pytest.raises(UnexpectedAnswer):
        parse(stats.USER_ALIVE, body)


def _days(*counts, end=dt.date(2026, 12, 24)):
    start = end - dt.timedelta(days=len(counts) - 1)
    return [{"day": (start + dt.timedelta(days=i)).isoformat(), "count": c} for i, c in enumerate(counts)]


def test_a_series_is_parsed_and_today_is_its_last_day():
    series = parse(stats.ENTRIES_PER_DAY, _body({"data": _days(5, 0, 7)}))
    assert isinstance(series, Series)
    assert series.days == (
        (dt.date(2026, 12, 22), 5),
        (dt.date(2026, 12, 23), 0),
        (dt.date(2026, 12, 24), 7),
    )
    assert series.today == 7


def test_a_window_is_the_last_days_padded_with_zeros_before_the_first():
    series = parse(stats.ENTRIES_PER_DAY, _body({"data": _days(*range(1, 31))}))
    assert series.window(7) == (24, 25, 26, 27, 28, 29, 30)
    assert series.window(30) == tuple(range(1, 31))
    short = parse(stats.ENTRIES_PER_DAY, _body({"data": _days(4, 5, 6)}))
    assert short.window(7) == (0, 0, 0, 0, 4, 5, 6)


@pytest.mark.parametrize(
    "data",
    [
        [],
        None,
        {"day": "2026-12-24", "count": 1},
        [{"day": "2026-12-24"}],
        [{"count": 1}],
        [{"day": "24/12/2026", "count": 1}],
        [{"day": "2026-12-24\n", "count": 1}],
        [{"day": "2026-02-30", "count": 1}],
        [{"day": 20261224, "count": 1}],
        [{"day": "2026-12-24", "count": -3}],
        [{"day": "2026-12-24", "count": False}],
        _days(1, 2)[::-1],  # not oldest first
        _days(1) + _days(2),  # the same day twice
        _days(*([1] * 401)),
    ],
)
def test_an_unexpected_series_is_refused(data):
    with pytest.raises(UnexpectedAnswer):
        parse(stats.ENTRIES_PER_DAY, _body({"data": data}))


def test_four_hundred_days_are_still_accepted():
    assert len(parse(stats.ENTRIES_PER_DAY, _body({"data": _days(*([1] * 400))})).days) == 400
