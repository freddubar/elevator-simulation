"""SVG charts of the experiments for the README (display rule F9, docs/display-rules.md): the main result, the fairness
weight, waits as load grows, and README 4.5's two graphs: the breaking point and the elevators needed."""

from dataclasses import replace
from html import escape
from pathlib import Path

from elevator.schedulers import scheduler_named
from elevator.simulation import Config, simulate
from elevator.traffic import generate
from elevator_tools import experiments
from elevator_tools.comparison import AcrossRuns, across_runs
from elevator_tools.experiments import Line, Traffic
from elevator_tools.reports import SCHEDULER_NAMES

# The animation page's colours and font (elevator_tools/animation_page.html): every chart looks like the page
# (#120, #122: "there has to be only one way to render it")
BACKGROUND, TEXT, MUTED, FLOOR_NUMBER = "#10141c", "#dde3ee", "#9aa6b8", "#5b6577"
ROOM, GOLD = "#4fd1c5", "#f6c35b"
FONT = '-apple-system, "Segoe UI", Helvetica, Arial, sans-serif'
PALETTE = (ROOM, GOLD, MUTED)  # the first, second and third line of every chart; the page's red means full, so no line has it
MORE_ELEVATORS = 2  # the load charts' right-hand column: the same schedulers with this many more elevators
WEIGHT_PANELS = (("Average total time", "average total", "average_total", ".2f"),
                 ("95th percentile wait", "mean per-run P95 wait", "wait_p95", ".1f"),
                 ("Worst wait", "mean per-run worst wait", "worst_wait", ".1f"))
PERCENTILES = (("P50", "wait_median"), ("P95", "wait_p95"), ("P99", "wait_p99"))
P95 = PERCENTILES[1]  # the breaking point's percentile (F7)
README_PATTERN = "morning"  # README 4.5's two graphs show this traffic only (Fred, #165: "No need for too many graphs")
WIDTH, LEFT, PLOT_WIDTH = 960, 104, 790
HALF_WIDTH, COLUMN_GAP = 370, 70  # the load charts' two columns of panels

# A series is one line on a chart: {name: [(x value, y value, hover label)]}
Series = dict[str, list[tuple[float, float, str]]]


def write_charts(out_dir: Path, traffics: list[Traffic], config: Config) -> list[Path]:
    """Run the weight and load experiments on the traffics (one per pattern) and write their charts."""
    charts = {"main-result.svg": _main_result_chart(traffics, config),
              "weight-tradeoff.svg": _weight_chart(experiments.weights(traffics, config), traffics, config)}
    more = replace(config, elevators=config.elevators + MORE_ELEVATORS)
    for traffic, lines, more_lines in zip(traffics, experiments.load(traffics, experiments.LOADS, config),
                                          experiments.load(traffics, experiments.LOADS, more)):
        by_elevators = {config.elevators: lines, more.elevators: more_lines}
        charts[f"wait-by-load-{traffic.pattern}.svg"] = _load_chart(traffic, by_elevators, config)
        if traffic.pattern == README_PATTERN:
            charts["breaking-point.svg"] = _breaking_point_chart(traffic, by_elevators)
            charts["elevators-needed.svg"] = _elevators_chart(traffic, experiments.elevators([traffic], config)[0], config)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, svg in charts.items():
        (out_dir / name).write_text(svg, encoding="utf-8")
    return [out_dir / name for name in charts]


