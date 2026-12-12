"""SVG charts of the experiments for the README (display rule F9, docs/display-rules.md): the fairness weight, and waits as load grows."""

import math
from dataclasses import replace
from html import escape
from pathlib import Path

from elevator.simulation import Config, simulate
from elevator_display import experiments
from elevator_display.animation import run_data
from elevator_display.experiments import Line, Traffic

# The animation page's colours and font (elevator_display/animation_page.html): every chart and drawing looks like the page
# (#120, #122: "there has to be only one way to render it")
BACKGROUND, CARD, TEXT, MUTED, FLOOR_NUMBER = "#10141c", "#171d29", "#dde3ee", "#9aa6b8", "#5b6577"
ROOM, GOLD, FULL, LEFT_BEHIND = "#4fd1c5", "#f6c35b", "#ff5c5c", "#ff5c5c"
FONT = '-apple-system, "Segoe UI", Helvetica, Arial, sans-serif'
PALETTE = (ROOM, GOLD, MUTED)  # the first, second and third line of every chart; the page's red means full, so no line has it
MORE_ELEVATORS = 2  # the load charts' right-hand column: the same schedulers with this many more elevators
SCHEDULER_NAMES = {"lowest-added-time": "Lowest added time", "nearest-car": "Nearest car", "round-robin": "Round robin"}
WEIGHT_PANELS = (("Average total time", "average total", "average_total", ".2f"),
                 ("95th percentile wait", "mean per-run P95 wait", "wait_p95", ".1f"))
PERCENTILES = (("P50", "wait_median"), ("P95", "wait_p95"), ("P99", "wait_p99"))
WIDTH, LEFT, PLOT_WIDTH = 960, 104, 790
HALF_WIDTH, COLUMN_GAP = 370, 70  # the load charts' two columns of panels

# A series is one line on a chart: {name: [(x value, y value, hover label)]}
Series = dict[str, list[tuple[float, float, str]]]


def write_charts(out_dir: Path, traffics: list[Traffic], config: Config) -> list[Path]:
    """Run the weight and load experiments on the traffics (one per pattern) and write their charts, and the drawing."""
    charts = {"weight-tradeoff.svg": _weight_chart(experiments.weights(traffics, config), traffics, config),
              "passed-over.svg": passed_over_drawing()}
    more = replace(config, elevators=config.elevators + MORE_ELEVATORS)
    for traffic, lines, more_lines in zip(traffics, experiments.load(traffics, experiments.LOADS, config),
                                          experiments.load(traffics, experiments.LOADS, more)):
        charts[f"wait-by-load-{traffic.pattern}.svg"] = _load_chart(traffic, {config.elevators: lines, more.elevators: more_lines},
                                                                    config)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, svg in charts.items():
        (out_dir / name).write_text(svg, encoding="utf-8")
    return [out_dir / name for name in charts]


def _weight_chart(lines: list[Line], traffics: list[Traffic], config: Config) -> str:
    t = traffics[0]
    parts = _start(670, "Average total time and 95th percentile wait by fairness weight",
                   f"Three traffic patterns, {t.passengers} passengers, {config.elevators} elevators; "
                   f"each point averages {t.seeds} seeded runs.",
                   "Average total time and 95th percentile wait by fairness weight",
                   f"{t.passengers} passengers · {config.elevators} elevators · {config.floors} floors · "
                   f"capacity {config.capacity} · mean figures across {t.seeds} seeded runs")
    weights = [weight for weight, _ in lines[0]]
    names = [traffic.pattern.capitalize() for traffic in traffics]
    for i, (heading, figure, attribute, number) in enumerate(WEIGHT_PANELS):
        series: Series = {
            name: [(index, getattr(f, attribute), f"{name}, weight {weight:g}: {figure} {getattr(f, attribute):{number}}")
                   for index, (weight, f) in enumerate(line)]
            for name, line in zip(names, lines)
        }
        values = [y for points in series.values() for _, y, *_ in points]
        parts += _panel(100 + i * 255, 190, series, (0, len(weights) - 1), _domain(values), len(weights) - 1, 4,
                        "Fairness weight", heading, ["1 (default)" if weight == 1 else f"{weight:g}" for weight in weights])
    parts.append(_text(25, 100 + 255 + 95, "Time steps (lower is better)", 13, anchor="middle", rotate=-90))
    parts += _legend(names, 620, 225)
    parts.append(_text(WIDTH / 2, 655, "Weights are evenly spaced, not to scale.", 11, anchor="middle", color=MUTED))
    return "\n".join([*parts, "</g>", "</svg>"])


