"""The simulation: every time-step rule lives here (docs/assumptions.md, docs/design.md)."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from elevator.model import Call, Direction, ElevatorView, Event, PassengerRecord, Request, Summary
from elevator.schedulers import Scheduler


@dataclass(frozen=True)
class Config:
    elevators: int = 3
    floors: int = 60
    capacity: int = 10


@dataclass
class SimulationResult:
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


def _parse(rows: Iterable[Mapping]) -> list[Request]:
    return [
        Request(int(r["time"]), str(r["id"]), int(r["source"]), int(r["dest"]))
        for r in rows
    ]


def simulate(rows: Iterable[Mapping], config: Config, scheduler: Scheduler) -> SimulationResult:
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
            call = Call(request.passenger, t, request.origin, request.destination)
            chosen = elevators[scheduler.assign(call, [_view(e, config) for e in elevators], t)]
            chosen.waiting.append(request)
            passengers[request.passenger] = PassengerRecord(
                request.passenger, request.origin, request.destination, t, chosen.name
            )
            events.append(Event(t, request.passenger, "assigned", chosen.name, request.origin))
        if next_request == len(requests) and all(not e.onboard and not e.waiting for e in elevators):
            break
        for elevator in elevators:
            _step(elevator, t, passengers, events)
        t += 1
        positions.append(tuple(e.floor for e in elevators))
    return SimulationResult(positions, events, passengers, _summarize(passengers.values()))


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
        onboard_destinations=tuple(p.destination for p in elevator.onboard),
        waiting_calls=tuple(Call(p.passenger, p.time, p.origin, p.destination) for p in elevator.waiting),
    )


def _step(elevator: _Elevator, t: int, passengers, events) -> None:
    """One time step t -> t+1 for one elevator: a stop, a move, or staying put (A3, A4, B2, B6, C3, C4)."""
    here = elevator.floor
    direction = _next_direction(elevator)
    elevator.direction = direction
    leaving = [p for p in elevator.onboard if p.destination == here]
    boarding = [p for p in elevator.waiting if p.origin == here and p.direction == direction]
    if leaving or boarding:
        for p in leaving:  # people get off first (B6)
            elevator.onboard.remove(p)
            passengers[p.passenger].arrived = t + 1
            events.append(Event(t + 1, p.passenger, "arrived", elevator.name, here))
        for p in boarding:
            elevator.waiting.remove(p)
            elevator.onboard.append(p)
            passengers[p.passenger].boarded = t + 1
            events.append(Event(t + 1, p.passenger, "boarded", elevator.name, here))
        if not elevator.onboard and not elevator.waiting:
            elevator.direction = None
    elif direction is not None:
        elevator.floor += direction.value


def _next_direction(elevator: _Elevator) -> Direction | None:
    """The sweep (C3): keep going while there is a stop ahead, then turn around."""
    if not elevator.onboard and not elevator.waiting:
        return None
    if elevator.direction is None:
        first = min(elevator.waiting, key=lambda p: p.time)  # waited longest (C6)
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
        any((p.destination - here) * step > 0 for p in elevator.onboard)
        or any((p.origin - here) * step > 0 for p in elevator.waiting)
        or any(p.origin == here and p.direction == direction for p in elevator.waiting)
    )


def _opposite(direction: Direction) -> Direction:
    return Direction.DOWN if direction is Direction.UP else Direction.UP
