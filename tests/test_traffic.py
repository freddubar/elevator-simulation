"""Tests through the traffic generator: same seed, same requests; each pattern has its shape."""

import pytest

from elevator.traffic import generate


@pytest.mark.parametrize("pattern", ["morning", "evening", "lunchtime"])
def test_the_same_seed_gives_the_same_requests_and_another_seed_differs(pattern):
    first = generate(pattern, passengers=200, floors=60, duration=1800, seed=7)

    assert generate(pattern, passengers=200, floors=60, duration=1800, seed=7) == first
    assert generate(pattern, passengers=200, floors=60, duration=1800, seed=8) != first


@pytest.mark.parametrize("pattern", ["morning", "evening", "lunchtime"])
def test_every_generated_request_is_a_valid_trip_in_time_order(pattern):
    requests = generate(pattern, passengers=500, floors=20, duration=600, seed=1)

    assert len(requests) == 500
    assert len({passenger for _, passenger, _, _ in requests}) == 500
    assert [time for time, *_ in requests] == sorted(time for time, *_ in requests)
    assert all(0 <= time < 600 and 1 <= origin <= 20 and 1 <= destination <= 20 and origin != destination
               for time, _, origin, destination in requests)


def test_morning_trips_mostly_start_at_floor_1_going_up():
    requests = generate("morning", passengers=1000, floors=60, duration=1800, seed=1)

    share = sum(origin == 1 for _, _, origin, _ in requests) / len(requests)
    assert 0.75 <= share <= 0.85


def test_evening_trips_mostly_go_down_to_floor_1():
    requests = generate("evening", passengers=1000, floors=60, duration=1800, seed=1)

    share = sum(destination == 1 for _, _, _, destination in requests) / len(requests)
    assert 0.75 <= share <= 0.85


def test_lunchtime_trips_mostly_go_down_to_floor_1_in_the_first_half_and_up_from_it_in_the_second():
    requests = generate("lunchtime", passengers=1000, floors=60, duration=1800, seed=1)
    first_half = [(origin, destination) for time, _, origin, destination in requests if time < 900]
    second_half = [(origin, destination) for time, _, origin, destination in requests if time >= 900]

    assert 0.75 <= sum(destination == 1 for _, destination in first_half) / len(first_half) <= 0.85
    assert 0.75 <= sum(origin == 1 for origin, _ in second_half) / len(second_half) <= 0.85
    assert 0.45 <= len(first_half) / len(requests) <= 0.55


def test_half_the_lunchtime_lobby_trips_go_out_and_half_come_back():
    requests = generate("lunchtime", passengers=20000, floors=60, duration=1800, seed=1)
    out = sum(time < 900 and destination == 1 for time, _, _, destination in requests)
    back = sum(time >= 900 and origin == 1 for time, _, origin, _ in requests)

    assert 0.48 <= out / (out + back) <= 0.52


def test_in_a_two_step_lunchtime_people_go_out_at_step_0_and_come_back_at_step_1():
    requests = generate("lunchtime", passengers=1000, floors=60, duration=2, seed=1)
    step_0 = [destination for time, _, _, destination in requests if time == 0]
    step_1 = [origin for time, _, origin, _ in requests if time == 1]

    assert sum(destination == 1 for destination in step_0) / len(step_0) >= 0.75
    assert sum(origin == 1 for origin in step_1) / len(step_1) >= 0.75


@pytest.mark.parametrize("pattern", ["morning", "evening", "lunchtime"])
def test_a_period_of_one_step_puts_every_call_at_step_0(pattern):
    assert {time for time, *_ in generate(pattern, passengers=50, floors=60, duration=1, seed=1)} == {0}


def test_an_unknown_pattern_is_refused():
    with pytest.raises(ValueError, match="unknown traffic pattern 'rush'; choose one of: morning, evening, lunchtime"):
        generate("rush", passengers=10, floors=60, duration=100, seed=1)


def test_evening_traffic_is_not_morning_traffic_reversed():
    # Each pattern draws its own random numbers, so the two rush hours are independent samples.
    morning = generate("morning", passengers=200, floors=60, duration=1800, seed=1)
    evening = generate("evening", passengers=200, floors=60, duration=1800, seed=1)

    reversed_morning = [(time, passenger, destination, origin) for time, passenger, origin, destination in morning]
    assert evening != reversed_morning
    assert [time for time, *_ in evening] != [time for time, *_ in morning]


@pytest.mark.parametrize(
    "settings, message",
    [
        (dict(passengers=0), "passengers must be at least 1"),
        (dict(duration=0), "duration must be at least 1"),
        (dict(floors=1), "floors must be at least 2"),
    ],
)
def test_impossible_settings_are_refused(settings, message):
    with pytest.raises(ValueError, match=message):
        generate("morning", **{"passengers": 10, "floors": 60, "duration": 100, "seed": 1, **settings})
