"""Always-true checks: rules that must hold in every run, checked on many random small buildings.

The hand-worked tests in test_simulation.py pin exact numbers on small cases; these check that big and
odd runs never break a rule, under every scheduler. Each building is drawn from a fixed seed, so a
failure names a case that can be run again.
"""

import random
import statistics
from collections import Counter
from dataclasses import replace

import pytest

from elevator.schedulers import SCHEDULERS, LowestAddedTime, scheduler_named
from elevator.simulation import Config, simulate
from elevator.traffic import generate

BUILDINGS = 150
MOST_ELEVATORS, MOST_FLOORS, MOST_PASSENGERS = 4, 15, 20  # README 3.1 states these sizes


def random_building(seed, sky_lobby=False):
    rng = random.Random(seed)
    config = Config(elevators=rng.randint(1, MOST_ELEVATORS), floors=rng.randint(2, MOST_FLOORS), capacity=rng.randint(1, 4))
    rows = []
    for i in range(rng.randint(1, MOST_PASSENGERS)):
        origin = rng.randint(1, config.floors)
        destination = rng.choice([f for f in range(1, config.floors + 1) if f != origin])
        rows.append((rng.randint(0, 30), f"p{i}", origin, destination))
    if sky_lobby and config.elevators >= 3 and config.floors >= 4:  # drawn last: the same building, with a sky lobby
        config = replace(config, sky_lobby=rng.randint(3, config.floors - 1))
    return config, rows


def nearest_rank(values, percent):
    """The smallest value with at least `percent`% of the values at or below it, by trying each value."""
    return min(v for v in values if 100 * sum(w <= v for w in values) >= percent * len(values))


def idle_shares_from_events(result):
    """Each elevator's share of time steps begun with nobody on board or assigned, rebuilt from the events."""
    steps = len(result.positions) - 1
    shares = []
    for name in result.elevators:
        mine = [e for e in result.events if e.elevator == name]
        idle = 0
        for t in range(steps):
            # Everyone assigned to it up to step t (calls at t are assigned before it moves),
            # minus those who left its queue or its car by then.
            busy = sum(1 for e in mine if e.time <= t and e.kind == "assigned")
            busy -= sum(1 for e in mine if e.time <= t and e.kind in ("arrived", "left_behind", "changed"))
            idle += busy == 0
        shares.append(idle / steps)
    return shares


def watching(make):
    """A real scheduler that also records every call it is shown, with the time it is shown, in `shown`.

    It stays the scheduler itself rather than a wrapper, so the simulation still sees call history and moves
    idle elevators (C11) when the scheduler has it on."""
    scheduler = make()
    scheduler.shown, assign = [], scheduler.assign

    def assign_and_record(call, elevators, now):
        scheduler.shown.append((now, call, [c.time for view in elevators for c in view.waiting_calls]))
        return assign(call, elevators, now)

    scheduler.assign = assign_and_record
    return scheduler


# Every scheduler, plus lowest added time at the two ends of the fairness lever (C5), and the two schedulers
# that take call history with it on (C10, C11: idle elevators move toward the floors people called from).
SCHEDULER_MAKERS = {
    **{name: lambda name=name: scheduler_named(name) for name in SCHEDULERS},
    "lowest-added-time, weight 0": lambda: LowestAddedTime(weight=0),
    "lowest-added-time, weight 8": lambda: LowestAddedTime(weight=8),
    "lowest-added-time, call history": lambda: scheduler_named("lowest-added-time", call_history=True),
    "nearest-car, call history": lambda: scheduler_named("nearest-car", call_history=True),
}


