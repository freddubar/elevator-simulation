"""Reproducible SVG figures for the README and interview presentation."""

from collections.abc import Sequence
from html import escape
from pathlib import Path

from elevator.schedulers import SCHEDULERS
from elevator.simulation import Config
from elevator.traffic import PATTERNS
from elevator_display import experiments
from elevator_display.experiments import Figures, Line, Traffic

WIDTH = 960
COLORS = {
    "morning": "#1677b8",
    "evening": "#c45132",
    "lunchtime": "#16846b",
    "lowest-added-time": "#1677b8",
    "nearest-car": "#c45132",
    "round-robin": "#16846b",
}
SCHEDULER_LABELS = {
    "lowest-added-time": "Lowest added time",
    "nearest-car": "Nearest car",
    "round-robin": "Round robin",
}


def write_interview_charts(out_dir: Path, seeds: int = 10) -> list[Path]:
    """Run the documented experiments and write one trade-off SVG and one load SVG per pattern."""
    if seeds < 1:
        raise ValueError("seeds must be at least 1")
    config = Config()
    traffics = [Traffic(pattern, passengers=300, duration=1800, seeds=seeds) for pattern in PATTERNS]
    weight_results = experiments.weights(traffics, config)
    load_results = experiments.load(traffics, experiments.LOADS, config)

    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [out_dir / "weight-tradeoff.svg"]
    paths.extend(out_dir / f"wait-by-load-{pattern}.svg" for pattern in PATTERNS)
    paths[0].write_text(_weight_chart(weight_results, seeds), encoding="utf-8")
    for pattern, lines, path in zip(PATTERNS, load_results, paths[1:]):
        path.write_text(_load_chart(pattern, lines, seeds), encoding="utf-8")
    return paths


def _weight_chart(patterns: Sequence[Line], seeds: int) -> str:
    width, height = WIDTH, 650
    left, top, plot_width, plot_height = 104, 82, 760, 455
    xs = [figures.average_total for line in patterns for _, figures in line]
    ys = [figures.wait_p95 for line in patterns for _, figures in line]
    x_min, x_max = _domain(xs)
    y_min, y_max = _domain(ys)
    x = lambda value: left + (value - x_min) / (x_max - x_min) * plot_width
    y = lambda value: top + plot_height - (value - y_min) / (y_max - y_min) * plot_height
    parts = [_start(width, height, "Efficiency and wait trade-off by fairness weight",
                    f"Three traffic patterns, 300 passengers, 3 elevators; each point averages {seeds} seeded runs.")]
    parts.append(_text(width / 2, 35, "Average total time vs. 95th percentile wait", 22, "bold", "middle"))
    parts.append(_text(width / 2, 60, f"300 passengers · 3 elevators · 60 floors · mean figures across {seeds} seeded runs", 13, "normal", "middle", "#596579"))
    parts.extend(_grid(left, top, plot_width, plot_height, x_min, x_max, y_min, y_max, x, y, 6, 6))
    parts.append(_text(left + plot_width / 2, top + plot_height + 58, "Average total time per run (time steps)", 14, "normal", "middle"))
    parts.append(_text(25, top + plot_height / 2, "Mean per-run 95th percentile wait (time steps)", 14, "normal", "middle", rotate=-90))

    for pattern_index, (pattern, line) in enumerate(zip(PATTERNS, patterns)):
        color = COLORS[pattern]
        points = [(x(figures.average_total), y(figures.wait_p95)) for _, figures in line]
        parts.append(_polyline(points, color))
        for point_index, ((weight, figures), (px, py)) in enumerate(zip(line, points)):
            label = (f"weight {weight:g}: average total {figures.average_total:.2f}; "
                     f"mean per-run P95 wait {figures.wait_p95:.1f}")
            parts.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="5" fill="{color}" stroke="white" stroke-width="1.5" aria-label="{escape(label, quote=True)}"><title>{escape(label)}</title></circle>')
            if weight in (0, 1, 8):
                dx, dy = ((7, -7), (7, 14), (-7, -7))[(point_index + pattern_index) % 3]
                anchor = "end" if dx < 0 else "start"
                parts.append(f'<text x="{px + dx:.2f}" y="{py + dy:.2f}" font-size="10" font-weight="bold" text-anchor="{anchor}" fill="{color}" stroke="white" stroke-width="3" paint-order="stroke">{weight:g}</text>')

    legend_y = height - 37
    for i, pattern in enumerate(PATTERNS):
        lx = left + i * 225
        parts.append(_line(lx, legend_y, lx + 28, legend_y, COLORS[pattern], 3))
        parts.append(_text(lx + 37, legend_y + 5, pattern.capitalize(), 13))
    parts.append(_text(width / 2, height - 10, "Labels show weights 0, 1 and 8; every point has its value in its SVG title. Lower-left is better.", 11, "normal", "middle", "#596579"))
    return "\n".join([*parts, "</g>", "</svg>"])


