"""The animation page, through the command line: what the page will draw at chosen steps (assumptions E1-E7).

Each test runs `python -m elevator run` on a small file and reads the step pictures embedded in the page.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BRIEF_SAMPLE = """time,id,source,dest
0,passenger1,1,51
0,passenger2,1,37
10,passenger3,20,1
"""


def run_page(tmp_path, requests_text, *options):
    requests = tmp_path / "requests.csv"
    requests.write_text(requests_text)
    out = tmp_path / "out"
    done = subprocess.run(
        [sys.executable, "-m", "elevator", "run", str(requests), "--out-dir", str(out), *options],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    return done.stdout, out / "animation.html"


def page_data(page: Path) -> dict:
    found = re.search(r'<script id="run-data" type="application/json">(.*?)</script>', page.read_text(), re.S)
    return json.loads(found.group(1))


def only_run(data: dict) -> dict:
    [page_set] = data["sets"]
    [run] = page_set["runs"]
    return run


def test_the_brief_sample_writes_the_page_beside_the_logs_with_each_step_picture(tmp_path):
    stdout, page = run_page(tmp_path, BRIEF_SAMPLE)

    assert f"Animation:     {page}" in stdout
    data = page_data(page)
    assert data["floors"] == 60 and data["capacity"] == 10
    run = only_run(data)
    assert run["scheduler"] == "Lowest added time"
    assert run["names"] == ["E1", "E2", "E3"]
    assert len(run["steps"]) == 53  # times 0 to 52, like the positions log

    # Step 0: both called at floor 1 and were given E1 and E2 (see test_command_line); nobody has boarded.
    step0 = run["steps"][0]
    assert step0["waiting"] == [[0, 1, 1], [1, 1, 1]]  # [elevator index, floor, people]
    assert step0["elevators"] == [[1, 0, 0, 0], [1, 0, 0, 0], [1, 0, 0, 0]]  # [floor, on board, doors open, direction]
    assert step0["counters"] == [2, 0, 0, None]  # waiting, in cars, arrived, average wait so far

    # Step 1: E1 and E2 stop at floor 1 (doors open) and each takes one person; both head up next.
    step1 = run["steps"][1]
    assert step1["waiting"] == []
    assert step1["elevators"] == [[1, 1, 1, 1], [1, 1, 1, 1], [1, 0, 0, 0]]
    assert step1["counters"] == [0, 2, 0, 1.0]
    assert step1["events"] == ["passenger1 got on E1 at floor 1", "passenger2 got on E2 at floor 1"]

    # Step 2: doors closed, both one floor up.
    assert run["steps"][2]["elevators"][:2] == [[2, 1, 0, 1], [2, 1, 0, 1]]


def test_left_behind_then_called_again_and_getting_off_show_at_their_steps(tmp_path):
    # One elevator for one person. Anna and Ben call at floor 1 at time 0; Anna is first in the file, so she
    # boards (B9) and Ben is left behind, calls again at once (B7) and is given E1 again.
    _, page = run_page(tmp_path, "time,id,source,dest\n0,anna,1,5\n0,ben,1,3\n", "--elevators", "1", "--capacity", "1")
    steps = only_run(page_data(page))["steps"]

    assert steps[1]["events"] == [
        "anna got on E1 at floor 1",
        "ben left behind at floor 1: E1 was full",
        "ben called again at floor 1, given E1",
    ]
    assert steps[1]["waiting"] == [[0, 1, 1]]
    assert steps[1]["counters"] == [1, 1, 0, 1.0]

    # E1 goes up 2, 3, 4, 5 (steps 2-5) and stops at 5 at step 6 for Anna; then it heads down for Ben.
    assert steps[6]["events"] == ["anna got off E1 at floor 5"]
    assert steps[6]["elevators"] == [[5, 0, 1, -1]]
    assert steps[6]["counters"] == [1, 0, 1, 1.0]

    # Down 4, 3, 2, 1 (steps 7-10), Ben boards at step 11: waits 1 and 11 -> average 6.0.
    assert steps[11]["events"] == ["ben got on E1 at floor 1"]
    assert steps[11]["elevators"] == [[1, 1, 1, 1]]
    assert steps[11]["counters"] == [0, 1, 1, 6.0]
    assert steps[-1]["counters"] == [0, 0, 2, 6.0]


def test_an_id_that_looks_like_page_code_stays_plain_text(tmp_path):
    _, page = run_page(tmp_path, "time,id,source,dest\n0,</script><b>x,1,2\n", "--elevators", "1")

    assert page_data(page)["sets"][0]["runs"][0]["steps"][0]["events"] == ["</script><b>x called at floor 1, given E1"]
