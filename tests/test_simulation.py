"""Tests through the simulation function: rows and settings in, positions, events and times out."""

import pytest

from elevator.model import Call, Direction, ElevatorView
from elevator.schedulers import LowestAddedTime, RoundRobin, scheduler_named
from elevator.simulation import Config, simulate
from elevator.traffic import generate


def row(time, passenger, source, dest):
    return {"time": time, "id": passenger, "source": source, "dest": dest}


def run(rows, elevators=1, floors=60, capacity=10):
    return simulate(rows, Config(elevators=elevators, floors=floors, capacity=capacity), RoundRobin())


def test_anchor_case_one_passenger_floor_1_to_5():
    result = run([row(0, "anna", 1, 5)])

    assert [floors[0] for floors in result.positions] == [1, 1, 2, 3, 4, 5, 5]
    anna = result.passengers["anna"]
    assert (anna.wait, anna.travel, anna.total) == (1, 5, 6)


def test_getting_off_and_getting_on_share_one_stop():
    # Anna rides 1 -> 3; Ben waits at 3 for floor 6. At floor 3 one stop lets Anna off and Ben on.
    result = run([row(0, "anna", 1, 3), row(0, "ben", 3, 6)])

    assert [floors[0] for floors in result.positions] == [1, 1, 2, 3, 3, 4, 5, 6, 6]
    anna, ben = result.passengers["anna"], result.passengers["ben"]
    assert (anna.wait, anna.travel) == (1, 3)
    assert (ben.wait, ben.travel) == (4, 4)


def test_two_passengers_with_the_same_trip_board_and_arrive_in_one_stop_each():
    result = run([row(0, "anna", 1, 5), row(0, "ben", 1, 5)])

    assert [floors[0] for floors in result.positions] == [1, 1, 2, 3, 4, 5, 5]
    assert [result.passengers[p].total for p in ("anna", "ben")] == [6, 6]


def test_elevator_going_up_passes_a_passenger_going_down_and_collects_them_on_the_way_back():
    # Anna rides 1 -> 10. Ben waits at 5 to go down to 2: the elevator passes him going up,
    # turns at 10, and he boards on the way down.
    result = run([row(0, "anna", 1, 10), row(0, "ben", 5, 2)])

    floors = [f[0] for f in result.positions]
    assert floors[4:8] == [4, 5, 6, 7]  # no stop at floor 5 going up
    assert floors[15:18] == [6, 5, 5]  # the stop at floor 5 going down
    ben = result.passengers["ben"]
    assert (ben.boarded, ben.arrived) == (17, 21)
    assert (ben.wait, ben.travel, ben.total) == (17, 4, 21)
    assert result.passengers["anna"].arrived == 11


def test_idle_elevator_serves_the_nearest_of_passengers_who_called_in_the_same_step():
    # After Anna's trip the elevator is idle at floor 5. At time 8 Ben (floor 10, going down to 1)
    # and Cleo (floor 5, going down to 2) call in the same step; Ben is first in the file.
    # Cleo is at the elevator's floor, so she boards at once; then it goes up for Ben.
    result = run([row(0, "anna", 1, 5), row(8, "ben", 10, 1), row(8, "cleo", 5, 2)])

    ben, cleo = result.passengers["ben"], result.passengers["cleo"]
    assert (cleo.boarded, cleo.arrived, cleo.total) == (9, 13, 5)
    assert (ben.boarded, ben.arrived, ben.total) == (22, 32, 24)


def test_settings_must_have_at_least_one_elevator_two_floors_and_room_for_one():
    for bad in (dict(elevators=0), dict(floors=1), dict(capacity=0)):
        with pytest.raises(ValueError):
            Config(**bad)


class RecordingScheduler:
    """Sends every call to E1 and remembers what it was shown, and when."""

    def __init__(self):
        self.seen = []

    def assign(self, call, elevators, now):
        self.seen.append((now, call.passenger, call.time))
        return 0


def test_scheduler_only_receives_calls_whose_time_has_been_reached():
    scheduler = RecordingScheduler()
    rows = [row(0, "anna", 1, 4), row(3, "ben", 2, 6), row(40, "cleo", 9, 1)]

    simulate(rows, Config(elevators=2), scheduler)

    assert scheduler.seen == [
        (0, "anna", 0),
        (3, "ben", 3),
        (40, "cleo", 40),
    ]


def test_positions_have_every_elevator_at_every_step_and_events_record_each_assignment_boarding_and_arrival():
    # Round Robin: Anna -> E1, Ben -> E2.
    result = run([row(0, "anna", 1, 5), row(0, "ben", 1, 3)], elevators=2)

    assert result.positions == [(1, 1), (1, 1), (2, 2), (3, 3), (4, 3), (5, 3), (5, 3)]
    assert [(e.time, e.passenger, e.kind, e.elevator, e.floor) for e in result.events] == [
        (0, "anna", "assigned", "E1", 1),
        (0, "ben", "assigned", "E2", 1),
        (1, "anna", "boarded", "E1", 1),
        (1, "ben", "boarded", "E2", 1),
        (4, "ben", "arrived", "E2", 3),
        (6, "anna", "arrived", "E1", 5),
    ]


def test_summary_has_min_max_and_average_wait_and_total_time():
    # Same trips as the shared-stop test: Anna waits 1, total 4; Ben waits 4, total 8.
    summary = run([row(0, "anna", 1, 3), row(0, "ben", 3, 6)]).summary

    assert summary.passengers == 2
    assert (summary.wait_min, summary.wait_max, summary.wait_average) == (1, 4, 2.5)
    assert (summary.total_min, summary.total_max, summary.total_average) == (4, 8, 6.0)


def test_simulation_can_be_called_with_plain_request_tuples_and_default_settings():
    # The brief's sample as a Python list, with 3 elevators, 60 floors and Round Robin by default.
    result = simulate([(0, "passenger1", 1, 51), (0, "passenger2", 1, 37), (10, "passenger3", 20, 1)])

    assert result.positions[0] == (1, 1, 1)
    assert [result.passengers[p].total for p in ("passenger1", "passenger2", "passenger3")] == [52, 38, 40]


def test_rows_out_of_time_order_give_the_same_run_as_the_sorted_file_with_ties_in_file_order():
    # At time 5, zoe (floor 6) comes before anna (floor 1) in the file: neither name nor floor order.
    unsorted = [row(5, "zoe", 6, 1), row(0, "ben", 2, 4), row(5, "anna", 1, 3), row(2, "dan", 3, 1)]
    in_order = [row(0, "ben", 2, 4), row(2, "dan", 3, 1), row(5, "zoe", 6, 1), row(5, "anna", 1, 3)]

    got, expected = run(unsorted, elevators=2), run(in_order, elevators=2)

    assert got.positions == expected.positions
    assert got.events == expected.events
    # Round Robin: ben E1, dan E2, then zoe E1 before anna E2 (file order kept at time 5).
    assert [(e.passenger, e.elevator) for e in got.events if e.kind == "assigned"] == [
        ("ben", "E1"), ("dan", "E2"), ("zoe", "E1"), ("anna", "E2"),
    ]


