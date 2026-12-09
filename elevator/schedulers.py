"""Schedulers: each assigns a call to one elevator. Interface: assign(call, elevators, now) -> index."""

import math
from collections import Counter, deque
from collections.abc import Callable, Sequence
from itertools import count
from typing import Protocol

from elevator.model import Call, ElevatorView, PassengerRecord, Request
from elevator.sweep import ElevatorState, Waiting, skip_to_next_target, step

CALLS_KEPT = 300  # the next callers' delay learns from the calls of the last 300 time steps (C10)
CALL_HISTORY_SHARE = 0.1  # with call history on, a tenth of the next callers' delay counts (C10)
Spot = tuple[int, int]  # the step and floor where an elevator is free again (C10)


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
    With call history on (next_callers_share above 0), each one's distance also counts next_callers_share x
    its next callers' delay (C10).
    """

    def __init__(self, next_callers_share: float = 0) -> None:
        self.next_callers_share, self._history = next_callers_share, CallHistory()

    def assign(self, call: Call, elevators: Sequence[ElevatorView], now: int) -> int:
        self._history.add(call, now)

        def distance(index: int) -> int:
            return abs(elevators[index].floor - call.origin)

        suitable = [i for i, view in enumerate(elevators) if view.idle or _approaching(view, call)]
        if not self.next_callers_share or len(elevators) == 1:
            return min(suitable or range(len(elevators)), key=distance)
        free = [_replay(view, now)[1] for view in elevators]

        def added(i: int) -> float:
            delay = self._history.next_callers_delay(free, i, _replay(elevators[i], now, call)[1], now)
            return distance(i) + self.next_callers_share * delay

        return min(suitable or range(len(elevators)), key=added)


def _approaching(view: ElevatorView, call: Call) -> bool:
    """Heading the passenger's way, with their origin still ahead (or at its floor)."""
    return view.direction == call.direction and (call.origin - view.floor) * call.direction.value >= 0


class LowestAddedTime:
    """Assigns each call to the elevator with the smallest added time (C1, C5, C9, C10).

    Added time = the new passenger's estimated arrival + weight x the delay their stops add for
    everyone already assigned to that elevator + next_callers_share x the next callers' delay. The first
    two come out of replaying the elevator's route with and without the new call. Weight 1 (the
    default) weighs both equally; 0 counts only the new passenger. next_callers_share 0.1 (the default)
    counts a tenth of the next callers' delay; 0 leaves it out. Ties go to the lower number (E1 first).
    """

    def __init__(self, weight: float = 1, next_callers_share: float = 0) -> None:
        if not (math.isfinite(weight) and weight >= 0):
            raise ValueError(f"the weight must be a number 0 or more, not {weight}")
        self.weight, self.next_callers_share = weight, next_callers_share
        self._without: dict[ElevatorView, tuple[int, Spot]] = {}  # this step: (arrivals' sum, where free again)
        self._now: int | None = None
        self._history = CallHistory()

    def assign(self, call: Call, elevators: Sequence[ElevatorView], now: int) -> int:
        self._history.add(call, now)
        if len(elevators) == 1:
            return 0  # the only choice: no estimate needed (an overloaded single elevator made it slow)
        if now != self._now:
            self._without, self._now = {}, now
        for view in elevators:
            if view not in self._without:
                arrivals, free = _replay(view, now)
                self._without[view] = (sum(arrivals.values()), free)
        free = [self._without[view][1] for view in elevators]
        added = []
        for i, view in enumerate(elevators):
            arrivals, free_with_call = _replay(view, now, call)
            own = arrivals[call.passenger]
            delay_to_others = sum(arrivals.values()) - own - self._without[view][0]
            next_callers = self._history.next_callers_delay(free, i, free_with_call, now) if self.next_callers_share else 0
            added.append(own + self.weight * delay_to_others + self.next_callers_share * next_callers)
        return min(range(len(elevators)), key=added.__getitem__)


class CallHistory:
    """Where people called from in the last CALLS_KEPT steps, and the next callers' delay it predicts (C10)."""

    def __init__(self) -> None:
        self._calls: deque[tuple[int, int]] = deque()  # (step, origin) of every call in the last CALLS_KEPT steps

    def add(self, call: Call, now: int) -> None:
        self._calls.append((now, call.origin))
        while self._calls[0][0] <= now - CALLS_KEPT:
            self._calls.popleft()

    def next_callers_delay(self, free: list[Spot], i: int, free_with_call: Spot, now: int) -> float:
        """C10, if elevator i takes the call: for each floor called from in the last CALLS_KEPT steps, the calls
        there / CALLS_KEPT x the steps it is busy longer x half the steps later the first elevator could reach
        that floor. `free` holds where each elevator is free again without the call."""
        with_call = [*free[:i], free_with_call, *free[i + 1 :]]

        def soonest(floor: int, spots: list[Spot]) -> int:
            return min(time - now + abs(at - floor) for time, at in spots)

        busy_longer = free_with_call[0] - free[i][0]
        calls = Counter(origin for _, origin in self._calls)
        return sum(n / CALLS_KEPT * busy_longer * (soonest(f, with_call) - soonest(f, free)) / 2 for f, n in calls.items())


def _replay(view: ElevatorView, now: int, extra: Call | None = None) -> tuple[dict[str, int], Spot]:
    """The arrival time of everyone on board or assigned (plus `extra`), replaying the route, and the
    step and floor where the elevator is free again.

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
    return {passenger: record.arrived for passenger, record in records.items()}, (t, state.floor)


SCHEDULERS: dict[str, Callable[[], Scheduler]] = {
    "lowest-added-time": LowestAddedTime,
    "nearest-car": NearestCar,
    "round-robin": RoundRobin,
}


def scheduler_named(name: str, weight: float | None = None, call_history: bool = False) -> Scheduler:
    """A new scheduler of the named kind; ValueError lists the known names.

    `weight` is lowest added time's fairness weight (C5); None keeps its default of 1. The other
    schedulers have no weight and ignore it, so `compare --weight` runs them as usual.
    `call_history` switches on call history (C10): a tenth of the next callers' delay counts.
    """
    if name not in SCHEDULERS:
        raise ValueError(f"unknown scheduler {name!r}; choose one of: {', '.join(SCHEDULERS)}")
    share = CALL_HISTORY_SHARE if call_history else 0
    if name == "lowest-added-time":
        return LowestAddedTime(weight=1 if weight is None else weight, next_callers_share=share)
    if name == "nearest-car":
        return NearestCar(next_callers_share=share)
    return SCHEDULERS[name]()
