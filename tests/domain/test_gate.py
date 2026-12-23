"""The request gate: only the GETs of contracts/d-party.md leave the process (constitution I)."""

import pytest

from dparty_stats.domain.gate import REAL_BASE, Gate, RequestRefused, choose_base

PATHS_WITH_DAYS = [
    "/api/v1/statistics/user-all-count",
    "/api/v1/statistics/room-all-count",
    "/api/v1/statistics/reaction-all-count",
    "/api/v1/statistics/active-user-per-day",
    "/api/v1/statistics/active-room-per-day",
]
PATHS_WITHOUT_DAYS = ["/api/v1/statistics/user-alive-count", "/api/v1/statistics/room-alive-count"]


@pytest.mark.parametrize("path", PATHS_WITHOUT_DAYS)
def test_live_counts_are_allowed_without_a_query(path):
    Gate(REAL_BASE).check("GET", REAL_BASE + path)


@pytest.mark.parametrize("path", PATHS_WITH_DAYS)
@pytest.mark.parametrize("days", ["1", "7", "30", "365", "42"])
def test_period_counts_and_series_are_allowed_with_days(path, days):
    Gate(REAL_BASE).check("GET", f"{REAL_BASE}{path}?days={days}")


@pytest.mark.parametrize("path", PATHS_WITH_DAYS)
def test_days_may_be_left_out(path):
    Gate(REAL_BASE).check("GET", REAL_BASE + path)


@pytest.mark.parametrize(
    "url",
    [
        REAL_BASE + "/api/v1/statistics/user-alive-count?days=7",  # no query on live counts
        REAL_BASE + "/api/v1/statistics/user-all-count?days=0",
        REAL_BASE + "/api/v1/statistics/user-all-count?days=366",
        REAL_BASE + "/api/v1/statistics/user-all-count?days=007",
        REAL_BASE + "/api/v1/statistics/user-all-count?days=+7",
        REAL_BASE + "/api/v1/statistics/user-all-count?days=7\n",
        REAL_BASE + "/api/v1/statistics/user-all-count?days=7&days=30",
        REAL_BASE + "/api/v1/statistics/user-all-count?days=7&x=1",
        REAL_BASE + "/api/v1/statistics/user-all-count?day=7",
        REAL_BASE + "/api/v1/statistics/user-all-count?",
        REAL_BASE + "/api/v1/statistics/user-all-count#frag",
        REAL_BASE + "/api/v1/statistics/reaction-count?days=7",  # out of scope endpoints too
        REAL_BASE + "/api/v1/statistics/effect-count",
        REAL_BASE + "/api/v1/statistics/hourly-average-user",
        REAL_BASE + "/api/v1/fixed-rooms",
        REAL_BASE + "/api/v1/rooms",
        REAL_BASE + "/api/v1/health",
        REAL_BASE + "/admin/",
        REAL_BASE + "/api/v1/statistics/user-alive-count/",
        REAL_BASE + "/api/v1/statistics/../fixed-rooms",
        REAL_BASE + "/api/v1/statistics/%75ser-alive-count",
        "http://d-party.net/api/v1/statistics/user-alive-count",
        "https://d-party.net:8443/api/v1/statistics/user-alive-count",
        "https://evil.example/api/v1/statistics/user-alive-count",
        "https://d-party.net.evil.example/api/v1/statistics/user-alive-count",
        "https://user" + "@d-party.net/api/v1/statistics/user-alive-count",  # userinfo (split for the scan)
        "https://D-PARTY.NET/api/v1/statistics/user-alive-count",
        "ftp://d-party.net/api/v1/statistics/user-alive-count",
        "not a url",
    ],
)
def test_everything_else_is_refused(url):
    with pytest.raises(RequestRefused):
        Gate(REAL_BASE).check("GET", url)


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "get"])
def test_only_get_is_allowed(method):
    with pytest.raises(RequestRefused):
        Gate(REAL_BASE).check(method, REAL_BASE + "/api/v1/statistics/user-alive-count")


def test_the_refusal_names_only_the_method_and_a_path_pattern():
    with pytest.raises(RequestRefused) as caught:
        Gate(REAL_BASE).check("POST", REAL_BASE + "/api/v1/fixed-rooms/secret-code?token=abc")
    assert str(caught.value) == "refused POST <not allowed>"
    with pytest.raises(RequestRefused) as caught:
        Gate(REAL_BASE).check("GET", REAL_BASE + "/api/v1/statistics/user-all-count?days=999")
    assert str(caught.value) == "refused GET /api/v1/statistics/user-all-count?<bad query>"


@pytest.mark.parametrize(
    "configured",
    ["http://127.0.0.1:8123", "http://localhost:8123", "http://[::1]:8123", "http://127.0.0.1:8123/"],
)
def test_a_loopback_base_may_be_chosen_for_tests(configured):
    base, warning = choose_base(configured)
    assert base == configured.rstrip("/") and warning is None
    Gate(base).check("GET", base + "/api/v1/statistics/user-alive-count")
    with pytest.raises(RequestRefused):
        Gate(base).check("GET", REAL_BASE + "/api/v1/statistics/user-alive-count")  # only the chosen base


@pytest.mark.parametrize(
    "configured",
    [
        "https://staging.d-party.net",
        "http://192.168.1.10:8000",
        "http://127.0.0.1.evil.example",
        "https://127.0.0.1:8123",
        "http://127.0.0.1:8123/api",
        "http://user@127.0.0.1:8123",
        "http://127.0.0.1:99999",
        "http://127.0.0.1:8123\n",
        "file:///etc/passwd",
        "garbage",
    ],
)
def test_any_other_base_is_ignored_with_a_warning(configured):
    base, warning = choose_base(configured)
    assert base == REAL_BASE
    assert warning and "ignored" in warning and configured not in warning


def test_no_configured_base_means_the_real_one():
    assert choose_base(None) == (REAL_BASE, None)
    assert choose_base("") == (REAL_BASE, None)


def test_a_gate_refuses_to_be_built_on_another_base():
    with pytest.raises(ValueError):
        Gate("https://evil.example")
