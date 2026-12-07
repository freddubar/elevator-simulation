# Assumptions and decisions

Every rule the brief leaves open is recorded here, with who settled it and why.
"Fred" = decided by the project owner. "Default" = chosen during design, open to change.
Later these feed the README's "Assumptions, simplifications and trade-offs" section.
Terms are defined in [GLOSSARY.md](../GLOSSARY.md); the three decisions that took real thought are explained at length in [docs/decisions/](decisions/) (0001 and 0002 are rules of the simulated building; 0003 is the one architecture decision).

## Building and time

| # | Assumption | Settled by | Why |
|---|---|---|---|
| A1 | Floors are numbered 1 to n; floor 1 is the ground floor. | Fred | Matches the brief's sample rows (floors 1, 20, 37, 51). |
| A2 | At time 0 every elevator is at floor 1. | Fred | A building at the start of the day; easy to check by hand. |
| A3 | Moving one floor takes 1 time unit. | Brief | Stated in the brief. |
| A4 | Stopping at a floor takes 1 time unit, covering the whole sequence: doors open, people get off and on, doors close. Everyone getting off or on at that floor does so within that one unit. | Fred | Extra stops slow everyone down, which gives the scheduler a real trade-off. |
| A5 | The simulation ticks one time unit at a time from time 0 and ends once every passenger has arrived and no requests remain. | Default | The brief requires unit ticks; ending when the work is done is the natural stop. |
| A6 | Within a time step, requests made at time t are seen and assigned at t, before any elevator moves during t→t+1. The simulation never reads requests with a time later than the current step. | Default | The brief forbids peeking ahead. |
| A7 | If a request at time t comes from the floor where its assigned elevator already is, and the elevator is idle or heading the passenger's way, the elevator stops during t→t+1 to board them. If several passengers are assigned to an idle elevator, C6 decides whom it serves first. | Default | Follows from A4 and A6; e.g. Anna asking at floor 1 at time 0 boards at time 1. |

## Passengers and assignment

| # | Assumption | Settled by | Why |
|---|---|---|---|
| B1 | A passenger is assigned to one elevator the moment they make a request, and the system never moves them to another elevator while they wait. | Fred | Closest to real destination dispatch ("take elevator C" on the screen). |
| B2 | A passenger boards only an elevator that is heading their way (or idle). If their elevator stops on their floor going the other way, they stay and wait for it to come back. | Fred | How real elevators behave. |
| B3 | If a passenger's elevator arrives full, they are left behind and must call again; the new call is assigned like any new request. | Fred | Real behaviour; keeps capacity a hard limit. Details of the new call: B7, B8. |
| B4 | Passengers can't change their destination. | Brief | Stated in the brief. |
| B5 | Wait time = from the passenger's request until the end of the stop where they board. Travel time = from then until the end of the stop at their destination. Total = wait + travel (the brief's `total_time = wait_time + travel_time`). The boarding stop counts as waiting. | Fred | Until the doors close with them inside, boarding isn't certain: a full car can leave them behind (B3). |
| B6 | At a stop, people get off first, then people get on, all within the one stop unit (A4). | Fred | "Doors open, people leave and enter, doors close." Getting off first frees room. |
| B7 | A passenger left behind calls again in the same time step, and the new call is assigned like any new request (it may go to the same elevator or another one). | Fred | They notice at once that they didn't get on. |
| B8 | For a left-behind passenger, wait and total time are counted from their first call. The summary also reports how many times people were left behind. | Fred | The honest figure; counting from the last call would make the system look better than it was. |
| B9 | When not everyone waiting fits, the people who have waited longest (earliest first call) board first; the rest are left behind (B3). This order applies among the people at the floor where the elevator stops; see the known limit below. | Fred | With B8, a left-behind passenger moves up the queue each time, so nobody is skipped forever (brief objective 1). |
| B10 | A full elevator with nobody getting off at a floor passes that floor without stopping; passengers waiting for it there heading its way are left behind at that moment and call again (B7). | Fred | A stop that lets nobody on or off would cost everyone inside 1 unit for nothing. |
| B11 | Being left behind and calling again both happen at the end of the time step, whether the elevator stopped or passed the floor: the events log shows `left_behind` and the new `assigned` at the same time. Calls made again are assigned before first calls made in that step, longest-waiting (earliest first call) first. | Default | They have waited longer, and one moment for both keeps the log easy to follow. |
| B12 | People an elevator has just left behind at its stop are not left behind a second time by the same elevator as it pulls away full from that floor; if they called again and got the same elevator, they wait for it to come back. Anyone else waiting for it there when it pulls away full is left behind (B10) and calls again. | Default; narrowed by Fred after review of #4 | One left-behind event per time the doors close on someone. Fred: someone given a full elevator as it leaves is left behind and calls again, rather than waiting for its round trip (in the review's example, 4 time steps instead of 40). |