def _load_chart(traffic: Traffic, lines_by_elevators: dict[int, dict[str, Line]], config: Config) -> str:
    """A row of panels per percentile, a column per number of elevators; each row's two panels share one scale."""
    pattern, seeds = traffic.pattern, traffic.seeds
    fewer, more = lines_by_elevators  # 3 elevators on the left, 5 on the right
    parts = _start(885, f"Wait percentiles as traffic load grows — {pattern} traffic",
                   f"Three schedulers with {fewer} elevators (left) and {more} elevators (right), {seeds} seeds per load; "
                   "lines show the mean of each run's percentile.",
                   f"Wait percentiles as traffic load grows — {pattern.capitalize()} traffic",
                   f"{fewer} and {more} elevators · {config.floors} floors · capacity {config.capacity} · "
                   f"mean per-run percentiles across {seeds} seeded runs")
    loads = [load for load, _ in next(iter(lines_by_elevators[fewer].values()))]
    for i, (percentile, attribute) in enumerate(PERCENTILES):
        row = {
            elevators: {
                SCHEDULER_NAMES[scheduler]: [
                    (load, getattr(f, attribute),
                     f"{SCHEDULER_NAMES[scheduler]}, {elevators} elevators, {load:g} passengers: "
                     f"mean per-run {percentile} wait {getattr(f, attribute):.1f}")
                    for load, f in line
                ]
                for scheduler, line in lines.items()
            }
            for elevators, lines in lines_by_elevators.items()
        }
        waits = [y for series in row.values() for points in series.values() for _, y, _ in points]
        for j, (elevators, series) in enumerate(row.items()):
            parts += _panel(100 + i * 255, 190, series, (min(loads), max(loads)), _domain(waits, from_zero=True),
                            len(loads) - 1, 4, "Passenger count", f"{percentile} wait, {elevators} elevators",
                            left=LEFT + j * (HALF_WIDTH + COLUMN_GAP), width=HALF_WIDTH)
    parts.append(_text(25, 100 + 255 + 95, "Mean per-run percentile wait (time steps)", 13, anchor="middle", rotate=-90))
    parts += _legend(list(SCHEDULER_NAMES.values()), 865, 235)
    return "\n".join([*parts, "</g>", "</svg>"])


def _start(height: int, title: str, description: str, heading: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" '
        'role="img" aria-labelledby="title description">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="description">{escape(description)}</desc>',
        f'<rect width="100%" height="100%" fill="{BACKGROUND}"/>',
        f'<g font-family="{escape(FONT)}" fill="{TEXT}">',
        _text(WIDTH / 2, 35, heading, 21, "bold", "middle"),
        _text(WIDTH / 2, 61, subtitle, 13, anchor="middle", color=MUTED),
    ]


