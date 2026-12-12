"""The simulation: the time-step loop, calls and assignment, the result (docs/design.md).

How each elevator moves within a step lives in sweep.py.
"""

import statistics
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from elevator.inputs import Row, read_requests
from elevator.model import ElevatorFigures, ElevatorView, SlowPassenger, Event, PassengerRecord, Request, SkippedRow, Summary
from elevator.schedulers import LowestAddedTime, Scheduler, UsesCallHistory, scheduler_named
from elevator.sweep import ElevatorState, next_direction, step

SLOWEST_SHOWN = 5  # how many of the slowest passengers the summary lists (D4)


@dataclass(frozen=True)
class Config:
    elevators: int = 3
    floors: int = 60
    capacity: int = 10
    sky_lobby: int | None = None  # the floor where express and high elevators meet (G1); None: no sky lobby

    def __post_init__(self) -> None:
        if self.elevators < 1 or self.floors < 2 or self.capacity < 1:
            raise ValueError("need at least 1 elevator, 2 floors and a capacity of 1")
        if self.sky_lobby is not None and (self.elevators < 3 or not 2 < self.sky_lobby < self.floors):
            raise ValueError("a sky lobby needs at least 3 elevators and a floor from 3 to one below the top")

    def stops(self) -> list[range | tuple[int, ...]]:
        """The floors each elevator stops at: every floor, or with a sky lobby express, low and high in thirds (G1)."""
        every = range(1, self.floors + 1)
        if self.sky_lobby is None:
            return [every] * self.elevators
        express = self.elevators // 3
        high = (self.elevators - express) // 2
        low = self.elevators - express - high
        lobby = self.sky_lobby
        return [(1, lobby)] * express + [range(1, lobby)] * low + [range(lobby, self.floors + 1)] * high


@dataclass
class SimulationResult:
    elevators: list[str]  # names E1, E2, ... in the order of each positions row
    positions: list[tuple[int, ...]]
    events: list[Event]
    passengers: dict[str, PassengerRecord]
    summary: Summary | None  # None when there were no passengers
    skipped: list[SkippedRow]


def simulate(
    rows: Iterable[Row], config: Config = Config(), scheduler: Scheduler | str | None = None
) -> SimulationResult:
    """Run the building until every passenger has arrived.

    The scheduler is an object with `assign`, or a name such as "nearest-car". Default: lowest added time.
    """
    if scheduler is None:
        scheduler = LowestAddedTime()
    elif isinstance(scheduler, str):
        scheduler = scheduler_named(scheduler)
    requests, skipped = read_requests(rows, config.floors)
    stops = config.stops()
    elevators = [ElevatorState(f"E{i + 1}", min(floors)) for i, floors in enumerate(stops)]  # lowest stop (A2)
    passengers: dict[str, PassengerRecord] = {}
    events: list[Event] = []
    positions = [tuple(e.floor for e in elevators)]
    next_request = 0
    calling_again: list[Request] = []  # left behind during the last step (B7)
    idle_steps = [0] * config.elevators
    targets, planned_at, planned_for = {}, -10, set()  # where idle elevators head; when worked out, for whom (C11)
    moves = isinstance(scheduler, UsesCallHistory) and not config.sky_lobby  # idle elevators may move (C11)
    t = 0

    def able(origin: int, destination: int) -> list[int]:  # the elevators that stop at both floors of a ride (G2)
        return [i for i, floors in enumerate(stops) if origin in floors and destination in floors]

    def assign(request: Request) -> None:
        if not able(request.origin, request.destination):  # change at the sky lobby if one here stops there, else at 1 (G2)
            lobby, here = config.sky_lobby, request.origin
            request = Request(request.time, request.passenger, here, lobby if here != lobby and able(here, lobby) else 1)
        offered = able(request.origin, request.destination)
        call = request.call_at(request.time)  # with the first call's time, as boarding uses it (B9, C9)
        chosen = elevators[offered[scheduler.assign(call, [_view(elevators[i], config) for i in offered], t)]]
        chosen.waiting.append(request)
        passengers[request.passenger].elevator = chosen.name
        events.append(Event(t, request.passenger, "assigned", chosen.name, request.origin))

    while True:
        # Calls made again come first, longest-waiting first (B11).
        for request in sorted(calling_again, key=lambda request: request.time):
            assign(request)
        calling_again = []
        while next_request < len(requests) and requests[next_request].time == t:
            request = requests[next_request]
            next_request += 1
            passengers[request.passenger] = PassengerRecord(
                request.passenger, request.origin, request.destination, first_call=t
            )
            assign(request)
        if next_request == len(requests) and all(e.idle for e in elevators):
            break
        idle = [e.name for e in sorted(elevators, key=lambda e: e.floor) if e.idle]  # lowest first
        if moves and (t >= planned_at + 10 or planned_for != set(idle)):  # every 10 steps, or idle or busy anew (C11)
            planned_at, planned_for = t, set(idle)
            targets = dict(zip(idle, scheduler.idle_targets(len(idle), t)))  # lowest elevator, lowest target (C11)
        for i, elevator in enumerate(elevators):
            idle_steps[i] += elevator.idle
            calling_again += step(elevator, t, config.capacity, passengers, events, targets.get(elevator.name))
        t += 1
        positions.append(tuple(e.floor for e in elevators))
    names = [e.name for e in elevators]
    summary = _summarize(passengers.values(), events, names, idle_steps, steps=t)
    return SimulationResult(names, positions, events, passengers, summary, skipped)


