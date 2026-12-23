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
        (Override(302, {"Location": "https://elsewhere.example/"}), "HTTP 302", None),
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
