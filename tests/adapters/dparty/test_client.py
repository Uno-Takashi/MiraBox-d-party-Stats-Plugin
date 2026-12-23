"""The d-party client against the local fake server: headers, answers, failures, the gate (contracts/d-party.md)."""

from __future__ import annotations

import json

import pytest

from dparty_stats._version import VERSION
from dparty_stats.adapters.dparty.client import MAX_BODY, USER_AGENT, DPartyClient
from dparty_stats.application.ports import FetchFailed
from dparty_stats.domain import stats
from dparty_stats.domain.gate import REAL_BASE
from dparty_stats.domain.stats import Count, Series, UnexpectedAnswer
from tests.fakes.fake_dparty import FakeDParty, Override


@pytest.fixture
def fake():
    with FakeDParty() as server:
        yield server


@pytest.fixture
def client(fake):
    return DPartyClient(fake.base)


def test_a_count_is_read_with_the_plugins_headers(fake, client):
    assert client.fetch(stats.USER_ALIVE, None, None).reading == Count(10)
    request = fake.requests[-1]
    assert request.method == "GET" and request.target == "/api/v1/statistics/user-alive-count"
    assert request.headers["User-Agent"] == USER_AGENT and f"/{VERSION} " in USER_AGENT
    assert USER_AGENT.startswith("d-party-stats-streamdock/")
    assert request.headers["Accept"] == "application/json"
    assert "Cookie" not in request.headers and "Authorization" not in request.headers
    assert "If-None-Match" not in request.headers and "If-Modified-Since" not in request.headers


def test_period_counts_and_series(fake, client):
    assert client.fetch(stats.reaction_all(365), None, None).reading == Count(486_301)
    assert fake.requests[-1].target == "/api/v1/statistics/reaction-all-count?days=365"
    series = client.fetch(stats.ENTRIES_PER_DAY, None, None).reading
    assert isinstance(series, Series) and len(series.days) == 30 and series.today == 64
    assert fake.requests[-1].target == "/api/v1/statistics/active-user-per-day?days=30"


def test_validators_are_returned_and_sent_back(fake, client):
    fake.etags["user-alive-count"] = '"v1"'
    first = client.fetch(stats.USER_ALIVE, None, None)
    assert first.etag == '"v1"'
    again = client.fetch(stats.USER_ALIVE, first.etag, "Thu, 24 Dec 2026 02:00:00 GMT")
    assert again.reading is None and again.etag == '"v1"'
    assert again.last_modified == "Thu, 24 Dec 2026 02:00:00 GMT"
    headers = fake.requests[-1].headers
    assert headers["If-None-Match"] == '"v1"' and headers["If-Modified-Since"] == "Thu, 24 Dec 2026 02:00:00 GMT"


@pytest.mark.parametrize(
    ("override", "reason", "retry_after"),
    [
        (Override(429, {"Retry-After": "120"}), "HTTP 429", "120"),
        (Override(503, {"Retry-After": "Thu, 24 Dec 2026 03:10:00 GMT"}), "HTTP 503", "Thu, 24 Dec 2026 03:10:00 GMT"),
        (Override(500, {"Retry-After": "120"}), "HTTP 500", None),
        (Override(502), "HTTP 502", None),
        (Override(404), "HTTP 404", None),
        (Override(400, body=b'{"message": "bad"}'), "HTTP 400", None),
        (Override(302, {"Location": "http://127.0.0.1:9/"}), "HTTP 302", None),  # loopback: never a real request
        (Override(301, {"Location": "/api/v1/statistics/room-alive-count"}), "HTTP 301", None),
        (Override(201, body=b'{"data": {"count": 1}}'), "HTTP 201", None),
        (Override(200, body=b"<html>maintenance</html>"), "unexpected answer", None),
        (Override(200, body=json.dumps({"data": {"count": -1}}).encode()), "unexpected answer", None),
    ],
)
def test_failures(fake, client, override, reason, retry_after):
    fake.override["user-alive-count"] = override
    with pytest.raises(FetchFailed) as caught:
        client.fetch(stats.USER_ALIVE, None, None)
    assert caught.value.reason.startswith(reason)
    assert caught.value.retry_after == retry_after
    assert [r.target for r in fake.requests] == ["/api/v1/statistics/user-alive-count"]  # a redirect is not followed


