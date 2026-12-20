"""The crowd test: the brief's first objective, every passenger served eventually, where it is hardest.

In buildings made up like Jenny's (README 1.3), a crowd calls from one floor again and again, each group enough to
fill every elevator, while one passenger waits on a floor above it. Run once with the crowd calling until time 50,
then until time 150: if that passenger is served whatever the crowd does, their wait does not grow. Each building is
drawn from a fixed seed, so a failure names a case that can be run again.
"""

import random

import pytest

from elevator.simulation import Config, simulate

BUILDINGS = 30
CROWD_UNTIL = (50, 150)  # the crowd calls until time 50, then 3 times longer


def crowd_building(seed, crowd_until):
    rng = random.Random(seed)
    elevators, capacity, floors = rng.randint(2, 3), rng.randint(1, 3), rng.randint(5, 9)
    config = Config(elevators=elevators, floors=floors, capacity=capacity)
    crowd_floor = rng.randint(1, config.floors - 3)
    lone_floor = rng.randint(crowd_floor + 1, config.floors - 1)
    round_trip = 2 * (config.floors - crowd_floor) + 4  # up and back, plus a stop at each end each way
    every = rng.randint(round_trip // 2, round_trip)  # a new group about once per round trip, as in Jenny's case
    rows = [(t, f"g{t}-{k}", crowd_floor, config.floors)
            for t in range(0, crowd_until + 1, every) for k in range(config.elevators * config.capacity)]
    rows.append((1, "lone", lone_floor, rng.randint(lone_floor + 1, config.floors)))
    return config, rows


def lone_waits(seed, scheduler):
    """The lone passenger's wait with the crowd calling until the first time in CROWD_UNTIL, then until the second."""
    return [simulate(rows, config, scheduler).passengers["lone"].wait
            for config, rows in (crowd_building(seed, until) for until in CROWD_UNTIL)]


def failures(scheduler):
    return [seed for seed in range(BUILDINGS) if (waits := lone_waits(seed, scheduler))[1] > waits[0]]


@pytest.mark.slow
def test_under_lowest_added_time_a_longer_crowd_never_makes_the_lone_passenger_wait_longer():
    assert failures("lowest-added-time") == []