@pytest.mark.parametrize(
    "bad_row, reason",
    [
        (row(0, "zed", 1, 11), "floor 11 is outside 1..10"),
        (row(0, "zed", 0, 4), "floor 0 is outside 1..10"),
        (row(0, "zed", 4, 4), "origin and destination are the same floor (4)"),
        (row(0, "anna", 2, 3), "id anna is already used by an earlier row"),
        (row("soon", "zed", 1, 3), "time is not a whole number: 'soon'"),
        (row(0, "zed", "2.5", 3), "source is not a whole number: '2.5'"),
        (row(-1, "zed", 1, 3), "time is before 0"),
        ({"time": 0, "id": "zed", "source": 1, "dest": None}, "dest is missing"),
        (row(0, "", 1, 3), "id is missing"),
        ((0, "zed", 1), "expected 4 values (time, id, source, dest), got 3"),
        ((0, "zed", 1, 3, "extra"), "expected 4 values (time, id, source, dest), got 5"),
        (None, "expected a row of 4 values (time, id, source, dest)"),
        (5, "expected a row of 4 values (time, id, source, dest)"),
        ("0b14", "expected a row of 4 values (time, id, source, dest)"),
        (row("1_0", "zed", 1, 3), "time is not a whole number: '1_0'"),
        (row(0, "zed", "\u0663", 4), "source is not a whole number: '\u0663'"),
        (row(0, "zed", "1" * 5000, 3), "source is too large"),
        (b"", "expected a row of 4 values (time, id, source, dest)"),
        ({"time": 0, "id": "zed", "source": 1, "dest": 3, None: ["x"]}, "expected 4 values (time, id, source, dest), got 5"),
    ],
)
def test_a_bad_row_is_skipped_with_its_reason_and_the_other_rows_run_as_normal(bad_row, reason):
    result = run([row(0, "anna", 1, 5), bad_row], floors=10)

    assert [(s.row, s.reason) for s in result.skipped] == [(2, reason)]
    assert list(result.passengers) == ["anna"]
    assert [f[0] for f in result.positions] == [1, 1, 2, 3, 4, 5, 5]


def test_scheduler_sees_calls_from_an_unsorted_file_only_at_their_time():
    scheduler = RecordingScheduler()
    rows = [row(7, "cleo", 9, 1), row(0, "anna", 1, 4), row(3, "ben", 2, 6)]

    simulate(rows, Config(elevators=2), scheduler)

    assert scheduler.seen == [(0, "anna", 0), (3, "ben", 3), (7, "cleo", 7)]


def test_a_line_of_spaces_counts_as_a_blank_line():
    result = run([row(0, "anna", 1, 5), ["   "], row(0, "zed", 4, 4)])

    assert [(s.row, s.reason) for s in result.skipped] == [(3, "origin and destination are the same floor (4)")]


def test_a_full_elevator_leaves_the_latest_callers_behind_and_they_call_again():
    # Capacity 10, twelve people at floor 1 going to 5, all for the one elevator.
    # The first ten in the file board; p11 and p12 are left behind, call again at once,
    # and are collected when the elevator comes back.
    rows = [row(0, f"p{i}", 1, 5) for i in range(1, 13)]
    result = run(rows, capacity=10)

    assert [result.passengers[f"p{i}"].arrived for i in range(1, 13)] == [6] * 10 + [16, 16]
    p12 = result.passengers["p12"]
    assert (p12.boarded, p12.wait, p12.total, p12.times_left_behind) == (11, 11, 16, 1)
    assert [(e.time, e.kind, e.floor) for e in result.events if e.passenger == "p12"] == [
        (0, "assigned", 1),
        (1, "left_behind", 1),
        (1, "assigned", 1),
        (11, "boarded", 1),
        (16, "arrived", 5),
    ]
    assert result.summary.left_behind == 2


def test_a_full_elevator_with_nobody_getting_off_passes_the_floor_and_the_passenger_calls_again():
    # Capacity 1. Anna rides 1 -> 10. Ben waits at 5 to go to 8: the full elevator passes floor 5
    # without stopping, Ben is left behind and calls again in the same time step.
    result = run([row(0, "anna", 1, 10), row(0, "ben", 5, 8)], capacity=1)

    assert [f[0] for f in result.positions][4:8] == [4, 5, 6, 7]
    assert [(e.time, e.kind, e.floor) for e in result.events if e.passenger == "ben"] == [
        (0, "assigned", 5),
        (6, "left_behind", 5),
        (6, "assigned", 5),
        (17, "boarded", 5),
        (21, "arrived", 8),
    ]
    assert (result.passengers["ben"].wait, result.passengers["ben"].total) == (17, 21)


def test_people_getting_off_free_room_for_people_getting_on_in_the_same_stop():
    # Capacity 1: Anna gets off at 3 and Ben gets on there in the same stop.
    result = run([row(0, "anna", 1, 3), row(0, "ben", 3, 6)], capacity=1)

    ben = result.passengers["ben"]
    assert (ben.boarded, ben.arrived, ben.times_left_behind) == (4, 8, 0)


def test_a_passenger_left_behind_again_and_again_boards_once_they_have_waited_longest():
    # Capacity 1, one elevator, everyone at floor 1 going to 5. Anna boards first; Ben and Cleo are
    # left behind; next trip Ben boards and Cleo is left behind again. Eve calls at 12, later than
    # Cleo's first call, so on the third trip Cleo boards and Eve is the one left behind.
    rows = [row(0, "anna", 1, 5), row(0, "ben", 1, 5), row(0, "cleo", 1, 5), row(12, "eve", 1, 5)]
    result = run(rows, capacity=1)

    cleo, eve = result.passengers["cleo"], result.passengers["eve"]
    assert (cleo.times_left_behind, cleo.boarded, cleo.arrived) == (2, 21, 26)
    assert (eve.times_left_behind, eve.boarded, eve.arrived) == (1, 31, 36)


class RouteScheduler:
    """Sends each call to the elevator the test names for (passenger, the step the call is made); any other call to E2.

    It also remembers the order in which calls reached it.
    """

    def __init__(self, routes):
        self.routes = routes
        self.seen = []

    def assign(self, call, elevators, now):
        self.seen.append((now, call.passenger))
        return self.routes.get((call.passenger, now), 1)


