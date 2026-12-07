"""The command line, once: the brief's sample with default settings."""

import csv
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BRIEF_SAMPLE = """time,id,source,dest
0,passenger1,1,51
0,passenger2,1,37
10,passenger3,20,1
"""


def test_brief_sample_writes_both_logs_and_prints_the_required_summary(tmp_path):
    requests = tmp_path / "requests.csv"
    requests.write_text(BRIEF_SAMPLE)
    out = tmp_path / "out"

    done = subprocess.run(
        [sys.executable, "-m", "elevator", "run", str(requests), "--out-dir", str(out)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )

    # Round robin: passenger1 -> E1, passenger2 -> E2, passenger3 -> E3 (idle at floor 1 until time 10).
    # Waits 1, 1, 20; totals 52, 38, 40.
    assert "Wait time:  min 1, max 20, average 7.33" in done.stdout
    assert "Total time: min 38, max 52, average 43.33" in done.stdout

    positions = list(csv.reader((out / "positions.csv").open()))
    assert positions[0] == ["time", "E1", "E2", "E3"]
    assert positions[1] == ["0", "1", "1", "1"]
    assert positions[-1] == ["52", "51", "37", "1"]
    assert len(positions) == 1 + 53  # header, then times 0 to 52

    events = list(csv.reader((out / "events.csv").open()))
    assert events[0] == ["time", "passenger", "event", "elevator", "floor"]
    assert ["30", "passenger3", "boarded", "E3", "20"] in events
    assert sorted(e[2] for e in events[1:]) == ["arrived"] * 3 + ["assigned"] * 3 + ["boarded"] * 3
