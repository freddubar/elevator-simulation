"""The README's picture of Jenny's example (display rule F13): screenshots of the published page itself, not a redrawing (#124).

Run `python -m elevator_tools.page_shots` (needs Google Chrome). It writes the page exactly as GitHub Pages publishes it at
/passed-over/, opens it in headless Chrome paused at each moment with Jenny followed, and keeps only the two buildings with the
lines under them, at twice the size so the picture stays sharp.
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SHOT_TIMES = (7, 27)  # both buildings pass Jenny full; Jenny boards under Lowest Added Time (tests/test_readme.py checks both)
PAGE_WIDTH, PAGE_HEIGHT = 1000, 1000  # the window the page is laid out in: two cards side by side
# The same page as .github/workflows/pages.yml publishes at /passed-over/
COMPARE = ["compare", "examples/jenny-passed-over.csv", "--elevators", "2", "--floors", "10", "--capacity", "4",
           "--schedulers", "lowest-added-time-overbooking,lowest-added-time"]
# The page in a frame, moved so the two buildings sit at the top left; the frame writes their size for the first pass.
FRAME = f"""<!doctype html><meta charset="utf-8">
<style>html, body {{ margin: 0; overflow: hidden; background: #10141c; }}
iframe {{ position: absolute; border: 0; width: {PAGE_WIDTH}px; height: {PAGE_HEIGHT}px; }}</style>
<iframe id="page"></iframe><pre id="size"></pre>
<script>
const page = document.getElementById("page");
page.src = "compare.html" + location.search;
page.onload = () => setTimeout(() => {{
  const cards = [...page.contentDocument.querySelectorAll(".building")].map(card => card.getBoundingClientRect());
  const left = Math.min(...cards.map(c => c.left)), top = Math.min(...cards.map(c => c.top));
  page.style.left = -left + "px"; page.style.top = -top + "px";
  document.getElementById("size").textContent =
    `buildings ${{Math.ceil(Math.max(...cards.map(c => c.right)) - left)}} ${{Math.ceil(Math.max(...cards.map(c => c.bottom)) - top)}}`;
}}, 500);
</script>"""


ROOT = Path(__file__).resolve().parent.parent


def write_page_shots(out_dir: Path, chrome: str) -> list[Path]:
    """Write passed-over-<time>.png for each of SHOT_TIMES to out_dir, and return the files."""
    with tempfile.TemporaryDirectory() as site:
        subprocess.run([sys.executable, "-m", "elevator", *COMPARE, "--out-dir", site], cwd=ROOT, check=True,
                       capture_output=True)
        frame = Path(site) / "frame.html"
        frame.write_text(FRAME, encoding="utf-8")
        browser = [chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                   "--allow-file-access-from-files", "--virtual-time-budget=3000"]
        size = [*browser, f"--window-size={PAGE_WIDTH},{PAGE_HEIGHT}", "--dump-dom", _at(frame, SHOT_TIMES[0])]
        dom = subprocess.run(size, check=True, capture_output=True, text=True).stdout
        width, height = map(int, re.search(r"buildings (\d+) (\d+)", dom).groups())
        written = []
        for t in SHOT_TIMES:
            path = (out_dir / f"passed-over-{t}.png").resolve()
            path.unlink(missing_ok=True)
            subprocess.run([*browser, "--force-device-scale-factor=2", f"--window-size={width},{height}",
                            f"--screenshot={path}", _at(frame, t)], check=True, capture_output=True)
            if not path.exists():  # Chrome exits 0 when it cannot save
                raise RuntimeError(f"Chrome did not write {path}")
            written.append(path)
    return written


def _at(frame: Path, t: int) -> str:
    """The framed page paused at time step t, following Jenny."""
    return f"{frame.as_uri()}?follow=Jenny&t={t}"


if __name__ == "__main__":
    mac = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or (mac if Path(mac).exists() else None)
    if chrome is None:
        sys.exit("Google Chrome is needed to take the screenshots.")
    for shot in write_page_shots(ROOT / "docs" / "figures", chrome):
        print(f"Screenshot: {shot}")
