"""The sky lobby, through the simulation function: express, low and high elevators, and changing (#63)."""

import pytest

from elevator.schedulers import RoundRobin
from elevator.simulation import Config, simulate


def row(time, passenger, source, dest):
    return {"time": time, "id": passenger, "source": source, "dest": dest}


def run(rows, elevators=3, floors=60, sky_lobby=30, scheduler=None):
    return simulate(rows, Config(elevators=elevators, floors=floors, sky_lobby=sky_lobby), scheduler or RoundRobin())


def test_a_passenger_whose_floors_no_elevator_stops_at_both_changes_at_the_sky_lobby():
    # 3 elevators: E1 express (1 and 30), E2 low (1-29), E3 high (30-60), which starts at 30.
    # Anna, 1 -> 45: E1 to floor 30, gets off and changes, E3 to 45.
    result = run([row(0, "anna", 1, 45)])

    assert result.positions[0] == (1, 1, 30)
    assert [(e.time, e.kind, e.elevator, e.floor) for e in result.events] == [
        (0, "assigned", "E1", 1),
        (1, "boarded", "E1", 1),
        (31, "changed", "E1", 30),
        (31, "assigned", "E3", 30),
        (32, "boarded", "E3", 30),
        (48, "arrived", "E3", 45),
    ]
    anna = result.passengers["anna"]
    # Wait: 1 at floor 1 plus 1 at the sky lobby; travel: 30 in E1 plus 16 in E3.
    assert (anna.wait, anna.travel, anna.total) == (2, 46, 48)


def test_an_elevator_carried_everyone_who_got_off_it_at_their_floor_or_to_change():
    # Anna changes from express E1 to high E3; Ben rides low E2 from 1 to 12.
    result = run([row(0, "anna", 1, 45), row(0, "ben", 1, 12)])

    assert [(e.name, e.carried) for e in result.summary.elevators] == [("E1", 1), ("E2", 1), ("E3", 1)]


@pytest.mark.parametrize("elevators, sky_lobby", [(2, 30), (3, 1), (3, 2), (3, 60)])
def test_a_sky_lobby_needs_3_elevators_and_a_floor_from_3_to_one_below_the_top(elevators, sky_lobby):
    # At floor 2 the low elevators (floor 1 up to the floor below the sky lobby) would stop at floor 1 only.
    with pytest.raises(ValueError):
        Config(elevators=elevators, floors=60, sky_lobby=sky_lobby)


@pytest.mark.parametrize("sky_lobby", [3, 59])
def test_the_sky_lobby_can_be_at_floor_3_or_just_below_the_top(sky_lobby):
    assert run([row(0, "anna", 1, 60), row(0, "ben", 60, 1)], sky_lobby=sky_lobby).passengers["anna"].arrived


class FirstOffered:
    """Sends each call to the first elevator offered, and remembers each ride and the elevators offered for it."""

    def __init__(self):
        self.offered = []

    def assign(self, call, elevators, now):
        self.offered.append((call.passenger, call.origin, call.destination, [view.name for view in elevators]))
        return 0


@pytest.mark.parametrize(
    "elevators, start",
    [(3, (1, 1, 30)), (4, (1, 1, 1, 30)), (5, (1, 1, 1, 30, 30)), (6, (1, 1, 1, 1, 30, 30)), (7, (1,) * 5 + (30, 30))],
)
def test_elevators_split_in_thirds_and_each_starts_at_its_lowest_stop(elevators, start):
    assert run([row(0, "anna", 1, 2)], elevators=elevators).positions[0] == start


def test_each_ride_is_offered_only_the_elevators_that_stop_at_both_its_floors():
    # 6 elevators: E1-E2 express (1 and 30), E3-E4 low (1-29), E5-E6 high (30-60).
    scheduler = FirstOffered()
    run(
        [row(0, "ben", 1, 12), row(0, "cleo", 1, 30), row(0, "dan", 30, 45), row(0, "anna", 1, 45)],
        elevators=6,
        scheduler=scheduler,
    )

    assert scheduler.offered == [
        ("ben", 1, 12, ["E3", "E4"]),
        ("cleo", 1, 30, ["E1", "E2"]),  # low elevators no longer reach 30 (#81)
        ("dan", 30, 45, ["E5", "E6"]),
        ("anna", 1, 30, ["E1", "E2"]),
        ("anna", 30, 45, ["E5", "E6"]),
    ]


