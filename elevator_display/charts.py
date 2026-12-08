"""SVG charts of the experiments for the README (assumption F9): the fairness weight, and waits as load grows."""

from html import escape
from pathlib import Path

from elevator.simulation import Config
from elevator_display import experiments
from elevator_display.experiments import Line, Traffic

PALETTE = ("#1677b8", "#c45132", "#16846b")  # the first, second and third line of every chart
GREY = "#596579"
SCHEDULER_NAMES = {"lowest-added-time": "Lowest added time", "nearest-car": "Nearest car", "round-robin": "Round robin"}
PERCENTILES = (("P50", "wait_median"), ("P95", "wait_p95"), ("P99", "wait_p99"))
MARKED_WEIGHTS = (0, 1, 8)  # weights written beside their points on the weight chart
MARK_OFFSETS = ((7, -7), (7, 14), (-7, -7))  # where a mark sits from its point, taken in turn so neighbours rarely touch
WIDTH, LEFT, PLOT_WIDTH = 960, 104, 790

# A series is one line on a chart: {name: [(x value, y value, hover label, mark)]}, where a mark is
# (text written beside the point, its x offset, its y offset), or None
Series = dict[str, list[tuple[float, float, str, tuple[str, int, int] | None]]]


def write_charts(out_dir: Path, traffics: list[Traffic], config: Config) -> list[Path]:
    """Run the weight and load experiments on the traffics (one per pattern) and write their charts."""
    charts = {"weight-tradeoff.svg": _weight_chart(experiments.weights(traffics, config), traffics, config)}
    for traffic, lines in zip(traffics, experiments.load(traffics, experiments.LOADS, config)):
        charts[f"wait-by-load-{traffic.pattern}.svg"] = _load_chart(traffic, lines, config)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, svg in charts.items():
        (out_dir / name).write_text(svg, encoding="utf-8")
    return [out_dir / name for name in charts]


def _weight_chart(lines: list[Line], traffics: list[Traffic], config: Config) -> str:
    series: Series = {}
    for p, (traffic, line) in enumerate(zip(traffics, lines)):
        name = traffic.pattern.capitalize()
        series[name] = [
            (f.average_total, f.wait_p95,
             f"{name}, weight {weight:g}: average total {f.average_total:.2f}; mean per-run P95 wait {f.wait_p95:.1f}",
             (f"{weight:g}", *MARK_OFFSETS[(i + p) % 3]) if weight in MARKED_WEIGHTS else None)
            for i, (weight, f) in enumerate(line)
        ]
    t = traffics[0]
    parts = _start(650, "Average total time and 95th percentile wait by fairness weight",
                   f"Three traffic patterns, {t.passengers} passengers, {config.elevators} elevators; "
                   f"each point averages {t.seeds} seeded runs.",
                   "Average total time vs. 95th percentile wait",
                   f"{t.passengers} passengers · {config.elevators} elevators · {config.floors} floors · "
                   f"mean figures across {t.seeds} seeded runs")
    xs = [x for points in series.values() for x, *_ in points]
    ys = [y for points in series.values() for _, y, *_ in points]
    parts += _panel(82, 455, series, _domain(xs), _domain(ys), 6, 6, "Average total time per run (time steps)")
    parts.append(_text(25, 82 + 455 / 2, "Mean per-run 95th percentile wait (time steps)", 14, anchor="middle", rotate=-90))
    parts += _legend(list(series), 613, 225)
    parts.append(_text(WIDTH / 2, 640, "Labels show weights 0, 1 and 8; every point has its value in its SVG title. "
                       "Lower-left is better.", 11, anchor="middle", color=GREY))
    return "\n".join([*parts, "</g>", "</svg>"])


def _load_chart(traffic: Traffic, lines: dict[str, Line], config: Config) -> str:
    pattern, seeds = traffic.pattern, traffic.seeds
    parts = _start(830, f"Wait percentiles as traffic load grows — {pattern} traffic",
                   f"Three schedulers, {seeds} seeds per load; lines show the mean of each run's percentile.",
                   f"Wait percentiles as traffic load grows — {pattern.capitalize()} traffic",
                   f"{config.elevators} elevators · {config.floors} floors · capacity {config.capacity} · "
                   f"mean per-run percentiles across {seeds} seeded runs")
    loads = [load for load, _ in next(iter(lines.values()))]
    for i, (percentile, attribute) in enumerate(PERCENTILES):
        series: Series = {
            SCHEDULER_NAMES[scheduler]: [
                (load, getattr(f, attribute),
                 f"{SCHEDULER_NAMES[scheduler]}, {load:g} passengers: mean per-run {percentile} wait {getattr(f, attribute):.1f}",
                 None)
                for load, f in line
            ]
            for scheduler, line in lines.items()
        }
        waits = [y for points in series.values() for _, y, *_ in points]
        parts += _panel(100 + i * 232, 190, series, (min(loads), max(loads)), _domain(waits, from_zero=True),
                        len(loads) - 1, 4, "Passenger count", f"{percentile} wait")
    parts.append(_text(25, 100 + 232 + 95, "Mean per-run percentile wait (time steps)", 13, anchor="middle", rotate=-90))
    parts += _legend(list(SCHEDULER_NAMES.values()), 812, 235)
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
           x_ticks: int, y_ticks: int, x_label: str, heading: str = "") -> list[str]:
    """One plot: grid, axes, a line per series with a dot per point (hover label, optional mark)."""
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
                  _text(x(value), bottom + 18, f"{value:.0f}", 11, anchor="middle", color=GREY)]
    parts += [_line(LEFT, bottom, LEFT + PLOT_WIDTH, bottom, "#697586", 1.2, "axis"),
              _line(LEFT, top, LEFT, bottom, "#697586", 1.2, "axis"),
              _text(LEFT + PLOT_WIDTH / 2, bottom + 27, x_label, 12, anchor="middle")]
    for colour, points in zip(PALETTE, series.values()):
        coords = " ".join(f"{x(px):.2f},{y(py):.2f}" for px, py, *_ in points)
        parts.append(f'<polyline points="{coords}" fill="none" stroke="{colour}" stroke-width="2.5" stroke-linejoin="round"/>')
        for px, py, label, mark in points:
            parts.append(f'<circle cx="{x(px):.2f}" cy="{y(py):.2f}" r="5" fill="{colour}" stroke="white" stroke-width="1.5" '
                         f'aria-label="{escape(label)}"><title>{escape(label)}</title></circle>')
            if mark:
                text, dx, dy = mark
                parts.append(f'<text class="mark" x="{x(px) + dx:.2f}" y="{y(py) + dy:.2f}" font-size="10" font-weight="bold" '
                             f'text-anchor="{"end" if dx < 0 else "start"}" fill="{colour}" stroke="white" stroke-width="3" '
                             f'paint-order="stroke">{text}</text>')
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
          color: str = "#182230", rotate: int | None = None) -> str:
    turn = f' transform="rotate({rotate} {x:.2f} {y:.2f})"' if rotate is not None else ""
    return (f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" '
            f'fill="{color}"{turn}>{escape(text)}</text>')


def _line(x1: float, y1: float, x2: float, y2: float, color: str, width: float, role: str = "") -> str:
    marked = f' class="{role}"' if role else ""
    return f'<line{marked} x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{color}" stroke-width="{width}"/>'
