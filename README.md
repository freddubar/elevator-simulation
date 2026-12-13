# Elevator simulation

A discrete-time simulation of a **destination-dispatch** elevator system: each passenger gives their origin and destination when they call, is assigned one elevator straight away, and the building is simulated one time step at a time until everyone has arrived. Three schedulers can be compared on the same requests; the main one, **lowest added time**, gives the lowest waits and totals on every traffic pattern tried.

**The result:** on the same people in the same building, with lowest added time the average trip, wait plus travel, was 16–28% shorter than with nearest car, and in morning traffic 3 elevators under lowest added time did better than 6 under nearest car ([Results](#5-results)).

**Watch it run:** [the three schedulers side by side](https://freddubar.github.io/elevator-simulation/), replaying the same morning, evening and lunchtime traffic in your browser, with nothing to install.

**Contents**

1. [Assumptions, simplifications and trade-offs](#1-assumptions-simplifications-and-trade-offs)
2. [How it works](#2-how-it-works)
3. [How the results are checked](#3-how-the-results-are-checked)
4. [How to run it](#4-how-to-run-it)
5. [Results](#5-results)
6. [Time spent](#6-time-spent)
7. [Next steps](#7-next-steps)
8. [What the brief asked, and where it's answered](#8-what-the-brief-asked-and-where-its-answered)

## 1. Assumptions, simplifications and trade-offs

Every rule the brief leaves open is written down in [docs/assumptions.md](docs/assumptions.md) (53 rules, each with who settled it and why), with terms in [GLOSSARY.md](GLOSSARY.md). The ones that shape the results most:

- **A stop costs one time step** (doors open, people off, people on, doors close), and the boarding stop counts as waiting (assumptions [A4](docs/assumptions.md#a4 "A4: Stopping at a floor takes 1 time unit, covering the whole sequence: doors open, people get off and on, doors close. Everyone getting off or on at that floor does so within that one unit.") and [B5](docs/assumptions.md#b5 "B5: Wait time = from the passenger's request until the end of the stop where they board. Travel time = from then until the end of the stop at their destination. Total = wait + travel (the brief's total_time = wait_time + travel_time). The boarding stop counts as waiting.")). Without it every scheduler would look alike.
- **Floors 1 to n; every elevator starts at floor 1** (in a building with a sky lobby, high elevators start at the sky lobby); moving one floor takes one time step.
- **Fixed assignment**: a waiting passenger is never moved to another elevator. If their elevator arrives full they are left behind and call again, and the new call can go to any elevator (assumptions [B1](docs/assumptions.md#b1 "B1: A passenger is assigned to one elevator the moment they make a request, and the system never moves them to another elevator while they wait.") and [B3](docs/assumptions.md#b3 "B3: If a passenger's elevator arrives full, they are left behind and must call again; the new call is assigned like any new request.")).
- **Boarding order**: when not everyone fits, those who first called earliest board first; people get off before people get on.
- **Idle elevators stay where they are**, and head first toward whoever has waited longest (among callers at the same moment, the nearest); with call history on they move toward the floors people called from (see [5.6](#56-with-call-history)).
- **Bad input rows** (unknown floor, same origin and destination, repeated id, not a whole number, missing value) are skipped and listed with their reason; rows out of time order are run in time order.
- **Lowest added time's estimate** replays each elevator's route with the simulation's own rules and counts capacity, but it cannot know which elevator a left-behind passenger's next call will get; it assumes the same one (assumption [C9](docs/assumptions.md#c9 "C9: Lowest added time estimates by replaying each elevator's route with the same movement rules as the simulation (sweep.py), from the direction it is really heading, once with the new call and once without, and comparing everyone's arrival times (the new passenger's own arrival, plus everyone else's delay times the weight, C5); the same replay shows who would be left behind (C12). The replay counts capacity; someone it would leave behind is assumed to wait for the same elevator's next visit, since the replay can't know which elevator their call made again would get. A call made again is replayed with the time of the passenger's first call, as boarding uses it (B9). Ties go to the lower number (E1 first).")).

[↑ Contents](#elevator-simulation)

## 2. How it works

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
- **The brief's example**: one elevator, and a passenger going from floor 1 to floor 5 at time 0, waits 1 time step and travels 5: 6 in all.

### 2.1 Lowest added time

The scheduler, **lowest added time**: for each elevator, replay its route with and without the new passenger, using the simulation's own movement rules, and pick the elevator where the new passenger's total time plus the delay to everyone already assigned is smallest (weighted 1:1 by default; `--weight` changes it, see [the fairness weight](#52-fairness-vs-efficiency-the-fairness-weight)). In full:

```text
added time = the new passenger's time + weight × (each other passenger's delay, added up)
```

- **The weight** is 1 by default ([C5](docs/assumptions.md#c5 "C5: \"Lowest added time\" weighs the new passenger's time and the delay to others equally (1:1) by default. The weight is a setting: added time = the new passenger's estimated arrival + weight × (the sum of everyone else's estimated arrivals with the new call − without it). Any number 0 or more (not infinity); 0 counts only the new passenger's own time, 2 counts the delay to others twice. --weight W on run and compare (lowest added time only: run refuses it with another --scheduler; compare gives it to the lowest added time row, labelled lowest-added-time (weight W), and runs the other two as usual); in Python LowestAddedTime(weight=W) or scheduler_named(\"lowest-added-time\", W) (the other schedulers have no weight and ignore it). With weight 1 every result is exactly what it was before the weight existed, except where no overbooking (C12) changes a choice. When --weight is given, the summary's first line reads Scheduler: lowest-added-time (weight W).")); `--weight` changes it.
- **No overbooking**: a call never goes to an elevator where the new passenger would take the seat of someone assigned to it earlier, leaving them behind, unless every elevator would; then the lowest added time decides ([C12](docs/assumptions.md#c12 "C12: Lowest added time does not overbook: it does not assign a call to an elevator if the replay (C9) shows that someone assigned to that elevator before the call would be left behind more times with it than without; among the other elevators it picks the lowest added time (C5). If every elevator would, it picks the lowest added time among them all. The new passenger may be the one left behind: they called last. This holds at every weight; with one elevator there is no choice."); the example is in [2.3](#23-how-lowest-added-time-meets-the-brief)).
- **Call history is off** in this standard version, which every figure in this README uses except [5.6](#56-with-call-history). Switched on (`--call-history`), it adds a third part to the added time: 0.1 × the delay the choice is expected to cause people who will call soon ([C10](docs/assumptions.md#c10 "C10: Call history is off by default: each scheduler runs as in C1, C5, C8 and C9, and Results compare them that way. --call-history on run and compare switches it on for lowest added time and nearest car; run refuses it with round robin, and compare runs round robin as usual. With it on, lowest added time's added time also counts 0.1 × the next callers' delay, and nearest car picks, among its suitable elevators (C8), the one with the smallest distance + 0.1 × the next callers' delay. For each floor where people called in the last 300 time steps, the next callers' delay adds: the calls there in those steps ÷ 300 × how many steps longer the elevator would be busy with the new call × half of how many steps later the first elevator could reach that floor. An elevator could reach a floor once everyone on board or assigned to it has arrived (from the same replay as C9), then going straight there; an idle elevator at once. With one elevator it is not counted. With it on, idle elevators also move toward the floors people called from (C11).")).

Two simpler schedulers, for comparison, are under [Other schedulers](#22-the-other-two-schedulers).

An example with 2 elevators. At step 1, Anna and Ben get into E1 at floor 1, both going to floor 13. At step 4, Cara calls from floor 6, going to floor 9. The scheduler tries her in each elevator and adds up what it would cost:

![Cara's example as a tree. Step 4: Cara calls at floor 6, going to floor 9; E1 is at floor 3 going up with Anna and Ben, going to floor 13; E2 is idle at floor 1. Try E1: Cara gets on at step 8 and off at step 12, and Anna and Ben get off at step 17 instead of 15; added time 8 + 4 = 12. Try E2: Cara gets on at step 10 and off at step 14; added time 10 + 0 = 10. 10 is less than 12: Cara gets E2.](docs/figures/cara-tries.svg)

Cara arrives 2 steps later than she would have in E1, but Anna and Ben each arrive 2 steps sooner: 38 steps for the three of them instead of 40. Nearest car would have sent E1, the closer elevator already heading her way.

Where the numbers come from: for each elevator, the scheduler runs a quick what-if (the "replay"), moving a copy of that elevator by the simulation's own rules until everyone in it has arrived, once with Cara and once without, and compares when each person arrives. It counts only people who have already called (here Anna, Ben and Cara) and never sees a later call, so a crowd calling a moment later can still make a choice look wrong afterwards.

### 2.2 The other two schedulers

Two simpler schedulers, run on exactly the same requests and compared with lowest added time in [Results](#5-results):

- **Nearest car**: the closest elevator that is idle or already heading toward the passenger in their direction.
- **Round robin**: E1, E2, E3, E1, ...

### 2.3 How lowest added time meets the brief

The brief sets the scheduler three goals and one rule:

- **Minimise each passenger's total time**: each call goes to the elevator where it adds the least to everyone's total time. On the same people, the average trip was 16–28% shorter than with nearest car, and lowest added time had the lowest average in all 30 test traffics ([Results](#5-results)).
- **Honour capacity and direction**: the elevators follow those rules whatever the scheduler decides, and every random run checks them ([How the results are checked](#3-how-the-results-are-checked)). The estimate replays the same rules, so it knows when an elevator will arrive full.
- **Never look ahead**: each call is assigned at the time step it is made, seeing only the calls made so far; every random run checks this too.
- **Serve every passenger eventually**: no overbooking, in [2.1](#21-lowest-added-time). Below is the case it is there for, and how round robin fails it.

**Someone whose elevator keeps arriving full** ([watch it](https://freddubar.github.io/elevator-simulation/passed-over/?follow=Pia)):

- **The building**: 2 elevators of capacity 4, 10 floors.
- **The crowd**: 8 people call from floor 2 at time 0 and every 18 time steps until time 1,000, all going to floor 10. 18 steps is one elevator's round trip, so whenever an elevator is back at floor 2, a new group is waiting there.
- **Pia** calls from floor 3 at time 1, also going to floor 10.

![The animation page at time 4, round robin on the left and lowest added time on the right: in both, the two elevators leave floor 2 full with 4 people each and pass Pia, waiting at floor 3.](docs/figures/passed-over-4.png)

![The animation page at time 22: under round robin Pia has just been left behind again and is still waiting at floor 3; under lowest added time she has got on E1 at floor 3, riding to floor 10.](docs/figures/passed-over-22.png)

- **Round robin passes her again and again.** It hands out calls in turn (E1, E2, E1, E2), so 4 of each group go to each elevator. Both fill up at floor 2 and pass Pia full. On the way down they cannot take her: she is going up, and a passenger boards only an elevator going their way ([B2](docs/assumptions.md#b2 "B2: A passenger boards only an elevator that is heading their way (or idle). If their elevator stops on their floor going the other way, they stay and wait for it to come back.")). She waits 1,008 time steps, until the groups stop; if they went on to time 3,000, she would wait 3,006.
- **Lowest added time gets her on board.** This is the standard version from [2.1](#21-lowest-added-time), call history off. Pia calls at time 1, after the first group has filled both elevators, so she is the one who waits, and E1 passes her full at time 4. From then on she is assigned to E1, and no overbooking means no newcomer is sent to E1 to take her place:

  | At time 18, the second group of 8 calls at floor 2 | E1 | E2 |
  |---|---|---|
  | Assigned earlier, still waiting | Pia, at floor 3 | nobody |
  | Seats left for the group up to floor 10 | 3 | 4 |
  | How many of the group are sent there | 3 | 5 |

  The 5th sent to E2 is the one left behind at floor 2 and takes a later trip: sent to E1, they would have taken Pia's seat. She boards E1 at time 22, having waited 21 time steps, and still 21 if the groups go on to time 3,000.
- **Where it cannot help**: with a single elevator no scheduler can help her: there is no other elevator to send newcomers to.

[↑ Contents](#elevator-simulation)

## 3. How the results are checked

The results are checked in four steps. These are the steps AI evaluation guides recommend.

1. **Set the criteria**: the brief's rules, which must hold in every run ([3.1](#31-the-briefs-rules-they-must-hold-in-every-run)); the brief's measure, total time per passenger ([3.2](#32-the-briefs-measure-total-time-per-passenger)); my own criteria ([3.3](#33-my-own-criteria)).
2. **Check each one**: tests for the brief's rules and my own criteria, run by GitHub on every push ([3.1](#31-the-briefs-rules-they-must-hold-in-every-run), [3.2](#32-the-briefs-measure-total-time-per-passenger), [3.3](#33-my-own-criteria), [3.4](#34-standard-software-checks)).
3. **Compare with simpler schedulers**: lowest added time against nearest car and round robin, on the same requests ([5.1](#51-the-three-schedulers-compared)).
4. **Say what is not checked**: the gaps and known limits, written down ([3.5](#35-what-is-not-checked)). A gap found becomes a new criterion: Pia, passed again and again by full elevators ([2.3](#23-how-lowest-added-time-meets-the-brief)), gave "no overbooking" ([3.3](#33-my-own-criteria)).

![How the results are checked, in four steps. 1. Set the criteria: the brief's rules, which must hold in every run; the brief's measure, total time per passenger; my own criteria (3.1, 3.2, 3.3). For example, no elevator carries more than its capacity. 2. Check each one: tests for the brief's rules and my own criteria; GitHub runs every test on every push (3.1, 3.2, 3.3, 3.4). For example, capacity is checked after every stop. 3. Compare with simpler schedulers: lowest added time against nearest car and round robin, on the same requests (5.1). For example, the same morning, run by all three. 4. Say what is not checked: the gaps and known limits, written down (3.5). For example, no real building's traffic. A dashed arrow goes from step 4 back to step 1: a gap found becomes a new criterion; Pia's case gave “no overbooking” (3.3).](docs/figures/how-results-are-checked.svg)

The brief's rules must hold in every run; its measure, total time per passenger, is compared, not passed or failed; my own criteria come on top. 273 tests, run by GitHub on every push and pull request.

3.1, 3.2 and 3.3 use one table: the criterion, how it is checked, the test that checks it (the link opens the test in the code), and the result: ✅ holds, ⚠️ partly, ❌ not done.

### 3.1 The brief's rules: they must hold in every run

**Every random run** below is one of 150 small buildings the computer makes up (up to 4 elevators, 15 floors and 20 passengers), run under every scheduler, again with the sky lobby option where a building is big enough for one, and again with call history on for lowest added time and nearest car.

| Criterion | How it is checked | Test | Result |
|---|---|---|---|
| **Every passenger is served eventually** | Every random run: everyone arrives. The crowd test: in 30 made-up buildings like Pia's ([2.3](#23-how-lowest-added-time-meets-the-brief)), a crowd keeps filling every elevator while one passenger waits above it; the crowd is made to last 3 times longer, and that passenger's wait must not grow. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold")<br>[`test_served_eventually.py` › under lowest added time a longer crowd never makes the lone passenger wait longer](tests/test_served_eventually.py#L44 "test_under_lowest_added_time_a_longer_crowd_never_makes_the_lone_passenger_wait_longer") | ✅ Everyone arrives in every run. ⚠️ Lowest added time passes the crowd test in all 30 buildings; round robin fails it in 18, nearest car in 2 ([Known limits](#57-known-limits)). These are the cases tested: no test proves it for every building. |
| **No elevator carries more than its capacity** | Every random run, after every stop. By hand: a full elevator leaves the latest callers behind, and they call again. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold")<br>[`test_simulation.py` › a full elevator leaves the latest callers behind and they call again](tests/test_simulation.py#L193 "test_a_full_elevator_leaves_the_latest_callers_behind_and_they_call_again") | ✅ |
| **Direction**: a passenger boards only an elevator going their way, and rides only toward their floor | Every random run: on every ride, the elevator only moves toward the floor where the passenger gets off. By hand: an elevator going up passes someone going down, who boards it on its way back. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold")<br>[`test_simulation.py` › elevator going up passes a passenger going down and collects them on the way back](tests/test_simulation.py#L44 "test_elevator_going_up_passes_a_passenger_going_down_and_collects_them_on_the_way_back") | ✅ |
| **An elevator assigned straight away; the destination cannot change** | Every random run: each passenger's call reaches the scheduler at the time step of their request, and each passenger gets off at the destination they gave. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold") | ✅ |
| **Never looks ahead** in the requests | Every random run: the scheduler is watched, and is never shown a call before its time. By hand: with the requests out of time order in the file, it still sees each one only at its time. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold")<br>[`test_simulation.py` › scheduler sees calls from an unsorted file only at their time](tests/test_simulation.py#L178 "test_scheduler_sees_calls_from_an_unsorted_file_only_at_their_time") | ✅ |
| **One time step at a time, with a positions log row for every step from 0** | Every random run: elevators move at most one floor per step. By hand: the positions log has every elevator at every step. From the command line: the brief's sample writes the positions log. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold")<br>[`test_simulation.py` › positions have every elevator at every step and events record each assignment boarding and arrival](tests/test_simulation.py#L99 "test_positions_have_every_elevator_at_every_step_and_events_record_each_assignment_boarding_and_arrival")<br>[`test_command_line.py` › brief sample writes both logs and prints the required summary](tests/test_command_line.py#L18 "test_brief_sample_writes_both_logs_and_prints_the_required_summary") | ✅ |
| **Summary: min, max and average wait and total times** | Every random run: the summary matches each passenger's own times. By hand: on small cases worked out on paper. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold")<br>[`test_simulation.py` › summary has min max and average wait and total time](tests/test_simulation.py#L114 "test_summary_has_min_max_and_average_wait_and_total_time") | ✅ |
| **The number of elevators, floors and capacity can be set; a function takes a list of requests** | By hand: settings below 1 elevator, 2 floors or capacity 1 are refused; a plain list of requests runs. | [`test_simulation.py` › settings must have at least one elevator two floors and room for one](tests/test_simulation.py#L69 "test_settings_must_have_at_least_one_elevator_two_floors_and_room_for_one")<br>[`test_simulation.py` › simulation can be called with plain request tuples and default settings](tests/test_simulation.py#L123 "test_simulation_can_be_called_with_plain_request_tuples_and_default_settings") | ✅ |

### 3.2 The brief's measure: total time per passenger

The brief's measure is compared, not passed or failed: lowest added time against nearest car and round robin, and how far to trust that comparison, are in [5.1](#51-the-three-schedulers-compared). The tests here check only that the comparison is fair and that its figures are right.

| Criterion | How it is checked | Test | Result |
|---|---|---|---|
| **Every scheduler gets the same passengers** | Each scheduler's row in the comparison matches running it on the very same requests. | [`test_command_line.py` › compare runs every scheduler on the same requests](tests/test_command_line.py#L153 "test_compare_runs_every_scheduler_on_the_same_requests")<br>[`test_command_line.py` › compare over many seeds summarises each scheduler across the runs](tests/test_command_line.py#L227 "test_compare_over_many_seeds_summarises_each_scheduler_across_the_runs") | ✅ |
| **The percentiles, the slowest passengers and the best possible total are worked out right** | On small cases worked out by hand. | [`test_simulation.py` › summary has median and 95th percentile of wait and total time](tests/test_simulation.py#L505 "test_summary_has_median_and_95th_percentile_of_wait_and_total_time")<br>[`test_simulation.py` › summary has the 99th percentile of wait and total time](tests/test_simulation.py#L664 "test_summary_has_the_99th_percentile_of_wait_and_total_time")<br>[`test_simulation.py` › summary lists the slowest passengers with their total times](tests/test_simulation.py#L529 "test_summary_lists_the_slowest_passengers_with_their_total_times")<br>[`test_simulation.py` › summary has the best possible average total time](tests/test_simulation.py#L554 "test_summary_has_the_best_possible_average_total_time") | ✅ |
| **Call history is also run on traffics kept back** | The experiment runs each setting on the seeds used to pick it and again on seeds kept back (from 21), and the test checks both tables. | [`test_experiments.py` › the call history experiment runs each share for both schedulers on the tuning seeds and on seeds kept for checking](tests/test_experiments.py#L262 "test_the_call_history_experiment_runs_each_share_for_both_schedulers_on_the_tuning_seeds_and_on_seeds_kept_for_checking") | ✅ |

### 3.3 My own criteria

Not asked by the brief. Five were set on the first day, 7 December; fairness came on the 8th, and no overbooking on the 12th, after Pia's case.

| Criterion | How it is checked | Test | Result |
|---|---|---|---|
| **No overbooking**: a call never takes the seat of someone assigned earlier ([C12](docs/assumptions.md#c12 "C12: Lowest added time does not overbook: it does not assign a call to an elevator if the replay (C9) shows that someone assigned to that elevator before the call would be left behind more times with it than without; among the other elevators it picks the lowest added time (C5). If every elevator would, it picks the lowest added time among them all. The new passenger may be the one left behind: they called last. This holds at every weight; with one elevator there is no choice.")). *Why:* Pia, further along, was passed by full elevators again and again ([2.3](#23-how-lowest-added-time-meets-the-brief)). | By hand: a call is not sent to an elevator where it would leave someone assigned earlier behind; and the crowd test ([3.1](#31-the-briefs-rules-they-must-hold-in-every-run)). | [`test_simulation.py` › a call is not given an elevator where it would leave behind someone assigned earlier](tests/test_simulation.py#L612 "test_a_call_is_not_given_an_elevator_where_it_would_leave_behind_someone_assigned_earlier")<br>[`test_served_eventually.py` › under lowest added time a longer crowd never makes the lone passenger wait longer](tests/test_served_eventually.py#L44 "test_under_lowest_added_time_a_longer_crowd_never_makes_the_lone_passenger_wait_longer") | ✅ |
| **Fairness: the slowest people, not only the average**. *Why:* most passengers fast, and nobody left far behind. | The 95th and 99th percentile and the worst wait in every summary; the fairness weight in [5.2](#52-fairness-vs-efficiency-the-fairness-weight). | [`test_simulation.py` › summary has the 99th percentile of wait and total time](tests/test_simulation.py#L664 "test_summary_has_the_99th_percentile_of_wait_and_total_time")<br>[`test_readme.py` › the fairness weight section quotes its chart](tests/test_readme.py#L88 "test_the_fairness_weight_section_quotes_its_chart") | Measured, not passed or failed ([5.2](#52-fairness-vs-efficiency-the-fairness-weight)). |
| **Same seed, same result**. *Why:* so every result can be run again. | The same seed gives the same requests. | [`test_traffic.py` › the same seed gives the same requests and another seed differs](tests/test_traffic.py#L9 "test_the_same_seed_gives_the_same_requests_and_another_seed_differs") | ✅ |
| **A bad input row is skipped, with its reason**. *Why:* one bad row shouldn't block the whole simulation. | By hand and from the command line: a messy file runs its good rows and lists the bad ones. | [`test_simulation.py` › a bad row is skipped with its reason and the other rows run as normal](tests/test_simulation.py#L170 "test_a_bad_row_is_skipped_with_its_reason_and_the_other_rows_run_as_normal")<br>[`test_command_line.py` › a messy file runs its good rows and lists bad rows by their place after the header](tests/test_command_line.py#L51 "test_a_messy_file_runs_its_good_rows_and_lists_bad_rows_by_their_place_after_the_header") | ✅ |
| **The engine stays within 850 lines**. *Why:* so every line can be explained. | The size test. | [`test_size.py` › the engine has at most 850 lines](tests/test_size.py#L14 "test_the_engine_has_at_most_850_lines") | ✅ |
| **The README and slides match the code**. *Why:* figures drift as the code changes. | Counts, the fairness weight table, the tables in 5.1, 5.3 and 5.5 re-run, examples re-run, every link. | [`test_readme.py`](tests/test_readme.py), [`test_slides.py`](tests/test_slides.py) | ⚠️ The tables in 5.4 and 5.6 are copied from their commands, not re-run. |
| **Every rule has a test that fails without it**. *Why:* reviews broke rules with every test still passing. | Each test that passed on its first run was checked by breaking the code on purpose, and the reviews try more breaks. | — (pull requests list the breaks tried, such as [#20](https://github.com/freddubar/elevator-simulation/pull/20)) | ⚠️ By hand, not by a test. |

### 3.4 Standard software checks

All the tests, sorted by what they check; each test is counted once, so the rows add up to the total above.

| What is tested | How | How many | Test files | For example | What it does not prove |
|---|---|---|---|---|---|
| **The rules engine** | By hand: a few passengers; every position, stop and time is worked out on paper from the rules, and each scheduler must pick the elevator its rule names. | 122 | [`test_simulation.py`](tests/test_simulation.py), [`test_sky_lobby.py`](tests/test_sky_lobby.py) | The brief's sample: passenger 1 takes 52 time steps, passenger 3 takes 40, passenger 2 takes 38. | That the rules are the right ones, or that a scheduler is good. |
| **The rules engine** | At random: the computer makes up 150 small buildings at random, runs every scheduler in each, and after every run checks the rules that must always hold (listed below); then again with the sky lobby option on, where a building is big enough for one (3 elevators and 4 floors or more), and again with call history on for lowest added time and nearest car. Also the crowd test (3.1). | 11 | [`test_invariants.py`](tests/test_invariants.py), [`test_served_eventually.py`](tests/test_served_eventually.py) | In no run does an elevator carry more than its capacity, and everyone arrives. | Bigger buildings (more than 4 elevators, 15 floors or 20 passengers), and how long anyone waits beyond the crowd test's buildings (see [Known limits](#57-known-limits)). |
| **The traffic generator** | The same seed always gives the same requests, and each pattern has its shape. | 19 | [`test_traffic.py`](tests/test_traffic.py) | In the morning, most trips start at floor 1 going up. | That the traffic is like a real building's: its shares are assumptions ([D7](docs/assumptions.md#d7 "D7: The algorithms are compared on three generated traffic patterns plus the brief's 3-row sample: morning (about 80% of trips start at floor 1 going up), evening (most trips go down to floor 1) and lunchtime (people going out to lunch and coming back: in the first half of the period about 80% of trips go down to floor 1, in the second half about 80% start at floor 1 going up; the one going back up is not tied to anyone who went down, since the elevators see only the flow). Generation uses a fixed random seed so results can be repeated. How: call times are drawn at random across the period (at lunchtime, the lobby trips' within their half; with an odd number of steps the middle step belongs to both halves); in every pattern the other 20% of trips are random floor-to-floor, at any time; each pattern draws its own random numbers, so morning and evening are independent samples; ids are p1, p2, … in time order, zero-padded to the width of the passenger count (p001–p300 for 300); at least 1 passenger, 1 time step and 2 floors. The random 20% can also start or end at floor 1, so in a very small building the share is higher (morning, 2 floors: about 90%; 60 floors: about 80%). python -m elevator compare runs all three patterns by default with 300 passengers over 1,800 time steps and seed 1 (--pattern, --passengers, --duration, --seed to change), or the requests in a CSV file (not both), and then says how many rows were skipped. --seeds N runs N traffics (seeds --seed to --seed+N-1) and shows, for each scheduler, the average over the runs, the lowest and highest run, the average 95th percentile, and in how many runs it had the lowest average (ties count for each); at least 1 run, and not together with a CSV file.")). |
| **What is shown**: the command line, tables, charts and animation pages | Each shows the engine's own figures in the approved wording, and refuses settings it cannot run. | 83 | [`test_animation_in_browser.py`](tests/test_animation_in_browser.py), [`test_animation_page.py`](tests/test_animation_page.py), [`test_charts.py`](tests/test_charts.py), [`test_command_line.py`](tests/test_command_line.py), [`test_experiments.py`](tests/test_experiments.py) | Each row of the comparison table equals that scheduler's own run on the same requests. | How a page looks: that is checked by eye on screenshots. The 14 that play a page in Chrome are skipped on a computer without Chrome. |
| **The README, the slides and the engine's size** | Their figures are checked against the code, a fresh run of their commands or the README; every link leads somewhere, including each check in section 3 to its test and each rule to its row, with the rule's text on hover; the engine stays within 850 lines. | 38 | [`test_readme.py`](tests/test_readme.py), [`test_slides.py`](tests/test_slides.py), [`test_size.py`](tests/test_size.py) | The total at the top of section 3 is the real number of tests. | That the tables in 5.4 and 5.6 match a fresh run: they are copied from the commands they name. |

- **The rules that must always hold** (`tests/test_invariants.py`): everyone arrives; elevators move at most one floor per step and stay within the floors they stop at; no elevator carries more than its capacity; people board at their origin and get off at their destination (or change at floor 1 or the sky lobby) with the elevator there; on every ride, the elevator only moves toward the floor where the passenger gets off; nobody is faster than a private elevator; each passenger's wait is all their waits added; the summary matches the passenger records and the events log; no scheduler sees a call before its time.
- **How much of the engine the tests run**: 517 of the 522 lines the measuring tool counts (99%), measured on 10 December. The 5 left are safety exits (a run with no passengers, an elevator with nowhere left to go) and the two-line hand-over to the command line, whose tests run it as a separate program. To measure it again: `pip install coverage`, then `coverage run --source=elevator -m pytest` and `coverage report`. The measuring tool slows every test down, so the slowest ones, such as the overload test, can run past their 10-second limit and fail; that is expected.
- **Tests that catch breaks**: each test that passed on its first run was checked by breaking the code on purpose and seeing it fail. Most pull requests that add tests list the breaks tried: [#20](https://github.com/freddubar/elevator-simulation/pull/20) lists twelve, such as an elevator carrying one more than its capacity and a passenger boarding against the elevator's direction.

### 3.5 What is not checked

- **That everyone is served eventually, in every building**: in every run the tests make, everyone arrives. The hard case is someone like Pia ([2.3](#23-how-lowest-added-time-meets-the-brief)), passed again and again while new callers fill the elevators: the crowd test makes up 30 such buildings, and under lowest added time that passenger's wait does not grow when the crowd lasts 3 times longer, in all of them; but a test only tries cases, so nothing proves it for every building ([Known limits](#57-known-limits)).
- **The rules in bigger buildings**: the check after every run of the rules that must always hold covers only the random buildings, kept small so that all 150 run in seconds; buildings with more than 4 elevators, 15 floors or 20 passengers, such as section 5's 60 floors and 300 passengers, are not checked this way. A mistake that shows only with many passengers, such as a long queue at one floor, would not be caught.
- **Real traffic**: the passengers in the results are made up by the program, with shares that are assumptions ([D7](docs/assumptions.md#d7 "D7: The algorithms are compared on three generated traffic patterns plus the brief's 3-row sample: morning (about 80% of trips start at floor 1 going up), evening (most trips go down to floor 1) and lunchtime (people going out to lunch and coming back: in the first half of the period about 80% of trips go down to floor 1, in the second half about 80% start at floor 1 going up; the one going back up is not tied to anyone who went down, since the elevators see only the flow). Generation uses a fixed random seed so results can be repeated. How: call times are drawn at random across the period (at lunchtime, the lobby trips' within their half; with an odd number of steps the middle step belongs to both halves); in every pattern the other 20% of trips are random floor-to-floor, at any time; each pattern draws its own random numbers, so morning and evening are independent samples; ids are p1, p2, … in time order, zero-padded to the width of the passenger count (p001–p300 for 300); at least 1 passenger, 1 time step and 2 floors. The random 20% can also start or end at floor 1, so in a very small building the share is higher (morning, 2 floors: about 90%; 60 floors: about 80%). python -m elevator compare runs all three patterns by default with 300 passengers over 1,800 time steps and seed 1 (--pattern, --passengers, --duration, --seed to change), or the requests in a CSV file (not both), and then says how many rows were skipped. --seeds N runs N traffics (seeds --seed to --seed+N-1) and shows, for each scheduler, the average over the runs, the lowest and highest run, the average 95th percentile, and in how many runs it had the lowest average (ties count for each); at least 1 run, and not together with a CSV file."): in the morning, about 80% of trips start at floor 1); nothing checks that the schedulers would rank the same on a real building's recorded calls.
- **How close to the best possible schedule**: trips take about twice as long as with a private elevator for each passenger, but nobody has worked out the best any real schedule could do with 3 elevators, so how much better a scheduler could get is unknown; finding out is the first next step ([7.1](#71-first-find-out-how-much-better-it-could-get)).
- **How a page looks**: the tests check the figures and words on the animation pages and charts, and the charts' colours and font, but not the layout, for example two labels drawn over each other; that is checked by eye on screenshots.

[↑ Contents](#elevator-simulation)

## 4. How to run it

Python 3.11 or later; the simulation uses the standard library only. Check with `python3 --version`; if it is older (macOS ships 3.9), install a newer one (for example `brew install python@3.11`) and use `python3.11` in place of `python3` below.

```sh
git clone https://github.com/freddubar/elevator-simulation.git
cd elevator-simulation
```

Everything runs from that folder as `python3 -m elevator` followed by one of four commands:

| Command | What it does | What you get | Time |
|---|---|---|---|
| [`run FILE`](#41-run-one-simulation-run) | runs one simulation on the requests in a CSV file | a summary on screen; two logs and an animation page in `output/` | under a second |
| [`compare`](#42-compare-the-schedulers-compare) | runs the three schedulers on exactly the same people | one table per traffic pattern; `output/compare.html` | about a second |
| [`experiment NAME`](#43-try-one-setting-at-several-values-experiment) | runs one setting at several values on 10 random traffics per pattern | tables of averages, the source of the figures in [Results](#5-results) | 3 to 45 seconds |
| [`charts`](#44-redraw-the-readmes-charts-charts) | runs the experiments behind the README's four charts again and redraws them | four SVG files in `docs/figures/` | about 45 seconds |

### 4.1 Run one simulation: `run`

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

- `positions.csv`: one row per time step from 0, with every elevator's floor (`time,E1,E2,E3`), as the brief asks.
- `events.csv`: one row per thing that happened to a passenger (`assigned`, `boarded`, `left_behind`, `arrived`), so any passenger's trip can be checked by hand.
- `animation.html`: the run replayed step by step; double-click it to open it in a browser (it works offline). Each elevator is a square with the number of people on board, people waiting are dots by the door of the elevator they were given, and the counters and latest events are under the building; `?t=500` at the end of the page's address opens it paused at step 500.

| Option | Default | |
|---|---|---|
| `--elevators N` | 3 | number of elevators |
| `--floors N` | 60 | floors 1 to N; floor 1 is the ground floor |
| `--capacity N` | 10 | most passengers in one elevator |
| `--scheduler NAME` | `lowest-added-time` | or `nearest-car`, `round-robin` |
| `--weight W` | 1 | lowest added time only: how much the delay to people already assigned counts (0 = not at all, 2 = twice) |
| `--call-history` | off | lowest added time and nearest car: use where people called from in the last 300 time steps (see [5.6](#56-with-call-history)) |
| `--out-dir DIR` | `output` | where the two logs and the animation page go |

### 4.2 Compare the schedulers: `compare`

```sh
python3 -m elevator compare
```

Runs lowest added time, nearest car and round robin on exactly the same people: 300 people calling over 1,800 time steps in a 60-floor building with 3 elevators, once for each traffic pattern (morning, evening, lunchtime). It prints one table per pattern; the morning one:

```text
Traffic: morning, 300 passengers over 1800 time steps, seed 1 (3 elevators, 60 floors, capacity 10)
scheduler          avg wait  p95 wait  avg total  vs best  p95 total  max total  left behind
lowest-added-time     26.15        58      58.64    1.93x        106        138            0
nearest-car           45.65       117      77.86    2.56x        158        193            1
round-robin           53.90       110      85.59    2.82x        152        173            0
Best possible average total: 30.37 (each passenger with their own elevator)
```

"vs best" says how many times longer an average trip takes than the best possible one, where every passenger has their own elevator waiting at their floor; [Results](#5-results) explains it with an example.

It also writes `output/compare.html`, the page published at the link at the top: the three schedulers replaying the same people side by side on one clock, a switch between the traffic patterns, and a "Follow:" box where a passenger id shows that person's trip under each scheduler; clicking a line in the latest events does the same, and `?follow=p102` at the end of the address opens the page following p102.

| Add | What changes |
|---|---|
| `--pattern morning --passengers 500 --seed 2` | one pattern only, 500 people, another random traffic (the same seed always gives the same people) |
| `examples/brief_sample.csv`, or any CSV file | the requests in that file instead of generated people |
| `--seeds 10` | 10 random traffics per pattern, summarised in one row per scheduler: its average, lowest and highest run, and how often it was best; no page |
| `--weight 0` | lowest added time ignores the delay to people already assigned ([5.2](#52-fairness-vs-efficiency-the-fairness-weight)) |
| `--call-history` | lowest added time and nearest car use where people called from recently ([5.6](#56-with-call-history)) |
| `--sky-lobby 30 --elevators 6` | lowest added time only, without and with a sky lobby at floor 30; writes `output/sky-lobby.html` instead ([5.5](#55-express-elevators-and-a-sky-lobby)) |

### 4.3 Try one setting at several values: `experiment`

```sh
python3 -m elevator experiment weights
```

Runs one setting at several values, each value on the same 10 random traffics per pattern, and prints a table per pattern with each figure averaged over the 10 runs. The morning table of `weights`:

```text
Traffic: morning, 300 passengers over 1800 time steps, seeds 1-10 (3 elevators, 60 floors, capacity 10)
weight  avg total  p95 wait  p99 wait  worst wait
0           58.33      58.0      76.0       104.8
0.25        58.18      57.3      72.5        92.5
0.5         58.44      57.5      69.6        83.5
1           58.69      58.2      70.2        82.2
2           59.14      60.1      74.2        96.1
4           62.91      71.0      87.0       106.3
8           68.14      82.3      96.2       107.1
```

| Experiment | What it changes | Read in |
|---|---|---|
| `weights` | lowest added time's fairness weight, from 0 to 8 | [5.2](#52-fairness-vs-efficiency-the-fairness-weight) |
| `elevators` | 1 to 6 elevators, every scheduler | [5.3](#53-elevators-needed) |
| `load` | 100 to 600 people, every scheduler | [5.4](#54-breaking-point) |
| `sky-lobby` | 3 and 6 elevators, without and with a sky lobby at floor 30, lowest added time | [5.5](#55-express-elevators-and-a-sky-lobby) |
| `call-history` | how much of the next callers' delay counts (0 is call history off, 0.1 on), lowest added time and nearest car; then again on 10 more traffics per pattern, kept for checking | [5.6](#56-with-call-history) |

`--pattern`, `--seeds`, `--passengers`, `--duration` and the building options change the traffics, and `--loads 50,100,150` the loads `load` tries. The runs are shared out over the computer's cores.

### 4.4 Redraw the README's charts: `charts`

```sh
python3 -m elevator charts
```

Runs the experiments behind the README's four charts again and redraws them in `docs/figures/`, replacing the ones there: the fairness weight chart in [5.2](#52-fairness-vs-efficiency-the-fairness-weight) and the morning, evening and lunchtime wait charts in [5.4](#54-breaking-point). `--seeds 20` averages over 20 traffics instead of 10, and `--out-dir DIR` writes them elsewhere. Each point of a wait chart is the average of the runs' percentiles, not a percentile of every passenger pooled. The code that draws them uses only the standard library.

### 4.5 From Python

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

### 4.6 Tests

```sh
python3 -m pip install ".[test]"
python3 -m pytest          # about 3 minutes (the Chrome ones are skipped without Chrome)
```

### 4.7 Where the code is

Two packages ([docs/design.md](docs/design.md)). `elevator/` is the rules engine: 845 lines of Python in all, kept within 850 by a test. `elevator_tools/` holds everything that uses the engine without changing its rules: the command line, the comparisons and experiments that run it many times, the tables and logs, the charts and the animation pages. The engine imports nothing from it apart from the two-line hand-over to the command line.

![How a run goes through the code. cli.py reads your command, and your CSV file if you give one; otherwise traffic.py makes random people from a seed. inputs.py checks every row and skips a bad one with its reason. simulation.py, the clock, then repeats at every time step until everyone has arrived: 1. schedulers.py gives each new call an elevator; 2. sweep.py moves each elevator one step: stops, boards, leaves behind; 3. simulation.py records every elevator's floor and keeps the events. model.py holds the records they pass around. The result, every elevator's floor at every step, every event, each passenger's trip and the summary, goes to reports.py (summary and tables, positions.csv, events.csv), animation.py (animation.html, compare.html), comparison.py (compare --seeds), experiments.py (experiment) and charts.py (the README's charts, from experiments.py).](docs/figures/code-layout.svg)

```text
elevator/               the rules engine: everything that decides what happens in the building
  model.py              the records the other files pass around: a request, a call, an event, one passenger's trip, the summary
  inputs.py             checks each input row and skips a bad one with its reason (a floor outside the building, the same floor twice)
  simulation.py         the clock: at each time step it hands that step's calls to the scheduler, moves every elevator, records what happened
  schedulers.py         decides which elevator gets each call: lowest added time, nearest car or round robin
  sweep.py              how one elevator moves in one time step: where it goes next, when it stops, who gets on, who is left behind
  traffic.py            makes random morning, evening or lunchtime people from a seed: the same seed, the same people
  __main__.py           two lines that hand `python3 -m elevator` over to the command line
  __init__.py           one line
elevator_tools/         everything that uses the engine without changing its rules
  cli.py                the command line: reads the command and its options and calls the files above
  reports.py            turns results into text: the summary, the compare and experiment tables, positions.csv and events.csv
  comparison.py         each scheduler's figures over several runs (compare --seeds): average, lowest and highest run, how often best
  experiments.py        runs one setting at several values on the same traffics, averages each value's figures, finds the breaking point
  charts.py             draws the experiment figures as the README's charts
  page_shots.py         takes the README's screenshots of the animation page (2.3) in headless Chrome
  animation.py          works out what every time step of a run looks like: elevators, waiting people, counters, events
  animation_page.html   the page that draws those time steps in the browser
  __init__.py           one line
```

[↑ Contents](#elevator-simulation)

## 5. Results

### 5.1 The three schedulers compared

`python3 -m elevator compare --seeds 10`: 10 random traffics per pattern (300 passengers over 1,800 time steps each, 3 elevators, 60 floors, capacity 10). Average total time over the 10 runs, the lowest and highest run, and how it compares with the best possible:

| Traffic | Scheduler | Avg total | Lowest run | Highest run | vs best | Avg 95th pct total | Best in |
|---|---|---|---|---|---|---|---|
| Morning | **lowest added time** | **58.69** | 57.00 | 61.61 | **1.95x** | **104.5** | **10 of 10** |
| | nearest car | 82.02 | 77.86 | 89.65 | 2.73x | 162.6 | 0 of 10 |
| | round robin | 86.48 | 83.59 | 90.87 | 2.88x | 151.9 | 0 of 10 |
| Evening | **lowest added time** | **61.00** | 57.01 | 64.14 | **2.07x** | **123.1** | **10 of 10** |
| | nearest car | 72.75 | 70.19 | 79.38 | 2.46x | 159.3 | 0 of 10 |
| | round robin | 85.92 | 82.71 | 91.26 | 2.91x | 150.3 | 0 of 10 |
| Lunchtime | **lowest added time** | **59.84** | 57.06 | 63.26 | **1.99x** | **111.9** | **10 of 10** |
| | nearest car | 78.23 | 66.45 | 86.83 | 2.60x | 164.2 | 0 of 10 |
| | round robin | 87.22 | 83.27 | 91.50 | 2.89x | 150.2 | 0 of 10 |

What "vs best" means: each scheduler's average total time divided by the best possible average total, so it says how many times longer a trip takes than it would at best. At best, a passenger has a private elevator already waiting at their floor, and their trip takes the floors they travel plus 2 steps, one to get on and one to get off: from floor 1 to floor 13, 12 + 2 = 14 steps. Averaged over the passengers, the best possible average total is 30.04 for morning, 29.51 for evening and 30.14 for lunchtime traffic. So lowest added time's 1.95x in the morning is 58.69 ÷ 30.04: a morning trip takes about twice as long as with a private elevator, and under round robin (2.88x) nearly three times as long. No scheduler can reach 1.00x, since 3 elevators cannot give each of 300 passengers their own; how close one could really get is in [Next steps](#7-next-steps).

Reading:

- Lowest added time has the lowest average in all 30 runs. Even its highest run beats the other schedulers' lowest run on every pattern, so the lead is not the luck of one traffic.
- Compared with a private elevator (the "vs best" column), the average trip takes about twice as long under lowest added time, 2.5 to 2.7 times as long under nearest car, and about 2.9 times as long under round robin.
- A trip under lowest added time is on average 12 to 23 steps shorter than under nearest car, and 25 to 28 steps shorter than under round robin.
- Its 95th percentile total time is the lowest too, so the gain is not bought by making a few people take much longer.
- Nearest car looks only at distance, not at how many stops an elevator already has, so a close but busy elevator can still be the slowest choice for everyone.
- Round robin ignores where elevators are, so its average is worst, but it shares passengers out evenly and its worst cases are similar to nearest car's.
- **More random days give the same answer** (a small Monte Carlo check): over 50 random traffics per pattern instead of 10 (`python3 -m elevator compare --seeds 50`), the ranking is the same, lowest added time is best in all 150 runs, and every average total time is within 1.3% of the figure in the table.

**How far to trust this comparison.** Each row is a question to ask before trusting it.

| Question | How it is checked | Answer |
|---|---|---|
| **Is it better than simpler schedulers?** | Nearest car and round robin get exactly the same passengers, at the same times. | Yes: the lowest average total time in the morning, evening and lunchtime. |
| **Could it be the luck of one run?** | 10 random traffics per pattern, then 50. | Unlikely. It is fastest in all 30 runs, where even its slowest run beats the others' fastest, and in all 150. |
| **Can anyone get the same numbers?** | Each random traffic comes from a seed, a number that always gives the same passengers; the tests re-run the tables in 5.1, 5.3 and 5.5, and with them the result at the top of this README. | Partly. The tables in 5.4 and 5.6 are copied from their commands, which take about 20 and 30 seconds, not re-run. |
| **Does it help the slowest passengers too, not only the average?** | A single run's summary shows the median, the 95th and 99th percentile, the worst wait and the 5 slowest passengers. | Yes. Morning, 95th percentile of total time: 104.5 time steps, against 162.6 for nearest car and 151.9 for round robin (average of the 10 runs). |
| **Was the setting checked on traffics it was not tuned on?** | Call history counts a tenth of the delay to people who will call soon; that tenth was picked on seeds 1 to 10 and checked on seeds 21 to 30 ([5.6](#56-with-call-history)). | Partly. Seeds 11 to 20 were also looked at while it was picked. |
| **Is the difference bigger than chance?** | All three schedulers get the same passengers in every run. | Partly. Lowest added time wins all 150 runs, but no spread or confidence figure is printed. |
| **Does it hold on a real building's traffic?** | — | No. The traffic is generated (morning: about 80% of trips start at floor 1), and whether the ranking holds when that mix changes is not checked. |
| **How close is it to the best possible?** | Every run prints the best possible average total: each passenger with their own elevator waiting at their floor. | Not known. Trips take about twice that (1.95x to 2.07x), but 3 elevators cannot give 300 passengers one each; the best a real schedule could reach is only planned ([7.1](#71-first-find-out-how-much-better-it-could-get)). |

### 5.2 Fairness vs efficiency: the fairness weight

The brief's bonus asks about the trade-off between “fairness” and “efficiency”. Here, efficiency is a low average total time (most passengers arrive quickly), and fairness is a low 95th percentile wait (only 1 passenger in 20 waits longer).

Lowest added time makes that trade-off at every call. For each elevator it works out

```
added time = the new passenger's own time + weight × the delay to the people already in that elevator
```

and gives the call to the elevator with the lowest added time. Weight 0 ignores the delay to others; 1 (the default) counts it as much as the new passenger's own time; 8 counts it eight times. At every weight, no overbooking applies as well (assumption [C12](docs/assumptions.md#c12 "C12: Lowest added time does not overbook: it does not assign a call to an elevator if the replay (C9) shows that someone assigned to that elevator before the call would be left behind more times with it than without; among the other elevators it picks the lowest added time (C5). If every elevator would, it picks the lowest added time among them all. The new passenger may be the one left behind: they called last. This holds at every weight; with one elevator there is no choice.")): a call never goes to an elevator where it would leave behind someone assigned to it earlier, unless every elevator would.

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
- **Ignoring the delay to others makes the long waits longer in evening and lunchtime traffic.** At weight 0 the evening 95th percentile wait is 90 time steps, against 73 at weight 1.
- **Counting it too heavily slows everyone.** At weight 8 the morning average total time is 68 time steps, against 59 at weight 1.
- **So 1 stays the default:** its average total time is within 1.2 time steps of the best on every pattern.

### 5.3 Elevators needed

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
<tr><td align="right">2</td><td align="right">78.52</td><td align="right">107.03</td><td align="right">97.71</td><td align="right">78.01</td><td align="right">96.73</td><td align="right">99.82</td><td align="right">76.22</td><td align="right">104.52</td><td align="right">98.92</td></tr>
<tr><td align="right"><b>3 (default)</b></td><td align="right">58.69</td><td align="right">82.02</td><td align="right">86.48</td><td align="right">61.00</td><td align="right">72.75</td><td align="right">85.92</td><td align="right">59.84</td><td align="right">78.23</td><td align="right">87.22</td></tr>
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

### 5.4 Breaking point

![Morning traffic wait percentiles by passenger load and scheduler, with 3 and 5 elevators](docs/figures/wait-by-load-morning.svg)

![Evening traffic wait percentiles by passenger load and scheduler, with 3 and 5 elevators](docs/figures/wait-by-load-evening.svg)

![Lunchtime traffic wait percentiles by passenger load and scheduler, with 3 and 5 elevators](docs/figures/wait-by-load-lunchtime.svg)

`python3 -m elevator experiment load`: every scheduler with 100 to 600 passengers over the same 1,800 time steps, 10 traffics per load and pattern, 60 floors, capacity 10; `--elevators 5` gives the right-hand panels.

The breaking point is the first load at which the 95th percentile wait is more than twice its value at 100 passengers: more people call than the elevators can carry, and the long waits run away.

- **3 elevators bend, 5 do not.** With 3 elevators (left), the 95th percentile wait more than doubles from its value at 100 passengers by 500 passengers under nearest car in every pattern, and by 600 under round robin and, in morning and lunchtime traffic, lowest added time (morning: 93 time steps at 500 passengers, 230 at 600); in evening traffic lowest added time's never doubles. With 5 elevators (right), every scheduler's 95th percentile wait stays under 150 time steps up to 600 passengers, and lowest added time's between 49 and 59.
- **Lowest added time bends least.** It has the lowest 95th percentile wait at every load in every pattern, and in evening traffic, even with 3 elevators, it never reaches twice its value at 100 passengers (58 with 100 passengers, 105 with 600).
- **Nearest car bends first**: it looks only at distance, not at how many calls an elevator already has.
- The loads stop at 600 because lowest added time slows sharply beyond that (one of the [known limits](#57-known-limits)); at 600 a run takes about 1 second.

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
<tr><td align="right">300</td><td align="right">58.2</td><td align="right">118.7</td><td align="right">111.3</td><td align="right">73.2</td><td align="right">114.7</td><td align="right">109.8</td><td align="right">63.3</td><td align="right">117.7</td><td align="right">109.2</td></tr>
<tr><td align="right">400</td><td align="right">75.7</td><td align="right">163.1</td><td align="right">116.1</td><td align="right">81.7</td><td align="right">132.9</td><td align="right">117.8</td><td align="right">72.9</td><td align="right">134.1</td><td align="right">114.9</td></tr>
<tr><td align="right">500</td><td align="right">92.8</td><td align="right">330.2</td><td align="right">131.2</td><td align="right">85.3</td><td align="right">240.7</td><td align="right">158.8</td><td align="right">92.8</td><td align="right">257.1</td><td align="right">133.2</td></tr>
<tr><td align="right">600</td><td align="right">230.3</td><td align="right">655.7</td><td align="right">278.5</td><td align="right">104.6</td><td align="right">628.2</td><td align="right">679.0</td><td align="right">153.7</td><td align="right">485.3</td><td align="right">287.0</td></tr>
</tbody>
</table>

</details>

### 5.5 Express elevators and a sky lobby

`python3 -m elevator experiment sky-lobby`: the same 60-floor building with a sky lobby at floor 30. Express elevators stop only at floors 1 and 30, low elevators at floors 1 to 29, high elevators at floors 30 to 60, a third of the elevators each. Someone going from floor 1 to floor 45 rides to floor 30 and changes there, someone going from floor 28 to floor 35 rides down to floor 1 first and changes twice, and the time standing at floor 1 or 30 counts as waiting. Lowest added time on the same 10 traffics per pattern (300 passengers over 1,800 time steps, capacity 10), averaged over the runs:

| Traffic | Elevators | Average total, without | Average total, with sky lobby | 95th percentile wait, without | 95th percentile wait, with sky lobby |
|---|---:|---:|---:|---:|---:|
| Morning | 3 | 58.69 | 81.27 | 58.2 | 98.3 |
| Morning | 6 | 52.60 | 58.93 | 49.7 | 55.2 |
| Evening | 3 | 61.00 | 81.23 | 73.2 | 95.9 |
| Evening | 6 | 49.87 | 58.66 | 54.9 | 58.5 |
| Lunchtime | 3 | 59.84 | 81.02 | 63.3 | 94.0 |
| Lunchtime | 6 | 51.76 | 59.36 | 51.6 | 59.0 |

Reading:

- With the same number of elevators, the sky lobby is slower in every pattern. With 3 elevators (one of each kind) the average total time is about a third higher (morning: 58.69 without, 81.27 with).
- With 6 elevators the gap shrinks to 12–18% (morning: 52.60 without, 58.93 with; evening: 49.87 and 58.66), and in the 95th percentile wait to 7–14%.
- The costs that come with it: a wait at floor 30 for everyone going above it, one more at floor 1 for anyone going between floors 2 to 29 and floor 30 or above, and fewer elevators to choose from for each call. What it buys a real tower, more usable office space on each floor ([Wikipedia: Sky lobby](https://en.wikipedia.org/wiki/Sky_lobby)), is outside a simulation that measures only time.
- It also gives every floor the same time, so the express elevators' long run without stops gains nothing over many short ones; see [Other improvements](#73-other-improvements).

Watch it: [the two 6-elevator buildings side by side](https://freddubar.github.io/elevator-simulation/sky-lobby/), with the same people on one clock, morning, evening and lunchtime.

### 5.6 With call history

Off by default, `--call-history` (on `run` and `compare`) makes lowest added time and nearest car use where people called from in the last 300 time steps: each choice also counts a tenth of the delay it is expected to cause people who will call soon (rule [C10](docs/assumptions.md#c10 "C10: Call history is off by default: each scheduler runs as in C1, C5, C8 and C9, and Results compare them that way. --call-history on run and compare switches it on for lowest added time and nearest car; run refuses it with round robin, and compare runs round robin as usual. With it on, lowest added time's added time also counts 0.1 × the next callers' delay, and nearest car picks, among its suitable elevators (C8), the one with the smallest distance + 0.1 × the next callers' delay. For each floor where people called in the last 300 time steps, the next callers' delay adds: the calls there in those steps ÷ 300 × how many steps longer the elevator would be busy with the new call × half of how many steps later the first elevator could reach that floor. An elevator could reach a floor once everyone on board or assigned to it has arrived (from the same replay as C9), then going straight there; an idle elevator at once. With one elevator it is not counted. With it on, idle elevators also move toward the floors people called from (C11).")), and idle elevators move toward the floors people called from instead of staying where they are (rule [C11](docs/assumptions.md#c11 "C11: With call history on (C10), idle elevators move toward the floors people called from in the last 300 time steps, one floor per time step. Every 10 time steps, and whenever an elevator becomes idle or busy, the target floors are worked out again: one per idle elevator, placed one at a time, each at the floor that most lowers the sum, over every floor called from, of the calls there in the last 300 time steps × the floors to the nearest target. The lowest idle elevator takes the lowest target, the next one the next, and so on. An idle elevator given a call serves it as usual. With no calls in the last 300 time steps, or with a sky lobby, idle elevators stay where they are. Only floors people called from are tried, and of equally good floors the lowest; with more idle elevators than floors called from, the extra ones head for the lowest of those floors, and idle elevators on the same floor take their targets in elevator order (E1 first).")).

`python3 -m elevator experiment call-history` runs both schedulers with call history off and on on the 10 traffics per pattern used everywhere else in this README (seeds 1 to 10), on which its setting was picked, and on 10 more never used to pick it (seeds 21 to 30). On the first 10 (seeds 1 to 10), lowest added time's average total time goes from 58.69 to 56.06 (morning), 61.00 to 55.84 (evening) and 59.84 to 55.99 (lunchtime); it is faster on 29 of the 30 traffics, and its 95th percentile wait is lower in every pattern. The check traffics:

| Traffic | Scheduler | Call history | Avg total | 95th pct wait | Faster than off |
|---|---|---|---:|---:|---:|
| Morning | lowest added time | off | 60.45 | 59.5 | |
| | | **on** | **55.81** | **57.9** | 10 of 10 |
| | nearest car | off | 82.90 | 119.1 | |
| | | on | 80.40 | 117.9 | 8 of 10 |
| Evening | lowest added time | off | 60.89 | 72.2 | |
| | | **on** | **56.13** | **66.9** | 10 of 10 |
| | nearest car | off | 71.93 | 114.3 | |
| | | on | 68.86 | 109.6 | 8 of 10 |
| Lunchtime | lowest added time | off | 61.63 | 68.8 | |
| | | **on** | **56.00** | **59.4** | 10 of 10 |
| | nearest car | off | 78.13 | 117.5 | |
| | | on | 76.91 | 116.4 | 7 of 10 |

- **On traffics it was never tuned on, it helps both schedulers.** Lowest added time's average trip is 4.6 to 5.6 steps shorter (morning 60.45 → 55.81) and its 95th percentile wait lower on every pattern; nearest car's is 1.2 to 3.1 steps shorter, on 7 or 8 of the 10 days.
- **Too much is worse than none.** Counted in full, the delay makes lowest added time slower than with call history off on every pattern (evening 71.37 against 60.89).

### 5.7 Known limits

Where the simulation as built falls short: the first two showed up when the schedulers were run, the third follows from a rule chosen at the start. [docs/assumptions.md](docs/assumptions.md) notes each one too.

- **Speed under heavy overload.** Lowest added time replays each elevator's whole remaining route for every call, so it slows sharply when far more people call than the elevators can carry: 600 people over 600 steps of morning rush take about 30 seconds (round robin: under 1 second). Normal loads run in well under a second.
- **Under round robin or nearest car, or with a single elevator, someone further along can be passed again and again** while new callers keep coming: the elevators fill up on the floors they reach before hers. Everyone is served once new callers stop; in every case tested, lowest added time with 2 or more elevators gets them on board ([2.3](#23-how-lowest-added-time-meets-the-brief), and the crowd test in [3.1](#31-the-briefs-rules-they-must-hold-in-every-run)).
- **No upper limit on a request's time** ([D10](docs/assumptions.md#d10 "D10: There is no upper limit on a request's time. A request at time 1,000,000 is valid, and the run ticks every step up to it, so the positions log has a million rows.")). The brief asks for one positions-log row per time step, so a request at time 1,000,000 makes a run of a million steps and a log of a million rows.

[↑ Contents](#elevator-simulation)

## 6. Time spent

About 9 hours of my own time over 7 to 11 December 2026 (about 2½ hours on the 7th, 3 on the 8th, 2¼ on the 9th, half an hour on the 10th and half an hour on the 11th), reading and answering the questions behind every rule, design decision, line of wording and slide. Everything the brief asks for was merged on the first day, about 3½ hours after the first commit; the rest are extras I chose, such as the animation, the sky lobby (a bonus in the brief), call history and the slides.

I built it with an AI coding assistant (Claude Code): I settled 35 of the 53 rules (the other 18 are defaults the assistant chose, open to change, or come from the brief), and the assistant wrote the code and tests under my direction, with every change reviewed before it was merged. The assistant's own work (building, testing and reviewing, between my answers) took about 2 more hours, about 2 more for the animation, and more for the work since, not measured.

[↑ Contents](#elevator-simulation)

## 7. Next steps

### 7.1 First: find out how much better it could get

Lowest added time's average total is about twice the best possible ([Results](#5-results)), but that best possible gives every passenger a private elevator, which no building with 3 elevators for 300 people can match. So the table does not say how much better any scheduler could do.

Where the time goes today: under lowest added time, the ride itself takes only a few steps longer than in a private elevator. Almost all of the gap is waiting for an elevator to come back from somewhere else, so that is what a better scheduler has to cut.

**The perfect run.** To know how much is left to win, plan the same day knowing the future: every call of the day known before the first one is made. The brief forbids this for a real scheduler, so it is only a yardstick: the best any scheduler could reach on that day. The gap between it and lowest added time is what is left to win.

Finding that perfect plan is hard. Just choosing an elevator for each of 300 passengers gives 3^300 possible plans, a number with 144 digits, so no computer can try them all. Two ways around it, used together:

1. **For a short day, the exact best.** A ready-made program called a solver is given the day's rules (each passenger rides one elevator, gets on after calling, and no elevator holds more than 10) and asked for the plan with the lowest total time. It does not try every plan: it throws out whole groups at once, for example every plan that puts Anna and Ben in the same elevator, once it can see they are all worse than a plan already found. On a short day it returns the best plan and proves that nothing beats it. Published work has solved problems like this with about 100 passengers ([2022 paper](https://arxiv.org/pdf/2208.00805v1)), so whether a full day of 300 is within reach has to be tried. Even when it is not, the solver can say "no plan can do better than 51", say, a much closer limit than the private-elevator best of 30.
2. **For a full day, a very good plan by trial and error.** Start from lowest added time's own plan for the day. Take 40 passengers out of it, for example everyone who calls between steps 600 and 700, and put them back one by one, each into the elevator where they add the least time, the way lowest added time places a call. If the day's average total time is now lower, keep the new plan; if not, go back. Repeat thousands of times. Putting 40 back together lets them regroup: 5 people going to floors 31 to 33, spread over three elevators, can end up in one, which then makes one stop instead of three. This does not prove the plan is the best, but on short days it can be checked against the solver's answer. The true best lies between the solver's limit and the best plan found: the closer the two, the surer the answer to how much is left to win.

The perfect run can keep the elevators' movement rules (keep going one way while there are stops ahead), which measures only how well calls are assigned to elevators; or it can let each elevator take its stops in any order, which shows how much new movement rules could add.

### 7.2 Then: the changes most likely to close the gap

Each one run on the same days as lowest added time, tuned on days 1 to 10, checked on days 11 to 30 that were never used for tuning, and kept only if it beats lowest added time there:

- **Keep the elevators spread out**: elevators bunch up like buses on a route, leaving long gaps with none nearby. When E2 and E3 are both near floor 30, give the next call to the one that keeps them apart.
- **A zone-based scheduler**: split the building into bands of floors, each elevator serving one band and floor 1, and compare it with lowest added time in the morning rush. Each round trip is shorter, so each elevator is back at floor 1 sooner.
- **Rush mode**: when the calls show a rush has started (most from floor 1, or most to floor 1), switch to rules made for it, such as sending each elevator that empties straight back to floor 1.
- **Reassignment before pickup**: lower waits, but people walking to one door would be sent to another; worth measuring against fixed assignment.

### 7.3 Other improvements

- **A hard limit on waiting** for every scheduler: once someone has waited too long, their elevator takes no one new on board until they are on, so round robin cannot pass them again and again either.
- **Starting and stopping take time**: today every floor takes one time step, whether the elevator is speeding up, slowing down or passing at full speed (the brief's rule). A real elevator covers a floor faster at full speed than when it starts or stops, so a long run without stops gains the most, and that is the express elevators' run from floor 1 to floor 30. This simulation ignores it, and modelling it could change the [sky lobby result](#55-express-elevators-and-a-sky-lobby).

### 7.4 What the model leaves out

- **Movement:** every floor takes one time step, and every stop one more however many people get on. A real elevator speeds up and slows down, and boarding ten people takes longer than boarding one. *Rules [A3](docs/assumptions.md#a3 "A3: Moving one floor takes 1 time unit."), [A4](docs/assumptions.md#a4 "A4: Stopping at a floor takes 1 time unit, covering the whole sequence: doors open, people get off and on, doors close. Everyone getting off or on at that floor does so within that one unit.").*
- **People:** everyone is at the door when their elevator arrives, travels alone, and never gives up or takes the stairs. Capacity counts people, not wheelchairs, prams or trolleys, and nobody has priority. *Rule [D5](docs/assumptions.md#d5 "D5: Number of elevators, floors and capacity are command-line options with defaults of 3 elevators, 60 floors and 10 people. The scheduler is chosen with --scheduler (lowest-added-time, nearest-car, round-robin; the Python function takes the same names); an unknown name is refused with the list of known ones. The default scheduler is lowest added time (lowest-added-time). The summary starts with the scheduler's name.") (capacity); nothing else in the rules models these.*
- **Building:** elevators never break down, go out of service or get held at a floor, no floor is restricted, and there is no fire or power-cut mode. *Nothing in the rules models these.*
- **Traffic and measures:** calls are spread at random over the period, not in bursts when a train arrives or a meeting ends, and only time is measured, not energy, wear or a crowded lobby. *Rules [D7](docs/assumptions.md#d7 "D7: The algorithms are compared on three generated traffic patterns plus the brief's 3-row sample: morning (about 80% of trips start at floor 1 going up), evening (most trips go down to floor 1) and lunchtime (people going out to lunch and coming back: in the first half of the period about 80% of trips go down to floor 1, in the second half about 80% start at floor 1 going up; the one going back up is not tied to anyone who went down, since the elevators see only the flow). Generation uses a fixed random seed so results can be repeated. How: call times are drawn at random across the period (at lunchtime, the lobby trips' within their half; with an odd number of steps the middle step belongs to both halves); in every pattern the other 20% of trips are random floor-to-floor, at any time; each pattern draws its own random numbers, so morning and evening are independent samples; ids are p1, p2, … in time order, zero-padded to the width of the passenger count (p001–p300 for 300); at least 1 passenger, 1 time step and 2 floors. The random 20% can also start or end at floor 1, so in a very small building the share is higher (morning, 2 floors: about 90%; 60 floors: about 80%). python -m elevator compare runs all three patterns by default with 300 passengers over 1,800 time steps and seed 1 (--pattern, --passengers, --duration, --seed to change), or the requests in a CSV file (not both), and then says how many rows were skipped. --seeds N runs N traffics (seeds --seed to --seed+N-1) and shows, for each scheduler, the average over the runs, the lowest and highest run, the average 95th percentile, and in how many runs it had the lowest average (ties count for each); at least 1 run, and not together with a CSV file."), [D4](docs/assumptions.md#d4 "D4: The summary shows min, max and average wait and total times (required), plus median, 95th and 99th percentile, left-behind count, skipped rows, per-elevator passengers carried and idle share, the slowest passengers, and a table comparing the three algorithms on the same input (printed by python -m elevator compare, so a single run stays quick). How they are worked out: the median is the middle value (the average of the two middle values for an even count); the 95th and 99th percentiles are nearest-rank ones (the smallest value with at least 95% (99%) of passengers at or below it: the value at rank ceil(0.95 × count), worked out in whole numbers; with fewer than 100 passengers the 99th is the worst value); an elevator carried each passenger who got off it, at their destination or to change at the sky lobby or floor 1 (G4); its idle share is the share of the run's time steps it began with nobody on board or assigned, shown with one decimal so a busy elevator never shows 100%; the 5 slowest passengers by total time are listed (equal totals in order of first call); the best possible average total is each passenger's floors travelled plus 2 (one step to board, one to get off, as if their own elevator waited at their floor), and runs are also shown as a multiple of it (\"vs best\").").*

[↑ Contents](#elevator-simulation)

## 8. What the brief asked, and where it's answered

Every point of the brief, ✅ where it is delivered, ⚠️ where only partly and ❌ where it is not, with where to see it.

| | The brief asked for | Where to see it |
|---|---|---|
| ✅ | Destination dispatch: each passenger gives their origin and destination when they call, is assigned an elevator straight away, and cannot change their destination | [How it works](#2-how-it-works) |
| ✅ | Time in steps: one time step per floor travelled, and the simulation moves one time step at a time even when the requests skip ahead | [How it works](#2-how-it-works); `output/positions.csv` has a row for every time step |
| ⚠️ | Every passenger is served eventually: everyone arrives in every run; with lowest added time and 2 or more elevators, a call never goes to an elevator where it would leave behind someone assigned to it earlier, unless every elevator would, so in the cases tested their wait stops growing; under round robin or nearest car, or with a single elevator, a passenger further along can still be passed again and again while new callers keep coming | [How the results are checked](#3-how-the-results-are-checked); the example in [How lowest added time meets the brief](#23-how-lowest-added-time-meets-the-brief) |
| ✅ | Total time per passenger (wait plus travel) kept low | [Results](#5-results): lowest added time has the lowest average total time in all 30 runs |
| ✅ | Each elevator's capacity and direction respected | [How it works](#2-how-it-works) and [How the results are checked](#3-how-the-results-are-checked) |
| ✅ | The number of elevators, the number of floors and the capacity can be set | [How to run it](#4-how-to-run-it): `--elevators`, `--floors`, `--capacity`; `Config` [from Python](#45-from-python) |
| ✅ | A scheduler of my choice that meets these goals | [How it works](#2-how-it-works): lowest added time |
| ✅ | A function that takes a list of requests (`time,id,source,dest`) | [From Python](#45-from-python): `simulate(rows)`; or a CSV file with `python3 -m elevator run` |
| ✅ | No looking ahead in the requests beyond the current time step | [How it works](#2-how-it-works); checked in every random run ([How the results are checked](#3-how-the-results-are-checked)) |
| ✅ | A log file of every elevator's position, one row per time step from 0 | `output/positions.csv` ([How to run it](#4-how-to-run-it)) |
| ✅ | Summary statistics: min, max and average wait and total times, plus anything else notable | The summary `run` prints ([How to run it](#4-how-to-run-it)): also the median, 95th and 99th percentiles, left-behind count, best possible average, each elevator's use and the slowest passengers |
| ✅ | Bonus: a round robin scheduler | [Other schedulers](#22-the-other-two-schedulers), compared in [Results](#5-results) |
| ✅ | Bonus: a nearest car scheduler | [Other schedulers](#22-the-other-two-schedulers), compared in [Results](#5-results) |
| ❌ | Bonus: a zone-based scheduler | Not built; in [Next steps](#7-next-steps) |
| ✅ | Bonus: express elevators that skip floors | [Express elevators and a sky lobby](#55-express-elevators-and-a-sky-lobby): with the same number of elevators, slower in every traffic pattern |
| ✅ | Bonus: fairness versus efficiency | [Fairness vs efficiency: the fairness weight](#52-fairness-vs-efficiency-the-fairness-weight) |
| ✅ | A public GitHub repository with the Python code | This repository |
| ✅ | A README with how to run it, the time spent, the assumptions and trade-offs, and what I'd improve | [How to run it](#4-how-to-run-it), [Time spent](#6-time-spent), [Assumptions](#1-assumptions-simplifications-and-trade-offs), [Next steps](#7-next-steps) |
| ✅ | Optional: visualizations or statistics for the presentation | The animation pages written by [`run`](#41-run-one-simulation-run) and [`compare`](#42-compare-the-schedulers-compare) (live link at the top) and the charts in [Results](#5-results) |
