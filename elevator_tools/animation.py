"""The animation page: a finished run replayed in the browser (display rules E1-E12, docs/display-rules.md).

Python works out what every time step looks like; the page only draws it. The page is one HTML file with
its drawing code and the step pictures embedded as JSON, so it opens offline with nothing installed.
"""

import json
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from elevator.simulation import Config, SimulationResult
from elevator_tools.reports import SCHEDULER_NAMES

# The page's fixed wording (approved by the owner, spec #21) and how many latest events it lists (E5, E6).
WORDS = {
    "counters": ["Waiting", "In elevators", "Arrived", "Average wait so far"],
    "arrived": "{arrived} of {total}",
    "end": "Everyone has arrived (step {step}).",
    "event_lines": 6,
    "averages": "Average wait so far this morning, in time steps",  # the room version's chart of each scheduler's average (E16)
    "waited": "{p} has waited, in time steps",  # the room version's chart when following someone (E16)
    "waited_count": "{p} has waited",  # and the count under each building
    "follow": {  # the line for the person being followed, by part of their trip (E10)
        "before": "{p}: calls at step {called} from floor {origin}, going to floor {destination}",
        "waiting": "{p}: called at {called} from floor {origin}, waiting for {elevator}",
        "riding": "{p}: called at {called}, got on {elevator} at {boarded}, riding to floor {destination}",
        "arrived": "{p}: called at {called}, got on {elevator} at {boarded}, got off at floor {destination} at "
        "{arrived}. Waited {wait}, total {total}",
        # someone who changes, at floor 1 or the sky lobby, once or twice ({first}, {second}: their first and second
        # rides' elevators; {floor}, {floor2}: where they changed or will; wait: every wait added, G4) (E13)
        "riding_to_change": "{p}: called at {called}, got on {first} at {boarded}, riding to floor {floor} to change",
        "waiting_to_change": "{p}: got off {last} at floor {floor} at {changed}, waiting for {elevator}",
        "riding_middle": "{p}: got on {elevator} at floor {start} at {on}, riding to floor {floor} to change",
        "riding_on": "{p}: got on {elevator} at floor {start} at {on}, riding to floor {destination}",
        "arrived_after_change": "{p}: called at {called}, got on {first} at {boarded}, changed to {elevator} at floor "
        "{floor}, got off at floor {destination} at {arrived}. Waited {wait}, total {total}",
        "arrived_after_two_changes": "{p}: called at {called}, got on {first} at {boarded}, changed to {second} at floor "
        "{floor} and to {elevator} at floor {floor2}, got off at floor {destination} at {arrived}. Waited {wait}, "
        "total {total}",
    },
}

RUN_LEGEND = (
    "Square: an elevator, with the number of people inside; its outline fills as it fills up and turns red when "
    "full; a white frame means its doors are open; the arrow shows which way it is going. Dot: people waiting, by "
    "the door of the elevator they were given; bigger and redder means more people; beside it, how many are going up "
    "(▲) and down (▼), one count for dots on floors next to each other. White line at the left: someone on that floor "
    "has just called. Red flash: someone was left behind by a full elevator; if their new call is given another "
    "elevator, a red arrow points to it; a red circle stays on their dot until they get on."
)

def compare_legend(buildings: int) -> str:
    """The comparison page's legend: the buildings, one per scheduler, get the same people (E13, E15)."""
    count = {2: "two", 3: "three"}[buildings]
    return f"The {count} buildings get exactly the same people, calling at the same moments. " + RUN_LEGEND


# Under the default comparison's legend, the one the site publishes: a link to the sky lobby page (E13).
SKY_LOBBY_NOTE = {
    "before": "The same people in a 6-elevator building under Lowest Added Time, with and without ",
    "link": "a sky lobby",
    "after": ".",
    "href": "https://freddubar.github.io/elevator-simulation/sky-lobby/",
}


def sky_lobby_legend(building: Config) -> str:
    """The sky lobby page's legend (E13), for the building with the sky lobby."""
    lobby, top = building.sky_lobby, building.floors
    return (
        "The two buildings get exactly the same people, calling at the same moments, and both use Lowest Added Time. "
        "In the building with the sky "
        f"lobby, express elevators stop only at floors 1 and {lobby}, low elevators at floors 1 to {lobby - 1} and high "
        f"elevators at floors {lobby} to {top}; low and high elevators never meet, so a trip between their floors takes "
        f"a low elevator to floor 1, an express to floor {lobby} and a high elevator from there, or the same the other "
        "way. "
        + RUN_LEGEND
    )


