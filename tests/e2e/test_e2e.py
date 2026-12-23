"""End to end: the real plugin process (main.py) between a fake MiraBox Stream Dock (a WebSocket server in this
test) and the fake d-party (a local HTTP server). Nothing reaches d-party.net.

The plugin's clock runs 30 times faster (DPARTY_STATS_TIME_SCALE, honoured only with a loopback base), so its
60-second interval is 2 s here and its back-off starts at 2 s. Checked: every picture has its exact size and shows
the fake figures (compared with the renderer's own picture of the expected view model), a change follows within a
scaled minute, the totals knob steps, saves and clamps, the trend knob switches windows without a request, presses
record the stats page, a failing service turns the pictures stale and back, only allow-listed requests reach the
server and never two for one resource within a (scaled) minute; when the WebSocket closes, the plugin exits.
"""

from __future__ import annotations

import asyncio
import base64
import datetime as dt
import io
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image
from websockets.asyncio.server import serve

from dparty_stats.adapters.render.pictures import picture
from dparty_stats.domain.controls import bars
from dparty_stats.domain.gate import Gate
from dparty_stats.domain.text import figure
from tests.fakes.fake_dparty import FakeDParty, Override

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "com.unotakashi.d-party-stats."
SCALE = 30.0
MINUTE = 60.0 / SCALE
DATA_URL = "data:image/png;base64,"


def png_size(url: str) -> tuple[int, int]:
    assert url.startswith(DATA_URL), url[:40]
    data = base64.b64decode(url[len(DATA_URL) :])
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR"
    return struct.unpack(">II", data[16:24])


def live_knob(users: str, rooms: str) -> str:
    return picture(
        {"kind": "live-knob", "users": (users,), "rooms": (rooms,), "state": "ok", "note": "", "theme": "mono"}
    )


def totals_knob(label: str, index: int, users, rooms, reactions, state: str = "ok") -> str:
    return picture({"kind": "totals-knob", "period_label": label, "period_index": index, "users": users,
                    "rooms": rooms, "reactions": reactions, "state": state, "note": "", "theme": "mono"})  # fmt: skip


def trend_knob(counts: list[int], window: int) -> str:
    shown = tuple(counts[-window:])
    model = {"kind": "trend-knob", "series_label": "ENTRIES", "window_label": f"{window} DAYS",
             "window_short": f"{window}D", "today": figure(shown[-1])}  # fmt: skip
    model.update(bars=tuple(round(b, 4) for b in bars(shown)), state="ok", note="", theme="mono")
    return picture(model)


