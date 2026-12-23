"""A local fake d-party: the seven statistics endpoints on 127.0.0.1, every request recorded.

Tests change `counts`, `series` and `override` while it runs. Nothing here ever reaches d-party.net.
"""

from __future__ import annotations

import datetime as dt
import json
import socket
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

PREFIX = "/api/v1/statistics/"
COUNT_PATHS = ("user-alive-count", "room-alive-count", "user-all-count", "room-all-count", "reaction-all-count")
SERIES_PATHS = ("active-user-per-day", "active-room-per-day")


def days_ending(end: dt.date, counts: list[int]) -> list[dict]:
    start = end - dt.timedelta(days=len(counts) - 1)
    return [{"day": (start + dt.timedelta(days=i)).isoformat(), "count": c} for i, c in enumerate(counts)]


@dataclass
class Recorded:
    method: str
    target: str  # path and query
    headers: dict[str, str]
    at: float


@dataclass
class Override:
    """A canned answer for one path (all queries): status, headers, body, a delay before answering."""

    status: int = 200
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes = b""
    delay: float = 0.0
    drip: bool = False  # send the body one byte at a time, each after `delay`
    header_drip: bool = False  # send the status line and headers one byte at a time, each after `delay`


class FakeDParty:
    def __init__(self) -> None:
        self.today = dt.date(2026, 12, 24)
        self.counts: dict[str, int] = {"user-alive-count": 10, "room-alive-count": 6}
        for days, (users, rooms, reactions) in {
            1: (120, 40, 2_100),
            7: (900, 260, 15_400),
            30: (4_100, 1_150, 66_000),
            365: (52_827, 9_214, 486_301),
        }.items():
            self.counts[f"user-all-count?days={days}"] = users
            self.counts[f"room-all-count?days={days}"] = rooms
            self.counts[f"reaction-all-count?days={days}"] = reactions
        self.series: dict[str, list[int]] = {
            "active-user-per-day": [50 + (i * 37) % 90 for i in range(29)] + [64],
            "active-room-per-day": [10 + (i * 13) % 25 for i in range(29)] + [12],
        }
        self.override: dict[str, Override] = {}
        self.etags: dict[str, str] = {}  # path -> ETag to send (and honour in If-None-Match)
        self.requests: list[Recorded] = []
        self._lock = threading.Lock()
        self._server: ThreadingHTTPServer | None = None

    # --- lifecycle ---
    def start(self) -> str:
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:  # quiet
                pass

            def finish(self) -> None:
                # A lingering close: on Windows, closing a socket with unread bytes sends a reset, and the client
                # then drops what it had not read yet. Half-close, drain until the client closes, then close.
                super().finish()
                try:
                    self.connection.shutdown(socket.SHUT_WR)
                    self.connection.settimeout(2)
                    while self.connection.recv(4096):
                        pass
                except OSError:
                    pass

            def _record(self) -> None:
                with fake._lock:
                    fake.requests.append(Recorded(self.command, self.path, dict(self.headers), time.monotonic()))

            def do_GET(self) -> None:  # noqa: N802
                self._record()
                status, headers, body, delay, drip = fake.answer(self.path, dict(self.headers))
                if drip == "headers":
                    head = f"HTTP/1.0 {status} OK\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body
                    try:
                        for i in range(len(head)):
                            time.sleep(delay)
                            self.wfile.write(head[i : i + 1])
                    except OSError:
                        pass  # the client gave up
                    return
                if delay and not drip:
                    time.sleep(delay)
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if drip:
                    for i in range(len(body)):
                        time.sleep(delay)
                        self.wfile.write(body[i : i + 1])
                        self.wfile.flush()
                else:
                    self.wfile.write(body)

            def _refuse(self) -> None:
                self._record()
                self.send_response(405)
                self.send_header("Content-Length", "0")
                self.end_headers()

            do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = _refuse  # noqa: N815

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    def stop(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()

    def __enter__(self) -> FakeDParty:
        self.base = self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()

    # --- answers ---
    def answer(self, target: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes, float, bool]:
        parts = urlsplit(target)
        name = parts.path[len(PREFIX) :] if parts.path.startswith(PREFIX) else None
        with self._lock:
            if name in self.override:
                o = self.override[name]
                return o.status, dict(o.headers), o.body, o.delay, ("headers" if o.header_drip else o.drip)
            json_headers = {"Content-Type": "application/json"}
            etag = self.etags.get(name or "")
            if etag:
                json_headers["ETag"] = etag
                if headers.get("If-None-Match") == etag:
                    return 304, {"ETag": etag}, b"", 0.0, False
            query = parse_qs(parts.query)
            if name in COUNT_PATHS:
                key = name if not query else f"{name}?days={query.get('days', ['365'])[0]}"
                key = key if key in self.counts else f"{name}?days=365"
                return 200, json_headers, json.dumps({"data": {"count": self.counts[key]}}).encode(), 0.0, False
            if name in SERIES_PATHS:
                days = int(query.get("days", ["365"])[0])
                data = days_ending(self.today, self.series[name])[-days:]
                return 200, json_headers, json.dumps({"data": data}).encode(), 0.0, False
        return 404, json_headers, b'{"detail": "Not found."}', 0.0, False

    def targets(self) -> list[str]:
        with self._lock:
            return [r.target for r in self.requests]

    def times(self, target: str) -> list[float]:
        with self._lock:
            return [r.at for r in self.requests if r.target == target]
