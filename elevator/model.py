"""Plain data shared by the simulation, the schedulers and the reports. Terms: GLOSSARY.md."""

from dataclasses import dataclass
from enum import IntEnum
from typing import NamedTuple


class Direction(IntEnum):
    UP = 1
    DOWN = -1


@dataclass(frozen=True)
class Request:
    """One valid input row: when a passenger first asks, their id, origin and destination."""

    time: int
    passenger: str
    origin: int
    destination: int

    @property
    def direction(self) -> Direction:
        return Direction.UP if self.destination > self.origin else Direction.DOWN

    def call_at(self, time: int) -> "Call":
        """This passenger asking for an elevator at the given time step."""
        return Call(self.passenger, time, self.origin, self.destination)


@dataclass(frozen=True)
class SkippedRow:
    """An input row left out of the run (assumption D2): its number in the input, its values, and why."""

    row: int
    values: tuple
    reason: str


@dataclass(frozen=True)
class Call:
    """A passenger asking for an elevator at a given time step."""

    passenger: str
    time: int
    origin: int
    destination: int

    @property
    def direction(self) -> Direction:
        return Direction.UP if self.destination > self.origin else Direction.DOWN


@dataclass(frozen=True)
class ElevatorView:
    """What a scheduler may see of one elevator: read-only, nothing about future calls."""

    name: str
    floor: int
    direction: Direction | None  # the way it will head in the coming step; None when idle
    last_direction: Direction | None  # the way it was heading in the last step; None if it was idle
    capacity: int
    onboard_destinations: tuple[int, ...]
    waiting_calls: tuple[Call, ...]  # each with the passenger's first-call time

    @property
    def idle(self) -> bool:
        """Nobody on board and nobody assigned (glossary: Idle)."""
        return not self.onboard_destinations and not self.waiting_calls


@dataclass(frozen=True)
class Event:
    """One row of the events log."""

    time: int
    passenger: str
    kind: str  # assigned, boarded, left_behind, changed, arrived
    elevator: str
    floor: int


@dataclass
class PassengerRecord:
    """One passenger's journey; times follow assumption B5."""

    passenger: str
    origin: int
    destination: int
    first_call: int
    elevator: str | None = None
    boarded: int | None = None
    arrived: int | None = None
    times_left_behind: int = 0
    changed: int | None = None  # when they last got off to change (at the sky lobby or floor 1)
    boarded_again: int | None = None  # when they last boarded after a change
    waited_at_changes: int = 0  # from getting off to boarding again, every change added (G4)

    @property
    def wait(self) -> int:
        return self.boarded - self.first_call + self.waited_at_changes

    @property
    def travel(self) -> int:
        return self.total - self.wait

    @property
    def total(self) -> int:
        return self.arrived - self.first_call


@dataclass(frozen=True)
class ElevatorFigures:
    """One elevator over a run: passengers it carried, and the share of time steps it was idle."""

    name: str
    carried: int
    idle_share: float


class SlowPassenger(NamedTuple):
    passenger: str
    total: int


@dataclass(frozen=True)
class Summary:
    """The end-of-run statistics (assumption D4)."""

    passengers: int
    wait_min: int
    wait_max: int
    wait_average: float
    total_min: int
    total_max: int
    total_average: float
    left_behind: int  # left-behind events, all passengers together (B8)
    best_possible_average: float  # best possible average total: own elevator waiting at each passenger's floor
    wait_median: float
    wait_p95: int
    wait_p99: int
    total_median: float
    total_p95: int
    total_p99: int
    elevators: tuple[ElevatorFigures, ...]
    slowest: tuple[SlowPassenger, ...]  # slowest first
