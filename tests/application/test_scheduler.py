"""The scheduler: one entry per resource, 60 s apart, one at a time, only while subscribed (constitution II).

data-model.md ResourceState.last_attempt, next_due, failures, validators, subscribed_at, read_at, subscribers.
"""

from __future__ import annotations

import datetime as dt
import threading

import pytest

from dparty_stats.application.ports import Fetched, FetchFailed
from dparty_stats.application.scheduler import SETTLE, Scheduler
from dparty_stats.domain import stats
from dparty_stats.domain.stats import Count

from .fakes import FakeClock, FakeLog, FakeSource

LIVE = [stats.USER_ALIVE, stats.ROOM_ALIVE]


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def source(clock):
    s = FakeSource(clock)
    s.answers = {"user-alive": Count(10), "room-alive": Count(6)}
    return s


@pytest.fixture
def log():
    return FakeLog()


@pytest.fixture
def scheduler(source, clock, log):
    return Scheduler(source, clock, log)


def drain(scheduler: Scheduler) -> int:
    n = 0
    while scheduler.run_once():
        n += 1
    return n


def test_nothing_is_read_without_subscribers(scheduler, source, clock):
    clock.advance(3600)
    assert drain(scheduler) == 0 and source.calls == []
    assert scheduler.next_wake() is None


def test_a_new_subscription_waits_for_the_settle_delay(scheduler, source, clock):
    scheduler.subscribe("ctx", LIVE, lambda: None)
    assert drain(scheduler) == 0
    assert scheduler.next_wake() == pytest.approx(clock.t + SETTLE)
    clock.advance(SETTLE)
    assert drain(scheduler) == 2
    assert sorted(source.keys()) == ["room-alive", "user-alive"]


def test_readings_and_their_state(scheduler, source, clock):
    scheduler.subscribe("ctx", LIVE, lambda: None)
    assert scheduler.view(stats.USER_ALIVE).reading is None
    clock.advance(SETTLE)
    drain(scheduler)
    view = scheduler.view(stats.USER_ALIVE)
    assert view.reading == Count(10) and not view.failed and view.age == 0


