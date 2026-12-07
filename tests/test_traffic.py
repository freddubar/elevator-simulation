"""Tests through the traffic generator: same seed, same requests; each pattern has its shape."""

import pytest

from elevator.traffic import generate


def test_the_same_seed_gives_the_same_requests_and_another_seed_differs():
    first = generate("lunchtime", passengers=200, floors=60, duration=1800, seed=7)

    assert generate("lunchtime", passengers=200, floors=60, duration=1800, seed=7) == first
    assert generate("lunchtime", passengers=200, floors=60, duration=1800, seed=8) != first


@pytest.mark.parametrize("pattern", ["morning", "evening", "lunchtime"])
def test_every_generated_request_is_a_valid_trip_in_time_order(pattern):
    requests = generate(pattern, passengers=500, floors=20, duration=600, seed=1)

    assert len(requests) == 500
    assert len({passenger for _, passenger, _, _ in requests}) == 500
    assert [time for time, *_ in requests] == sorted(time for time, *_ in requests)
    assert all(0 <= time < 600 and 1 <= origin <= 20 and 1 <= dest <= 20 and origin != dest
               for time, _, origin, dest in requests)


def test_morning_trips_mostly_start_at_floor_1_going_up():
    requests = generate("morning", passengers=1000, floors=60, duration=1800, seed=1)

    share = sum(origin == 1 for _, _, origin, _ in requests) / len(requests)
    assert 0.75 <= share <= 0.85


def test_evening_trips_mostly_go_down_to_floor_1():
    requests = generate("evening", passengers=1000, floors=60, duration=1800, seed=1)

    share = sum(dest == 1 for _, _, _, dest in requests) / len(requests)
    assert 0.75 <= share <= 0.85


def test_lunchtime_trips_go_from_any_floor_to_any_floor():
    requests = generate("lunchtime", passengers=1000, floors=60, duration=1800, seed=1)

    assert sum(origin == 1 for _, _, origin, _ in requests) / len(requests) < 0.05
    assert sum(dest == 1 for _, _, _, dest in requests) / len(requests) < 0.05
    assert len({origin for _, _, origin, _ in requests}) == 60


def test_an_unknown_pattern_is_refused():
    with pytest.raises(ValueError, match="unknown traffic pattern 'rush'; choose one of: morning, evening, lunchtime"):
        generate("rush", passengers=10, floors=60, duration=100, seed=1)