@pytest.mark.parametrize("name", list(SCHEDULER_MAKERS))
def test_every_run_keeps_the_rules_that_must_always_hold(name):
    # Every building once as drawn, then again with a sky lobby where it has 3 elevators and 4 floors or more.
    for seed, sky_lobby in [(seed, False) for seed in range(BUILDINGS)] + [(seed, True) for seed in range(BUILDINGS)]:
        config, rows = random_building(seed, sky_lobby)
        if sky_lobby and config.sky_lobby is None:
            continue
        scheduler = watching(SCHEDULER_MAKERS[name])
        result = simulate(rows, config, scheduler)
        case = f"{name}, building seed {seed}{', with a sky lobby' if sky_lobby else ''}"
        records = result.passengers
        positions = result.positions
        end = len(positions) - 1

        # Everyone arrives (all rows are valid here).
        assert len(records) == len(rows) and not result.skipped, case
        assert all(r.arrived is not None for r in records.values()), case

        # Elevators stay between the lowest and highest floor they stop at (the whole building without a
        # sky lobby) and move at most one floor per time step.
        stops = config.stops()
        for before, after in zip(positions, positions[1:]):
            assert all(min(stops[i]) <= floor <= max(stops[i]) for i, floor in enumerate(after)), case
            assert all(abs(a - b) <= 1 for a, b in zip(before, after)), case

        # Nobody is faster than a private elevator waiting at their floor (board, travel, get off).
        for r in records.values():
            assert r.wait >= 1 and r.total >= abs(r.destination - r.origin) + 2, case
            assert r.arrived <= end, case

        # Boarding happens at the origin, or where the passenger last got off to change (floor 1 or the sky lobby),
        # and arriving at the destination; always at a floor the elevator stops at, with the elevator there for the
        # whole stop. No elevator ever carries more than its capacity.
        index = {elevator: i for i, elevator in enumerate(result.elevators)}
        on_board = Counter()
        at = {p: (r.origin, r.first_call) for p, r in records.items()}  # where each passenger waits, and since when
        boarded_at, rides, changes, waited = {}, [], Counter(), Counter()
        for e in result.events:
            record = records[e.passenger]
            if e.kind in ("boarded", "arrived", "changed"):
                floor = {"boarded": at[e.passenger][0], "arrived": record.destination}.get(e.kind, e.floor)
                assert e.floor == floor and floor in stops[index[e.elevator]], case
                assert positions[e.time - 1][index[e.elevator]] == floor == positions[e.time][index[e.elevator]], case
                on_board[e.elevator] += 1 if e.kind == "boarded" else -1
                assert 0 <= on_board[e.elevator] <= config.capacity, case
                if e.kind == "boarded":
                    boarded_at[e.passenger] = e.time
                    waited[e.passenger] += e.time - at[e.passenger][1]
                else:
                    rides.append((e.elevator, boarded_at[e.passenger], e.time, floor))
                if e.kind == "changed":
                    assert floor in (1, config.sky_lobby), case
                    at[e.passenger] = (floor, e.time)
                    changes[e.passenger] += 1
        # Only someone whose floors no elevator stops at both of changes, at most twice (G2); their wait is every
        # wait added, from the first call and from each change (G4).
        for p, r in records.items():
            one_ride = any(r.origin in floors and r.destination in floors for floors in stops)
            assert (changes[p] == 0) == one_ride and changes[p] <= 2, case
            assert (r.changed is None) == one_ride, case
            assert r.wait == waited[p], case

        # On every ride the elevator only moves toward the floor where the passenger gets off (B2 and the sweep).
        for elevator, on, off, floor_off in rides:
            track = [floors[index[elevator]] for floors in positions[on : off + 1]]
            step = 1 if floor_off > track[0] else -1
            assert all((b - a) * step >= 0 for a, b in zip(track, track[1:])), case

        # The summary matches the passenger records and the events log.
        s = result.summary
        waits = [r.wait for r in records.values()]
        totals = [r.total for r in records.values()]
        assert (s.wait_min, s.wait_max, s.total_min, s.total_max) == (min(waits), max(waits), min(totals), max(totals)), case
        assert s.wait_average == pytest.approx(statistics.mean(waits)), case
        assert s.total_average == pytest.approx(statistics.mean(totals)), case
        assert s.wait_median == statistics.median(waits) and s.total_median == statistics.median(totals), case
        assert s.wait_p95 == nearest_rank(waits, 95) and s.total_p95 == nearest_rank(totals, 95), case
        assert s.wait_p99 == nearest_rank(waits, 99) and s.total_p99 == nearest_rank(totals, 99), case
        assert s.left_behind == sum(e.kind == "left_behind" for e in result.events), case
        arrivals = Counter(e.elevator for e in result.events if e.kind in ("arrived", "changed"))
        assert [(f.name, f.carried) for f in s.elevators] == [(name, arrivals[name]) for name in result.elevators], case
        assert [f.idle_share for f in s.elevators] == pytest.approx(idle_shares_from_events(result)), case
        assert [slow.total for slow in s.slowest] == sorted(totals, reverse=True)[:5], case
        assert all(records[slow.passenger].total == slow.total for slow in s.slowest), case
        assert s.best_possible_average == pytest.approx(statistics.mean(abs(d - o) + 2 for _, _, o, d in rows)), case

        # No scheduler sees a call before its request's time, or a waiting call from the future; each
        # passenger's first call reaches it exactly at their request's time.
        request_time = {passenger: time for time, passenger, _, _ in rows}
        assert all(now >= request_time[call.passenger] and all(t <= now for t in waiting)
                   for now, call, waiting in scheduler.shown), case
        first_shown = {}
        for now, call, _ in scheduler.shown:
            first_shown.setdefault(call.passenger, now)
        assert first_shown == request_time, case
        assert all(r.first_call == request_time[p] for p, r in records.items()), case


@pytest.mark.parametrize("name", list(SCHEDULERS))
def test_the_percentiles_match_their_definition_on_runs_big_enough_to_tell_them_from_the_worst(name):
    # The random buildings above have at most 20 passengers, where the 95th and 99th percentiles are
    # the worst value. With 250 passengers the 99th is the 248th value and the 95th the 238th.
    result = simulate(generate("lunchtime", 250, 20, 600, seed=1), Config(floors=20), name)

    records = result.passengers.values()
    s = result.summary
    for figures, values in (((s.wait_p95, s.wait_p99), [r.wait for r in records]),
                            ((s.total_p95, s.total_p99), [r.total for r in records])):
        assert figures == (nearest_rank(values, 95), nearest_rank(values, 99))
        assert sorted(values)[247] == figures[1] and sorted(values)[237] == figures[0]
