"""Interview charts are generated through the public command line."""

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def test_charts_command_writes_accessible_svg_figures_with_repeatable_experiment_values(tmp_path):
    out = tmp_path / "figures"

    done = subprocess.run(
        [sys.executable, "-m", "elevator", "charts", "--seeds", "1", "--out-dir", str(out)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )

    weight = (out / "weight-tradeoff.svg").read_text()
    assert 'role="img" aria-labelledby="title description"' in weight
    assert '<title id="title">Efficiency and wait trade-off by fairness weight</title>' in weight
    assert '<desc id="description">Three traffic patterns, 300 passengers, 3 elevators; each point averages 1 seeded runs.</desc>' in weight
    assert "Average total time vs. 95th percentile wait" in weight
    assert "Average total time per run (time steps)" in weight
    assert "Mean per-run 95th percentile wait (time steps)" in weight
    assert "Morning" in weight and "Evening" in weight and "Lunchtime" in weight
    assert 'aria-label="weight 1: average total 58.64; mean per-run P95 wait 58.0"' in weight

    for pattern, p50 in (("morning", "26.0"), ("evening", "21.5"), ("lunchtime", "20.0")):
        chart = (out / f"wait-by-load-{pattern}.svg").read_text()
        assert 'role="img" aria-labelledby="title description"' in chart
        assert f'<title id="title">Wait percentiles as traffic load grows — {pattern} traffic</title>' in chart
        assert f"{pattern.capitalize()} traffic" in chart
        assert "Passenger count" in chart
        assert "Mean per-run percentile wait (time steps)" in chart
        assert "Lowest added time" in chart and "Nearest car" in chart and "Round robin" in chart
        assert f'aria-label="100 passengers: mean per-run P50 wait {p50}"' in chart

    assert "weight-tradeoff.svg" in done.stdout
    assert all(f"wait-by-load-{pattern}.svg" in done.stdout for pattern in ("morning", "evening", "lunchtime"))