def _panel(top: float, height: float, series: Series, x_domain: tuple[float, float], y_domain: tuple[float, float],
           x_ticks: int, y_ticks: int, x_label: str, heading: str = "", x_names: list[str] | None = None,
           left: float = LEFT, width: float = PLOT_WIDTH) -> list[str]:
    """One plot: grid, axes, a line per series in its colour, with a dot per point and its hover label; x_names replace
    the x tick values."""
    (x0, x1), (y0, y1), bottom = x_domain, y_domain, top + height
    x = lambda value: left + (value - x0) / (x1 - x0) * width
    y = lambda value: bottom - (value - y0) / (y1 - y0) * height
    parts = ['<g class="panel">', _text(left, top - 12, heading, 14, "bold")] if heading else ['<g class="panel">']
    for i in range(y_ticks + 1):
        value = y0 + (y1 - y0) * i / y_ticks
        parts += [_line(left, y(value), left + width, y(value), "#ffffff14", 1),
                  _text(left - 10, y(value) + 4, f"{value:.0f}", 10, anchor="end", color=MUTED)]
    for i in range(x_ticks + 1):
        value = x0 + (x1 - x0) * i / x_ticks
        parts += [_line(x(value), top, x(value), bottom, "#ffffff0c", 1),
                  _text(x(value), bottom + 18, x_names[i] if x_names else f"{value:.0f}", 11, anchor="middle", color=MUTED)]
    parts += [_line(left, bottom, left + width, bottom, FLOOR_NUMBER, 1.2, "axis"),
              _line(left, top, left, bottom, FLOOR_NUMBER, 1.2, "axis"),
              _text(left + width / 2, bottom + 36, x_label, 12, anchor="middle")]
    for colour, points in zip(PALETTE, series.values()):
        coords = " ".join(f"{x(px):.2f},{y(py):.2f}" for px, py, *_ in points)
        parts.append(f'<polyline points="{coords}" fill="none" stroke="{colour}" stroke-width="2.5" stroke-linejoin="round"/>')
        for px, py, label in points:
            parts.append(f'<circle cx="{x(px):.2f}" cy="{y(py):.2f}" r="5" fill="{colour}" stroke="{BACKGROUND}" stroke-width="1.5" '
                         f'aria-label="{escape(label)}"><title>{escape(label)}</title></circle>')
    return parts + ["</g>"]


def _legend(names: list[str], y: float, spacing: float) -> list[str]:
    parts = ['<g class="legend">']
    for i, (name, colour) in enumerate(zip(names, PALETTE)):
        parts += [_line(LEFT + i * spacing, y, LEFT + i * spacing + 28, y, colour, 3),
                  _text(LEFT + i * spacing + 37, y + 5, name, 13)]
    return parts + ["</g>"]


def _domain(values: list[float], from_zero: bool = False) -> tuple[float, float]:
    """The axis range: the values with 6% room either side, or from 0 with room above."""
    low, high = (0 if from_zero else min(values)), max(values)
    room = (high - low) * 0.06 or 1
    return (low if from_zero else low - room), high + room


def _text(x: float, y: float, text: str, size: int = 12, weight: str = "normal", anchor: str = "start",
          color: str = TEXT, rotate: int | None = None) -> str:
    turn = f' transform="rotate({rotate} {x:.2f} {y:.2f})"' if rotate is not None else ""
    return (f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" '
            f'fill="{color}"{turn}>{escape(text)}</text>')


def _line(x1: float, y1: float, x2: float, y2: float, color: str, width: float, role: str = "") -> str:
    marked = f' class="{role}"' if role else ""
    return f'<line{marked} x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{color}" stroke-width="{width}"/>'


# The README's passed-over example (#117): Pia, floor 3 to 10, behind groups of 8 calling from floor 2 every 18 steps.
PASSED_OVER = Config(elevators=2, floors=10, capacity=4)
PASSED_OVER_CAPTIONS = (  # the owner's approved words, one per frame
    ("8 people call from floor 2, Pia from", "floor 3 a step later, all to floor 10"),
    ("both elevators fill up at floor 2", "and pass Pia full"),
    ("a new group fills them again:", "Pia waits as long as groups come"),
    ("Pia has waited long: one newcomer", "fewer for her elevator, a seat for her"),
)
FRAME_WIDTH, FRAME_HEIGHT, BUILDING_TOP, BUILDING_HEIGHT = 450, 470, 64, 300  # two frames a row, like the page's cards
DOT_UNIT = 0.36  # of a floor's height: smaller than the page's 0.55, so dots on neighbouring floors stay apart