@dataclass(frozen=True)
class PageSet:
    """Runs replayed together on one clock: the same requests under each scheduler."""

    title: str
    runs: list[tuple[str, SimulationResult, Config]]  # (scheduler name or heading, its result, its building)
    label: str | None = None  # its button on the page's switch (Morning, ...); None for a file: no switch


def write_animation_page(path: Path, sets: list[PageSet], legend: str, config: Config, note: dict | None = None) -> None:
    """Each step's picture, kept short because a compare page holds thousands of steps per run:
    elevators [floor, people on board, doors open 0/1, direction -1/0/1], waiting [elevator index, floor, people going
    up, people going down, how many of them were left behind], counters [waiting, in the elevators, arrived,
    average wait so far or None], events [passenger, line], calls [floors where someone made their first call: each
    lights up], left [[elevator index, floor, index of the elevator their new call is given] where someone was left
    behind by a full elevator: each flashes red, with an arrow to the new door]. Each run also holds every passenger's
    trip for the Follow box: [origin, destination, [[step called, elevator index], ...], step boarded, step arrived].
    """
    data = {
        "legend": legend,
        "note": note,
        "words": WORDS,
        "floors": config.floors,
        "capacity": config.capacity,
        "sets": [
            _set_data(page_set)
            for page_set in sets
        ],
    }
    # Every "<" is written as its JSON escape (backslash, u003c: the same string once read), so text such as
    # "</script>" or "<!--" in a passenger id cannot end or hide the script element that holds the data.
    embedded = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    template = files("elevator_tools").joinpath("animation_page.html").read_text(encoding="utf-8")
    path.write_text(template.replace("/*RUN-DATA*/", embedded), encoding="utf-8")


def _set_data(page_set: PageSet) -> dict:
    runs = [_run_data(name, result, building) for name, result, building in page_set.runs]
    return {
        "label": page_set.label,
        "title": page_set.title,
        # The "People waiting" charts of a set share one scale: the most people waiting in any of its buildings (E9).
        "waiting_peak": max((picture["counters"][0] for run in runs for picture in run["steps"]), default=0),
        "runs": runs,
    }


def scheduler_title(label: str) -> str:
    """`lowest-added-time (weight 2)` -> `Lowest Added Time (weight 2)` (#157); a building's name -> its words, the first
    capitalised."""
    name, bracket, settings = label.partition(" (")
    if name in SCHEDULER_NAMES:
        return SCHEDULER_NAMES[name] + bracket + settings
    return label.replace("-", " ").capitalize()


