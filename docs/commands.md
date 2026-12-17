# The commands in full

Every option of `compare`, and the two other commands, `experiment` and `charts`; [How to run it](../README.md#3-how-to-run-it) in the README has `run`, `compare` and the Python function.

## Compare the schedulers: every option

| Add | What changes |
|---|---|
| `--pattern morning --passengers 500 --seed 2` | one pattern only, 500 people, another random run (the same seed always gives the same people) |
| `examples/brief_sample.csv`, or any CSV file | the requests in that file instead of generated people |
| `--seeds 10` | 10 random runs per pattern, summarised in one row per scheduler: its average wait, time in the elevator and total, its worst wait and total, and how often it was best; no page |
| `--weight 0` | Lowest Added Time ignores the delay to people already assigned ([4.3](../README.md#43-fairness-vs-efficiency-the-fairness-weight)) |
| `--elevators 4 --floors 20 --capacity 8` | another building (by default 3 elevators, 60 floors, capacity 10) |
| `--duration 900` | the people call over 900 time steps instead of 1,800 |
| `--schedulers round-robin,lowest-added-time` | only these schedulers, two or three, side by side in this order; `lowest-added-time-overbooking` is Lowest Added Time with no overbooking switched off |
| `--out-dir DIR` | where the page goes (by default `output`; no page with `--seeds`) |
| `--sky-lobby 30 --elevators 6` | Lowest Added Time only, without and with a sky lobby at floor 30; writes `output/sky-lobby.html` instead ([4.4](../README.md#44-express-elevators-and-a-sky-lobby)) |


## Try one setting at several values: `experiment`

```sh
python3 -m elevator experiment weights
```

Runs one setting at several values, each value on the same 10 random runs per pattern, and prints a table per pattern with each figure averaged over the 10 runs. The morning table of `weights`:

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
| `weights` | Lowest Added Time's fairness weight, from 0 to 8 | [4.3](../README.md#43-fairness-vs-efficiency-the-fairness-weight) |
| `elevators` | 1 to 6 elevators, every scheduler | [4.5](../README.md#45-elevators-needed-and-the-breaking-point) |
| `load` | 100 to 600 people, every scheduler | [4.5](../README.md#45-elevators-needed-and-the-breaking-point) |
| `sky-lobby` | 3 and 6 elevators, without and with a sky lobby at floor 30, Lowest Added Time | [4.4](../README.md#44-express-elevators-and-a-sky-lobby) |

`--pattern`, `--seeds` and `--duration` change the runs, and `--passengers` too, except in `load`, which tries its own (`--loads 50,100,150`). `--floors` and `--capacity` change the building, and `--elevators` too, except in `elevators` and `sky-lobby`, which try their own. `--sky-lobby 20` puts the sky lobby at floor 20 in `sky-lobby`. The runs are shared out over the computer's cores.

## Redraw the README's charts: `charts`

```sh
python3 -m elevator charts
```

Runs the experiments behind the README's seven charts again and redraws them in `docs/figures/`, replacing the ones there: the main result at the top of [Results](../README.md#4-results), the fairness weight chart in [4.3](../README.md#43-fairness-vs-efficiency-the-fairness-weight), and in [4.5](../README.md#45-elevators-needed-and-the-breaking-point) the breaking point and elevators graphs and the morning, evening and lunchtime wait charts it links. `--seeds 20` averages over 20 runs instead of 10, and `--out-dir DIR` writes them elsewhere. Each point of a wait chart is the average of the runs' percentiles, not a percentile of every passenger pooled. The code that draws them uses only the standard library.