def _summarize(
    records: Iterable[PassengerRecord], events: list[Event], names: list[str], idle_steps: list[int], steps: int
) -> Summary | None:
    records = list(records)
    if not records:
        return None
    waits = [r.wait for r in records]
    totals = [r.total for r in records]
    # Slowest first; equal totals in order of first call (records are kept in that order).
    slowest = sorted(records, key=lambda r: r.total, reverse=True)[:SLOWEST_SHOWN]
    got_off = Counter(e.elevator for e in events if e.kind in ("arrived", "changed"))  # carried (D4, G4)
    return Summary(
        passengers=len(records),
        wait_min=min(waits),
        wait_max=max(waits),
        wait_average=sum(waits) / len(waits),
        total_min=min(totals),
        total_max=max(totals),
        total_average=sum(totals) / len(totals),
        left_behind=sum(r.times_left_behind for r in records),
        best_possible_average=statistics.mean(abs(r.destination - r.origin) + 2 for r in records),
        wait_median=statistics.median(waits),
        wait_p95=_nearest_rank(waits, 95),
        wait_p99=_nearest_rank(waits, 99),
        total_median=statistics.median(totals),
        total_p95=_nearest_rank(totals, 95),
        total_p99=_nearest_rank(totals, 99),
        elevators=tuple(
            ElevatorFigures(name, got_off[name], idle / steps)  # steps > 0: someone rode
            for name, idle in zip(names, idle_steps)
        ),
        slowest=tuple(SlowPassenger(r.passenger, r.total) for r in slowest),
    )


def _nearest_rank(values: list[int], percent: int) -> int:
    """The smallest value with at least `percent`% of the values at or below it (nearest rank)."""
    ordered = sorted(values)
    return ordered[-(-percent * len(ordered) // 100) - 1]  # rank = ceil(percent x count / 100), in whole numbers


def _view(elevator: ElevatorState, config: Config) -> ElevatorView:
    return ElevatorView(
        name=elevator.name,
        floor=elevator.floor,
        direction=next_direction(elevator),  # the way it will head next step (C3, C6)
        last_direction=elevator.direction,
        capacity=config.capacity,
        onboard_destinations=tuple(request.destination for request in elevator.onboard),
        waiting_calls=tuple(request.call_at(request.time) for request in elevator.waiting),
    )
