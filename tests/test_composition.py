"""The composition root: which adapters run under which environment (research.md, test and development switches)."""

from __future__ import annotations

import pytest

from dparty_stats import main as root
from dparty_stats.adapters.dparty.client import DPartyClient
from dparty_stats.adapters.dparty.simulator import SimulatedDParty
from dparty_stats.adapters.system.browser import FileBrowser, SystemBrowser
from dparty_stats.domain.gate import REAL_BASE


class Log:
    def __init__(self):
        self.lines = []

    def info(self, m):
        self.lines.append(("info", m))

    def warning(self, m):
        self.lines.append(("warning", m))

    def error(self, m):
        self.lines.append(("error", m))


def test_by_default_the_real_d_party_and_the_system_browser():
    log = Log()
    services, clock = root.build_services({}, log)
    source = services.scheduler._source
    assert isinstance(source, DPartyClient) and source.base == REAL_BASE
    assert isinstance(services.browser, SystemBrowser) and clock.scale == 1.0
    assert ("info", "d-party: https://d-party.net") in log.lines


def test_the_simulator_and_the_open_log(tmp_path):
    services, clock = root.build_services(
        {
            "DPARTY_STATS_SIMULATOR": "1",
            "DPARTY_STATS_OPEN_LOG": str(tmp_path / "o.txt"),
            "DPARTY_STATS_TIME_SCALE": "50",
        },
        Log(),
    )
    assert isinstance(services.scheduler._source, SimulatedDParty)
    assert isinstance(services.browser, FileBrowser) and clock.scale == 50


def test_a_loopback_base_and_the_time_scale():
    services, clock = root.build_services(
        {"DPARTY_STATS_BASE_URL": "http://127.0.0.1:9", "DPARTY_STATS_TIME_SCALE": "20"}, Log()
    )
    assert services.scheduler._source.base == "http://127.0.0.1:9" and clock.scale == 20


def test_the_real_service_is_never_polled_faster():
    log = Log()
    services, clock = root.build_services({"DPARTY_STATS_TIME_SCALE": "60"}, log)
    assert clock.scale == 1.0 and any("TIME_SCALE ignored" in m for level, m in log.lines if level == "warning")


def test_another_base_is_ignored():
    log = Log()
    services, _ = root.build_services({"DPARTY_STATS_BASE_URL": "https://staging.example"}, log)
    assert services.scheduler._source.base == REAL_BASE
    assert any("BASE_URL ignored" in m for level, m in log.lines if level == "warning")


def test_arguments():
    args = root.parse_args(["-port", "28196", "-pluginUUID", "u", "-registerEvent", "registerPlugin", "-info", "{}"])
    assert (args.port, args.pluginUUID, args.registerEvent) == (28196, "u", "registerPlugin")


def test_missing_arguments_are_logged(caplog):
    with pytest.raises(SystemExit):
        root.main([], startup_delay=0)
    assert "Stream Dock starts this program" in caplog.text


def test_main_runs_until_the_connection_ends(monkeypatch):
    events = []

    class FakePlugin:
        def __init__(self, port, uuid, register, factory, on_wake=None):
            events.append(("plugin", port, uuid, register))
            self.actions = {}
            import threading

            self.stopped = threading.Event()

        def start(self):
            events.append("start")
            self.stopped.set()

    monkeypatch.setattr(root, "Plugin", FakePlugin)
    monkeypatch.setenv("DPARTY_STATS_SIMULATOR", "1")
    root.main(["-port", "1", "-pluginUUID", "u", "-registerEvent", "r", "-info", "{}"], startup_delay=0)
    assert events == [("plugin", 1, "u", "r"), "start"]