def passed_over_requests(until: int = 1000) -> list[tuple[int, str, int, int]]:
    """examples/pia-passed-over.csv: 8 people from floor 2 at 0 and every 18 steps before `until`, Pia at 1, all to 10."""
    groups = [(t, f"g{k}-{i}", 2, 10) for k, t in enumerate(range(0, until, 18), start=1) for i in range(1, 9)]
    return sorted(groups + [(1, "Pia", 3, 10)], key=lambda row: row[0])


def passed_over_drawing() -> str:
    """Four frames of the example (display rule F13): under round robin when Pia has called and at her first two
    left-behinds, and under lowest added time the step before she boards. Each is the animation page's picture of
    that step, drawn from the same step data."""
    runs = {name: simulate(passed_over_requests(), PASSED_OVER, name) for name in ("round-robin", "lowest-added-time")}
    passed = [e.time for e in runs["round-robin"].events if e.passenger == "Pia" and e.kind == "left_behind"]
    frames = [("round-robin", 1, "time 1"), ("round-robin", passed[0], f"time {passed[0]}"),
              ("round-robin", passed[1], f"time {passed[1]}, and every trip after")]
    boards = runs["lowest-added-time"].passengers["Pia"].boarded
    frames.append(("lowest-added-time", boards - 1, f"time {boards - 1}"))
    width, height = FRAME_WIDTH * 2, FRAME_HEIGHT * ((len(frames) + 1) // 2)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
             f'font-family="{escape(FONT)}">',
             "<title>Pia passed again and again under round robin; a seat for her under lowest added time</title>",
             f'<rect width="{width}" height="{height}" fill="{BACKGROUND}"/>']
    for k, ((name, t, when), caption) in enumerate(zip(frames, PASSED_OVER_CAPTIONS)):
        run = run_data(name, runs[name], PASSED_OVER)
        pia = _waiting_place(runs[name], "Pia", t)
        parts += _passed_over_frame(k % 2 * FRAME_WIDTH, k // 2 * FRAME_HEIGHT, run, t, when, pia, caption)
    return "\n".join(parts + ["</svg>"]) + "\n"


def _waiting_place(result, passenger: str, t: int) -> tuple[int, int] | None:
    """(elevator index, floor) of the call `passenger` is waiting on at step t, or None once they have boarded."""
    place = None
    for event in result.events:
        if event.time > t:
            break
        if event.passenger == passenger:
            place = (result.elevators.index(event.elevator), event.floor) if event.kind == "assigned" else None
    return place


def _passed_over_frame(x0: int, y0: int, run: dict, t: int, when: str, pia: tuple[int, int] | None, caption: tuple[str, str]) -> list[str]:
    """One step as the animation page draws it (display rules E2-E4, E10, E12), at rest between steps."""
    step, floors, capacity = run["steps"][t], PASSED_OVER.floors, PASSED_OVER.capacity
    left, top, card = x0 + 38, y0 + BUILDING_TOP, x0 + 6
    fh = BUILDING_HEIGHT / floors
    lane = (x0 + FRAME_WIDTH - 10 - left) / len(run["names"])
    radius = max(10, min(16, lane * 0.16))

    def y(floor: float) -> float:
        return top + (floors - floor + 0.5) * fh

    def shaft(i: int) -> float:
        return left + lane * (i + 0.6)

    def dot(n: int) -> float:
        return min(fh * DOT_UNIT * (0.5 + 0.65 * n ** 0.5), lane * 0.24)

    def door(i: int, r: float) -> float:
        return shaft(i) - radius - 8 - r

    out = ['<g class="frame">', f'<rect x="{card}" y="{y0 + 6}" width="{FRAME_WIDTH - 12}" height="{FRAME_HEIGHT - 12}" rx="10" fill="{CARD}"/>',
           _words(card + 12, y0 + 30, run["scheduler"], 14, "600", color=TEXT), _words(card + 12, y0 + 48, when, 12, color=MUTED)]
    for f in range(1, floors + 1):
        out += [_text(left - 8, y(f) + 3, str(f), 10, anchor="end", color=FLOOR_NUMBER), _line(left, y(f), x0 + FRAME_WIDTH - 10, y(f), "#ffffff0c", 1)]
    for i, name in enumerate(run["names"]):
        out += [_line(shaft(i), top, shaft(i), y(1) + fh / 2, "#ffffff22", 2), _text(shaft(i), top + BUILDING_HEIGHT + 22, name, 11, "600", "middle", "#8995a8")]
    for i, floor, n in step["waiting"]:
        r, someone = dot(n), "Pia" if (i, floor) == pia and n == 1 else str(n)
        cx, cy, colour = door(i, r), y(floor), _crowd_colour(n)
        out += [f'<g class="waiting"><title>{someone} waiting at floor {floor} for {run["names"][i]}</title>',
                f'<circle class="crowd" cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{colour}"/>',
                _text(cx, cy + 3.5, str(n), max(8, min(12, round(r))), "700", "middle", BACKGROUND)]
        if (i, floor) == pia:  # the person followed (E10): a white ring and their name above
            out += [f'<circle class="followed" cx="{cx:.2f}" cy="{cy:.2f}" r="{r + 4:.2f}" fill="none" stroke="#fff" stroke-width="2"/>',
                    _text(cx, cy - r - 8, "Pia", 11, "600", "middle", "#fff")]
        out.append("</g>")
    for i, floor in step["left"]:  # left behind by a full elevator this step (E12)
        out += [f'<g class="left-behind"><title>Left behind at floor {floor}: {run["names"][i]} was full</title>',
                f'<circle cx="{door(i, dot(1)):.2f}" cy="{y(floor):.2f}" r="{dot(1) + 3:.2f}" fill="none" stroke="{LEFT_BEHIND}" stroke-width="2.5"/></g>']
    for i, (floor, load, _, way) in enumerate(step["elevators"]):  # no frame shows open doors
        x, cy, colour = shaft(i), y(floor), FULL if load >= capacity else ROOM
        people = f"{load} people (full)" if load >= capacity else f"{load} people" if load else "empty"
        going = {1: ", going up", -1: ", going down"}.get(way, "")
        arc = math.tau * radius
        out += [f'<g class="elevator"><title>{run["names"][i]} at floor {floor}, {people}{going}</title>',
                f'<circle cx="{x:.2f}" cy="{cy:.2f}" r="{radius:.2f}" fill="{CARD}" stroke="#ffffff18" stroke-width="4"/>',
                f'<circle class="load" cx="{x:.2f}" cy="{cy:.2f}" r="{radius:.2f}" fill="none" stroke="{colour}" stroke-width="4" '
                f'stroke-dasharray="{arc * min(1, load / capacity):.2f} {arc:.2f}" transform="rotate(-90 {x:.2f} {cy:.2f})"/>']
        out.append(_text(x, cy + 4, str(load), 12, "700", "middle", "#fff"))
        if way:  # the way it moves in the next step (E4)
            tip = cy - way * (radius + 9)
            out.append(f'<path class="arrow" d="M{x:.2f} {tip - way * 5:.2f} L{x - 5:.2f} {tip + way * 3:.2f} L{x + 5:.2f} {tip + way * 3:.2f} Z" fill="{colour}"/>')
        out.append("</g>")
    out += [_words(card + 12, y0 + FRAME_HEIGHT - 44 + j * 16, line, 12, color=TEXT) for j, line in enumerate(caption)]
    return out + ["</g>"]


def _words(x: float, y: float, text: str, size: int, weight: str = "normal", color: str = TEXT) -> str:
    """A frame's title, time or caption: the text a reader reads, apart from the floor numbers and names."""
    return _text(x, y, text, size, weight, color=color).replace("<text ", '<text class="words" ', 1)


def _crowd_colour(n: int) -> str:
    """The page's dot colour: pale yellow for one person, redder up to 20 (crowdColour in animation_page.html)."""
    f = min(1.0, math.log2(n) / math.log2(20))
    return "rgb({})".format(",".join(str(round(a + (b - a) * f)) for a, b in zip((255, 224, 130), (214, 48, 49))))