def test_each_resource_is_read_at_most_once_a_minute(scheduler, source, clock):
    scheduler.subscribe("ctx", LIVE, lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    for _ in range(59):
        clock.advance(1)
        assert drain(scheduler) == 0
    clock.advance(1)
    assert drain(scheduler) == 2
    times = [t for key, _, _, t in source.calls if key == "user-alive"]
    assert round(times[1] - times[0], 6) >= 60


def test_controls_share_one_entry(scheduler, source, clock):
    calls = []
    scheduler.subscribe("a", LIVE, lambda: calls.append("a"))
    scheduler.subscribe("b", [stats.USER_ALIVE], lambda: calls.append("b"))
    clock.advance(SETTLE)
    assert drain(scheduler) == 2
    assert source.keys().count("user-alive") == 1
    assert calls.count("a") == 2 and calls.count("b") == 1  # told after each read of one of their resources


def test_unsubscribed_resources_stop_being_read(scheduler, source, clock):
    scheduler.subscribe("ctx", LIVE, lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    scheduler.unsubscribe("ctx")
    clock.advance(600)
    assert drain(scheduler) == 0
    assert scheduler.next_wake() is None


def test_coming_back_within_a_minute_does_not_read_again(scheduler, source, clock):
    scheduler.subscribe("ctx", LIVE, lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    scheduler.unsubscribe("ctx")
    clock.advance(20)
    scheduler.subscribe("ctx", LIVE, lambda: None)
    clock.advance(SETTLE)
    assert drain(scheduler) == 0
    assert scheduler.view(stats.USER_ALIVE).reading == Count(10)  # shown at once
    clock.advance(40)
    assert drain(scheduler) == 2


def test_coming_back_later_reads_after_the_settle_delay(scheduler, source, clock):
    scheduler.subscribe("ctx", LIVE, lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    scheduler.unsubscribe("ctx")
    clock.advance(300)
    scheduler.subscribe("ctx", LIVE, lambda: None)
    assert drain(scheduler) == 0
    clock.advance(SETTLE)
    assert drain(scheduler) == 2


def test_fast_changes_read_only_what_is_left(scheduler, source, clock):
    source.answers.update({r.key: Count(1) for r in stats.all_resources() if r.kind == "count"})
    for days in stats.PERIODS:  # a fast series of knob turns
        scheduler.subscribe("knob", [stats.user_all(days)], lambda: None)
        clock.advance(0.1)
        assert drain(scheduler) == 0
    clock.advance(SETTLE)
    assert drain(scheduler) == 1
    assert source.keys() == ["user-all:365"]


def test_one_read_at_a_time(source, clock, log):
    inside = threading.Event()
    release = threading.Event()
    overlapping = []

    def slow(resource, etag, last_modified):
        overlapping.append(inside.is_set())
        inside.set()
        release.wait(2)
        inside.clear()
        return Fetched(Count(1))

    source.answers = {"user-alive": slow, "room-alive": slow}
    scheduler = Scheduler(source, clock, log)
    scheduler.subscribe("ctx", LIVE, lambda: None)
    clock.advance(SETTLE)
    scheduler.start()
    try:
        assert inside.wait(2)
        release.set()
        for _ in range(200):
            if len(source.calls) == 2 and not inside.is_set():
                break
            threading.Event().wait(0.01)
    finally:
        scheduler.stop()
    assert overlapping == [False, False]


def test_failures_back_off_and_keep_the_last_reading(scheduler, source, clock, log):
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    source.answers["user-alive"] = FetchFailed("HTTP 503")
    attempts = []
    for _ in range(3600):
        clock.advance(1)
        if drain(scheduler):
            attempts.append(clock.t)
    gaps = [round(b - a) for a, b in zip(attempts, attempts[1:], strict=False)]
    assert gaps[:5] == [60, 120, 240, 480, 900]
    view = scheduler.view(stats.USER_ALIVE)
    assert view.reading == Count(10) and view.failed and view.age > 3000
    assert any(level == "warning" and "user-alive" in line and "HTTP 503" in line for level, line in log.lines)


def test_ten_minutes_of_outage_cost_at_most_six_reads_and_recovery_is_within_fifteen_minutes(scheduler, source, clock):
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    clock.advance(60)
    source.answers["user-alive"] = FetchFailed("timeout")
    start = clock.t
    reads = 0
    while clock.t < start + 600:
        reads += drain(scheduler)
        clock.advance(1)
    assert reads <= 6
    source.answers["user-alive"] = Count(11)
    back = clock.t
    while scheduler.view(stats.USER_ALIVE).failed:
        drain(scheduler)
        clock.advance(1)
    assert clock.t - back <= 900
    assert scheduler.view(stats.USER_ALIVE).reading == Count(11)


def test_a_first_failure_leaves_no_reading(scheduler, source, clock):
    source.answers["user-alive"] = FetchFailed("connection refused")
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    view = scheduler.view(stats.USER_ALIVE)
    assert view.reading is None and view.failed and view.age is None


# The HTTP date is ten minutes after the fake clock's wall time at the start; the read starts 0.6 s later, and the
# wait is rounded up to whole seconds: 600 s.
@pytest.mark.parametrize(("header", "wait"), [("300", 300), ("99999", 3600), ("Thu, 24 Dec 2026 03:10:00 GMT", 600)])
def test_retry_after_is_obeyed(scheduler, source, clock, header, wait):
    source.answers["user-alive"] = FetchFailed("HTTP 429", retry_after=header)
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    clock.advance(wait - 1)
    assert drain(scheduler) == 0
    clock.advance(1)
    assert drain(scheduler) == 1


def test_validators_are_sent_back_and_not_modified_keeps_the_reading(scheduler, source, clock):
    source.answers["user-alive"] = Fetched(Count(10), etag='"v1"', last_modified="Thu, 24 Dec 2026 02:00:00 GMT")
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    source.answers["user-alive"] = Fetched(None)
    clock.advance(60)
    drain(scheduler)
    assert source.calls[-1][1:3] == ('"v1"', "Thu, 24 Dec 2026 02:00:00 GMT")
    view = scheduler.view(stats.USER_ALIVE)
    assert view.reading == Count(10) and not view.failed and view.age == 0


def test_not_modified_without_a_reading_is_a_failure(scheduler, source, clock):
    source.answers["user-alive"] = Fetched(None)
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    assert scheduler.view(stats.USER_ALIVE).failed


def test_a_good_read_after_failures_is_logged_once(scheduler, source, clock, log):
    source.answers["user-alive"] = FetchFailed("HTTP 502")
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    source.answers["user-alive"] = Count(3)
    clock.advance(60)
    drain(scheduler)
    clock.advance(60)
    drain(scheduler)
    assert sum("recovered" in line for _, line in log.lines) == 1


def test_wake_does_not_cancel_a_wait_the_service_asked_for(scheduler, source, clock):
    source.answers["user-alive"] = FetchFailed("HTTP 429", retry_after="600")
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    clock.advance(90)
    scheduler.wake()
    for _ in range(509):
        assert drain(scheduler) == 0
        clock.advance(1)
    clock.advance(1)
    assert drain(scheduler) == 1


def test_a_wait_the_service_asked_for_holds_every_resource(scheduler, source, clock):
    source.answers["room-alive"] = FetchFailed("HTTP 429", retry_after="300")  # the proxy's limit is per client
    scheduler.subscribe("ctx", LIVE, lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)  # room-alive first (the order of keys), then user-alive is held too
    assert source.keys() == ["room-alive"]
    source.answers["room-alive"] = Count(6)
    clock.advance(299)
    assert drain(scheduler) == 0
    clock.advance(1)
    assert drain(scheduler) == 2 and sorted(source.keys()[1:]) == ["room-alive", "user-alive"]


def test_retry_after_counts_from_the_answer_not_the_request(source, clock, log):
    def slow_503(resource, etag, last_modified):
        clock.advance(8)  # the answer arrives 8 s after the request started
        raise FetchFailed("HTTP 503", retry_after="300")

    source.answers["user-alive"] = slow_503
    scheduler = Scheduler(source, clock, log)
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    answered = clock.t
    clock.advance(299)
    assert drain(scheduler) == 0
    clock.advance(1)
    assert drain(scheduler) == 1
    assert source.calls[-1][3] == answered + 300


def test_an_absurd_retry_after_is_ignored_safely(scheduler, source, clock, log):
    source.answers["user-alive"] = FetchFailed("HTTP 429", retry_after="9" * 5000)
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    assert scheduler.view(stats.USER_ALIVE).failed
    assert not any(level == "error" for level, _ in log.lines)
    clock.advance(59)
    assert drain(scheduler) == 0
    clock.advance(1)
    assert drain(scheduler) == 1  # the normal back-off: an unreadable header is ignored


def test_the_worker_sleeps_until_the_next_read(source, log):
    class RecordingClock(FakeClock):
        def __init__(self):
            super().__init__()
            self.waits = []

        def wait(self, event, seconds):
            self.waits.append(seconds)
            return event.wait(0.01)

    clock = RecordingClock()
    done = threading.Event()
    scheduler = Scheduler(source, clock, log)
    scheduler.subscribe("ctx", [stats.USER_ALIVE], done.set)
    clock.advance(SETTLE)
    scheduler.start()
    try:
        assert done.wait(2)
        threading.Event().wait(0.1)
    finally:
        scheduler.stop()
    after_read = clock.waits[1:] if clock.waits and clock.waits[0] == 0 else clock.waits
    assert after_read and all(55 <= w <= 60 for w in after_read)  # no busy loop, no oversleep
    assert len(clock.waits) < 30


def test_the_worker_sleeps_through_a_retry_after_hold(source, log):
    class RecordingClock(FakeClock):
        def __init__(self):
            super().__init__()
            self.waits = []

        def wait(self, event, seconds):
            self.waits.append(seconds)
            return event.wait(0.01)

    clock = RecordingClock()
    told = threading.Event()
    source.answers["user-alive"] = FetchFailed("HTTP 429", retry_after="300")
    scheduler = Scheduler(source, clock, log)
    scheduler.subscribe("ctx", [stats.USER_ALIVE], told.set)
    clock.advance(SETTLE)
    scheduler.start()
    try:
        assert told.wait(2)
        threading.Event().wait(0.1)
    finally:
        scheduler.stop()
    held = [w for w in clock.waits if w > 0]
    assert held and all(295 <= w <= 300 for w in held) and len(clock.waits) < 30  # no spinning during the hold


class MacClock(FakeClock):
    """A clock whose monotonic time stops while the computer sleeps (macOS), while the wall clock goes on."""

    def __init__(self):
        super().__init__()
        self.slept = 0.0

    def now(self):
        return super().now() + dt.timedelta(seconds=self.slept)

    def sleep(self, seconds):
        self.slept += seconds


def test_ages_use_the_wall_clock_so_a_sleep_counts(source, log):
    clock = MacClock()
    scheduler = Scheduler(source, clock, log)
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    clock.advance(20)
    clock.sleep(5 * 3600)  # the lid closes for five hours: monotonic time stands still
    assert scheduler.view(stats.USER_ALIVE).age == pytest.approx(5 * 3600 + 20)


def test_wake_allows_a_read_when_the_wall_clock_says_a_minute_passed(source, log):
    clock = MacClock()
    scheduler = Scheduler(source, clock, log)
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    clock.advance(20)
    clock.sleep(3600)
    assert drain(scheduler) == 0  # monotonic time alone says only 20 s passed
    scheduler.wake()
    assert drain(scheduler) == 1
    clock.advance(20)
    scheduler.wake()  # a second wake-up within the (wall-clock) minute does not read again
    assert drain(scheduler) == 0


def test_wake_makes_subscribed_resources_due_but_keeps_the_minute(scheduler, source, clock):
    source.answers["user-alive"] = FetchFailed("offline")
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    clock.advance(30)
    scheduler.wake()
    assert drain(scheduler) == 0
    clock.advance(30)
    assert drain(scheduler) == 1  # 60 s after the last attempt, not 120 s (the back-off)


def test_a_failing_subscriber_does_not_stop_the_others(scheduler, source, clock, log):
    told = []

    def boom():
        raise RuntimeError("drawing failed")

    scheduler.subscribe("a", [stats.USER_ALIVE], boom)
    scheduler.subscribe("b", [stats.USER_ALIVE], lambda: told.append("b"))
    clock.advance(SETTLE)
    drain(scheduler)
    assert told == ["b"]
    assert any(level == "error" and "RuntimeError" in line for level, line in log.lines)


def test_an_unexpected_exception_from_the_source_counts_as_a_failure(scheduler, source, clock, log):
    def broken(resource, etag, last_modified):
        raise OSError("disk")

    source.answers["user-alive"] = broken
    scheduler.subscribe("ctx", [stats.USER_ALIVE], lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    assert scheduler.view(stats.USER_ALIVE).failed


def test_a_subscription_change_during_a_read_tells_only_current_subscribers(scheduler, source, clock):
    told = []
    scheduler.subscribe("a", [stats.USER_ALIVE], lambda: told.append("a"))
    source.during = lambda: scheduler.unsubscribe("a")
    clock.advance(SETTLE)
    drain(scheduler)
    assert told == []


def test_the_worker_reads_and_stops(source, clock, log):
    done = threading.Event()
    scheduler = Scheduler(source, clock, log)
    scheduler.subscribe("ctx", [stats.USER_ALIVE], done.set)
    clock.advance(SETTLE)
    scheduler.start()
    try:
        assert done.wait(2)
    finally:
        scheduler.stop()
    assert source.keys() == ["user-alive"]


def test_every_read_is_logged_with_its_result_and_duration(scheduler, source, clock, log):
    source.answers["room-alive"] = Fetched(None)  # 304 without a reading: a failure
    scheduler.subscribe("ctx", LIVE, lambda: None)
    clock.advance(SETTLE)
    drain(scheduler)
    assert ("info", "read user-alive: ok in 0.00 s") in log.lines
    assert any(level == "warning" and line.startswith("room-alive: not modified") for level, line in log.lines)
    source.answers["user-alive"] = Fetched(None)
    clock.advance(60)
    drain(scheduler)
    assert ("info", "read user-alive: not modified in 0.00 s") in log.lines
