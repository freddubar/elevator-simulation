"""Generated traffic patterns (assumption D7), repeatable from a seed."""

import random

PATTERNS = ("morning", "evening", "lunchtime")
TYPICAL_SHARE = 0.8  # share of trips that follow the pattern's main flow (morning: up from floor 1)


def generate(pattern: str, passengers: int, floors: int, duration: int, seed: int) -> list[tuple[int, str, int, int]]:
    """Requests as (time, id, source, dest) rows, in time order, with times in 0..duration-1.

    morning: about 80% of trips start at floor 1 and go up; evening: about 80% go down to floor 1;
    lunchtime: every trip goes from a random floor to another. The rest are random floor-to-floor
    trips. The same arguments always give the same requests.
    """
    if pattern not in PATTERNS:
        raise ValueError(f"unknown traffic pattern {pattern!r}; choose one of: {', '.join(PATTERNS)}")
    rng = random.Random(seed)
    trips = []
    for _ in range(passengers):
        typical = pattern != "lunchtime" and rng.random() < TYPICAL_SHARE
        if typical and pattern == "morning":
            origin, dest = 1, rng.randint(2, floors)
        elif typical:  # evening
            origin, dest = rng.randint(2, floors), 1
        else:
            origin = rng.randint(1, floors)
            dest = rng.choice([floor for floor in range(1, floors + 1) if floor != origin])
        trips.append((rng.randrange(duration), origin, dest))
    trips.sort(key=lambda trip: trip[0])
    width = len(str(passengers))
    return [(time, f"p{i:0{width}d}", origin, dest) for i, (time, origin, dest) in enumerate(trips, start=1)]
