"""Generated traffic patterns (assumption D7), repeatable from a seed."""

import random

PATTERNS = ("morning", "evening", "lunchtime")
TYPICAL_SHARE = 0.8  # share of trips that follow the pattern's main flow (morning: up from floor 1)
LUNCH_BACK_SHARE = 0.5  # lunchtime: share of those coming back up (second half); the rest go out (first half)


def generate(pattern: str, passengers: int, floors: int, duration: int, seed: int) -> list[tuple[int, str, int, int]]:
    """Requests as (time, id, source, dest) rows, in time order, with times in 0..duration-1.

    morning: about 80% of trips start at floor 1 and go up; evening: about 80% go down to floor 1;
    lunchtime: about 40% go down to floor 1 in the first half of the period (out to lunch) and about
    40% go up from floor 1 in the second half (back). The rest are random floor-to-floor trips at any
    time. Other call times are drawn at random across the period. Ids are p1, p2, ... in time order,
    zero-padded to the width of the passenger count (p001 to p300 for 300). The same arguments always
    give the same requests.
    """
    if pattern not in PATTERNS:
        raise ValueError(f"unknown traffic pattern {pattern!r}; choose one of: {', '.join(PATTERNS)}")
    for name, value, least in (("passengers", passengers, 1), ("duration", duration, 1), ("floors", floors, 2)):
        if value < least:
            raise ValueError(f"{name} must be at least {least}")
    rng = random.Random(f"{pattern}:{seed}")  # each pattern its own draws: morning and evening are independent
    trips = []
    for _ in range(passengers):
        trip = pattern if rng.random() < TYPICAL_SHARE else "random"
        if trip == "lunchtime":
            trip = "back from lunch" if rng.random() < LUNCH_BACK_SHARE else "out to lunch"
        if trip in ("morning", "back from lunch"):  # up from floor 1
            origin, destination = 1, rng.randint(2, floors)
        elif trip in ("evening", "out to lunch"):  # down to floor 1
            origin, destination = rng.randint(2, floors), 1
        else:
            origin = rng.randint(1, floors)
            destination = rng.choice([floor for floor in range(1, floors + 1) if floor != origin])
        start = duration // 2 if trip == "back from lunch" else 0  # lunch trips keep to their half of the period
        end = (duration + 1) // 2 if trip == "out to lunch" else duration
        trips.append((rng.randrange(start, end), origin, destination))
    trips.sort(key=lambda trip: trip[0])
    width = len(str(passengers))
    return [
        (time, f"p{i:0{width}d}", origin, destination)
        for i, (time, origin, destination) in enumerate(trips, start=1)
    ]
