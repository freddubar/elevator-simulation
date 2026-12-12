"""The crowd test: the brief's first objective, every passenger served eventually, where it is hardest.

In buildings made up like Pia's (README 2.3), a crowd calls from one floor again and again, each group enough to
fill every elevator, while one passenger waits on a floor above it. Run once with the crowd calling until time 50,
then until time 150: if that passenger is served whatever the crowd does, their wait does not grow. Each building is
drawn from a fixed seed, so a failure names a case that can be run again.
"""

import random
import re
from pathlib import Path

import pytest

from elevator.simulation import Config, simulate

BUILDINGS = 30
README = Path(__file__).resolve().parent.parent / "README.md"


def crowd_building(seed, crowd_until):
    rng = random.Random(seed)
    elevators, capacity, floors = rng.randint(2, 3), rng.randint(1, 3), rng.randint(5, 9)
    config = Config(elevators=elevators, floors=floors, capacity=capacity)
    crowd_floor = rng.randint(1, config.floors - 3)
    lone_floor = rng.randint(crowd_floor + 1, config.floors - 1)
    round_trip = 2 * (config.floors - crowd_floor) + 4
    every = rng.randint(round_trip // 2, round_trip)  # a new group about once per round trip, as in Pia's case
    rows = [(t, f"g{t}-{k}", crowd_floor, config.floors)
            for t in range(0, crowd_until + 1, every) for k in range(config.elevators * config.capacity)]
    rows.append((1, "lone", lone_floor, rng.randint(lone_floor + 1, config.floors)))
    return config, rows


def lone_waits(seed, scheduler):
    """The lone passenger's wait with the crowd calling until time 50, then until time 150 (3 times longer)."""
    return [simulate(rows, config, scheduler).passengers["lone"].wait
            for config, rows in (crowd_building(seed, 50), crowd_building(seed, 150))]


def failures(scheduler):
    return [seed for seed in range(BUILDINGS) if (waits := lone_waits(seed, scheduler))[1] > waits[0]]


@pytest.mark.slow
def test_under_lowest_added_time_a_longer_crowd_never_makes_the_lone_passenger_wait_longer():
    assert failures("lowest-added-time") == []


@pytest.mark.slow
def test_round_robin_and_nearest_car_fail_the_crowd_test_as_many_times_as_the_readme_says():
    round_robin, nearest_car = len(failures("round-robin")), len(failures("nearest-car"))
    row = next(line for line in README.read_text(encoding="utf-8").splitlines() if line.startswith("| **Every passenger is served eventually**"))
    row = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", row)  # each link as the words a reader sees
    assert f"in all {BUILDINGS} buildings; round robin fails it in {round_robin}, nearest car in {nearest_car} " in row
    assert f"The crowd test: in {BUILDINGS} made-up buildings" in row
    assert "made to last 3 times longer" in row
