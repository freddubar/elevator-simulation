"""Generated traffic patterns (assumption D7), repeatable from a seed."""

import random

PATTERNS = ("morning", "evening", "lunchtime")
TYPICAL_SHARE = 0.8  # share of trips that follow the pattern's main flow (morning: up from floor 1)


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
        typical = rng.random() < TYPICAL_SHARE
        lunch = typical and pattern == "lunchtime"
        back_from_lunch = lunch and rng.random() < 0.5
        if typical and (pattern == "morning" or back_from_lunch):
            origin, destination = 1, rng.randint(2, floors)
        elif typical:  # evening, or out to lunch
            origin, destination = rng.randint(2, floors), 1
        else:
            origin = rng.randint(1, floors)
            destination = rng.choice([floor for floor in range(1, floors + 1) if floor != origin])
        if back_from_lunch:  # back in the second half of the period
            time = rng.randrange(duration // 2, duration)
        elif lunch:  # out in the first half
            time = rng.randrange((duration + 1) // 2)
        else:
            time = rng.randrange(duration)
        trips.append((time, origin, destination))
    trips.sort(key=lambda trip: trip[0])
    width = len(str(passengers))
    return [
        (time, f"p{i:0{width}d}", origin, destination)
        for i, (time, origin, destination) in enumerate(trips, start=1)
    ]
