"""Schedulers: each assigns a call to one elevator. Interface: assign(call, elevators, now) -> index."""

from collections.abc import Callable, Sequence
from typing import Protocol

from elevator.model import Call, ElevatorView, PassengerRecord, Request
from elevator.sweep import ElevatorState, step


class Scheduler(Protocol):
    def assign(self, call: Call, elevators: Sequence[ElevatorView], now: int) -> int: ...


class RoundRobin:
    """Assigns calls to elevators in turn: E1, E2, ..., then back to E1."""

    def __init__(self) -> None:
        self._next = 0

    def assign(self, call: Call, elevators: Sequence[ElevatorView], now: int) -> int:
        chosen = self._next % len(elevators)
        self._next += 1
        return chosen


class NearestCar:
    """Assigns each call to the closest elevator that is idle or heading toward the passenger's origin
    in their direction; if there is none, to the closest elevator. Ties go to the lower number (E1 first).
    """

    def assign(self, call: Call, elevators: Sequence[ElevatorView], now: int) -> int:
        def distance(index: int) -> int:
            return abs(elevators[index].floor - call.origin)

        suitable = [i for i, view in enumerate(elevators) if view.idle or _approaching(view, call)]
        return min(suitable or range(len(elevators)), key=distance)


def _approaching(view: ElevatorView, call: Call) -> bool:
    """Heading the passenger's way, with their origin still ahead (or at its floor)."""
    return view.direction == call.direction and (call.origin - view.floor) * call.direction.value >= 0


class LowestAddedTime:
    """Assigns each call to the elevator with the smallest added time (C1, C5, decision 0003).

    Added time = the new passenger's estimated total time plus the delay their stops add for everyone
    already assigned to that elevator, weighted 1:1. Both come out of one sum: replay the elevator's
    sweep with and without the new call, and compare the sum of everyone's arrival times. Ties go to
    the lower number (E1 first).
    """

    def assign(self, call: Call, elevators: Sequence[ElevatorView], now: int) -> int:
        added = [_arrival_sum(view, now, call) - _arrival_sum(view, now) for view in elevators]
        return min(range(len(elevators)), key=added.__getitem__)


# The replay ignores capacity: it can't foresee who will be left behind (C7, C9).
_NO_LIMIT = 1_000_000


def _arrival_sum(view: ElevatorView, now: int, extra: Call | None = None) -> int:
    """Sum of the arrival times of everyone on board or assigned (plus `extra`), replaying the sweep."""
    state = ElevatorState(view.name, floor=view.floor, direction=view.direction)
    state.onboard = [Request(now, f"on board {i}", view.floor, d) for i, d in enumerate(view.onboard_destinations)]
    calls = [*view.waiting_calls, *([extra] if extra else [])]
    state.waiting = [Request(c.time, c.passenger, c.origin, c.destination) for c in calls]
    records = {
        r.passenger: PassengerRecord(r.passenger, r.origin, r.destination, r.time)
        for r in (*state.onboard, *state.waiting)
    }
    t = now
    while not state.idle:
        step(state, t, _NO_LIMIT, records, [])
        t += 1
    return sum(record.arrived for record in records.values())


SCHEDULERS: dict[str, Callable[[], Scheduler]] = {
    "lowest-added-time": LowestAddedTime,
    "nearest-car": NearestCar,
    "round-robin": RoundRobin,
}


def scheduler_named(name: str) -> Scheduler:
    """A new scheduler of the named kind; ValueError lists the known names."""
    try:
        return SCHEDULERS[name]()
    except KeyError:
        raise ValueError(f"unknown scheduler {name!r}; choose one of: {', '.join(SCHEDULERS)}") from None
