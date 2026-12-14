# Elevator simulation

A discrete-time simulation of a **destination-dispatch** elevator system: each passenger gives their origin and destination when they call, is assigned one elevator straight away, and the building is simulated one time step at a time until everyone has arrived. Three schedulers can be compared on the same requests; the main one, **Lowest Added Time**, gives the lowest average waits and totals on every traffic pattern tried in a 60-floor building with 3 elevators.

**The result:** on the same people, in a 60-floor building with 3 elevators and 300 passengers, Lowest Added Time's average wait was 27–47% shorter than Nearest Car's and its average trip, wait plus travel, 16–28% shorter; in morning traffic, 3 elevators under Lowest Added Time did better on average than 6 under Nearest Car ([Results](#5-results)).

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
- **Lowest Added Time's estimate** replays each elevator's route with the simulation's own rules and counts capacity, but it cannot know which elevator a left-behind passenger's next call will get; it assumes the same one (assumption [C9](docs/assumptions.md#c9 "C9: Lowest Added Time estimates by replaying each elevator's route with the same movement rules as the simulation (sweep.py), from the direction it is really heading, once with the new call and once without, and comparing everyone's arrival times (the new passenger's own arrival, plus everyone else's delay times the weight, C5); the same replay shows who would be left behind (C12). The replay counts capacity; someone it would leave behind is assumed to wait for the same elevator's next visit, since the replay can't know which elevator their call made again would get. A call made again is replayed with the time of the passenger's first call, as boarding uses it (B9). Ties go to the lower number (E1 first).")).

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

### 2.1 Lowest Added Time

The scheduler, **Lowest Added Time**: for each elevator, replay its route with and without the new passenger, using the simulation's own movement rules, and pick the elevator where the new passenger's total time plus the delay to everyone already assigned is smallest (weighted 1:1 by default; `--weight` changes it, see [the fairness weight](#53-fairness-vs-efficiency-the-fairness-weight)). In full:

```text
added time = the new passenger's time + weight × (each other passenger's delay, added up)
```

- **The weight** is 1 by default ([C5](docs/assumptions.md#c5 "C5: \"Lowest Added Time\" weighs the new passenger's time and the delay to others equally (1:1) by default. The weight is a setting: added time = the new passenger's estimated arrival + weight × (the sum of everyone else's estimated arrivals with the new call − without it). Any number 0 or more (not infinity); 0 counts only the new passenger's own time, 2 counts the delay to others twice. --weight W on run and compare (Lowest Added Time only: run refuses it with another --scheduler; compare gives it to the Lowest Added Time row, labelled lowest-added-time (weight W), and runs the other two as usual); in Python LowestAddedTime(weight=W) or scheduler_named(\"lowest-added-time\", W) (the other schedulers have no weight and ignore it). With weight 1 every result is exactly what it was before the weight existed, except where no overbooking (C12) changes a choice. When --weight is given, the summary's first line reads Scheduler: lowest-added-time (weight W).")); `--weight` changes it.
- **No overbooking**: a call never goes to an elevator where the new passenger would take the seat of someone assigned to it earlier, leaving them behind, unless every elevator would; then added time alone decides ([C12](docs/assumptions.md#c12 "C12: Lowest Added Time does not overbook: it does not assign a call to an elevator if the replay (C9) shows that someone assigned to that elevator before the call would be left behind more times with it than without; among the other elevators it picks the elevator whose added time is lowest (C5). If every elevator would, it picks the elevator whose added time is lowest among them all. The new passenger may be the one left behind: they called last. This holds at every weight; with one elevator there is no choice."); the example is in [2.3](#23-how-lowest-added-time-meets-the-brief)).
- **Call history is off** in this standard version, which every figure in this README uses except [5.6](#56-with-call-history). Switched on (`--call-history`), it adds a third part to the added time: 0.1 × the delay the choice is expected to cause people who will call soon ([C10](docs/assumptions.md#c10 "C10: Call history is off by default: each scheduler runs as in C1, C5, C8 and C9, and Results compare them that way. --call-history on run and compare switches it on for Lowest Added Time and Nearest Car; run refuses it with Round Robin, and compare runs Round Robin as usual. With it on, Lowest Added Time's added time also counts 0.1 × the next callers' delay, and Nearest Car picks, among its suitable elevators (C8), the one with the smallest distance + 0.1 × the next callers' delay. For each floor where people called in the last 300 time steps, the next callers' delay adds: the calls there in those steps ÷ 300 × how many steps longer the elevator would be busy with the new call × half of how many steps later the first elevator could reach that floor. An elevator could reach a floor once everyone on board or assigned to it has arrived (from the same replay as C9), then going straight there; an idle elevator at once. With one elevator it is not counted. With it on, idle elevators also move toward the floors people called from (C11).")).

Two simpler schedulers, for comparison, are under [Other schedulers](#22-the-other-two-schedulers).

An example with 2 elevators. At step 1, Anna and Ben get into E1 at floor 1, both going to floor 13. At step 4, Cara calls from floor 6, going to floor 9. The scheduler tries her in each elevator and adds up what it would cost:

![Cara's example as a tree. Step 4: Cara calls at floor 6, going to floor 9; E1 is at floor 3 going up with Anna and Ben, going to floor 13; E2 is idle at floor 1. Try E1: Cara gets on at step 8 and off at step 12, and Anna and Ben get off at step 17 instead of 15; added time 8 + 4 = 12. Try E2: Cara gets on at step 10 and off at step 14; added time 10 + 0 = 10. 10 is less than 12: Cara gets E2.](docs/figures/cara-tries.svg)

Cara arrives 2 steps later than she would have in E1, but Anna and Ben each arrive 2 steps sooner: 38 steps for the three of them instead of 40. Nearest Car would have sent E1, the closer elevator already heading her way.

Where the numbers come from: for each elevator, the scheduler runs a quick what-if (the "replay"), moving a copy of that elevator by the simulation's own rules until everyone in it has arrived, once with Cara and once without, and compares when each person arrives. It counts only people who have already called (here Anna, Ben and Cara) and never sees a later call, so a crowd calling a moment later can still make a choice look wrong afterwards.

### 2.2 The other two schedulers

Two simpler schedulers, run on exactly the same requests and compared with Lowest Added Time in [Results](#5-results):

- **Nearest Car**: the closest elevator that is idle or already heading toward the passenger in their direction.
- **Round Robin**: E1, E2, E3, E1, ...

### 2.3 How Lowest Added Time meets the brief

The brief sets the scheduler three goals and one rule:

- **Minimise each passenger's total time**: each call goes to the elevator where it adds the least to everyone's total time. On the same people, the average trip was 16–28% shorter than with Nearest Car, and Lowest Added Time had the lowest average in all 30 test traffics ([Results](#5-results)).
- **Honour capacity and direction**: the elevators follow those rules whatever the scheduler decides, and every random run checks them ([How the results are checked](#3-how-the-results-are-checked)). The estimate replays the same rules, so it knows when an elevator will arrive full.
- **Never look ahead**: each call is assigned at the time step it is made, seeing only the calls made so far; every random run checks this too.
- **Serve every passenger eventually**: no overbooking, in [2.1](#21-lowest-added-time). Below is the case it is there for, and how Round Robin fails it.

**Someone whose elevator keeps arriving full** ([watch it](https://freddubar.github.io/elevator-simulation/passed-over/?follow=Pia)):

- **The building**: 2 elevators of capacity 4, 10 floors.
- **The crowd**: 8 people call from floor 2 at time 0 and every 18 time steps until time 1,000, all going to floor 10. 18 steps is one elevator's round trip, so whenever an elevator is back at floor 2, a new group is waiting there.
- **Pia** calls from floor 3 at time 1, also going to floor 10.

![The animation page at time 4, Round Robin on the left and Lowest Added Time on the right: in both, the two elevators leave floor 2 full with 4 people each and pass Pia, waiting at floor 3.](docs/figures/passed-over-4.png)

![The animation page at time 22: under Round Robin Pia has just been left behind again and is still waiting at floor 3; under Lowest Added Time she has got on E1 at floor 3, riding to floor 10.](docs/figures/passed-over-22.png)

- **Round Robin passes her again and again.** It hands out calls in turn (E1, E2, E1, E2), so 4 of each group go to each elevator. Both fill up at floor 2 and pass Pia full. On the way down they cannot take her: she is going up, and a passenger boards only an elevator going their way ([B2](docs/assumptions.md#b2 "B2: A passenger boards only an elevator that is heading their way (or idle). If their elevator stops on their floor going the other way, they stay and wait for it to come back.")). She waits 1,008 time steps, until the groups stop; if they went on to time 3,000, she would wait 3,006.
- **Lowest Added Time gets her on board.** This is the standard version from [2.1](#21-lowest-added-time), call history off. Pia calls at time 1, after the first group has filled both elevators, so she is the one who waits, and E1 passes her full at time 4. From then on she is assigned to E1, and no overbooking means no newcomer is sent to E1 to take her place:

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
3. **Compare with simpler schedulers**: Lowest Added Time against Nearest Car and Round Robin, on the same requests ([5.1](#51-the-three-schedulers-compared)).
4. **Say what is not checked**: the gaps and known limits, written down ([3.5](#35-what-is-not-checked)). A gap found becomes a new criterion: Pia, passed again and again by full elevators ([2.3](#23-how-lowest-added-time-meets-the-brief)), gave "no overbooking" ([3.3](#33-my-own-criteria)).

![How the results are checked, in four steps. 1. Set the criteria: the brief's rules, which must hold in every run; the brief's measure, total time per passenger; my own criteria (3.1, 3.2, 3.3). For example, no elevator carries more than its capacity. 2. Check each one: tests for the brief's rules and my own criteria; GitHub runs every test on every push (3.1, 3.2, 3.3, 3.4). For example, capacity is checked after every stop. 3. Compare with simpler schedulers: Lowest Added Time against Nearest Car and Round Robin, on the same requests (5.1). For example, the same morning, run by all three. 4. Say what is not checked: the gaps and known limits, written down (3.5). For example, no real building's traffic. A dashed arrow goes from step 4 back to step 1: a gap found becomes a new criterion; Pia's case gave “no overbooking” (3.3).](docs/figures/how-results-are-checked.svg)

The brief's rules must hold in every run; its measure, total time per passenger, is compared, not passed or failed; my own criteria come on top. 282 tests, run by GitHub on every push and pull request.

3.1, 3.2 and 3.3 use one table: the criterion, how it is checked, the test that checks it (the link opens the test in the code), and the result: ✅ holds, ⚠️ partly, ❌ not done.

### 3.1 The brief's rules: they must hold in every run

**Every random run** below is one of 150 small buildings the computer makes up (up to 4 elevators, 15 floors and 20 passengers), run under every scheduler, again with the sky lobby option where a building is big enough for one, and again with call history on for Lowest Added Time and Nearest Car.

| Criterion | How it is checked | Test | Result |
|---|---|---|---|
| **Every passenger is served eventually** | Every random run: everyone arrives. The crowd test: in 30 made-up buildings like Pia's ([2.3](#23-how-lowest-added-time-meets-the-brief)), a crowd keeps filling every elevator while one passenger waits above it; the crowd is made to last 3 times longer, and that passenger's wait must not grow. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold")<br>[`test_served_eventually.py` › under Lowest Added Time a longer crowd never makes the lone passenger wait longer](tests/test_served_eventually.py#L44 "test_under_lowest_added_time_a_longer_crowd_never_makes_the_lone_passenger_wait_longer") | ✅ Everyone arrives in every run. ⚠️ Lowest Added Time passes the crowd test in all 30 buildings; Round Robin fails it in 18, Nearest Car in 2 ([Known limits](#57-known-limits)). These are the cases tested: no test proves it for every building. |
| **No elevator carries more than its capacity** | Every random run, after every stop. By hand: a full elevator leaves the latest callers behind, and they call again. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold")<br>[`test_simulation.py` › a full elevator leaves the latest callers behind and they call again](tests/test_simulation.py#L193 "test_a_full_elevator_leaves_the_latest_callers_behind_and_they_call_again") | ✅ |
| **Direction**: a passenger boards only an elevator going their way, and rides only toward their floor | Every random run: on every ride, the elevator only moves toward the floor where the passenger gets off. By hand: an elevator going up passes someone going down, who boards it on its way back. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold")<br>[`test_simulation.py` › elevator going up passes a passenger going down and collects them on the way back](tests/test_simulation.py#L44 "test_elevator_going_up_passes_a_passenger_going_down_and_collects_them_on_the_way_back") | ✅ |
| **An elevator assigned straight away; the destination cannot change** | Every random run: each passenger's call reaches the scheduler at the time step of their request, and each passenger gets off at the destination they gave. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold") | ✅ |
| **Never looks ahead** in the requests | Every random run: the scheduler is watched, and is never shown a call before its time. By hand: with the requests out of time order in the file, it still sees each one only at its time. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold")<br>[`test_simulation.py` › scheduler sees calls from an unsorted file only at their time](tests/test_simulation.py#L178 "test_scheduler_sees_calls_from_an_unsorted_file_only_at_their_time") | ✅ |
| **One time step at a time, with a positions log row for every step from 0** | Every random run: elevators move at most one floor per step. By hand: the positions log has every elevator at every step. From the command line: the brief's sample writes the positions log. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold")<br>[`test_simulation.py` › positions have every elevator at every step and events record each assignment boarding and arrival](tests/test_simulation.py#L99 "test_positions_have_every_elevator_at_every_step_and_events_record_each_assignment_boarding_and_arrival")<br>[`test_command_line.py` › brief sample writes both logs and prints the required summary](tests/test_command_line.py#L21 "test_brief_sample_writes_both_logs_and_prints_the_required_summary") | ✅ |
| **Summary: min, max and average wait and total times** | Every random run: the summary matches each passenger's own times. By hand: on small cases worked out on paper. | [`test_invariants.py` › every run keeps the rules that must always hold](tests/test_invariants.py#L86 "test_every_run_keeps_the_rules_that_must_always_hold")<br>[`test_simulation.py` › summary has min max and average wait and total time](tests/test_simulation.py#L114 "test_summary_has_min_max_and_average_wait_and_total_time") | ✅ |
| **The number of elevators, floors and capacity can be set; a function takes a list of requests** | By hand: settings below 1 elevator, 2 floors or capacity 1 are refused; a plain list of requests runs. | [`test_simulation.py` › settings must have at least one elevator two floors and room for one](tests/test_simulation.py#L69 "test_settings_must_have_at_least_one_elevator_two_floors_and_room_for_one")<br>[`test_simulation.py` › simulation can be called with plain request tuples and default settings](tests/test_simulation.py#L123 "test_simulation_can_be_called_with_plain_request_tuples_and_default_settings") | ✅ |

### 3.2 The brief's measure: total time per passenger

The brief's measure is compared, not passed or failed: Lowest Added Time against Nearest Car and Round Robin, and how far to trust that comparison, are in [5.1](#51-the-three-schedulers-compared). The tests here check only that the comparison is fair and that its figures are right.

| Criterion | How it is checked | Test | Result |
|---|---|---|---|
| **Every scheduler gets the same passengers** | Each scheduler's row in the comparison matches running it on the very same requests. | [`test_command_line.py` › compare runs every scheduler on the same requests](tests/test_command_line.py#L156 "test_compare_runs_every_scheduler_on_the_same_requests")<br>[`test_command_line.py` › compare over many seeds summarises each scheduler across the runs](tests/test_command_line.py#L230 "test_compare_over_many_seeds_summarises_each_scheduler_across_the_runs") | ✅ |
| **The percentiles, the slowest passengers and the best possible total are worked out right** | On small cases worked out by hand. | [`test_simulation.py` › summary has median and 95th percentile of wait and total time](tests/test_simulation.py#L505 "test_summary_has_median_and_95th_percentile_of_wait_and_total_time")<br>[`test_simulation.py` › summary has the 99th percentile of wait and total time](tests/test_simulation.py#L664 "test_summary_has_the_99th_percentile_of_wait_and_total_time")<br>[`test_simulation.py` › summary lists the slowest passengers with their total times](tests/test_simulation.py#L529 "test_summary_lists_the_slowest_passengers_with_their_total_times")<br>[`test_simulation.py` › summary has the best possible average total time](tests/test_simulation.py#L554 "test_summary_has_the_best_possible_average_total_time") | ✅ |
| **Call history is also run on traffics kept back** | The experiment runs each setting on the seeds used to pick it and again on seeds kept back (from 21), and the test checks both tables. | [`test_experiments.py` › the call history experiment runs each share for both schedulers on the tuning seeds and on seeds kept for checking](tests/test_experiments.py#L268 "test_the_call_history_experiment_runs_each_share_for_both_schedulers_on_the_tuning_seeds_and_on_seeds_kept_for_checking") | ✅ |

### 3.3 My own criteria

Not asked by the brief. Five were set on the first day, 7 December; fairness came on the 8th, and no overbooking on the 12th, after Pia's case.

| Criterion | How it is checked | Test | Result |
|---|---|---|---|
| **No overbooking**: a call never takes the seat of someone assigned earlier ([C12](docs/assumptions.md#c12 "C12: Lowest Added Time does not overbook: it does not assign a call to an elevator if the replay (C9) shows that someone assigned to that elevator before the call would be left behind more times with it than without; among the other elevators it picks the elevator whose added time is lowest (C5). If every elevator would, it picks the elevator whose added time is lowest among them all. The new passenger may be the one left behind: they called last. This holds at every weight; with one elevator there is no choice.")). *Why:* Pia, further along, was passed by full elevators again and again ([2.3](#23-how-lowest-added-time-meets-the-brief)). | By hand: a call is not sent to an elevator where it would leave someone assigned earlier behind; and the crowd test ([3.1](#31-the-briefs-rules-they-must-hold-in-every-run)). | [`test_simulation.py` › a call is not given an elevator where it would leave behind someone assigned earlier](tests/test_simulation.py#L612 "test_a_call_is_not_given_an_elevator_where_it_would_leave_behind_someone_assigned_earlier")<br>[`test_served_eventually.py` › under Lowest Added Time a longer crowd never makes the lone passenger wait longer](tests/test_served_eventually.py#L44 "test_under_lowest_added_time_a_longer_crowd_never_makes_the_lone_passenger_wait_longer") | ✅ |
| **Fairness: the slowest people, not only the average**. *Why:* most passengers fast, and nobody left far behind. | The 95th and 99th percentile and the worst wait in every summary; the fairness weight in [5.3](#53-fairness-vs-efficiency-the-fairness-weight). | [`test_simulation.py` › summary has the 99th percentile of wait and total time](tests/test_simulation.py#L664 "test_summary_has_the_99th_percentile_of_wait_and_total_time")<br>[`test_readme.py` › the fairness weight section quotes its chart](tests/test_readme.py#L101 "test_the_fairness_weight_section_quotes_its_chart") | Measured, not passed or failed ([5.3](#53-fairness-vs-efficiency-the-fairness-weight)). |
| **Same seed, same result**. *Why:* so every result can be run again. | The same seed gives the same requests. | [`test_traffic.py` › the same seed gives the same requests and another seed differs](tests/test_traffic.py#L9 "test_the_same_seed_gives_the_same_requests_and_another_seed_differs") | ✅ |
| **A bad input row is skipped, with its reason**. *Why:* one bad row shouldn't block the whole simulation. | By hand and from the command line: a messy file runs its good rows and lists the bad ones. | [`test_simulation.py` › a bad row is skipped with its reason and the other rows run as normal](tests/test_simulation.py#L170 "test_a_bad_row_is_skipped_with_its_reason_and_the_other_rows_run_as_normal")<br>[`test_command_line.py` › a messy file runs its good rows and lists bad rows by their place after the header](tests/test_command_line.py#L54 "test_a_messy_file_runs_its_good_rows_and_lists_bad_rows_by_their_place_after_the_header") | ✅ |
| **The engine stays within 850 lines**. *Why:* so every line can be explained. | The size test. | [`test_size.py` › the engine has at most 850 lines](tests/test_size.py#L14 "test_the_engine_has_at_most_850_lines") | ✅ |
| **The README and slides match the code**. *Why:* figures drift as the code changes. | Counts, the fairness weight example, the tables in 5.1, 5.2 and 5.4 and the elevators tables in 5.5 re-run, examples re-run, every link. | [`test_readme.py`](tests/test_readme.py), [`test_slides.py`](tests/test_slides.py) | ⚠️ The breaking point table in 5.5 and the tables in 5.6 are copied from their commands, not re-run. |
| **Every rule has a test that fails without it**. *Why:* reviews broke rules with every test still passing. | Each test that passed on its first run was checked by breaking the code on purpose, and the reviews try more breaks. | — (pull requests list the breaks tried, such as [#20](https://github.com/freddubar/elevator-simulation/pull/20)) | ⚠️ By hand, not by a test. |

### 3.4 Standard software checks

All the tests, sorted by what they check; each test is counted once, so the rows add up to the total above.

| What is tested | How many | Test files |
|---|---|---|
| **The rules engine**, by hand | 122 | [`test_simulation.py`](tests/test_simulation.py), [`test_sky_lobby.py`](tests/test_sky_lobby.py) |
| **The rules engine**, at random | 11 | [`test_invariants.py`](tests/test_invariants.py), [`test_served_eventually.py`](tests/test_served_eventually.py) |
| **The traffic generator** | 19 | [`test_traffic.py`](tests/test_traffic.py) |
| **What is shown**: the command line, tables, charts and animation pages | 85 | [`test_animation_in_browser.py`](tests/test_animation_in_browser.py), [`test_animation_page.py`](tests/test_animation_page.py), [`test_charts.py`](tests/test_charts.py), [`test_command_line.py`](tests/test_command_line.py), [`test_experiments.py`](tests/test_experiments.py) |
| **The README, the slides and the engine's size** | 45 | [`test_readme.py`](tests/test_readme.py), [`test_slides.py`](tests/test_slides.py), [`test_size.py`](tests/test_size.py) |

**The rules engine**, by hand

- **How:** A few passengers; every position, stop and time is worked out on paper from the rules, and each scheduler must pick the elevator its rule names.
- **For example:** The brief's sample: passenger 1 takes 52 time steps, passenger 3 takes 40, passenger 2 takes 38.
- **What it does not prove:** That the rules are the right ones, or that a scheduler is good.

**The rules engine**, at random

- **How:** The computer makes up 150 small buildings at random, runs every scheduler in each, and after every run checks the rules that must always hold (listed below); then again with the sky lobby option on, where a building is big enough for one (3 elevators and 4 floors or more), and again with call history on for Lowest Added Time and Nearest Car. Also the crowd test (3.1).
- **For example:** In no run does an elevator carry more than its capacity, and everyone arrives.
- **What it does not prove:** Bigger buildings (more than 4 elevators, 15 floors or 20 passengers), and how long anyone waits beyond the crowd test's buildings (see [Known limits](#57-known-limits)).

**The traffic generator**

- **How:** The same seed always gives the same requests, and each pattern has its shape.
- **For example:** In the morning, most trips start at floor 1 going up.
- **What it does not prove:** That the traffic is like a real building's: its shares are assumptions ([D7](docs/assumptions.md#d7 "D7: The algorithms are compared on three generated traffic patterns plus the brief's 3-row sample: morning (about 80% of trips start at floor 1 going up), evening (most trips go down to floor 1) and lunchtime (people going out to lunch and coming back: in the first half of the period about 80% of trips go down to floor 1, in the second half about 80% start at floor 1 going up; the one going back up is not tied to anyone who went down, since the elevators see only the flow). Generation uses a fixed random seed so results can be repeated. How: call times are drawn at random across the period (at lunchtime, the lobby trips' within their half; with an odd number of steps the middle step belongs to both halves); in every pattern the other 20% of trips are random floor-to-floor, at any time; each pattern draws its own random numbers, so morning and evening are independent samples; ids are p1, p2, … in time order, zero-padded to the width of the passenger count (p001–p300 for 300); at least 1 passenger, 1 time step and 2 floors. The random 20% can also start or end at floor 1, so in a very small building the share is higher (morning, 2 floors: about 90%; 60 floors: about 80%). python -m elevator compare runs all three patterns by default with 300 passengers over 1,800 time steps and seed 1 (--pattern, --passengers, --duration, --seed to change), or the requests in a CSV file (not both), and then says how many rows were skipped. --seeds N runs N traffics (seeds --seed to --seed+N-1) and shows, for each scheduler, the brief's summary figures over the runs: the average wait, the average time in the elevator (average total minus average wait), the average total, each run's worst wait and worst total averaged over the runs, how many times the best possible average total it is (\"vs best\"), and in how many runs it had the lowest average total (ties count for each); then, on one line, each scheduler's shortest wait and shortest total in any run, and on another its median wait and the times someone was left behind, averaged over the runs; then, with 2 runs or more, one line for each other scheduler: a paired t-test of how much shorter the first scheduler's average total is, run by run on the same passengers (the average gap, its 95% confidence interval, t with runs − 1 degrees of freedom, and the two-sided p, shown as \"< 0.001\" below that; added 2026-12-13, #155); at least 1 run, and not together with a CSV file.")).

**What is shown**: the command line, tables, charts and animation pages

- **How:** Each shows the engine's own figures in the approved wording, and refuses settings it cannot run.
- **For example:** Each row of the comparison table equals that scheduler's own run on the same requests.
- **What it does not prove:** How a page looks: that is checked by eye on screenshots. The 14 that play a page in Chrome are skipped on a computer without Chrome.

**The README, the slides and the engine's size**

- **How:** Their figures are checked against the code, a fresh run of their commands or the README; every link leads somewhere, including each check in section 3 to its test and each rule to its row, with the rule's text on hover; the engine stays within 850 lines.
- **For example:** The total at the top of section 3 is the real number of tests.
- **What it does not prove:** That the breaking point table in 5.5 and the tables in 5.6 match a fresh run: they are copied from the commands they name.

---

- **The rules that must always hold** (`tests/test_invariants.py`): everyone arrives; elevators move at most one floor per step and stay within the floors they stop at; no elevator carries more than its capacity; people board at their origin and get off at their destination (or change at floor 1 or the sky lobby) with the elevator there; on every ride, the elevator only moves toward the floor where the passenger gets off; nobody is faster than a private elevator; each passenger's wait is all their waits added; the summary matches the passenger records and the events log; no scheduler sees a call before its time.
- **How much of the engine the tests run**: 517 of the 522 lines the measuring tool counts (99%), measured on 10 December. The 5 left are safety exits (a run with no passengers, an elevator with nowhere left to go) and the two-line hand-over to the command line, whose tests run it as a separate program. To measure it again: `pip install coverage`, then `coverage run --source=elevator -m pytest` and `coverage report`. The measuring tool slows every test down, so the slowest ones, such as the overload test, can run past their 10-second limit and fail; that is expected.
- **Tests that catch breaks**: each test that passed on its first run was checked by breaking the code on purpose and seeing it fail. Most pull requests that add tests list the breaks tried: [#20](https://github.com/freddubar/elevator-simulation/pull/20) lists twelve, such as an elevator carrying one more than its capacity and a passenger boarding against the elevator's direction.

### 3.5 What is not checked

- **That everyone is served eventually, in every building**: in every run the tests make, everyone arrives. The hard case is someone like Pia ([2.3](#23-how-lowest-added-time-meets-the-brief)), passed again and again while new callers fill the elevators: the crowd test makes up 30 such buildings, and under Lowest Added Time that passenger's wait does not grow when the crowd lasts 3 times longer, in all of them; but a test only tries cases, so nothing proves it for every building ([Known limits](#57-known-limits)).
- **The rules in bigger buildings**: the check after every run of the rules that must always hold covers only the random buildings, kept small so that all 150 run in seconds; buildings with more than 4 elevators, 15 floors or 20 passengers, such as section 5's 60 floors and 300 passengers, are not checked this way. A mistake that shows only with many passengers, such as a long queue at one floor, would not be caught.
- **Real traffic**: the passengers in the results are made up by the program, with shares that are assumptions ([D7](docs/assumptions.md#d7 "D7: The algorithms are compared on three generated traffic patterns plus the brief's 3-row sample: morning (about 80% of trips start at floor 1 going up), evening (most trips go down to floor 1) and lunchtime (people going out to lunch and coming back: in the first half of the period about 80% of trips go down to floor 1, in the second half about 80% start at floor 1 going up; the one going back up is not tied to anyone who went down, since the elevators see only the flow). Generation uses a fixed random seed so results can be repeated. How: call times are drawn at random across the period (at lunchtime, the lobby trips' within their half; with an odd number of steps the middle step belongs to both halves); in every pattern the other 20% of trips are random floor-to-floor, at any time; each pattern draws its own random numbers, so morning and evening are independent samples; ids are p1, p2, … in time order, zero-padded to the width of the passenger count (p001–p300 for 300); at least 1 passenger, 1 time step and 2 floors. The random 20% can also start or end at floor 1, so in a very small building the share is higher (morning, 2 floors: about 90%; 60 floors: about 80%). python -m elevator compare runs all three patterns by default with 300 passengers over 1,800 time steps and seed 1 (--pattern, --passengers, --duration, --seed to change), or the requests in a CSV file (not both), and then says how many rows were skipped. --seeds N runs N traffics (seeds --seed to --seed+N-1) and shows, for each scheduler, the brief's summary figures over the runs: the average wait, the average time in the elevator (average total minus average wait), the average total, each run's worst wait and worst total averaged over the runs, how many times the best possible average total it is (\"vs best\"), and in how many runs it had the lowest average total (ties count for each); then, on one line, each scheduler's shortest wait and shortest total in any run, and on another its median wait and the times someone was left behind, averaged over the runs; then, with 2 runs or more, one line for each other scheduler: a paired t-test of how much shorter the first scheduler's average total is, run by run on the same passengers (the average gap, its 95% confidence interval, t with runs − 1 degrees of freedom, and the two-sided p, shown as \"< 0.001\" below that; added 2026-12-13, #155); at least 1 run, and not together with a CSV file."): in the morning, about 80% of trips start at floor 1); nothing checks that the schedulers would rank the same on a real building's recorded calls.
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
| `--weight W` | 1 | Lowest Added Time only: how much the delay to people already assigned counts (0 = not at all, 2 = twice) |
| `--call-history` | off | Lowest Added Time and Nearest Car: use where people called from in the last 300 time steps (see [5.6](#56-with-call-history)) |
| `--out-dir DIR` | `output` | where the two logs and the animation page go |

### 4.2 Compare the schedulers: `compare`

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

"vs best" says how many times longer an average trip takes than the best possible one, where every passenger has their own elevator waiting at their floor; [Results](#5-results) explains it with an example.

It also writes `output/compare.html`, the page published at the link at the top: the three schedulers replaying the same people side by side on one clock, a switch between the traffic patterns, and a "Follow:" box where a passenger id shows that person's trip under each scheduler; clicking a line in the latest events does the same, and `?follow=p102` at the end of the address opens the page following p102.

| Add | What changes |
|---|---|
| `--pattern morning --passengers 500 --seed 2` | one pattern only, 500 people, another random traffic (the same seed always gives the same people) |
| `examples/brief_sample.csv`, or any CSV file | the requests in that file instead of generated people |
| `--seeds 10` | 10 random traffics per pattern, summarised in one row per scheduler: its average wait, time in the elevator and total, its worst wait and total, and how often it was best; no page |
| `--weight 0` | Lowest Added Time ignores the delay to people already assigned ([5.3](#53-fairness-vs-efficiency-the-fairness-weight)) |
| `--call-history` | Lowest Added Time and Nearest Car use where people called from recently ([5.6](#56-with-call-history)) |
| `--sky-lobby 30 --elevators 6` | Lowest Added Time only, without and with a sky lobby at floor 30; writes `output/sky-lobby.html` instead ([5.4](#54-express-elevators-and-a-sky-lobby)) |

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
| `weights` | Lowest Added Time's fairness weight, from 0 to 8 | [5.3](#53-fairness-vs-efficiency-the-fairness-weight) |
| `elevators` | 1 to 6 elevators, every scheduler | [5.5](#55-elevators-needed-and-the-breaking-point) |
| `load` | 100 to 600 people, every scheduler | [5.5](#55-elevators-needed-and-the-breaking-point) |
| `sky-lobby` | 3 and 6 elevators, without and with a sky lobby at floor 30, Lowest Added Time | [5.4](#54-express-elevators-and-a-sky-lobby) |
| `call-history` | how much of the next callers' delay counts (0 is call history off, 0.1 on), Lowest Added Time and Nearest Car; then again on 10 more traffics per pattern, kept for checking | [5.6](#56-with-call-history) |

`--pattern`, `--seeds`, `--passengers`, `--duration` and the building options change the traffics, and `--loads 50,100,150` the loads `load` tries. The runs are shared out over the computer's cores.

### 4.4 Redraw the README's charts: `charts`

```sh
python3 -m elevator charts
```

Runs the experiments behind the README's four charts again and redraws them in `docs/figures/`, replacing the ones there: the fairness weight chart in [5.3](#53-fairness-vs-efficiency-the-fairness-weight) and the morning, evening and lunchtime wait charts linked from [5.5](#55-elevators-needed-and-the-breaking-point). `--seeds 20` averages over 20 traffics instead of 10, and `--out-dir DIR` writes them elsewhere. Each point of a wait chart is the average of the runs' percentiles, not a percentile of every passenger pooled. The code that draws them uses only the standard library.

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
  schedulers.py         decides which elevator gets each call: Lowest Added Time, Nearest Car or Round Robin
  sweep.py              how one elevator moves in one time step: where it goes next, when it stops, who gets on, who is left behind
  traffic.py            makes random morning, evening or lunchtime people from a seed: the same seed, the same people
  __main__.py           two lines that hand `python3 -m elevator` over to the command line
  __init__.py           one line
elevator_tools/         everything that uses the engine without changing its rules
  cli.py                the command line: reads the command and its options and calls the files above
  reports.py            turns results into text: the summary, the compare and experiment tables, positions.csv and events.csv
  comparison.py         each scheduler's figures over several runs (compare --seeds): average and worst wait and total, how often best, paired t-tests
  experiments.py        runs one setting at several values on the same traffics, averages each value's figures, finds the breaking point
  charts.py             draws the experiment figures as the README's charts
  page_shots.py         takes the README's screenshots of the animation page (2.3) in headless Chrome
  animation.py          works out what every time step of a run looks like: elevators, waiting people, counters, events
  animation_page.html   the page that draws those time steps in the browser
  __init__.py           one line
```

[↑ Contents](#elevator-simulation)

## 5. Results

**The standard set-up**, used everywhere unless a part says otherwise: a 60-floor building, 3 elevators of capacity 10, 300 passengers over 1,800 time steps, and the same 10 random traffics for each pattern (morning, evening and lunchtime: seeds 1 to 10). Every figure is an average over those 10 runs. The worst wait is each run's longest wait, averaged over the runs; the 95th percentile wait is the wait that only 1 passenger in 20 waits longer than.

**In colour:** each part's main facts, each in a colour of its own ($`\color{orange}\text{orange}`$, then $`\color{dodgerblue}\text{blue}`$, then $`\color{mediumseagreen}\text{green}`$), and in the same colour the few figures in its table that show it (in 5.3, where a chart shows them, in the bullet that quotes it).

**Main findings**

- Lowest Added Time has the shortest average wait and total, and the shortest total in all 30 runs. Passengers spend about the same time inside the elevator under all three schedulers, so the whole gain is in the wait ([5.1](#51-the-three-schedulers-compared)).
- The busier the building, the bigger its lead: with 450 passengers its average total is 23–43% shorter than Nearest Car's; in a 20-floor building with 4 elevators, Nearest Car ties it in morning traffic ([5.2](#52-in-other-buildings)).
- The fairness weight 1 gives the shortest worst wait in morning and lunchtime traffic; a lower weight would save at most 1.2 time steps on the average total ([5.3](#53-fairness-vs-efficiency-the-fairness-weight)).
- With the same number of elevators, a sky lobby is slower in every pattern: about a third with 3 elevators, 12–18% with 6 ([5.4](#54-express-elevators-and-a-sky-lobby)).
- In morning traffic, 3 elevators under Lowest Added Time do better on average than 6 under Nearest Car, and their long waits are shorter ([5.5](#55-elevators-needed-and-the-breaking-point)).
- With 600 passengers and 3 elevators, Lowest Added Time's worst wait is 174 to 281 time steps, against 731 to 1,600 for Round Robin ([5.5](#55-elevators-needed-and-the-breaking-point)).
- Call history shortens Lowest Added Time's average total by 4.6 to 5.6 time steps on traffics it was never tuned on ([5.6](#56-with-call-history)).

### 5.1 The three schedulers compared

**Lowest Added Time has the shortest average wait and total, and $`\color{orange}\text{the shortest total in all 30 runs}`$. $`\color{dodgerblue}\text{Passengers spend about the same time inside the elevator under all three schedulers}`$ (morning: 31.29 to 31.96 time steps), so the whole gain is in the wait.**

**Morning**

| Scheduler | Avg wait | Avg in elevator | Avg total | Worst wait | Worst total | vs best | Best in |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lowest Added Time | 26.74 | $`\color{dodgerblue}\text{31.96}`$ | 58.69 | 82.2 | 136.2 | 1.95x | $`\color{orange}\text{10 of 10}`$ |
| Nearest Car | 50.27 | $`\color{dodgerblue}\text{31.75}`$ | 82.02 | 151.8 | 199.4 | 2.73x | 0 of 10 |
| Round Robin | 55.19 | $`\color{dodgerblue}\text{31.29}`$ | 86.48 | 125.7 | 179.3 | 2.88x | 0 of 10 |

**Evening**

| Scheduler | Avg wait | Avg in elevator | Avg total | Worst wait | Worst total | vs best | Best in |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lowest Added Time | 30.33 | 30.67 | 61.00 | 113.7 | 171.6 | 2.07x | $`\color{orange}\text{10 of 10}`$ |
| Nearest Car | 41.61 | 31.14 | 72.75 | 155.1 | 195.1 | 2.46x | 0 of 10 |
| Round Robin | 55.07 | 30.85 | 85.92 | 125.8 | 182.0 | 2.91x | 0 of 10 |

**Lunchtime**

| Scheduler | Avg wait | Avg in elevator | Avg total | Worst wait | Worst total | vs best | Best in |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lowest Added Time | 28.10 | 31.74 | 59.84 | 98.4 | 153.4 | 1.99x | $`\color{orange}\text{10 of 10}`$ |
| Nearest Car | 46.44 | 31.80 | 78.23 | 180.8 | 223.6 | 2.60x | 0 of 10 |
| Round Robin | 55.82 | 31.40 | 87.22 | 125.7 | 181.1 | 2.89x | 0 of 10 |

The shortest wait is 1 time step and the shortest total 3 to 4 under every scheduler. "vs best" is the average total divided by the best possible: each passenger with their own elevator waiting at their floor, so the floors they travel plus 2 steps, one to get on and one to get off (30.04 in the morning). 3 elevators cannot give 300 passengers one each, so no scheduler can reach 1.00x; how close one could get is in [7.1](#71-first-find-out-how-much-better-it-could-get).

- **The gain is all in the wait.** Lowest Added Time's average wait is 27 to 30 time steps, against 42 to 50 for Nearest Car and about 55 for Round Robin. Inside the elevator, the three differ by less than 1 time step.
- **Most of the lead comes from the replay.** Even counting only the new passenger's own time (fairness weight 0, [5.3](#53-fairness-vs-efficiency-the-fairness-weight)), Lowest Added Time beats Nearest Car by 8 to 24 time steps on the average total.
- **The slowest passengers gain too.** Its worst wait is 82 to 114 time steps, against 152 to 181 for Nearest Car and about 126 for Round Robin.
- **How the waits are spread**, in the morning:
  - Nearest Car looks only at distance, not at how many stops an elevator already has: most people wait little, a few very long (average wait 50, the passenger in the middle 36), and it leaves someone behind a full elevator about 7 times a run.
  - Round Robin ignores where the elevators are, so nearly everyone waits about the same (average wait 55, the passenger in the middle 54), and its worst wait stays below Nearest Car's.
  - Under Lowest Added Time, the passenger in the middle waits 25, and nobody is left behind.

*How it was run:* `python3 -m elevator compare --seeds 10`, the standard set-up. It prints these tables, and under each the shortest waits and totals, the median waits, the times someone was left behind and the paired t-tests below.

**How far to trust this comparison.** Each row is a question to ask before trusting it.

| Question | How it is checked | Answer |
|---|---|---|
| **Is it better than simpler schedulers?** | Nearest Car and Round Robin get exactly the same passengers, at the same times. | Yes: the lowest average total time in the morning, evening and lunchtime. |
| **Could it be the luck of one run?** | 10 random traffics per pattern, then 50 (`python3 -m elevator compare --seeds 50`). | Unlikely. It is fastest in all 30 runs, and in all 150; with 50 traffics per pattern, every average total is within 1.3% of the table's. |
| **Can anyone get the same numbers?** | Each random traffic comes from a seed, a number that always gives the same passengers; the tests re-run the tables in 5.1, 5.2 and 5.4 and the elevators tables in 5.5, and with them the result at the top of this README. | Partly. The breaking point table in 5.5 and the tables in 5.6 are copied from their commands, which take about 20 and 30 seconds, not re-run. |
| **Does it help the slowest passengers too, not only the average?** | A single run's summary shows the median, the 95th and 99th percentile, the worst wait and the 5 slowest passengers; the tables above, the worst wait over 10 runs. | Yes. Morning, worst wait: 82.2 time steps, against 151.8 for Nearest Car and 125.7 for Round Robin (average of the 10 runs). |
| **Was call history checked on traffics it was not tuned on?** | Call history ([5.6](#56-with-call-history)) has one setting picked by trying values: what share of the next callers' expected extra wait it counts. A tenth was chosen on seeds 1 to 10, with seeds 11 to 20 also looked at; seeds 21 to 30 played no part in choosing it and were kept to check it. | Yes. On seeds 21 to 30, call history still shortens Lowest Added Time's average total in every pattern, by 4.6 to 5.6 time steps. |
| **Is the difference bigger than chance?** | All three schedulers get the same passengers in every run, so each run gives a pair to compare: by counting wins, and by a paired t-test (below). | Yes. Lowest Added Time beats Nearest Car and Round Robin in all 150 runs, each on the same passengers: if they were equally good, that would be like a coin landing heads 150 times in a row. The t-test agrees: every p is below 0.001. |
| **Does it hold on a real building's traffic?** | — | No. The traffic is generated (morning: about 80% of trips start at floor 1), and whether the ranking holds when that mix changes is not checked. |
| **How close is it to the best possible?** | Every run prints the best possible average total: each passenger with their own elevator waiting at their floor. | Not known. Trips take about twice that (1.95x to 2.07x), but 3 elevators cannot give 300 passengers one each; the best a real schedule could reach is only planned ([7.1](#71-first-find-out-how-much-better-it-could-get)). |

**Is the difference bigger than chance? The paired t-test.** In each pattern, the 10 runs give 10 pairs: the same passengers under Lowest Added Time and under the other scheduler. The test looks at the 10 gaps between their average totals.

| Lowest Added Time against | Average gap per run | 95% confidence interval | t | p |
|---|---:|---:|---:|---:|
| Nearest Car, morning | 23.32 shorter | 20.89 to 25.75 | 21.71 | below 0.001 |
| Round Robin, morning | 27.79 shorter | 26.00 to 29.57 | 35.24 | below 0.001 |
| Nearest Car, evening | 11.75 shorter | $`\color{mediumseagreen}\text{9.41 to 14.10}`$ | 11.33 | below 0.001 |
| Round Robin, evening | 24.92 shorter | 22.57 to 27.26 | 24.04 | below 0.001 |
| Nearest Car, lunchtime | 18.40 shorter | 14.68 to 22.12 | 11.19 | below 0.001 |
| Round Robin, lunchtime | 27.38 shorter | 25.47 to 29.29 | 32.45 | below 0.001 |

**One row worked through: Lowest Added Time against Nearest Car, evening**, the row whose range starts lowest (in green). Each of the 10 traffics (seeds 1 to 10) is run under both schedulers, and the gap is Nearest Car's average total minus Lowest Added Time's, worked out before rounding (so a gap can differ by 0.01 from the two figures above it):

| Seed | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Lowest Added Time | 57.85 | 57.01 | 58.48 | 62.31 | 63.18 | 61.44 | 64.07 | 64.14 | 59.53 | 61.99 |
| Nearest Car | 74.69 | 70.54 | 71.11 | 73.63 | 70.19 | 73.96 | 79.38 | 71.19 | 72.02 | 70.82 |
| Gap | 16.84 | 13.53 | 12.64 | 11.32 | 7.02 | 12.52 | 15.31 | 7.05 | 12.49 | 8.83 |

1. **The average gap.** The 10 gaps add up to 117.537 (before each is rounded); divided by 10, that is **11.7537** time steps.
2. **How much the gaps vary.** They run from 7.02 to 16.84. Their standard deviation, the usual measure of how far gaps sit from their average, is **3.2806** time steps.
3. **The standard error** is how much the average of 10 gaps would move if 10 other traffics were drawn. Averaging cancels part of the scatter, so it is the scatter divided by the square root of the number of runs: 3.2806 ÷ √10 = 3.2806 ÷ 3.1623 = **1.0374** time steps.
4. **t** is the average gap counted in standard errors: 11.7537 ÷ 1.0374 = **11.33**. The gap is 11 times the amount by which the luck of the draw typically moves it.
5. **The 95% confidence interval** is the average gap give or take 2.2622 standard errors: 11.7537 ± 2.2622 × 1.0374 = 11.7537 ± 2.3468, so **9.41 to 14.10** time steps.
   - **Why 2.2622.** Draw 10 other traffics and the average gap comes out a little different. Do it many times, and count how far each average lands from the true average gap (the one endless traffics would give), in standard errors, each set's worked out from its own 10 gaps: those distances pile up in a bell curve, the first picture below. 95 in 100 land within 2.2622 of the middle. So a range of 2.2622 standard errors either side of the average holds the true gap 95 times in 100: of 100 sets of 10 traffics, about 95 give a range that holds it, and 5 miss. Our set gives 9.41 to 14.10. The 95 in 100 is about the method, not a chance that this one range holds the true gap.
   - **What 1.96 is.** The same number for the normal curve, the textbook bell curve: 95 in 100 land within 1.96 of its middle. It is the number to use when the true scatter of the gaps is known. Here it is not: the standard error is worked out from only 10 gaps and can come out too small, so the curve for 10 runs, Student's t curve (9 degrees of freedom: 10 − 1), is fatter at the ends, and its middle 95 in 100 reach out to 2.2622. The more runs, the better the guess at the scatter, and the closer the number comes to 1.96: with 50 runs it is 2.01.

   ![A bell curve of where the average of 10 gaps lands, counted in standard errors from the true average gap, each set's standard error worked out from its own 10 gaps. The solid curve is for 10 runs (Student's t curve, 9 degrees of freedom): its shaded middle, from −2.26 to +2.26, holds 95 in 100 of the averages, and 2.5 in 100 land beyond each end. The dashed curve, the normal curve, is for when the true scatter is known: a little taller in the middle and thinner at the ends, its middle 95 in 100 reach only from −1.96 to +1.96. In the evening row against Nearest Car, our set's standard error is 1.0374 time steps, so 2.26 of them are 2.35 time steps.](docs/figures/bell-curve.svg)

6. **p** asks: if Lowest Added Time and Nearest Car were in fact equally good, so that the true gap is 0, how often would 10 runs give a t as far from 0 as 11.33, or farther, either way? If they were, t would land on the same bell curve, centred on 0 (the second picture). Out at 11.33 the curve is flat on the line: p = **0.0000013**, about 1 chance in 800,000.
   - **The usual line is p = 0.05.** At t = 2.26, p would be 0.05, 1 chance in 20: if the two were equally good, a t beyond 2.26 either way would still come up 5 times in 100. Below 0.05, a result is called statistically significant. 11.33 is far beyond it.
   - **What p is not.** It is not the chance that the two schedulers are equally good. It is how surprising these 10 runs would be if they were.
   - **Read it as a rough figure.** That far out, p leans on the gaps scattering like a bell curve, which 10 runs cannot confirm: read it as far below 0.001 (1 in 1,000), not as exactly 1 in 800,000.

   ![If Lowest Added Time and Nearest Car were equally good, the true gap would be 0, and the t of 10 runs would land on the same bell curve, centred on 0. Its two ends beyond −2.26 and +2.26 are shaded: 5 in 100 land there, 2.5 at each end, which is p = 0.05. The t of our 10 runs, 11.33, is marked far to the right, where the curve is flat on the line: a t this far from 0, either way, comes up 0.0000013 of the time, about 1 in 800,000. That is p.](docs/figures/bell-curve-p.svg)

- **Every row, read the same way.** The range, t and p are one test read three ways, and all six rows read the same:
  - $`\color{mediumseagreen}\text{Even the lowest end of every range is above 9 time steps}`$: 0, "equally good", is far outside every range.
  - t is 11 to 35, far beyond 2.26, the line for p = 0.05.
  - Every p is below 0.001. Six comparisons are made at once, which gives luck six chances to make one look good; the usual allowance for that multiplies each p by 6, and every p is still below 0.001. The ranges are not widened for it.
- **What it does not show.** It says the gap is not the luck of which random traffics were drawn, in this building with this traffic generator. It says nothing about a real building's traffic, or other buildings (those are in [5.2](#52-in-other-buildings)). It also assumes the 10 gaps scatter roughly like a bell curve, which 10 runs cannot confirm. Counting wins (the coin) needs no such assumption, and says the same.
- **Are 10 runs enough?** For this conclusion, yes. On 50 traffics per pattern (`python3 -m elevator compare --seeds 50`), the t-test says the same, with ranges less than half as wide (Nearest Car, morning: 21.86 to 23.82, against 20.89 to 25.75 with 10) and t above 26 in every row. With 50 runs the bell-curve assumption also matters much less: an average of 50 gaps scatters close to a bell curve unless a few gaps lie far out from the rest. The 50 traffics include the 10 above, so this adds runs; it is not a separate check.

*How it was run:* `python3 -m elevator compare --seeds 10` prints one paired t-test line under each table, for each of the other two schedulers.

### 5.2 In other buildings

**$`\color{orange}\text{The busier the building, the bigger the lead}`$: in morning traffic, Lowest Added Time's average total is 28% shorter than Nearest Car's with 300 passengers, and 43% with 450. In a 20-floor building with 4 elevators, $`\color{dodgerblue}\text{Nearest Car ties it in morning traffic}`$.**

Average total time under Lowest Added Time against Nearest Car, and how much shorter it is with Lowest Added Time:

| Building | Morning | Evening | Lunchtime |
|---|---|---|---|
| The standard one: 60 floors, 3 elevators, 300 passengers | 58.69 against 82.02 ($`\color{orange}\text{28\%}`$) | 61.00 against 72.75 (16%) | 59.84 against 78.23 (24%) |
| 60 floors, 3 elevators, **450 passengers** | 70.90 against 123.61 ($`\color{orange}\text{43\%}`$) | 67.39 against 87.15 (23%) | 70.11 against 101.59 (31%) |
| **20 floors, 4 elevators**, 300 passengers | 19.90 against 19.82 ($`\color{dodgerblue}\text{−0.4\%}`$) | 19.37 against 20.58 (6%) | 19.44 against 20.41 (5%) |
| **10 floors, 2 elevators**, 300 passengers | 11.50 against 12.35 (7%) | 11.91 against 12.69 (6%) | 11.81 against 12.54 (6%) |

- In the 20-floor building, in the morning, each of the two is best in 5 of the 10 runs. In every other row, Lowest Added Time is best in all 10.
- The lead is smallest in the shorter buildings, where trips are short, and largest when 3 elevators carry more people than usual.
- With 450 passengers, Round Robin overtakes Nearest Car in the morning and at lunchtime (95.99 against 123.61 in the morning).

*How it was run:* `python3 -m elevator compare --seeds 10` with `--passengers 450`, with `--floors 20 --elevators 4`, and with `--floors 10 --elevators 2`; everything else as in the standard set-up.

### 5.3 Fairness vs efficiency: the fairness weight

The brief's bonus asks about the trade-off between “fairness” and “efficiency”. Here, efficiency is a low average total time (most passengers arrive quickly), and fairness is a low 95th percentile wait and worst wait (nobody left far behind). Lowest Added Time makes that trade-off at every call, through the weight in its formula ([2.1](#21-lowest-added-time)):

```text
added time = the new passenger's time + weight × (each other passenger's delay, added up)
```

For each elevator, the new passenger's time is how many time steps after their call they would arrive (the code counts from step 0 instead, which adds the same to every elevator and changes no choice), and each other passenger's delay is how many steps later someone already assigned to that elevator would arrive with the new call than without it. The call goes to the elevator whose added time is lowest. The weight says how much the delay to others counts: at 0 not at all, at 1 (the default) as much as the new passenger's own time, at 8 eight times as much. Below 1 the scheduler favours the new passenger, above 1 the people already assigned; it never sees the average or the long waits. At every weight, no overbooking applies as well ([C12](docs/assumptions.md#c12 "C12: Lowest Added Time does not overbook: it does not assign a call to an elevator if the replay (C9) shows that someone assigned to that elevator before the call would be left behind more times with it than without; among the other elevators it picks the elevator whose added time is lowest (C5). If every elevator would, it picks the elevator whose added time is lowest among them all. The new passenger may be the one left behind: they called last. This holds at every weight; with one elevator there is no choice.")): a call never goes to an elevator where it would leave behind someone assigned to it earlier, unless every elevator would.

**For example:** Cara's call from [2.1](#21-lowest-added-time), at three weights. In E1 she would arrive 8 time steps after calling, and Anna and Ben, already riding E1, would each arrive 2 steps later than without her: 4 in all. In E2 she would arrive 10 steps after calling, and nobody would be delayed.

| Weight | E1's added time: 8 + weight × 4 | E2's added time: 10 + weight × 0 | Cara gets |
|---|---|---|---|
| 0 | 8 + 0 × 4 = 8 | 10 | E1 |
| 0.25 | 8 + 0.25 × 4 = 9 | 10 | E1 |
| 1 (default) | 8 + 1 × 4 = 12 | 10 | E2 |

At weight 0, Cara arrives at step 12 and Anna and Ben at step 17; at weight 1, Cara at step 14 and Anna and Ben at step 15.

The same choice over whole days of traffic: [the standard set-up](#5-results) at weights 0 to 8, one line per traffic pattern.

![Average total time, 95th percentile wait and worst wait at each fairness weight, one line per traffic pattern](docs/figures/weight-tradeoff.svg)

- **A middle weight is best.** On all three patterns, the lowest average total time and the lowest 95th percentile wait are both at a weight from 0.25 to 2, and in that range the average total time moves by less than 2 time steps.
- **The trade-off is in the worst wait.** Weight 0.25 or 0.5 gives a slightly lower average total (morning: 58.18 at weight 0.25, against 58.69), weight 1 a shorter worst wait (morning: $`\color{orange}\text{82.2}`$, against $`\color{orange}\text{92.5}`$ at weight 0.25; lunchtime: $`\color{orange}\text{98.4}`$, against $`\color{orange}\text{112.2}`$).
- **Ignoring the delay to others makes the long waits longer.** At weight 0, the evening 95th percentile wait is 89.8 time steps, against 73.2 at weight 1.
- **Counting it too heavily slows everyone.** At weight 8, the morning average total time is 68.14 time steps, against 58.69 at weight 1.

**Weight 1 stays the default: it gives $`\color{orange}\text{the shortest worst wait in morning and lunchtime traffic}`$, while a lower weight would save at most 1.2 time steps on the average total.**

*How it was run:* `python3 -m elevator experiment weights`: Lowest Added Time at weights 0, 0.25, 0.5, 1, 2, 4 and 8, the standard set-up. `python3 -m elevator charts` draws the chart from the same runs.

### 5.4 Express elevators and a sky lobby

**With the same number of elevators, a sky lobby is slower in every pattern: $`\color{orange}\text{about a third slower with 3 elevators}`$, $`\color{dodgerblue}\text{12–18\% with 6}`$.**

The same 60-floor building with a sky lobby at floor 30. Express elevators stop only at floors 1 and 30, low elevators at floors 1 to 29, high elevators at floors 30 to 60, a third of the elevators each. Someone going from floor 1 to floor 45 changes at floor 30; someone going from floor 28 to floor 35 rides down to floor 1 first and changes twice. The time standing at floor 1 or 30 counts as waiting.

| Traffic | Elevators | Average total, without | Average total, with sky lobby | 95th percentile wait, without | 95th percentile wait, with sky lobby | Worst wait, without | Worst wait, with sky lobby |
|---|---:|---:|---:|---:|---:|---:|---:|
| Morning | 3 | 58.69 | 81.27 | 58.2 | 98.3 | 82.2 | 135.7 |
| Morning | 6 | 52.60 | 58.93 | 49.7 | 55.2 | 66.1 | 77.3 |
| Evening | 3 | $`\color{orange}\text{61.00}`$ | $`\color{orange}\text{81.23}`$ | 73.2 | 95.9 | 113.7 | 143.7 |
| Evening | 6 | $`\color{dodgerblue}\text{49.87}`$ | $`\color{dodgerblue}\text{58.66}`$ | 54.9 | 58.5 | 72.0 | 85.4 |
| Lunchtime | 3 | 59.84 | 81.02 | 63.3 | 94.0 | 98.4 | 132.3 |
| Lunchtime | 6 | 51.76 | 59.36 | 51.6 | 59.0 | 68.9 | 80.7 |

- **With 3 elevators**, one of each kind, every call has only one elevator it can go to: the average total time is about a third higher (evening: 61.00 without, 81.23 with).
- **With 6 elevators** the gap shrinks to 12–18% in the average total time (evening: 49.87 without, 58.66 with), 7–14% in the 95th percentile wait and 17–19% in the worst wait.
- **What it buys a real tower**, more usable office space on each floor ([Wikipedia: Sky lobby](https://en.wikipedia.org/wiki/Sky_lobby)), is outside a simulation that measures only time. Every floor also takes the same time here, so the express elevators' long run without stops gains nothing over many short ones; see [Other improvements](#73-other-improvements).

*How it was run:* `python3 -m elevator experiment sky-lobby`: Lowest Added Time, the standard set-up with 3 and with 6 elevators. Watch it: [the two 6-elevator buildings side by side](https://freddubar.github.io/elevator-simulation/sky-lobby/), with the same people on one clock, morning, evening and lunchtime.

### 5.5 Elevators needed and the breaking point

**In morning traffic, $`\color{orange}\text{3 elevators under Lowest Added Time do better on average than 6 under Nearest Car}`$ (58.69 against 60.56), and $`\color{dodgerblue}\text{their long waits are shorter}`$ (95th percentile wait 58.2 against 104.1, worst wait 82.2 against 121.5). With 3 elevators and 600 passengers, $`\color{mediumseagreen}\text{Lowest Added Time's long waits stay the shortest}`$ in every pattern (worst wait 174 to 281 time steps, against 731 to 1,600 for Round Robin and 945 to 1,417 for Nearest Car).**

Two sides of one question, how much traffic the elevators can carry: more elevators for the same 300 passengers, then more passengers for the same 3 elevators.

**More elevators, the same 300 passengers.**

| Morning | Average total | 95th percentile wait | Worst wait |
|---|---:|---:|---:|
| 3 elevators, Lowest Added Time | $`\color{orange}\text{58.69}`$ | $`\color{dodgerblue}\text{58.2}`$ | $`\color{dodgerblue}\text{82.2}`$ |
| 6 elevators, Nearest Car | $`\color{orange}\text{60.56}`$ | $`\color{dodgerblue}\text{104.1}`$ | $`\color{dodgerblue}\text{121.5}`$ |

Average total time with 1 to 6 elevators:

**Morning**

| Elevators | Lowest Added Time | Nearest Car | Round Robin |
|---|---:|---:|---:|
| 1 | 584.38 | 584.38 | 584.38 |
| 2 | 78.52 | 107.03 | 97.71 |
| **3 (default)** | 58.69 | 82.02 | 86.48 |
| 4 | 54.60 | 73.76 | 82.86 |
| 5 | 53.40 | 66.11 | 78.85 |
| 6 | 52.60 | 60.56 | 75.22 |

**Evening**

| Elevators | Lowest Added Time | Nearest Car | Round Robin |
|---|---:|---:|---:|
| 1 | 483.99 | 483.99 | 483.99 |
| 2 | 78.01 | 96.73 | 99.82 |
| **3 (default)** | 61.00 | 72.75 | 85.92 |
| 4 | 53.41 | 63.37 | 81.58 |
| 5 | 50.99 | 58.92 | 77.00 |
| 6 | 49.87 | 55.95 | 73.56 |

**Lunchtime**

| Elevators | Lowest Added Time | Nearest Car | Round Robin |
|---|---:|---:|---:|
| 1 | 367.55 | 367.55 | 367.55 |
| 2 | 76.22 | 104.52 | 98.92 |
| **3 (default)** | 59.84 | 78.23 | 87.22 |
| 4 | 54.92 | 68.53 | 82.23 |
| 5 | 52.31 | 61.96 | 79.48 |
| 6 | 51.76 | 58.63 | 75.70 |

- In every pattern, 3 elevators under Lowest Added Time beat 4 under Nearest Car and 6 under Round Robin on the average total. In evening traffic Nearest Car with 5 elevators overtakes it; at lunchtime it takes 6 (58.63).
- With 6 elevators, Nearest Car's typical passenger waits less: the passenger in the middle waits 15.7 time steps, against 24.6 under Lowest Added Time with 3.
- With 1 elevator every scheduler gives the same result, since every call must go to it. Going from 1 elevator to 2 is the biggest gain; after 3, each extra elevator helps less (morning: 58.69, 54.60, 53.40, 52.60).

*How it was run:* `python3 -m elevator experiment elevators`: every scheduler with 1 to 6 elevators, the standard set-up; it also prints the 95th percentile and worst wait. The middle passenger's waits: `python3 -m elevator compare --seeds 10 --pattern morning`, with `--elevators 6` for Nearest Car's.

**More passengers, the same 3 elevators: the breaking point.** Unsurprisingly, long waits grow once more people call than 3 elevators can carry.

| Worst wait, 600 passengers | Lowest Added Time | Nearest Car | Round Robin |
|---|---:|---:|---:|
| Morning | $`\color{mediumseagreen}\text{280.6}`$ | 945.4 | 731.1 |
| Evening | $`\color{mediumseagreen}\text{173.8}`$ | 1416.8 | 1599.7 |
| Lunchtime | $`\color{mediumseagreen}\text{205.5}`$ | 958.0 | 872.5 |

A scheduler breaks at the first load where its 95th percentile wait is more than twice its value at 100 passengers: Nearest Car at 500 passengers in every pattern, Round Robin at 600, and Lowest Added Time at 600 in morning and lunchtime traffic (in evening traffic it has not broken by 600).

*How it was run:* `python3 -m elevator experiment load`: every scheduler with 100 to 600 passengers over the same 1,800 time steps, the standard set-up otherwise; it prints each scheduler's waits at each load and its breaking point. `python3 -m elevator charts` draws them: [morning](docs/figures/wait-by-load-morning.svg), [evening](docs/figures/wait-by-load-evening.svg), [lunchtime](docs/figures/wait-by-load-lunchtime.svg).

### 5.6 With call history

**On 10 traffics never used to tune it, call history $`\color{orange}\text{shortens Lowest Added Time's average total by 4.6 to 5.6 time steps}`$ in every pattern, and Nearest Car's by 1.2 to 3.1.**

Call history is off by default, so that the other parts compare the three schedulers on their own. `--call-history` (on `run` and `compare`) switches it on for Lowest Added Time and Nearest Car. They then look at where people called from in the last 300 time steps, and use it in two ways:

- **Idle elevators go where people call from** ([C11](docs/assumptions.md#c11 "C11: With call history on (C10), idle elevators move toward the floors people called from in the last 300 time steps, one floor per time step. Every 10 time steps, and whenever an elevator becomes idle or busy, the target floors are worked out again: one per idle elevator, placed one at a time, each at the floor that most lowers the sum, over every floor called from, of the calls there in the last 300 time steps × the floors to the nearest target. The lowest idle elevator takes the lowest target, the next one the next, and so on. An idle elevator given a call serves it as usual. With no calls in the last 300 time steps, or with a sky lobby, idle elevators stay where they are. Only floors people called from are tried, and of equally good floors the lowest; with more idle elevators than floors called from, the extra ones head for the lowest of those floors, and idle elevators on the same floor take their targets in elevator order (E1 first).")). An elevator with nothing to do moves toward the floors people called from recently, instead of staying where it stopped: in the morning, mostly floor 1.
- **A call also counts the wait it would cause the next callers** ([C10](docs/assumptions.md#c10 "C10: Call history is off by default: each scheduler runs as in C1, C5, C8 and C9, and Results compare them that way. --call-history on run and compare switches it on for Lowest Added Time and Nearest Car; run refuses it with Round Robin, and compare runs Round Robin as usual. With it on, Lowest Added Time's added time also counts 0.1 × the next callers' delay, and Nearest Car picks, among its suitable elevators (C8), the one with the smallest distance + 0.1 × the next callers' delay. For each floor where people called in the last 300 time steps, the next callers' delay adds: the calls there in those steps ÷ 300 × how many steps longer the elevator would be busy with the new call × half of how many steps later the first elevator could reach that floor. An elevator could reach a floor once everyone on board or assigned to it has arrived (from the same replay as C9), then going straight there; an idle elevator at once. With one elevator it is not counted. With it on, idle elevators also move toward the floors people called from (C11).")): before giving a call to an elevator, the scheduler estimates how much longer people likely to call soon would wait because that elevator is busy with this call, and counts a tenth of it against that elevator.

**The next callers' delay**, for one elevator taking one call:

```text
next callers' delay = for each floor people called from in the last 300 time steps (the new call included), add up
      calls from that floor ÷ 300                            → how many people call there per time step
    × time steps longer this elevator is busy with the call  → how long they go on calling meanwhile
    × time steps later the first elevator could reach that
      floor, against this elevator not taking the call, ÷ 2  → how much longer each of them waits
```

The first two factors give how many people would call from that floor while the elevator is busy, the third how much longer each would wait. The third is halved as a rough average, since they call at different moments; the halving is an estimate set in the rules, not measured. Lowest Added Time then gives the call to the elevator whose added time + 0.1 × next callers' delay is lowest (added time as in [5.3](#53-fairness-vs-efficiency-the-fairness-weight)), Nearest Car to the suitable elevator (or, with none suitable, any elevator) whose distance + 0.1 × next callers' delay is smallest.

Example, made up, a busier morning than the standard one: 240 people called from floor 1 in the last 300 time steps, and nobody called from anywhere else. E1 is idle at floor 1, E2 idle at floor 5, nobody on board either. Someone on floor 2 calls to go to floor 40. With E1, they arrive in 41 time steps: 1 floor up to them, 1 step to get on, 38 floors, 1 step to get off; with E2, in 43 (3 floors down instead of 1 up). Both elevators were idle, so each is busy exactly that much longer, and with nobody else on board, the added time is the new passenger's own time.

| Lowest Added Time, call history on | E1 | E2 |
|---|---|---|
| The new passenger arrives in (the added time) | 41 time steps | 43 time steps |
| Busy longer with the call | 41 time steps | 43 time steps |
| Floor 1: an elevator could reach it | 4 time steps later (E2, from floor 5) | 0 time steps later (E1 is there) |
| Floor 2, the new call: an elevator could reach it | 2 time steps later (E2, from floor 5, instead of E1 from floor 1) | 0 time steps later (E1, from floor 1) |
| Next callers' delay | 240 ÷ 300 × 41 × 4 ÷ 2 + 1 ÷ 300 × 41 × 2 ÷ 2 = 65.6 + 0.14 = 65.74 | 0 |
| Added time + 0.1 × next callers' delay | 41 + 6.57 = 47.57 | 43 + 0 = 43 |

Without call history E1 takes the call (41 against 43). With it, E2 does: sending E1 would leave the people about to call from floor 1 waiting 4 time steps longer, for E2 to come down from floor 5. A tenth was picked after trying 0.05, 0.1, 0.15 and the whole estimate; counted in full, it makes every pattern slower (below).

**Morning**

| Scheduler | Call history | Avg total | 95th pct wait | Worst wait | Faster than off |
|---|---|---:|---:|---:|---:|
| Lowest Added Time | off | $`\color{orange}\text{60.45}`$ | 59.5 | 88.7 | |
| Lowest Added Time | on | $`\color{orange}\text{55.81}`$ | 57.9 | 83.3 | 10 of 10 |
| Nearest Car | off | 82.90 | 119.1 | 164.4 | |
| Nearest Car | on | 80.40 | 117.9 | 165.7 | 8 of 10 |

**Evening**

| Scheduler | Call history | Avg total | 95th pct wait | Worst wait | Faster than off |
|---|---|---:|---:|---:|---:|
| Lowest Added Time | off | $`\color{orange}\text{60.89}`$ | 72.2 | 106.9 | |
| Lowest Added Time | on | $`\color{orange}\text{56.13}`$ | 66.9 | 105.6 | 10 of 10 |
| Nearest Car | off | 71.93 | 114.3 | 136.3 | |
| Nearest Car | on | 68.86 | 109.6 | 136.8 | 8 of 10 |

**Lunchtime**

| Scheduler | Call history | Avg total | 95th pct wait | Worst wait | Faster than off |
|---|---|---:|---:|---:|---:|
| Lowest Added Time | off | $`\color{orange}\text{61.63}`$ | 68.8 | 104.7 | |
| Lowest Added Time | on | $`\color{orange}\text{56.00}`$ | 59.4 | 96.2 | 10 of 10 |
| Nearest Car | off | 78.13 | 117.5 | 150.8 | |
| Nearest Car | on | 76.91 | 116.4 | 163.3 | 7 of 10 |

- **On the 10 traffics it was tuned on** (seeds 1 to 10), Lowest Added Time's average total time goes from 58.69 to 56.06 (morning), 61.00 to 55.84 (evening) and 59.84 to 55.99 (lunchtime); it is faster on 29 of the 30 traffics.
- **The worst wait** under Lowest Added Time is shorter on the check traffics in every pattern (lunchtime: 104.7 off, 96.2 on), but on the tuning traffics longer in the morning and at lunchtime (morning: 82.2 off, 85.2 on).
- **Too much is worse than none.** Counted in full, the delay makes Lowest Added Time slower than with call history off in every pattern (evening 71.37 against 60.89).
- **The gain comes from the two parts together**; how much each gives alone is not measured.

*How it was run:* `python3 -m elevator experiment call-history`: both schedulers with call history off and on, on the standard 10 traffics (seeds 1 to 10), where its setting was picked, and on 10 more never used to pick it (seeds 21 to 30).

### 5.7 Known limits

Where the simulation as built falls short: the first two showed up when the schedulers were run, the third follows from a rule chosen at the start. [docs/assumptions.md](docs/assumptions.md) notes each one too.

- **Speed under heavy overload.** Lowest Added Time replays each elevator's whole remaining route for every call, so it slows sharply when far more people call than the elevators can carry: 600 people over 600 steps of morning rush take about 30 seconds (Round Robin: under 1 second). Normal loads run in well under a second.
- **Under Round Robin or Nearest Car, or with a single elevator, someone further along can be passed again and again** while new callers keep coming: the elevators fill up on the floors they reach before hers. Everyone is served once new callers stop; in every case tested, Lowest Added Time with 2 or more elevators gets them on board ([2.3](#23-how-lowest-added-time-meets-the-brief), and the crowd test in [3.1](#31-the-briefs-rules-they-must-hold-in-every-run)).
- **No upper limit on a request's time** ([D10](docs/assumptions.md#d10 "D10: There is no upper limit on a request's time. A request at time 1,000,000 is valid, and the run ticks every step up to it, so the positions log has a million rows.")). The brief asks for one positions-log row per time step, so a request at time 1,000,000 makes a run of a million steps and a log of a million rows.

[↑ Contents](#elevator-simulation)

## 6. Time spent

About 9 hours of my own time over 7 to 11 December 2026 (about 2½ hours on the 7th, 3 on the 8th, 2¼ on the 9th, half an hour on the 10th and half an hour on the 11th), reading and answering the questions behind every rule, design decision, line of wording and slide. Everything the brief asks for was merged on the first day, about 3½ hours after the first commit; the rest are extras I chose, such as the animation, the sky lobby (a bonus in the brief), call history and the slides.

I built it with an AI coding assistant (Claude Code): I settled 35 of the 53 rules (the other 18 are defaults the assistant chose, open to change, or come from the brief), and the assistant wrote the code and tests under my direction, with every change reviewed before it was merged. The assistant's own work (building, testing and reviewing, between my answers) took about 2 more hours, about 2 more for the animation, and more for the work since, not measured.

[↑ Contents](#elevator-simulation)

## 7. Next steps

### 7.1 First: find out how much better it could get

Lowest Added Time's average total is about twice the best possible ([Results](#5-results)), but that best possible gives every passenger a private elevator, which no building with 3 elevators for 300 people can match. So the table does not say how much better any scheduler could do.

Where the time goes today: under Lowest Added Time, the ride itself takes only a few steps longer than in a private elevator. Almost all of the gap is waiting for an elevator to come back from somewhere else, so that is what a better scheduler has to cut.

**The perfect run.** To know how much is left to win, plan the same day knowing the future: every call of the day known before the first one is made. The brief forbids this for a real scheduler, so it is only a yardstick: the best any scheduler could reach on that day. The gap between it and Lowest Added Time is what is left to win.

Finding that perfect plan is hard. Just choosing an elevator for each of 300 passengers gives 3^300 possible plans, a number with 144 digits, so no computer can try them all. Two ways around it, used together:

1. **For a short day, the exact best.** A ready-made program called a solver is given the day's rules (each passenger rides one elevator, gets on after calling, and no elevator holds more than 10) and asked for the plan with the lowest total time. It does not try every plan: it throws out whole groups at once, for example every plan that puts Anna and Ben in the same elevator, once it can see they are all worse than a plan already found. On a short day it returns the best plan and proves that nothing beats it. Published work has solved problems like this with about 100 passengers ([2022 paper](https://arxiv.org/pdf/2208.00805v1)), so whether a full day of 300 is within reach has to be tried. Even when it is not, the solver can say "no plan can do better than 51", say, a much closer limit than the private-elevator best of 30.
2. **For a full day, a very good plan by trial and error.** Start from Lowest Added Time's own plan for the day. Take 40 passengers out of it, for example everyone who calls between steps 600 and 700, and put them back one by one, each into the elevator where they add the least time, the way Lowest Added Time places a call. If the day's average total time is now lower, keep the new plan; if not, go back. Repeat thousands of times. Putting 40 back together lets them regroup: 5 people going to floors 31 to 33, spread over three elevators, can end up in one, which then makes one stop instead of three. This does not prove the plan is the best, but on short days it can be checked against the solver's answer. The true best lies between the solver's limit and the best plan found: the closer the two, the surer the answer to how much is left to win.

The perfect run can keep the elevators' movement rules (keep going one way while there are stops ahead), which measures only how well calls are assigned to elevators; or it can let each elevator take its stops in any order, which shows how much new movement rules could add.

### 7.2 Then: the changes most likely to close the gap

Each one run on the same days as Lowest Added Time, tuned on days 1 to 10, checked on days 11 to 30 that were never used for tuning, and kept only if it beats Lowest Added Time there:

- **Keep the elevators spread out**: elevators bunch up like buses on a route, leaving long gaps with none nearby. When E2 and E3 are both near floor 30, give the next call to the one that keeps them apart.
- **A zone-based scheduler**: split the building into bands of floors, each elevator serving one band and floor 1, and compare it with Lowest Added Time in the morning rush. Each round trip is shorter, so each elevator is back at floor 1 sooner.
- **Rush mode**: when the calls show a rush has started (most from floor 1, or most to floor 1), switch to rules made for it, such as sending each elevator that empties straight back to floor 1.
- **Reassignment before pickup**: lower waits, but people walking to one door would be sent to another; worth measuring against fixed assignment.

### 7.3 Other improvements

- **A hard limit on waiting** for every scheduler: once someone has waited too long, their elevator takes no one new on board until they are on, so Round Robin cannot pass them again and again either.
- **Starting and stopping take time**: today every floor takes one time step, whether the elevator is speeding up, slowing down or passing at full speed (the brief's rule). A real elevator covers a floor faster at full speed than when it starts or stops, so a long run without stops gains the most, and that is the express elevators' run from floor 1 to floor 30. This simulation ignores it, and modelling it could change the [sky lobby result](#54-express-elevators-and-a-sky-lobby).

### 7.4 What the model leaves out

- **Movement:** every floor takes one time step, and every stop one more however many people get on. A real elevator speeds up and slows down, and boarding ten people takes longer than boarding one. *Rules [A3](docs/assumptions.md#a3 "A3: Moving one floor takes 1 time unit."), [A4](docs/assumptions.md#a4 "A4: Stopping at a floor takes 1 time unit, covering the whole sequence: doors open, people get off and on, doors close. Everyone getting off or on at that floor does so within that one unit.").*
- **People:** everyone is at the door when their elevator arrives, travels alone, and never gives up or takes the stairs. Capacity counts people, not wheelchairs, prams or trolleys, and nobody has priority. *Rule [D5](docs/assumptions.md#d5 "D5: Number of elevators, floors and capacity are command-line options with defaults of 3 elevators, 60 floors and 10 people. The scheduler is chosen with --scheduler (lowest-added-time, nearest-car, round-robin; the Python function takes the same names); an unknown name is refused with the list of known ones. The default scheduler is Lowest Added Time (lowest-added-time). The summary starts with the scheduler's name.") (capacity); nothing else in the rules models these.*
- **Building:** elevators never break down, go out of service or get held at a floor, no floor is restricted, and there is no fire or power-cut mode. *Nothing in the rules models these.*
- **Traffic and measures:** calls are spread at random over the period, not in bursts when a train arrives or a meeting ends, and only time is measured, not energy, wear or a crowded lobby. *Rules [D7](docs/assumptions.md#d7 "D7: The algorithms are compared on three generated traffic patterns plus the brief's 3-row sample: morning (about 80% of trips start at floor 1 going up), evening (most trips go down to floor 1) and lunchtime (people going out to lunch and coming back: in the first half of the period about 80% of trips go down to floor 1, in the second half about 80% start at floor 1 going up; the one going back up is not tied to anyone who went down, since the elevators see only the flow). Generation uses a fixed random seed so results can be repeated. How: call times are drawn at random across the period (at lunchtime, the lobby trips' within their half; with an odd number of steps the middle step belongs to both halves); in every pattern the other 20% of trips are random floor-to-floor, at any time; each pattern draws its own random numbers, so morning and evening are independent samples; ids are p1, p2, … in time order, zero-padded to the width of the passenger count (p001–p300 for 300); at least 1 passenger, 1 time step and 2 floors. The random 20% can also start or end at floor 1, so in a very small building the share is higher (morning, 2 floors: about 90%; 60 floors: about 80%). python -m elevator compare runs all three patterns by default with 300 passengers over 1,800 time steps and seed 1 (--pattern, --passengers, --duration, --seed to change), or the requests in a CSV file (not both), and then says how many rows were skipped. --seeds N runs N traffics (seeds --seed to --seed+N-1) and shows, for each scheduler, the brief's summary figures over the runs: the average wait, the average time in the elevator (average total minus average wait), the average total, each run's worst wait and worst total averaged over the runs, how many times the best possible average total it is (\"vs best\"), and in how many runs it had the lowest average total (ties count for each); then, on one line, each scheduler's shortest wait and shortest total in any run, and on another its median wait and the times someone was left behind, averaged over the runs; then, with 2 runs or more, one line for each other scheduler: a paired t-test of how much shorter the first scheduler's average total is, run by run on the same passengers (the average gap, its 95% confidence interval, t with runs − 1 degrees of freedom, and the two-sided p, shown as \"< 0.001\" below that; added 2026-12-13, #155); at least 1 run, and not together with a CSV file."), [D4](docs/assumptions.md#d4 "D4: The summary shows min, max and average wait and total times (required), plus median, 95th and 99th percentile, left-behind count, skipped rows, per-elevator passengers carried and idle share, the slowest passengers, and a table comparing the three algorithms on the same input (printed by python -m elevator compare, so a single run stays quick). How they are worked out: the median is the middle value (the average of the two middle values for an even count); the 95th and 99th percentiles are nearest-rank ones (the smallest value with at least 95% (99%) of passengers at or below it: the value at rank ceil(0.95 × count), worked out in whole numbers; with fewer than 100 passengers the 99th is the worst value); an elevator carried each passenger who got off it, at their destination or to change at the sky lobby or floor 1 (G4); its idle share is the share of the run's time steps it began with nobody on board or assigned, shown with one decimal so a busy elevator never shows 100%; the 5 slowest passengers by total time are listed (equal totals in order of first call); the best possible average total is each passenger's floors travelled plus 2 (one step to board, one to get off, as if their own elevator waited at their floor), and runs are also shown as a multiple of it (\"vs best\").").*

[↑ Contents](#elevator-simulation)

## 8. What the brief asked, and where it's answered

Every point of the brief, ✅ where it is delivered, ⚠️ where only partly and ❌ where it is not, with where to see it.

| | The brief asked for | Where to see it |
|---|---|---|
| ✅ | Destination dispatch: each passenger gives their origin and destination when they call, is assigned an elevator straight away, and cannot change their destination | [How it works](#2-how-it-works) |
| ✅ | Time in steps: one time step per floor travelled, and the simulation moves one time step at a time even when the requests skip ahead | [How it works](#2-how-it-works); `output/positions.csv` has a row for every time step |
| ⚠️ | Every passenger is served eventually: everyone arrives in every run; with Lowest Added Time and 2 or more elevators, a call never goes to an elevator where it would leave behind someone assigned to it earlier, unless every elevator would, so in the cases tested their wait stops growing; under Round Robin or Nearest Car, or with a single elevator, a passenger further along can still be passed again and again while new callers keep coming | [How the results are checked](#3-how-the-results-are-checked); the example in [How Lowest Added Time meets the brief](#23-how-lowest-added-time-meets-the-brief) |
| ✅ | Total time per passenger (wait plus travel) kept low | [Results](#5-results): Lowest Added Time has the lowest average total time in all 30 runs |
| ✅ | Each elevator's capacity and direction respected | [How it works](#2-how-it-works) and [How the results are checked](#3-how-the-results-are-checked) |
| ✅ | The number of elevators, the number of floors and the capacity can be set | [How to run it](#4-how-to-run-it): `--elevators`, `--floors`, `--capacity`; `Config` [from Python](#45-from-python) |
| ✅ | A scheduler of my choice that meets these goals | [How it works](#2-how-it-works): Lowest Added Time |
| ✅ | A function that takes a list of requests (`time,id,source,dest`) | [From Python](#45-from-python): `simulate(rows)`; or a CSV file with `python3 -m elevator run` |
| ✅ | No looking ahead in the requests beyond the current time step | [How it works](#2-how-it-works); checked in every random run ([How the results are checked](#3-how-the-results-are-checked)) |
| ✅ | A log file of every elevator's position, one row per time step from 0 | `output/positions.csv` ([How to run it](#4-how-to-run-it)) |
| ✅ | Summary statistics: min, max and average wait and total times, plus anything else notable | The summary `run` prints ([How to run it](#4-how-to-run-it)): also the median, 95th and 99th percentiles, left-behind count, best possible average, each elevator's use and the slowest passengers; for the three schedulers over 10 runs, in [5.1](#51-the-three-schedulers-compared) |
| ✅ | Bonus: a Round Robin scheduler | [Other schedulers](#22-the-other-two-schedulers), compared in [Results](#5-results) |
| ✅ | Bonus: a Nearest Car scheduler | [Other schedulers](#22-the-other-two-schedulers), compared in [Results](#5-results) |
| ❌ | Bonus: a zone-based scheduler | Not built; in [Next steps](#7-next-steps) |
| ✅ | Bonus: express elevators that skip floors | [Express elevators and a sky lobby](#54-express-elevators-and-a-sky-lobby): with the same number of elevators, slower in every traffic pattern |
| ✅ | Bonus: fairness versus efficiency | [Fairness vs efficiency: the fairness weight](#53-fairness-vs-efficiency-the-fairness-weight) |
| ✅ | A public GitHub repository with the Python code | This repository |
| ✅ | A README with how to run it, the time spent, the assumptions and trade-offs, and what I'd improve | [How to run it](#4-how-to-run-it), [Time spent](#6-time-spent), [Assumptions](#1-assumptions-simplifications-and-trade-offs), [Next steps](#7-next-steps) |
| ✅ | Optional: visualizations or statistics for the presentation | The animation pages written by [`run`](#41-run-one-simulation-run) and [`compare`](#42-compare-the-schedulers-compare) (live link at the top) and the charts in [Results](#5-results) |
