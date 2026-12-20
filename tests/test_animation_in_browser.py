"""The animation page in Chrome, for what only the browser does: playing, the speed a link sets, following one person,
the room version for the slides (E16); what the page draws at one step (each crowd's count and its colour, the call
marks, the frame of the person followed, where the red arrow ends, no line across a building); where the room version
writes the sky lobby's name and its elevators' kinds; and the interview slides, whose blocks may not overlap.

The page is written through the command line, then opened in headless Chrome, which prints the page as it
stands after a few seconds of play. Skipped where no Chrome is installed (GitHub's test machines have one).
"""

import html as html_lib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WEIGHTS = ("0", "0.25", "0.5", "1", "2", "4", "8")  # the fairness weight experiment (README 4.3), on slide 8
CHROME = next(
    (
        path
        for path in (
            shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser"),
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        )
        if path and Path(path).exists()
    ),
    None,
)
# Skipped on a machine without Chrome, but never on GitHub (CI is set there): a missing Chrome fails instead.
pytestmark = [pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome is not installed"),
              pytest.mark.browser]


@pytest.fixture(scope="module")
def evening_page(tmp_path_factory):
    out = tmp_path_factory.mktemp("pages")
    subprocess.run(
        [sys.executable, "-m", "elevator", "compare", "--pattern", "evening", "--out-dir", str(out)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    return out / "compare.html"


def open_in_chrome(page: Path, query: str = "", seconds: int = 3, window: str = "1440,900") -> tuple[str, str]:
    """The page as Chrome shows it after `seconds` of virtual time, and Chrome's log (page errors land there)."""
    assert CHROME, "Chrome is missing on this test machine"
    done = subprocess.run(
        [
            CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--enable-logging=stderr", "--v=0",
            f"--window-size={window}", f"--virtual-time-budget={seconds * 1000}", "--dump-dom", page.as_uri() + query,
        ],
        capture_output=True, text=True, timeout=60,
    )
    return done.stdout, done.stderr


def toolbar_height(tmp_path: Path) -> int:
    """How much of the window height headless Chrome takes for its own toolbar: a page of H needs a window of H plus this."""
    probe = tmp_path / "probe.html"
    probe.write_text("<body><script>document.body.dataset.inner = innerHeight;</script></body>")
    return 720 - int(re.search(r'data-inner="(\d+)"', open_in_chrome(probe, window="1280,720")[0]).group(1))


def texts(dom: str, css_class: str) -> list[str]:
    return re.findall(rf'<div class="{css_class}">([^<]*)</div>', dom)


def clock(dom: str) -> str:
    found = re.search(r'id="clock">([^<]*)<', dom)
    assert found, "the page shows no clock: it did not load"
    return found.group(1)


def test_the_follow_line_tells_each_part_of_a_trip_in_the_approved_wording(evening_page):
    # p102 under Nearest Car (the second building): calls at 606, left behind by a full E3 at 634, rides E1.
    lines = {}
    for step in (600, 640, 650, 660):
        dom, log = open_in_chrome(evening_page, f"?t={step}&follow=p102")
        assert "Uncaught" not in log
        assert clock(dom) == f"Time {step} / 1975"
        lines[step] = texts(dom, "follow-line")[1]
    assert lines == {
        600: "p102: calls at step 606 from floor 7, going to floor 1",
        640: "p102: called at 606 from floor 7, waiting for E1",
        650: "p102: called at 606, got on E1 at 647, riding to floor 1",
        660: "p102: called at 606, got on E1 at 647, got off at floor 1 at 654. Waited 41, total 48",
    }


def test_the_page_plays_when_opened_and_survives_any_follow_text(evening_page):
    dom, log = open_in_chrome(evening_page)
    assert "Uncaught" not in log
    assert int(re.match(r"Time (\d+) /", clock(dom)).group(1)) > 0  # the clock has moved on its own

    # Names every JavaScript object carries are not passengers: the page keeps going and follows nobody.
    dom, log = open_in_chrome(evening_page, "?t=640&follow=constructor")
    assert "Uncaught" not in log
    assert clock(dom) == "Time 640 / 1975"
    assert set(texts(dom, "follow-line")) == {""}  # one empty line per building


@pytest.fixture(scope="module")
def sky_lobby_page(tmp_path_factory):
    # Anna, 1 -> 45, changes at the sky lobby: E1 (express) to 30, off at 31 and given E3 (high), on at 32, off at 48.
    out = tmp_path_factory.mktemp("sky")
    requests = out / "requests.csv"
    requests.write_text("time,id,source,dest\n0,anna,1,45\n0,ben,1,12\n")
    subprocess.run(
        [sys.executable, "-m", "elevator", "compare", str(requests), "--sky-lobby", "30", "--out-dir", str(out)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    return out / "sky-lobby.html"


def test_following_someone_who_changes_tells_both_rides_in_the_approved_wording(sky_lobby_page):
    lines = {}
    for step in (10, 31, 40, 48):
        dom, log = open_in_chrome(sky_lobby_page, f"?t={step}&follow=anna")
        assert "Uncaught" not in log
        assert clock(dom).startswith(f"Time {step} /")
        lines[step] = texts(dom, "follow-line")[1]  # the building with the sky lobby
    assert lines == {
        10: "anna: called at 0, got on E1 at 1, riding to floor 30 to change",
        31: "anna: got off E1 at floor 30 at 31, waiting for E3",
        40: "anna: got on E3 at floor 30 at 32, riding to floor 45",
        48: "anna: called at 0, got on E1 at 1, changed to E3 at floor 30, got off at floor 45 at 48. Waited 2, total 48",
    }


def test_the_default_comparison_links_to_the_sky_lobby_page_under_its_legend(tmp_path):
    subprocess.run([sys.executable, "-m", "elevator", "compare", "--out-dir", str(tmp_path)],
                   cwd=ROOT, capture_output=True, text=True, check=True)
    dom, log = open_in_chrome(tmp_path / "compare.html", "?t=5")
    assert "Uncaught" not in log
    assert ('<p class="note" id="note">The same people in a 6-elevator building under Lowest Added Time, with and without '
            '<a href="https://freddubar.github.io/elevator-simulation/sky-lobby/">a sky lobby</a>.</p>') in dom


def test_following_someone_who_changes_twice_tells_every_ride_in_the_approved_wording(tmp_path):
    # p211, 28 -> 35 (#81): low E2 down to 1 (on at 28, off at 56), express E1 to 30 (57 to 87), high E3 to 35 (88 to
    # 94). Waits: 28 + 1 + 1.
    requests = tmp_path / "requests.csv"
    requests.write_text("time,id,source,dest\n0,p211,28,35\n")
    subprocess.run(
        [sys.executable, "-m", "elevator", "compare", str(requests), "--sky-lobby", "30", "--out-dir", str(tmp_path)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    lines = {}
    for step in (30, 56, 60, 87, 90, 94):
        dom, log = open_in_chrome(tmp_path / "sky-lobby.html", f"?t={step}&follow=p211")
        assert "Uncaught" not in log
        lines[step] = texts(dom, "follow-line")[1]  # the building with the sky lobby
    assert lines == {
        30: "p211: called at 0, got on E2 at 28, riding to floor 1 to change",
        56: "p211: got off E2 at floor 1 at 56, waiting for E1",
        60: "p211: got on E1 at floor 1 at 57, riding to floor 30 to change",
        87: "p211: got off E1 at floor 30 at 87, waiting for E3",
        90: "p211: got on E3 at floor 30 at 88, riding to floor 35",
        94: "p211: called at 0, got on E2 at 28, changed to E1 at floor 1 and to E3 at floor 30, got off at floor 35 "
            "at 94. Waited 30, total 94",
    }


ROOM_START = 0  # the room version opens at the start of the morning (E16)


DRAWN = """<script>
  // What the page draws at the step it opened on, by building: each crowd's label (E2) and its colour (E12) and its left
  // and right ends, each call mark (E9), each frame (E10), where each dashed red line starts and ends (E12), how many
  // lines run across more than half the building (E7: none), and how many elevators have the open doors' frame (E3).
  const drawn = buildings.map(() => ({ labels: [], ends: [], marks: [], frames: [], dashes: [], across: 0, doors: 0 })), at = canvas => buildings.findIndex(b => b.canvas === canvas);
  const proto = CanvasRenderingContext2D.prototype, text = proto.fillText, rect = proto.fillRect, move = proto.moveTo, line = proto.lineTo;
  const round = proto.roundRect, stroke = proto.stroke;
  let from = [0, 0];
  proto.fillText = function (words, x) {
    if (/^[\u25b2\u25bc]/.test(words)) {
      drawn[at(this.canvas)].labels.push([words, this.fillStyle]);
      drawn[at(this.canvas)].ends.push([x - this.measureText(words).width, x]);  // drawn aligned right
    }
    return text.apply(this, arguments);
  };
  proto.roundRect = function (x, y, w, h) { drawn[at(this.canvas)].frames.push([x, x + w]); return round.apply(this, arguments); };
  proto.fillRect = function () { if (this.fillStyle.startsWith("rgba(255, 255, 255")) drawn[at(this.canvas)].marks.push(this.fillStyle); return rect.apply(this, arguments); };
  proto.moveTo = function (x, y) { from = [x, y]; return move.apply(this, arguments); };
  proto.lineTo = function (x, y) {
    if (Math.abs(y - from[1]) < 0.5 && Math.abs(x - from[0]) > this.canvas.clientWidth / 2) drawn[at(this.canvas)].across++;
    if (this.getLineDash().length && String(this.strokeStyle).startsWith("rgba(255, 92, 92")) drawn[at(this.canvas)].dashes.push([from[0], x]);
    from = [x, y]; return line.apply(this, arguments);
  };
  proto.stroke = function () { if (this.strokeStyle === "rgba(255, 255, 255, 0.8)") drawn[at(this.canvas)].doors++; return stroke.apply(this, arguments); };
  for (const b of buildings) draw(b, t);
  proto.stroke = stroke; proto.fillText = text; proto.fillRect = rect; proto.moveTo = move; proto.lineTo = line; proto.roundRect = round;
  document.body.dataset.drawn = JSON.stringify(drawn);
</script></body>"""


# Jenny's example as the site publishes it at /passed-over/ (E15)
JENNY = [str(ROOT / "examples" / "jenny-passed-over.csv"), "--elevators", "2", "--floors", "10", "--capacity", "4", "--schedulers",
       "lowest-added-time-overbooking,lowest-added-time"]  # as the site publishes it at /passed-over/ (E15)


def drawn_at(tmp_path, step: int, *compare: str, query: str = "") -> list[dict]:
    subprocess.run([sys.executable, "-m", "elevator", "compare", *compare, "--out-dir", str(tmp_path)],
                   cwd=ROOT, capture_output=True, text=True, check=True)
    page = tmp_path / "drawn.html"
    page.write_text((tmp_path / "compare.html").read_text(encoding="utf-8").replace("</body>", DRAWN))
    dom, log = open_in_chrome(page, f"?t={step}{query}", seconds=1)
    assert "Uncaught" not in log
    return json.loads(html_lib.unescape(re.search(r'data-drawn="([^"]*)"', dom).group(1)))


def test_a_floor_shows_one_call_mark_as_bright_as_its_newest_call(tmp_path):
    # Morning, step 140: in the last second of play (32 steps) people called from floor 1 at steps 110, 115, 116, 122,
    # 124, 131, 136 and 140, and from floor 35 at 116. One mark each, faded by the newest call: floor 1's from step 140
    # (1 step of 32: 0.97), floor 35's from 116 (25 of 32: 0.22) (E9; it was a growing ring per call, #193).
    for building in drawn_at(tmp_path, 140, "--pattern", "morning"):
        assert sorted(building["marks"], reverse=True) == ["rgba(255, 255, 255, 0.97)", "rgba(255, 255, 255, 0.22)"]


def test_crowds_of_one_elevator_on_floors_next_to_each_other_share_one_label_with_their_total(tmp_path):
    # Evening, step 900, floors 5 to 7 pixels apart: Lowest Added Time's E1 has one person going down at floor 53, one at
    # 51 and one at 50. Two of them are closer than a line of text: "▼2", the sum of two crowds of 1, and the third "▼1".
    # Nearest Car's E1 has one person going up and one down at floor 14: "▲1 ▼1" (E2).
    lowest, nearest, _ = drawn_at(tmp_path, 900, "--pattern", "evening")
    assert sorted(words for words, _ in lowest["labels"][:2]) == ["▼1", "▼2"]
    assert "▲1 ▼1" in [words for words, _ in nearest["labels"]]


def test_a_count_is_red_while_someone_in_it_has_been_left_behind(tmp_path):
    # Jenny's page, step 15: with overbooking allowed, E1 passed Jenny full at floor 6 at step 7; the second group, calling at
    # 12, waits at floor 1, 4 for each elevator, none of them left behind (#211). Fred, #201: "B: the count in red" (E12).
    overbooking, _ = drawn_at(tmp_path, 15, *JENNY)
    assert overbooking["labels"] == [["▲1", "#ff5c5c"], ["▲4", "#e8edf5"], ["▲4", "#e8edf5"]]


def test_a_shared_count_is_red_when_anyone_in_it_has_been_left_behind(tmp_path):
    # One elevator of one place, 60 floors: Ann (floor 51) gets on at step 51, so E1 passes Ben at floor 50 full and leaves
    # him behind at step 53; Cal calls at floor 51 at step 60. At step 62 they wait on floors next to each other, both
    # going down: one label, "▼2", red because Ben is in it, though Cal, written first, was never left behind (E2, E12).
    requests = tmp_path / "requests.csv"
    requests.write_text("time,id,source,dest\n0,ann,51,1\n0,ben,50,1\n60,cal,51,1\n")
    first, _ = drawn_at(tmp_path, 62, str(requests), "--elevators", "1", "--capacity", "1", "--schedulers",
                        "round-robin,lowest-added-time")
    assert first["labels"] == [["▼2", "#ff5c5c"]]


def test_the_person_followed_has_a_white_frame_around_the_count_they_are_in_even_when_shared(tmp_path):
    # The same three as above, following Ben at step 62: his count is shared with Cal's, written first; the one frame goes
    # around it (E10).
    requests = tmp_path / "requests.csv"
    requests.write_text("time,id,source,dest\n0,ann,51,1\n0,ben,50,1\n60,cal,51,1\n")
    first, _ = drawn_at(tmp_path, 62, str(requests), "--elevators", "1", "--capacity", "1", "--schedulers",
                        "round-robin,lowest-added-time", query="&follow=ben")
    [(start, end)], [(frame_start, frame_end)] = first["ends"], first["frames"]
    assert frame_start < start and end < frame_end


def test_the_red_arrow_ends_at_the_near_end_of_the_count_it_points_to(tmp_path):
    # Jenny's case under Round Robin: at step 7 E1 passes her full and her new call is given E2, to the right; at step 27 E2
    # passes her and she is given E1, to the left. The dashed line stops short of her count's near end (E12). (The published
    # page shows Lowest Added Time with overbooking allowed and with no overbooking, #211, where her new call stays with E1.)
    round_robin = [*JENNY[:-1], "round-robin,lowest-added-time"]
    def jenny(building):  # her count is the red one: she has just been left behind
        [(start, end)] = [ends for (_, colour), ends in zip(building["labels"], building["ends"]) if colour == "#ff5c5c"]
        [(_, dash_end)] = building["dashes"]
        return start, end, dash_end

    start, _, dash_end = jenny(drawn_at(tmp_path, 7, *round_robin)[0])
    assert start - 20 < dash_end < start
    _, end, dash_end = jenny(drawn_at(tmp_path, 27, *round_robin)[0])
    assert end < dash_end < end + 20


def test_the_room_version_leaves_out_the_open_doors_frame_when_a_step_is_too_short_to_see_it(tmp_path):
    # Fred, 16 Dec: "The simulation on 5.3 is too fast and there is some blinking": the frame lasts the one step of a stop,
    # so slide 5's three buildings popped about 20 of them a second. At step 1 of Jenny's page both elevators' doors are open (E3).
    for query, doors in (("&room&pace=10", 0), ("&room&pace=4", 2), ("&room&pace=2", 2), ("&pace=10", 2), ("", 2)):
        assert [building["doors"] for building in drawn_at(tmp_path, 1, *JENNY, query=query)] == [doors, doors], query


def test_no_line_runs_across_a_building(tmp_path):
    # Fred, #201: "remove the horizontal line everywhere": the floor numbers stay, with no line across the building (E7).
    for building in drawn_at(tmp_path, 140, "--pattern", "morning"):
        assert building["across"] == 0


def test_the_room_version_shows_three_buildings_and_their_averages_frozen_and_a_click_plays_the_whole_morning(tmp_path):
    # Fred, 15 Dec (#182): "super super clear", "very tight"; "You press play": it opens frozen, and a click plays it.
    # #187: "B: whole morning + chart": all three rules, the whole morning in about a minute, each one's average wait as a line.
    subprocess.run([sys.executable, "-m", "elevator", "compare", "--pattern", "morning", "--out-dir", str(tmp_path)],
                   cwd=ROOT, capture_output=True, text=True, check=True)
    page = tmp_path / "compare.html"
    dom, log = open_in_chrome(page, f"?room&t={ROOM_START}")
    assert "Uncaught" not in log and '<body class="room">' in dom
    assert "Uncaught" not in open_in_chrome(page, f"?room&t={ROOM_START}", window="600,120")[1]  # a window too short to draw in
    assert clock(dom).startswith(f"Time {ROOM_START} / ")
    assert re.findall(r"<h2[^>]*>([^<]*)</h2>", dom) == ["Lowest Added Time", "Nearest Car", "Round Robin"]
    assert len(set(re.findall(r'<h2 style="color: (rgb\([^)]*\));">', dom))) == 3  # each name in its line's colour in the race
    last = int(re.search(r"/ (\d+)", clock(dom)).group(1))
    dom, _ = open_in_chrome(page, f"?room&t={last}")  # the end of the morning: the chart's labels are the buildings' averages
    averages = re.findall(r"<span>Average wait so far<b>([\d.]+)</b></span>", dom)
    assert len(averages) == 3 and re.search(r'<canvas id="room-chart"[^>]*aria-label="Average wait so far: ' + ", ".join(
        f"{name} {value}" for name, value in zip(["Lowest Added Time", "Nearest Car", "Round Robin"], averages)) + '"', dom)
    # The chart as drawn: its title; a line per building in the colour of its name; the labels in the same colours, a line
    # apart; and each colour on the canvas (E16).
    drawn = tmp_path / "drawn.html"
    drawn.write_text(page.read_text(encoding="utf-8").replace("</body>", """<script>
      const layout = roomChartLayout(lastStep, 1200, 120), names = [...document.querySelectorAll("h2")];
      const hex = c => "#" + c.match(/\\d+/g).map(n => Number(n).toString(16).padStart(2, "0")).join("");
      const pixels = document.getElementById("room-chart").getContext("2d").getImageData(0, 0, 1200, 120).data;
      const painted = (colour, from, to) => { const [r, g, b] = colour.match(/[0-9a-f]{2}/g).map(h => parseInt(h, 16)); let n = 0;
        for (let i = 0; i < pixels.length; i += 4) { const x = (i / 4) % 1200;
          if (x >= from && x < to && pixels[i] === r && pixels[i + 1] === g && pixels[i + 2] === b) n++; } return n; };
      document.body.dataset.drawn = JSON.stringify({ title: layout.title,
        lines: layout.lines.map(l => [l.name, l.colour, l.points.length]), labels: layout.labels.map(l => [l.colour, l.y]),
        names: names.map(h => [h.textContent, hex(getComputedStyle(h).color)]),
        lines_painted: layout.lines.map(l => painted(l.colour, 0, 900)), labels_painted: layout.lines.map(l => painted(l.colour, 950, 1200)) });
    </script></body>"""))
    dom, _ = open_in_chrome(drawn, f"?room&t={last}", window="1248,900")
    got = json.loads(html_lib.unescape(re.search(r'data-drawn="([^"]*)"', dom).group(1)))
    assert got["title"] == "Average wait so far this morning, in time steps"
    assert [[name, colour] for name, colour, _ in got["lines"]] == got["names"] and all(n > 100 for _, _, n in got["lines"])
    assert sorted(colour for colour, _ in got["labels"]) == sorted(colour for _, colour in got["names"])
    # The labels a line apart and inside the chart at every moment, the start included, where all three averages are near 0.
    places = tmp_path / "places.html"
    places.write_text(page.read_text(encoding="utf-8").replace("</body>", """<script>
      document.body.dataset.places = JSON.stringify([20, 40, 100, 400, lastStep].map(s => roomChartLayout(s, 1200, 120).labels.map(l => l.y)));
    </script></body>"""))
    for ys in json.loads(html_lib.unescape(re.search(r'data-places="([^"]*)"', open_in_chrome(places, "?room")[0]).group(1))):
        ys = sorted(ys)
        assert all(b - a >= 22 for a, b in zip(ys, ys[1:])) and all(18 < y <= 118 for y in ys), ys
    # On a slide-sized window, once people have boarded, every count stays on one line and the chart stays in the window.
    fits = tmp_path / "fits.html"
    fits.write_text(page.read_text(encoding="utf-8").replace("</body>", """<script>
      document.body.dataset.fits = String(document.documentElement.scrollHeight <= innerHeight &&
        [...document.querySelectorAll(".counters span")].every(c => c.getClientRects().length <= 1 && c.offsetHeight < 50));
    </script></body>"""))
    for window in ("1126,530", "1024,500", "900,560", "1800,820"):
        assert 'data-fits="true"' in open_in_chrome(fits, "?room&t=400", window=window)[0], window
    # Hidden while it plays on, then shown again: the chart is drawn for the moment shown, not left on an old one.
    again = tmp_path / "again.html"
    again.write_text(page.read_text(encoding="utf-8").replace("</body>", """<script>
      const chart = document.getElementById("room-chart");
      chart.style.display = "none"; chart.style.width = "600px"; t = 300; render(); t = lastStep; render();
      chart.style.display = ""; render();
      document.body.dataset.again = String(chart.width === Math.round(chart.clientWidth * devicePixelRatio));
    </script></body>"""))
    assert 'data-again="true"' in open_in_chrome(again, "?room")[0]
    # Another page in the room version: its buildings take the colours in turn, and each label fits in the chart.
    subprocess.run([sys.executable, "-m", "elevator", "compare", "--pattern", "morning", "--sky-lobby", "30", "--elevators", "6",
                    "--out-dir", str(tmp_path / "sky")], cwd=ROOT, capture_output=True, text=True, check=True)
    sky = tmp_path / "sky" / "fits.html"
    sky.write_text((tmp_path / "sky" / "sky-lobby.html").read_text(encoding="utf-8").replace("</body>", """<script>
      const layout = roomChartLayout(lastStep, 1200, 120);
      document.body.dataset.sky = JSON.stringify({ colours: layout.lines.map(l => l.colour),
        fit: layout.labels.every(l => l.x + measure.measureText(l.text).width <= 1200) });
    </script></body>"""))
    other = json.loads(html_lib.unescape(re.search(r'data-sky="([^"]*)"', open_in_chrome(sky, "?room")[0]).group(1)))
    assert other == {"colours": ["#4fd1c5", "#e5c07b"], "fit": True}, other
    # Following someone (#191, Jenny's slide): each building's count and the chart are how long they have waited; at the
    # end, README 1.3's waits; and the floor numbers of a short building thin out so none crowds another.
    subprocess.run([sys.executable, "-m", "elevator", "compare", "examples/jenny-passed-over.csv", "--elevators", "2", "--floors", "10",
                    "--capacity", "4", "--schedulers", "lowest-added-time-overbooking,lowest-added-time", "--out-dir", str(tmp_path / "jenny")],
                   cwd=ROOT, capture_output=True, text=True, check=True)
    jenny = tmp_path / "jenny" / "compare.html"
    dom, log = open_in_chrome(jenny, "?room&follow=Jenny&t=0")
    end = int(re.search(r"/ (\d+)", clock(dom)).group(1))
    dom, log = open_in_chrome(jenny, f"?room&follow=Jenny&t={end}")
    assert "Uncaught" not in log
    assert re.findall(r"<span>Jenny has waited<b>([\d,]+)</b></span>", dom) == ["1,015", "26"]
    assert 'aria-label="Jenny has waited: Lowest Added Time, overbooking allowed 1,015, Lowest Added Time 26"' in dom
    assert re.search(r'<canvas id="room-chart"[^>]*aria-label="Jenny has waited:', dom)
    titled = jenny.with_name("titled.html")  # the chart's title while following (E16)
    titled.write_text(jenny.read_text(encoding="utf-8").replace("</body>", "<script>document.body.dataset.title = roomChartLayout(lastStep, 1000, 100).title;</script></body>"))
    assert 'data-title="Jenny has waited, in time steps"' in open_in_chrome(titled, "?room&follow=Jenny")[0]
    # #211: the rule with overbooking allowed is drawn in Round Robin's grey, beside Lowest Added Time's teal (E15, E16).
    coloured = jenny.with_name("coloured.html")
    coloured.write_text(jenny.read_text(encoding="utf-8").replace("</body>", "<script>document.body.dataset.colours = "
                        "roomChartLayout(lastStep, 1000, 100).lines.map(l => l.colour).join(' ');</script></body>"))
    assert 'data-colours="#9aa6b8 #4fd1c5"' in open_in_chrome(coloured, "?room&follow=Jenny")[0]
    normal, _ = open_in_chrome(jenny, f"?follow=Jenny&t={end}")  # following on the normal page keeps its four counters
    assert re.findall(r"<span>(Waiting|In elevators|Arrived|Average wait so far)<b>", normal) == ["Waiting", "In elevators", "Arrived", "Average wait so far"] * 2
    # The room version's elevators fit their floors: a short building's squares no taller than a few floors (#191).
    fit = jenny.with_name("fit.html")
    fit.write_text(jenny.read_text(encoding="utf-8").replace("</body>", "<script>document.body.dataset.fit = JSON.stringify(carSize(8, 120));</script></body>"))
    half, floor = json.loads(html_lib.unescape(re.search(r'data-fit="([^"]*)"', open_in_chrome(fit, "?room")[0]).group(1)))
    assert 2 * half <= 2.5 * floor, (half, floor)
    # Someone who changes at the sky lobby: every wait added (G4), as the follow line on the normal page says.
    sky_page = tmp_path / "sky" / "sky-lobby.html"
    last = int(re.search(r"/ (\d+)", clock(open_in_chrome(sky_page, "?t=0")[0])).group(1))
    changer = next(p for p in ("p211", "p150", "p042", "p099") if "changed to" in "".join(texts(open_in_chrome(sky_page, f"?t={last}&follow={p}")[0], "follow-line")))
    waited = re.findall(r"Waited (\d+)", "".join(texts(open_in_chrome(sky_page, f"?t={last}&follow={changer}")[0], "follow-line")))
    dom, _ = open_in_chrome(sky_page, f"?room&follow={changer}&t={last}")
    assert re.findall(rf"<span>{changer} has waited<b>([\d,]+)</b></span>", dom) == waited, (changer, waited)
    labels = jenny.with_name("labels.html")
    labels.write_text(jenny.read_text(encoding="utf-8").replace("</body>", """<script>
      document.body.dataset.labels = JSON.stringify([8, 14, 22, 60].map(fh => floorLabels(10, fh)));
    </script></body>"""))
    spaced = json.loads(html_lib.unescape(re.search(r'data-labels="([^"]*)"', open_in_chrome(labels, "?room")[0]).group(1)))
    assert spaced[3] == list(range(1, 11)) and spaced[0][0] == 1  # every floor when there is room; floor 1 always
    assert spaced[2] == list(range(1, 11))  # 22 px a floor: every number fits (#191 review)
    assert all((b - a) * fh >= 11 * 1.8 for fh, floors in zip((8, 14, 22, 60), spaced) for a, b in zip(floors, floors[1:])), spaced
    assert all(n > 50 for n in got["lines_painted"]), got["lines_painted"]  # each line is on the canvas, in its colour
    assert all(n > 20 for n in got["labels_painted"]), got["labels_painted"]  # and its label, at the line's end
    looks = tmp_path / "looks.html"  # what the room sees, written where the printed page shows it
    looks.write_text(page.read_text(encoding="utf-8").replace("</body>", """<script>
      const seen = el => getComputedStyle(el).display !== "none";
      document.body.dataset.shown = ["header", ".events", ".follow-line", ".chart"].filter(s => seen(document.querySelector(s))).join(" ");
      document.body.dataset.counts = [...document.querySelector(".counters").children].filter(seen).map(c => c.firstChild.textContent).join("|");
      document.body.dataset.scale = getComputedStyle(document.body).getPropertyValue("--scale").trim();
      document.body.dataset.tall = String(document.querySelector(".building canvas").clientHeight > innerHeight / 2);
      document.body.dataset.chart = String(seen(document.getElementById("room-chart")));
    </script></body>"""))
    dom, _ = open_in_chrome(looks, f"?room&t={ROOM_START}")
    assert 'data-shown=""' in dom  # no header (switch, title, legend, controls), events, follow line or waiting chart
    assert 'data-counts="Waiting|Average wait so far"' in dom and 'data-scale="1.8"' in dom and 'data-tall="true"' in dom
    assert 'data-chart="true"' in dom and 'data-chart="false"' in open_in_chrome(looks)[0]  # the chart only in the room version
    # Inside the slides, a key pressed in it goes to the slides (it keeps no keys of its own), as a message to the page around it.
    framed = tmp_path / "framed.html"
    framed.write_text(page.read_text(encoding="utf-8").replace("</body>", "<script>dispatchEvent(new KeyboardEvent('keydown', "
                                                              "{ key: 'ArrowRight' }));</script></body>"))
    around = tmp_path / "around.html"
    around.write_text(f'<body><iframe src="{framed.name}?room&t={ROOM_START}"></iframe><script>addEventListener("message", '
                      'e => { document.body.dataset.key = e.data.slideKey; });</script></body>')
    dom, _ = open_in_chrome(around)
    assert 'data-key="ArrowRight"' in dom
    clicked = tmp_path / "clicked.html"  # a click, then the speed it plays at, written where the printed page shows it
    clicked.write_text(page.read_text(encoding="utf-8").replace("</body>", "<script>document.body.click(); "
                       "document.body.dataset.speed = document.getElementById('speed').value;</script></body>"))
    dom, _ = open_in_chrome(clicked, f"?room&t={ROOM_START}", seconds=3)
    assert re.search(r'id="play">⏸ Pause<', dom)  # playing (headless Chrome hardly moves the clock on)
    assert 'data-speed="1"' in dom  # the usual speed (E6): the whole morning in about a minute


def test_a_pace_in_the_link_sets_the_time_steps_played_each_second_and_none_keeps_the_usual_minute(tmp_path):
    # Fred, 16 Dec (#195): Jenny's case played too fast on slide 8 ("not pleasant to follow"); he chose 2 time steps a second.
    subprocess.run([sys.executable, "-m", "elevator", "compare", "examples/jenny-passed-over.csv", "--elevators", "2", "--floors", "10",
                    "--capacity", "4", "--schedulers", "lowest-added-time-overbooking,lowest-added-time", "--out-dir", str(tmp_path)],
                   cwd=ROOT, capture_output=True, text=True, check=True)
    page = tmp_path / "paced.html"  # the steps played each second, written where the printed page shows it
    page.write_text((tmp_path / "compare.html").read_text(encoding="utf-8").replace(
        "</body>", "<script>document.body.dataset.pace = stepsPerSecond();</script></body>"))
    assert 'data-pace="2"' in open_in_chrome(page, "?room&follow=Jenny&pace=2&t=0")[0]
    for query in ("?room&follow=Jenny&t=0", "?room&pace=nonsense&t=0"):  # no pace, or one that is not a number: the usual minute
        dom, log = open_in_chrome(page, query)
        last = int(re.search(r"/ (\d+)", clock(dom)).group(1))  # about 1,030 steps (E6)
        assert float(re.search(r'data-pace="([\d.]+)"', dom).group(1)) == last / 60 and "Uncaught" not in log, query



def test_the_room_version_names_the_sky_lobby_and_each_kind_of_elevator_in_large_type_clear_of_the_elevators(tmp_path):
    # The sky lobby slide (16 Dec): "Sky lobby" was written across the last elevator's shaft, and "express", "low" and "high" in the
    # normal page's 10 pixels. Each word the page draws for them: its type size, its left and right ends and its height.
    subprocess.run([sys.executable, "-m", "elevator", "compare", "--sky-lobby", "30", "--pattern", "morning", "--out-dir", str(tmp_path)],
                   cwd=ROOT, capture_output=True, text=True, check=True)
    page = tmp_path / "words.html"
    page.write_text((tmp_path / "sky-lobby.html").read_text(encoding="utf-8").replace("</body>", """<script>
      const words = {}, names = [], starts = [], proto = CanvasRenderingContext2D.prototype, text = proto.fillText, move = proto.moveTo;
      proto.moveTo = function (x, y) { starts.push([x, y]); return move.apply(this, arguments); };
      proto.fillText = function (word, x, y) {
        const wide = this.measureText(word).width, from = this.textAlign === "center" ? x - wide / 2 : x - wide;
        if (/^(Sky lobby|express|low|high|E\\d)$/.test(word)) words[word] = { size: parseFloat(this.font.match(/([\\d.]+)px/)[1]), from, to: from + wide, y, x };
        if (word === "E1" || ((word === 60 || word === 1) && this.textAlign === "right")) names.push(Math.round(y));  // not the people in an elevator
        return text.apply(this, arguments);
      };
      for (const b of buildings) { starts.length = 0; draw(b, t); }  // the building with the sky lobby last: its words stay
      const tip = Math.min(...starts.filter(([x]) => x === words.E1.x).map(([, y]) => y));  // the highest point drawn on E1's shaft
      document.body.dataset.words = JSON.stringify({ ...words, tip, levels: [names.slice(0, names.length / 2), names.slice(names.length / 2)] });
    </script></body>"""), encoding="utf-8")

    def words(query, window):
        dom, log = open_in_chrome(page, query, window=window)
        assert "Uncaught" not in log
        return json.loads(html_lib.unescape(re.search(r'data-words="([^"]*)"', dom).group(1)))

    for window in ("790,560", "1190,900"):  # the slide's animation at 1280x720 and at 1920x1080
        room = words("?room&t=103.99", window)  # E1 about to reach the sky lobby, its arrow up (it gets there at step 104)
        assert all(room[word]["size"] == 18 for word in ("Sky lobby", "express", "low", "high")), room  # 1.8 times the normal page's 10
        e1, e2, e3 = (room[name]["x"] for name in ("E1", "E2", "E3"))
        # Over the express and low elevators, which never go above the sky lobby, and short of the high one's waiting people.
        assert e1 - 30 < room["Sky lobby"]["from"] and room["Sky lobby"]["to"] < e2 + 30 < e3 - 30, (window, room)
        assert room["Sky lobby"]["y"] + 4 <= room["tip"] < room["Sky lobby"]["y"] + 30, (window, room)  # above the arrow, "y" and all, and near it
        assert room["express"]["to"] < room["low"]["from"] and room["low"]["to"] < room["high"]["from"], (window, room)
        assert room["express"]["y"] - room["E1"]["y"] >= 18, room  # a full line under its name
        assert len(room["levels"][0]) == 3 and room["levels"][0] == room["levels"][1], room["levels"]  # floors 1 and 60 and E1's name level in both buildings
    normal = words("?t=0", "1440,900")  # the normal page keeps its own places and sizes
    assert all(normal[word]["size"] == 10 for word in ("Sky lobby", "express", "low", "high")) and normal["Sky lobby"]["to"] > normal["E3"]["x"], normal
    assert normal["high"]["y"] - normal["E3"]["y"] == 14, normal


ROOM_SLIDES = {  # each slide's live animation, as the site publishes it (.github/workflows/pages.yml)
    "5.3": (["--pattern", "morning"], "?room&t=0"),
    "10": (["examples/jenny-passed-over.csv", "--elevators", "2", "--floors", "10", "--capacity", "4", "--schedulers",
           "lowest-added-time-overbooking,lowest-added-time"], "?room&follow=Jenny&t=0"),
    "15": (["--sky-lobby", "30", "--pattern", "morning"], "?room&pace=10&t=0"),
}


def test_each_live_animation_on_a_slide_gives_its_buildings_room_at_the_rooms_size(tmp_path):
    # Retro of #211 (Fred chose "2. Test the animation's room on slides"): from #191 to #211 slide 8's buildings were 147
    # pixels tall at 1280x720, floors 1, 5 and 10 numbered, and the room could not see the elevator pass Jenny; no test
    # measured it. The slides at a 1280x720 page give each animation its box; the page at that size, each building's height.
    toolbar = toolbar_height(tmp_path)
    slides = tmp_path / "slides.html"
    slides.write_text((ROOT / "site" / "slides" / "index.html").read_text(encoding="utf-8").replace("</body>", "<script>"
                      "setTimeout(() => { const r = document.querySelector('.shown iframe').getBoundingClientRect(); "
                      "document.body.dataset.box = Math.round(r.width) + ' ' + Math.round(r.height); }, 2000);</script></body>"))
    for slide, (compare, query) in ROOM_SLIDES.items():
        width, height = re.search(r'data-box="(\d+) (\d+)"', open_in_chrome(slides, f"#{slide}", window=f"1280,{720 + toolbar}")[0]).groups()
        out = tmp_path / slide
        subprocess.run([sys.executable, "-m", "elevator", "compare", *compare, "--out-dir", str(out)],
                       cwd=ROOT, capture_output=True, text=True, check=True)
        page = out / "measured.html"
        written = out / ("sky-lobby.html" if "--sky-lobby" in compare else "compare.html")
        page.write_text(written.read_text(encoding="utf-8").replace("</body>", "<script>setTimeout(() => { "
                        "document.body.dataset.heights = [...document.querySelectorAll('.building canvas')].map(c => c.clientHeight)"
                        ".filter(h => h > 0).join(' '); }, 2000);</script></body>"))
        dom, _ = open_in_chrome(page, query, window=f"{width},{int(height) + toolbar}")
        heights = [int(h) for h in re.search(r'data-heights="([^"]*)"', dom).group(1).split()]
        assert len(heights) == len(re.findall(r"<h2[^>]*>", dom)) and min(heights) >= 200, (slide, heights)

def test_only_the_jenny_slide_plays_its_buildings_one_at_a_time_and_the_sky_lobby_slide_shows_both_and_its_chart(tmp_path):
    # Fred, 20 Dec: slide 15 showed the building without a sky lobby only, never the one with it. Slide 10's one-at-a-time code
    # hid the second building and the chart on every slide with a live animation. It reaches into the page only when both come
    # from one site (GitHub Pages), so the slides and the page are served here from one folder, as the site publishes them.
    import http.server, threading
    site = tmp_path / "site"
    shutil.copytree(ROOT / "site" / "slides", site / "slides")
    built = tmp_path / "built"
    subprocess.run([sys.executable, "-m", "elevator", "compare", "--pattern", "morning", "--sky-lobby", "30", "--out-dir", str(built)],
                   cwd=ROOT, capture_output=True, text=True, check=True)
    (site / "sky-lobby-3").mkdir()
    (site / "sky-lobby-3" / "index.html").write_text((built / "sky-lobby.html").read_text(encoding="utf-8"), encoding="utf-8")
    slides = site / "slides" / "index.html"
    slides.write_text(slides.read_text(encoding="utf-8").replace("</body>", "<script>setTimeout(() => { "
                      "const page = document.querySelector('.shown iframe').contentDocument; "
                      "document.body.dataset.seen = [...page.querySelectorAll('.building h2, #room-chart')].filter(e => "
                      "getComputedStyle(e).visibility !== 'hidden').map(e => e.textContent || e.id).join('|'); }, 2500);</script></body>"),
                      encoding="utf-8")
    handler = lambda *a: http.server.SimpleHTTPRequestHandler(*a, directory=str(site))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.RequestHandlerClass.log_message = lambda *a: None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--window-size=1440,900",
                               "--virtual-time-budget=4000", "--dump-dom", f"http://127.0.0.1:{server.server_address[1]}/slides/#15"],
                              capture_output=True, text=True, timeout=60)
    finally:
        server.shutdown()
    seen = re.search(r'data-seen="([^"]*)"', done.stdout).group(1).split("|")
    assert seen == ["Every elevator stops at every floor", "Sky lobby at floor 30", "room-chart"], seen


def test_the_watch_it_slide_loads_the_room_page_frozen_and_only_when_shown_and_takes_its_keys(tmp_path):
    # Fred, 15 Dec: the two simpler rules on Cara's example, one at a time, then the live morning on the third right arrow.
    for step, shown in ((0, []), (1, ["1"]), (2, ["1", "2"]), (3, ["1", "2", "3"])):
        dom, _ = open_in_chrome(ROOT / "site" / "slides" / "index.html", f"#5.{step}")
        slide = re.search(r'<section class="[^"]*shown[^"]*"[^>]*>(.*?)</section>', dom, re.S).group(1)
        on = {n for attrs, n in re.findall(r'<\w+ ([^>]*data-step="(\d)"[^>]*)>', slide) if re.search(r'class="[^"]*\bon\b', attrs)}
        assert sorted(on) == shown, step
        assert re.findall(r'<iframe [^>]*\ssrc="([^"]*)"', dom) == ([f"../room/?room&amp;pace=10&amp;t={ROOM_START}"] if step == 3 else []), step
    dom, _ = open_in_chrome(ROOT / "site" / "slides" / "index.html", "#4")
    assert re.findall(r'<iframe [^>]*\ssrc="([^"]*)"', dom) == []
    # Reached the usual way, from step 0, it loads only once it shows: loaded hidden, it would have no height to draw in.
    pressed = tmp_path / "pressed.html"
    pressed.write_text((ROOT / "site" / "slides" / "index.html").read_text(encoding="utf-8").replace(
        "</body>", "<script>document.body.dataset.before = document.querySelector('.shown iframe').getAttribute('src'); "
                   "forward(); forward(); forward();</script></body>"))
    dom, _ = open_in_chrome(pressed, "#5")
    assert 'data-before=""' not in dom and "data-before" in dom  # not loaded at step 0 (getAttribute gives null)
    assert re.findall(r'<iframe [^>]*\ssrc="([^"]*)"', dom) == [f"../room/?room&amp;pace=10&amp;t={ROOM_START}"]
    # A key pressed in the animation, once clicked, comes to the slides as a message: the right arrow still moves on.
    page = tmp_path / "slides.html"
    page.write_text((ROOT / "site" / "slides" / "index.html").read_text(encoding="utf-8").replace(
        "</body>", '<script>postMessage({ slideKey: "ArrowRight" }, "*");</script></body>'))
    dom, _ = open_in_chrome(page, "#5.3")
    assert re.search(r'id="count">6 / 17<', dom)
    looks = tmp_path / "looks.html"  # on the third step the example gives way to the live morning
    looks.write_text((ROOT / "site" / "slides" / "index.html").read_text(encoding="utf-8").replace("</body>", "<script>"
                     "document.body.dataset.example = getComputedStyle(document.querySelector('.shown .before-live')).display;</script></body>"))
    assert 'data-example="none"' in open_in_chrome(looks, "#5.3")[0] and 'data-example="flex"' in open_in_chrome(looks, "#5.2")[0]


def test_the_scheduler_slide_shows_its_steps_one_at_a_time():
    # "#3.S" opens slide 3 at step S: 1 tries Cara in E1, 2 tries her in E2, 3 shows the choice, E2.
    shown, plays = {}, {}
    for step in (0, 1, 2, 3):
        dom, log = open_in_chrome(ROOT / "site" / "slides" / "index.html", f"#3.{step}")
        assert "Uncaught" not in log
        assert re.search(r'id="count">3 / 17<', dom)
        slide = re.search(r'<section class="[^"]*shown[^"]*"[^>]*>(.*?)</section>', dom, re.S).group(1)
        shown[step] = re.findall(r'<p data-step="(\d)" class="[^"]*\bon\b', slide)
        plays[step] = re.search(r'<svg[^>]*class="diagram ([^"]*)"', slide).group(1)
    assert shown == {0: [], 1: ["1"], 2: ["1", "2"], 3: ["1", "2", "3"]}
    assert plays == {0: "try-none", 1: "try-e1", 2: "try-e2", 3: "chosen"}


def test_no_two_blocks_of_a_slide_overlap_in_a_chrome_window_that_is_not_full_screen(tmp_path):
    # #228: full screen the slides looked right; in a Chrome window with its tabs and address bar, the first backup slide's last
    # lines ran into the line above (1280x649 of page), and slides 10 and 11 ran under the page buttons (1920x950). At every step
    # of every slide: no two blocks with the same parent are drawn over each other, none ends below the page (a drawing's empty
    # margin left out), and no text is under the buttons.
    page = tmp_path / "slides.html"
    page.write_text((ROOT / "site" / "slides" / "index.html").read_text(encoding="utf-8").replace("</body>", """<script>
        const box = e => e.getBoundingClientRect(), overlaps = new Set();
        const drawn = e => {
          const parts = [e, ...e.querySelectorAll("*")].filter(c => c.tagName !== "svg").map(box).filter(b => b.width && b.height);
          return { left: Math.min(...parts.map(b => b.left)), right: Math.max(...parts.map(b => b.right)),
                   top: Math.min(...parts.map(b => b.top)), bottom: Math.max(...parts.map(b => b.bottom)) };
        };
        slides.forEach((slide, n) => {
          for (let s = 0; s <= stepsOf(n); s++) {
            show(n, s);
            for (const parent of [slide, ...slide.querySelectorAll("div, figure")]) {
              const blocks = [...parent.children].filter(e => box(e).height).map(drawn);
              const over = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1;
              if (blocks.some((a, i) => a.bottom > innerHeight || blocks.slice(i + 1).some(b => over(a, b)))) overlaps.add(`${n + 1}.${s}`);
            }
            const nav = box(document.querySelector("nav")), texts = document.createTreeWalker(slide, NodeFilter.SHOW_TEXT), line = document.createRange();
            while (texts.nextNode()) {
              line.selectNodeContents(texts.currentNode);
              if ([...line.getClientRects()].some(r => r.right > nav.left && r.left < nav.right && r.bottom > nav.top + 1 && r.top < nav.bottom)) overlaps.add(`${n + 1}.${s}`);
            }
          }
        });
        document.body.dataset.checked = `${innerWidth}x${innerHeight}: ${slides.length} slides, overlaps on: ${[...overlaps].join(" ")}`;
        </script></body>"""))
    toolbar = toolbar_height(tmp_path)
    for width, height in ((1280, 649), (1920, 950)):
        for deck, count in (("", 17), ("?backup", 1)):
            dom, log = open_in_chrome(page, deck, window=f"{width},{height + toolbar}")
            assert "Uncaught" not in log and f'data-checked="{width}x{height}: {count} slides, overlaps on: "' in dom, re.findall(r'data-checked="[^"]*"', dom)


def test_the_backup_slides_show_only_at_their_own_address():
    # E17: "/slides/?backup" opens the backup deck alone, counted apart; the main deck ends at its last slide, however far one asks.
    title = r'<section class="[^"]*shown[^"]*"[^>]*>.*?<h[12]>([^<]*)</h[12]>'
    for link, name, count, tab in (("?backup", "Could an optimizer do better? Not when one person calls.", "1 / 1", "Elevator simulation: backup slides"),
                                   ("#99", "Questions?", "17 / 17", "Elevator simulation: slides")):
        dom, log = open_in_chrome(ROOT / "site" / "slides" / "index.html", link)
        assert "Uncaught" not in log and re.findall(title, dom, re.S) == [name], link
        assert f'id="count">{count}<' in dom and f"<title>{tab}</title>" in dom, link
        assert '<body class="first">' not in dom, link  # the logo in the corner, as on every slide but the first of the story


def test_the_logo_is_large_on_the_first_slide_and_in_the_corner_after_and_the_deck_plays_through(tmp_path):
    dom, _ = open_in_chrome(ROOT / "site" / "slides" / "index.html", "#1")
    assert re.search(r'<body class="first">', dom) and 'class="logo"' in dom
    dom, _ = open_in_chrome(ROOT / "site" / "slides" / "index.html", "#2")
    assert '<body class="first">' not in dom and '<svg class="corner"' in dom
    # The deck as it is given: from slide 1 to the last, one right arrow at a time, with the room version beside it as
    # the site publishes it. Opening a slide by its link missed one break: reached by arrow, the live morning loaded
    # hidden and stopped drawing (#182, found only by the independent review).
    site = tmp_path / "site"
    subprocess.run([sys.executable, "-m", "elevator", "compare", "--pattern", "morning", "--schedulers",
                    "lowest-added-time,nearest-car", "--out-dir", str(site / "room")], cwd=ROOT, capture_output=True, text=True, check=True)
    (site / "room" / "compare.html").rename(site / "room" / "index.html")
    (site / "slides").mkdir()
    subprocess.run([sys.executable, "-m", "elevator", "compare", "examples/jenny-passed-over.csv", "--elevators", "2", "--floors", "10",
                    "--capacity", "4", "--schedulers", "lowest-added-time-overbooking,lowest-added-time", "--out-dir", str(site / "passed-over")],
                   cwd=ROOT, capture_output=True, text=True, check=True)
    (site / "passed-over" / "compare.html").rename(site / "passed-over" / "index.html")
    subprocess.run([sys.executable, "-m", "elevator", "compare", "--sky-lobby", "30", "--pattern", "morning", "--out-dir",
                    str(site / "sky-lobby-3")], cwd=ROOT, capture_output=True, text=True, check=True)
    (site / "sky-lobby-3" / "sky-lobby.html").rename(site / "sky-lobby-3" / "index.html")
    (site / "slides" / "index.html").write_text((ROOT / "site" / "slides" / "index.html").read_text(encoding="utf-8").replace(
        "../room/?", "../room/index.html?").replace("../passed-over/?", "../passed-over/index.html?").replace(
        "../sky-lobby-3/?", "../sky-lobby-3/index.html?").replace(  # a file link names the page
        "</body>", "<script>const walk = setInterval(() => { if (current === slides.length - 1 && step === stepsOf(current)) "
                   "{ clearInterval(walk); document.body.dataset.walked = 'yes'; } else forward(); }, 400);</script></body>"))
    dom, log = open_in_chrome(site / "slides" / "index.html", "#1", seconds=30)
    assert 'data-walked="yes"' in dom and "Uncaught" not in log, re.findall(r"Uncaught[^\n]*", log)
    # Slide 8 draws the weight experiment (#189): per chart a line and 7 points per rush, a higher figure drawn higher, and its notes.
    dom, _ = open_in_chrome(ROOT / "site" / "slides" / "index.html", "#8")
    weight_charts = re.search(r'<div class="line-charts".*?</div>', dom, re.S).group(0)  # the weight slide's two, not slide 9's
    charts = re.findall(r'<svg data-measure="([^"]+)".*?</svg>', weight_charts, re.S)
    assert charts == ["average total", "p95"]
    for measure, chart in zip(charts, re.findall(r'<svg data-measure="[^"]+".*?</svg>', weight_charts, re.S)):
        assert chart.count("<polyline") == 3, measure
        points = [(float(cy), float(v)) for cy, v in re.findall(r'<circle cx="[\d.]+" cy="([\d.]+)" r="6"[^>]*><title>[^<]*: ([\d.]+)</title>', chart)]
        assert len(points) == 21 and all(a > b for a, va in points for b, vb in points if va < vb), measure
        assert re.findall(r'<text class="note"[^>]*>([^<]*)</text>', chart), measure
        # Each point in its place: a weight's points share one x, left to right in the weights' order; the dashed line at 1.
        at = {}  # (pattern, weight): (cx, cy)
        for cx, cy, pattern, weight in re.findall(r'<circle cx="([\d.]+)" cy="([\d.]+)" r="6"[^>]*><title>(\w+), weight ([\d.]+): ', chart):
            at[pattern, weight] = (float(cx), float(cy))
        xs = [at["Morning", w][0] for w in WEIGHTS]
        assert xs == sorted(xs) and all(at[p, w][0] == at["Morning", w][0] for p in ("Evening", "Lunchtime") for w in WEIGHTS)
        assert float(re.search(r'<line class="default" x1="([\d.]+)"', chart).group(1)) == at["Morning", "1"][0], measure
        lines = dict(re.findall(r'<polyline[^>]*stroke="(#[0-9a-f]{6})"[^>]*data-series="(\w+)"', chart)[i][::-1] for i in range(3))
        notes = json.loads(html_lib.unescape(re.search(rf'<svg data-measure="{measure}"[^>]*data-notes="([^"]*)"', dom).group(1)))
        for note in notes:  # a band spans its weights; a ring sits on its point, in its rush's colour
            if note["kind"] == "band":
                x0, width = (float(v) for v in re.search(rf'<rect class="band" x="([\d.]+)" y="[\d.]+" width="([\d.]+)"[^>]*data-text="{note["text"]}"', chart).groups())
                assert x0 < at["Morning", note["from"]][0] and x0 + width > at["Morning", note["to"]][0], note
                assert all(x0 < at["Morning", w][0] < x0 + width for w in WEIGHTS[WEIGHTS.index(note["from"]):WEIGHTS.index(note["to"]) + 1])
                assert not any(x0 < at["Morning", w][0] < x0 + width for w in WEIGHTS if w not in WEIGHTS[WEIGHTS.index(note["from"]):WEIGHTS.index(note["to"]) + 1])
            else:
                ring = re.search(rf'<circle class="ring" cx="([\d.]+)" cy="([\d.]+)"[^>]*stroke="(#[0-9a-f]{{6}})"[^>]*data-text="{note["text"]}"', chart)
                assert (float(ring.group(1)), float(ring.group(2))) == at[note["series"], note["x"]], note
                assert ring.group(3) == lines[note["series"]], note
                # its rush's dot is the one on top at that spot, and its words sit above every point, clear of the data
                on_top = re.findall(rf'<circle cx="{re.escape(ring.group(1))}" cy="([\d.]+)" r="6" fill="(#[0-9a-f]{{6}})"', chart)
                assert on_top[-1] == (ring.group(2), lines[note["series"]]), note
                words = float(re.search(rf'<text class="note" x="[\d.]+" y="([\d.]+)"[^>]*>{re.escape(note["text"])}</text>', chart).group(1))
                assert words < min(cy for _, cy in at.values()) - 12, note
    # Slide 9 draws README 4.5's breaking point the same way (#241): a line per rule in its colour (E16), 6 points each, a higher
    # figure drawn higher, the ring on Nearest Car's breaking point, and a handful of values on the left.
    dom, _ = open_in_chrome(ROOT / "site" / "slides" / "index.html", "#9")
    chart = re.search(r'<svg data-measure="p95" data-x="[^"]*".*?</svg>', dom, re.S).group(0)
    assert dict(re.findall(r'<polyline[^>]*stroke="(#[0-9a-f]{6})"[^>]*data-series="([\w ]+)"', chart)) == {
        "#4fd1c5": "Lowest Added Time", "#e5c07b": "Nearest Car", "#9aa6b8": "Round Robin"}
    at = {(name, int(n)): (float(cx), float(cy)) for cx, cy, name, n in
          re.findall(r'<circle cx="([\d.]+)" cy="([\d.]+)" r="6"[^>]*><title>([\w ]+), (\d+) people: [\d.]+</title>', chart)}
    figures = {key: float(v) for key, v in zip(at, re.findall(r'<title>[\w ]+, \d+ people: ([\d.]+)</title>', chart))}
    assert len(at) == 18 and all(at[a][1] < at[b][1] for a in at for b in at if figures[a] > figures[b])
    ring = re.search(r'<circle class="ring" cx="([\d.]+)" cy="([\d.]+)"[^>]*stroke="#e5c07b"[^>]*data-text="Nearest Car breaks at 500"', chart)
    assert (float(ring.group(1)), float(ring.group(2))) == at["Nearest Car", 500]
    assert len(re.findall(r'<text x="58" y="[\d.]+" text-anchor="end">\d+</text>', chart)) <= 8
    key = re.findall(r'<span><i style="background: rgb\((\d+), (\d+), (\d+)\);"></i>(\w+)</span>', dom)
    assert {p: "#%02x%02x%02x" % (int(r), int(g), int(b)) for r, g, b, p in key} == lines  # the key's colours are the lines' colours
    assert lines == {"Morning": "#7fb3ff", "Evening": "#ff9f68", "Lunchtime": "#c49bff"}  # apart from the schedulers' (E16)


def test_each_try_on_slide_3_counts_the_time_steps_and_names_every_stop():
    # One time step per floor and per stop (A4): E1 from floor 3 stops at 6 (step 4), 9 (step 8) and 13 (step 13);
    # E2 from floor 1 stops at 6 (step 6) and 9 (step 10). Played at 1 s a step, so 16 s sees both to the end.
    tries = {
        "#3.1": ("e1", -336, 13, ["Step 4: Cara gets on at floor 6", "Step 8: Cara gets off at floor 9",
                                  "Step 13: Anna and Ben get off at floor 13 (step 11 without Cara)"]),
        "#3.2": ("e2", -224, 10, ["Step 6: Cara gets on at floor 6", "Step 10: Cara gets off at floor 9"]),
    }
    for link, (car, offset, last, stops) in tries.items():
        dom, log = open_in_chrome(ROOT / "site" / "slides" / "index.html", link, seconds=16)
        assert "Uncaught" not in log
        assert re.search(rf'<g id="{car}" style="transform: translateY\({offset}px\)', dom), f"{car} did not end at its last floor"
        assert re.search(rf'id="clock">Time steps since Cara\'s call: {last}<', dom)
        assert re.findall(r'<li>(Step \d+: [^<]*)</li>', dom) == stops
        assert re.search(r'<g id="cara-off" class="on"', dom), "Cara is not shown at floor 9"


def test_partway_through_a_try_cara_rides_and_the_elevator_is_at_the_counted_step():
    e1 = [3, 4, 5, 6, 6, 7, 8, 9, 9, 10, 11, 12, 13, 13]  # E1's floor at each time step since Cara's call (A4)
    dom, log = open_in_chrome(ROOT / "site" / "slides" / "index.html", "#3.1", seconds=6)
    assert "Uncaught" not in log
    step = int(re.search(r'id="clock">Time steps since Cara\'s call: (\d+)<', dom).group(1))
    assert 4 <= step < 8, f"at 1 s a step, 6 s in should be while Cara rides, not step {step}"
    assert re.search(rf'<g id="e1" style="transform: translateY\({-(e1[step] - 1) * 28}px\)', dom)
    assert re.search(r'<g id="e1"[^>]*>.*?<circle class="aboard on"', dom, re.S), "Cara is not drawn inside E1"
    assert re.search(r'<g id="cara" class="gone"', dom) and not re.search(r'<g id="cara-off" class="on"', dom)


def test_no_step_count_shows_before_a_try_or_once_the_choice_is_made():
    for link in ("#3", "#3.3"):
        dom, _ = open_in_chrome(ROOT / "site" / "slides" / "index.html", link)
        assert '<div id="tries" class=""></div>' in dom, link


def test_pressing_on_from_a_try_to_the_choice_clears_the_count(tmp_path):
    # Two right-arrow presses once E1's try has played: E2's try starts afresh, then the choice shows no count.
    page = tmp_path / "slides.html"
    presses = "<script>setTimeout(() => { for (const _ of [1, 2]) dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight' })); }, 6000);</script>"
    page.write_text((ROOT / "site" / "slides" / "index.html").read_text(encoding="utf-8").replace("</body>", presses + "</body>"))
    dom, log = open_in_chrome(page, "#3.1", seconds=7)
    assert "Uncaught" not in log
    assert re.search(r'<svg[^>]*class="diagram chosen"', dom)
    assert '<div id="tries" class=""></div>' in dom


def test_the_readme_shots_are_the_published_page_today_cropped_to_its_two_buildings(tmp_path):
    # Fred, #124: "Both buildings with the lines under them", at time 4 and 238 (22 since #126), from the page the site publishes.
    import struct

    from elevator_tools.page_shots import COMPARE, SHOT_TIMES, write_page_shots

    assert " ".join(COMPARE) in (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    written = write_page_shots(tmp_path, CHROME)
    assert [path.name for path in written] == [f"passed-over-{t}.png" for t in SHOT_TIMES]
    for path in written:
        png = path.read_bytes()
        width, height = struct.unpack(">II", png[16:24])
        assert png.startswith(b"\x89PNG") and 1700 <= width <= 1900 and 1400 <= height <= 2000, "the two cards, twice the size"
        if not os.environ.get("CI"):  # GitHub's machines have other fonts: the shots are taken, and compared, on the Mac
            assert png == (ROOT / "docs" / "figures" / path.name).read_bytes(), \
                f"{path.name} is not the page today: retake it with python -m elevator_tools.page_shots"
