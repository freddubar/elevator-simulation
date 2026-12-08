"""SVG charts of the experiments for the README (display rule F9, docs/display-rules.md): the fairness weight, and waits as load grows."""

from dataclasses import replace
from html import escape
from pathlib import Path

from elevator.simulation import Config
from elevator_display import experiments
from elevator_display.experiments import Line, Traffic

PALETTE = ("#1677b8", "#c45132", "#16846b")  # the first, second and third line of every chart
SOLID = tuple((colour, "") for colour in PALETTE)  # (colour, dash pattern) of each line in turn
DASH = "7 5"
DASHED = tuple((colour, DASH) for colour in PALETTE)
MORE_ELEVATORS = 2  # the load charts' dashed lines: the same schedulers with this many more elevators
GREY = "#596579"
SCHEDULER_NAMES = {"lowest-added-time": "Lowest added time", "nearest-car": "Nearest car", "round-robin": "Round robin"}
WEIGHT_PANELS = (("Average total time", "average total", "average_total", ".2f"),
                 ("95th percentile wait", "mean per-run P95 wait", "wait_p95", ".1f"))
PERCENTILES = (("P50", "wait_median"), ("P95", "wait_p95"), ("P99", "wait_p99"))
WIDTH, LEFT, PLOT_WIDTH = 960, 104, 790

# A series is one line on a chart: {name: [(x value, y value, hover label)]}
Series = dict[str, list[tuple[float, float, str]]]


def write_charts(out_dir: Path, traffics: list[Traffic], config: Config) -> list[Path]:
    """Run the weight and load experiments on the traffics (one per pattern) and write their charts."""
    charts = {"weight-tradeoff.svg": _weight_chart(experiments.weights(traffics, config), traffics, config)}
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
    parts.append(_text(WIDTH / 2, 655, "Weights are evenly spaced, not to scale. Figures are in the table below.", 11,
                       anchor="middle", color=GREY))
    return "\n".join([*parts, "</g>", "</svg>"])


def _load_chart(traffic: Traffic, lines_by_elevators: dict[int, dict[str, Line]], config: Config) -> str:
    """Each panel draws a line per scheduler and number of elevators, in the scheduler's colour."""
    pattern, seeds = traffic.pattern, traffic.seeds
    solid, dashed = lines_by_elevators  # the two numbers of elevators: 3 drawn solid, 5 dashed
    parts = _start(855, f"Wait percentiles as traffic load grows — {pattern} traffic",
                   f"Three schedulers with {solid} elevators (solid lines) and {dashed} elevators (dashed lines), {seeds} seeds "
                   "per load; lines show the mean of each run's percentile.",
                   f"Wait percentiles as traffic load grows — {pattern.capitalize()} traffic",
                   f"{solid} and {dashed} elevators · {config.floors} floors · capacity {config.capacity} · "
                   f"mean per-run percentiles across {seeds} seeded runs")
    loads = [load for load, _ in next(iter(lines_by_elevators[solid].values()))]
    for i, (percentile, attribute) in enumerate(PERCENTILES):
        series: Series = {
            f"{SCHEDULER_NAMES[scheduler]}, {elevators} elevators": [
                (load, getattr(f, attribute),
                 f"{SCHEDULER_NAMES[scheduler]}, {elevators} elevators, {load:g} passengers: "
                 f"mean per-run {percentile} wait {getattr(f, attribute):.1f}")
                for load, f in line
            ]
            for elevators, lines in lines_by_elevators.items() for scheduler, line in lines.items()
        }
        waits = [y for points in series.values() for _, y, *_ in points]
        parts += _panel(100 + i * 232, 190, series, (min(loads), max(loads)), _domain(waits, from_zero=True),
                        len(loads) - 1, 4, "Passenger count", f"{percentile} wait",
                        styles=SOLID + DASHED)
    parts.append(_text(25, 100 + 232 + 95, "Mean per-run percentile wait (time steps)", 13, anchor="middle", rotate=-90))
    parts += _legend(list(SCHEDULER_NAMES.values()), 812, 235)
    parts += _legend([f"{elevators} elevators" for elevators in lines_by_elevators], 836, 235, ((GREY, ""), (GREY, DASH)))
    return "\n".join([*parts, "</g>", "</svg>"])