def test_going_down_from_a_high_floor_to_a_low_floor_changes_at_the_sky_lobby_and_at_floor_1():
    # Eva, 45 -> 10 (#81): high E3 down to 30, express E1 (which comes up from 1 for her) down to 1, low E2 up to 10.
    result = run([row(0, "eva", 45, 10)])

    assert [(e.time, e.kind, e.elevator, e.floor) for e in result.events] == [
        (0, "assigned", "E3", 45), (16, "boarded", "E3", 45), (32, "changed", "E3", 30),
        (32, "assigned", "E1", 30), (62, "boarded", "E1", 30), (92, "changed", "E1", 1),
        (92, "assigned", "E2", 1), (93, "boarded", "E2", 1), (103, "arrived", "E2", 10),
    ]


def test_someone_changing_keeps_their_first_call_time_and_boards_before_a_later_caller_at_the_sky_lobby():
    # Capacity 1. Gus takes high E3 from 30 up to 40. Fay calls at 30 at step 27 to go up; E3 has left.
    # Anna (first call at 0) gets off express E1 at 30 at step 31 and also waits for E3. When E3 is back
    # at 30 both want the one seat: Anna called first (step 0, not 31), so she boards and Fay is left behind.
    result = simulate(
        [row(0, "anna", 1, 45), row(25, "gus", 30, 40), row(27, "fay", 30, 35)],
        Config(elevators=3, floors=60, capacity=1, sky_lobby=30),
        RoundRobin(),
    )

    anna, fay = result.passengers["anna"], result.passengers["fay"]
    assert (anna.changed, anna.wait) == (31, 1 + 17)  # on E3 at 48: 17 steps after getting off at 31
    assert fay.times_left_behind == 1


@pytest.mark.parametrize(
    "trip, events",
    [
        # Hal, 10 -> 45: low E2 down to 1, express E1 up to 30, high E3 on to 45 (#81).
        ((0, "hal", 10, 45), [(0, "assigned", "E2", 10), (10, "boarded", "E2", 10), (20, "changed", "E2", 1),
                               (20, "assigned", "E1", 1), (21, "boarded", "E1", 1), (51, "changed", "E1", 30),
                               (51, "assigned", "E3", 30), (52, "boarded", "E3", 30), (68, "arrived", "E3", 45)]),
        # Ida, 45 -> 1: high E3 (from 30) up to fetch her and down to 30, then express E1, the only one to 1.
        ((0, "ida", 45, 1), [(0, "assigned", "E3", 45), (16, "boarded", "E3", 45), (32, "changed", "E3", 30),
                              (32, "assigned", "E1", 30), (62, "boarded", "E1", 30), (92, "arrived", "E1", 1)]),
    ],
)
def test_trips_across_the_sky_lobby_change_at_it_in_either_direction(trip, events):
    result = run([trip])

    assert [(e.time, e.kind, e.elevator, e.floor) for e in result.events] == events


def test_someone_left_behind_while_changing_calls_again_and_still_arrives():
    # Capacity 1, 4 elevators: E1 express, E2-E3 low, E4 high. Anna (E2) and Ben (E3) both go 10 -> 45, reach
    # floor 1 at step 20 and call for E1. Anna's call comes first, so she boards; Ben is left behind, calls again,
    # and E1 collects him when it is back from 30. He changes again at 30 to E4.
    result = simulate(
        [row(0, "anna", 10, 45), row(0, "ben", 10, 45)], Config(elevators=4, floors=60, capacity=1, sky_lobby=30),
        RoundRobin(),
    )

    ben = result.passengers["ben"]
    assert [(e.time, e.kind) for e in result.events if e.passenger == "ben"][2:] == [
        (20, "changed"), (20, "assigned"), (21, "left_behind"), (21, "assigned"), (81, "boarded"),
        (111, "changed"), (111, "assigned"), (127, "boarded"), (143, "arrived"),
    ]
    # Wait: 10 at floor 10, 61 at floor 1 (20 to 81), 16 at the sky lobby (111 to 127); travel: 10 + 30 + 16.
    assert (ben.times_left_behind, ben.wait, ben.travel, ben.total) == (1, 87, 56, 143)


