"""Readings and settings into view models (data-model.md View models, States)."""

from __future__ import annotations

import datetime as dt

from dparty_stats.application.presenter import present
from dparty_stats.application.scheduler import View
from dparty_stats.domain.controls import Settings
from dparty_stats.domain.stats import Count, Series


def ok(n):
    return View(Count(n), False, 5.0)


def series(*counts):
    end = dt.date(2026, 12, 24)
    return Series(tuple((end - dt.timedelta(days=len(counts) - 1 - i), c) for i, c in enumerate(counts)))


NOTHING = View(None, False, None)
OFFLINE = View(None, True, None)


def views(table):
    return lambda resource: table.get(resource.key, NOTHING)


def test_live_knob_ok():
    model = present("live", "Knob", Settings(theme="red"), views({"user-alive": ok(10), "room-alive": ok(6)}))
    assert model == {
        "kind": "live-knob",
        "users": ("10",),
        "rooms": ("6",),
        "state": "ok",
        "note": "",
        "theme": "red",
    }


def test_live_key_shows_what_was_chosen():
    model = present("live", "Keypad", Settings(show="users"), views({"user-alive": ok(1234)}))
    assert model["kind"] == "live-key" and model["show"] == "users"
    assert model["users"] == ("1,234", "1.234k", "1.23k") and model["rooms"] == ("--",) and model["state"] == "ok"


def test_loading_offline_and_stale():
    assert present("live", "Knob", Settings(), views({}))["state"] == "loading"
    model = present("live", "Knob", Settings(), views({"user-alive": OFFLINE, "room-alive": OFFLINE}))
    assert model["state"] == "offline" and model["note"] == "OFFLINE" and model["users"] == ("--",)
    stale = {"user-alive": View(Count(10), True, 185.0), "room-alive": View(Count(6), False, 20.0)}
    model = present("live", "Knob", Settings(), views(stale))
    assert model["state"] == "stale" and model["note"] == "3m ago" and model["users"] == ("10",)


def test_totals_knob():
    table = {"user-all:30": ok(4100), "room-all:30": ok(1150), "reaction-all:30": ok(66000)}
    model = present("totals", "Knob", Settings(days=30), views(table))
    assert model == {
        "kind": "totals-knob",
        "period_label": "30 DAYS",
        "period_index": 2,
        "users": ("4,100", "4.1k"),
        "rooms": ("1,150", "1.15k"),
        "reactions": ("66,000", "66k"),
        "state": "ok",
        "note": "",
        "theme": "mono",
    }


def test_totals_knob_on_a_period_not_read_yet_draws_dashes():
    model = present("totals", "Knob", Settings(days=1), views({}))
    assert model["period_label"] == "1 DAY" and model["period_index"] == 0
    assert model["users"] == model["rooms"] == model["reactions"] == ("--",) and model["state"] == "loading"


def test_totals_key():
    model = present("totals", "Keypad", Settings(days=365, metric="reactions"), views({"reaction-all:365": ok(486301)}))
    assert model == {
        "kind": "totals-key",
        "period_label": "365 DAYS",
        "metric_label": "reactions",
        "value": ("486,301", "486.3k", "486k"),
        "state": "ok",
        "note": "",
        "theme": "mono",
    }


def test_trend_knob_seven_and_thirty_days():
    reading = View(series(*range(1, 31)), False, 1.0)
    model = present("trend", "Knob", Settings(), views({"entries-per-day": reading}))
    assert model["kind"] == "trend-knob" and model["series_label"] == "ENTRIES" and model["window_label"] == "7 DAYS"
    assert model["window_short"] == "7D" and model["today"] == ("30",)
    assert model["bars"] == tuple(round(n / 30, 4) for n in range(24, 31))
    model = present("trend", "Knob", Settings(window=30), views({"entries-per-day": reading}))
    assert len(model["bars"]) == 30 and model["window_label"] == "30 DAYS" and model["window_short"] == "30D"


def test_trend_key_on_rooms_with_a_short_history():
    model = present(
        "trend", "Keypad", Settings(series="rooms"), views({"rooms-per-day": View(series(2, 4), False, 1.0)})
    )
    assert model["kind"] == "trend-key" and model["series_label"] == "ROOMS"
    assert model["bars"] == (0.0, 0.0, 0.0, 0.0, 0.0, 0.5, 1.0) and model["today"] == ("4",)


def test_trend_without_a_reading_has_no_bars():
    model = present("trend", "Knob", Settings(), views({"entries-per-day": OFFLINE}))
    assert model["bars"] is None and model["today"] == ("--",) and model["state"] == "offline"


def test_a_reading_older_than_two_minutes_is_stale_until_read_again():
    table = {"user-alive": View(Count(10), False, 3 * 3600.0), "room-alive": View(Count(6), False, 3 * 3600.0)}
    model = present("live", "Knob", Settings(), views(table))
    assert model["state"] == "stale" and model["note"] == "3h ago" and model["users"] == ("10",)
    fresh = {"user-alive": View(Count(10), False, 119.0), "room-alive": View(Count(6), False, 1.0)}
    assert present("live", "Knob", Settings(), views(fresh))["state"] == "ok"


def test_stale_age_is_the_oldest_reading():
    table = {
        "user-all:365": View(Count(1), True, 4000.0),
        "room-all:365": View(Count(1), False, 30.0),
        "reaction-all:365": View(Count(1), False, 30.0),
    }
    assert present("totals", "Knob", Settings(), views(table))["note"] == "1h ago"
