# Code layout

How the code is split, and why. Rules come from [assumptions.md](assumptions.md) (how the pages and charts look: [display-rules.md](display-rules.md)), words from [GLOSSARY.md](../GLOSSARY.md).

## Modules

Two packages. `elevator/` is the rules engine: everything that decides what happens in the building, kept within 850 lines (`tests/test_size.py`), so the whole simulation can be read in one sitting. `elevator_tools/` holds everything that uses the engine without changing its rules: the command line, the comparisons and experiments that run it many times, the tables and logs, the charts and the animation pages; nothing in it decides what happens in the building, and the engine imports nothing from it, apart from `__main__.py`'s two-line hand-over to the command line.

```
elevator/                 the engine: read these six rule files to understand the simulation (the README states the folder's total, __init__.py and __main__.py included)
  model.py        plain data: Request, Call, Direction, SkippedRow, Event, PassengerRecord, ElevatorView, Summary, ElevatorFigures, SlowPassenger
  inputs.py       checks raw rows: valid requests in time order + skipped rows (called by simulate)
  sweep.py        how one elevator moves in a time step: sweep, stops, boarding, left behind
  simulation.py   simulate(rows, config, scheduler) -> SimulationResult  (the time-step loop and assignment)
  schedulers.py   LowestAddedTime, NearestCar, RoundRobin  (one Scheduler interface)
  traffic.py      generate(pattern, passengers, floors, duration, seed) -> request rows
  __main__.py     stops with a message below Python 3.11 (D6), else hands `python -m elevator ...` to elevator_tools.cli
elevator_tools/           everything that uses the engine without changing its rules
  cli.py          command line: `run` a CSV file, `compare` schedulers on traffic patterns, `experiment` with a setting
  reports.py      write_positions_log, write_events_log, format_summary, format_comparison, the experiment tables  (formatting only)
  comparison.py   across_runs(results per seed) -> each scheduler's figures over several runs; paired_tests -> t-tests
  experiments.py  weights / elevators / load / sky_lobby(traffics, ...) -> each setting's figures averaged over the seeds' runs;
                  breaking_point(line) -> the first load whose 95th percentile wait more than doubles
  charts.py       writes the interview SVG charts from the same experiment figures (F9)
  page_shots.py   the README's screenshots of the passed-over page, taken in headless Chrome (F13)
  animation.py    write_animation_page: each time step's picture of a run, embedded in animation_page.html
tests/            tests plug in at six places only (see Test points)
```

## The two seams that matter

**1. `simulate(rows, config, scheduler) -> SimulationResult`: the deep module.**
Every time-step rule lives behind this one function (the loop and assignment in `simulation.py`, how each elevator moves in `sweep.py`): the moves and stops (A3, A4), the sweep (C3), boarding in order of first call (B9), left behind and calling again (B3, B7, B10), the direction an idle elevator picks (C6), the end of the run (A5), and, when the building has a sky lobby, which elevators each ride is offered and changing there (G1-G4: the scheduler is simply handed the elevators that stop at both floors of the ride). The result holds the floor of every elevator at every time step, every event, and one record per passenger (first call, boarding, arrival, times left behind). Tests give it a handful of requests and check the result, so each rule is tested through the same small interface the command line uses. Keeping the rules behind one function means a rule change touches the simulation's own files, never the tests or the command line.

The no-peeking rule (A6) is enforced here by construction. `simulate` holds the full request list, but at time step t it passes the scheduler only the calls made at t, and the scheduler never sees the list.

**2. `Scheduler.assign(call, elevators, now) -> elevator index`: the swappable rule.**
The scheduler gets the call and a read-only view of each elevator: floor, direction, capacity, destinations of passengers on board, and calls assigned and still waiting. It returns which elevator gets the call. There are three adapters (Lowest Added Time, Nearest Car, Round Robin), so this seam is real rather than hypothetical. Round Robin keeps its own counter, so schedulers are objects with one method. Lowest Added Time estimates each elevator's remaining route by replaying the sweep on the view, once with the new call and once without, and adds the new passenger's own arrival to everyone else's delay times the fairness weight, and never chooses an elevator where the call would leave behind someone assigned to it earlier, unless every elevator would (C1, C5, C12). This estimate is private to `schedulers.py`, and it replays the route with `sweep.py`, the same movement rules the simulation uses, so the estimate follows the same rules as the run, except where it has to guess (assumption C9).

## The other modules (thin on purpose)

In `elevator/`:

- `inputs.py` turns raw rows into valid requests in time order (D8), plus a list of skipped rows with reasons (D2). `simulate` calls it, so it is tested through `simulate`.
- `traffic.py` generates morning (up from floor 1), evening (down to floor 1) and lunchtime (down to floor 1 in the first half, back up in the second) requests from a seed (D7), so a run can be repeated exactly.

In `elevator_tools/`:

- `reports.py`: the summary numbers (min, max, average, median, 95th percentile, left-behind count, per-elevator figures, slowest passengers) come with the `SimulationResult`; `format_summary` and the two log writers only format, and are checked by the command-line test.
- `comparison.py` works out each scheduler's figures over several runs (`compare --seeds`): average wait, time in the elevator and total, worst wait and total, shortest wait and total, median wait, times left behind, how often it was best; and a paired t-test of the first scheduler's average total against each other one's, run by run, with Student's t worked out in the standard library (D6). `reports.py` only formats them.
- `experiments.py` runs one setting at several values on the same generated traffics (seeds 1 to N) and averages each value's figures (F1, F2, F5, F6, F11), and finds each scheduler's breaking point (F7). The runs are independent, so it shares them out over the computer's cores (`concurrent.futures`); the order of the results never depends on it. `reports.py` formats its tables; both are checked through the command line, which compares each figure with running `simulate` on each seed's requests.
- `charts.py` draws the existing experiment figures as accessible SVG files for the README and interview (F9). It adds no plotting dependency and remains in `elevator_tools/`; the checked-in SVGs can be regenerated with `python -m elevator charts`.
- `animation.py` works out what each time step of a finished run looks like (elevators, waiting people, which way they are going and how many of them were left behind, counters, event lines, floors where a first call lights up, places where someone is left behind (a red flash) and the elevator their new call is given, each set's shared chart scale, and every passenger's trip for following them; display rules E1-E5, E8-E10, E12, E13) and embeds it in a page that only draws it (E6, E7). `run` writes one set with one building; `compare` writes a set per traffic pattern with a building per scheduler (E8), or with `--sky-lobby` the building without and with a sky lobby (E13). Tested through the command line: the tests read the step pictures out of the written page.
- `cli.py` only wires the other modules together with argparse (D1, D5); `python -m elevator` reaches it through the engine's `__main__.py`.

## Test points

Agreed with Fred on 2026-12-07: tests plug in at these places only, so the inside can be reorganised without rewriting tests. The fourth was added at the animation retro (Fred chose it the same day), after five drawing mistakes reached review untested. The fifth was added with #29; the sixth, chart generation through the CLI, was chosen by Fred on 2026-12-07 (#44).

1. `simulate`: raw rows and settings in; positions, events, passenger records, skipped rows and summary numbers out. Almost every test, including each scheduler's choices, goes here.
2. The command line: the brief's 3-row sample writes both logs and prints the summary; plus one test for each thing only the command line does (reading a messy or broken file, choosing the scheduler by name).
3. `traffic.generate`: same seed gives the same requests; each pattern has its shape.
4. The animation page in headless Chrome (`tests/test_animation_in_browser.py`), written through the command line: only what the browser does (playing, the follow line, no page errors), and the README's screenshots of it (`page_shots.write_page_shots`, F13). Skipped where Chrome is missing; GitHub's test machines have it. These tests are marked `browser` and get 120 seconds instead of 10. What is drawn on the canvas (shafts, labels, rings) is not tested: before review, a change to it is looked at in screenshots at the tests' window size (1440×900), at `?t=0` and at a busy step (on #68 one screenshot at a busy step missed a label hidden by an elevator standing at its floor at step 0, and a name covered by a halo at floor 1).
5. `elevator_tools.experiments.breaking_point` (added with #29; a session default, which the owner can overrule): the breaking-point rule (F7) on hand-made series. Through the command line it could only be checked on whatever series a run happens to give, never on the edge cases (exactly twice, a dip after the first break, no break).
6. `python -m elevator charts --out-dir DIR`: generated SVGs expose their titles and axes, and every point is checked against `experiment weights` / `experiment load` / `experiment elevators` (README 4.5's elevators graph) for the same one-seed runs: its value, its legend colour and its place on the axes (F9).

Slide 11 names files and functions of the engine (E14, #234). `tests/test_slides.py` reads those files' text to check that each function is where the slide says, taking what it shows: moving or renaming one turns that test red until the slide is corrected.

## Every file, in plain words

```text
elevator/               the rules engine: everything that decides what happens in the building
  model.py              the records the other files pass around: a request, a call, an event, one passenger's trip, the summary
  inputs.py             checks each input row and skips a bad one with its reason (a floor outside the building, the same floor twice)
  simulation.py         the clock: at each time step it hands that step's calls to the scheduler, moves every elevator, records what happened
  schedulers.py         decides which elevator gets each call: Lowest Added Time, Nearest Car or Round Robin
  sweep.py              how one elevator moves in one time step: where it goes next, when it stops, who gets on, who is left behind
  traffic.py            makes random morning, evening or lunchtime people from a seed: the same seed, the same people
  __main__.py           checks the Python version, then hands `python3 -m elevator` over to the command line
  __init__.py           one line
elevator_tools/         everything that uses the engine without changing its rules
  cli.py                the command line: reads the command and its options and calls the files above
  reports.py            turns results into text: the summary, the compare and experiment tables, positions.csv and events.csv
  comparison.py         each scheduler's figures over several runs (compare --seeds): average and worst wait and total, how often best, paired t-tests
  experiments.py        runs one setting at several values on the same runs, averages each value's figures, finds the breaking point
  charts.py             draws the experiment figures as the README's charts
  page_shots.py         takes the README's screenshots of the animation page (1.3) in headless Chrome
  animation.py          works out what every time step of a run looks like: elevators, waiting people, counters, events
  animation_page.html   the page that draws those time steps in the browser
  __init__.py           one line
```
