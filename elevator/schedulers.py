"""Schedulers: each assigns a call to one elevator. Interface: assign(call, elevators, now) -> index."""

import math
from collections import Counter, deque
from collections.abc import Sequence
from itertools import count
from typing import Protocol

from elevator.model import Call, ElevatorView, PassengerRecord, Request
from elevator.sweep import ElevatorState, Waiting, skip_to_next_target, step

CALLS_KEPT = 300  # call history keeps the calls of the last 300 time steps (C10)
Replay = tuple[dict[str, int], dict[str, int]]  # arrivals, times each is left behind (C9)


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


class UsesCallHistory:
    """A scheduler that can use call history (C10): its idle elevators then move toward recent callers (C11)."""

    def __init__(self, call_history: bool = False) -> None:
        self.call_history, self._history = call_history, CallHistory()

    def idle_targets(self, idle: int, now: int) -> list[int]:
        """C11: the floors the idle elevators head for, lowest first; none with call history off."""
        return self._history.targets(idle, now) if self.call_history else []


class NearestCar(UsesCallHistory):
    """Assigns each call to the closest elevator that is idle or heading toward the passenger's origin
    in their direction; if there is none, to the closest elevator. Ties go to the lower number (E1 first).
    """

    def assign(self, call: Call, elevators: Sequence[ElevatorView], now: int) -> int:
        self._history.add(call, now)
        suitable = [i for i, view in enumerate(elevators) if view.idle or _approaching(view, call)]
        return min(suitable or range(len(elevators)), key=lambda i: abs(elevators[i].floor - call.origin))


def _approaching(view: ElevatorView, call: Call) -> bool:
    """Heading the passenger's way, with their origin still ahead (or at its floor)."""
    return view.direction == call.direction and (call.origin - view.floor) * call.direction.value >= 0


class LowestAddedTime(UsesCallHistory):
    """Assigns each call to the elevator with the smallest added time (C1, C5, C9), never overbooking (C12).

    Added time = the new passenger's estimated arrival + weight x the delay their stops add for
    everyone already assigned to that elevator, both from replaying the elevator's route with and
    without the new call. Weight 1 (the default) weighs both equally; 0 counts only the new passenger.
    An elevator where the replay leaves behind someone assigned before the call is chosen only if every
    elevator would (C12). Ties go to the lower number (E1 first).
    """

    def __init__(self, weight: float = 1, call_history: bool = False) -> None:
        if not (math.isfinite(weight) and weight >= 0):
            raise ValueError(f"the weight must be a number 0 or more, not {weight}")
        super().__init__(call_history)
        self.weight = weight
        self._without: dict[ElevatorView, Replay] = {}  # this step, each elevator's replay without the call
        self._now: int | None = None

    def assign(self, call: Call, elevators: Sequence[ElevatorView], now: int) -> int:
        self._history.add(call, now)
        if len(elevators) == 1:
            return 0  # the only choice: no estimate needed (an overloaded single elevator made it slow)
        if now != self._now:
            self._without, self._now = {}, now
        for view in elevators:
            if view not in self._without:
                self._without[view] = _replay(view, now)
        added = []
        for view in elevators:
            arrivals, behind = _replay(view, now, call)
            before, behind_before = self._without[view]
            overbooked = any(behind[p] > times for p, times in behind_before.items())  # C12
            delay_to_others = sum(arrivals[p] - arrived for p, arrived in before.items())
            added.append((overbooked, arrivals[call.passenger] + self.weight * delay_to_others))
        return min(range(len(elevators)), key=added.__getitem__)


class CallHistory:
    """Where people called from in the last CALLS_KEPT steps (C10), and where idle elevators head from it (C11)."""

    def __init__(self) -> None:
        self._calls: deque[tuple[int, int]] = deque()  # (step, origin) of every call in the last CALLS_KEPT steps

    def add(self, call: Call, now: int) -> None:
        self._calls.append((now, call.origin))
        while self._calls[0][0] <= now - CALLS_KEPT:
            self._calls.popleft()

    def targets(self, idle: int, now: int) -> list[int]:
        """C11: one floor per idle elevator, each placed in turn at the floor called from that most lowers the sum of
        calls there x floors to the nearest target (ties: the lowest floor); lowest first."""
        calls, chosen = Counter(origin for time, origin in self._calls if time > now - CALLS_KEPT), []
        for _ in range(idle if calls else 0):
            cost = lambda x: sum(n * min(abs(f - c) for c in [*chosen, x]) for f, n in calls.items())
            chosen.append(min(sorted(calls), key=cost))
        return sorted(chosen)


def _replay(view: ElevatorView, now: int, extra: Call | None = None) -> Replay:
    """The arrival time of everyone on board or assigned (plus `extra`), replaying the route, and how
    many times each is left behind.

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
    arrived = {passenger: record.arrived for passenger, record in records.items()}
    return arrived, {passenger: record.times_left_behind for passenger, record in records.items()}


SCHEDULERS = ("lowest-added-time", "nearest-car", "round-robin")


def scheduler_named(name: str, weight: float | None = None, call_history: bool = False) -> Scheduler:
    """A new scheduler of the named kind; ValueError lists the known names.

    `weight` is Lowest Added Time's fairness weight (C5); None keeps its default of 1. `call_history` moves idle
    elevators toward recent callers (C10, C11). Round Robin uses neither and ignores both, so `compare` runs it as usual.
    """
    if name not in SCHEDULERS:
        raise ValueError(f"unknown scheduler {name!r}; choose one of: {', '.join(SCHEDULERS)}")
    if name == "lowest-added-time":
        return LowestAddedTime(1 if weight is None else weight, call_history)
    return NearestCar(call_history) if name == "nearest-car" else RoundRobin()
