"""The animation page in Chrome, for what only the browser does: playing, following one person.

The page is written through the command line, then opened in headless Chrome, which prints the page as it
stands after a few seconds of play. Skipped where no Chrome is installed (GitHub's test machines have one).
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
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


def open_in_chrome(page: Path, query: str = "") -> tuple[str, str]:
    """The page as Chrome shows it after 3 seconds of virtual time, and Chrome's log (page errors land there)."""
    assert CHROME, "Chrome is missing on this test machine"
    done = subprocess.run(
        [
            CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--enable-logging=stderr", "--v=0",
            "--window-size=1440,900", "--virtual-time-budget=3000", "--dump-dom", page.as_uri() + query,
        ],
        capture_output=True, text=True, timeout=60,
    )
    return done.stdout, done.stderr


def texts(dom: str, css_class: str) -> list[str]:
    return re.findall(rf'<div class="{css_class}">([^<]*)</div>', dom)


def clock(dom: str) -> str:
    found = re.search(r'id="clock">([^<]*)<', dom)
    assert found, "the page shows no clock: it did not load"
    return found.group(1)


def test_the_follow_line_tells_each_part_of_a_trip_in_the_approved_wording(evening_page):
    # p102 under nearest car (the second building): calls at 606, left behind by a full E3 at 634, rides E1.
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