def test_idle_elevator_heads_first_toward_whoever_has_waited_longest_even_if_farther():
    # Capacity 1. E2 takes Dan 1 -> 10 and is idle at 10 from time 11. E1 carries Anna 1 -> 20 and
    # passes Ben at floor 12 full, so Ben (first call at 0) calls again at 13 and gets E2. In the
    # same step Cleo calls from floor 9, nearer to E2, also for E2. Ben has waited longer: E2 goes up.
    rows = [row(0, "anna", 1, 20), row(0, "ben", 12, 15), row(0, "dan", 1, 10), row(13, "cleo", 9, 1)]
    scheduler = RouteScheduler({("anna", 0): 0, ("ben", 0): 0, ("dan", 0): 1, ("cleo", 13): 1})
    result = simulate(rows, Config(elevators=2, capacity=1), scheduler)

    ben, cleo = result.passengers["ben"], result.passengers["cleo"]
    assert (ben.times_left_behind, ben.elevator, ben.boarded, ben.arrived) == (1, "E2", 16, 20)
    assert (cleo.boarded, cleo.arrived) == (27, 36)


def test_calls_made_again_in_the_same_step_reach_the_scheduler_longest_waiting_first():
    # Capacity 1. E1 carries Anna and passes Dan (first call 5) at floor 10; E2 carries Ben and
    # passes Eve (first call 0) at floor 10, in the same step. Eve has waited longer, so her call
    # is assigned first, although E1 comes before E2.
    rows = [row(0, "anna", 1, 20), row(0, "ben", 1, 20), row(0, "eve", 10, 15), row(5, "dan", 10, 15)]
    routes = {("anna", 0): 0, ("ben", 0): 1, ("eve", 0): 1, ("dan", 5): 0}
    scheduler = RouteScheduler(routes)

    simulate(rows, Config(elevators=2, capacity=1), scheduler)

    assert [seen for seen in scheduler.seen if seen[0] == 11] == [(11, "eve"), (11, "dan")]


def test_someone_given_a_full_elevator_as_it_leaves_their_floor_is_left_behind_and_calls_again():
    # Capacity 1, Round Robin. Anna boards E1 at floor 1 (time 1). At time 1 Ben calls from floor 1
    # and is given E1, which leaves full: Ben is left behind, calls again and gets E2.
    rows = [row(0, "anna", 1, 20), row(0, "xav", 1, 2), row(1, "ben", 1, 10)]
    result = run(rows, elevators=2, capacity=1)

    ben = result.passengers["ben"]
    assert (ben.times_left_behind, ben.elevator, ben.boarded) == (1, "E2", 5)
    assert [(e.time, e.kind, e.elevator) for e in result.events if e.passenger == "ben"][:3] == [
        (1, "assigned", "E1"),
        (2, "left_behind", "E1"),
        (2, "assigned", "E2"),
    ]


def test_at_a_stop_the_passenger_who_called_first_boards_even_if_assigned_later():
    # Capacity 1. E1 carries Anna and passes Ben (first call 0) at floor 5; Ben calls again at 6 and
    # gets E2, which is already on its way to Cleo (first call 3) at the same floor. Only one fits:
    # Ben called first, so he boards and Cleo is left behind.
    rows = [row(0, "anna", 1, 20), row(0, "ben", 5, 8), row(3, "cleo", 5, 9)]
    scheduler = RouteScheduler({("anna", 0): 0, ("ben", 0): 0})
    result = simulate(rows, Config(elevators=2, capacity=1), scheduler)

    ben, cleo = result.passengers["ben"], result.passengers["cleo"]
    assert (ben.boarded, ben.arrived) == (8, 12)
    assert (cleo.times_left_behind, cleo.boarded, cleo.arrived) == (1, 16, 21)


def test_calls_made_again_are_assigned_before_first_calls_in_the_same_step():
    # Round Robin, capacity 1. At time 1 Ben (left behind by E1) calls again and Cleo calls for
    # the first time: Ben is assigned first, so he gets E2 and Cleo gets E1.
    rows = [row(0, "anna", 1, 5), row(0, "bob", 2, 9), row(0, "ben", 1, 5), row(1, "cleo", 1, 7)]
    result = run(rows, elevators=2, capacity=1)

    assert [(e.passenger, e.elevator) for e in result.events if e.kind == "assigned" and e.time == 1] == [
        ("ben", "E2"),
        ("cleo", "E1"),
    ]


def test_nearest_car_assigns_the_closer_of_two_idle_elevators():
    # Nearest Car: Anna (1 -> 5) gets E1. At time 3 Ben calls from floor 2 going up; E1 is at floor 3
    # heading away from him, so he gets idle E2. At time 20, E1 is idle at floor 5 and E2 idle at
    # floor 12. Cleo calls from floor 15: E1 is 10 floors away, E2 only 3, so she gets E2 (Round Robin
    # would have given E1).
    rows = [row(0, "anna", 1, 5), row(3, "ben", 2, 12), row(20, "cleo", 15, 1)]
    result = simulate(rows, Config(elevators=2), "nearest-car")

    assert {p: result.passengers[p].elevator for p in ("anna", "ben", "cleo")} == {
        "anna": "E1", "ben": "E2", "cleo": "E2",
    }


def test_nearest_car_passes_over_a_closer_elevator_heading_away():
    # Nearest Car: Anna (1 -> 20) gets E1. At time 2 Ben calls from floor 1 (1 -> 2); E1 has left
    # floor 1, so he gets E2, which is idle at floor 2 from time 5. At time 5 Cleo calls from floor 4
    # going down. E1 is closer (floor 5) but heading up, away from her direction; E2 (floor 2, idle)
    # gets her (Round Robin would have given E1).
    rows = [row(0, "anna", 1, 20), row(2, "ben", 1, 2), row(5, "cleo", 4, 1)]
    result = simulate(rows, Config(elevators=2), "nearest-car")

    assert result.positions[5] == (5, 2)
    assert result.passengers["cleo"].elevator == "E2"


def test_nearest_car_counts_an_elevator_just_given_a_call_as_heading_the_way_it_will_go():
    # Nearest Car. Carl (1 -> 20) leaves E1 idle at floor 20; E2 stays idle at floor 1. At time 30
    # Anna calls from floor 5 going up and gets E2 (4 floors away). In the same step Ben calls from
    # floor 3 going up: E2 is about to head up past floor 3, so it is suitable and closest (2 floors).
    rows = [row(0, "carl", 1, 20), row(30, "anna", 5, 10), row(30, "ben", 3, 10)]
    result = simulate(rows, Config(elevators=2), "nearest-car")

    assert result.passengers["anna"].elevator == "E2"
    assert result.passengers["ben"].elevator == "E2"


def test_nearest_car_falls_back_to_the_closest_elevator_when_none_is_suitable():
    # Nearest Car. Anna (1 -> 20) gets E1; Bob calls from floor 1 at time 2, after E1 has left, and
    # gets E2. At time 5 E1 is at floor 5 and E2 at floor 3, both heading up. Cleo calls from floor 2
    # going down: neither is suitable, so she gets the closest, E2 (1 floor away against 3).
    rows = [row(0, "anna", 1, 20), row(2, "bob", 1, 15), row(5, "cleo", 2, 1)]
    result = simulate(rows, Config(elevators=2), "nearest-car")

    assert result.positions[5] == (5, 3)
    assert result.passengers["cleo"].elevator == "E2"


