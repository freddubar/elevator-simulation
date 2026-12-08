"""SVG line charts, standard library only (assumption F4): drawing only, the numbers come from experiments.py.

A chart is one or more panels in a grid (small multiples) under one title and one legend. Each
panel has axes with round ticks (steps of 1, 2, 2.5 or 5 times a power of ten) and labels, and one
line per series; each point carries its values in `data-x`, `data-y` and `data-label`, and a tooltip
(`<title>`) naming the series, the label and both values. Labels go beside their point, in the first
spot that stays inside the panel and overlaps no other label or point. The series colours follow a
fixed order, and switch to versions made for a dark background when the viewer's system is in dark
mode. A panel can stop its y axis at `y_max`: a point above it sits on the top edge, marked
`data-off-scale` and labelled with its value (F8). A point can be ringed to stand out (F7).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

# Categorical colours in a fixed order (series 1, 2, 3, ...), light and dark versions.
COLOURS = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17")
DARK_COLOURS = ("#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23")
PANEL_HEIGHT = 400
MARGIN_LEFT, MARGIN_RIGHT, MARGIN_TOP, MARGIN_BOTTOM = 64, 24, 48, 52
LINE = 18  # height of one line of the subtitle


@dataclass(frozen=True)
class Point:
    x: float
    y: float
    label: str = ""  # written beside the point when given
    ringed: bool = False  # drawn with a ring around it, to stand out (a breaking point)


@dataclass(frozen=True)
class Series:
    name: str
    points: tuple[Point, ...]


@dataclass(frozen=True)
class Panel:
    title: str
    x_label: str
    y_label: str
    series: tuple[Series, ...]
    y_from_zero: bool = False
    y_max: float | None = None  # the y axis ends at the first round tick at or above this; higher points sit on the edge


@dataclass(frozen=True)
class Chart:
    title: str
    panels: tuple[Panel, ...]
    subtitle: str = ""  # may hold several lines, separated by newlines
    columns: int | None = None  # panels per row; None: all in one row


def write_chart(path: Path, chart: Chart) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(chart_svg(chart.title, chart.panels, chart.subtitle, chart.columns), encoding="utf-8")


def chart_svg(title: str, panels: Sequence[Panel], subtitle: str = "", columns: int | None = None) -> str:
    """`subtitle` may hold several lines, separated by newlines. Panels fill rows of `columns` (default: one row)."""
    names = list(dict.fromkeys(series.name for panel in panels for series in panel.series))
    columns = columns or len(panels)
    panel_width = 680 if columns == 1 else 440
    width = panel_width * columns
    subtitle_lines = subtitle.splitlines()
    legend_y = 46 + LINE * len(subtitle_lines)
    header = legend_y + 16
    height = header + PANEL_HEIGHT * math.ceil(len(panels) / columns)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'role="img" font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
        f"<title>{escape(title)}</title>",
        f"<style>{_style(len(names))}</style>",
        f'<rect class="bg" width="{width}" height="{height}"/>',
        f'<text class="title" x="16" y="26">{escape(title)}</text>',
    ]
    for i, line in enumerate(subtitle_lines):
        parts.append(f'<text class="muted" x="16" y="{48 + LINE * i}">{escape(line)}</text>')
    x = 16
    for i, name in enumerate(names):
        parts.append(
            f'<g class="legend"><line class="s{i}" x1="{x}" y1="{legend_y}" x2="{x + 22}" y2="{legend_y}"/>'
            f'<circle class="s{i}" cx="{x + 11}" cy="{legend_y}" r="4"/>'
            f'<text class="text" x="{x + 28}" y="{legend_y + 4}">{escape(name)}</text></g>'
        )
        x += 44 + 7 * len(name)
    for i, panel in enumerate(panels):
        row, column = divmod(i, columns)
        parts.append(_panel(panel, column * panel_width, header + row * PANEL_HEIGHT, panel_width, names))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _style(count: int) -> str:
    def colours(palette: tuple[str, ...]) -> str:
        return "".join(
            f".s{i}{{stroke:{palette[i % len(palette)]};}} circle.s{i}{{fill:{palette[i % len(palette)]};}}"
            for i in range(count)
        )

    base = (
        "text{font-size:12px;} .bg{fill:#ffffff;} .title{font-size:16px;font-weight:600;fill:#191919;}"
        " .text{fill:#191919;} .muted{fill:#666666;} .axis{stroke:#8a8a8a;stroke-width:1;}"
        " .grid{stroke:#e6e6e6;stroke-width:1;} polyline{fill:none;stroke-width:2;} line[class^=s]{stroke-width:2;}"
        " circle{stroke:#ffffff;stroke-width:1.5;} circle.ring{fill:none !important;stroke-width:2;} .point-label{font-size:11px;fill:#444444;}"
    )
    dark = (
        ".bg{fill:#191919;} .title,.text{fill:#efefef;} .muted{fill:#9c9c9c;} .axis{stroke:#777777;}"
        " .grid{stroke:#2e2e2e;} circle{stroke:#191919;} .point-label{fill:#cfcfcf;}"
    )
    return base + colours(COLOURS) + f"@media (prefers-color-scheme: dark){{{dark}{colours(DARK_COLOURS)}}}"


def _panel(panel: Panel, left: int, top: int, width: int, names: list[str]) -> str:
    points = [point for series in panel.series for point in series.points]
    xs, ys = [p.x for p in points], [p.y for p in points]
    y_top = max(ys) if panel.y_max is None else panel.y_max
    x_ticks = _ticks(min(xs), max(xs))
    y_ticks = _ticks(0 if panel.y_from_zero else min(y for y in ys if y <= y_top), y_top)
    plot_left, plot_right = left + MARGIN_LEFT, left + width - MARGIN_RIGHT
    plot_top, plot_bottom = top + MARGIN_TOP, top + PANEL_HEIGHT - MARGIN_BOTTOM

    def sx(value: float) -> float:
        return plot_left + (value - x_ticks[0]) / (x_ticks[-1] - x_ticks[0]) * (plot_right - plot_left)

    def sy(value: float) -> float:
        value = min(value, y_ticks[-1])  # off the scale: on the top edge
        return plot_bottom - (value - y_ticks[0]) / (y_ticks[-1] - y_ticks[0]) * (plot_bottom - plot_top)

    parts = [f'<g class="panel" data-title={quoteattr(panel.title)}>']
    parts.append(f'<text class="text" x="{plot_left}" y="{top + 18}" font-weight="600">{escape(panel.title)}</text>')
    for tick in y_ticks:
        y = sy(tick)
        parts.append(f'<line class="grid" x1="{plot_left}" y1="{y:.1f}" x2="{plot_right}" y2="{y:.1f}"/>')
        parts.append(f'<text class="muted" x="{plot_left - 8}" y="{y + 4:.1f}" text-anchor="end">{_tick_text(tick)}</text>')
    for tick in x_ticks:
        x = sx(tick)
        parts.append(f'<line class="axis" x1="{x:.1f}" y1="{plot_bottom}" x2="{x:.1f}" y2="{plot_bottom + 5}"/>')
        parts.append(f'<text class="muted" x="{x:.1f}" y="{plot_bottom + 18}" text-anchor="middle">{_tick_text(tick)}</text>')
    parts.append(f'<line class="axis" x1="{plot_left}" y1="{plot_bottom}" x2="{plot_right}" y2="{plot_bottom}"/>')
    parts.append(f'<line class="axis" x1="{plot_left}" y1="{plot_top}" x2="{plot_left}" y2="{plot_bottom}"/>')
    parts.append(
        f'<text class="text" x="{(plot_left + plot_right) / 2:.1f}" y="{plot_bottom + 40}" text-anchor="middle">'
        f"{escape(panel.x_label)}</text>"
    )
    middle = (plot_top + plot_bottom) / 2
    parts.append(
        f'<text class="text" x="{left + 16}" y="{middle:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 {left + 16} {middle:.1f})">{escape(panel.y_label)}</text>'
    )
    taken = [(sx(p.x) - 5, sy(p.y) - 5, sx(p.x) + 5, sy(p.y) + 5) for p in points]  # the points' own room
    labels = []
    off_scale_labels = set()  # one label per spot, though several lines may pass through it
    for series in panel.series:
        colour = f"s{names.index(series.name)}"
        coordinates = " ".join(f"{sx(p.x):.1f},{sy(p.y):.1f}" for p in series.points)
        parts.append(f'<g class="series" data-name={quoteattr(series.name)}>')
        parts.append(f'<polyline class="{colour}" points="{coordinates}"/>')
        for p in series.points:
            tooltip = f"{series.name}{', ' + p.label if p.label else ''}: {p.x:g}, {p.y:g}"
            off_scale = p.y > y_ticks[-1]
            marker = ' data-off-scale="true"' if off_scale else ""
            parts.append(
                f'<circle class="{colour}" cx="{sx(p.x):.1f}" cy="{sy(p.y):.1f}" r="4.5" data-x="{p.x:.6g}" '
                f'data-y="{p.y:.6g}" data-label={quoteattr(p.label)}{marker}>'
                f"<title>{escape(tooltip)}</title></circle>"
            )
            if p.ringed:
                labels.append(f'<circle class="ring {colour}" cx="{sx(p.x):.1f}" cy="{sy(p.y):.1f}" r="9"/>')
            label = p.label
            if off_scale:
                label = f"{p.label + ': ' if p.label else ''}{p.y:.0f} (off the scale)"
                if (p.x, label) in off_scale_labels:
                    continue
                off_scale_labels.add((p.x, label))
            if label:
                bounds = (plot_left, plot_top - 22, plot_right + MARGIN_RIGHT - 4, plot_bottom)
                x, y = _label_place(sx(p.x), sy(p.y), len(label), taken, bounds)
                labels.append(f'<text class="point-label" x="{x:.1f}" y="{y:.1f}">{escape(label)}</text>')
        parts.append("</g>")
    parts += labels  # above every line
    parts.append("</g>")
    return "\n".join(parts)


Box = tuple[float, float, float, float]  # left, top, right, bottom


def _label_place(x: float, y: float, characters: int, taken: list[Box], bounds: Box) -> tuple[float, float]:
    """Where a point's label goes: the first of eight spots around it that stays inside `bounds` and
    overlaps no other label or point; failing that, the first spot inside `bounds`."""
    width, height = 6.5 * characters, 11
    spots = [(7, -6), (-7 - width, -6), (7, 13), (-7 - width, 13), (-width / 2, -12), (-width / 2, 21), (12, 4), (-12 - width, 4)]

    def inside(box: Box) -> bool:
        return bounds[0] <= box[0] and bounds[1] <= box[1] and box[2] <= bounds[2] and box[3] <= bounds[3]

    def box_at(dx: float, dy: float) -> Box:
        return (x + dx, y + dy - height, x + dx + width, y + dy)

    fitting = [spot for spot in spots if inside(box_at(*spot))] or spots
    for dx, dy in fitting:
        box = box_at(dx, dy)
        if not any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in taken):
            break
    else:
        dx, dy = fitting[0]
        box = box_at(dx, dy)
    taken.append(box)
    return x + dx, y + dy


def _ticks(low: float, high: float, count: int = 5) -> list[float]:
    """Round tick values (steps of 1, 2, 2.5 or 5 times a power of ten) covering low..high."""
    if high <= low:
        low, high = low - 1, high + 1
    rough = (high - low) / count
    power = 10 ** math.floor(math.log10(rough))
    step = next(m * power for m in (1, 2, 2.5, 5, 10) if m * power >= rough)
    first, last = math.floor(low / step), math.ceil(high / step)
    return [round(i * step, 10) for i in range(first, last + 1)]


def _tick_text(value: float) -> str:
    return f"{value:,.10g}"