class Session:
    """The fake Stream Dock's side of one plugin connection."""

    def __init__(self) -> None:
        self.messages: list[tuple[float, dict]] = []
        self.connection = None
        self.connected = asyncio.Event()

    async def handler(self, connection) -> None:
        self.connection = connection
        self.connected.set()
        async for text in connection:
            self.messages.append((time.monotonic(), json.loads(text)))

    async def send(self, event: str, context: str, action: str = "", **payload) -> float:
        message = {"event": event, "context": context, "payload": payload}
        if action:
            message["action"] = PREFIX + action
        await self.connection.send(json.dumps(message))
        return time.monotonic()

    def images(self, context: str, since: float = 0.0) -> list[tuple[float, str]]:
        return [(t, m["payload"]["image"]) for t, m in self.messages
                if m.get("event") == "setImage" and m.get("context") == context and t >= since]  # fmt: skip

    async def wait_for(self, predicate, timeout: float = 10.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            found = predicate()
            if found:
                return found
            await asyncio.sleep(0.02)
        raise AssertionError("timed out waiting")

    async def wait_image(self, context: str, expected: str, since: float = 0.0, timeout: float = 10.0) -> float:
        def match():
            return next((t for t, image in self.images(context, since) if image == expected), None)

        return await self.wait_for(match, timeout)


async def scenario(fake: FakeDParty, tmp: Path) -> tuple[Session, int]:
    session = Session()
    open_log = tmp / "opened.txt"
    async with serve(session.handler, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        env = dict(os.environ)
        env.update({
            "DPARTY_STATS_BASE_URL": fake.base, "DPARTY_STATS_TIME_SCALE": str(SCALE),
            "DPARTY_STATS_OPEN_LOG": str(open_log), "PLUGIN_LOG_DIR": str(tmp / "logs"),
        })  # fmt: skip
        env.pop("DPARTY_STATS_SIMULATOR", None)
        command = [sys.executable, str(ROOT / "main.py"), "-port", str(port), "-pluginUUID", "uuid-e2e",
                   "-registerEvent", "registerPlugin", "-info", "{}"]  # fmt: skip
        process = subprocess.Popen(command, env=env, cwd=tmp, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            await asyncio.wait_for(session.connected.wait(), 15)
            await session.wait_for(lambda: session.messages)
            assert session.messages[0][1] == {"event": "registerPlugin", "uuid": "uuid-e2e"}

            # --- story 1: live knob and key; figures within 5 s (SC-001) ---
            placed = {
                "live-k": ("live", "Knob", {}),
                "live-p": ("live", "Keypad", {"show": "users"}),
                "tot-k": ("totals", "Knob", {"days": "365"}),
                "tot-p": ("totals", "Keypad", {"metric": "rooms", "days": "7"}),
                "tr-k": ("trend", "Knob", {}),
                "tr-p": ("trend", "Keypad", {"series": "rooms"}),
            }
            appeared = {}
            for context, (action, controller, settings) in placed.items():
                appeared[context] = await session.send(
                    "willAppear", context, action, controller=controller, settings=settings
                )
            shown = await session.wait_image("live-k", live_knob("10", "6"))
            assert shown - appeared["live-k"] < 5.0
            for context, (_, controller, _) in placed.items():
                await session.wait_for(lambda c=context: session.images(c))
                for _, image in session.images(context):
                    assert png_size(image) == ((176, 112) if controller == "Knob" else (144, 144))

            fake.counts["user-alive-count"] = 12
            await session.wait_image("live-k", live_knob("12", "6"), timeout=MINUTE * 3)

            # --- story 2: the totals knob steps, saves, clamps; the new period shows within 0.2 s (SC-003) ---
            await session.wait_image(
                "tot-k", totals_knob("365 DAYS", 3, ("52,827",), ("9,214",), ("486,301", "486.3k", "486k"))
            )
            turned = await session.send("dialRotate", "tot-k", "totals", ticks=-1)
            loading = totals_knob("30 DAYS", 2, ("--",), ("--",), ("--",), "loading")
            assert await session.wait_image("tot-k", loading, since=turned) - turned < 0.2
            await session.wait_image(
                "tot-k", totals_knob("30 DAYS", 2, ("4,100",), ("1,150",), ("66,000",)), since=turned
            )
            await session.send("dialRotate", "tot-k", "totals", ticks=-5)
            await session.wait_image("tot-k", totals_knob("1 DAY", 0, ("120",), ("40",), ("2,100",)))
            saves = [m["payload"] for _, m in session.messages if m.get("event") == "setSettings"]
            assert saves == [{"days": "30"}, {"days": "1"}]
            await session.send("dialRotate", "tot-k", "totals", ticks=-1)  # stops at 1 day
            await asyncio.sleep(0.3)
            assert len([m for _, m in session.messages if m.get("event") == "setSettings"]) == 2

            # --- story 3: the trend knob switches to 30 days without a request ---
            # The 30-day picture (30 bars, today's figure) arrives at once: the series was already read. That no
            # extra read follows is checked with every other request at the end (never two reads of one resource
            # within a scaled minute). Then d-party's day moves on and the next read draws the new day.
            entries = list(fake.series["active-user-per-day"])
            await session.wait_image("tr-k", trend_knob(entries, 7))
            turned = await session.send("dialRotate", "tr-k", "trend", ticks=1)
            assert await session.wait_image("tr-k", trend_knob(entries, 30), since=turned) - turned < 0.2
            fake.today += dt.timedelta(days=1)
            fake.series["active-user-per-day"] = entries[1:] + [77]
            await session.wait_image("tr-k", trend_knob(entries[1:] + [77], 30), since=turned, timeout=MINUTE * 3)

            # --- presses open the stats page ---
            await session.send("keyUp", "live-p", "live")
            await session.send("dialUp", "tot-k", "totals")
            await session.send("touchTap", "tr-k", "trend")
            await session.wait_for(lambda: open_log.exists() and len(open_log.read_text().splitlines()) == 3)
            assert open_log.read_text().splitlines() == [
                "https://d-party.net/stats", "https://d-party.net/stats?days=1", "https://d-party.net/stats?days=30",
            ]  # fmt: skip

            # --- a failing service: stale (faded figures), then back ---
            fake.override["user-alive-count"] = Override(503, {"Retry-After": "1"})
            failed_at = time.monotonic()

            def stale():
                for _, image in session.images("live-k", failed_at):
                    pixels = Image.open(io.BytesIO(base64.b64decode(image[len(DATA_URL) :]))).convert("RGB")
                    region = pixels.crop((20, 45, 80, 80)).get_flattened_data()
                    if not any(min(c) > 200 for c in region):  # no white left in the users figure: faded
                        return True
                return False

            await session.wait_for(stale, timeout=MINUTE * 3)
            del fake.override["user-alive-count"]
            await session.wait_image("live-k", live_knob("12", "6"), since=failed_at, timeout=MINUTE * 6)

            await session.send("willDisappear", "live-p", "live")
            await session.connection.close()
            code = await asyncio.to_thread(process.wait, 15)
        finally:
            if process.poll() is None:
                process.kill()
            stderr = process.stderr.read().decode("utf-8", "replace") if process.stderr else ""
    assert code == 0, stderr
    return session, code


def test_the_plugin_end_to_end(tmp_path):
    with FakeDParty() as fake:
        asyncio.run(scenario(fake, tmp_path))
        requests = list(fake.requests)
    gate = Gate(fake.base)
    for request in requests:  # only allow-listed requests, all GET, with the plugin's User-Agent
        gate.check(request.method, fake.base + request.target)
        assert request.headers["User-Agent"].startswith("d-party-stats-streamdock/")
    for target in {r.target for r in requests}:  # never two reads of one resource within a scaled minute
        times = [r.at for r in requests if r.target == target]
        gaps = [b - a for a, b in zip(times, times[1:], strict=False)]
        assert all(gap >= MINUTE * 0.9 for gap in gaps), (target, gaps)
    log = (tmp_path / "logs" / "plugin.log").read_text(encoding="utf-8")
    assert "d-party: a loopback test server" in log and "HTTP 503" in log and "recovered" in log
