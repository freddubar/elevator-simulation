"""Schedulers: each assigns a call to one elevator. Interface: assign(call, elevators, now) -> index."""

from collections.abc import Callable, Sequence
from typing import Protocol

from elevator.model import Call, Direction, ElevatorView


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

        suitable = [i for i, view in enumerate(elevators) if _idle(view) or _approaching(view, call)]
        return min(suitable or range(len(elevators)), key=distance)


def _idle(view: ElevatorView) -> bool:
    return not view.onboard_destinations and not view.waiting_calls


def _approaching(view: ElevatorView, call: Call) -> bool:
    """Heading the passenger's way, with their origin still ahead (or at its floor)."""
    direction = Direction.UP if call.destination > call.origin else Direction.DOWN
    return view.direction == direction and (call.origin - view.floor) * direction.value >= 0


SCHEDULERS: dict[str, Callable[[], Scheduler]] = {
    "round-robin": RoundRobin,
    "nearest-car": NearestCar,
}


def scheduler_named(name: str) -> Scheduler:
    """A new scheduler of the named kind; ValueError lists the known names."""
    try:
        return SCHEDULERS[name]()
    except KeyError:
        raise ValueError(f"unknown scheduler {name!r}; choose one of: {', '.join(SCHEDULERS)}") from None