def _load_chart(pattern: str, lines: dict[str, Line], seeds: int) -> str:
    width, height = WIDTH, 830
    left, plot_width = 104, 790
    panel_top, panel_height, gap = 100, 190, 42
    parts = [_start(width, height, f"Wait percentiles as traffic load grows — {pattern} traffic",
                    f"Three schedulers, {seeds} seeds per load; lines show the mean of each run's percentile.")]
    parts.append(_text(width / 2, 36, f"Wait percentiles as traffic load grows — {pattern.capitalize()} traffic", 21, "bold", "middle"))
    parts.append(_text(width / 2, 62, f"3 elevators · 60 floors · capacity 10 · mean per-run percentiles across {seeds} seeded runs", 13, "normal", "middle", "#596579"))
    loads = [load for load, _ in lines[next(iter(SCHEDULERS))]]
    x_min, x_max = min(loads), max(loads)
    x = lambda value: left + (value - x_min) / (x_max - x_min) * plot_width
    percentiles = (("P50", "wait_median"), ("P95", "wait_p95"), ("P99", "wait_p99"))

    for panel, (percentile, attribute) in enumerate(percentiles):
        top = panel_top + panel * (panel_height + gap)
        values = [getattr(figures, attribute) for scheduler in lines.values() for _, figures in scheduler]
        y_min, y_max = _domain(values, include_zero=True)
        y = lambda value, top=top, y_min=y_min, y_max=y_max: top + panel_height - (value - y_min) / (y_max - y_min) * panel_height
        parts.append(_text(left, top - 12, f"{percentile} wait", 14, "bold"))
        parts.extend(_grid(left, top, plot_width, panel_height, x_min, x_max, y_min, y_max, x, y, len(loads) - 1, 4))
        for scheduler in SCHEDULERS:
            color = COLORS[scheduler]
            points = [(x(load), y(getattr(figures, attribute))) for load, figures in lines[scheduler]]
            parts.append(_polyline(points, color))
            for (load, figures), (px, py) in zip(lines[scheduler], points):
                value = getattr(figures, attribute)
                label = f"{load:g} passengers: mean per-run {percentile} wait {value:.1f}"
                parts.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="4.5" fill="{color}" stroke="white" stroke-width="1.5" aria-label="{escape(label, quote=True)}"><title>{escape(label)}</title></circle>')
        parts.append(_text(left + plot_width / 2, top + panel_height + 27, "Passenger count", 12, "normal", "middle"))

    parts.append(_text(25, panel_top + panel_height * 1.5 + gap, "Mean per-run percentile wait (time steps)", 13, "normal", "middle", rotate=-90))
    legend_y = height - 18
    for i, scheduler in enumerate(SCHEDULERS):
        lx = left + i * 235
        parts.append(_line(lx, legend_y, lx + 28, legend_y, COLORS[scheduler], 3))
        parts.append(_text(lx + 37, legend_y + 5, SCHEDULER_LABELS[scheduler], 13))
    return "\n".join([*parts, "</g>", "</svg>"])


def _start(width: int, height: int, title: str, description: str) -> str:
    return "\n".join((
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title description">',
        f"<title id=\"title\">{escape(title)}</title>",
        f"<desc id=\"description\">{escape(description)}</desc>",
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<g font-family="Arial, Helvetica, sans-serif" fill="#182230">',
    ))


def _text(x: float, y: float, text: str, size: int = 12, weight: str = "normal", anchor: str = "start",
          color: str = "#182230", rotate: int | None = None) -> str:
    transform = f' transform="rotate({rotate} {x:.2f} {y:.2f})"' if rotate is not None else ""
    return f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{color}"{transform}>{escape(text)}</text>'


def _grid(left: float, top: float, width: float, height: float, x_min: float, x_max: float,
          y_min: float, y_max: float, x, y, x_count: int, y_count: int) -> list[str]:
    parts = []
    for i in range(y_count + 1):
        value = _tick_value(i, y_count, y_min, y_max)
        py = y(value)
        parts.append(_line(left, py, left + width, py, "#e5e9ef", 1))
        parts.append(_text(left - 10, py + 4, f"{value:.0f}", 10, "normal", "end", "#596579"))
    for i in range(x_count + 1):
        value = x_min + (x_max - x_min) * i / x_count
        px = x(value)
        parts.append(_line(px, top, px, top + height, "#f0f2f5", 1))
        parts.append(_text(px, top + height + 18, f"{value:.0f}", 11, "normal", "middle", "#596579"))
    parts.append(_line(left, top + height, left + width, top + height, "#697586", 1.2))
    parts.append(_line(left, top, left, top + height, "#697586", 1.2))
    return parts


def _tick_value(index: int, count: int, minimum: float, maximum: float) -> float:
    return minimum + (maximum - minimum) * index / count


def _domain(values: Sequence[float], include_zero: bool = False) -> tuple[float, float]:
    low, high = min(values), max(values)
    if include_zero:
        low = 0
    if low == high:
        high = low + 1
    padding = (high - low) * 0.06
    return (max(0, low - padding) if include_zero else low - padding), high + padding


def _polyline(points: Sequence[tuple[float, float]], color: str) -> str:
    coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    return f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>'


def _line(x1: float, y1: float, x2: float, y2: float, color: str, width: float) -> str:
    return f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{color}" stroke-width="{width}"/>'
