"""Per-action rules: settings, resources, knob steps, page addresses, states (data-model.md Settings, States)."""

from __future__ import annotations

import pytest

from dparty_stats.domain import controls, stats
from dparty_stats.domain.controls import Settings, read_settings

# --- settings (data-model.md Settings.show, metric, days, series, window, theme) ---


def test_defaults():
    assert read_settings({}) == Settings(
        show="both", metric="users", days=365, series="entries", window=7, theme="mono"
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ({"show": "users"}, {"show": "users"}),
        ({"show": "rooms"}, {"show": "rooms"}),
        ({"metric": "reactions"}, {"metric": "reactions"}),
        ({"metric": "rooms"}, {"metric": "rooms"}),
        ({"days": "30"}, {"days": 30}),
        ({"days": 7}, {"days": 7}),
        ({"days": "1"}, {"days": 1}),
        ({"series": "rooms"}, {"series": "rooms"}),
        ({"window": "30"}, {"window": 30}),
        ({"window": 7}, {"window": 7}),
        ({"theme": "red"}, {"theme": "red"}),
    ],
)
def test_valid_values_are_kept(raw, expected):
    settings = read_settings(raw)
    for key, value in expected.items():
        assert getattr(settings, key) == value


@pytest.mark.parametrize(
    "raw",
    [
        {"show": "everyone"},
        {"show": None},
        {"metric": "effects"},
        {"days": "2"},
        {"days": 0},
        {"days": "365 "},
        {"days": "30\n"},
        {"days": True},
        {"days": 7.0},
        {"days": "abc"},
        {"days": [7]},
        {"series": "reactions"},
        {"window": "14"},
        {"window": True},
        {"theme": "neon"},
        {"theme": 1},
    ],
)
def test_anything_else_falls_back_to_the_default(raw):
    assert read_settings(raw) == Settings()


def test_settings_to_save_keep_the_property_inspectors_string_form():
    saved = controls.settings_to_save({"days": "7", "theme": "red", "other": "kept"}, Settings(days=30, theme="red"))
    assert saved == {"days": "30", "theme": "red", "other": "kept"}
    saved = controls.settings_to_save({}, Settings(window=30))
    assert saved == {"window": "30"}


# --- resources ---


def test_live_resources():
    assert controls.resources("live", "Knob", Settings(show="users")) == [stats.USER_ALIVE, stats.ROOM_ALIVE]
    assert controls.resources("live", "Keypad", Settings()) == [stats.USER_ALIVE, stats.ROOM_ALIVE]
    assert controls.resources("live", "Keypad", Settings(show="users")) == [stats.USER_ALIVE]
    assert controls.resources("live", "Keypad", Settings(show="rooms")) == [stats.ROOM_ALIVE]


def test_totals_resources():
    assert controls.resources("totals", "Knob", Settings(days=30, metric="rooms")) == [
        stats.user_all(30),
        stats.room_all(30),
        stats.reaction_all(30),
    ]
    assert controls.resources("totals", "Keypad", Settings(days=7, metric="reactions")) == [stats.reaction_all(7)]
    assert controls.resources("totals", "Keypad", Settings()) == [stats.user_all(365)]


def test_trend_resources():
    assert controls.resources("trend", "Knob", Settings()) == [stats.ENTRIES_PER_DAY]
    assert controls.resources("trend", "Keypad", Settings(series="rooms", window=30)) == [stats.ROOMS_PER_DAY]


def test_unknown_actions_have_no_resources():
    assert controls.resources("other", "Knob", Settings()) == []


# --- knob steps ---


@pytest.mark.parametrize(
    ("days", "ticks", "after"),
    [(365, -1, 30), (30, -1, 7), (7, -1, 1), (1, -1, 1), (1, 1, 7), (30, 1, 365), (365, 1, 365), (365, -2, 7),
     (365, -9, 1), (1, 3, 365), (30, 0, 30)],
)  # fmt: skip
def test_totals_knob_steps_and_stops_at_the_ends(days, ticks, after):
    assert controls.turn("totals", Settings(days=days), ticks).days == after


@pytest.mark.parametrize(("window", "ticks", "after"), [(7, 1, 30), (30, 1, 30), (30, -1, 7), (7, -1, 7), (7, 0, 7)])
def test_trend_knob_switches_the_window_and_stops(window, ticks, after):
    assert controls.turn("trend", Settings(window=window), ticks).window == after


def test_live_knob_ignores_turns():
    assert controls.turn("live", Settings(), 3) == Settings()


# --- page addresses ---


def test_pages():
    assert controls.page("live", Settings()) == "https://d-party.net/stats"
    assert controls.page("totals", Settings(days=30)) == "https://d-party.net/stats?days=30"
    assert controls.page("trend", Settings(window=7)) == "https://d-party.net/stats?days=7"


# --- states (has a reading, last attempt failed) ---


@pytest.mark.parametrize(
    ("parts", "state"),
    [
        ([(True, False), (True, False)], "ok"),
        ([(False, False)], "loading"),
        ([(True, False), (False, False)], "loading"),
        ([(True, True), (True, False)], "stale"),
        ([(False, True)], "offline"),
        ([(False, True), (False, False)], "offline"),
        ([(True, True), (False, True)], "offline"),
        ([], "loading"),
    ],
)
def test_states(parts, state):
    assert controls.state(parts) == state


# --- bars ---


def test_bars_are_relative_to_the_largest():
    assert controls.bars((5, 10, 0)) == (0.5, 1.0, 0.0)
    assert controls.bars((0, 0)) == (0.0, 0.0)
    assert controls.bars(()) == ()
