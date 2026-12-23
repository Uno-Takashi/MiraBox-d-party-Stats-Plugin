"""The clock (with the guarded time scale) and the browsers."""

from __future__ import annotations

import threading

from dparty_stats.adapters.system import browser as browser_module
from dparty_stats.adapters.system.browser import FileBrowser, SystemBrowser
from dparty_stats.adapters.system.clock import SystemClock, time_scale


def test_the_clock_runs_and_can_run_faster():
    normal, fast = SystemClock(), SystemClock(scale=100)
    a, b = normal.monotonic(), fast.monotonic()
    threading.Event().wait(0.05)
    assert 0.04 < normal.monotonic() - a < 1
    assert fast.monotonic() - b > 4
    assert normal.now().tzinfo is not None


def test_the_monotonic_time_counts_sleep_on_macos(monkeypatch):
    import time

    from dparty_stats.adapters.system import clock as module

    assert module.sleep_counting_clock("win32") is time.monotonic
    if hasattr(time, "CLOCK_MONOTONIC"):
        calls = []
        monkeypatch.setattr(time, "clock_gettime", lambda which: calls.append(which) or 42.0)
        assert module.sleep_counting_clock("darwin")() == 42.0 and calls == [time.CLOCK_MONOTONIC]


def test_the_default_source_is_the_sleep_counting_clock(monkeypatch):
    from dparty_stats.adapters.system import clock as module

    ticks = iter([5.0, 7.0])
    monkeypatch.setattr(module, "sleep_counting_clock", lambda: lambda: next(ticks))
    assert module.SystemClock().monotonic() == 7.0


def test_a_given_source_drives_the_clock():
    ticks = iter([100.0, 103.0])
    assert SystemClock(scale=10, source=lambda: next(ticks)).monotonic() == 130.0


def test_waits_are_scaled_and_end_early_when_woken():
    fast = SystemClock(scale=100)
    event = threading.Event()
    assert fast.wait(event, 5) is False  # 5 scaled seconds = 0.05 s
    event.set()
    assert fast.wait(event, 1000) is True
    assert fast.wait(threading.Event(), -1) is False


def test_the_time_scale_is_guarded():
    assert time_scale(None, True) == (1.0, None)
    assert time_scale("60", True) == (60.0, None)
    scale, warning = time_scale("60", False)
    assert scale == 1.0 and "only with the simulator or a loopback base" in warning
    assert time_scale("fast", True)[0] == 1.0 and "not a number" in time_scale("fast", True)[1]
    assert time_scale("0.5", True)[0] == 1.0 and time_scale("5000", True)[0] == 1.0


def test_the_file_browser_records_addresses(tmp_path):
    log = tmp_path / "opened.txt"
    browser = FileBrowser(str(log))
    assert browser.open("https://d-party.net/stats") and browser.open("https://d-party.net/stats?days=7")
    assert log.read_text(encoding="utf-8").splitlines() == [
        "https://d-party.net/stats",
        "https://d-party.net/stats?days=7",
    ]


def test_the_system_browser_reports_failure(monkeypatch):
    monkeypatch.setattr(browser_module.webbrowser, "open", lambda url: True)
    assert SystemBrowser().open("https://d-party.net/stats") is True

    def broken(url):
        raise OSError("no display")

    monkeypatch.setattr(browser_module.webbrowser, "open", broken)
    assert SystemBrowser().open("https://d-party.net/stats") is False
