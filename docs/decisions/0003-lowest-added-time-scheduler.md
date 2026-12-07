# Lowest added time as the main scheduler, with simple schedulers kept for comparison

The scheduler is the rule that picks an elevator for each call, and it can be swapped. The main one assigns the elevator with the smallest added time: the new passenger's estimated total time plus the delay their stops add for everyone already assigned to that elevator, weighted 1:1. Nearest car is the obvious alternative, but it fails when the closest elevator is heading away (it can take a passenger two floors away on a 20-floor detour). Nearest car and round robin are kept as comparison schedulers, run on the same traffic patterns, so the choice is backed by numbers and not just argued.

## Consequences

- The simulation must treat the scheduler as replaceable: every scheduler sees only what has happened up to the current time step (no peeking ahead) and returns one elevator per call.
- The 1:1 weight is the lever for the brief's fairness vs efficiency question: weighting the new passenger more favours them, weighting existing passengers more protects people already waiting.

See assumptions C1, C2, C5, C7, D7.