def test_nearest_car_counts_an_elevator_at_the_passengers_floor_heading_their_way():
    # Nearest Car. E1 collects Anna at floor 5 and heads down; E2 takes Bob 1 -> 3 and is idle there.
    # At time 5 Cleo calls from floor 5 going down: E1 is right there heading her way, so she gets E1.
    rows = [row(0, "anna", 5, 1), row(1, "bob", 1, 3), row(5, "cleo", 5, 2)]
    result = simulate(rows, Config(elevators=2), "nearest-car")

    assert result.passengers["cleo"].elevator == "E1"


def test_nearest_car_does_not_count_an_empty_elevator_on_its_way_to_someone_as_idle():
    # Nearest Car. E1 is empty but heading up to collect Anna at floor 10. At time 2 it is at floor 3
    # when Cleo calls from there going down: E1 is not idle and not heading her way, so she gets E2.
    rows = [row(0, "anna", 10, 20), row(2, "cleo", 3, 1)]
    result = simulate(rows, Config(elevators=2), "nearest-car")

    assert result.passengers["cleo"].elevator == "E2"


def test_an_unknown_scheduler_name_is_refused_with_the_known_names():
    with pytest.raises(ValueError, match="unknown scheduler 'fastest'; choose one of: lowest-added-time, nearest-car, round-robin"):
        simulate([row(0, "anna", 1, 5)], Config(), "fastest")


def test_lowest_added_time_prefers_an_idle_elevator_over_a_closer_one_heading_away():
    # Lowest Added Time. Anna (1 -> 30) gets E1; Bob (1 -> 5) gets E2, because riding with Anna would
    # add a stop to her trip. At time 18 E1 is at floor 18 heading up to 30 with Anna on board, and
    # E2 is idle at floor 5. Cleo calls from floor 20 going down to 1: E1 would collect her only after
    # going to 30 and back (arrival 62); E2 comes up from 5 (arrival 54). She gets E2.
    rows = [row(0, "anna", 1, 30), row(0, "bob", 1, 5), row(18, "cleo", 20, 1)]
    result = simulate(rows, Config(elevators=2), "lowest-added-time")

    assert result.positions[18] == (18, 5)
    assert result.passengers["bob"].elevator == "E2"
    cleo = result.passengers["cleo"]
    assert (cleo.elevator, cleo.arrived) == ("E2", 54)


def test_lowest_added_time_spares_a_crowded_elevator_two_extra_stops():
    # Lowest Added Time. Eight people ride E1 from floor 1 to 30. At time 5 (E1 at floor 5 going up)
    # Dan calls from floor 7 to 9. E1 is closer and heading his way, but its two extra stops would
    # delay all eight by 2 (added 6 + 16 = 22); idle E2 from floor 1 takes him in 10. He gets E2.
    rows = [row(0, f"p{i}", 1, 30) for i in range(1, 9)] + [row(5, "dan", 7, 9)]
    result = simulate(rows, Config(elevators=2), "lowest-added-time")

    assert {result.passengers[f"p{i}"].elevator for i in range(1, 9)} == {"E1"}
    dan = result.passengers["dan"]
    assert (dan.elevator, dan.arrived) == ("E2", 15)
    assert simulate(rows, Config(elevators=2), "nearest-car").passengers["dan"].elevator == "E1"


def test_lowest_added_time_is_the_default_scheduler():
    rows = [row(0, f"p{i}", 1, 30) for i in range(1, 9)] + [row(5, "dan", 7, 9)]

    assert simulate(rows, Config(elevators=2)).passengers["dan"].elevator == "E2"


def test_a_passengers_id_never_changes_which_elevator_lowest_added_time_picks():
    # Found by a random search in review: the estimate gave people on board stand-in ids, and a
    # passenger whose id matched one of them was assigned differently. Ids must not matter.
    rows = [row(7, "x0", 7, 2), row(13, "x1", 2, 9), row(3, "x2", 1, 10), row(1, "x3", 4, 11), row(1, "x4", 10, 7)]
    renamed = [row(13, "on board 0", 2, 9) if r["id"] == "x1" else r for r in rows]

    def elevators(rows):
        result = simulate(rows, Config(elevators=2, floors=12), "lowest-added-time")
        return [result.passengers[r["id"]].elevator for r in rows]

    assert elevators(renamed) == elevators(rows)


class FixedScheduler:
    """Sends each named passenger to a given elevator, and every other call to `rest`."""

    def __init__(self, routes, rest):
        self.routes, self.rest = routes, rest

    def assign(self, call, elevators, now):
        return self.routes.get(call.passenger, self.rest)


def test_lowest_added_time_picks_the_elevator_that_really_adds_least_when_nothing_else_happens():
    # Found by a random search in review. The earlier calls go where Lowest Added Time sent them; the
    # last call (x2 at time 10) comes after everyone else, and there is room for all. Running the
    # building with x2 on each elevator in turn shows which one really gives the smallest sum of
    # arrival times; Lowest Added Time must pick that one.
    rows = [row(0, "x0", 4, 9), row(1, "x1", 10, 9), row(4, "x3", 16, 18), row(7, "x4", 16, 11), row(10, "x2", 15, 4)]
    config = Config(elevators=2, floors=20, capacity=100)
    routes = {"x0": 0, "x1": 1, "x3": 0, "x4": 0}

    def arrival_sum(last):
        result = simulate(rows, config, FixedScheduler(routes, last))
        return sum(p.arrived for p in result.passengers.values())

    assert [arrival_sum(0), arrival_sum(1)] == [114, 115]
    result = simulate(rows, config, "lowest-added-time")
    assert {p: result.passengers[p].elevator for p in routes} == {"x0": "E1", "x1": "E2", "x3": "E1", "x4": "E1"}
    assert result.passengers["x2"].elevator == "E1"


def test_lowest_added_time_counts_capacity_so_nobody_is_sent_to_an_elevator_that_must_leave_them():
    # Capacity 1. Anna gets E1 and Bob gets E2, both waiting at floor 1. Cleo calls from floor 1 too:
    # either elevator will leave her behind and come back for her. E1 goes to 10 and back (she would
    # arrive at 41), E2 only to 5 and back, so she gets E2 and arrives at 31.
    rows = [row(0, "anna", 1, 10), row(0, "bob", 1, 5), row(0, "cleo", 1, 20)]
    result = simulate(rows, Config(elevators=2, capacity=1), "lowest-added-time")

    cleo = result.passengers["cleo"]
    assert [(e.time, e.kind, e.elevator) for e in result.events if e.passenger == "cleo"][0] == (0, "assigned", "E2")
    assert (cleo.elevator, cleo.arrived) == ("E2", 31)


