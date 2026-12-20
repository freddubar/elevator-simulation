"""The animation page, through the command line: what the page will draw at chosen steps (display rules E1-E12, docs/display-rules.md).

Each test runs `python -m elevator run` on a small file and reads the step pictures embedded in the page.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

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
    assert run["scheduler"] == "Lowest Added Time"
    assert run["names"] == ["E1", "E2", "E3"]
    assert len(run["steps"]) == 53  # times 0 to 52, like the positions log

    # Step 0: both called at floor 1 and were given E1 and E2 (see test_command_line); nobody has boarded.
    step0 = run["steps"][0]
    assert step0["waiting"] == [[0, 1, 1, 0, 0], [1, 1, 1, 0, 0]]  # [elevator index, floor, going up, going down, left behind]
    assert step0["elevators"] == [[1, 0, 0, 0], [1, 0, 0, 0], [1, 0, 0, 0]]  # [floor, on board, doors open, direction]
    assert step0["counters"] == [2, 0, 0, None]  # waiting, in the elevators, arrived, average wait so far

    # Step 1: E1 and E2 stop at floor 1 (doors open) and each takes one person; both head up next.
    step1 = run["steps"][1]
    assert step1["waiting"] == []
    assert step1["elevators"] == [[1, 1, 1, 1], [1, 1, 1, 1], [1, 0, 0, 0]]
    assert step1["counters"] == [0, 2, 0, 1.0]
    assert step1["events"] == [
        ["passenger1", "passenger1 got on E1 at floor 1"],
        ["passenger2", "passenger2 got on E2 at floor 1"],
    ]

    # Step 2: doors closed, both one floor up.
    assert run["steps"][2]["elevators"][:2] == [[2, 1, 0, 1], [2, 1, 0, 1]]


def test_left_behind_then_called_again_and_getting_off_show_at_their_steps(tmp_path):
    # One elevator for one person. Anna and Ben call at floor 1 at time 0; Anna is first in the file, so she
    # boards (B9) and Ben is left behind, calls again at once (B7) and is given E1 again.
    _, page = run_page(tmp_path, "time,id,source,dest\n0,anna,1,5\n0,ben,1,3\n", "--elevators", "1", "--capacity", "1")
    steps = only_run(page_data(page))["steps"]

    assert steps[1]["events"] == [
        ["anna", "anna got on E1 at floor 1"],
        ["ben", "ben left behind at floor 1: E1 was full"],
        ["ben", "ben called again at floor 1, given E1"],
    ]
    assert steps[1]["waiting"] == [[0, 1, 1, 0, 1]]  # Ben, going up, left behind
    assert steps[1]["counters"] == [1, 1, 0, 1.0]

    # E1 goes up 2, 3, 4, 5 (steps 2-5) and stops at 5 at step 6 for Anna; then it heads down for Ben.
    assert steps[6]["events"] == [["anna", "anna got off E1 at floor 5"]]
    assert steps[6]["elevators"] == [[5, 0, 1, -1]]
    assert steps[6]["counters"] == [1, 0, 1, 1.0]

    # Down 4, 3, 2, 1 (steps 7-10), Ben boards at step 11: waits 1 and 11 -> average 6.0.
    assert steps[11]["events"] == [["ben", "ben got on E1 at floor 1"]]
    assert steps[11]["elevators"] == [[1, 1, 1, 1]]
    assert steps[11]["counters"] == [0, 1, 1, 6.0]
    assert steps[-1]["counters"] == [0, 0, 2, 6.0]


def test_a_count_takes_the_people_going_up_and_the_people_going_down_apart(tmp_path):
    # One elevator; at time 0 one person at floor 5 goes up to 9, another down to 2. Both are given E1.
    _, page = run_page(tmp_path, "time,id,source,dest\n0,up,5,9\n0,down,5,2\n", "--elevators", "1")
    steps = only_run(page_data(page))["steps"]

    # [elevator index, floor, going up, going down, of them left behind]
    assert steps[0]["waiting"] == [[0, 5, 1, 1, 0]]
    assert ["up", "up got on E1 at floor 5"] in steps[5]["events"]  # E1 reaches floor 5 going up: only "up" gets on
    assert steps[5]["waiting"] == [[0, 5, 0, 1, 0]]


def test_the_way_someone_waiting_is_counted_is_the_way_their_next_ride_goes(tmp_path):
    # Sky lobby at 30 (layout B): Anna goes from floor 10 up to 45, so a low elevator first takes her DOWN to floor 1.
    requests = tmp_path / "requests.csv"
    requests.write_text("time,id,source,dest\n0,anna,10,45\n")
    _, page = sky_lobby_page(tmp_path, str(requests))
    steps = page_data(page)["sets"][0]["runs"][1]["steps"]

    assert steps[0]["waiting"] == [[1, 10, 0, 1, 0]]  # given E2 (low) at floor 10: going down
    assert steps[20]["events"] == [["anna", "anna got off E2 at floor 1 to change, given E1"]]
    assert steps[20]["waiting"] == [[0, 1, 1, 0, 0]]  # at floor 1 for E1 (express): going up


def test_a_count_knows_how_many_in_it_were_left_behind_until_they_get_on(tmp_path):
    # One elevator of one place at floor 1: Anna boards and Ben is left behind at step 1; Cara calls there at
    # step 5; Ben boards at step 11 and Cara is left behind; Cara boards at step 17. All three are going up.
    _, page = run_page(tmp_path, "time,id,source,dest\n0,anna,1,5\n0,ben,1,3\n5,cara,1,2\n",
                       "--elevators", "1", "--capacity", "1")
    steps = only_run(page_data(page))["steps"]

    assert steps[0]["waiting"] == [[0, 1, 2, 0, 0]]
    assert steps[1]["waiting"] == [[0, 1, 1, 0, 1]]  # Ben, left behind
    assert ["cara", "cara called at floor 1, given E1"] in steps[5]["events"]
    assert steps[5]["waiting"] == [[0, 1, 2, 0, 1]]  # Ben and Cara: one of them left behind
    assert ["cara", "cara left behind at floor 1: E1 was full"] in steps[11]["events"]
    assert steps[11]["waiting"] == [[0, 1, 1, 0, 1]]  # Ben got on; Cara, left behind
    assert ["cara", "cara got on E1 at floor 1"] in steps[17]["events"]
    assert steps[17]["waiting"] == []


def test_an_id_that_looks_like_page_code_stays_plain_text(tmp_path):
    _, page = run_page(tmp_path, "time,id,source,dest\n0,</script><!--<script>x,1,2\n", "--elevators", "1")

    assert "<!--" not in page.read_text().split('id="run-data"')[1]  # would hide the rest of the page
    [line] = page_data(page)["sets"][0]["runs"][0]["steps"][0]["events"]
    assert line == ["</script><!--<script>x", "</script><!--<script>x called at floor 1, given E1"]


def test_the_page_title_and_legend_use_the_approved_wording(tmp_path):
    _, page = run_page(tmp_path, BRIEF_SAMPLE, "--elevators", "2", "--floors", "55", "--capacity", "8")
    data = page_data(page)

    requests = tmp_path / "requests.csv"
    assert data["sets"][0]["title"] == f"Requests: {requests} (2 elevators, 55 floors, capacity 8)"
    assert data["legend"] == (
        "Square: an elevator, with the number of people inside; its outline fills as it fills up and turns red when "
        "full; a white frame means its doors are open; the arrow shows which way it is going. ▲ and ▼ by a door: how "
        "many people are waiting for that elevator, going up and going down; floors next to each other share one "
        "count. White line at the left: someone on that floor has just called. Red flash: someone was left behind by a "
        "full elevator; if their new call is given another elevator, a red arrow points to it; their count turns red "
        "until they get on."
    )


def test_the_counters_end_line_and_number_of_latest_events_use_the_approved_wording(tmp_path):
    _, page = run_page(tmp_path, BRIEF_SAMPLE)

    # The page shows e.g. "Waiting 21   In elevators 0   Arrived 52 of 300   Average wait so far 40.2".
    words = page_data(page)["words"]
    del words["follow"]  # checked in the follow-line test below
    assert words == {
        "counters": ["Waiting", "In elevators", "Arrived", "Average wait so far"],
        "arrived": "{arrived} of {total}",
        "end": "Everyone has arrived (step {step}).",
        "event_lines": 6,
        "averages": "Average wait so far this morning, in time steps",  # the room version's chart (E16, #187)
        "waited": "{p} has waited, in time steps",  # the room version's chart, following someone (E16, #191)
        "waited_count": "{p} has waited",  # and the count under each building
    }


def test_the_average_wait_so_far_has_one_decimal(tmp_path):
    _, page = run_page(tmp_path, BRIEF_SAMPLE)
    steps = only_run(page_data(page))["steps"]

    # passenger3 boards E3 at floor 20 at step 30 (see test_command_line): waits 1, 1 and 20.
    assert steps[29]["counters"][3] == 1.0
    assert steps[30]["counters"][3] == 7.3


def test_someone_left_behind_moves_to_the_door_of_the_elevator_their_new_call_is_given(tmp_path):
    # Round Robin, two elevators of one place: anna -> E1, ben -> E2, cara -> E1. E1 takes anna (first in the
    # file) and leaves cara behind; her new call is next in turn, E2, so she is counted at E2's door.
    _, page = run_page(
        tmp_path, "time,id,source,dest\n0,anna,1,5\n0,ben,1,6\n0,cara,1,7\n",
        "--elevators", "2", "--capacity", "1", "--scheduler", "round-robin",
    )
    steps = only_run(page_data(page))["steps"]

    assert steps[0]["waiting"] == [[0, 1, 2, 0, 0], [1, 1, 1, 0, 0]]
    assert ["cara", "cara called again at floor 1, given E2"] in steps[1]["events"]
    assert steps[1]["left"] == [[0, 1, 1]]  # the arrow runs from E1's door to E2's
    assert steps[1]["waiting"] == [[1, 1, 1, 0, 1]]  # Cara, left behind


def test_a_full_elevator_passing_a_floor_leaves_people_behind_without_opening_its_doors(tmp_path):
    # One elevator of one place: anna rides 1 -> 5; ben waits at floor 3 going up. E1 is full and nobody gets
    # off at 3, so it passes (B10): ben is left behind as it moves from 3 to 4, and calls again.
    _, page = run_page(tmp_path, "time,id,source,dest\n0,anna,1,5\n0,ben,3,6\n", "--elevators", "1", "--capacity", "1")
    steps = only_run(page_data(page))["steps"]

    assert steps[4]["events"] == [
        ["ben", "ben left behind at floor 3: E1 was full"],
        ["ben", "ben called again at floor 3, given E1"],
    ]
    assert steps[4]["elevators"] == [[4, 1, 0, 1]]  # doors closed, still going up


def compare_page(tmp_path, *args):
    out = tmp_path / "out"
    done = subprocess.run(
        [sys.executable, "-m", "elevator", "compare", *args, "--out-dir", str(out)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    return done.stdout, out / "compare.html"


def first_calls(run: dict) -> list[tuple[int, str]]:
    """(step, "p03 called at floor 7") for every first call; the elevator given may differ between schedulers."""
    return [
        (step, line.split(", given")[0])
        for step, picture in enumerate(run["steps"])
        for passenger, line in picture["events"]
        if line.startswith(f"{passenger} called at floor")
    ]


def test_compare_writes_one_page_with_a_building_per_scheduler_for_each_traffic_pattern(tmp_path):
    stdout, page = compare_page(tmp_path, "--passengers", "20", "--duration", "200")

    assert f"Animation:     {page}" in stdout
    data = page_data(page)
    assert [s["label"] for s in data["sets"]] == ["Morning", "Evening", "Lunchtime"]
    assert [s["title"] for s in data["sets"]] == [
        f"Traffic: {pattern}, 20 passengers over 200 time steps, seed 1 (3 elevators, 60 floors, capacity 10)"
        for pattern in ("morning", "evening", "lunchtime")
    ]
    for page_set in data["sets"]:
        runs = page_set["runs"]
        assert [run["scheduler"] for run in runs] == ["Lowest Added Time", "Nearest Car", "Round Robin"]
        # Same people, same calls: every passenger calls at the same step under each scheduler.
        assert len(first_calls(runs[0])) == 20
        assert first_calls(runs[0]) == first_calls(runs[1]) == first_calls(runs[2])
    assert data["legend"] == "The three buildings get exactly the same people, calling at the same moments. " + (
        "Square: an elevator, with the number of people inside; its outline fills as it fills up and turns red when "
        "full; a white frame means its doors are open; the arrow shows which way it is going. ▲ and ▼ by a door: how "
        "many people are waiting for that elevator, going up and going down; floors next to each other share one "
        "count. White line at the left: someone on that floor has just called. Red flash: someone was left behind by a "
        "full elevator; if their new call is given another elevator, a red arrow points to it; their count turns red "
        "until they get on."
    )


def test_compare_on_a_file_or_one_pattern_gives_one_set_and_many_seeds_write_no_page(tmp_path):
    requests = tmp_path / "requests.csv"
    requests.write_text(BRIEF_SAMPLE)
    _, page = compare_page(tmp_path, str(requests))
    [only] = page_data(page)["sets"]
    assert only["label"] is None
    assert only["title"] == f"Requests: {requests} (3 elevators, 60 floors, capacity 10)"
    assert len(only["runs"]) == 3

    _, page = compare_page(tmp_path, "--pattern", "evening", "--passengers", "10", "--duration", "50")
    assert [s["label"] for s in page_data(page)["sets"]] == ["Evening"]

    page.unlink()
    stdout, page = compare_page(tmp_path, "--seeds", "2", "--passengers", "10", "--duration", "50")
    assert not page.exists()
    assert "Animation:" not in stdout


def test_both_pages_go_to_the_output_folder_by_default(tmp_path):
    requests = tmp_path / "requests.csv"
    requests.write_text(BRIEF_SAMPLE)
    for command, page in (("run", "animation.html"), ("compare", "compare.html")):
        done = subprocess.run(
            [sys.executable, "-m", "elevator", command, str(requests)],
            cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(ROOT)}, capture_output=True, text=True, check=True,
        )
        assert f"Animation:     {Path('output', page)}" in done.stdout
        assert (tmp_path / "output" / page).exists()


def test_each_step_lists_the_floors_where_someone_made_their_first_call(tmp_path):
    _, page = run_page(tmp_path, BRIEF_SAMPLE)
    steps = only_run(page_data(page))["steps"]
    assert steps[0]["calls"] == [1]  # passenger1 and passenger2 both call at floor 1: one mark
    assert steps[10]["calls"] == [20]  # passenger3
    assert [s for s, picture in enumerate(steps) if picture["calls"]] == [0, 10]

    # Ben, passed at floor 3 by the full elevator at step 4, calls again there: no mark (owner's choice).
    _, page = run_page(tmp_path, "time,id,source,dest\n0,anna,1,5\n0,ben,3,6\n", "--elevators", "1", "--capacity", "1")
    steps = only_run(page_data(page))["steps"]
    assert steps[0]["calls"] == [1, 3]
    assert ["ben", "ben called again at floor 3, given E1"] in steps[4]["events"]
    assert steps[4]["calls"] == []


def test_every_building_of_a_set_lights_the_same_floors_at_the_same_steps(tmp_path):
    _, page = compare_page(tmp_path, "--pattern", "evening")  # Nearest Car leaves people behind here
    [evening] = page_data(page)["sets"]
    runs = evening["runs"]

    assert any("left behind" in line for run in runs for picture in run["steps"] for _, line in picture["events"])
    shortest = min(len(run["steps"]) for run in runs)
    for step in range(shortest):
        assert runs[0]["steps"][step]["calls"] == runs[1]["steps"][step]["calls"] == runs[2]["steps"][step]["calls"]


def test_the_waiting_charts_of_a_set_share_the_largest_number_waiting_in_any_of_its_buildings(tmp_path):
    _, page = compare_page(tmp_path)  # morning, evening, lunchtime: 300 people over 1,800 steps, seed 1
    sets = page_data(page)["sets"]
    assert [s["waiting_peak"] for s in sets] == [21, 21, 19]  # each set its own scale, not the page's
    lunchtime = sets[2]

    # Most waiting at once: 12 (Lowest Added Time), 18 (Nearest Car), 19 (Round Robin); at most 10 ride at once.
    assert [max(picture["counters"][0] for picture in run["steps"]) for run in lunchtime["runs"]] == [12, 18, 19]
    assert lunchtime["waiting_peak"] == 19


def test_each_run_holds_every_passengers_trip_for_the_follow_box(tmp_path):
    # [origin, destination, [[step called, elevator index], ...], step boarded, step arrived]
    _, page = run_page(tmp_path, BRIEF_SAMPLE)
    trips = only_run(page_data(page))["trips"]
    assert trips["passenger3"] == [20, 1, [[10, 2]], 30, 50]  # given E3 at step 10, on at 30, off at 50
    assert set(trips) == {"passenger1", "passenger2", "passenger3"}

    # Ben is left behind once at floor 1 at step 1 (see the left-behind test above), boards at 11, gets off at 3
    # at 14; the number of calls made again is the length of his call list minus one.
    _, page = run_page(tmp_path, "time,id,source,dest\n0,anna,1,5\n0,ben,1,3\n", "--elevators", "1", "--capacity", "1")
    assert only_run(page_data(page))["trips"]["ben"] == [1, 3, [[0, 0], [1, 0]], 11, 14]

    # Cara is left behind by E1 at step 1 and calls again, given E2 (see the left-behind count test above); E2,
    # full with Ben, pulls away at step 2 and leaves her behind too (B10), so her next call goes to E1.
    _, page = run_page(
        tmp_path, "time,id,source,dest\n0,anna,1,5\n0,ben,1,6\n0,cara,1,7\n",
        "--elevators", "2", "--capacity", "1", "--scheduler", "round-robin",
    )
    cara = only_run(page_data(page))["trips"]["cara"]
    assert cara[:3] == [1, 7, [[0, 0], [1, 1], [2, 0]]]


def test_the_follow_line_uses_the_approved_wording_for_each_part_of_the_trip(tmp_path):
    _, page = run_page(tmp_path, BRIEF_SAMPLE)

    # Filled in on the page, e.g. "p193: called at 398, got on E2 at 412, riding to floor 40".
    assert {key: page_data(page)["words"]["follow"][key] for key in ("before", "waiting", "riding", "arrived")} == {
        "before": "{p}: calls at step {called} from floor {origin}, going to floor {destination}",
        "waiting": "{p}: called at {called} from floor {origin}, waiting for {elevator}",
        "riding": "{p}: called at {called}, got on {elevator} at {boarded}, riding to floor {destination}",
        "arrived": "{p}: called at {called}, got on {elevator} at {boarded}, got off at floor {destination} at "
        "{arrived}. Waited {wait}, total {total}",
    }


def test_each_step_lists_where_someone_was_left_behind_by_a_full_elevator(tmp_path):
    # Anna and Ben at floor 1, one elevator of one place: Ben is left behind at its stop at step 1.
    _, page = run_page(tmp_path, "time,id,source,dest\n0,anna,1,5\n0,ben,1,3\n", "--elevators", "1", "--capacity", "1")
    steps = only_run(page_data(page))["steps"]
    assert steps[1]["left"] == [[0, 1, 0]]  # [elevator index, floor, index of the elevator the new call is given]
    assert [s for s, picture in enumerate(steps) if picture["left"]] == [1]

    # The owner's case: evening, Nearest Car. E2 passes floor 20 full at step 836 and leaves p130 behind; his
    # new call is given E1, so the arrow runs from E2's door to E1's.
    _, page = compare_page(tmp_path, "--pattern", "evening")
    nearest = page_data(page)["sets"][0]["runs"][1]
    assert nearest["scheduler"] == "Nearest Car"
    assert nearest["steps"][836]["left"] == [[1, 20, 0]]
    assert nearest["steps"][836]["elevators"][1][1] == 10  # still full: p130 did not get on


# ---------- the sky lobby page (#68) ----------

def test_compare_can_show_chosen_schedulers_only_and_its_legend_counts_the_buildings(tmp_path):
    # #117: the published passed-over page. #211 (Fred, 16 Dec: "show Lowest Added Time without overbooking compared to
    # Lowest Added Time wiht overbooking"): the same rule with the no-overbooking check switched off, then on.
    stdout, page = compare_page(tmp_path, str(ROOT / "examples" / "jenny-passed-over.csv"), "--elevators", "2", "--floors",
                                "10", "--capacity", "4", "--schedulers", "lowest-added-time-overbooking,lowest-added-time")
    data = page_data(page)
    [page_set] = data["sets"]
    assert [run["scheduler"] for run in page_set["runs"]] == ["Lowest Added Time, overbooking allowed", "Lowest Added Time"]
    assert data["legend"].startswith("The two buildings get exactly the same people, calling at the same moments. Square:")
    assert stdout.split("\n")[2].startswith("lowest-added-time-overbooking") and stdout.split("\n")[3].startswith("lowest-added-time ")
    site = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")  # published at /passed-over/ (E15)
    assert ("compare examples/jenny-passed-over.csv --elevators 2 --floors 10 --capacity 4 --schedulers "
            "lowest-added-time-overbooking,lowest-added-time --out-dir build-site/passed-over") in site
    assert "cp build-site/passed-over/compare.html _site/passed-over/index.html" in site
    # A weight goes to both Lowest Added Time rows, and both names say so (C5; #211 review).
    stdout, _ = compare_page(tmp_path / "weighted", str(ROOT / "examples" / "jenny-passed-over.csv"), "--elevators", "2", "--floors",
                             "10", "--capacity", "4", "--weight", "2", "--schedulers", "lowest-added-time-overbooking,lowest-added-time")
    assert stdout.split("\n")[2].startswith("lowest-added-time-overbooking (weight 2)")
    assert stdout.split("\n")[3].startswith("lowest-added-time (weight 2)")


def test_compare_refuses_an_unknown_or_repeated_scheduler_fewer_than_two_or_with_a_sky_lobby_or_many_seeds(tmp_path):
    for options in (["--schedulers", "round-robin,fastest"], ["--schedulers", "round-robin"],
                    ["--schedulers", "round-robin,round-robin"], ["--schedulers", "round-robin, nearest-car"],
                    ["--schedulers", "round-robin,nearest-car", "--sky-lobby", "30", "--elevators", "6"],
                    ["--schedulers", "round-robin,nearest-car", "--seeds", "2"]):
        done = subprocess.run([sys.executable, "-m", "elevator", "compare", *options, "--out-dir", str(tmp_path)],
                              cwd=ROOT, capture_output=True, text=True)
        assert done.returncode == 2 and "--schedulers" in done.stderr, options


def sky_lobby_page(tmp_path, *args):
    out = tmp_path / "out"
    done = subprocess.run(
        [sys.executable, "-m", "elevator", "compare", "--sky-lobby", "30", *args, "--out-dir", str(out)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    return done.stdout, out / "sky-lobby.html"


def test_compare_with_a_sky_lobby_writes_its_own_page_with_the_building_without_and_with_it(tmp_path):
    stdout, page = sky_lobby_page(tmp_path, "--elevators", "6", "--passengers", "20", "--duration", "200")

    assert f"Animation:     {page}" in stdout
    assert not (tmp_path / "out" / "compare.html").exists()
    data = page_data(page)
    assert [s["label"] for s in data["sets"]] == ["Morning", "Evening", "Lunchtime"]
    assert data["sets"][0]["title"] == (
        "Traffic: morning, 20 passengers over 200 time steps, seed 1 (6 elevators, 60 floors, capacity 10)"
    )
    for page_set in data["sets"]:
        plain, lobby = page_set["runs"]
        assert [plain["scheduler"], lobby["scheduler"]] == ["Every elevator stops at every floor", "Sky lobby at floor 30"]
        assert first_calls(plain) == first_calls(lobby) and len(first_calls(plain)) == 20  # the same people
        # Only the sky lobby building says which floors each shaft serves, what kind it is, and where it changes.
        assert "spans" not in plain and "kinds" not in plain and "sky_lobby" not in plain
        assert lobby["spans"] == [[1, 30], [1, 30], [1, 29], [1, 29], [30, 60], [30, 60]]  # low: 1 to 29 (#81)
        assert lobby["kinds"] == ["express", "express", "low", "low", "high", "high"]
        assert lobby["sky_lobby"] == 30
    assert data["legend"].startswith(
        "The two buildings get exactly the same people, calling at the same moments, and both use Lowest Added Time. "
        "In the building with the sky "
        "lobby, express elevators stop only at floors 1 and 30, low elevators at floors 1 to 29 and high elevators at "
        "floors 30 to 60; low and high elevators never meet, so a trip between their floors takes a low elevator to "
        "floor 1, an express to floor 30 and a high elevator from there, or the same the other way. Square: an elevator,"
    )
    table = stdout.split("\n")[1:4]  # under the first title: header, then a row per building
    assert table[0].split()[:3] == ["building", "avg", "wait"]
    assert table[1].startswith("Every elevator stops at every floor") and table[2].startswith("Sky lobby at floor 30")


def test_someone_changing_gets_off_waits_at_the_next_door_and_shows_as_one_event_line(tmp_path):
    # Anna, 1 -> 45, sky lobby at 30, 3 elevators (E1 express, E2 low, E3 high, which waits at 30): E1 takes her
    # up, she gets off at 30 at step 31 and is given E3, which boards her at 32 and lets her off at 45 at 48.
    requests = tmp_path / "requests.csv"
    requests.write_text("time,id,source,dest\n0,anna,1,45\n")
    _, page = sky_lobby_page(tmp_path, str(requests))
    [page_set] = page_data(page)["sets"]
    steps = page_set["runs"][1]["steps"]

    at_change = steps[31]
    assert at_change["elevators"][0][:3] == [30, 0, 1]  # E1 at 30, nobody inside, doors open
    assert at_change["waiting"] == [[2, 30, 1, 0, 0]]  # counted at E3's door at floor 30, going up
    assert at_change["counters"] == [1, 0, 0, 1.0]  # waiting 1, in elevators 0, arrived 0
    assert at_change["events"] == [["anna", "anna got off E1 at floor 30 to change, given E3"]]
    assert steps[32]["events"] == [["anna", "anna got on E3 at floor 30"]]
    assert steps[32]["counters"] == [0, 1, 0, 2.0]  # her wait at the sky lobby is added when she gets on again (G4)
    assert steps[48]["counters"] == [0, 0, 1, 2.0]


def test_a_trip_with_a_change_holds_both_rides_and_the_follow_box_has_a_line_for_each_part(tmp_path):
    requests = tmp_path / "requests.csv"
    requests.write_text("time,id,source,dest\n0,anna,1,45\n0,ben,1,12\n")
    _, page = sky_lobby_page(tmp_path, str(requests))
    data = page_data(page)
    plain, lobby = data["sets"][0]["runs"]

    # [origin, destination, calls, boarded, arrived], then for someone who changes their rides: [[elevator index,
    # step on, step off, floor off], ...]. Anna: E1 from 1 at 1 to 30 at 31, given E3, on at 32, at 45 at 48.
    assert lobby["trips"]["anna"] == [1, 45, [[0, 0], [31, 2]], 1, 48, [[0, 1, 31, 30], [2, 32, 48, 45]]]
    assert len(lobby["trips"]["ben"]) == 5 and len(plain["trips"]["anna"]) == 5  # one ride: as before

    # Filled in on the page, e.g. "p211: got off E1 at floor 30 at 1321, waiting for E5" (#68, #81).
    follow = data["words"]["follow"]
    keys = ("riding_to_change", "waiting_to_change", "riding_middle", "riding_on", "arrived_after_change",
            "arrived_after_two_changes")
    assert {key: follow[key] for key in keys} == {
        "riding_to_change": "{p}: called at {called}, got on {first} at {boarded}, riding to floor {floor} to change",
        "waiting_to_change": "{p}: got off {last} at floor {floor} at {changed}, waiting for {elevator}",
        "riding_middle": "{p}: got on {elevator} at floor {start} at {on}, riding to floor {floor} to change",
        "riding_on": "{p}: got on {elevator} at floor {start} at {on}, riding to floor {destination}",
        "arrived_after_change": "{p}: called at {called}, got on {first} at {boarded}, changed to {elevator} at floor "
        "{floor}, got off at floor {destination} at {arrived}. Waited {wait}, total {total}",
        "arrived_after_two_changes": "{p}: called at {called}, got on {first} at {boarded}, changed to {second} at "
        "floor {floor} and to {elevator} at floor {floor2}, got off at floor {destination} at {arrived}. Waited "
        "{wait}, total {total}",
    }


@pytest.mark.slow
def test_only_the_default_comparison_links_to_the_sky_lobby_page(tmp_path):
    # The site publishes `compare` with its defaults; the sky lobby page runs the same traffic (E11, E13).
    _, page = compare_page(tmp_path)
    assert page_data(page)["note"] == {
        "before": "The same people in a 6-elevator building under Lowest Added Time, with and without ",
        "link": "a sky lobby",
        "after": ".",
        "href": "https://freddubar.github.io/elevator-simulation/sky-lobby/",
    }
    for other in (["--pattern", "evening"], ["--elevators", "4"], ["--seed", "2"], ["--weight", "2"]):
        _, page = compare_page(tmp_path, *other)
        assert page_data(page)["note"] is None, other


def test_a_sky_lobby_page_is_refused_with_many_seeds_or_a_building_that_cannot_have_one(tmp_path):
    for args, message in (
        (["--seeds", "2"], "--sky-lobby writes a page for one traffic per pattern: leave out --seeds"),
        (["--elevators", "2"], "a sky lobby needs at least 3 elevators and a floor from 3 to one below the top"),
        (["--floors", "30"], "a sky lobby needs at least 3 elevators and a floor from 3 to one below the top"),
    ):
        done = subprocess.run(
            [sys.executable, "-m", "elevator", "compare", "--sky-lobby", "30", *args, "--out-dir", str(tmp_path)],
            cwd=ROOT, capture_output=True, text=True,
        )
        assert done.returncode == 2 and message in done.stderr, args
        assert not (tmp_path / "sky-lobby.html").exists()


def test_the_average_wait_so_far_counts_the_wait_at_the_sky_lobby_and_ends_on_the_summarys_average(tmp_path):
    # Wait includes the time at the sky lobby (G4), so the counter's last value is the comparison table's avg wait.
    from elevator.schedulers import LowestAddedTime
    from elevator.simulation import Config, simulate
    from elevator.traffic import generate

    _, page = sky_lobby_page(tmp_path, "--elevators", "6", "--pattern", "morning", "--passengers", "60", "--duration", "300")
    [morning] = page_data(page)["sets"]
    rows = generate("morning", 60, 60, 300, 1)
    for run, building in zip(morning["runs"], (Config(elevators=6), Config(elevators=6, sky_lobby=30))):
        expected = simulate(rows, building, LowestAddedTime()).summary.wait_average
        assert run["steps"][-1]["counters"][3] == round(expected, 1), run["scheduler"]

    # Anna (1 -> 45 alone): on at 1 (waited 1), off at 31 to change, on again at 32 (1 more): 2 once she is on E3.
    requests = tmp_path / "requests.csv"
    requests.write_text("time,id,source,dest\n0,anna,1,45\n")
    _, page = sky_lobby_page(tmp_path, str(requests))
    steps = page_data(page)["sets"][0]["runs"][1]["steps"]
    assert [steps[s]["counters"][3] for s in (1, 31, 32, 48)] == [1.0, 1.0, 2.0, 2.0]


def test_the_sky_lobby_page_never_links_to_itself_and_names_the_elevators_reaching_it_from_floor_1_express(tmp_path):
    _, page = sky_lobby_page(tmp_path)  # default traffic and building, like the page the front page links from
    assert page_data(page)["note"] is None

    # With the sky lobby at floor 3 express (floors 1 and 3) and low (1 and 2) both stop at two floors: the express
    # elevators are the ones that reach the sky lobby from floor 1 (E13).
    out = tmp_path / "low"
    subprocess.run(
        [sys.executable, "-m", "elevator", "compare", "--sky-lobby", "3", "--elevators", "6", "--passengers", "20",
         "--duration", "100", "--pattern", "morning", "--out-dir", str(out)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    lobby = page_data(out / "sky-lobby.html")["sets"][0]["runs"][1]
    assert lobby["kinds"] == ["express", "express", "low", "low", "high", "high"]
    assert lobby["spans"] == [[1, 3]] * 2 + [[1, 2]] * 2 + [[3, 60]] * 2


def test_someone_left_behind_after_changing_at_floor_1_shows_as_left_behind_and_called_again(tmp_path):
    # Capacity 1, 4 elevators (E1 express, E2-E3 low, E4 high). Anna (E2) and Ben (E3) go 10 -> 45: both get off at
    # floor 1 at step 20 and are given E1, which takes Anna at 21 and leaves Ben behind; he calls again, gets on when
    # E1 is back at 81, and changes again at 30 (#81).
    requests = tmp_path / "requests.csv"
    requests.write_text("time,id,source,dest\n0,anna,10,45\n0,ben,10,45\n")
    _, page = sky_lobby_page(tmp_path, str(requests), "--capacity", "1", "--elevators", "4")
    steps = page_data(page)["sets"][0]["runs"][1]["steps"]

    assert steps[20]["events"] == [
        ["anna", "anna got off E2 at floor 1 to change, given E1"],
        ["ben", "ben got off E3 at floor 1 to change, given E1"],
    ]
    assert steps[21]["events"] == [
        ["anna", "anna got on E1 at floor 1"],
        ["ben", "ben left behind at floor 1: E1 was full"],
        ["ben", "ben called again at floor 1, given E1"],
    ]
    assert steps[21]["left"] == [[0, 1, 0]] and steps[21]["waiting"] == [[0, 1, 1, 0, 1]]
    assert steps[111]["events"] == [["ben", "ben got off E1 at floor 30 to change, given E4"]]
    assert steps[111]["waiting"] == [[3, 30, 1, 0, 0]]  # waiting for E4: his mark went when he got on E1 (E12)
    # Average wait so far: both waited 10 at floor 10; then Anna 1 at floor 1 (21) and 1 at 30 (52); Ben 61 at
    # floor 1 (81) and 16 at 30 (127), every wait added (G4): (10 + 10 + 1 + 1 + 61 + 16) / 2 = 49.5.
    assert [steps[s]["counters"] for s in (21, 52, 81, 127)] == [
        [1, 1, 0, 10.5], [1, 1, 0, 11.0], [0, 1, 1, 41.5], [0, 1, 1, 49.5],
    ]


@pytest.mark.parametrize("options", [[], ["--sky-lobby", "30", "--elevators", "6"]], ids=["front page", "sky lobby page"])
def test_every_buildings_last_counters_agree_with_its_summary(tmp_path, options):
    # Always true: by its last step a building shows everyone arrived and the summary's average wait (E5, G4).
    # On #68 a counter that left out the wait at the sky lobby ended on 16.8 against the table's 26.26.
    from elevator.simulation import Config, simulate
    from elevator.schedulers import scheduler_named
    from elevator.traffic import generate

    out = tmp_path / "out"
    subprocess.run([sys.executable, "-m", "elevator", "compare", *options, "--out-dir", str(out)],
                   cwd=ROOT, capture_output=True, text=True, check=True)
    page = out / ("sky-lobby.html" if options else "compare.html")
    buildings = (
        [(Config(elevators=6), "lowest-added-time"), (Config(elevators=6, sky_lobby=30), "lowest-added-time")]
        if options else [(Config(), name) for name in ("lowest-added-time", "nearest-car", "round-robin")]
    )
    for page_set, pattern in zip(page_data(page)["sets"], ("morning", "evening", "lunchtime")):
        rows = generate(pattern, 300, 60, 1800, 1)
        for run, (building, name) in zip(page_set["runs"], buildings):
            summary = simulate(rows, building, scheduler_named(name)).summary
            waiting, riding, arrived, average_wait = run["steps"][-1]["counters"]
            assert (waiting, riding, arrived) == (0, 0, summary.passengers), (pattern, run["scheduler"])
            assert average_wait == round(summary.wait_average, 1), (pattern, run["scheduler"])


def test_a_buildings_heading_capitalises_the_schedulers_name_with_its_settings_too():
    # Fred, 2026-12-13 (#157): the scheduler names "should always be shown with the first letter in Capital".
    from elevator_tools.animation import scheduler_title

    assert scheduler_title("lowest-added-time (weight 2)") == "Lowest Added Time (weight 2)"
    assert scheduler_title("nearest-car") == "Nearest Car"
    assert scheduler_title("every-elevator-stops-at-every-floor") == "Every elevator stops at every floor"
