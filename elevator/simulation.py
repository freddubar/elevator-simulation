"""The simulation: every time-step rule lives here (docs/assumptions.md, docs/design.md)."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from elevator.model import Direction, ElevatorView, Event, PassengerRecord, Request, Summary
from elevator.schedulers import RoundRobin, Scheduler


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


@dataclass
class _Elevator:
    name: str
    floor: int = 1
    direction: Direction | None = None
    onboard: list[Request] = field(default_factory=list)
    waiting: list[Request] = field(default_factory=list)

    @property
    def idle(self) -> bool:
        return not self.onboard and not self.waiting


Row = Mapping[str, object] | Sequence[object]
"""One input row: a mapping with the brief's columns (time, id, source, dest), or those four values in order."""


def _parse(rows: Iterable[Row]) -> list[Request]:
    requests = []
    for row in rows:
        time, passenger, source, dest = (
            (row["time"], row["id"], row["source"], row["dest"]) if isinstance(row, Mapping) else row
        )
        requests.append(Request(int(time), str(passenger), int(source), int(dest)))
    return requests


def simulate(
    rows: Iterable[Row], config: Config = Config(), scheduler: Scheduler | None = None
) -> SimulationResult:
    """Run the building until every passenger has arrived. Default scheduler: round robin."""
    scheduler = scheduler if scheduler is not None else RoundRobin()
    requests = _parse(rows)
    elevators = [_Elevator(f"E{i + 1}") for i in range(config.elevators)]
    passengers: dict[str, PassengerRecord] = {}
    events: list[Event] = []
    positions = [tuple(e.floor for e in elevators)]
    next_request = 0
    t = 0
    while True:
        while next_request < len(requests) and requests[next_request].time == t:
            request = requests[next_request]
            next_request += 1
            call = request.call_at(t)
            chosen = elevators[scheduler.assign(call, [_view(e, config) for e in elevators], t)]
            chosen.waiting.append(request)
            passengers[request.passenger] = PassengerRecord(
                request.passenger, request.origin, request.destination, t, chosen.name
            )
            events.append(Event(t, request.passenger, "assigned", chosen.name, request.origin))
        if next_request == len(requests) and all(e.idle for e in elevators):
            break
        for elevator in elevators:
            _step(elevator, t, passengers, events)
        t += 1
        positions.append(tuple(e.floor for e in elevators))
    names = [e.name for e in elevators]
    return SimulationResult(names, positions, events, passengers, _summarize(passengers.values()))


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
    )


def _view(elevator: _Elevator, config: Config) -> ElevatorView:
    return ElevatorView(
        name=elevator.name,
        floor=elevator.floor,
        direction=elevator.direction,
        capacity=config.capacity,
        onboard_destinations=tuple(request.destination for request in elevator.onboard),
        waiting_calls=tuple(request.call_at(request.time) for request in elevator.waiting),
    )


def _step(
    elevator: _Elevator, t: int, passengers: dict[str, PassengerRecord], events: list[Event]
) -> None:
    """One time step t -> t+1 for one elevator: a stop, a move, or staying put (A3, A4, B2, B6, C3, C4)."""
    here = elevator.floor
    direction = _next_direction(elevator)
    elevator.direction = direction
    leaving = [request for request in elevator.onboard if request.destination == here]
    boarding = [r for r in elevator.waiting if r.origin == here and r.direction == direction]
    if leaving or boarding:
        for request in leaving:  # people get off first (B6)
            elevator.onboard.remove(request)
            passengers[request.passenger].arrived = t + 1
            events.append(Event(t + 1, request.passenger, "arrived", elevator.name, here))
        for request in boarding:
            elevator.waiting.remove(request)
            elevator.onboard.append(request)
            passengers[request.passenger].boarded = t + 1
            events.append(Event(t + 1, request.passenger, "boarded", elevator.name, here))
        if elevator.idle:
            elevator.direction = None
    elif direction is not None:
        elevator.floor += direction.value


def _next_direction(elevator: _Elevator) -> Direction | None:
    """The sweep (C3): keep going while there is a stop ahead, then turn around."""
    if elevator.idle:
        return None
    if elevator.direction is None:
        # Waited longest first; among equal waits, the nearest; then file order (C6).
        first = min(
            elevator.waiting,
            key=lambda request: (request.time, abs(request.origin - elevator.floor)),
        )
        if first.origin == elevator.floor:
            return first.direction
        return Direction.UP if first.origin > elevator.floor else Direction.DOWN
    for direction in (elevator.direction, _opposite(elevator.direction)):
        if _has_stop_ahead(elevator, direction):
            return direction
    return elevator.direction


def _has_stop_ahead(elevator: _Elevator, direction: Direction) -> bool:
    here, step = elevator.floor, direction.value
    return (
        any((request.destination - here) * step > 0 for request in elevator.onboard)
        or any((request.origin - here) * step > 0 for request in elevator.waiting)
        or any(r.origin == here and r.direction == direction for r in elevator.waiting)
    )


def _opposite(direction: Direction) -> Direction:
    return Direction.DOWN if direction is Direction.UP else Direction.UP
