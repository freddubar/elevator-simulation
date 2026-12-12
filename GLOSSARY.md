# Elevator Simulation

A discrete-time model of a destination-dispatch elevator system: passengers state their origin and destination up front, and a scheduler assigns each one to an elevator. The rules behind these terms are listed in [docs/assumptions.md](docs/assumptions.md).

## Building and time

**Floor**:
A level of the building, numbered 1 to n; floor 1 is the ground floor.
_Avoid_: level, storey

**Elevator**:
One car that carries passengers between floors, identified as E1, E2, …
_Avoid_: car, lift, cab

**Capacity**:
The most passengers an elevator can carry at once.
_Avoid_: max load, size

**Time step**:
One unit of simulated time; an elevator either moves one floor or makes one stop in it.
_Avoid_: tick, second, turn

## Passengers

**Passenger**:
One person, identified by the id on their request, from their first call until they arrive.
_Avoid_: rider, user, customer

**Request**:
One row of the input: when a passenger first asks, their id, their origin floor and their destination floor.
_Avoid_: call (a request makes the first call, but a passenger can make more)

**Call**:
A passenger asking for an elevator at a given time step; the first call comes from their request, and each time they are left behind they make another.
_Avoid_: hall call, request (see above)

**Assignment**:
The elevator a call is given to; it never changes while the passenger waits for it.
_Avoid_: allocation, dispatch

**Origin** / **Destination**:
The floor a passenger starts on and the floor they want to reach.
_Avoid_: source / dest (the input's column names only), pickup / dropoff floor

## Sky lobby

**Sky lobby**:
The floor where express and high elevators both stop, and where passengers going above it from lower floors, or below it from higher ones, change elevators.
_Avoid_: transfer floor

**Express elevator**:
In a building with a sky lobby, an elevator that stops only at floor 1 and the sky lobby.
_Avoid_: shuttle

**Low elevator**:
In a building with a sky lobby, an elevator that stops at every floor from floor 1 up to the floor below the sky lobby.
_Avoid_: low-rise, local

**High elevator**:
In a building with a sky lobby, an elevator that stops at every floor from the sky lobby up to the top floor.
_Avoid_: high-rise, local

**Change**:
A passenger getting off at the sky lobby or at floor 1 and calling for the next elevator toward their destination.
_Avoid_: transfer, connection

## Elevator movement

**Move**:
An elevator going one floor up or down in one time step.
_Avoid_: travel (reserved for passengers' travel time)

**Stop**:
One time step an elevator spends at a floor: doors open, passengers get off, passengers get on, doors close.
_Avoid_: dwell, door cycle

**Direction**:
Which way an elevator is heading (up or down); an idle elevator has none.
_Avoid_: heading, state

**Sweep**:
An elevator's way of serving stops: it keeps its direction while it has stops ahead, then turns around.
_Avoid_: SCAN, LOOK, elevator algorithm (that name is reserved for the scheduler)

**Idle**:
An elevator with no passengers on board and none assigned to it; it stays where it is, unless call history is on: then it moves toward the floors people called from recently.
_Avoid_: parked, free, empty (an empty elevator can still have assigned passengers to collect)

## Outcomes for a passenger

**Board**:
A passenger getting on their assigned elevator during a stop on their origin floor, with the elevator heading their way or idle.
_Avoid_: pick up, enter

**Arrive**:
A passenger getting off at their destination during a stop there.
_Avoid_: drop off, alight, exit

**Left behind**:
What happens to a passenger whose assigned elevator reaches their floor heading their way with no room for them, whether it stops or passes by; they then make another call.
_Avoid_: skipped, missed, rejected

**Wait time**:
From a passenger's first call until the end of the stop where they board; it includes every left-behind episode. For a passenger who changes, each time they change, the time from getting off until the end of the stop where they board again is added.
_Avoid_: queue time, response time

**Travel time**:
From the end of the boarding stop until the end of the stop where the passenger arrives; for a passenger who changes, the time inside every elevator they ride.
_Avoid_: ride time, trip time

**Total time**:
Wait time plus travel time.
_Avoid_: journey time, end-to-end time

## Scheduling

**Scheduler**:
The rule that chooses which elevator a call is assigned to.
_Avoid_: dispatcher, controller, strategy

**Added time**:
For one elevator, the new passenger's estimated total time, plus the delay that serving them would add for everyone already assigned to that elevator times the fairness weight; with call history on, plus a tenth of the next callers' delay.
_Avoid_: cost, penalty, score

**Overbooking**:
Assigning a call to an elevator where the new passenger would take the seat of someone assigned to it earlier, so that person is left behind.
_Avoid_: keeping a seat, holding a seat

**Call history**:
Where people called from in the last 300 time steps. A scheduler switched to use it also counts the next callers' delay, and its idle elevators move toward the floors people called from; without it, each call goes to the elevator best for it as if nobody else will call, and idle elevators stay where they are.
_Avoid_: travel history, look-ahead, prediction

**Next callers' delay**:
For one elevator, the extra waiting that taking a call is expected to cause people who will call while it is busy with it, estimated from where people called in the last 300 time steps.
_Avoid_: future cost, look-ahead penalty

**Fairness weight**:
How much the delay to people already assigned counts in the added time: 1 (the default) counts it as much as the new passenger's own time, 0 not at all, 2 twice as much.
_Avoid_: alpha, penalty factor, lever (fine in speech, not as the setting's name)

**Lowest added time**:
The main scheduler: it assigns each call to the elevator with the smallest added time.
_Avoid_: smart dispatch, optimal

**Nearest car**:
A comparison scheduler: it assigns each call to the closest elevator that is idle or heading toward the passenger's origin in their direction; with call history on, it adds a tenth of each one's next callers' delay to its distance.
_Avoid_: closest elevator

**Round robin**:
A comparison scheduler: it assigns calls to elevators in turn, E1, E2, …, then back to E1.
_Avoid_: rotation

## Runs and results

**Traffic pattern**:
A generated set of requests with a typical shape: morning (mostly from floor 1 going up), evening (mostly down to floor 1) or lunchtime (mostly down to floor 1 in the first half, out to lunch, and mostly up from floor 1 in the second half, back).
_Avoid_: scenario, workload, load profile

**Positions log**:
The file with one row per time step giving the floor of every elevator.
_Avoid_: trace, elevator log

**Events log**:
The file with one row per thing that happened to a passenger: assigned, boarded, left behind, changed, arrived.
_Avoid_: passenger log, audit log

**Best possible total**:
A passenger's total time if their own elevator were waiting at their floor: the floors travelled plus 2 (one step to board, one to get off). Its average over all passengers is the yardstick for a run.
_Avoid_: ideal time, optimum

**Vs best**:
A run's average total time divided by the best possible average total (2.0x: trips took twice as long as with private elevators).
_Avoid_: efficiency, score

**Experiment**:
Running one setting (such as the fairness weight) at several values on the same generated traffics and averaging each value's figures over the runs; printed as a table.
_Avoid_: benchmark, sweep (reserved for how an elevator serves its stops), study

**Breaking point**:
For one scheduler in a building, the first number of passengers (over the same period) at which the 95th percentile wait is more than twice its value at the lightest load tried.
_Avoid_: saturation, capacity (reserved for an elevator's most passengers)

**Summary**:
The statistics printed at the end of a run: wait and total times, left-behind count, skipped rows, per-elevator figures, and the comparison of schedulers.
_Avoid_: report, results
