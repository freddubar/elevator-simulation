# Elevator simulation

A discrete-time simulation of a **destination-dispatch** elevator system: each passenger gives their origin and destination when they call, is assigned one elevator straight away, and the building is simulated one time step at a time until everyone has arrived. Three schedulers can be compared on the same requests; the main one, **Lowest Added Time**, gives the lowest average waits and totals on every traffic pattern tried in a 60-floor building with 3 elevators.

**The result:** on the same passengers, in a 60-floor building with 3 elevators and 300 passengers, Lowest Added Time's average wait was 27 to 30 time steps, against 42 to 50 under Nearest Car and about 55 under Round Robin, and its average total time, wait plus travel, 16–28% shorter than Nearest Car's. It had the shortest average total in every one of the 30 runs ([Results](#4-results)).

**Watch it run:** [the three schedulers side by side](https://freddubar.github.io/elevator-simulation/), replaying the same morning, evening and lunchtime traffic in your browser, with nothing to install.

**Run it** (Python 3.11 or later, nothing else to install; more in [How to run it](#3-how-to-run-it)):

```sh
git clone https://github.com/freddubar/elevator-simulation.git
cd elevator-simulation
python3 -m elevator run examples/brief_sample.csv   # the brief's three requests: a summary, and output/positions.csv
python3 -m elevator compare                         # the three schedulers on the same people
```

**Contents**

1. [How it works](#1-how-it-works)
2. [Assumptions, simplifications and trade-offs](#2-assumptions-simplifications-and-trade-offs)
3. [How to run it](#3-how-to-run-it)
4. [Results](#4-results)
5. [How the results are checked](#5-how-the-results-are-checked)
6. [Time spent](#6-time-spent)
7. [Next steps](#7-next-steps)
8. [What the brief asked, and where it's answered](#8-what-the-brief-asked-and-where-its-answered)

## 1. How it works

Each time step, in this order:

- **Calls are assigned.** Each call made at this time step goes to one elevator straight away. No scheduler sees a call before it is made.
- **Each elevator does one thing**: it moves one floor, or stops at a floor (doors open, people get off, people get on, doors close, all in one time step), or stays where it is when idle.

The rules the elevators follow:

- **They sweep**: an elevator keeps going one way while it has stops ahead, then turns.
- **A passenger boards only an elevator going their way**, or an idle one.
- **When an elevator is full**, whoever does not fit is left behind and calls again at once. Their wait still counts from their first call.

How a passenger's time is counted:

- **Wait**: from their first call to the end of the stop where they board.
- **Travel**: from then to the end of the stop where they get off.
- **Total time**: wait + travel.
- **A worked example**: one elevator, and a passenger going from floor 1 to floor 5 at time 0, waits 1 time step and travels 5: 6 in all.

### 1.1 Lowest Added Time

The scheduler, **Lowest Added Time**: for each elevator, replay its route with and without the new passenger, using the simulation's own movement rules, and pick the elevator where the new passenger's total time plus the delay to everyone already assigned is smallest (weighted 1:1 by default; `--weight` changes it, see [the fairness weight](#43-fairness-vs-efficiency-the-fairness-weight)). In full:

```text
added time = the new passenger's time + weight × (each other passenger's delay, added up)
```

- **The weight** is 1 by default ([C5](docs/assumptions.md#c5 "C5: \"Lowest Added Time\" weighs the new passenger's time and the delay to others equally (1:1) by default. The weight is a setting: added time = the new passenger's estimated arrival + weight × (the sum of everyone else's estimated arrivals with the new call − without it). Any number 0 or more (not infinity); 0 counts only the new passenger's own time, 2 counts the delay to others twice. --weight W on run and compare (Lowest Added Time only: run refuses it with another --scheduler; compare gives it to the Lowest Added Time rows, labelled lowest-added-time (weight W) and lowest-added-time-overbooking (weight W), and runs the other two as usual); in Python LowestAddedTime(weight=W) or scheduler_named(\"lowest-added-time\", W) (the other schedulers have no weight and ignore it). With weight 1 every result is exactly what it was before the weight existed, except where no overbooking (C12) changes a choice. When --weight is given, the summary's first line reads Scheduler: lowest-added-time (weight W).")); `--weight` changes it.
- **No overbooking**: a call never goes to an elevator where the new passenger would take the seat of someone assigned to it earlier, leaving them behind, unless every elevator would; then added time alone decides ([C12](docs/assumptions.md#c12 "C12: Lowest Added Time does not overbook: it does not assign a call to an elevator if the replay (C9) shows that someone assigned to that elevator before the call would be left behind more times with it than without; among the other elevators it picks the elevator whose added time is lowest (C5). If every elevator would, it picks the elevator whose added time is lowest among them all. The new passenger may be the one left behind: they called last. This holds at every weight; with one elevator there is no choice. LowestAddedTime(allow_overbooking=True) (lowest-added-time-overbooking on compare) switches the check off; Jenny's page shows it beside the rule (E15, #211)."); the example is in [1.3](#13-how-lowest-added-time-meets-the-brief)).

Two simpler schedulers, for comparison, are under [Other schedulers](#12-the-other-two-schedulers).

An example with 2 elevators. At step 1, Anna and Ben call from floor 1, both going to floor 13, and get E1. At step 4, Cara calls from floor 6, going to floor 9. The scheduler tries her in each elevator and adds up what it would cost:

![Cara's example as a tree. Step 4: Cara calls at floor 6, going to floor 9; E1 is at floor 3 going up with Anna and Ben, going to floor 13; E2 is idle at floor 1. Try E1: Cara gets on at step 8 and off at step 12, and Anna and Ben get off at step 17 instead of 15; added time 8 + 4 = 12. Try E2: Cara gets on at step 10 and off at step 14; added time 10 + 0 = 10. 10 is less than 12: Cara gets E2.](docs/figures/cara-tries.svg)

Cara arrives 2 steps later than she would have in E1, but Anna and Ben each arrive 2 steps sooner: 38 steps for the three of them instead of 40. Nearest Car would have sent E1, the closer elevator already heading her way.

Where the numbers come from: for each elevator, the scheduler runs a quick what-if (the "replay"), moving a copy of that elevator by the simulation's own rules until everyone in it has arrived, once with Cara and once without, and compares when each person arrives. It counts only people who have already called (here Anna, Ben and Cara) and never sees a later call, so a crowd calling a moment later can still make a choice look wrong afterwards.

### 1.2 The other two schedulers

Two simpler schedulers, run on exactly the same requests and compared with Lowest Added Time in [Results](#4-results):

- **Nearest Car**: the closest elevator that is idle or already heading toward the passenger in their direction; if none is, the closest of all.
- **Round Robin**: E1, E2, E3, E1, ...

### 1.3 How Lowest Added Time meets the brief

The brief sets the scheduler three goals and one rule:

- **Minimise each passenger's total time**: each call goes to the elevator where it adds the least to everyone's total time. On the same people, the average trip was 16–28% shorter than with Nearest Car, and Lowest Added Time had the lowest average in all 30 runs ([Results](#4-results)).
- **Honour capacity and direction**: the elevators follow those rules whatever the scheduler decides, and every random run checks them ([How the results are checked](docs/checks.md#51-the-briefs-rules-they-must-hold-in-every-run)). The estimate replays the same rules, so it knows when an elevator will arrive full.
- **Never look ahead**: each call is assigned at the time step it is made, seeing only the calls made so far; every random run checks this too.
- **Serve every passenger eventually**: once new calls stop, everyone is served, under every scheduler and in every run. While new calls keep coming, elevators that arrive full can pass someone again and again. Lowest Added Time's answer is no overbooking ([1.1](#11-lowest-added-time)): a call never goes to an elevator where it would take the seat of someone assigned to it earlier, unless every elevator would. With 2 or more elevators, it got that passenger on board in every case tested, though nothing proves it for every building; Round Robin, Nearest Car or a single elevator can pass them for as long as the crowd lasts. Nothing caps a wait outright: a hard limit is one of the [next steps](#7-next-steps). The case below shows it.

**Someone whose elevator keeps arriving full** ([watch it](https://freddubar.github.io/elevator-simulation/passed-over/?follow=Jenny)):

- **The building**: 2 elevators of capacity 4, 10 floors.
- **The crowd**: 8 people call from floor 1 at time 0, then at time 12 and every 20 time steps until time 1,000, all going to floor 10. 20 steps is one elevator's round trip, so each new group calls while the elevators are on their way back down and is waiting when they reach floor 1.
- **Jenny** calls from floor 6 at time 1, also going to floor 10.

![The animation page at time 7, Lowest Added Time with overbooking allowed on the left and Lowest Added Time on the right: in both, the two elevators have left floor 1 full with 4 people each and pass Jenny, waiting at floor 6.](docs/figures/passed-over-7.png)

![The animation page at time 27: with overbooking allowed, Jenny has just been passed again and is still waiting at floor 6; under Lowest Added Time she has got on E1 at floor 6, riding to floor 10.](docs/figures/passed-over-27.png)

- **Round Robin passes her again and again.** It hands out calls in turn (E1, E2, E1, E2), so 4 of each group go to each elevator. Both fill up at floor 1 and pass Jenny full. On the way down they cannot take her: she is going up, and a passenger boards only an elevator going their way ([B2](docs/assumptions.md#b2 "B2: A passenger boards only an elevator that is heading their way (or idle). If their elevator stops on their floor going the other way, they stay and wait for it to come back.")). She waits 1,015 time steps, until the groups stop; if they went on to time 3,000, she would wait 3,015.
- **Nearest Car takes her, but passes the crowd.** E1 passes her full at time 7, her new call goes to E2, idle at floor 1, and she boards at time 13. But Nearest Car sends nearly every call from floor 1 to E2 (351 of the 408 first calls), so the crowd piles up behind it: someone in the last group waits 776 time steps, and 2,276 if the groups go on to time 3,000.
- **With overbooking allowed, Lowest Added Time passes her too.** With the check switched off (`compare --schedulers lowest-added-time-overbooking,lowest-added-time`, as on the page), E1 fills up at floor 1 on every trip and passes her full, as under Round Robin: she waits 1,015 time steps, and 3,015 if the groups go on to time 3,000. No overbooking, not the choice of elevator, is what gets her on board.
- **Lowest Added Time gets her on board.** Jenny calls after the first group has filled both elevators, so she is the one who waits: E1 passes her full at time 7, and from then on she is assigned to E1. When the next group of 8 calls at time 12, no overbooking sends only 3 of them to E1, so none takes her seat, and 5 to E2, where the fifth is left behind for a later trip. She boards E1 at time 27, having waited 26 time steps, and still 26 if the groups go on to time 3,000.
- **Where it cannot help**: with a single elevator no scheduler can help her: there is no other elevator to send newcomers to.

[↑ Contents](#elevator-simulation)

## 2. Assumptions, simplifications and trade-offs

Every rule, required by the brief or left open by it, is written down in [docs/assumptions.md](docs/assumptions.md) (50 rules, each with who settled it and why), with terms in [GLOSSARY.md](GLOSSARY.md). The ones that shape the results most:

- **A stop costs one time step** (doors open, people off, people on, doors close), and the boarding stop counts as waiting (assumptions [A4](docs/assumptions.md#a4 "A4: Stopping at a floor takes 1 time unit, covering the whole sequence: doors open, people get off and on, doors close. Everyone getting off or on at that floor does so within that one unit.") and [B5](docs/assumptions.md#b5 "B5: Wait time = from the passenger's request until the end of the stop where they board. Travel time = from then until the end of the stop at their destination. Total = wait + travel (the brief's total_time = wait_time + travel_time). The boarding stop counts as waiting.")). Without it every scheduler would look alike.
- **Floors 1 to n; every elevator starts at floor 1** (in a building with a sky lobby, high elevators start at the sky lobby); moving one floor takes one time step.
- **Fixed assignment**: a waiting passenger is never moved to another elevator. If their elevator arrives full they are left behind and call again, and the new call can go to any elevator (assumptions [B1](docs/assumptions.md#b1 "B1: A passenger is assigned to one elevator the moment they make a request, and the system never moves them to another elevator while they wait.") and [B3](docs/assumptions.md#b3 "B3: If a passenger's elevator arrives full, they are left behind and must call again; the new call is assigned like any new request.")).
- **Boarding order**: when not everyone fits, those who first called earliest board first; people get off before people get on.
- **Idle elevators stay where they are**, and head first toward whoever has waited longest (among callers at the same moment, the nearest).
- **Bad input rows** (unknown floor, same origin and destination, repeated id, not a whole number or too large, missing value, a time before 0, a row without exactly 4 values) are skipped and listed with their reason; rows out of time order are run in time order.
- **Lowest Added Time's estimate** replays each elevator's route with the simulation's own rules and counts capacity, but it cannot know which elevator a left-behind passenger's next call will get; it assumes the same one (assumption [C9](docs/assumptions.md#c9 "C9: Lowest Added Time estimates by replaying each elevator's route with the same movement rules as the simulation (sweep.py), from the direction it is really heading, once with the new call and once without, and comparing everyone's arrival times (the new passenger's own arrival, plus everyone else's delay times the weight, C5); the same replay shows who would be left behind (C12). The replay counts capacity; someone it would leave behind is assumed to wait for the same elevator's next visit, since the replay can't know which elevator their call made again would get. A call made again is replayed with the time of the passenger's first call, as boarding uses it (B9). Ties go to the lower number (E1 first).")).

### 2.1 Simplifications: what the model leaves out

- **Movement:** every floor takes one time step, and every stop one more however many people get on. A real elevator speeds up and slows down, and boarding ten people takes longer than boarding one. Every floor taking the same time is the brief's rule; at real speeds a long run without stops, such as the express elevators' run from floor 1 to floor 30, gains the most, so modelling speed could change the [sky lobby result](#44-express-elevators-and-a-sky-lobby). *Rules [A3](docs/assumptions.md#a3 "A3: Moving one floor takes 1 time unit."), [A4](docs/assumptions.md#a4 "A4: Stopping at a floor takes 1 time unit, covering the whole sequence: doors open, people get off and on, doors close. Everyone getting off or on at that floor does so within that one unit.").*
- **People:** everyone is at the door when their elevator arrives, travels alone, and never gives up or takes the stairs. Capacity counts people, not wheelchairs, prams or trolleys, and nobody has priority. *Rule [D5](docs/assumptions.md#d5 "D5: Number of elevators, floors and capacity are command-line options with defaults of 3 elevators, 60 floors and 10 people. The scheduler is chosen with --scheduler (lowest-added-time, nearest-car, round-robin; the Python function takes the same names); an unknown name is refused with the list of known ones. The default scheduler is Lowest Added Time (lowest-added-time). The summary starts with the scheduler's name.") (capacity); nothing else in the rules models these.*
- **Building:** elevators never break down, go out of service or get held at a floor, no floor is restricted, and there is no fire or power-cut mode. *Nothing in the rules models these.*
- **Traffic and measures:** calls are spread at random over the period, not in bursts when a train arrives or a meeting ends, and only time is measured, not energy, wear or a crowded lobby. *Rules [D7](docs/assumptions.md#d7 "D7: The algorithms are compared on three generated traffic patterns plus the brief's 3-row sample: morning (about 80% of trips start at floor 1 going up), evening (most trips go down to floor 1) and lunchtime (people going out to lunch and coming back: in the first half of the period about 80% of trips go down to floor 1, in the second half about 80% start at floor 1 going up; the one going back up is not tied to anyone who went down, since the elevators see only the flow). Generation uses a fixed random seed so results can be repeated. How: call times are drawn at random across the period (at lunchtime, the lobby trips' within their half; with an odd number of steps the middle step belongs to both halves); in every pattern the other 20% of trips are random floor-to-floor, at any time; each pattern draws its own random numbers, so morning and evening are independent samples; ids are p1, p2, … in time order, zero-padded to the width of the passenger count (p001–p300 for 300); at least 1 passenger, 1 time step and 2 floors. The random 20% can also start or end at floor 1, so in a very small building the share is higher (morning, 2 floors: about 90%; 60 floors: about 80%). python -m elevator compare runs all three patterns by default with 300 passengers over 1,800 time steps and seed 1 (--pattern, --passengers, --duration, --seed to change), or the requests in a CSV file (not both), and then says how many rows were skipped. --seeds N runs N traffics (seeds --seed to --seed+N-1) and shows, for each scheduler, the brief's summary figures over the runs: the average wait, the average time in the elevator (average total minus average wait), the average total, each run's worst wait and worst total averaged over the runs, how many times the best possible average total it is (\"vs best\"), and in how many runs it had the lowest average total (ties count for each); then, on one line, each scheduler's shortest wait and shortest total in any run, and on another its median wait and the times someone was left behind, averaged over the runs; then, with 2 runs or more, one line for each other scheduler: a paired t-test of how much shorter the first scheduler's average total is, run by run on the same passengers (the average gap, its 95% confidence interval, t with runs − 1 degrees of freedom, and the two-sided p, shown as \"< 0.001\" below that; added 2026-12-13, #155); at least 1 run, and not together with a CSV file."), [D4](docs/assumptions.md#d4 "D4: The summary shows min, max and average wait and total times (required), plus median, 95th and 99th percentile, left-behind count, skipped rows, per-elevator passengers carried and idle share, the slowest passengers, and a table comparing the three algorithms on the same input (printed by python -m elevator compare, so a single run stays quick). How they are worked out: the median is the middle value (the average of the two middle values for an even count); the 95th and 99th percentiles are nearest-rank ones (the smallest value with at least 95% (99%) of passengers at or below it: the value at rank ceil(0.95 × count), worked out in whole numbers; with fewer than 100 passengers the 99th is the worst value); an elevator carried each passenger who got off it, at their destination or to change at the sky lobby or floor 1 (G4); its idle share is the share of the run's time steps it began with nobody on board or assigned, shown with one decimal so a busy elevator never shows 100%; the 5 slowest passengers by total time are listed (equal totals in order of first call); the best possible average total is each passenger's floors travelled plus 2 (one step to board, one to get off, as if their own elevator waited at their floor), and runs are also shown as a multiple of it (\"vs best\").").*

### 2.2 Trade-offs

- **Fixed assignment** ([B1](docs/assumptions.md#b1 "B1: A passenger is assigned to one elevator the moment they make a request, and the system never moves them to another elevator while they wait.")): a waiting passenger keeps the elevator they were given until it comes, even when another could now reach them sooner. People at the doors are never sent elsewhere; the cost is the time that moving them could save, a change to try in [Next steps](#7-next-steps).
- **Sweeping** ([C3](docs/assumptions.md#c3 "C3: Elevators sweep: an elevator keeps going in its direction while it has stops ahead, then turns around.")): an elevator keeps going one way while it has stops ahead. Nobody on board is ever carried away from their floor; the cost is the time that stops taken in another order could save, also in [Next steps](#7-next-steps).
- **Replaying every route**: Lowest Added Time works out each elevator's remaining route with the simulation's own rules for every call, so its estimates follow the run. The cost is speed: under heavy overload it slows sharply ([4.6](#46-known-limits)).
- **Fairness weight 1**: the delay to people already assigned counts as much as the new passenger's own time, so each call goes where it adds the least to everyone's total time, the brief's measure. A lower weight would save at most 1.2 time steps on the average total, and give a longer worst wait in morning and lunchtime traffic ([4.3](#43-fairness-vs-efficiency-the-fairness-weight)).
- **No cap on waiting**: no rule makes an elevator stop taking others once someone has waited too long; how far no overbooking goes instead is in [1.3](#13-how-lowest-added-time-meets-the-brief).

[↑ Contents](#elevator-simulation)

## 3. How to run it

Python 3.11 or later; the simulation uses the standard library only. Check with `python3 --version`; if it is older (macOS ships 3.9), install a newer one (for example `brew install python@3.11`) and use `python3.11` in place of `python3` below.

```sh
git clone https://github.com/freddubar/elevator-simulation.git
cd elevator-simulation
```

Everything runs from that folder as `python3 -m elevator` followed by one of four commands:

| Command | What it does | What you get | Time |
|---|---|---|---|
| [`run FILE`](#31-run-one-simulation-run) | runs one simulation on the requests in a CSV file | a summary on screen; two logs and an animation page in `output/` | under a second |
| [`compare`](#32-compare-the-schedulers-compare) | runs the three schedulers on exactly the same people | one table per traffic pattern; `output/compare.html` | about a second |
| [`experiment NAME`](docs/commands.md#try-one-setting-at-several-values-experiment) | runs one setting at several values on 10 random runs per pattern | tables of averages, the source of the figures in [Results](#4-results) | 3 to 45 seconds |
| [`charts`](docs/commands.md#redraw-the-readmes-charts-charts) | runs the experiments behind the README's seven charts again and redraws them | seven SVG files in `docs/figures/` | about a minute |

### 3.1 Run one simulation: `run`

```sh
python3 -m elevator run examples/brief_sample.csv
```

`examples/brief_sample.csv` holds the brief's three requests (`time,id,source,dest`). The run prints this summary:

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

and writes three files to `output/`:

- `positions.csv`: one row per time step from 0, with every elevator's floor, as the brief asks. Its first rows:

  ```text
  time,E1,E2,E3
  0,1,1,1
  1,1,1,1
  2,2,2,1
  3,3,3,1
  ```

- `events.csv`: one row per thing that happened to a passenger (`assigned`, `boarded`, `left_behind`, `arrived`), so any passenger's trip can be checked by hand.
- `animation.html`: the run replayed step by step; double-click it to open it in a browser (it works offline). Each elevator is a square with the number of people on board, people waiting are counted by the door of the elevator they were given (▲ going up, ▼ going down), and the counters and latest events are under the building; `?t=500` at the end of the page's address opens it paused at step 500.

| Option | Default | |
|---|---|---|
| `--elevators N` | 3 | number of elevators |
| `--floors N` | 60 | floors 1 to N; floor 1 is the ground floor |
| `--capacity N` | 10 | most passengers in one elevator |
| `--scheduler NAME` | `lowest-added-time` | or `nearest-car`, `round-robin` |
| `--weight W` | 1 | Lowest Added Time only: how much the delay to people already assigned counts (0 = not at all, 2 = twice) |
| `--out-dir DIR` | `output` | where the two logs and the animation page go |

### 3.2 Compare the schedulers: `compare`

```sh
python3 -m elevator compare
```

Runs Lowest Added Time, Nearest Car and Round Robin on exactly the same people: 300 people calling over 1,800 time steps in a 60-floor building with 3 elevators, once for each traffic pattern (morning, evening, lunchtime). It prints one table per pattern; the morning one:

```text
Traffic: morning, 300 passengers over 1800 time steps, seed 1 (3 elevators, 60 floors, capacity 10)
scheduler          avg wait  p95 wait  avg total  vs best  p95 total  max total  left behind
lowest-added-time     26.15        58      58.64    1.93x        106        138            0
nearest-car           45.65       117      77.86    2.56x        158        193            1
round-robin           53.90       110      85.59    2.82x        152        173            0
Best possible average total: 30.37 (each passenger with their own elevator)
```

"vs best" says how many times longer an average trip takes than the best possible one, where every passenger has their own elevator waiting at their floor; [Results](#4-results) explains it.

It also writes `output/compare.html`, the page published at the link at the top: the three schedulers replaying the same people side by side on one clock, a switch between the traffic patterns, and a "Follow:" box where a passenger id shows that person's trip under each scheduler; clicking a line in the latest events does the same, and `?follow=p102` at the end of the address opens the page following p102.

Every option `compare` takes, and the two other commands, `experiment` and `charts`: [docs/commands.md](docs/commands.md).

### 3.3 From Python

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

### 3.4 Tests

```sh
python3 -m pip install ".[test]"
python3 -m pytest          # about 3 minutes (the Chrome ones are skipped without Chrome)
```

### 3.5 Where the code is

Two packages ([docs/design.md](docs/design.md)). `elevator/` is the rules engine: 776 lines of Python in all, kept within 850 by a test. `elevator_tools/` holds everything that uses the engine without changing its rules: the command line, the comparisons and experiments that run it many times, the tables and logs, the charts and the animation pages. The engine imports nothing from it apart from the hand-over to the command line.

![How a run goes through the code. cli.py reads your command, and your CSV file if you give one; otherwise traffic.py makes random people from a seed. inputs.py checks every row and skips a bad one with its reason. simulation.py, the clock, then repeats at every time step until everyone has arrived: 1. schedulers.py gives each new call an elevator; 2. sweep.py moves each elevator one step: stops, boards, leaves behind; 3. simulation.py records every elevator's floor and keeps the events. model.py holds the records they pass around. The result, every elevator's floor at every step, every event, each passenger's trip and the summary, goes to reports.py (summary and tables, positions.csv, events.csv), animation.py (animation.html, compare.html), comparison.py (compare --seeds), experiments.py (experiment) and charts.py (the README's charts, from experiments.py).](docs/figures/code-layout.svg)

Every file, in plain words: [docs/design.md](docs/design.md#every-file-in-plain-words).

[↑ Contents](#elevator-simulation)

## 4. Results

**The standard set-up**, used everywhere unless a part says otherwise: a 60-floor building, 3 elevators of capacity 10, 300 passengers over 1,800 time steps, and the same 10 random runs for each pattern (morning, evening and lunchtime: seeds 1 to 10). Every figure is an average over those 10 runs. The worst wait is each run's longest wait, averaged over the runs; the 95th percentile wait is the wait that only 1 passenger in 20 waits longer than, and the median wait is the wait of the passenger in the middle: half wait less, half more.

The three traffic patterns: in **morning** traffic about 80% of trips start at floor 1 going up; in **evening** traffic about 80% go down to floor 1; at **lunchtime**, about 80% go down to floor 1 in the first half of the period and about 80% come back up from it in the second. In every pattern the other 20% go between random floors, and every call comes at a random time in the period.

![Average wait and travel time per passenger, by scheduler and traffic pattern. In morning, evening and lunchtime traffic, Lowest Added Time's bar is the shortest; the travel part is about the same in every bar, and the difference is in the wait.](docs/figures/main-result.svg)

*How it was run:* `python3 -m elevator charts` draws it from the same runs as the tables in [4.1](#41-the-three-schedulers-compared).

**Main findings**

- Lowest Added Time has the shortest average wait and total, and the shortest total in all 30 runs. Passengers spend about the same time inside the elevator under all three schedulers, so the whole gain is in the wait ([4.1](#41-the-three-schedulers-compared)).
- The busier the building, the bigger its lead: with 450 passengers its average total is 23–43% shorter than Nearest Car's; in a 20-floor building with 4 elevators, Nearest Car ties it in morning traffic ([4.2](#42-in-other-buildings)).
- The fairness weight 1 gives the shortest worst wait in morning and lunchtime traffic; a lower weight would save at most 1.2 time steps on the average total ([4.3](#43-fairness-vs-efficiency-the-fairness-weight)).
- With the same number of elevators, a sky lobby is slower in every pattern: 33–38% with 3 elevators, 12–18% with 6 ([4.4](#44-express-elevators-and-a-sky-lobby)).
- In morning traffic, 3 elevators under Lowest Added Time do better on average than 6 under Nearest Car, and their long waits are shorter ([4.5](#45-elevators-needed-and-the-breaking-point)).
- With 600 passengers and 3 elevators, Lowest Added Time's worst wait is 174 to 281 time steps, against 731 to 1,600 for Round Robin ([4.5](#45-elevators-needed-and-the-breaking-point)).

### 4.1 The three schedulers compared

**Lowest Added Time has the shortest average wait and total, and the shortest total in all 30 runs. Passengers spend about the same time inside the elevator under all three schedulers (morning: 31.29 to 31.96 time steps), so the whole gain is in the wait.**

**Morning**

| Scheduler | Avg wait | Avg in elevator | Avg total | Worst wait | Worst total | vs best | Best in |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lowest Added Time | 26.74 | **31.96** | 58.69 | 82.2 | 136.2 | 1.95x | **10 of 10** |
| Nearest Car | 50.27 | **31.75** | 82.02 | 151.8 | 199.4 | 2.73x | 0 of 10 |
| Round Robin | 55.19 | **31.29** | 86.48 | 125.7 | 179.3 | 2.88x | 0 of 10 |

**Evening**

| Scheduler | Avg wait | Avg in elevator | Avg total | Worst wait | Worst total | vs best | Best in |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lowest Added Time | 30.33 | 30.67 | 61.00 | 113.7 | 171.6 | 2.07x | **10 of 10** |
| Nearest Car | 41.61 | 31.14 | 72.75 | 155.1 | 195.1 | 2.46x | 0 of 10 |
| Round Robin | 55.07 | 30.85 | 85.92 | 125.8 | 182.0 | 2.91x | 0 of 10 |

**Lunchtime**

| Scheduler | Avg wait | Avg in elevator | Avg total | Worst wait | Worst total | vs best | Best in |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lowest Added Time | 28.10 | 31.74 | 59.84 | 98.4 | 153.4 | 1.99x | **10 of 10** |
| Nearest Car | 46.44 | 31.80 | 78.23 | 180.8 | 223.6 | 2.60x | 0 of 10 |
| Round Robin | 55.82 | 31.40 | 87.22 | 125.7 | 181.1 | 2.89x | 0 of 10 |

The shortest wait is 1 time step and the shortest total 3 to 4 under every scheduler. "vs best" is the average total divided by the best possible: each passenger with their own elevator waiting at their floor, so the floors they travel plus 2 steps, one to get on and one to get off (30.04 in the morning). 3 elevators cannot give 300 passengers one each, so no scheduler can reach 1.00x; how close one could get is not known ([Could a true optimizer do better?](docs/optimizer.md#could-a-true-optimizer-do-better)).

- **The gain is all in the wait.** Lowest Added Time's average wait is 27 to 30 time steps, against 42 to 50 for Nearest Car and about 55 for Round Robin. Inside the elevator, the three differ by less than 1 time step.
- **Most of the lead comes from the replay.** Even counting only the new passenger's own time (fairness weight 0, [4.3](#43-fairness-vs-efficiency-the-fairness-weight)), Lowest Added Time beats Nearest Car by 8 to 24 time steps on the average total.
- **The slowest passengers gain too.** Its worst wait is 82 to 114 time steps, against 152 to 181 for Nearest Car and about 126 for Round Robin.
- **How the waits are spread**, in the morning:
  - Nearest Car looks only at how close an elevator is, not at how far it still has to travel before it can pick the passenger up: its median wait is short, but its slowest passengers wait the longest of the three (average wait 50, median 36), and it leaves someone behind a full elevator about 7 times a run.
  - Round Robin ignores where the elevators are, so its median wait is longer (average wait 55, median 54), but its longest waits are shorter: its worst wait stays below Nearest Car's.
  - Under Lowest Added Time, the median wait is 25, and nobody is left behind.

*How it was run:* `python3 -m elevator compare --seeds 10`, the standard set-up. It prints these tables, and under each the shortest waits and totals, the median waits, the times someone was left behind and the paired t-tests below.

**How far to trust this comparison.** Each row is a question to ask before trusting it.

| Question | How it is checked | Answer |
|---|---|---|
| **Is it better than simpler schedulers?** | Nearest Car and Round Robin get exactly the same passengers, at the same times. | Yes: the lowest average total time in the morning, evening and lunchtime. |
| **Could it be the luck of one run?** | 10 random runs per pattern, then 50 (`python3 -m elevator compare --seeds 50`). | Unlikely. It is fastest in all 30 runs, and in all 150; with 50 runs per pattern, every average total is within 1.3% of the table's. |
| **Can anyone get the same numbers?** | Each random run comes from a seed, a number that always gives the same passengers; the tests re-run the tables in 4.1, 4.2 and 4.4, the figures 4.5 keeps from its graph of elevators, and the result at the top of this README. | Partly. The breaking points in 4.5 are copied from their command, too slow to re-run in the tests, and so are some figures quoted in the text. |
| **Does it help the slowest passengers too, not only the average?** | A single run's summary shows the median, the 95th and 99th percentile, the worst wait and the 5 slowest passengers; the tables above, the worst wait over 10 runs. | Yes. Morning, worst wait: 82.2 time steps, against 151.8 for Nearest Car and 125.7 for Round Robin (average of the 10 runs). |
| **Is the difference bigger than chance?** | All three schedulers get the same passengers in every run, so each run gives a pair to compare: by counting wins, and by a paired t-test (below). | Yes. Lowest Added Time beats Nearest Car and Round Robin in all 150 runs, each on the same passengers: if they were equally good, that would be like a coin landing heads 150 times in a row. The t-test agrees: every p is below 0.001. |
| **Does it hold on a real building's traffic?** | — | No. The traffic is generated (morning: about 80% of trips start at floor 1), and whether the ranking holds when that mix changes is not checked. |
| **How close is it to the best possible?** | Every run prints the best possible average total: each passenger with their own elevator waiting at their floor. | Not known. Trips take about twice that (1.95x to 2.07x), but 3 elevators cannot give 300 passengers one each, and the best a real schedule could reach has not been worked out ([Could a true optimizer do better?](docs/optimizer.md#could-a-true-optimizer-do-better)). |

**Is the difference bigger than chance? The paired t-test.** In each pattern, the 10 runs give 10 pairs: the same passengers under Lowest Added Time and under the other scheduler. In all six comparisons (against Nearest Car and against Round Robin, in each of the three patterns), p is below 0.001. The test, one row worked through and what it does not show: [docs/statistics.md](docs/statistics.md).

### 4.2 In other buildings

**The busier the building, the bigger the lead: in morning traffic, Lowest Added Time's average total is 28% shorter than Nearest Car's with 300 passengers, and 43% with 450. In a 20-floor building with 4 elevators, Nearest Car ties it in morning traffic.**

Average total time under Lowest Added Time against Nearest Car, and how much shorter it is with Lowest Added Time:

| Building | Morning | Evening | Lunchtime |
|---|---|---|---|
| The standard one: 60 floors, 3 elevators, 300 passengers | 58.69 against 82.02 (**28%**) | 61.00 against 72.75 (16%) | 59.84 against 78.23 (24%) |
| 60 floors, 3 elevators, **450 passengers** | 70.90 against 123.61 (**43%**) | 67.39 against 87.15 (23%) | 70.11 against 101.59 (31%) |
| **20 floors, 4 elevators**, 300 passengers | 19.90 against 19.82 (**−0.4%**) | 19.37 against 20.58 (6%) | 19.44 against 20.41 (5%) |
| **10 floors, 2 elevators**, 300 passengers | 11.50 against 12.35 (7%) | 11.91 against 12.69 (6%) | 11.81 against 12.54 (6%) |

- In the 20-floor building, in the morning, each of the two is best in 5 of the 10 runs. In every other row, Lowest Added Time is best in all 10.
- The lead is smallest in the shorter buildings, where trips are short, and largest when 3 elevators carry more people than usual.
- With 450 passengers, Round Robin overtakes Nearest Car in the morning and at lunchtime (95.99 against 123.61 in the morning).

*How it was run:* `python3 -m elevator compare --seeds 10` with `--passengers 450`, with `--floors 20 --elevators 4`, and with `--floors 10 --elevators 2`; everything else as in the standard set-up.

### 4.3 Fairness vs efficiency: the fairness weight

The brief's bonus asks about the trade-off between “fairness” and “efficiency”. Here, efficiency is a short median wait and a low average total time (most passengers served quickly), and fairness is a low 95th percentile wait and worst wait (nobody left far behind).

**The trade-off shows between the two simpler schedulers.** In every pattern, Nearest Car has the shorter median wait and Round Robin the shorter worst wait (morning: 36 against 54, and 125.7 against 151.8). The average total and the 95th percentile wait split the same way, but by less (82.02 against 86.48, and 111.3 against 118.7). Nearest Car's slowest passengers pull its average up ([4.1](#41-the-three-schedulers-compared), [4.5](#45-elevators-needed-and-the-breaking-point)). **Lowest Added Time beats both on all four** (morning: median wait 25, worst wait 82.2, average total 58.69, 95th percentile wait 58.2), so it does not sit on that trade-off.

**What its weight trades is the new passenger against the people already assigned**, at every call, through the weight in its formula ([1.1](#11-lowest-added-time)):

```text
added time = the new passenger's time + weight × (each other passenger's delay, added up)
```

For each elevator, the new passenger's time is how many time steps after their call they would arrive (the code counts from step 0 instead, which adds the same to every elevator and changes no choice), and each other passenger's delay is how many steps later someone already assigned to that elevator would arrive with the new call than without it. The call goes to the elevator whose added time is lowest. The weight says how much one time step of delay to someone else counts, against one time step of the new passenger's own time: at weight 0 it counts for nothing, at 1 (the default) the same, and at 8 (the highest weight in the chart further down) eight times as much. Below 1 the scheduler favours the new passenger, above 1 the people already assigned; it never sees the average or the long waits. At every weight, no overbooking applies as well ([C12](docs/assumptions.md#c12 "C12: Lowest Added Time does not overbook: it does not assign a call to an elevator if the replay (C9) shows that someone assigned to that elevator before the call would be left behind more times with it than without; among the other elevators it picks the elevator whose added time is lowest (C5). If every elevator would, it picks the elevator whose added time is lowest among them all. The new passenger may be the one left behind: they called last. This holds at every weight; with one elevator there is no choice. LowestAddedTime(allow_overbooking=True) (lowest-added-time-overbooking on compare) switches the check off; Jenny's page shows it beside the rule (E15, #211).")): a call never goes to an elevator where it would leave behind someone assigned to it earlier, unless every elevator would.

Cara's example from [1.1](#11-lowest-added-time), recalled: Anna and Ben are riding E1 up from floor 1 to floor 13 when, at step 4, Cara calls from floor 6, going to floor 9. The scheduler tries her in each elevator:

![Cara's example as a tree. Step 4: Cara calls at floor 6, going to floor 9; E1 is at floor 3 going up with Anna and Ben, going to floor 13; E2 is idle at floor 1. Try E1: Cara gets on at step 8 and off at step 12, and Anna and Ben get off at step 17 instead of 15; added time 8 + 4 = 12. Try E2: Cara gets on at step 10 and off at step 14; added time 10 + 0 = 10. 10 is less than 12: Cara gets E2.](docs/figures/cara-tries.svg)

The picture counts the delay at weight 1, the default. At each weight, E1's added time is Cara's 8 plus the weight times Anna and Ben's 4; E2's stays 10, since it delays nobody:

| Weight | E1's added time: 8 + weight × 4 | E2's added time: 10 + weight × 0 | Cara gets |
|---|---|---|---|
| 0 | 8 + 0 × 4 = 8 | 10 | E1 |
| 0.25 | 8 + 0.25 × 4 = 9 | 10 | E1 |
| 1 (default) | 8 + 1 × 4 = 12 | 10 | E2 |

At weight 0, Cara arrives at step 12 and Anna and Ben at step 17. At weight 1, Cara arrives at step 14 and Anna and Ben at step 15.

The same choice over every call of [the standard set-up](#4-results)'s runs, at weights 0 to 8, one line per traffic pattern.

![Average total time, 95th percentile wait and worst wait at each fairness weight, one line per traffic pattern](docs/figures/weight-tradeoff.svg)

- **A middle weight is best.** On all three patterns, the lowest average total time and the lowest 95th percentile wait are both at a weight from 0.25 to 2, and in that range the average total time moves by less than 2 time steps.
- **The fairest weight costs almost nothing.** Weight 0.25 or 0.5 gives a slightly lower average total (morning: 58.18 at weight 0.25, against 58.69), weight 1 a shorter worst wait (morning: **82.2**, against **92.5** at weight 0.25; lunchtime: **98.4**, against **112.2**). In every pattern the weight with the shortest worst wait is at most 2 time steps above the lowest average total, and so it is with 450 passengers or with 2 elevators. With 450 passengers in the morning, weight 0 even has the lowest average total (66.47 against 70.90 at weight 1), at about the same worst wait (103.9 against 104.3).
- **Counting it too heavily slows everyone.** At weight 8, the morning average total time is 68.14 time steps, against 58.69 at weight 1.

**Weight 1 stays the default: it gives the shortest worst wait in morning and lunchtime traffic, while a lower weight would save at most 1.2 time steps on the average total.**

*How it was run:* `python3 -m elevator experiment weights`: Lowest Added Time at weights 0, 0.25, 0.5, 1, 2, 4 and 8, the standard set-up; `python3 -m elevator experiment weights --passengers 450` and `python3 -m elevator experiment weights --elevators 2` for the busier buildings. `python3 -m elevator charts` draws the chart from the same runs.

**What would make a real trade-off:** a rule that gives up average time on purpose to cut the longest waits, such as a hard limit on waiting ([Next steps](#7-next-steps)). It is not built.

### 4.4 Express elevators and a sky lobby

**With the same number of elevators, a sky lobby is slower in every pattern: 33–38% slower with 3 elevators, 12–18% with 6.**

The same 60-floor building with a sky lobby at floor 30. Express elevators stop only at floors 1 and 30, low elevators at floors 1 to 29, high elevators at floors 30 to 60, a third of the elevators each. Someone going from floor 1 to floor 45 changes at floor 30; someone going from floor 28 to floor 35 rides down to floor 1 first and changes twice. The time standing at floor 1 or 30 counts as waiting.

| Traffic | Elevators | Average total, without | Average total, with sky lobby | 95th percentile wait, without | 95th percentile wait, with sky lobby | Worst wait, without | Worst wait, with sky lobby |
|---|---:|---:|---:|---:|---:|---:|---:|
| Morning | 3 | 58.69 | 81.27 | 58.2 | 98.3 | 82.2 | 135.7 |
| Morning | 6 | 52.60 | 58.93 | 49.7 | 55.2 | 66.1 | 77.3 |
| Evening | 3 | **61.00** | **81.23** | 73.2 | 95.9 | 113.7 | 143.7 |
| Evening | 6 | **49.87** | **58.66** | 54.9 | 58.5 | 72.0 | 85.4 |
| Lunchtime | 3 | 59.84 | 81.02 | 63.3 | 94.0 | 98.4 | 132.3 |
| Lunchtime | 6 | 51.76 | 59.36 | 51.6 | 59.0 | 68.9 | 80.7 |

- **With 3 elevators**, one of each kind, every call has only one elevator it can go to: the average total time is 33–38% higher (evening: 61.00 without, 81.23 with).
- **With 6 elevators** the gap shrinks to 12–18% in the average total time (evening: 49.87 without, 58.66 with), 7–14% in the 95th percentile wait and 17–19% in the worst wait.
- **What it buys a real tower**, more usable office space on each floor ([Wikipedia: Sky lobby](https://en.wikipedia.org/wiki/Sky_lobby)), is outside a simulation that measures only time. Every floor also takes the same time here, so the express elevators' long run without stops gains nothing over many short ones; see [What the model leaves out](#21-simplifications-what-the-model-leaves-out).

*How it was run:* `python3 -m elevator experiment sky-lobby`: Lowest Added Time, the standard set-up with 3 and with 6 elevators. Watch it: [the two 6-elevator buildings side by side](https://freddubar.github.io/elevator-simulation/sky-lobby/), with the same people on one clock, morning, evening and lunchtime.

### 4.5 Elevators needed and the breaking point

**In morning traffic, 3 elevators under Lowest Added Time do better on average than 6 under Nearest Car (58.69 against 60.56), and their long waits are shorter (95th percentile wait 58.2 against 104.1, worst wait 82.2 against 121.5). With 3 elevators and 600 passengers, Lowest Added Time's long waits stay the shortest in every pattern (worst wait 174 to 281 time steps, against 731 to 1,600 for Round Robin and 945 to 1,417 for Nearest Car).**

Two sides of one question, how much traffic the elevators can carry: more passengers for the same 3 elevators, then fewer or more elevators for the same 300 passengers.

**More passengers, the same 3 elevators: the breaking point.** Unsurprisingly, long waits grow once more people call than 3 elevators can carry. With 5 elevators (right), they stay under 150 time steps up to 600 passengers.

![95th percentile wait as passengers grow, with 3 and 5 elevators — morning traffic](docs/figures/breaking-point.svg)

A scheduler breaks at the first load where its 95th percentile wait is more than twice its value at 100 passengers. With 3 elevators: Nearest Car at 500 passengers in every pattern, Round Robin at 600, and Lowest Added Time at 600 in morning and lunchtime traffic (in evening traffic it has not broken by 600).

*How it was run:* `python3 -m elevator experiment load`: every scheduler with 100 to 600 passengers over the same 1,800 time steps, the standard set-up otherwise; it prints each scheduler's waits at each load and its breaking point. `python3 -m elevator charts` draws the graph above, and every percentile with 3 and 5 elevators: [morning](docs/figures/wait-by-load-morning.svg), [evening](docs/figures/wait-by-load-evening.svg), [lunchtime](docs/figures/wait-by-load-lunchtime.svg).

**Fewer or more elevators, the same 300 passengers.**

![Average total time with 1 to 6 elevators — morning traffic](docs/figures/elevators-needed.svg)

- With 1 elevator every scheduler gives the same result, since every call must go to it: an average total of 584.38 time steps in morning traffic, 483.99 in evening and 367.55 at lunchtime. Going from 1 elevator to 2 is the biggest gain; after 3, each extra elevator helps less (morning: 58.69, 54.60, 53.40, 52.60).
- In every pattern, 3 elevators under Lowest Added Time beat 4 under Nearest Car and 6 under Round Robin on the average total. In evening traffic Nearest Car with 5 elevators overtakes it; at lunchtime it takes 6 (58.63).
- With 6 elevators, Nearest Car's median wait is shorter: 15.7 time steps, against 24.6 under Lowest Added Time with 3.

*How it was run:* `python3 -m elevator experiment elevators`: every scheduler with 1 to 6 elevators, the standard set-up; it also prints the 95th percentile and worst wait. The median waits: `python3 -m elevator compare --seeds 10 --pattern morning`, with `--elevators 6` for Nearest Car's.

### 4.6 Known limits

Where the simulation as built falls short: the first two showed up when the schedulers were run, the third follows from a rule chosen at the start. [docs/assumptions.md](docs/assumptions.md) notes each one too.

- **Speed under heavy overload.** Lowest Added Time replays each elevator's whole remaining route for every call, so it slows sharply when far more people call than the elevators can carry: 600 people over 600 steps of morning rush take about 30 seconds (Round Robin: under 1 second). Normal loads run in well under a second.
- **Under Round Robin or Nearest Car, or with a single elevator, someone further along can be passed again and again** while new callers keep coming: the elevators fill up on the floors they reach before hers. How far no overbooking protects them under Lowest Added Time is in [1.3](#13-how-lowest-added-time-meets-the-brief), with the crowd test in [5.1](docs/checks.md#51-the-briefs-rules-they-must-hold-in-every-run).
- **No upper limit on a request's time** ([D10](docs/assumptions.md#d10 "D10: There is no upper limit on a request's time. A request at time 1,000,000 is valid, and the run ticks every step up to it, so the positions log has a million rows.")). The brief asks for one positions-log row per time step, so a request at time 1,000,000 makes a run of a million steps and a log of a million rows.

[↑ Contents](#elevator-simulation)

## 5. How the results are checked

The results are checked in four steps.

1. **Set the criteria**: the brief's rules, which must hold in every run ([5.1](docs/checks.md#51-the-briefs-rules-they-must-hold-in-every-run)); the brief's measure, total time per passenger ([5.2](docs/checks.md#52-the-briefs-measure-total-time-per-passenger)); my own criteria ([5.3](docs/checks.md#53-my-own-criteria)).
2. **Check each one**: tests for the brief's rules and my own criteria, run by GitHub on every push ([5.1](docs/checks.md#51-the-briefs-rules-they-must-hold-in-every-run), [5.2](docs/checks.md#52-the-briefs-measure-total-time-per-passenger), [5.3](docs/checks.md#53-my-own-criteria), [5.4](docs/checks.md#54-standard-software-checks)).
3. **Compare with simpler schedulers**: Lowest Added Time against Nearest Car and Round Robin, on the same requests ([4.1](#41-the-three-schedulers-compared)).
4. **Say what is not checked**: the gaps and known limits, written down ([5.5](docs/checks.md#55-what-is-not-checked)). A gap found becomes a new criterion: Jenny, passed again and again by full elevators ([1.3](#13-how-lowest-added-time-meets-the-brief)), gave "no overbooking" ([5.3](docs/checks.md#53-my-own-criteria)).

![How the results are checked, in four steps. 1. Set the criteria: the brief's rules, which must hold in every run; the brief's measure, total time per passenger; my own criteria (5.1, 5.2, 5.3). For example, no elevator carries more than its capacity. 2. Check each one: tests for the brief's rules and my own criteria; GitHub runs every test on every push (5.1, 5.2, 5.3, 5.4). For example, capacity is checked after every stop. 3. Compare with simpler schedulers: Lowest Added Time against Nearest Car and Round Robin, on the same requests (4.1). For example, the same morning, run by all three. 4. Say what is not checked: the gaps and known limits, written down (5.5). For example, no real building's traffic. A dashed arrow goes from step 4 back to step 1: a gap found becomes a new criterion; Jenny's case gave “no overbooking” (5.3).](docs/figures/how-results-are-checked.svg)

The brief's rules must hold in every run; its measure, total time per passenger, is compared, not passed or failed; my own criteria come on top. 298 tests, run by GitHub on every push and pull request.

Each criterion, how it is checked, the test that checks it and its result, and what is not checked: [docs/checks.md](docs/checks.md).

[↑ Contents](#elevator-simulation)

## 6. Time spent

About 21 hours of my own time over 7 to 16 December 2026: about 16 on the project and 5 on the slides, reading and answering the questions behind every rule, design decision, line of wording and slide (about 2½ hours on the 7th, 3 on the 8th, 2¼ on the 9th, half an hour on the 10th, 2½ on the 11th, 1¾ on the 12th, 2 on the 13th, 1½ on the 14th, 2¼ on the 15th and 2¾ on the 16th). Edits to the slides and this README on 17 and 18 December are not counted. A first version of everything the brief requires was merged on the first day, about 3½ hours after the first commit; the rest went on a fix a later review led to (no overbooking, so that full elevators don't pass someone again and again), on extras I chose, such as the animation, the sky lobby (a bonus in the brief) and the slides, and on rewriting this README.

I built it with an AI coding assistant (Claude Code): 16 of the 50 rules come from the brief, in whole or in part; I settled 26 of the others, and 8 are defaults the assistant chose, open to change. The assistant wrote the code and tests under my direction, with every change reviewed before it was merged. The assistant's own work (building, testing and reviewing, between my answers) took about 2 more hours, about 2 more for the animation, and more for the work since, not measured.

[↑ Contents](#elevator-simulation)

## 7. Next steps

**Could a true optimizer do better?** Not for each call, as long as each passenger keeps the elevator shown to them: the room left is in what the brief leaves open, such as guessing where calls will come from and the order of stops. Why, and what professional systems and research show: [docs/optimizer.md](docs/optimizer.md).

**Changes to try.** Almost all the time lost against a private elevator is waiting for an elevator to come back from somewhere else; the ride itself takes only a few steps longer. These changes aim at that wait. Each one is tried on the same runs as Lowest Added Time, tuned on runs 1 to 10, checked on runs 11 to 30 that were never used for tuning, and kept only if it beats Lowest Added Time there:

- **Keep the elevators spread out**: elevators bunch up like buses on a route, leaving long gaps with none nearby. When E2 and E3 are both near floor 30, give the next call to the one that keeps them apart.
- **A zone-based scheduler**: split the building into bands of floors, each elevator serving one band and floor 1, and compare it with Lowest Added Time in the morning rush. Each round trip is shorter, so each elevator is back at floor 1 sooner.
- **Rush mode**: when the calls show a rush has started (most from floor 1, or most to floor 1), switch to rules made for it, such as sending each elevator that empties straight back to floor 1.
- **Call history**: remember where people called from in the last few minutes, send idle elevators toward those floors, and do not pull an elevator away from a busy floor to save one passenger a few steps. A trial version shortened Lowest Added Time's average total by about 5 time steps.
- **Reassignment before pickup**: lower waits, but people walking to one door would be sent to another; worth measuring against fixed assignment, although the brief assigns each call at once ([Could a true optimizer do better?](docs/optimizer.md#could-a-true-optimizer-do-better)).
- **Stops in any order**: let each elevator take its stops in the order that saves the most time, instead of sweeping. On small cases in light and normal traffic, KONE's researchers found the best waits unchanged and the best journey times 0 to 16% shorter ([Ruokokoski et al., 2016](https://sal.aalto.fi/publications/pdf-files/ejor2016_public.pdf)).
- **A hard limit on waiting** for every scheduler: once someone has waited too long, their elevator takes no one new on board until they are on, so Round Robin cannot pass them again and again either.

[↑ Contents](#elevator-simulation)

## 8. What the brief asked, and where it's answered

Every point of the brief, ✅ where it is delivered, ⚠️ where only partly and ❌ where it is not, with where to see it.

| | The brief asked for | Where to see it |
|---|---|---|
| ✅ | Destination dispatch: each passenger gives their origin and destination when they call, is assigned an elevator straight away, and cannot change their destination | [How it works](#1-how-it-works) |
| ✅ | Time in steps: one time step per floor travelled, and the simulation moves one time step at a time even when the requests skip ahead | [How it works](#1-how-it-works); `output/positions.csv` has a row for every time step |
| ⚠️ | Every passenger is served eventually: everyone, once new calls stop; while they keep coming, Lowest Added Time with 2 or more elevators got everyone on board in every case tested, but nothing proves it for every building | [How Lowest Added Time meets the brief](#13-how-lowest-added-time-meets-the-brief) |
| ✅ | Total time per passenger (wait plus travel) kept low | [Results](#4-results): Lowest Added Time has the lowest average total time in all 30 runs |
| ✅ | Each elevator's capacity and direction respected | [How it works](#1-how-it-works) and [How the results are checked](#5-how-the-results-are-checked) |
| ✅ | The number of elevators, the number of floors and the capacity can be set | [How to run it](#3-how-to-run-it): `--elevators`, `--floors`, `--capacity`; `Config` [from Python](#33-from-python) |
| ✅ | A scheduler of my choice that meets these goals | [How it works](#1-how-it-works): Lowest Added Time |
| ✅ | A function that takes a list of requests (`time,id,source,dest`) | [From Python](#33-from-python): `simulate(rows)`; or a CSV file with `python3 -m elevator run` |
| ✅ | No looking ahead in the requests beyond the current time step | [How it works](#1-how-it-works); checked in every random run ([How the results are checked](#5-how-the-results-are-checked)) |
| ✅ | A log file of every elevator's position, one row per time step from 0 | `output/positions.csv` ([How to run it](#3-how-to-run-it)) |
| ✅ | Summary statistics: min, max and average wait and total times, plus anything else notable | The summary `run` prints ([How to run it](#3-how-to-run-it)): also the median, 95th and 99th percentiles, left-behind count, best possible average, each elevator's use and the slowest passengers; for the three schedulers over 10 runs, in [4.1](#41-the-three-schedulers-compared) |
| ✅ | Bonus: a Round Robin scheduler | [Other schedulers](#12-the-other-two-schedulers), compared in [Results](#4-results) |
| ✅ | Bonus: a Nearest Car scheduler | [Other schedulers](#12-the-other-two-schedulers), compared in [Results](#4-results) |
| ❌ | Bonus: a zone-based scheduler | Not built; in [Next steps](#7-next-steps) |
| ✅ | Bonus: express elevators that skip floors | [Express elevators and a sky lobby](#44-express-elevators-and-a-sky-lobby): with the same number of elevators, slower in every traffic pattern |
| ✅ | Bonus: fairness versus efficiency | [Fairness vs efficiency: the fairness weight](#43-fairness-vs-efficiency-the-fairness-weight): the trade-off shows between Nearest Car and Round Robin; Lowest Added Time beats both on the average and on the long waits, and its weight trades the new passenger against the people already assigned |
| ✅ | A public GitHub repository with the Python code | This repository |
| ✅ | A README with how to run it, the time spent, the assumptions and trade-offs, and what I'd improve | [How to run it](#3-how-to-run-it), [Time spent](#6-time-spent), [Assumptions](#2-assumptions-simplifications-and-trade-offs), [Next steps](#7-next-steps) |
| ✅ | Optional: visualizations or statistics for the presentation | The animation pages written by [`run`](#31-run-one-simulation-run) and [`compare`](#32-compare-the-schedulers-compare) (live link at the top) and the charts in [Results](#4-results) |