def test_an_overloaded_building_still_finishes_quickly_with_lowest_added_time():
    # 400 people in 200 time steps for 3 elevators: far more than they can carry, so queues grow long.
    # The run must still end well within the 10-second limit set in conftest.py: about 3 s on the
    # owner's Mac, leaving room for slower machines (the first version took about 6 s).
    import random

    rng = random.Random(6)
    rows = []
    for i in range(400):
        origin = rng.randint(1, 60)
        dest = rng.choice([f for f in range(1, 61) if f != origin])
        rows.append(row(rng.randint(0, 200), f"p{i}", origin, dest))

    result = simulate(rows, Config(), "lowest-added-time")

    assert result.summary.passengers == 400


def test_summary_has_median_and_95th_percentile_of_wait_and_total_time():
    # Capacity 1, everyone at floor 1 going to 5 (the "left behind again and again" case):
    # waits Anna 1, Ben 11, Cleo 21, Eve 19 -> sorted 1, 11, 19, 21: median (11 + 19) / 2 = 15,
    # 95th percentile = the 4th of 4 values (nearest rank) = 21.
    # totals Anna 6, Ben 16, Cleo 26, Eve 24 -> sorted 6, 16, 24, 26: median 20, 95th percentile 26.
    rows = [row(0, "anna", 1, 5), row(0, "ben", 1, 5), row(0, "cleo", 1, 5), row(12, "eve", 1, 5)]
    result = run(rows, capacity=1)

    s = result.summary
    assert (s.wait_median, s.wait_p95, s.total_median, s.total_p95) == (15, 21, 20, 26)
    assert s.left_behind == 4 == sum(1 for e in result.events if e.kind == "left_behind")


def test_summary_has_passengers_carried_and_idle_share_for_each_elevator():
    # Round Robin: Anna (1 -> 5) on E1, busy for all 6 time steps. Ben calls at 3 (1 -> 2) and gets
    # E2, which was idle for steps 0, 1 and 2: 3 of the run's 6 steps.
    result = run([row(0, "anna", 1, 5), row(3, "ben", 1, 2)], elevators=2)

    assert [(e.name, e.carried, e.idle_share) for e in result.summary.elevators] == [
        ("E1", 1, 0.0),
        ("E2", 1, 0.5),
    ]


def test_summary_lists_the_slowest_passengers_with_their_total_times():
    # The brief's sample: totals 52, 38, 40.
    rows = [row(0, "passenger1", 1, 51), row(0, "passenger2", 1, 37), row(10, "passenger3", 20, 1)]
    result = run(rows, elevators=3)

    assert result.summary.slowest == (("passenger1", 52), ("passenger3", 40), ("passenger2", 38))


def test_equally_slow_passengers_are_listed_by_first_call():
    # Round Robin, 2 elevators. Zed (time 5) comes before Amy (time 0) in the file; both ride 1 -> 3
    # in an elevator of their own, so both have total time 4. Amy called first, so she is listed first.
    result = run([row(5, "zed", 1, 3), row(0, "amy", 1, 3)], elevators=2)

    assert result.summary.slowest == (("amy", 4), ("zed", 4))


def test_the_summary_lists_only_the_five_slowest_passengers():
    # One elevator, seven people at floor 1 going to floors 2-8: they all board at time 1 and arrive
    # at time 3, 5, 7, ... 15 (one floor and one stop each), so their totals are 3, 5, ..., 15.
    rows = [row(0, f"p{floor}", 1, floor) for floor in range(2, 9)]
    result = run(rows)

    assert result.summary.slowest == (("p8", 15), ("p7", 13), ("p6", 11), ("p5", 9), ("p4", 7))


def test_summary_has_the_best_possible_average_total_time():
    # Best possible: each passenger with their own elevator waiting at their floor: 1 step to board,
    # the floors travelled, 1 step to get off. The brief's sample: 50 + 2, 36 + 2, 19 + 2 -> 52, 38, 21.
    rows = [row(0, "passenger1", 1, 51), row(0, "passenger2", 1, 37), row(10, "passenger3", 20, 1)]
    summary = run(rows, elevators=3).summary

    assert summary.best_possible_average == pytest.approx(37.0)
    assert summary.total_average / summary.best_possible_average == pytest.approx(130 / 111)


def test_the_weight_decides_whether_the_delay_to_others_counts():
    # The crowded-elevator case above. Dan (7 -> 9, calling at time 5) on E1, at floor 5 heading up
    # with eight people for floor 30: he boards at 8 and arrives at 11 (own time 6), and his two stops
    # delay the eight by 2 each (16). On idle E2 from floor 1 he arrives at 15 (own time 10), delaying nobody.
    # Weight 0: 6 against 10, he gets E1 and the eight arrive at 33 instead of 31.
    # Weight 1: 6 + 16 = 22 against 10, he gets E2 (today's rule, C5).
    # Weight 0.25: 6 + 4 = 10 against 10, a tie, so the lower number: E1.
    rows = [row(0, f"p{i}", 1, 30) for i in range(1, 9)] + [row(5, "dan", 7, 9)]

    def run_with(weight):
        return simulate(rows, Config(elevators=2), LowestAddedTime(weight=weight))

    selfish = run_with(0)
    assert (selfish.passengers["dan"].elevator, selfish.passengers["dan"].arrived) == ("E1", 11)
    assert {selfish.passengers[f"p{i}"].arrived for i in range(1, 9)} == {33}
    fair = run_with(1)
    assert (fair.passengers["dan"].elevator, fair.passengers["dan"].arrived) == ("E2", 15)
    assert {fair.passengers[f"p{i}"].arrived for i in range(1, 9)} == {31}
    assert run_with(0.25).passengers["dan"].elevator == "E1"
    assert run_with(0.5).passengers["dan"].elevator == "E2"  # 6 + 8 = 14 against 10


@pytest.mark.parametrize(
    "pattern, totals, waits",
    [("morning", 17592, 7845), ("evening", 17356, 8266), ("lunchtime", 17119, 7899)],
)
def test_weight_1_without_the_next_callers_delay_gives_exactly_the_results_from_before_either_existed(
    pattern, totals, waits
):
    # The sums of every passenger's total and wait time on the README's traffic (300 passengers over
    # 1,800 steps, seed 1), recorded from Lowest Added Time before the weight was added (main at 5b677f7).
    # Lunchtime: recorded by running that same code on the out-and-back lunchtime traffic of #40.
    # next_callers_share=0 leaves out the next callers' delay (C10), which came later.
    result = simulate(
        generate(pattern, 300, 60, 1800, seed=1), Config(), LowestAddedTime(weight=1, next_callers_share=0)
    )

    records = result.passengers.values()
    assert (sum(r.total for r in records), sum(r.wait for r in records)) == (totals, waits)


@pytest.mark.parametrize("weight", [-0.5, float("nan"), float("inf")])
def test_the_weight_must_be_a_number_0_or_more(weight):
    with pytest.raises(ValueError, match="the weight must be a number 0 or more"):
        LowestAddedTime(weight=weight)