## Scheduling

| # | Assumption | Settled by | Why |
|---|---|---|---|
| C1 | Main algorithm: "lowest added time". For each elevator, estimate the new passenger's total time plus the extra delay their stop causes to people already assigned to that elevator, and pick the smallest. | Fred | Beats "nearest car" when the nearest car is heading away. |
| C2 | For comparison, also build "nearest car" and "round robin" and run all three on the same input. | Fred | The brief's bonus; gives numbers for the presentation. |
| C3 | Elevators sweep: an elevator keeps going in its direction while it has stops ahead, then turns around. | Default | Standard elevator logic; with B1 and B2 it guarantees every passenger is eventually served. |
| C4 | An elevator with nobody inside and nobody assigned stays where it is. | Fred | Simplest; no guessing where the next call comes from. |
| C5 | "Lowest added time" weighs the new passenger's time and the delay to others equally (1:1). | Default | Neutral starting point; the weight is a lever for the fairness vs efficiency bonus. |
| C6 | When an idle elevator must choose a direction, it heads toward the passenger assigned to it who has waited longest (earliest first call). Among passengers who first called in the same time step, it heads to the nearest first (so someone at its floor boards at once, see A7); at equal distance, file order. | Fred | Same rule as boarding (B9); keeps the guarantee that nobody waits forever. Same-step tie (Fred, after review of #2): nobody has waited longer, so serving the nearest first lowers the average total time, like a real elevator opening for the person at its door; the price is a longer wait for the other caller. |
| C7 | A scheduler may assign a call to an elevator that is full right now, since people may get off before it reaches the passenger. | Default | Ruling full elevators out would make the scheduler worse in busy periods; the left-behind rule (B3) covers the case where it is still full. |
| C8 | Nearest car counts an elevator as suitable when it is idle (nobody on board or assigned) or heading the passenger's way with their origin ahead of it or at its floor. It picks the closest suitable elevator, or the closest elevator of all when none is suitable; ties go to the lower number (E1 before E2). An elevator's heading is the way it will go in the coming step, so an idle elevator just given a call counts as heading toward that call. | Default | Follows the glossary's definition; the fallback means every call is assigned. |
| C9 | Lowest added time estimates by replaying each elevator's route with the same movement rules as the simulation (`sweep.py`), from the direction it is really heading, once with the new call and once without, and comparing the sum of everyone's arrival times (the new passenger's own time and everyone else's delay, 1:1). The replay counts capacity; someone it would leave behind is assumed to wait for the same elevator's next visit, since the replay can't know which elevator their call made again would get. A call made again is replayed with the time of that call. Ties go to the lower number (E1 first). | Default | One sum gives both parts of C1; reusing the simulation's rules keeps the estimate close to what really happens. |

## Input and output

| # | Assumption | Settled by | Why |
|---|---|---|---|
| D1 | Input is a CSV file in the brief's format (`time,id,source,dest`), run from the command line; the same logic is callable as a Python function taking a list of requests. | Default | The brief asks for a function; a CLI makes it easy to run. |
| D2 | A bad row (floor outside 1..n, same source and destination, duplicate id, non-integer field) is skipped; the run continues and the summary lists each skipped row with its reason. Also skipped: a missing value or empty id, a row without exactly 4 values, a value that isn't a row at all (from Python), and a time before 0. Whole numbers are written with the digits 0-9 only. Spaces around a value are ignored, so ` anna ` is the id `anna`. For a duplicate id the first valid row is kept and later ones are skipped. Rows are numbered in input order, header not counted; a blank line (or a line of only spaces) is ignored but still counted, so numbers match the file. A number too long for Python to read (over 4,300 digits) is skipped as too large. | Fred (the extra kinds and details: Default) | One bad row shouldn't block the whole simulation. A time before 0 can never be reached by a run that starts at 0. |
| D3 | Two log files: a positions log (`time,E1,E2,...`, one row per time step from 0, the floor of each elevator) as the brief asks, and an events log (`time,passenger,event,elevator,floor` for assigned / boarded / left_behind / arrived). They are written to `output/positions.csv` and `output/events.csv` (folder set with `--out-dir`); `output/` is not committed. | Fred (file location: Default) | The events log makes the run checkable and gives material for the presentation. |
| D4 | The summary shows min, max and average wait and total times (required), plus median and 95th percentile, left-behind count, skipped rows, per-elevator passengers carried and idle share, the slowest passengers, and a table comparing the three algorithms on the same input. | Fred | Averages hide the worst cases; the comparison table answers "why this algorithm?". |
| D5 | Number of elevators, floors and capacity are command-line options with defaults of 3 elevators, 60 floors and 10 people. The scheduler is chosen with `--scheduler` (`lowest-added-time`, `nearest-car`, `round-robin`; the Python function takes the same names); an unknown name is refused with the list of known ones. The default scheduler is lowest added time (`lowest-added-time`). The summary starts with the scheduler's name. | Default | The brief asks for them to be configurable; defaults cover its sample (floor 51). |
| D6 | Python 3.11+, standard library only for the simulation; pytest for tests; matplotlib only for optional charts. | Default | Easy for a reviewer to run. |
| D7 | The algorithms are compared on three generated traffic patterns plus the brief's 3-row sample: morning (about 80% of trips start at floor 1 going up), evening (most trips go down to floor 1) and lunchtime (random floor-to-floor trips). Generation uses a fixed random seed so results can be repeated. | Fred | Shows where "lowest added time" helps most, which is a finding for the presentation. |
| D8 | Input rows are put in time order before the run; rows with the same time keep their order in the file. The simulation still only sees a request once its time is reached (A6). | Default | The brief doesn't promise the file is sorted. |
| D9 | A CSV file's first line must be the header `time,id,source,dest` (spaces around the names and a spreadsheet's byte-order mark are allowed); otherwise the run stops with a message, since every row would be misread. A file that is missing or can't be read also stops the run with a message. | Default | A broken header is not a bad row: skipping every row with a false reason would mislead. |
| D10 | There is no upper limit on a request's time. A request at time 1,000,000 is valid, and the run ticks every step up to it, so the positions log has a million rows. | Default | The brief requires one row per time step; a cap would be an arbitrary rule. Noted as a limitation. |