def _run_data(name: str, result: SimulationResult, building: Config) -> dict:
    names = result.elevators
    index = {elevator: i for i, elevator in enumerate(names)}
    events_by_time: dict[int, list] = {}
    for event in result.events:
        events_by_time.setdefault(event.time, []).append(event)

    # Where each passenger's rides end, in order: someone waiting goes the way their next ride goes (E2), which for
    # someone who changes can differ from their whole trip's (10 -> 45 with a sky lobby at 30 first rides down to 1).
    ride_ends: dict[str, list[int]] = {}
    for event in result.events:
        if event.kind in ("changed", "arrived"):
            ride_ends.setdefault(event.passenger, []).append(event.floor)
    rides_taken: dict[str, int] = {}
    waiting: dict[str, tuple[int, int]] = {}  # passenger -> (elevator index, floor), until they board (E2)
    was_left: set[str] = set()  # left behind at least once, until they board (E12)
    first_call: dict[str, int] = {}
    changing: dict[str, list] = {}  # passenger -> their change line (already listed this step), until their call there
    got_off: dict[str, int] = {}  # passenger -> when they got off to change, until they board again
    on_board = [0] * len(names)
    arrived = boarded = wait_sum = 0
    steps = []
    for t, floors in enumerate(result.positions):
        doors_open = [0] * len(names)
        lines = []
        calls: set[int] = set()
        left: set[tuple[int, int, int]] = set()
        just_left: dict[str, tuple[int, int]] = {}  # left behind this step, until their call made again
        for event in events_by_time.get(t, []):
            i, p, floor = index[event.elevator], event.passenger, event.floor
            if event.kind == "assigned" and p in changing:  # the call they make on getting off to change (E13):
                waiting[p] = (i, floor)                         # it ends their change line instead of a line of its own
                changing.pop(p)[1] += f", given {event.elevator}"
            elif event.kind == "assigned":
                again = p in first_call
                first_call.setdefault(p, t)
                waiting[p] = (i, floor)
                if not again:  # a first call flashes at that floor in every building alike (E9)
                    calls.add(floor)
                lines.append([p, f"{p} called {'again ' if again else ''}at floor {floor}, given {event.elevator}"])
                if p in just_left:  # the red flash's arrow points to the door of the elevator this call is given (E12)
                    left.add((*just_left.pop(p), i))
            elif event.kind == "left_behind":
                waiting.pop(p, None)
                was_left.add(p)
                just_left[p] = (i, floor)  # a red flash beside that elevator's door (E12)
                lines.append([p, f"{p} left behind at floor {floor}: {event.elevator} was full"])
            elif event.kind == "boarded":
                waiting.pop(p, None)
                was_left.discard(p)
                rides_taken[p] = rides_taken.get(p, 0) + 1
                on_board[i] += 1
                if p in got_off:  # on again after a change: that wait is added to theirs (G4, E13)
                    wait_sum += t - got_off.pop(p)
                else:  # first on: their wait from the first call (E5)
                    boarded += 1
                    wait_sum += t - first_call[p]
                doors_open[i] = 1  # a stop is a step where someone gets on or off (E3)
                lines.append([p, f"{p} got on {event.elevator} at floor {floor}"])
            elif event.kind == "arrived":
                on_board[i] -= 1
                arrived += 1
                doors_open[i] = 1
                lines.append([p, f"{p} got off {event.elevator} at floor {floor}"])
            elif event.kind == "changed":  # getting off to change; their next call ends the line (E13)
                got_off[p] = t
                on_board[i] -= 1
                doors_open[i] = 1
                changing[p] = [p, f"{p} got off {event.elevator} at floor {floor} to change"]
                lines.append(changing[p])
        following = result.positions[t + 1] if t + 1 < len(result.positions) else floors
        groups: dict[tuple[int, int], list[int]] = {}  # (elevator, floor) -> [going up, going down, of them left behind]
        for p, (i, floor) in waiting.items():
            group = groups.setdefault((i, floor), [0, 0, 0])
            group[0 if ride_ends[p][rides_taken.get(p, 0)] > floor else 1] += 1
            group[2] += p in was_left
        steps.append({
            "elevators": [
                [floor, on_board[i], doors_open[i], _sign(following[i] - floor)]  # direction of the next step (E4)
                for i, floor in enumerate(floors)
            ],
            "waiting": [[i, floor, *group] for (i, floor), group in sorted(groups.items())],
            "counters": [len(waiting), sum(on_board), arrived, round(wait_sum / boarded, 1) if boarded else None],
            "events": lines,
            "calls": sorted(calls),
            "left": [list(place) for place in sorted(left)],
        })
    trips = {
        p: [record.origin, record.destination, [], record.boarded, record.arrived]
        for p, record in result.passengers.items()
    }
    rides: dict[str, list] = {}  # someone who changes: [[elevator index, step on, step off, floor off], ...] (E13)
    for event in result.events:
        if event.kind == "assigned":  # the first call, each call made again after being left behind, a change
            trips[event.passenger][2].append([event.time, index[event.elevator]])
        elif event.kind == "boarded":
            rides.setdefault(event.passenger, []).append([index[event.elevator], event.time])
        elif event.kind in ("changed", "arrived"):
            rides[event.passenger][-1] += [event.time, event.floor]
    for p, trip in rides.items():
        if len(trip) > 1:
            trips[p].append(trip)
    run = {"scheduler": scheduler_title(name), "names": names, "steps": steps, "trips": trips}
    if building.sky_lobby is not None:  # which floors each shaft serves and its kind, for drawing them (E13)
        lobby = building.sky_lobby
        run["spans"] = [[min(floors), max(floors)] for floors in building.stops()]
        run["kinds"] = ["high" if min(f) == lobby else "express" if lobby in f else "low" for f in building.stops()]
        run["sky_lobby"] = lobby
    return run


def _sign(n: int) -> int:
    return (n > 0) - (n < 0)