def test_an_oversized_answer_is_a_failure(fake, client):
    fake.override["user-alive-count"] = Override(200, body=b" " * (MAX_BODY + 1))
    with pytest.raises(FetchFailed, match="too large"):
        client.fetch(stats.USER_ALIVE, None, None)


def test_a_slow_answer_times_out(fake):
    fake.override["user-alive-count"] = Override(200, body=b'{"data": {"count": 1}}', delay=1.0)
    with pytest.raises(FetchFailed, match="timeout"):
        DPartyClient(fake.base, timeout=0.3).fetch(stats.USER_ALIVE, None, None)


def test_a_dripping_answer_times_out_as_a_whole(fake):
    fake.override["user-alive-count"] = Override(200, body=b'{"data": {"count": 1}}', delay=0.05, drip=True)
    with pytest.raises(FetchFailed, match="timeout"):
        DPartyClient(fake.base, timeout=0.3).fetch(stats.USER_ALIVE, None, None)


def test_slow_headers_time_out_as_a_whole(fake):
    import time

    fake.override["user-alive-count"] = Override(200, body=b'{"data": {"count": 1}}', delay=0.05, header_drip=True)
    started = time.monotonic()
    with pytest.raises(FetchFailed, match="timeout"):
        DPartyClient(fake.base, timeout=0.5).fetch(stats.USER_ALIVE, None, None)
    assert time.monotonic() - started < 1.0  # the deadline covers connect, headers and body together


def test_an_abandoned_request_sends_nothing_more():
    from dparty_stats.adapters.dparty.client import _Abandoned, _Guard

    guard = _Guard()
    guard.abandon()
    with pytest.raises(_Abandoned):
        guard.check()

    class Sock:
        def __init__(self):
            self.shut = False

        def shutdown(self, how):
            self.shut = True

    late = Sock()
    with pytest.raises(_Abandoned):
        guard.opened(late)  # a connection that completes after the deadline is shut at once
    assert late.shut


def test_abandoning_shuts_open_sockets():
    import socket

    from dparty_stats.adapters.dparty.client import _Guard

    guard = _Guard()

    class Sock:
        calls = []

        def shutdown(self, how):
            self.calls.append(how)

    sock = Sock()
    guard.opened(sock)
    guard.abandon()
    assert Sock.calls == [socket.SHUT_RDWR]

    class Closed:
        def shutdown(self, how):
            raise OSError("already closed")

    guard2 = _Guard()
    guard2.opened(Closed())
    guard2.abandon()  # an already closed socket is fine


def test_a_loopback_base_never_goes_through_a_proxy(fake, monkeypatch):
    for name in ("HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy"):
        monkeypatch.setenv(name, "http://127.0.0.1:9")  # a proxy that refuses every connection
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    assert DPartyClient(fake.base).fetch(stats.USER_ALIVE, None, None).reading == Count(10)


def test_the_real_base_keeps_the_system_proxy_settings(monkeypatch):
    import urllib.request

    from dparty_stats.adapters.dparty.client import _Guard

    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example:3128")  # nothing is sent: only the opener is built
    opener = DPartyClient(REAL_BASE)._opener(_Guard())
    proxies = [h for h in opener.handlers if isinstance(h, urllib.request.ProxyHandler)]
    assert [h.proxies.get("https") for h in proxies] == ["http://proxy.example:3128"]


def test_a_closed_port_is_a_connection_failure():
    with FakeDParty() as server:
        base = server.base
    # Windows retries a refused connection for about two seconds, which the timeout may cut short first.
    with pytest.raises(FetchFailed, match="connection error|timeout"):
        DPartyClient(base, timeout=2).fetch(stats.USER_ALIVE, None, None)