def test_a_change_call_reaches_the_scheduler_before_a_first_call_made_in_the_same_step():
    # Anna gets off express E1 at 30 at step 31 to change; Cleo first calls at 30 at step 31. Anna's call is
    # assigned with the calls made again, so it comes first (B11).
    scheduler = FirstOffered()
    run([row(0, "anna", 1, 45), row(31, "cleo", 30, 50)], elevators=6, scheduler=scheduler)

    assert [(p, origin, destination) for p, origin, destination, _ in scheduler.offered] == [
        ("anna", 1, 30), ("anna", 30, 45), ("cleo", 30, 50),
    ]


def test_with_a_sky_lobby_idle_elevators_stay_where_they_are_even_with_call_history():
    # Rule C11. 20 floors, sky lobby at 10: E1 express (1, 10), E2 low (1-9), E3 high (10-20). Anna (12 -> 18) rides
    # E3, which is idle at 18 from step 10; Ben calls from floor 12 at step 40. Without a sky lobby the idle elevators
    # would head for floor 12; here they stay where they are.
    from elevator.schedulers import scheduler_named

    result = run([row(0, "anna", 12, 18), row(40, "ben", 12, 14)], floors=20, sky_lobby=10,
                 scheduler=scheduler_named("lowest-added-time", call_history=True))
    assert set(result.positions[10:41]) == {(1, 1, 18)}


def test_from_a_low_floor_to_a_high_floor_one_rides_down_to_floor_1_then_express_then_high():
    # 3 elevators: E1 express (1 and 30), E2 low (1-29), E3 high (30-60). p211, 28 -> 35 (#81): E2 fetches them
    # at 28 and takes them down to 1, E1 takes them up to 30, E3 on to 35. Waits: 28 + 1 + 1.
    result = run([row(0, "p211", 28, 35)])

    assert [(e.time, e.kind, e.elevator, e.floor) for e in result.events] == [
        (0, "assigned", "E2", 28), (28, "boarded", "E2", 28), (56, "changed", "E2", 1),
        (56, "assigned", "E1", 1), (57, "boarded", "E1", 1), (87, "changed", "E1", 30),
        (87, "assigned", "E3", 30), (88, "boarded", "E3", 30), (94, "arrived", "E3", 35),
    ]
    p211 = result.passengers["p211"]
    assert (p211.wait, p211.travel, p211.total) == (30, 64, 94)


@pytest.mark.parametrize(
    "trip, events",
    [
        # Kim, 28 -> 30: low E2 down to 1, express E1 up to 30 (low elevators no longer reach 30).
        ((0, "kim", 28, 30), [(0, "assigned", "E2", 28), (28, "boarded", "E2", 28), (56, "changed", "E2", 1),
                               (56, "assigned", "E1", 1), (57, "boarded", "E1", 1), (87, "arrived", "E1", 30)]),
        # Lou, 30 -> 28: express E1 (up from 1 for him) down to 1, low E2 up to 28.
        ((0, "lou", 30, 28), [(0, "assigned", "E1", 30), (30, "boarded", "E1", 30), (60, "changed", "E1", 1),
                               (60, "assigned", "E2", 1), (61, "boarded", "E2", 1), (89, "arrived", "E2", 28)]),
        # Max, 1 -> 30: one express ride.
        ((0, "max", 1, 30), [(0, "assigned", "E1", 1), (1, "boarded", "E1", 1), (31, "arrived", "E1", 30)]),
        # Ned, 5 -> 12: one low ride.
        ((0, "ned", 5, 12), [(0, "assigned", "E2", 5), (5, "boarded", "E2", 5), (13, "arrived", "E2", 12)]),
    ],
)
def test_trips_to_or_from_the_sky_lobby_and_within_the_low_floors_take_the_routes_of_the_rule(trip, events):
    # G2 (#81): one ride when one elevator stops at both floors, else to the sky lobby when an elevator here stops
    # there, else to floor 1.
    assert [(e.time, e.kind, e.elevator, e.floor) for e in run([trip]).events] == events
