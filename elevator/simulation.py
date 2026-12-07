"""The simulation: every time-step rule lives here (docs/assumptions.md, docs/design.md)."""

from collections.abc import Iterable
from dataclasses import dataclass, field

from elevator.inputs import Row, read_requests
from elevator.model import Direction, ElevatorView, Event, PassengerRecord, Request, SkippedRow, Summary
from elevator.schedulers import RoundRobin, Scheduler, scheduler_named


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


@dataclass
class _Elevator:
    name: str
    floor: int = 1
    direction: Direction | None = None
    onboard: list[Request] = field(default_factory=list)
    waiting: list[Request] = field(default_factory=list)
    # Left behind at this floor by this elevator's stop in the last step (B12).
    just_left_behind: list[Request] = field(default_factory=list)

    @property
    def idle(self) -> bool:
        return not self.onboard and not self.waiting


def simulate(
    rows: Iterable[Row], config: Config = Config(), scheduler: Scheduler | str | None = None
) -> SimulationResult:
    """Run the building until every passenger has arrived.

    The scheduler is an object with `assign`, or a name such as "nearest-car". Default: round robin.
    """
    if scheduler is None:
        scheduler = RoundRobin()
    elif isinstance(scheduler, str):
        scheduler = scheduler_named(scheduler)
    requests, skipped = read_requests(rows, config.floors)
    elevators = [_Elevator(f"E{i + 1}") for i in range(config.elevators)]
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
            calling_again += _step(elevator, t, config.capacity, passengers, events)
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


def _view(elevator: _Elevator, config: Config) -> ElevatorView:
    return ElevatorView(
        name=elevator.name,
        floor=elevator.floor,
        direction=_next_direction(elevator),  # the way it will head next step (C3, C6)
        capacity=config.capacity,
        onboard_destinations=tuple(request.destination for request in elevator.onboard),
        waiting_calls=tuple(request.call_at(request.time) for request in elevator.waiting),
    )


def _step(
    elevator: _Elevator,
    t: int,
    capacity: int,
    passengers: dict[str, PassengerRecord],
    events: list[Event],
) -> list[Request]:
    """One time step t -> t+1 for one elevator: a stop, a move, or staying put.

    Rules: A3, A4, B2, B3, B6, B9-B12, C3, C4. Returns the passengers left behind, who call again (B7).
    """

    def log(kind: str, request: Request) -> None:
        events.append(Event(t + 1, request.passenger, kind, elevator.name, here))

    here = elevator.floor
    direction = _next_direction(elevator)
    elevator.direction = direction
    leaving = [request for request in elevator.onboard if request.destination == here]
    # Those waiting here and going its way, longest-waiting first (B9).
    waiting_here = sorted(
        (r for r in elevator.waiting if r.origin == here and r.direction == direction),
        key=lambda request: request.time,
    )
    room = capacity - len(elevator.onboard) + len(leaving)
    left_behind: list[Request] = []
    if leaving or (waiting_here and room > 0):
        for request in leaving:  # people get off first (B6)
            elevator.onboard.remove(request)
            passengers[request.passenger].arrived = t + 1
            log("arrived", request)
        for request in waiting_here[:room]:
            elevator.waiting.remove(request)
            elevator.onboard.append(request)
            passengers[request.passenger].boarded = t + 1
            log("boarded", request)
        left_behind = waiting_here[room:]
        elevator.just_left_behind = left_behind
    else:
        # A full elevator with nobody getting off passes the floor (B10). People it left behind at its
        # stop here in the last step have already called again: they are not left behind twice (B12).
        left_behind = [r for r in waiting_here if r not in elevator.just_left_behind]
        if direction is not None:
            elevator.floor += direction.value
        elevator.just_left_behind = []
    for request in left_behind:
        elevator.waiting.remove(request)
        passengers[request.passenger].times_left_behind += 1
        log("left_behind", request)
    if elevator.idle:
        elevator.direction = None
    return left_behind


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