def _start(height: int, title: str, description: str, heading: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" '
        'role="img" aria-labelledby="title description">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="description">{escape(description)}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<g font-family="Arial, Helvetica, sans-serif" fill="#182230">',
        _text(WIDTH / 2, 35, heading, 21, "bold", "middle"),
        _text(WIDTH / 2, 61, subtitle, 13, anchor="middle", color=GREY),
    ]


def _panel(top: float, height: float, series: Series, x_domain: tuple[float, float], y_domain: tuple[float, float],
           x_ticks: int, y_ticks: int, x_label: str, heading: str = "", x_names: list[str] | None = None,
           styles: tuple[tuple[str, str], ...] = SOLID) -> list[str]:
    """One plot: grid, axes, a line per series in its style, with a dot per point and its hover label; x_names replace
    the x tick values."""
    (x0, x1), (y0, y1), bottom = x_domain, y_domain, top + height
    x = lambda value: LEFT + (value - x0) / (x1 - x0) * PLOT_WIDTH
    y = lambda value: bottom - (value - y0) / (y1 - y0) * height
    parts = ['<g class="panel">', _text(LEFT, top - 12, heading, 14, "bold")] if heading else ['<g class="panel">']
    for i in range(y_ticks + 1):
        value = y0 + (y1 - y0) * i / y_ticks
        parts += [_line(LEFT, y(value), LEFT + PLOT_WIDTH, y(value), "#e5e9ef", 1),
                  _text(LEFT - 10, y(value) + 4, f"{value:.0f}", 10, anchor="end", color=GREY)]
    for i in range(x_ticks + 1):
        value = x0 + (x1 - x0) * i / x_ticks
        parts += [_line(x(value), top, x(value), bottom, "#f0f2f5", 1),
                  _text(x(value), bottom + 18, x_names[i] if x_names else f"{value:.0f}", 11, anchor="middle", color=GREY)]
    parts += [_line(LEFT, bottom, LEFT + PLOT_WIDTH, bottom, "#697586", 1.2, "axis"),
              _line(LEFT, top, LEFT, bottom, "#697586", 1.2, "axis"),
              _text(LEFT + PLOT_WIDTH / 2, bottom + 27, x_label, 12, anchor="middle")]
    for (colour, dash), points in zip(styles, series.values()):
        coords = " ".join(f"{x(px):.2f},{y(py):.2f}" for px, py, *_ in points)
        parts.append(f'<polyline points="{coords}" fill="none" stroke="{colour}" stroke-width="2.5" stroke-linejoin="round"'
                     f'{_dashed(dash)}/>')
        for px, py, label in points:
            parts.append(f'<circle cx="{x(px):.2f}" cy="{y(py):.2f}" r="5" fill="{colour}" stroke="white" stroke-width="1.5" '
                         f'aria-label="{escape(label)}"><title>{escape(label)}</title></circle>')
    return parts + ["</g>"]


def _legend(names: list[str], y: float, spacing: float, styles: tuple[tuple[str, str], ...] = SOLID) -> list[str]:
    parts = ['<g class="legend">']
    for i, (name, (colour, dash)) in enumerate(zip(names, styles)):
        parts += [_line(LEFT + i * spacing, y, LEFT + i * spacing + 28, y, colour, 3, dash=dash),
                  _text(LEFT + i * spacing + 37, y + 5, name, 13)]
    return parts + ["</g>"]


def _domain(values: list[float], from_zero: bool = False) -> tuple[float, float]:
    """The axis range: the values with 6% room either side, or from 0 with room above."""
    low, high = (0 if from_zero else min(values)), max(values)
    room = (high - low) * 0.06 or 1
    return (low if from_zero else low - room), high + room


def _text(x: float, y: float, text: str, size: int = 12, weight: str = "normal", anchor: str = "start",
          color: str = "#182230", rotate: int | None = None) -> str:
    turn = f' transform="rotate({rotate} {x:.2f} {y:.2f})"' if rotate is not None else ""
    return (f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" '
            f'fill="{color}"{turn}>{escape(text)}</text>')


def _line(x1: float, y1: float, x2: float, y2: float, color: str, width: float, role: str = "", dash: str = "") -> str:
    marked = f' class="{role}"' if role else ""
    return (f'<line{marked} x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{color}" stroke-width="{width}"'
            f'{_dashed(dash)}/>')


def _dashed(dash: str) -> str:
    return f' stroke-dasharray="{dash}"' if dash else ""