def test_a_refused_request_never_reaches_the_server(fake, client):
    rogue = stats.Resource("rogue", "/api/v1/fixed-rooms", None, "count")
    with pytest.raises(FetchFailed, match="refused GET <not allowed>"):
        client.fetch(rogue, None, None)
    assert fake.requests == []


def test_the_client_takes_only_allowed_bases():
    with pytest.raises(ValueError):
        DPartyClient("https://staging.d-party.net")
    assert DPartyClient(REAL_BASE).base == REAL_BASE


def test_parse_errors_are_not_leaked_as_exceptions(fake, client, monkeypatch):
    from dparty_stats.adapters.dparty import client as module

    def broken(resource, body):
        raise UnexpectedAnswer("changed")

    monkeypatch.setattr(module, "parse", broken)
    with pytest.raises(FetchFailed, match="unexpected answer: changed"):
        client.fetch(stats.USER_ALIVE, None, None)


def test_connections_race_the_hosts_addresses(fake, monkeypatch):
    from dparty_stats.adapters.dparty import client as module

    used = []

    real = module.create_connection

    def recording(address, *args, **kwargs):
        used.append((address, kwargs.get("check") is not None))
        return real(address, *args, **kwargs)

    monkeypatch.setattr(module, "create_connection", recording)
    assert DPartyClient(fake.base).fetch(stats.USER_ALIVE, None, None).reading == Count(10)
    assert used and used[0][1]  # connect.py's race, with the guard's check


def test_a_request_abandoned_during_connect_never_reaches_the_server(fake, monkeypatch):
    import threading
    import time

    from dparty_stats.adapters.dparty import client as module

    real = module.create_connection
    connected = threading.Event()

    def slow(address, *args, **kwargs):
        sock = real(address, *args, **kwargs)
        time.sleep(0.6)  # the TCP connection completes long after the 0.2 s deadline
        connected.set()
        return sock

    monkeypatch.setattr(module, "create_connection", slow)
    with pytest.raises(FetchFailed, match="timeout"):
        DPartyClient(fake.base, timeout=0.2).fetch(stats.USER_ALIVE, None, None)
    assert connected.wait(2)
    time.sleep(0.3)  # give an unguarded request the time to arrive
    assert fake.requests == []


def test_https_registers_the_tls_socket_before_its_handshake(monkeypatch):
    import http.client

    from dparty_stats.adapters.dparty import client as module

    guard = module._Guard()
    order = []

    class Raw:
        def setsockopt(self, *args):
            pass

    class Tls:
        def do_handshake(self):
            order.append("handshake")

    class Context:
        def wrap_socket(self, sock, server_hostname, do_handshake_on_connect):
            assert not do_handshake_on_connect and server_hostname == "d-party.net"
            order.append("wrapped")
            return Tls()

    monkeypatch.setattr(module, "create_connection", lambda *a, **k: Raw())
    monkeypatch.setattr(guard, "opened", lambda sock: order.append(type(sock).__name__))
    connection = module._guarded(http.client.HTTPSConnection, guard)("d-party.net", context=Context())
    connection.connect()
    assert order == ["Raw", "wrapped", "Tls", "handshake"]


def test_https_through_a_proxy_checks_the_certificate_of_the_tunnel_host(monkeypatch):
    import http.client

    from dparty_stats.adapters.dparty import client as module

    guard = module._Guard()
    seen = {}

    class Raw:
        def setsockopt(self, *args):
            pass

    class Tls:
        def do_handshake(self):
            pass

    class Context:
        def wrap_socket(self, sock, server_hostname, do_handshake_on_connect):
            seen["server_hostname"] = server_hostname
            return Tls()

    monkeypatch.setattr(module, "create_connection", lambda address, *a, **k: seen.setdefault("tcp", address) and Raw())
    connection = module._guarded(http.client.HTTPSConnection, guard)("proxy.example", 3128, context=Context())
    connection.set_tunnel("d-party.net", 443)
    monkeypatch.setattr(connection, "_tunnel", lambda: seen.setdefault("tunnel", True))
    connection.connect()
    assert seen == {"tcp": ("proxy.example", 3128), "tunnel": True, "server_hostname": "d-party.net"}
