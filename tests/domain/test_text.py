"""Figure formats and ages (data-model.md, "Figure formats")."""

import pytest

from dparty_stats.domain.text import age, figure


@pytest.mark.parametrize(
    ("n", "candidates"),
    [
        (None, ("--",)),
        (0, ("0",)),
        (6, ("6",)),
        (999, ("999",)),
        (1000, ("1,000", "1k")),
        (9214, ("9,214", "9.214k", "9.21k")),
        (52827, ("52,827", "52.83k", "52.8k")),
        (486301, ("486,301", "486.3k", "486k")),
        (1234567, ("1,234,567", "1.235M", "1.23M")),
        (999950, ("999,950", "1M")),
        (999499, ("999,499", "999.5k", "999k")),
        (2_000_000_000, ("2,000,000,000", "2G")),
        (999_999_999_999, ("999,999,999,999", "1T")),
    ],
)
def test_figures_offer_the_whole_number_then_shorter_forms(n, candidates):
    assert figure(n) == candidates


@pytest.mark.parametrize(
    ("seconds", "text"),
    [(0, "0m ago"), (59, "0m ago"), (60, "1m ago"), (185, "3m ago"), (3599, "59m ago"), (3600, "1h ago"),
     (7300, "2h ago"), (-5, "0m ago"), (47 * 3600, "47h ago"), (48 * 3600, "2d ago"), (400 * 86400, "99d ago")],
)  # fmt: skip
def test_ages(seconds, text):
    assert age(seconds) == text
