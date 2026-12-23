"""Back-off after failures and the Retry-After clamp (data-model.md ResourceState.failures)."""

import datetime as dt

import pytest

from dparty_stats.domain.backoff import INTERVAL, MAX_RETRY_AFTER, delay_after, retry_after_seconds, wait_after


def test_the_interval_is_a_minute():
    assert INTERVAL == 60


@pytest.mark.parametrize(("failures", "delay"), [(1, 60), (2, 120), (3, 240), (4, 480), (5, 900), (6, 900), (50, 900)])
def test_the_delay_grows_to_fifteen_minutes(failures, delay):
    assert delay_after(failures) == delay


def test_no_failure_means_the_normal_interval():
    assert delay_after(0) == INTERVAL


NOW = dt.datetime(2026, 12, 24, 3, 0, 0, tzinfo=dt.UTC)


@pytest.mark.parametrize(
    ("header", "seconds"),
    [
        ("120", 120),
        (" 30 ", 30),
        ("0", 0),
        ("999999", MAX_RETRY_AFTER),
        ("Thu, 24 Dec 2026 03:05:00 GMT", 300),
        ("Thu, 24 Dec 2026 02:00:00 GMT", 0),
        ("Fri, 25 Dec 2026 03:00:00 GMT", MAX_RETRY_AFTER),
    ],
)
def test_retry_after_in_seconds_or_as_a_date(header, seconds):
    assert retry_after_seconds(header, NOW) == seconds


@pytest.mark.parametrize("header", [None, "", "soon", "-5", "1.5", "Thu, 99 Foo 2026"])
def test_an_unreadable_retry_after_is_ignored(header):
    assert retry_after_seconds(header, NOW) is None


def test_the_wait_is_the_longer_of_the_back_off_and_retry_after():
    assert wait_after(1, None) == 60
    assert wait_after(1, 300) == 300
    assert wait_after(5, 300) == 900
    assert wait_after(1, 10) == 60