@pytest.mark.parametrize("weight, e2_floor", [(0, 5), (1, 20)])
def test_a_call_is_not_given_an_elevator_where_it_would_leave_behind_someone_assigned_earlier(weight, e2_floor):
    # Rule C12 (no overbooking). Both elevators hold 1. At step 0 Neo calls at floor 2 for floor 10.
    # E1 is at floor 1 with Pia assigned from floor 3 to floor 10; E2 is idle.
    # Neo on E1: 1 up, a stop, 8 up, a stop: he arrives at 11. E1 is full at floor 3 and passes Pia:
    #   she waits for its next visit (7 down to floor 3, a stop, 7 up, a stop) and arrives at 27, not 11.
    # Neo on E2 at floor 5: 3 down, a stop, 8 up, a stop: 13. At floor 20: 18 down, a stop, 8 up, a stop: 28.
    # Without the rule: weight 0 gives E1 11 against E2 13; weight 1 gives E1 11 + 16 = 27 against E2 28.
    # With it, E1 would leave Pia behind, so Neo gets E2 at either weight.
    pia = Call("pia", 0, 3, 10)
    views = [ElevatorView("E1", 1, None, None, 1, (), (pia,)), ElevatorView("E2", e2_floor, None, None, 1, (), ())]
    assert ["E1", "E2"][LowestAddedTime(weight=weight).assign(Call("neo", 0, 2, 10), views, 0)] == "E2"


def test_when_every_elevator_would_leave_someone_behind_the_lowest_added_time_wins():
    # Rule C12's fallback. Both elevators hold 1 and are at floor 1; Neo calls at floor 2 for floor 10 at step 0.
    # E1 has Pia assigned from floor 3, E2 has Ola assigned from floor 4, both to floor 10. Neo arrives at 11 on either,
    # and either elevator then passes its assigned passenger full.
    # Pia without Neo: 2 up, a stop, 7 up, a stop: 11. With him: E1 is at 10 at step 11, 7 down, a stop, 7 up, a stop: 27.
    # Ola without Neo: 3 up, a stop, 6 up, a stop: 11. With him: E2 is at 10 at step 11, 6 down, a stop, 6 up, a stop: 25.
    # Added time: E1 11 + 16 = 27, E2 11 + 14 = 25: E2.
    pia, ola = Call("pia", 0, 3, 10), Call("ola", 0, 4, 10)
    views = [ElevatorView("E1", 1, None, None, 1, (), (pia,)), ElevatorView("E2", 1, None, None, 1, (), (ola,))]
    assert ["E1", "E2"][LowestAddedTime().assign(Call("neo", 0, 2, 10), views, 0)] == "E2"


def test_an_elevator_that_leaves_someone_behind_anyway_is_not_ruled_out_by_the_call():
    # Rule C12 counts who would be left behind more times with the call than without. Both elevators hold 1; weight 0.
    # E1 is at floor 1 with one on board for floor 10 and Pia assigned from floor 3: it passes her full whatever happens.
    # Neo calls at floor 12 for floor 15. On E1: 9 up, a stop at 10, 2 up, a stop, 3 up, a stop: he arrives at 17;
    #   Pia is still left behind once, just served later. On E2, idle at floor 30: 18 down, a stop, 3 up, a stop: 23.
    # Weight 0 counts Neo's own time only: E1 (17 against 23).
    pia = Call("pia", 0, 3, 10)
    views = [ElevatorView("E1", 1, None, None, 1, (10,), (pia,)), ElevatorView("E2", 30, None, None, 1, (), ())]
    assert ["E1", "E2"][LowestAddedTime(weight=0).assign(Call("neo", 0, 12, 15), views, 0)] == "E1"


def test_a_call_made_again_reaches_the_scheduler_with_the_time_of_the_first_call():
    # Rules B9 and C9: those who first called earliest board first, so the scheduler's replay must see that time too, or
    # it would think someone left behind and calling again boards after people they will in fact board before (C12).
    # One elevator holds 1; Ann and Ben call at floor 1 for floor 2 at step 0. Ann boards, Ben is left behind and calls
    # again at step 1: his call reaches the scheduler with time 0.
    seen = []

    class Watching(RoundRobin):
        def assign(self, call, elevators, now):
            seen.append((call.passenger, call.time, now))
            return super().assign(call, elevators, now)

    simulate([row(0, "ann", 1, 2), row(0, "ben", 1, 2)], Config(elevators=1, floors=2, capacity=1), Watching())
    assert seen == [("ann", 0, 0), ("ben", 0, 0), ("ben", 0, 1)]


def test_summary_has_the_99th_percentile_of_wait_and_total_time():
    # One elevator of capacity 1; 101 people at floor 1 going to floor 2 at time 0. It takes one at a
    # time: board (1 step), up (1), off (1), down (1), so the k-th to board (k = 0..100) boards at
    # 1 + 4k and arrives at 3 + 4k. Waits 1, 5, ..., 401; totals 3, 7, ..., 403.
    # 99th percentile, nearest rank: the ceil(0.99 x 101) = 100th value: k = 99, wait 397, total 399.
    # 95th: the ceil(0.95 x 101) = 96th value: k = 95, wait 381, total 383.
    result = run([row(0, f"p{i}", 1, 2) for i in range(101)], capacity=1)

    s = result.summary
    assert (s.wait_p99, s.total_p99) == (397, 399)
    assert (s.wait_p95, s.total_p95, s.wait_max) == (381, 383, 401)



def _pia_choice(lobby_calls, scheduler=None, now=300):
    """Which elevator Lowest Added Time (call history on, unless another scheduler is given) gives Pia (floor 12 -> 2,
    calling at step `now`) after the given lobby calls.

    E1 is idle at floor 1. E2 is at floor 20 going up, letting someone off at 22 (free again 3 steps later there).
    On her own Pia takes 23 steps with E1 (11 up, a stop, 10 down, a stop) and 25 with E2 (2 up, a stop, 10 down,
    a stop, 10 down, a stop); she delays nobody either way.
    """
    scheduler = scheduler or scheduler_named("lowest-added-time", call_history=True)
    idle = ElevatorView("E1", 1, None, None, 10, (), ())
    for i, time in enumerate(lobby_calls):  # earlier calls only teach where people call; their choice is not looked at
        scheduler.assign(Call(f"lobby{i}", time, 1, 5), [idle, idle], time)
    views = [idle, ElevatorView("E2", 20, Direction.UP, Direction.UP, 10, (22,), ())]
    return ["E1", "E2"][scheduler.assign(Call("pia", now, 12, 2), views, now)]


def test_lowest_added_time_keeps_the_lobby_elevator_free_when_the_lobby_is_busy():
    # Rule C10. 30 lobby calls in the last 300 steps: one every 10. Sending E1 to Pia keeps it busy 23 steps,
    # and the first elevator able to reach the lobby gets there at step 324 instead of 300: 24 steps later.
    # Next callers' delay for E1: 30/300 x 23 x 24/2 = 27.6, plus Pia's own floor 12 (1/300 x 23 x 2/2 = 0.08,
    # E2 now reaching it first, 2 steps later). E1: 23 + 0.1 x 27.68 = 25.77. E2 leaves the lobby to E1
    # and floor 12 to E1 too: 25 + 0. She gets E2.
    assert _pia_choice(lobby_calls=range(100, 130)) == "E2"


