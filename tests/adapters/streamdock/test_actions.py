"""The actions on Stream Dock events (contracts/streamdock.md; spec stories 1 to 3).

The real scheduler runs on a fake clock and an in-memory source; pictures are replaced by the JSON of their view
model so the tests can read what would be drawn.
"""

from __future__ import annotations

import json

import pytest

from dparty_stats.adapters.streamdock.actions import Services, StatsAction, action_factory
from dparty_stats.application.ports import FetchFailed
from dparty_stats.application.scheduler import SETTLE, Scheduler
from dparty_stats.domain import stats
from dparty_stats.domain.stats import Count
from tests.application.fakes import FakeBrowser, FakeClock, FakeLog, FakeSource

PREFIX = "com.unotakashi.d-party-stats."


class FakePlugin:
    def __init__(self):
        self.sent: list[dict] = []

    def send(self, message: dict) -> None:
        self.sent.append(message)

    def images(self, context: str) -> list[dict]:
        return [
            json.loads(m["payload"]["image"]) for m in self.sent if m["event"] == "setImage" and m["context"] == context
        ]

    def events(self, event: str) -> list[dict]:
        return [m for m in self.sent if m["event"] == event]


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def source(clock):
    s = FakeSource(clock)
    s.answers = {r.key: Count(i + 1) for i, r in enumerate(stats.all_resources()) if r.kind == "count"}
    s.answers.update({"user-alive": Count(10), "room-alive": Count(6)})
    return s


@pytest.fixture
def browser():
    return FakeBrowser()


@pytest.fixture
def services(source, clock, browser):
    return Services(Scheduler(source, clock, FakeLog()), browser, FakeLog(), picture=json.dumps)


@pytest.fixture
def plugin():
    return FakePlugin()


def place(services, plugin, action="live", controller="Knob", settings=None, context="c1") -> StatsAction:
    made = action_factory(services)(PREFIX + action, context, settings or {}, plugin)
    made.controller = controller
    made.on_appeared()
    return made


def settle(services, clock):
    clock.advance(SETTLE)
    while services.scheduler.run_once():
        pass


def test_unknown_actions_are_not_made(services, plugin):
    assert action_factory(services)(PREFIX + "other", "c", {}, plugin) is None


def test_live_knob_draws_dashes_then_the_figures(services, plugin, clock):
    place(services, plugin)
    assert plugin.events("setTitle") == [{"event": "setTitle", "context": "c1", "payload": {"title": "", "target": 0}}]
    assert plugin.images("c1")[0]["state"] == "loading" and plugin.images("c1")[0]["users"] == ["--"]
    settle(services, clock)
    last = plugin.images("c1")[-1]
    assert last["kind"] == "live-knob" and last["users"] == ["10"] and last["rooms"] == ["6"] and last["state"] == "ok"


def test_the_same_picture_is_not_sent_twice(services, plugin, clock, source):
    action = place(services, plugin)
    settle(services, clock)
    count = len(plugin.images("c1"))
    action.redraw()
    clock.advance(60)
    services.scheduler.run_once()
    services.scheduler.run_once()  # the same figures again
    assert len(plugin.images("c1")) == count


def test_a_change_is_drawn_after_the_next_read(services, plugin, clock, source):
    place(services, plugin, controller="Keypad", settings={"show": "users"})
    settle(services, clock)
    source.answers["user-alive"] = Count(12)
    clock.advance(60)
    services.scheduler.run_once()
    last = plugin.images("c1")[-1]
    assert last["kind"] == "live-key" and last["show"] == "users" and last["users"] == ["12"]


@pytest.mark.parametrize(
    ("action", "settings", "page"),
    [
        ("live", {}, "https://d-party.net/stats"),
        ("totals", {"days": "30"}, "https://d-party.net/stats?days=30"),
        ("trend", {"window": "30"}, "https://d-party.net/stats?days=30"),
    ],
)
def test_presses_open_the_stats_page(services, plugin, browser, source, clock, action, settings, page):
    knob = place(services, plugin, action, "Knob", settings, "knob")
    key = place(services, plugin, action, "Keypad", settings, "key")
    settle(services, clock)
    clock.advance(30)  # mid-minute: a press that subscribed or woke the scheduler would change the next read
    source.calls.clear()
    due = services.scheduler.next_wake()
    knob.on_dial_up({})
    knob.on_touch_tap({})
    key.on_key_up({})
    key.on_key_down({})  # act on release only
    knob.on_dial_down({})
    assert browser.opened == [page, page, page]
    assert services.scheduler.next_wake() == due  # a press changes nothing about the reads
    assert services.scheduler.run_once() is False and source.calls == []  # and sends nothing to d-party


def test_a_press_without_a_browser_flashes_an_alert(services, plugin, browser):
    browser.works = False
    place(services, plugin, controller="Keypad").on_key_up({})
    assert plugin.events("showAlert") == [{"event": "showAlert", "context": "c1"}]


