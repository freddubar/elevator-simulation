# Code layout

How the code is split, and why. Rules come from [assumptions.md](assumptions.md), words from [GLOSSARY.md](../GLOSSARY.md).

## Modules

```
elevator/
  model.py        plain data: Request, SkippedRow, Event, PassengerRecord, ElevatorView
  simulation.py   simulate(requests, config, scheduler) -> SimulationResult
  schedulers.py   LowestAddedTime, NearestCar, RoundRobin  (one Scheduler interface)
  inputs.py       load_requests(rows, floors) -> (requests, skipped)
  reports.py      write_positions_log, write_events_log, summarize, format_summary, compare
  traffic.py      generate(pattern, passengers, floors, duration, seed) -> requests
  __main__.py     command line: `run` a CSV file, `compare` schedulers on traffic patterns
tests/            one test file per module; most tests go through simulate()
```

## The two seams that matter

**1. `simulate(requests, config, scheduler) -> SimulationResult`: the deep module.**
Every time-step rule lives behind this one function: the moves and stops (A3, A4), the sweep (C3), boarding in order of first call (B9), left behind and calling again (B3, B7, B10), the direction an idle elevator picks (C6), and the end of the run (A5). The result holds the floor of every elevator at every time step, every event, and one record per passenger (first call, boarding, arrival, times left behind). Tests give it a handful of requests and check the result, so each rule is tested through the same small interface the command line uses. Keeping all the rules in one place means a rule change touches one file.

The no-peeking rule (A6) is enforced here by construction. `simulate` holds the full request list, but at time step t it passes the scheduler only the calls made at t, and the scheduler never sees the list.

**2. `Scheduler.assign(call, elevators, now) -> elevator index`: the swappable rule.**
The scheduler gets the call and a read-only view of each elevator: floor, direction, capacity, destinations of passengers on board, and calls assigned and still waiting. It returns which elevator gets the call. There are three adapters (lowest added time, nearest car, round robin), so this seam is real rather than hypothetical. Round robin keeps its own counter, so schedulers are objects with one method. Lowest added time estimates each elevator's remaining route by replaying the sweep on the view, once with the new call and once without, and adds up the difference for everyone (C1, C5). This estimate is private to `schedulers.py`.

## The other modules (thin on purpose)

- `inputs.py` turns raw CSV rows into valid requests in time order (D8), plus a list of skipped rows with reasons (D2). It's a pure function of the rows and the floor count, and is tested on its own.
- `reports.py`: `summarize(result)` is pure and returns numbers (min, max, average, median, 95th percentile, left-behind count, per-elevator figures); `format_summary` and the two log writers only format. The numbers are tested; the formatting barely is.
- `traffic.py` generates morning, evening and lunchtime requests from a seed (D7), so a run can be repeated exactly.
- `__main__.py` only wires the other modules together with argparse (D1, D5).

## Test-first order

1. `simulate` with one elevator and round robin: Anna from floor 1 to floor 5 at time 0 gives wait 1, travel 5, total 6 (decision 0002). Then the sweep, stops shared by several passengers, direction rules, capacity and left behind, re-calls, idle direction, and the end condition.
2. `inputs` validation and ordering.
3. `NearestCar`, then `LowestAddedTime`, each through `assign` with small hand-made views, plus one `simulate` run each.
4. `summarize`, then the log writers and the command line (one end-to-end run on the brief's sample).
5. `traffic` and `compare`, which give the numbers for the presentation.