def test_the_next_callers_delay_counts_calls_per_300_steps_even_before_step_300():
    # Rule C10. At step 50, 20 lobby calls (steps 10 to 29) count as 20 per 300 steps, not 20 in the 51 steps so
    # far. E1: 23 + 0.1 x (20/300 x 23 x 24/2 + 1/300 x 23 x 2/2) = 23 + 1.85 = 24.85, against E2's 25: E1.
    assert _pia_choice(lobby_calls=range(10, 30), now=50) == "E1"


def test_calls_300_or_more_steps_ago_no_longer_count():
    # Rule C10. The 30 lobby calls that sent Pia to E2 above, made at step 0 instead: 300 steps before her call,
    # so they no longer count. Only her own call is left (1/300 x 23 x 2/2 x 0.1 = 0.008): E1, 23.01 against 25.
    assert _pia_choice(lobby_calls=[0] * 30) == "E1"


def test_by_default_call_history_is_off_and_pia_gets_the_elevator_best_for_her_alone():
    # Rule C10: call history is off by default, so the busy lobby does not count, and Pia gets E1 (23 against 25).
    assert _pia_choice(lobby_calls=range(100, 130), scheduler=LowestAddedTime()) == "E1"


def test_the_next_callers_delay_counts_only_the_extra_steps_a_busy_elevator_is_kept_busy():
    # Rule C10. E1 is idle at floor 30; E2 is at floor 3 going down to let someone off at floor 1 (free there at
    # step 303). Pia calls at step 300 from floor 12 to 2. On her own: E1 takes 30 steps (18 down, a stop, 10 down,
    # a stop); E2 takes 26 (2 down, a stop at 1, 11 up, a stop, 10 down, a stop) and is then free at step 326,
    # 23 steps later than without her, not 26. With E2 the lobby is first reached at step 327 (E2 from floor 2)
    # instead of 303: 24 steps later; floor 12 at step 318 (E1) instead of 314: 4 later. 42 lobby calls:
    # E2: 26 + 0.1 x (42/300 x 23 x 24/2 + 1/300 x 23 x 4/2) = 26 + 3.88 = 29.88 against E1's 30 + 0: E2.
    # Counting 24 extra steps would give 26 + 4.05 = 30.05, and E2's whole 26 steps 26 + 4.39 = 30.39: E1 both times.
    scheduler = scheduler_named("lowest-added-time", call_history=True)
    idle_at_30 = ElevatorView("E1", 30, None, None, 10, (), ())
    for i, time in enumerate(range(100, 142)):
        scheduler.assign(Call(f"lobby{i}", time, 1, 5), [idle_at_30, idle_at_30], time)
    views = [idle_at_30, ElevatorView("E2", 3, Direction.DOWN, Direction.DOWN, 10, (1,), ())]
    assert scheduler.assign(Call("pia", 300, 12, 2), views, 300) == 1


def test_a_tenth_of_the_next_callers_delay_decides_a_close_choice():
    # Rule C10, its share. 24 lobby calls: E1 for Pia counts 23 + 0.1 x (24/300 x 23 x 24/2 + 1/300 x 23 x 2/2)
    # = 23 + 2.22 = 25.22 against E2's 25: E2. At 0.08 it would be 23 + 1.77 = 24.77: E1.
    assert _pia_choice(lobby_calls=range(100, 124)) == "E2"


def _nearest_car_choice(busy_floor_calls, call_history):
    """Which elevator Nearest Car gives Pia (floor 12 -> 2, calling at step 300) after people called from floor 20.

    E1 is idle at floor 1, E2 idle at floor 20: both suitable (C8), E2 closer (8 floors against 11).
    """
    scheduler = scheduler_named("nearest-car", call_history=call_history)
    views = [ElevatorView("E1", 1, None, None, 10, (), ()), ElevatorView("E2", 20, None, None, 10, (), ())]
    for i, time in enumerate(busy_floor_calls):  # earlier calls only teach where people call
        scheduler.assign(Call(f"top{i}", time, 20, 25), views, time)
    return ["E1", "E2"][scheduler.assign(Call("pia", 300, 12, 2), views, 300)]


def test_nearest_car_with_call_history_keeps_the_elevator_at_a_busy_floor_free():
    # Rule C10. 60 calls from floor 20 in the last 300 steps. Sending E2 to Pia keeps it busy 20 steps (8 down, a
    # stop, 10 down, a stop), and floor 20 is then first reached by E1 from floor 1, 19 steps later; floor 12 by
    # E1 at step 311 instead of E2 at 308, 3 later. E2: 8 + 0.1 x (60/300 x 20 x 19/2 + 1/300 x 20 x 3/2) = 11.81.
    # E1 leaves both to E2: 11 + 0. She gets E1.
    assert _nearest_car_choice(range(100, 160), call_history=True) == "E1"


def test_nearest_car_without_call_history_takes_the_closest_elevator():
    # Rule C8: call history off, so the busy floor does not count, and Pia gets E2 (8 floors against 11).
    assert _nearest_car_choice(range(100, 160), call_history=False) == "E2"


def test_nearest_car_with_call_history_still_takes_the_closest_when_the_other_floor_is_quiet():
    # Rule C10. 47 calls from floor 20: E2 is 8 + 0.1 x (47/300 x 20 x 19/2 + 1/300 x 20 x 3/2) = 10.99, under E1's 11.
    assert _nearest_car_choice(range(100, 147), call_history=True) == "E2"


def _anna_then_ben(call_history, name="lowest-added-time"):
    # One elevator, 20 floors. Anna calls at step 0 from floor 1 to 10: she boards at 1 and arrives at step 11,
    # leaving the elevator idle at floor 10. Ben calls at step 30 from floor 1 to 5.
    rows = [row(0, "anna", 1, 10), row(30, "ben", 1, 5)]
    return simulate(rows, Config(elevators=1, floors=20), scheduler_named(name, call_history=call_history))


def test_with_call_history_an_idle_elevator_moves_toward_the_floors_people_called_from():
    # Rule C11. The only call in the last 300 steps came from floor 1, so the idle elevator goes back down one floor
    # per step, from 10 at step 11 to 1 at step 20, and waits there. Ben boards at once (30 -> 31), rides 4 floors
    # and gets off at 5: arrives at step 36.
    result = _anna_then_ben(call_history=True)
    assert [floor for (floor,) in result.positions[11:22]] == [10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 1]
    assert result.passengers["ben"].arrived == 36


