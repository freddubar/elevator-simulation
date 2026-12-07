"""Tests through the simulation function: rows and settings in, positions, events and times out."""

from elevator.schedulers import RoundRobin
from elevator.simulation import Config, simulate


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


def test_elevator_heading_up_passes_a_passenger_going_down_and_collects_them_on_the_way_back():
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


def test_idle_elevator_heads_first_toward_the_passenger_who_called_first():
    # After Anna's trip the elevator is idle at floor 10. At time 12 Ben (floor 5, going down)
    # calls, then Cleo (floor 12, going up) in the same step. Cleo is nearer, but Ben called first.
    result = run([row(0, "anna", 1, 10), row(12, "ben", 5, 1), row(12, "cleo", 12, 20)])

    floors = [f[0] for f in result.positions]
    assert floors[11:14] == [10, 10, 9]
    ben, cleo = result.passengers["ben"], result.passengers["cleo"]
    assert (ben.boarded, ben.arrived) == (18, 23)
    assert (cleo.boarded, cleo.arrived) == (35, 44)
    assert (cleo.wait, cleo.total) == (23, 32)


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


def test_positions_have_every_elevator_at_every_step_and_events_record_each_journey():
    # Round robin: Anna -> E1, Ben -> E2.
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
    # The brief's sample as a Python list, with 3 elevators, 60 floors and round robin by default.
    result = simulate([(0, "passenger1", 1, 51), (0, "passenger2", 1, 37), (10, "passenger3", 20, 1)])

    assert result.positions[0] == (1, 1, 1)
    assert [result.passengers[p].total for p in ("passenger1", "passenger2", "passenger3")] == [52, 38, 40]
