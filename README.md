# Elevator simulation

A discrete-time simulation of a **destination-dispatch** elevator system: each passenger gives their origin and destination when they call, is assigned one elevator straight away, and the building is simulated one time step at a time until everyone has arrived. Three schedulers can be compared on the same requests; the main one, **lowest added time**, gives the lowest waits and totals on every traffic pattern tried.

> [!NOTE]
> In short: for each call, lowest added time picks the elevator that adds the least time for the new passenger and for the people already assigned to it. Over 10 random days per traffic pattern, its trips take about twice as long as with a private elevator, against 2.5 to 2.7 times under nearest car and about 2.9 times under round robin; it is the fastest on all 30 days.

> [!TIP]
> **Watch it run:** [the three schedulers side by side](https://freddubar.github.io/elevator-simulation/), replaying the same morning, evening and lunchtime traffic in your browser, with nothing to install.

**Contents:** [What the brief asked](#what-the-brief-asked-and-where-its-answered) · [Assumptions](#assumptions-simplifications-and-trade-offs) · [How it works](#how-it-works) · [How the results are checked](#how-the-results-are-checked) · [How to run it](#how-to-run-it) · [Results](#results) · [Bonus](#bonus) · [Time spent](#time-spent) · [Next steps](#next-steps)

## What the brief asked, and where it's answered

Every point of the brief, ✅ where it is delivered and ❌ where it is not, with where to see it.

| | The brief asked for | Where to see it |
|---|---|---|
| ✅ | Destination dispatch: each passenger gives their origin and destination when they call, is assigned an elevator straight away, and cannot change their destination | [How it works](#how-it-works) |
| ✅ | Time in steps: one time step per floor travelled, and the simulation moves one time step at a time even when the requests skip ahead | [How it works](#how-it-works); `output/positions.csv` has a row for every time step |
| ✅ | Every passenger is served eventually: nobody waits forever to board or to arrive | [How the results are checked](#how-the-results-are-checked): everyone arrives in every random run; one limit under heavy overload in [Assumptions](#assumptions-simplifications-and-trade-offs) |
| ✅ | Total time per passenger (wait plus travel) kept low | [Results](#results): lowest added time has the lowest average total time in all 30 runs |
| ✅ | Each elevator's capacity and direction respected | [How it works](#how-it-works) and [How the results are checked](#how-the-results-are-checked) |
| ✅ | The number of elevators, the number of floors and the capacity can be set | [How to run it](#how-to-run-it): `--elevators`, `--floors`, `--capacity`; `Config` [from Python](#from-python) |
| ✅ | A scheduler of my choice that meets these goals | [How it works](#how-it-works): lowest added time |
| ✅ | A function that takes a list of requests (`time,id,source,dest`) | [From Python](#from-python): `simulate(rows)`; or a CSV file with `python3 -m elevator run` |
| ✅ | No looking ahead in the requests beyond the current time step | [How it works](#how-it-works); checked in every random run ([How the results are checked](#how-the-results-are-checked)) |
| ✅ | A log file of every elevator's position, one row per time step from 0 | `output/positions.csv` ([How to run it](#how-to-run-it)) |
| ✅ | Summary statistics: min, max and average wait and total times, plus anything else notable | The summary `run` prints ([How to run it](#how-to-run-it)): also the median, 95th and 99th percentiles, left-behind count, best possible average, each elevator's use and the slowest passengers |
| ✅ | Bonus: a round robin scheduler | [Other schedulers](#other-schedulers), compared in [Results](#results) |
| ✅ | Bonus: a nearest car scheduler | [Other schedulers](#other-schedulers), compared in [Results](#results) |
| ❌ | Bonus: a zone-based scheduler | Not built; in [Next steps](#next-steps) |
| ✅ | Bonus: express elevators that skip floors | [Express elevators and a sky lobby](#express-elevators-and-a-sky-lobby): with the same number of elevators, slower in every traffic pattern |
| ✅ | Bonus: fairness versus efficiency | [Fairness vs efficiency: the fairness weight](#fairness-vs-efficiency-the-fairness-weight) |
| ✅ | A public GitHub repository with the Python code | This repository |
| ✅ | A README with how to run it, the time spent, the assumptions and trade-offs, and what I'd improve | [How to run it](#how-to-run-it), [Time spent](#time-spent), [Assumptions](#assumptions-simplifications-and-trade-offs), [Next steps](#next-steps) |
| ✅ | Optional: visualizations or statistics for the presentation | [The animation](#the-animation) (live link at the top) and the charts in [Bonus](#bonus) |

[↑ Contents](#elevator-simulation)

## Assumptions, simplifications and trade-offs

Every rule the brief leaves open is written down in [docs/assumptions.md](docs/assumptions.md) (51 rules, each with who settled it and why), with terms in [GLOSSARY.md](GLOSSARY.md). The ones that shape the results most:

- **A stop costs one time step** (doors open, people off, people on, doors close), and the boarding stop counts as waiting (assumptions A4 and B5). Without it every scheduler would look alike.
- **Floors 1 to n; every elevator starts at floor 1** (in a building with a sky lobby, high elevators start at the sky lobby); moving one floor takes one time step.
- **Fixed assignment**: a waiting passenger is never moved to another elevator. If their elevator arrives full they are left behind and call again, and the new call can go to any elevator (assumptions B1 and B3).
- **Boarding order**: when not everyone fits, those who first called earliest board first; people get off before people get on.
- **Idle elevators stay where they are**, and head first toward whoever has waited longest (among callers at the same moment, the nearest).
- **Bad input rows** (unknown floor, same origin and destination, repeated id, not a whole number, missing value) are skipped and listed with their reason; rows out of time order are run in time order.
- **Lowest added time's estimate** replays each elevator's route with the simulation's own rules and counts capacity, but it cannot know which elevator a left-behind passenger's next call will get; it assumes the same one (assumption C9).

Known limits, also in the assumptions file:

- **Speed under heavy overload.** Lowest added time replays each elevator's whole remaining route for every call, so it slows sharply when far more people call than the elevators can carry: 600 people over 600 steps of morning rush take 30 to 40 seconds (round robin: under 1 second). Normal loads run in well under a second.
- **A passenger further along can be passed by a full elevator a few times** while newcomers on floors it reaches first fill it. Example: with one elevator of capacity 1, a passenger waiting at floor 5 from time 0 boards at 65 while newcomers at floor 3 keep boarding first. Everyone is still served once new callers stop.
- **No upper limit on a request's time.** The brief asks for one positions-log row per time step, so a request at time 1,000,000 makes a run of a million steps and a log of a million rows.

[↑ Contents](#elevator-simulation)

## How it works

Every time step: calls made at that step are assigned (no scheduler ever sees a later request), then each elevator either **moves** one floor, **stops** (doors open, people get off, people get on, doors close: one time step in all), or stays put when idle. Elevators **sweep**: they keep their direction while they have stops ahead, then turn. A passenger boards only an elevator heading their way, or an idle one. When an elevator is full, whoever doesn't fit is **left behind** and calls again at once; their wait still counts from their first call.

Wait time runs from the first call to the end of the stop where the passenger boards; travel time from then to the end of the stop where they arrive; total time is the sum. The brief's anchor: one elevator, a passenger from floor 1 to floor 5 at time 0 waits 1 and travels 5 (total 6).

The scheduler, **lowest added time**: for each elevator, replay its route with and without the new passenger, using the simulation's own movement rules, and pick the elevator where the new passenger's total time plus the delay to everyone already assigned is smallest (weighted 1:1 by default; `--weight` changes it, see [the fairness weight](#fairness-vs-efficiency-the-fairness-weight)). With `--call-history` it also counts a tenth of the delay the choice is expected to cause people who will call soon; see [With call history](#with-call-history). Two simpler schedulers, for comparison, are under [Other schedulers](#other-schedulers).

An example with 2 elevators. At step 1, Anna and Ben get into E1 at floor 1, both going to floor 13. At step 4, Cara calls from floor 6, going to floor 9. The scheduler tries her in each elevator and adds up what it would cost:

```mermaid
flowchart TD
    ask["Step 4: Cara calls at floor 6, going to floor 9"] --> tryE1 & tryE2
    tryE1["<b>Try E1</b><br/>at floor 3, going up<br/>Anna and Ben inside, going to floor 13"] --> e1run["E1 stops at floor 6 to pick Cara up<br/>and at floor 9 to let her off,<br/>then carries on to floor 13"]
    tryE2["<b>Try E2</b><br/>empty at floor 1"] --> e2run["E2 comes up to floor 6,<br/>picks Cara up and takes her to floor 9"]
    e1run --> e1sum["Cara arrives 8 steps after her call<br/>Anna and Ben each arrive 2 steps later<br/>because of the 2 extra stops: 4 steps<br/><b>Added time: 8 + 4 = 12</b>"]
    e2run --> e2sum["Cara arrives 10 steps after her call<br/>Nobody else is on board: 0 steps<br/><b>Added time: 10 + 0 = 10</b>"]
    e1sum & e2sum --> pick["10 is less than 12: <b>Cara gets E2</b>"]
```

Cara arrives 2 steps later than she would have in E1, but Anna and Ben each arrive 2 steps sooner: 38 steps for the three of them instead of 40. Nearest car would have sent E1, the closer elevator already heading her way.

Where the numbers come from: for each elevator, the scheduler runs a quick what-if (the "replay"), moving a copy of that elevator by the simulation's own rules until everyone in it has arrived, once with Cara and once without, and compares when each person arrives. It counts only people who have already called (here Anna, Ben and Cara) and never sees a later call, so a crowd calling a moment later can still make a choice look wrong afterwards; see [With call history](#with-call-history).

Code layout ([docs/design.md](docs/design.md)): two packages. `elevator/` is the rules engine: 814 lines of Python in all, kept within 820 by a test. To understand the simulation, read its six rule files: `model.py` (plain data), `inputs.py` (checking input rows), `sweep.py` (how one elevator moves in a step), `simulation.py` (the time-step loop), `schedulers.py` (the three schedulers) and `traffic.py` (generated traffic); besides them, `__main__.py` is two lines that hand the command line over and `__init__.py` is one line. `elevator_display/` holds everything that only displays results or summarises them beyond the result's own summary statistics: `cli.py` (the command line), `reports.py` (summary text, tables and logs), `comparison.py` (figures over several runs), `experiments.py` (settings over many runs), `charts.py` (presentation SVGs) and the animation pages. The engine imports nothing from it, apart from that two-line hand-over.

[↑ Contents](#elevator-simulation)

## How the results are checked

- **Hand-worked cases**: most tests give the simulation a few requests and compare every position, event and time with numbers worked out by hand from the rules (the brief's anchor above is one).
- **Always-true checks**: `tests/test_invariants.py` runs 150 random small buildings (1–4 elevators, capacity 1–4, up to 15 floors and 20 passengers), and again with a sky lobby each one with 3 elevators and 3 floors or more, under each scheduler and checks, after every run, rules that must always hold: everyone arrives; elevators move at most one floor per step and stay within the floors they stop at; no elevator carries more than its capacity; people board at their origin and get off at their destination (or change at the sky lobby) with the elevator there; once on board, a passenger only moves toward their destination; nobody is faster than a private elevator; the summary matches the passenger records and the events log; no scheduler sees a call before its time.
- **Tests that catch breaks**: each test that passed on its first run was checked by breaking the code on purpose and seeing the test fail.
- **On every change**: GitHub runs all 203 tests on every push and pull request.

[↑ Contents](#elevator-simulation)

## How to run it

Python 3.11 or later; the simulation uses the standard library only. Check with `python3 --version`; if it is older (macOS ships 3.9), install a newer one (for example `brew install python@3.11`) and use `python3.11` in place of `python3` below.

```sh
git clone https://github.com/freddubar/elevator-simulation.git
cd elevator-simulation
python3 -m elevator run examples/brief_sample.csv
```

`examples/brief_sample.csv` holds the brief's three requests (`time,id,source,dest`). The run prints the summary and writes the two logs and an animation page to `output/`:

```text
Scheduler: lowest-added-time
Passengers: 3
Wait time:  min 1, max 20, average 7.33, median 1, 95th percentile 20, 99th percentile 20
Total time: min 38, max 52, average 43.33, median 40, 95th percentile 52, 99th percentile 52
Left behind: 0 times
Best possible average total: 37.00 (each passenger with their own elevator); this run: 1.17x
Elevators:
  E1: carried 1, idle 0.0% of the time
  E2: carried 1, idle 26.9% of the time
  E3: carried 1, idle 23.1% of the time
Slowest passengers:
  passenger1: total 52
  passenger3: total 40
  passenger2: total 38
Positions log: output/positions.csv
Events log:    output/events.csv
Animation:     output/animation.html
```

- `output/positions.csv`: one row per time step from 0, with every elevator's floor (`time,E1,E2,E3`), as the brief asks.
- `output/events.csv`: one row per thing that happened to a passenger (`assigned`, `boarded`, `left_behind`, `arrived`), so any passenger's trip can be checked by hand.
- `output/animation.html`: the run replayed as an animation; double-click it to open it in a browser (it works offline).

Options for `run`:

| Option | Default | |
|---|---|---|
| `--elevators N` | 3 | number of elevators |
| `--floors N` | 60 | floors 1 to N; floor 1 is the ground floor |
| `--capacity N` | 10 | most passengers in one elevator |
| `--scheduler NAME` | `lowest-added-time` | or `nearest-car`, `round-robin` |
| `--weight W` | 1 | lowest added time only: how much the delay to people already assigned counts (0 = not at all, 2 = twice) |
| `--call-history` | off | lowest added time and nearest car: also count a tenth of the next callers' delay ([With call history](#with-call-history)) |
| `--out-dir DIR` | `output` | where the two logs and the animation page go |

### Compare the schedulers

```sh
python3 -m elevator compare                          # morning, evening and lunchtime traffic
python3 -m elevator compare --pattern morning --passengers 500 --seed 2
python3 -m elevator compare examples/brief_sample.csv  # or any CSV file
python3 -m elevator compare --seeds 10                 # 10 random traffics per pattern, summarised
python3 -m elevator compare --seeds 10 --weight 0      # lowest added time ignoring the delay to others
python3 -m elevator compare --seeds 10 --call-history   # lowest added time and nearest car with call history on
python3 -m elevator compare --sky-lobby 30 --elevators 6   # lowest added time without and with a sky lobby; writes output/sky-lobby.html
```

Each table runs all three schedulers on exactly the same requests. `compare` also writes `output/compare.html`: the three schedulers side by side on one clock, with a switch between the traffic patterns (none with `--seeds`). Generated traffic is repeatable: the same seed always gives the same requests. "vs best" says how many times longer an average trip takes than the best possible one, where every passenger has their own elevator waiting at their floor; [Results](#results) explains it with an example.

### Experiments

```sh
python3 -m elevator experiment weights                 # lowest added time at weights 0 to 8, about 10 seconds
python3 -m elevator experiment elevators               # every scheduler with 1 to 6 elevators, about 14 seconds
python3 -m elevator experiment load                    # every scheduler with 100 to 600 passengers, about 25 seconds
python3 -m elevator experiment sky-lobby               # lowest added time with 3 and 6 elevators, without and with a sky lobby, about 5 seconds
python3 -m elevator experiment call-history            # lowest added time and nearest car with the next callers' delay at 0 to 1, about 30 seconds
python3 -m elevator experiment load --loads 50,100,150 --elevators 2 --pattern morning
```

Runs each setting on the same 10 random traffics per pattern (`--seeds`, `--pattern`, `--passengers`, `--duration` and the building options change them), and prints a table per pattern with each figure averaged over the runs. The runs are shared out over the computer's cores.

### Interview charts

```sh
python3 -m elevator charts                         # writes four SVGs under docs/figures/
python3 -m elevator charts --seeds 20               # average across 20 reproducible seeds
python3 -m elevator charts --out-dir /tmp/my-charts # choose another output directory
```

The fairness weight chart shows average total time and the mean of each run's 95th percentile wait at each weight from 0 to 8, one line per traffic pattern. The morning, evening and lunchtime load charts show P50, P95 and P99 wait as passenger counts rise, with one line per scheduler, 3 elevators on the left and 5 elevators on the right (`python -m elevator experiment load --elevators 5`), each row's two panels on the same scale. Percentile values are the **average of per-run percentiles**, not percentiles pooled across passengers. The code that draws them uses only the standard library; they are linked below so they display in the repo.

### From Python

```python
from elevator.simulation import Config, simulate

result = simulate([(0, "passenger1", 1, 51), (0, "passenger2", 1, 37), (10, "passenger3", 20, 1)])
print(result.summary.total_average)     # 43.33...
print(result.positions[:3])             # [(1, 1, 1), (1, 1, 1), (2, 2, 1)]

rows = [{"time": 0, "id": "anna", "source": 1, "dest": 20}, {"time": 3, "id": "ben", "source": 12, "dest": 2}]
result = simulate(rows, Config(elevators=4, floors=30, capacity=8), "nearest-car")
print(result.passengers["ben"].total)    # 23
```

Rows can be tuples or dicts with the brief's columns. The result holds the elevator names, the positions, the events, one record per passenger, the summary and the skipped rows.

### Tests

```sh
python3 -m pip install ".[test]"
python3 -m pytest          # 203 tests, under a minute (the Chrome ones are skipped without Chrome)
```

[↑ Contents](#elevator-simulation)

## Results

`python3 -m elevator compare --seeds 10`: 10 random traffics per pattern (300 passengers over 1,800 time steps each, 3 elevators, 60 floors, capacity 10). Average total time over the 10 runs, the lowest and highest run, and how it compares with the best possible:

| Traffic | Scheduler | Avg total | Lowest run | Highest run | vs best | Avg 95th pct total | Best in |
|---|---|---|---|---|---|---|---|
| Morning | **lowest added time** | **58.69** | 57.00 | 61.61 | **1.95x** | **104.5** | **10 of 10** |
| | nearest car | 82.02 | 77.86 | 89.65 | 2.73x | 162.6 | 0 of 10 |
| | round robin | 86.48 | 83.59 | 90.87 | 2.88x | 151.9 | 0 of 10 |
| Evening | **lowest added time** | **60.95** | 57.01 | 64.07 | **2.07x** | **123.1** | **10 of 10** |
| | nearest car | 72.75 | 70.19 | 79.38 | 2.46x | 159.3 | 0 of 10 |
| | round robin | 85.92 | 82.71 | 91.26 | 2.91x | 150.3 | 0 of 10 |
| Lunchtime | **lowest added time** | **59.84** | 57.06 | 63.26 | **1.99x** | **111.9** | **10 of 10** |
| | nearest car | 78.23 | 66.45 | 86.83 | 2.60x | 164.2 | 0 of 10 |
| | round robin | 87.22 | 83.27 | 91.50 | 2.89x | 150.2 | 0 of 10 |

What "vs best" means: each scheduler's average total time divided by the best possible average total, so it says how many times longer a trip takes than it would at best. At best, a passenger has a private elevator already waiting at their floor, and their trip takes the floors they travel plus 2 steps, one to get on and one to get off: from floor 1 to floor 13, 12 + 2 = 14 steps. Averaged over the passengers, the best possible average total is 30.04 for morning, 29.51 for evening and 30.14 for lunchtime traffic. So lowest added time's 1.95x in the morning is 58.69 ÷ 30.04: a morning trip takes about twice as long as with a private elevator, and under round robin (2.88x) nearly three times as long. No scheduler can reach 1.00x, since 3 elevators cannot give each of 300 passengers their own; how close one could really get is in [Next steps](#next-steps).

Reading:

- Lowest added time has the lowest average in all 30 runs. Even its highest run beats the other schedulers' lowest run on every pattern, so the lead is not the luck of one traffic.
- Compared with a private elevator (the "vs best" column), the average trip takes about twice as long under lowest added time, 2.5 to 2.7 times as long under nearest car, and about 2.9 times as long under round robin.
- A trip under lowest added time is on average 12 to 23 steps shorter than under nearest car, and 25 to 28 steps shorter than under round robin.
- Its 95th percentile total time is the lowest too, so the gain is not bought by making a few people take much longer.
- Nearest car looks only at distance, not at how many stops an elevator already has, so a close but busy elevator can still be the slowest choice for everyone.
- Round robin ignores where elevators are, so its average is worst, but it shares passengers out evenly and its worst cases are similar to nearest car's.
- **More random days give the same answer** (a small Monte Carlo check): over 50 random traffics per pattern instead of 10 (`python3 -m elevator compare --seeds 50`), the ranking is the same, lowest added time is best in all 150 runs, and every average total time is within 1.3% of the figure in the table.

[↑ Contents](#elevator-simulation)

## Bonus

### Other schedulers

Two simpler schedulers, run on exactly the same requests and compared with lowest added time in [Results](#results):

- **Nearest car**: the closest elevator that is idle or already heading toward the passenger in their direction.
- **Round robin**: E1, E2, E3, E1, ...

### Fairness vs efficiency: the fairness weight

The brief's bonus asks about the trade-off between “fairness” and “efficiency”. Here, efficiency is a low average total time (most passengers arrive quickly), and fairness is a low 95th percentile wait (only 1 passenger in 20 waits longer).

Lowest added time makes that trade-off at every call. For each elevator it works out

```
added time = the new passenger's own time + weight × the delay to the people already in that elevator
```

and gives the call to the elevator with the lowest added time. Weight 0 ignores the delay to others; 1 (the default) counts it as much as the new passenger's own time; 8 counts it eight times.

This is a choice made one call at a time, not an optimisation of the day: the scheduler never sees the average total time or the 95th percentile wait. At weight 1, the added time is the scheduler's estimate of how much the call adds to everyone's total time, counting only people who have already called (not people who call later), so it is the efficiency goal applied one call at a time. Fairness is not in the formula; the weight only decides whom to favour: below 1 the new passenger, above 1 the people already assigned. The experiment below tries 7 weights and measures both goals at each.

Example: in E1 the new passenger would arrive in 20 time steps, but E1's extra stops would delay the people already in it by 12 time steps in all; in E2 they would arrive in 30, and E2 has nobody to delay.

| Weight | E1 | E2 | The call goes to |
|---|---|---|---|
| 0 | 20 + 0 × 12 = 20 | 30 + 0 × 0 = 30 | E1 |
| 0.5 | 20 + 0.5 × 12 = 26 | 30 + 0.5 × 0 = 30 | E1 |
| 1 (default) | 20 + 1 × 12 = 32 | 30 + 1 × 0 = 30 | E2 |

The experiment: `python3 -m elevator experiment weights` runs lowest added time at weights 0, 0.25, 0.5, 1, 2, 4 and 8 on the same 10 random traffics per traffic pattern (300 passengers over 1,800 time steps, 3 elevators, 60 floors, capacity 10). Each figure is the average over the 10 runs. `python3 -m elevator charts` draws the chart from the same runs.

![Average total time and 95th percentile wait at each fairness weight, one line per traffic pattern](docs/figures/weight-tradeoff.svg)

- **A middle weight is best on both.** On all three traffic patterns, the lowest average total time and the lowest 95th percentile wait are both at a weight from 0.25 to 2, and in that range the average total time moves by less than 2 time steps.
- **Ignoring the delay to others makes the long waits longer in evening and lunchtime traffic.** At weight 0 the evening 95th percentile wait is 91 time steps, against 74 at weight 1.
- **Counting it too heavily slows everyone.** At weight 8 the morning average total time is 68 time steps, against 59 at weight 1.
- **So 1 stays the default:** its average total time is within 1.2 time steps of the best on every pattern.

### With call history

Lowest added time and nearest car can also plan for the calls to come. It is off by default, so [Results](#results) compare each scheduler on its own; `--call-history` switches it on. With it, each choice also counts a tenth of the **next callers' delay**: the extra waiting that taking the call is expected to cause people who will call while that elevator is busy with it, learned only from where people called in the last 300 time steps (rule C10). Lowest added time adds it to its added time, nearest car to its distance. Round robin cannot use it: it hands out calls in turn without looking at the elevators, so a round robin that looked at where people call would be a different scheduler.

Example: E1 stands idle at floor 1; E2 is at floor 20 going up, letting someone off at floor 22. At step 300 Pia calls from floor 12, going down to floor 2. On her own she is faster in E1: 23 steps against 25. But 30 people called from floor 1 in the last 300 steps, one every 10. Sending E1 keeps it busy 23 steps, and the first elevator able to reach floor 1 gets there 24 steps later: about 2.3 callers (30 ÷ 300 × 23) each waiting about 12 steps more (24 ÷ 2), 27.6 steps in all, plus a little for her own floor. A tenth of that makes E1 25.8 against E2's 25, so Pia gets E2, and E1 stays free for floor 1.

Why a tenth: for lowest added time, counted in full it makes every pattern slower (evening: 69.02 against 61.20 without it), because it overcounts. The tenth was picked for lowest added time on the 10 traffics per pattern used everywhere else in this README (seeds 1 to 10) and then checked on 10 traffics never used to pick it (seeds 21 to 30; seeds 11 to 20 were looked at while picking it); nearest car uses the same tenth. `python3 -m elevator experiment call-history` runs both schedulers on both sets; the check traffics, each scheduler without and with call history:

| Traffic | Scheduler | Avg total, without | Avg total, with call history | 95th pct wait, without | 95th pct wait, with call history | Faster with it |
|---|---|---:|---:|---:|---:|---|
| Morning | lowest added time | 60.45 | 59.88 | 59.5 | 58.0 | 7 of 10 |
| | nearest car | 82.90 | 82.45 | 119.1 | 119.2 | 5 of 10 |
| Evening | lowest added time | 61.20 | 57.86 | 73.4 | 66.2 | 10 of 10 |
| | nearest car | 71.93 | 71.23 | 114.3 | 111.8 | 7 of 10 |
| Lunchtime | lowest added time | 61.63 | 58.93 | 68.8 | 61.6 | 9 of 10 |
| | nearest car | 78.13 | 76.47 | 117.5 | 117.2 | 8 of 10 |

- **For lowest added time it holds on traffics it was never tuned on.** At 0.1 the average total time is lower on every pattern, by 0.6 steps in the morning, 2.7 at lunchtime and 3.3 in the evening, and the 95th percentile wait is lower too.
- **For nearest car it helps a little, and not on every traffic.** Its average total time is lower on every pattern, by 0.5 steps in the morning, 0.7 in the evening and 1.7 at lunchtime, but it is faster on only 5 to 8 of the 10 traffics, and its 95th percentile wait moves by at most 2.5 steps.
- **It changes only close choices.** When two elevators are almost equally good for the new passenger, the one whose extra trip leaves busy floors less uncovered gets the call. A lone idle elevator at floor 1 is almost never kept back from someone far upstairs, because they would wait much longer for any other.
- **Too much is worse than none.** At 0.15 the morning is slower than without it (61.43 against 60.45, faster on only 2 of 10 traffics). The right share depends on the building, so another building would need its own check.
- **It costs under overload.** At 600 passengers it makes the long waits longer: in the morning, lowest added time's 95th percentile wait is 251 time steps against 229 without it, and nearest car's 850 against 656, on the same 10 traffics (`python3 -m elevator experiment call-history --passengers 600`).
- **With a sky lobby and 3 elevators, it slows lowest added time down in every pattern** (`python3 -m elevator experiment call-history --sky-lobby 30`): it does not know which floors each elevator stops at. With 6 elevators (`--elevators 6`) it helps both schedulers a little.

<details>
<summary>Lowest added time at each share tried, on the same check traffics</summary>

| Traffic | Next callers' delay counted | Avg total | 95th pct wait | Faster than without it |
|---|---|---|---|---|
| Morning | 0 (call history off) | 60.45 | 59.5 | |
| | 0.05 | 59.87 | 56.8 | 7 of 10 |
| | **0.1 (call history on)** | **59.88** | **58.0** | **7 of 10** |
| | 0.15 | 61.43 | 64.5 | 2 of 10 |
| Evening | 0 (call history off) | 61.20 | 73.4 | |
| | 0.05 | 58.57 | 67.5 | 9 of 10 |
| | **0.1 (call history on)** | **57.86** | **66.2** | **10 of 10** |
| | 0.15 | 59.12 | 71.9 | 8 of 10 |
| Lunchtime | 0 (call history off) | 61.63 | 68.8 | |
| | 0.05 | 59.13 | 62.1 | 10 of 10 |
| | **0.1 (call history on)** | **58.93** | **61.6** | **9 of 10** |
| | 0.15 | 60.23 | 67.3 | 6 of 10 |

</details>

### Elevators needed

`python3 -m elevator experiment elevators`: every scheduler with 1 to 6 elevators on the same 10 traffics per pattern (300 passengers over 1,800 time steps, 60 floors, capacity 10).

<details>
<summary>Average total time over the 10 runs, with 1 to 6 elevators</summary>

<table>
<thead>
<tr><th rowspan="2">Elevators</th><th colspan="3">Morning</th><th colspan="3">Evening</th><th colspan="3">Lunchtime</th></tr>
<tr><th>Lowest added time</th><th>Nearest car</th><th>Round robin</th><th>Lowest added time</th><th>Nearest car</th><th>Round robin</th><th>Lowest added time</th><th>Nearest car</th><th>Round robin</th></tr>
</thead>
<tbody>
<tr><td align="right">1</td><td align="right">584.38</td><td align="right">584.38</td><td align="right">584.38</td><td align="right">483.99</td><td align="right">483.99</td><td align="right">483.99</td><td align="right">367.55</td><td align="right">367.55</td><td align="right">367.55</td></tr>
<tr><td align="right">2</td><td align="right">78.10</td><td align="right">107.03</td><td align="right">97.71</td><td align="right">76.09</td><td align="right">96.73</td><td align="right">99.82</td><td align="right">76.46</td><td align="right">104.52</td><td align="right">98.92</td></tr>
<tr><td align="right"><b>3 (default)</b></td><td align="right">58.69</td><td align="right">82.02</td><td align="right">86.48</td><td align="right">60.95</td><td align="right">72.75</td><td align="right">85.92</td><td align="right">59.84</td><td align="right">78.23</td><td align="right">87.22</td></tr>
<tr><td align="right">4</td><td align="right">54.60</td><td align="right">73.76</td><td align="right">82.86</td><td align="right">53.41</td><td align="right">63.37</td><td align="right">81.58</td><td align="right">54.92</td><td align="right">68.53</td><td align="right">82.23</td></tr>
<tr><td align="right">5</td><td align="right">53.40</td><td align="right">66.11</td><td align="right">78.85</td><td align="right">50.99</td><td align="right">58.92</td><td align="right">77.00</td><td align="right">52.31</td><td align="right">61.96</td><td align="right">79.48</td></tr>
<tr><td align="right">6</td><td align="right">52.60</td><td align="right">60.56</td><td align="right">75.22</td><td align="right">49.87</td><td align="right">55.95</td><td align="right">73.56</td><td align="right">51.76</td><td align="right">58.63</td><td align="right">75.70</td></tr>
</tbody>
</table>

</details>

Reading:

- In morning traffic, lowest added time with 3 elevators (58.69) beats nearest car with 5 (66.11) and round robin with 5 (78.85), and both of them even with 6 (60.56 and 75.22): the same service with at least three elevators fewer.
- In every pattern, lowest added time with 3 elevators beats nearest car with 4 and round robin with 6. In evening traffic nearest car with 5 elevators overtakes it; at lunchtime it takes 6 (58.63).
- With 1 elevator every scheduler gives the same result (every call must go to it), and 300 people are far too many for it. The step from 1 to 2 elevators is the biggest gain; beyond 3, each extra elevator helps lowest added time less and less (morning: 58.69, 54.60, 53.40, 52.60).

### Breaking point

![Morning traffic wait percentiles by passenger load and scheduler, with 3 and 5 elevators](docs/figures/wait-by-load-morning.svg)

![Evening traffic wait percentiles by passenger load and scheduler, with 3 and 5 elevators](docs/figures/wait-by-load-evening.svg)

![Lunchtime traffic wait percentiles by passenger load and scheduler, with 3 and 5 elevators](docs/figures/wait-by-load-lunchtime.svg)

`python3 -m elevator experiment load`: every scheduler with 100 to 600 passengers over the same 1,800 time steps, 10 traffics per load and pattern, 60 floors, capacity 10; `--elevators 5` gives the right-hand panels.

The breaking point is where the lines bend sharply upward: more people call than the elevators can carry, and the long waits run away.

- **3 elevators bend, 5 do not.** With 3 elevators (left), the 95th percentile wait bends upward from about 400 passengers under nearest car, and from about 500 under round robin and, in morning and lunchtime traffic, lowest added time (morning: 93 time steps at 500 passengers, 229 at 600). With 5 elevators (right), every scheduler's 95th percentile wait stays under 150 time steps up to 600 passengers, and lowest added time's between 49 and 59.
- **Lowest added time bends least.** It has the lowest 95th percentile wait at every load in every pattern, and in evening traffic it barely bends even with 3 elevators (58 with 100 passengers, 97 with 600).
- **Nearest car bends first**: it looks only at distance, not at how many calls an elevator already has.
- The loads stop at 600 because lowest added time slows sharply beyond that (one of the known limits under [Assumptions](#assumptions-simplifications-and-trade-offs)); at 600 a run takes about 1 second.

<details>
<summary>95th percentile wait with 3 elevators, the left-hand panels' figures (the command also prints the median and 99th percentile)</summary>

<table>
<thead>
<tr><th rowspan="2">Passengers</th><th colspan="3">Morning</th><th colspan="3">Evening</th><th colspan="3">Lunchtime</th></tr>
<tr><th>Lowest added time</th><th>Nearest car</th><th>Round robin</th><th>Lowest added time</th><th>Nearest car</th><th>Round robin</th><th>Lowest added time</th><th>Nearest car</th><th>Round robin</th></tr>
</thead>
<tbody>
<tr><td align="right">100</td><td align="right">52.4</td><td align="right">87.2</td><td align="right">86.7</td><td align="right">58.3</td><td align="right">77.3</td><td align="right">87.4</td><td align="right">55.2</td><td align="right">89.9</td><td align="right">87.0</td></tr>
<tr><td align="right">200</td><td align="right">53.6</td><td align="right">112.2</td><td align="right">104.4</td><td align="right">66.8</td><td align="right">103.9</td><td align="right">102.7</td><td align="right">60.6</td><td align="right">108.9</td><td align="right">105.5</td></tr>
<tr><td align="right">300</td><td align="right">58.2</td><td align="right">118.7</td><td align="right">111.3</td><td align="right">73.7</td><td align="right">114.7</td><td align="right">109.8</td><td align="right">63.3</td><td align="right">117.7</td><td align="right">109.2</td></tr>
<tr><td align="right">400</td><td align="right">75.3</td><td align="right">163.1</td><td align="right">116.1</td><td align="right">82.1</td><td align="right">132.9</td><td align="right">117.8</td><td align="right">72.4</td><td align="right">134.1</td><td align="right">114.9</td></tr>
<tr><td align="right">500</td><td align="right">93.0</td><td align="right">330.2</td><td align="right">131.2</td><td align="right">86.3</td><td align="right">240.7</td><td align="right">158.8</td><td align="right">92.6</td><td align="right">257.1</td><td align="right">133.2</td></tr>
<tr><td align="right">600</td><td align="right">228.7</td><td align="right">655.7</td><td align="right">278.5</td><td align="right">96.6</td><td align="right">628.2</td><td align="right">679.0</td><td align="right">152.7</td><td align="right">485.3</td><td align="right">287.0</td></tr>
</tbody>
</table>

</details>

### Express elevators and a sky lobby

`python3 -m elevator experiment sky-lobby`: the same 60-floor building with a sky lobby at floor 30. Express elevators stop only at floors 1 and 30, low elevators at floors 1 to 30, high elevators at floors 30 to 60, a third of the elevators each. Someone going from floor 1 to floor 45 rides to floor 30 and changes there, and the time standing at floor 30 counts as waiting. Lowest added time on the same 10 traffics per pattern (300 passengers over 1,800 time steps, capacity 10), averaged over the runs:

| Traffic | Elevators | Average total, without | Average total, with sky lobby | 95th percentile wait, without | 95th percentile wait, with sky lobby |
|---|---:|---:|---:|---:|---:|
| Morning | 3 | 58.69 | 74.46 | 58.2 | 82.5 |
| Morning | 6 | 52.60 | 56.59 | 49.7 | 53.2 |
| Evening | 3 | 60.95 | 76.45 | 73.7 | 86.9 |
| Evening | 6 | 49.87 | 56.36 | 54.9 | 56.9 |
| Lunchtime | 3 | 59.84 | 75.30 | 63.3 | 83.3 |
| Lunchtime | 6 | 51.76 | 56.68 | 51.6 | 54.4 |

Reading:

- With the same number of elevators, the sky lobby is slower in every pattern. With 3 elevators (one of each kind) the average total time is about a quarter higher (morning: 58.69 without, 74.46 with).
- With 6 elevators the gap shrinks to 8–13% (morning: 52.60 without, 56.59 with; evening: 49.87 and 56.36), and in the 95th percentile wait to 4–7%.
- Two costs come with it: a second wait at floor 30 for everyone going above it, and fewer elevators to choose from for each call. What it buys a real tower, more usable office space on each floor ([Wikipedia: Sky lobby](https://en.wikipedia.org/wiki/Sky_lobby)), is outside a simulation that measures only time.
- It also gives every floor the same time, so the express elevators' long run without stops gains nothing over many short ones; see [Other improvements](#other-improvements).

Watch it: [the two 6-elevator buildings side by side](https://freddubar.github.io/elevator-simulation/sky-lobby/), with the same people on one clock, morning, evening and lunchtime.

### The animation

Every `run` also writes `output/animation.html`, and every `compare` writes `output/compare.html`: double-click either to replay it in a browser, offline. Each building shows its elevators moving (the number inside is how many people are on board; the ring fills as it fills up), people waiting as dots by the door of the elevator they were given, a flash where someone calls, the counters, the latest events and a "People waiting" chart. On the compare page the three schedulers replay the same people side by side; type a passenger id in "Follow:" (or click a line in the latest events) to follow one trip under each scheduler. Adding `?t=500` to the page's address opens it paused at step 500, and `?follow=p102` follows p102.

[↑ Contents](#elevator-simulation)

## Time spent

About 5¾ hours of my own time over 7 to 9 December 2026 (about 2½ hours on the 7th, 3 on the 8th and a few minutes on the 9th), reading and answering the questions behind every rule, design decision and line of wording.

I built it with an AI coding assistant (Claude Code): I settled every rule and design decision, and the assistant wrote the code and tests under my direction, with every change reviewed before it was merged. The assistant's own work (building, testing and reviewing, between my answers) took about 2 more hours, about 2 more for the animation, and more for the work since, not measured.

[↑ Contents](#elevator-simulation)

## Next steps

### First: find out how much better it could get

Lowest added time's average total is about twice the best possible ([Results](#results)), but that best possible gives every passenger a private elevator, which no building with 3 elevators for 300 people can match. So the table does not say how much better any scheduler could do.

Where the time goes today: under lowest added time, the ride itself takes only a few steps longer than in a private elevator. Almost all of the gap is waiting for an elevator to come back from somewhere else, so that is what a better scheduler has to cut.

**The perfect run.** To know how much is left to win, plan the same day knowing the future: every call of the day known before the first one is made. The brief forbids this for a real scheduler, so it is only a yardstick: the best any scheduler could reach on that day. The gap between it and lowest added time is what is left to win.

Finding that plan is a well-known hard problem, the **dial-a-ride problem** (the one a shared shuttle service solves), a harder cousin of the travelling salesman problem: each passenger is picked up after their call and before being dropped off, each elevator carries at most 10, and the aim is the lowest total time for everyone. Trying every plan is impossible: just choosing an elevator for each of 300 passengers gives 3^300 plans, a number with 144 digits. Working backwards from the last passenger does not work either: the best elevator for them depends on where every elevator is and who is on board when they call, which depends on every earlier choice. Two standard methods, used together:

<details>
<summary>How to find that plan: an exact solver for small days, and destroy and repair for full days</summary>

- **An exact solver, for small days.** The problem is written as equations (each passenger rides one elevator, boards after their call and before getting off; no elevator holds more than its capacity) and handed to an optimisation solver: a ready-made program that takes equations like these and one number to make as small as possible (here everyone's total time), and searches for the plan that does it. It avoids trying every plan by ruling out whole families of plans at once ("any plan that sends these two passengers in the same elevator is already worse than one found"). It returns the proven best plan when the day is small enough. The largest standard dial-a-ride problem solved this way has 96 passengers and 8 vehicles (Gschwind and Irnich, as reported in [this 2022 paper](https://arxiv.org/pdf/2208.00805v1)), and a 2025 method solved a real-world variant with 849 trips ([Karimi and others](https://ideas.repec.org/a/taf/tjorxx/v76y2025i6p1125-1139.html)); both aim at the shortest routes, while ours aims at everyone's lowest total time, which is usually harder, so whether a full day of 300 passengers is within reach has to be tried. When it is not, the solver still returns a proven lower limit ("no plan can do better than 51", say), far closer than the private-elevator floor of 30.
- **Destroy and repair (large neighbourhood search), for full days.** Start from lowest added time's own plan for the day, then repeat in rounds:
  1. **Destroy**: take a group of passengers out of the plan, 10 to 20% of them, for example the 40 who call between steps 600 and 700, or the 40 going to floors 30 to 40. The other 260 keep their elevator.
  2. **Repair**: put the 40 back one at a time, each into the elevator where they add the least to everyone's total time. This is how lowest added time places each call; the dial-a-ride literature calls it cheapest insertion. Because the 40 are placed again together, they can end up grouped differently: 5 people going to floors 31 to 33, spread over three elevators, can end up sharing one, so that elevator makes one stop instead of three. Moving one passenger at a time would never find this, because each of them moved alone makes things worse.
  3. **Keep or undo**: keep the new plan if its average total time is lower, otherwise go back to the old one. Now and then keep a slightly worse plan, so the search does not get stuck on one that no round improves.

  Trying a passenger in an elevator replays only that elevator's stops, as lowest added time already does, not the whole building, so a round is quick. The search stops when thousands of rounds in a row bring nothing. It finds a very good plan, not a proven best one; on small days it is checked against the solver's proven best.

The true best lies between the solver's lower limit and the best plan found, and the narrower that range, the surer the answer to "how much is left to win".

The perfect run can keep the simulation's movement rules (elevators keep their direction while they have stops ahead), so it measures only how well calls are assigned; or it can drop them and let each elevator take its stops in any order. The first says how much a better scheduler could win; the second, how much more new movement rules could add, such as sending elevators back to floor 1 or waiting at a floor.

</details>

### Then: the changes most likely to close the gap

Each one run on the same days as lowest added time, tuned on days 1 to 10, checked on days 11 to 30 that were never used for tuning, and kept only if it beats lowest added time there:

- **Keep the elevators spread out**: elevators bunch up like buses on a route, leaving long gaps with none nearby. When E2 and E3 are both near floor 30, give the next call to the one that keeps them apart.
- **A zone-based scheduler**: split the building into bands of floors, each elevator serving one band and floor 1, and compare it with lowest added time in the morning rush. Each round trip is shorter, so each elevator is back at floor 1 sooner.
- **Rush mode**: when the calls show a rush has started (most from floor 1, or most to floor 1), switch to rules made for it, such as sending each elevator that empties straight back to floor 1.
- **Idle positioning**: learn from past calls where people usually call from, and send idle elevators to wait there. At these loads the elevators are rarely idle, so this helps less than it sounds.
- **Reassignment before pickup**: lower waits, but people walking to one door would be sent to another; worth measuring against fixed assignment.

### Other improvements

- **Try it in the browser**: a page where you change the number of elevators, the capacity or the fairness weight and watch the waits move.
- **Test my own guesses (a fuller Monte Carlo)**: run hundreds of random days where the things I chose also vary, such as the share of trips to or from floor 1 and the number of people, and check that lowest added time still wins.
- **A faster estimate** for lowest added time (jump between stops with a cheaper queue estimate), so heavy overload runs as fast as normal loads.
- **Keep room** for someone further along who called earlier, so nobody can be passed over repeatedly.
- **Starting and stopping take time**: today every floor takes one time step, whether the elevator is speeding up, slowing down or passing at full speed (the brief's rule). A real elevator covers a floor faster at full speed than when it starts or stops, so a long run without stops gains the most, and that is the express elevators' run from floor 1 to floor 30. This simulation ignores it, and modelling it could change the [sky lobby result](#express-elevators-and-a-sky-lobby).