def test_without_call_history_an_idle_elevator_stays_where_it_is():
    # Rule C4. The elevator waits at floor 10; for Ben it comes down 9 floors (30 -> 39), stops to board him (40),
    # rides 4 floors (44) and stops (45).
    result = _anna_then_ben(call_history=False)
    assert {floor for (floor,) in result.positions[11:31]} == {10}
    assert result.passengers["ben"].arrived == 45


def _targets_after(calls, idle, call_history=True, now=None):
    """Where Lowest Added Time sends `idle` idle elevators after calls from these floors (rule C11)."""
    scheduler = scheduler_named("lowest-added-time", call_history=call_history)
    view = ElevatorView("E1", 1, None, None, 10, (), ())
    for i, floor in enumerate(calls):
        scheduler.assign(Call(f"p{i}", i, floor, floor % 20 + 1), [view, view], i)
    return scheduler.idle_targets(idle, len(calls) if now is None else now)


def test_idle_elevators_spread_over_the_floors_people_called_from():
    # Rule C11. Calls: floor 1 x10, floor 20 x2, floor 30 x1. One target: floor 1 (2 x 19 + 29 = 67 floors to it in all,
    # against 200 for floor 20). A second: floor 20 (leaves 10, against 20 for floor 30). A third: floor 30 (leaves 0).
    calls = [1] * 10 + [20, 20, 30]
    assert _targets_after(calls, 1) == [1]
    assert _targets_after(calls, 2) == [1, 20]
    assert _targets_after(calls, 3) == [1, 20, 30]


def test_equally_good_targets_go_to_the_lowest_floor():
    # Rule C11. One call each from floors 5 and 15: either floor leaves 10 floors in all, so the lower one.
    assert _targets_after([5, 15], 1) == [5]


def test_idle_elevators_have_no_target_without_call_history_or_without_calls():
    assert _targets_after([1] * 10, 1, call_history=False) == []
    assert _targets_after([], 2) == []


def test_idle_targets_are_worked_out_again_every_10_steps():
    # Rule C11. 40 floors, 2 elevators. Anna (1 -> 40) takes E1 at step 0 and keeps it busy past step 40; E2 stays idle
    # at floor 1, the only floor called from. At steps 21-23 calls from floors 26, 27 and 28 go to E1, which passes
    # them on its way up; nobody becomes idle or busy, so E2's target is worked out again only at step 30: then the
    # four calls put it at floor 26 (25 + 0 + 1 + 2 = 28 floors, tied with 27, so the lower), and E2 starts up.
    rows = [row(0, "anna", 1, 40), row(21, "b", 26, 39), row(22, "c", 27, 39), row(23, "d", 28, 39)]
    result = simulate(rows, Config(elevators=2, floors=40), scheduler_named("lowest-added-time", call_history=True))
    assert {result.passengers[p].elevator for p in "anna b c d".split()} == {"E1"}
    assert [e2 for _, e2 in result.positions[20:33]] == [1] * 11 + [2, 3]


def test_targets_come_lowest_first_whatever_order_they_were_placed_in():
    # Rule C11. Floor 20 x10 and floor 1 x2: floor 20 is placed first, then floor 1; they are listed lowest first.
    assert _targets_after([20] * 10 + [1, 1], 2) == [1, 20]


def test_the_lowest_idle_elevator_takes_the_lowest_target():
    # Rule C11. 20 floors, 2 elevators. Anna (1 -> 15) rides E1; Ben (1 -> 5) and then Dan (12 -> 13) ride E2. At step 16
    # both are idle, E1 at 15 and E2 at 13. Calls so far: floor 1 twice, floor 12 once, so the targets are 1 and 12:
    # E2, the lower, heads down to 1 (reached at step 28) and E1 to 12 (reached at step 19).
    rows = [row(0, "anna", 1, 15), row(0, "ben", 1, 5), row(0, "dan", 12, 13), row(60, "eve", 8, 9)]
    result = simulate(rows, Config(elevators=2, floors=20), scheduler_named("lowest-added-time", call_history=True))
    assert [result.passengers[p].elevator for p in ("anna", "ben", "dan")] == ["E1", "E2", "E2"]
    assert result.positions[16] == (15, 13)
    assert result.positions[19][0] == 12 and result.positions[28] == (12, 1)


def test_with_call_history_nearest_cars_idle_elevator_moves_too():
    # Rule C11 applies to both schedulers that use call history: the same climb down to floor 1 as above.
    result = _anna_then_ben(call_history=True, name="nearest-car")
    assert [floor for (floor,) in result.positions[11:21]] == [10, 9, 8, 7, 6, 5, 4, 3, 2, 1]


def test_idle_elevators_ignore_calls_more_than_300_steps_old_even_with_no_newer_call():
    # Rule C11, "in the last 300 time steps". One elevator, 20 floors. Anna (1 -> 10, step 0) leaves it idle at 10;
    # it heads for floor 1, her floor, and waits there. Ben (10 -> 9, step 290) takes it up again: it boards him at
    # step 300 and lets him off at 9 at step 302, idle. Anna's call is now over 300 steps old, so only Ben's floor 10
    # counts: the elevator goes up to 10 (it would head down to 1 if Anna's call still counted: a tie, so the lower).
    rows = [row(0, "anna", 1, 10), row(290, "ben", 10, 9), row(500, "carl", 10, 11)]
    result = simulate(rows, Config(elevators=1, floors=20), scheduler_named("lowest-added-time", call_history=True))
    assert result.positions[20] == (1,) and result.passengers["ben"].arrived == 302
    assert [floor for (floor,) in result.positions[302:305]] == [9, 10, 10]


def test_a_call_exactly_300_steps_old_no_longer_counts_for_idle_targets():
    # Rule C11. A call from floor 5 at step 0 and one from floor 15 at step 1. At step 300 the first is 300 steps old
    # and drops out, so the target is 15; at step 299 both count (a tie), so the lower, 5.
    assert _targets_after([5, 15], 1, now=300) == [15]
    assert _targets_after([5, 15], 1, now=299) == [5]


def test_extra_idle_elevators_head_for_the_lowest_floor_called_from():
    # Rule C11. Calls from floors 1 and 20 only, three idle elevators: the third adds nothing anywhere, so the lowest.
    assert _targets_after([1, 20], 3) == [1, 1, 20]


def test_idle_elevators_on_the_same_floor_take_targets_in_elevator_order():
    # Rule C11. 4 elevators, all at floor 1. Anna (1 -> 2) takes E1 and Ben (20 -> 19) takes E2, so E3 and E4 are idle
    # at floor 1 with calls from floors 1 and 20: E3, first in order, takes floor 1 and stays; E4 heads up to 20.
    rows = [row(0, "anna", 1, 2), row(0, "ben", 20, 19)]
    result = simulate(rows, Config(elevators=4, floors=20), scheduler_named("lowest-added-time", call_history=True))
    assert [result.passengers[p].elevator for p in ("anna", "ben")] == ["E1", "E2"]
    assert [floors[2:] for floors in result.positions[:4]] == [(1, 1), (1, 2), (1, 3), (1, 4)]