def _main_result_chart(traffics: list[Traffic], config: Config) -> str:
    """Each scheduler's average wait and travel in each pattern, as `compare --seeds` gives them, stacked from zero."""
    figures: dict[str, list[AcrossRuns]] = {
        t.pattern: across_runs([[(name, simulate(generate(t.pattern, t.passengers, config.floors, t.duration, seed), config,
                                                 scheduler_named(name))) for name in SCHEDULER_NAMES] for seed in t.seed_range])
        for t in traffics}
    t, top, height, group = traffics[0], 110, 330, PLOT_WIDTH / len(traffics)
    title = "Average wait and travel time per passenger, by scheduler and traffic pattern"
    parts = _start(540, title, f"Three traffic patterns, {t.passengers} passengers, {config.elevators} elevators; each "
                   f"bar averages {t.seeds} seeded runs, wait (solid) under travel (pale).", title,
                   f"{t.passengers} passengers · {config.elevators} elevators · {config.floors} floors · capacity "
                   f"{config.capacity} · mean figures across {t.seeds} seeded runs")
    peak = max(f.average_total for runs in figures.values() for f in runs)
    y_top = -(-peak // 20) * 20  # the next multiple of 20
    y = lambda value: top + height - value / y_top * height
    for i in range(int(y_top // 20) + 1):
        parts += [_line(LEFT, y(i * 20), LEFT + PLOT_WIDTH, y(i * 20), "#ffffff14", 1),
                  _text(LEFT - 10, y(i * 20) + 4, f"{i * 20}", 10, anchor="end", color=MUTED)]
    for g, (pattern, runs) in enumerate(figures.items()):
        parts.append(_text(LEFT + (g + 0.5) * group, top + height + 22, pattern.capitalize(), 13, "bold", "middle"))
        for b, (f, colour) in enumerate(zip(runs, PALETTE)):
            x = LEFT + g * group + 28 + b * 70
            for part, value, base, pale in (("wait", f.average_wait, 0, ""), ("travel", f.average_in_elevator, f.average_wait,
                                                                                  ' fill-opacity="0.35"')):
                label = (f"{pattern.capitalize()}, {SCHEDULER_NAMES[f.scheduler]}: average {part} {value:.2f} "
                         f"(average total {f.average_total:.2f})")
                parts.append(f'<rect x="{x:.2f}" y="{y(base + value):.2f}" width="56" height="{y(base) - y(base + value):.2f}" '
                             f'fill="{colour}"{pale} aria-label="{escape(label)}"><title>{escape(label)}</title></rect>')
            parts += [_text(x + 28, y(f.average_total) - 6, f"{f.average_total:.1f}", 11, anchor="middle"),
                      _text(x + 28, y(f.average_wait / 2) + 4, f"{f.average_wait:.1f}", 11, "bold", "middle", BACKGROUND)]
    parts += [_line(LEFT, top + height, LEFT + PLOT_WIDTH, top + height, FLOOR_NUMBER, 1.2, "axis"),
              _text(25, top + height / 2, "Time steps (lower is better)", 13, anchor="middle", rotate=-90),
              *_legend(list(SCHEDULER_NAMES.values()), 500, 200),
              _text(LEFT + 3 * 200 + 20, 505, "Solid: waiting · pale: travelling", 13, color=MUTED)]
    return "\n".join([*parts, "</g>", "</svg>"])


def _weight_chart(lines: list[Line], traffics: list[Traffic], config: Config) -> str:
    t = traffics[0]
    title = "Average total time, 95th percentile wait and worst wait by fairness weight"
    parts = _start(925, title,
                   f"Three traffic patterns, {t.passengers} passengers, {config.elevators} elevators; "
                   f"each point averages {t.seeds} seeded runs.",
                   title,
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
    parts += _legend(names, 875, 225)
    parts.append(_text(WIDTH / 2, 910, "Weights are evenly spaced, not to scale.", 11, anchor="middle", color=MUTED))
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
    for i, percentile in enumerate(PERCENTILES):
        parts += _load_row(lines_by_elevators, percentile, 100 + i * 255, 190, "Passenger count", "{percentile} wait, {elevators} elevators")
    return _end(parts, "Mean per-run percentile wait (time steps)", 100 + 255 + 95, 865)


def _breaking_point_chart(traffic: Traffic, lines_by_elevators: dict[int, dict[str, Line]]) -> str:
    """README 4.5's breaking point (Fred, #165): one traffic's P95 row of its load chart, without the other percentiles."""
    fewer, more = lines_by_elevators
    parts = _start(430, f"95th percentile wait as passengers grow, with {fewer} and {more} elevators — {traffic.pattern} traffic",
                   f"Three schedulers with {fewer} elevators (left) and {more} elevators (right), {traffic.seeds} seeds per load; "
                   "lines show the mean of each run's 95th percentile wait.",
                   f"Too many passengers for {fewer} elevators: the long waits run away",
                   f"{traffic.pattern.capitalize()} traffic · 95th percentile wait · passengers over {traffic.duration:,} "
                   f"time steps · mean across {traffic.seeds} seeded runs")
    parts += _load_row(lines_by_elevators, P95, 110, 220, "Passengers", "{elevators} elevators")
    return _end(parts, "Time steps", 220, 400)


def _elevators_chart(traffic: Traffic, lines: dict[str, Line], config: Config) -> str:
    """README 4.5's other side of the breaking point (Fred, #165): one traffic's average total with 1 to 6 elevators."""
    counts = [count for count, _ in next(iter(lines.values()))]
    parts = _start(410, f"Average total time with {min(counts)} to {max(counts)} elevators — {traffic.pattern} traffic",
                   f"Three schedulers with {min(counts)} to {max(counts)} elevators and {traffic.passengers} passengers, "
                   f"{traffic.seeds} seeds per building; lines show the average total time.",
                   f"Too few elevators for {traffic.passengers} passengers: the average total time runs away",
                   f"{traffic.pattern.capitalize()} traffic · {traffic.passengers} passengers over {traffic.duration:,} time steps · "
                   f"{config.floors} floors · capacity {config.capacity} · mean across {traffic.seeds} seeded runs")
    series: Series = {
        SCHEDULER_NAMES[scheduler]: [
            (count, f.average_total,
             f"{SCHEDULER_NAMES[scheduler]}, {count:g} elevator{'s' * (count != 1)}: average total {f.average_total:.2f}")
            for count, f in line
        ]
        for scheduler, line in lines.items()
    }
    totals = [y for points in series.values() for _, y, _ in points]
    parts += _panel(110, 220, series, (min(counts), max(counts)), _domain(totals, from_zero=True), len(counts) - 1, 4,
                    "Elevators", x_names=[f"{count:g} (default)" if count == config.elevators else f"{count:g}" for count in counts])
    return _end(parts, "Time steps", 220, 380)


def _load_row(lines_by_elevators: dict[int, dict[str, Line]], percentile: tuple[str, str], top: float, height: float,
              x_label: str, heading: str) -> list[str]:
    """One percentile's panels, a column per number of elevators, on one scale from 0; `heading` is formatted with the
    percentile's name and the panel's elevators."""
    name, attribute = percentile
    row = {elevators: _load_series(lines, elevators, name, attribute) for elevators, lines in lines_by_elevators.items()}
    loads = [load for load, *_ in next(iter(next(iter(row.values())).values()))]
    waits = [y for series in row.values() for points in series.values() for _, y, _ in points]
    parts = []
    for j, (elevators, series) in enumerate(row.items()):
        parts += _panel(top, height, series, (min(loads), max(loads)), _domain(waits, from_zero=True), len(loads) - 1, 4,
                        x_label, heading.format(percentile=name, elevators=elevators),
                        left=LEFT + j * (HALF_WIDTH + COLUMN_GAP), width=HALF_WIDTH)
    return parts


def _end(parts: list[str], y_label: str, y_label_middle: float, legend_y: float) -> str:
    """A scheduler chart's last lines: the y-axis label, the legend of the three schedulers, the closing tags."""
    parts = [*parts, _text(25, y_label_middle, y_label, 13, anchor="middle", rotate=-90),
             *_legend(list(SCHEDULER_NAMES.values()), legend_y, 235)]
    return "\n".join([*parts, "</g>", "</svg>"])


def _load_series(lines: dict[str, Line], elevators: int, percentile: str, attribute: str) -> Series:
    """One panel's lines: each scheduler's wait percentile at each load."""
    return {
        SCHEDULER_NAMES[scheduler]: [
            (load, getattr(f, attribute),
             f"{SCHEDULER_NAMES[scheduler]}, {elevators} elevators, {load:g} passengers: "
             f"mean per-run {percentile} wait {getattr(f, attribute):.1f}")
            for load, f in line
        ]
        for scheduler, line in lines.items()
    }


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
