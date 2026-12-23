"""The simulator: invented figures with the shapes of the real answers, no network."""

from dparty_stats.adapters.dparty.simulator import SimulatedDParty
from dparty_stats.application.ports import Fetched
from dparty_stats.domain import stats
from dparty_stats.domain.stats import Count, Series


def test_every_resource_has_an_invented_reading():
    sim = SimulatedDParty()
    for resource in stats.all_resources():
        fetched = sim.fetch(resource, None, None)
        assert isinstance(fetched, Fetched)
        if resource.kind == "count":
            assert isinstance(fetched.reading, Count) and fetched.reading.value >= 0
        else:
            assert isinstance(fetched.reading, Series) and len(fetched.reading.days) == 30


def test_longer_periods_count_more():
    sim = SimulatedDParty()
    values = [sim.fetch(stats.user_all(d), None, None).reading.value for d in stats.PERIODS]
    assert values == sorted(values) and len(set(values)) == 4


def test_live_figures_move_with_the_minute():
    sim = SimulatedDParty(minute=lambda: 0)
    first = sim.fetch(stats.USER_ALIVE, None, None).reading.value
    sim.minute = lambda: 1
    assert sim.fetch(stats.USER_ALIVE, None, None).reading.value != first
