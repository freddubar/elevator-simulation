# A stop costs one time step, and the boarding stop counts as waiting

The brief only defines travel time (one floor per time step). We also charge one time step per stop, covering doors opening, people getting off, people getting on and doors closing. Without it, extra stops would be free and every scheduler would look alike, since nothing would penalise stopping at every floor. The boarding stop counts towards wait time rather than travel time, because until the doors close with the passenger inside, boarding isn't certain: a full elevator can leave them behind.

## Consequences

- Every expected number in the tests depends on this rule: a passenger who asks at floor 1 at time 0, with an idle elevator there, going to floor 5, waits 1 and travels 5 (total 6), not 0 and 4.
- A full elevator with nobody getting off passes a floor instead of stopping (B10), so stops are never wasted.

See assumptions A4, A7, B5, B6, B10.