## Improvements for later (README "with more time")

- Idle positioning: learn from past calls where people most often call from, and park idle elevators there to cut waiting further (Fred, on C4).
- **Known limit (Fred, 2026-12-07: left as is):** B9's "longest-waiting boards first" compares only the people at the floor where the elevator stops. A passenger further along can be passed by a full elevator several times while newcomers on floors it reaches first take the last seat. Example from the review of #4 (one elevator, capacity 1): Pia waits at floor 5 from time 0 while newcomers call from floor 3 at times 12, 30, 48 and 66; she is left behind 4 times and boards at 65. Everyone is still served once new callers stop. A possible improvement: newcomers don't take a seat that someone further along the same way, who called earlier, needs (Pia would board at 5, the newcomers would wait 11–17 instead of 1–7).
- **Known limit (speed):** lowest added time replays each elevator's whole remaining route for every call, so it slows down sharply when far more people call than the elevators can carry and queues grow long. On the owner's Mac, 1,000 people over 3,000 time steps take under 1 s, but 600 people over 600 steps of morning rush take about 30 s (round robin: 0.6 s). Limiting how far ahead the replay looks was tried: it made such runs only 2–3 times faster and the results worse, so it was left out. A faster replay (jumping between stops with a cheaper estimate of queues) is the next step.
- Express elevators that skip floors, and zone-based scheduling (brief bonus; outside the 4–6 hour budget unless time remains).

## Open questions

None. Grilling finished 2026-12-07; new decisions are added to the tables above as they are made.
