"""The simulation: the time-step loop, calls and assignment, the result (docs/design.md).

How each elevator moves within a step lives in sweep.py.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from elevator.inputs import Row, read_requests
from elevator.model import ElevatorView, Event, PassengerRecord, Request, SkippedRow, Summary
from elevator.schedulers import LowestAddedTime, Scheduler, scheduler_named
from elevator.sweep import ElevatorState, next_direction, step


@dataclass(frozen=True)
class Config:
    elevators: int = 3
    floors: int = 60
    capacity: int = 10

    def __post_init__(self) -> None:
        if self.elevators < 1 or self.floors < 2 or self.capacity < 1:
            raise ValueError("need at least 1 elevator, 2 floors and a capacity of 1")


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
    elevators = [ElevatorState(f"E{i + 1}") for i in range(config.elevators)]
    passengers: dict[str, PassengerRecord] = {}
    events: list[Event] = []
    positions = [tuple(e.floor for e in elevators)]
    next_request = 0
    calling_again: list[Request] = []  # left behind during the last step (B7)
    t = 0

    def assign(request: Request) -> None:
        call = request.call_at(t)
        chosen = elevators[scheduler.assign(call, [_view(e, config) for e in elevators], t)]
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
        for elevator in elevators:
            calling_again += step(elevator, t, config.capacity, passengers, events)
        t += 1
        positions.append(tuple(e.floor for e in elevators))
    names = [e.name for e in elevators]
    return SimulationResult(names, positions, events, passengers, _summarize(passengers.values()), skipped)


def _summarize(records: Iterable[PassengerRecord]) -> Summary | None:
    records = list(records)
    if not records:
        return None
    waits = [r.wait for r in records]
    totals = [r.total for r in records]
    return Summary(
        passengers=len(records),
        wait_min=min(waits),
        wait_max=max(waits),
        wait_average=sum(waits) / len(waits),
        total_min=min(totals),
        total_max=max(totals),
        total_average=sum(totals) / len(totals),
        left_behind=sum(r.times_left_behind for r in records),
    )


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
