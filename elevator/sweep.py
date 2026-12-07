"""How one elevator moves through a time step: the sweep, stops, boarding and leaving people behind.

Used by the simulation, and by lowest added time to replay an elevator's route (docs/design.md).
Rules: docs/assumptions.md.
"""

from dataclasses import dataclass, field

from elevator.model import Direction, Event, PassengerRecord, Request


@dataclass
class ElevatorState:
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


def step(
    elevator: ElevatorState,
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
    direction = next_direction(elevator)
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


def next_direction(elevator: ElevatorState) -> Direction | None:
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


def _has_stop_ahead(elevator: ElevatorState, direction: Direction) -> bool:
    here, step = elevator.floor, direction.value
    return (
        any((request.destination - here) * step > 0 for request in elevator.onboard)
        or any((request.origin - here) * step > 0 for request in elevator.waiting)
        or any(r.origin == here and r.direction == direction for r in elevator.waiting)
    )


def _opposite(direction: Direction) -> Direction:
    return Direction.DOWN if direction is Direction.UP else Direction.UP