def test_the_live_knob_ignores_turns(services, plugin, clock, source):
    action = place(services, plugin)
    settle(services, clock)
    clock.advance(30)
    before, due = len(plugin.sent), services.scheduler.next_wake()
    action.on_dial_rotate({"ticks": 3})
    assert services.scheduler.next_wake() == due  # no new subscription, nothing pulled forward
    assert len(plugin.sent) == before and plugin.events("setSettings") == []


def test_the_totals_knob_steps_saves_and_clamps(services, plugin, clock, source):
    action = place(services, plugin, "totals", settings={"days": "365", "theme": "red"})
    settle(services, clock)
    action.on_dial_rotate({"ticks": -1})
    last = plugin.images("c1")[-1]
    assert last["period_label"] == "30 DAYS" and last["users"] == ["--"] and last["state"] == "loading"
    assert plugin.events("setSettings")[-1]["payload"] == {"days": "30", "theme": "red"}
    settle(services, clock)
    assert plugin.images("c1")[-1]["state"] == "ok"
    action.on_dial_rotate({"ticks": -5})
    assert plugin.images("c1")[-1]["period_label"] == "1 DAY"
    saved = len(plugin.events("setSettings"))
    action.on_dial_rotate({"ticks": -1})  # stops at the end: nothing changes, nothing is saved
    assert len(plugin.events("setSettings")) == saved


def test_fast_turns_read_only_the_period_left_showing(services, plugin, clock, source):
    action = place(services, plugin, "totals", settings={"days": "1"})
    settle(services, clock)
    source.calls.clear()
    for _ in range(3):
        action.on_dial_rotate({"ticks": 1})
        clock.advance(0.1)
        services.scheduler.run_once()
    settle(services, clock)
    assert sorted(source.keys()) == ["reaction-all:365", "room-all:365", "user-all:365"]


def test_a_totals_key_reads_only_its_figure(services, plugin, clock, source):
    place(services, plugin, "totals", "Keypad", {"metric": "reactions", "days": "7"})
    settle(services, clock)
    assert source.keys() == ["reaction-all:7"]
    assert plugin.images("c1")[-1]["metric_label"] == "reactions"


def test_the_trend_knob_switches_the_window_without_a_request(services, plugin, clock, source):
    from tests.application.test_presenter import series

    source.answers["entries-per-day"] = series(*range(1, 31))
    action = place(services, plugin, "trend")
    settle(services, clock)
    assert len(plugin.images("c1")[-1]["bars"]) == 7
    calls = len(source.calls)
    action.on_dial_rotate({"ticks": 1})
    assert len(plugin.images("c1")[-1]["bars"]) == 30
    assert plugin.events("setSettings")[-1]["payload"] == {"window": "30"}
    clock.advance(SETTLE)
    services.scheduler.run_once()
    assert len(source.calls) == calls


@pytest.mark.parametrize("payload", [{}, {"ticks": "2"}, {"ticks": None}, {"ticks": True}, {"ticks": 1.5}])
def test_malformed_turns_are_ignored(services, plugin, payload):
    action = place(services, plugin, "totals")
    action.on_dial_rotate(payload)
    assert plugin.events("setSettings") == []


def test_settings_from_the_property_inspector_change_what_is_read(services, plugin, clock, source):
    action = place(services, plugin, "trend", "Keypad")
    settle(services, clock)
    source.answers["rooms-per-day"] = FetchFailed("HTTP 503")
    action.on_did_receive_settings({"series": "rooms"})
    settle(services, clock)
    assert source.keys()[-1] == "rooms-per-day"
    last = plugin.images("c1")[-1]
    assert last["series_label"] == "ROOMS" and last["state"] == "offline" and last["note"] == "OFFLINE"


def test_hidden_controls_stop_reading_and_are_not_drawn(services, plugin, clock, source):
    action = place(services, plugin)
    settle(services, clock)
    action.on_will_disappear()
    count = len(plugin.sent)
    clock.advance(600)
    assert services.scheduler.run_once() is False
    action.redraw()
    assert len(plugin.sent) == count


def test_deleting_a_control_unsubscribes_it(services, plugin, clock):
    action = place(services, plugin)
    action.on_delete()
    clock.advance(600)
    assert services.scheduler.run_once() is False


def test_stale_pictures_follow_the_clock(services, plugin, clock, source):
    place(services, plugin)
    settle(services, clock)
    source.answers["user-alive"] = FetchFailed("timeout")
    clock.advance(60)
    while services.scheduler.run_once():  # both live counts are due; the failing one is read too
        pass
    assert plugin.images("c1")[-1]["note"] == "1m ago"


def test_refresh_redraws_every_control(services, plugin, clock, source):
    action = place(services, plugin)
    settle(services, clock)
    source.answers["user-alive"] = FetchFailed("timeout")
    clock.advance(60)
    while services.scheduler.run_once():  # both live counts are due; the failing one is read too
        pass
    clock.advance(130)
    services.refresh([action])
    assert plugin.images("c1")[-1]["note"] == "3m ago"
