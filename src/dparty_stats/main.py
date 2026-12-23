"""The composition root of the MiraBox Stream Dock plugin: wires the adapters into the application.

Stream Dock starts the plugin as:

    d-party-stats.exe -port <port> -pluginUUID <uuid> -registerEvent <event> -info <json>

Test and development switches (research.md, Plan decisions): DPARTY_STATS_SIMULATOR=1 (invented figures, no
network), DPARTY_STATS_BASE_URL (a loopback base only), DPARTY_STATS_OPEN_LOG (presses write the address to a file),
DPARTY_STATS_TIME_SCALE (a faster clock, only with the simulator or a loopback base), PLUGIN_LOG_DIR.
"""

from __future__ import annotations

import argparse
import os
import threading
from collections.abc import Mapping, Sequence
from time import sleep  # a name of this module: tests replace it here, not in the shared time module

from .adapters.dparty.client import DPartyClient
from .adapters.dparty.simulator import SimulatedDParty
from .adapters.streamdock.actions import Services, action_factory
from .adapters.streamdock.runtime import Logger, Plugin, log, setup_logging
from .adapters.system.browser import OPEN_LOG_ENV, FileBrowser, SystemBrowser
from .adapters.system.clock import TIME_SCALE_ENV, SystemClock, time_scale
from .application.ports import Log
from .application.scheduler import Scheduler
from .domain.gate import BASE_ENV, REAL_BASE, choose_base

SIMULATOR_ENV = "DPARTY_STATS_SIMULATOR"
REFRESH_SECONDS = 15.0  # redraw every control this often, so the age of stale figures moves on


def build_services(environ: Mapping[str, str], logger: Log) -> tuple[Services, SystemClock]:
    simulator = environ.get(SIMULATOR_ENV) == "1"
    base, warning = choose_base(environ.get(BASE_ENV))
    if warning:
        logger.warning(warning)
    scale, warning = time_scale(environ.get(TIME_SCALE_ENV), simulator or base != REAL_BASE)
    if warning:
        logger.warning(warning)
    clock = SystemClock(scale)
    if simulator:
        source = SimulatedDParty()
        logger.info("d-party: the simulator (invented figures)")
    else:
        source = DPartyClient(base)
        logger.info(f"d-party: {base}" if base == REAL_BASE else "d-party: a loopback test server")
    browser = FileBrowser(environ[OPEN_LOG_ENV]) if environ.get(OPEN_LOG_ENV) else SystemBrowser()
    return Services(Scheduler(source, clock, logger), browser, logger), clock


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="d-party Stats for MiraBox Stream Dock (Stream Dock starts it)")
    parser.add_argument("-port", type=int, required=True, help="Stream Dock's WebSocket port")
    parser.add_argument("-pluginUUID", required=True, help="the plugin's id for this session")
    parser.add_argument("-registerEvent", required=True, help="the event that registers the plugin")
    parser.add_argument("-info", required=True, help="Stream Dock and device information (JSON)")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None, startup_delay: float = 1.0) -> None:
    setup_logging()
    try:
        args = parse_args(argv)
    except SystemExit:
        # A windowed executable has no console for argparse's message: leave one in logs/plugin.log.
        log.error("started without Stream Dock's arguments; Stream Dock starts this program, it is not run by hand")
        raise
    log.info("plugin start")
    sleep(startup_delay)  # as the SDK does: give Stream Dock a moment before connecting
    services, _ = build_services(os.environ, Logger())
    plugin = Plugin(
        args.port, args.pluginUUID, args.registerEvent, action_factory(services), on_wake=services.scheduler.wake
    )
    services.scheduler.start()
    plugin.start()

    def refresh() -> None:
        while not plugin.stopped.wait(REFRESH_SECONDS):
            services.refresh(list(plugin.actions.values()))

    threading.Thread(target=refresh, name="refresh", daemon=True).start()
    plugin.stopped.wait()
    services.scheduler.stop()
    log.info("plugin stopped")
