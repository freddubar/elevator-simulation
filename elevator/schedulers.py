"""Schedulers: each assigns a call to one elevator. Interface: assign(call, elevators, now) -> index."""

import math
from collections.abc import Callable, Sequence
from itertools import count
from typing import Protocol

from elevator.model import Call, ElevatorView, PassengerRecord, Request
from elevator.sweep import ElevatorState, Waiting, skip_to_next_target, step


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
    """Assigns each call to the elevator with the smallest added time (C1, C5, C9, decision 0003).

    Added time = the new passenger's estimated arrival + weight x the delay their stops add for
    everyone already assigned to that elevator. Both come out of replaying the elevator's route with
    and without the new call. Weight 1 (the default) weighs both equally; 0 counts only the new
    passenger. Ties go to the lower number (E1 first).
    """

    def __init__(self, weight: float = 1) -> None:
        if not (math.isfinite(weight) and weight >= 0):
            raise ValueError(f"the weight must be a number 0 or more, not {weight}")
        self.weight = weight
        self._without: dict[ElevatorView, int] = {}  # each elevator's sum without a new call, this step
        self._now: int | None = None

    def assign(self, call: Call, elevators: Sequence[ElevatorView], now: int) -> int:
        if len(elevators) == 1:
            return 0  # the only choice: no estimate needed (an overloaded single elevator made it slow)
        if now != self._now:
            self._without, self._now = {}, now
        added = []
        for view in elevators:
            if view not in self._without:
                self._without[view] = sum(_arrivals(view, now).values())
            arrivals = _arrivals(view, now, call)
            own = arrivals[call.passenger]
            delay_to_others = sum(arrivals.values()) - own - self._without[view]
            added.append(own + self.weight * delay_to_others)
        return min(range(len(elevators)), key=added.__getitem__)


def _arrivals(view: ElevatorView, now: int, extra: Call | None = None) -> dict[str, int]:
    """The arrival time of everyone on board or assigned (plus `extra`), replaying the route.

    The replay uses the simulation's own movement rules (sweep.py) and the elevator's capacity. It
    can't know whether someone left behind would be given another elevator, so it assumes they wait
    for this one's next visit (C9).
    """
    calls = [*view.waiting_calls, *([extra] if extra else [])]
    waiting = [Request(c.time, c.passenger, c.origin, c.destination) for c in calls]
    taken = {request.passenger for request in waiting}
    stand_ins = (f"on board {i}" for i in count())
    onboard = [
        Request(now, next(name for name in stand_ins if name not in taken), view.floor, destination)
        for destination in view.onboard_destinations
    ]
    state = ElevatorState(view.name, view.floor, view.last_direction, onboard, Waiting(waiting))
    records = {r.passenger: PassengerRecord(r.passenger, r.origin, r.destination, r.time) for r in (*onboard, *waiting)}
    t = now
    while not state.idle:
        skipped = skip_to_next_target(state)
        if skipped:
            t += skipped
            continue
        for request in step(state, t, view.capacity, records, []):
            state.waiting.append(request)
        t += 1
    return {passenger: record.arrived for passenger, record in records.items()}


SCHEDULERS: dict[str, Callable[[], Scheduler]] = {
    "lowest-added-time": LowestAddedTime,
    "nearest-car": NearestCar,
    "round-robin": RoundRobin,
}


def scheduler_named(name: str, weight: float | None = None) -> Scheduler:
    """A new scheduler of the named kind; ValueError lists the known names.

    `weight` is lowest added time's fairness weight (C5); None keeps its default of 1. The other
    schedulers have no weight and ignore it, so `compare --weight` runs them as usual.
    """
    if name not in SCHEDULERS:
        raise ValueError(f"unknown scheduler {name!r}; choose one of: {', '.join(SCHEDULERS)}")
    if name == "lowest-added-time" and weight is not None:
        return LowestAddedTime(weight=weight)
    return SCHEDULERS[name]()
