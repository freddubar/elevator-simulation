"""How one elevator moves through a time step: the sweep, stops, boarding and leaving people behind.

Used by the simulation, and by lowest added time to replay an elevator's route (docs/design.md).
Rules: docs/assumptions.md.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

from elevator.model import Direction, Event, PassengerRecord, Request


class Waiting:
    """The passengers assigned to an elevator and not yet on board, in the order they were assigned.

    They are also grouped by origin floor, so a time step only looks at the people on its own floor:
    that keeps long queues fast, which matters for lowest added time's replays.
    """

    def __init__(self, requests: Iterable[Request] = ()) -> None:
        self._in_order: dict[Request, None] = {}
        self._by_floor: dict[int, list[Request]] = {}
        for request in requests:
            self.append(request)

    def append(self, request: Request) -> None:
        self._in_order[request] = None
        self._by_floor.setdefault(request.origin, []).append(request)

    def remove(self, request: Request) -> None:
        del self._in_order[request]
        here = self._by_floor[request.origin]
        here.remove(request)
        if not here:
            del self._by_floor[request.origin]

    def at(self, floor: int) -> list[Request]:
        """Those waiting at this floor, in the order they were assigned."""
        return self._by_floor.get(floor, [])

    def floors(self) -> Iterable[int]:
        return self._by_floor.keys()

    def __iter__(self) -> Iterator[Request]:
        return iter(list(self._in_order))

    def __len__(self) -> int:
        return len(self._in_order)


@dataclass
class ElevatorState:
    """One elevator during a run: where it is, which way it was heading, who is on board or waiting."""

    name: str
    floor: int = 1
    direction: Direction | None = None
    onboard: list[Request] = field(default_factory=list)
    waiting: Waiting = field(default_factory=Waiting)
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
    target: int | None = None,
) -> list[Request]:
    """One time step t -> t+1 for one elevator: a stop, a move, or staying put (or, idle, one floor toward `target`).

    Rules: A3, A4, B2, B3, B6, B9-B12, C3, C4, C11, G3. Returns those who call again: the passengers left behind
    (B7) and those changing (at the sky lobby or floor 1), each with a request for the rest of their trip (G3).
    """

    def log(kind: str, request: Request) -> None:
        events.append(Event(t + 1, request.passenger, kind, elevator.name, here))

    here = elevator.floor
    direction = next_direction(elevator)
    elevator.direction = direction
    leaving = [request for request in elevator.onboard if request.destination == here]
    # Those waiting here and going its way, longest-waiting first (B9).
    waiting_here = sorted(
        (r for r in elevator.waiting.at(here) if r.direction == direction),
        key=lambda request: request.time,
    )
    room = capacity - len(elevator.onboard) + len(leaving)
    left_behind: list[Request] = []
    changing: list[Request] = []
    if leaving or (waiting_here and room > 0):
        for request in leaving:  # people get off first (B6)
            elevator.onboard.remove(request)
            record = passengers[request.passenger]
            if record.destination == here:
                record.arrived = t + 1
                log("arrived", request)
            else:  # at the sky lobby or floor 1, to change: they call again for the rest of the trip
                record.changed = t + 1
                log("changed", request)
                changing.append(Request(request.time, request.passenger, here, record.destination))
        for request in waiting_here[:room]:
            elevator.waiting.remove(request)
            elevator.onboard.append(request)
            record = passengers[request.passenger]
            if record.boarded is None:
                record.boarded = t + 1
            else:
                record.boarded_again = t + 1
                record.waited_at_changes += t + 1 - record.changed
            log("boarded", request)
        left_behind = waiting_here[room:]
        elevator.just_left_behind = left_behind
    else:
        # A full elevator with nobody getting off passes the floor (B10). People it left behind at its
        # stop here in the last step have already called again: they are not left behind twice (B12).
        left_behind = [r for r in waiting_here if r not in elevator.just_left_behind]
        if direction is not None:
            elevator.floor += direction.value
        elif target is not None and target != here:  # idle, heading for its target (C11)
            elevator.floor += 1 if target > here else -1
        elevator.just_left_behind = []
    for request in left_behind:
        elevator.waiting.remove(request)
        passengers[request.passenger].times_left_behind += 1
        log("left_behind", request)
    if elevator.idle:
        elevator.direction = None
    return left_behind + changing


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
    here, sign = elevator.floor, int(direction)
    return (
        any((request.destination - here) * sign > 0 for request in elevator.onboard)
        or any((floor - here) * sign > 0 for floor in elevator.waiting.floors())
        or any(r.direction == direction for r in elevator.waiting.at(here))
    )


def _opposite(direction: Direction) -> Direction:
    return Direction.DOWN if direction is Direction.UP else Direction.UP


def skip_to_next_target(elevator: ElevatorState) -> int:
    """Move straight to the next floor where someone gets off or waits, if nothing can happen before.

    Returns the number of floors (= time steps) skipped; 0 when something may happen at this floor.
    The result is the same as calling `step` once per floor, only faster.
    """
    here = elevator.floor
    targets = {r.destination for r in elevator.onboard} | set(elevator.waiting.floors())
    if here in targets:
        return 0
    direction = next_direction(elevator)
    if direction is None:
        return 0
    if direction is Direction.UP:
        nearest = min((floor for floor in targets if floor > here), default=None)
    else:
        nearest = max((floor for floor in targets if floor < here), default=None)
    if nearest is None:
        return 0
    elevator.floor, elevator.direction, elevator.just_left_behind = nearest, direction, []
    return abs(nearest - here)
