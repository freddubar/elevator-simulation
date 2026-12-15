"""The interview slides (site/slides/index.html, published at /slides/, E11 and E14): the deck tells the story Fred settled
part by part (#182), and every figure on it follows the README or the rules file, rounded where the slide says "about":
the results bars and the fair middle follow README 5.1 and 5.3, the dial sums Cara's example from 5.3, the sky lobby line
5.4, the rules bar the rules file; the pictures are the README's, published beside them; the animation slide shows the
room version of the morning comparison, which the site publishes."""

import re
from pathlib import Path

from test_readme import readme_part, section_5_1_table

ROOT = Path(__file__).resolve().parent.parent
SLIDES = ROOT / "site" / "slides" / "index.html"

# Fred, 15 Dec (#182): five parts, in this order (round 3), each settled in its own round; the shape approved in Chrome
# (round 12). The backup slides moved to their own deck (#183).
STORY = [
    # 1. The problem
    "Who should ride which elevator?", "The task, and why it's hard",
    # 2. My answer
    "My rule: pick the elevator that adds the least time for everyone", "The dial: how much does the others' delay count?",
    "Two simpler rules to compare against", "Watch it: the same morning, my rule against Nearest Car",
    # 3. Does it work?
    "In the morning rush, people wait about half as long", "Over whole days, counting everyone equally is the fair middle",
    "Good on average can still be unfair to one person",
    # 4. How I went about it
    "Every open question in the brief became a written rule", "Making sure I solved the brief's problem",
    "One change, start to finish: Pia", "Where the AI was wrong, and what each mistake changed",
    # 5. Limits and next steps
    "What my model can't tell you: the sky lobby", "What I'd try next", "Questions?",
]


def html() -> str:
    return SLIDES.read_text(encoding="utf-8")


def plain(markup: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>|\*\*", " ", markup)).replace(" .", ".").replace(" ,", ",")


def slide(title: str) -> str:
    """The text of the slide with this title, as the room reads it."""
    return plain(re.search(rf"<h[12]>{re.escape(title)}</h[12]>(.*?)</section>", html(), re.S).group(1))


def test_the_slides_tell_the_story_in_its_five_parts_in_order():
    sections = re.findall(r"<section[^>]*>(.*?)</section>", html(), re.S)
    assert [re.search(r"<h[12]>([^<]*)</h[12]>", s).group(1) for s in sections] == STORY


def test_the_results_slide_rounds_the_readmes_morning_and_its_150_runs():
    # Fred, 15 Dec (#182): "One rush, clear number": the morning, rounded; evening and lunchtime are said aloud.
    table = section_5_1_table()
    bars = re.findall(r'<div class="bar" data-pattern="Morning" data-scheduler="([\w ]+)">\s*<span class="wait" style="--v: ([\d.]+)">'
                      r'about (\d+)</span>\s*<span class="ride" style="--v: ([\d.]+)"></span>', html())
    assert [b[0] for b in bars] == ["Lowest Added Time", "Nearest Car", "Round Robin"]
    for scheduler, wait, about, ride in bars:
        row = table["Morning", scheduler]
        assert (wait, ride) == (row["Avg wait"], row["Avg in elevator"]) and int(about) == round(float(wait)), scheduler
    mine, nearest = (float(table["Morning", s]["Avg wait"]) for s in ("Lowest Added Time", "Nearest Car"))
    assert 0.4 < mine / nearest < 0.6  # "about half as long"
    shown = slide("In the morning rush, people wait about half as long")
    assert "my rule was best in all 150, like a coin landing heads 150 times in a row" in shown
    assert ("beats Nearest Car and Round Robin in all 150 runs, each on the same passengers: if they were equally good, that would "
            "be like a coin landing heads 150 times in a row") in readme_part("### 5.1 The three schedulers compared")


def test_the_pictures_on_the_slides_are_the_readmes_published_beside_them():
    shown = set(re.findall(r'<img [^>]*src="figures/([^"]+)"', html()))
    assert sorted(shown) == ["passed-over-22.png", "passed-over-4.png"]
    for name in shown:
        assert (ROOT / "docs" / "figures" / name).exists(), f"no picture docs/figures/{name}"
    assert "cp -r docs/figures _site/slides/figures" in (ROOT / ".github" / "workflows" / "pages.yml").read_text()


def test_slide_3_moves_each_elevator_one_floor_or_one_stop_per_time_step():
    # Rule A4: a floor of travel takes one time step, and so does a stop. E1, from floor 3, stops at 6 and 9 for Cara
    # and at 13 for Anna and Ben; E2, from floor 1, stops at 6 and 9.
    def route(start, stops):
        floors, floor = [start], start
        for stop in stops:
            while floor != stop:
                floor += 1
                floors.append(floor)
            floors.append(floor)  # the stop itself
        return floors

    played = {car: [int(f) for f in re.search(rf'elevator: "{car}", floors: \[([\d, ]+)\]', html()).group(1).split(", ")]
              for car in ("e1", "e2")}
    assert played == {"e1": route(3, [6, 9, 13]), "e2": route(1, [6, 9])}
    assert re.search(r"#stops \{[^}]*display: grid;[^}]*margin: 0;", html()), "the list of stops lost its layout"


def test_the_dial_slide_sums_caras_example_at_weights_0_1_and_2():
    # Fred, 15 Dec (#182): "Cara's time only matter (the parameter is 0), it matters equally (the parameter is 1) or it
    # matters much less (the parameter is 2)". Her 8 and 10 and Anna and Ben's 4 are README 5.3's, as are the arrivals.
    readme = readme_part("### 5.3 Fairness vs efficiency: the fairness weight")
    assert "| 0 | 8 + 0 × 4 = 8 | 10 | E1 |" in readme and "| 1 (default) | 8 + 1 × 4 = 12 | 10 | E2 |" in readme
    arrives = {elevator: re.search(rf"At weight {w}, Cara arrives at step (\d+) and Anna and Ben at step (\d+)\.", readme).groups()
               for elevator, w in (("E1", 0), ("E2", 1))}
    shown = slide("The dial: how much does the others' delay count?")
    assert "added time = Cara's time + weight × Anna and Ben's delay" in shown
    cards = re.findall(r"Weight (\d): [^E]*E1: 8 \+ \1 × 4 = (\d+) E2: 10 \+ \1 × 0 = (\d+) Cara gets (E\d)\. "
                       r"Cara arrives at step (\d+), Anna and Ben at step (\d+)\.", shown)
    assert [c[0] for c in cards] == ["0", "1", "2"]
    for weight, e1, e2, gets, cara, anna_and_ben in cards:
        assert (int(e1), int(e2)) == (8 + int(weight) * 4, 10), weight
        assert gets == ("E1" if int(e1) < int(e2) else "E2"), weight
        assert (cara, anna_and_ben) == arrives[gets], weight


def test_the_fair_middle_and_the_sky_lobby_round_the_readmes_figures():
    # Fred, 15 Dec (#182): the dial over whole days in part 3; the sky lobby as what the model can't tell you, in part 5.
    weights = readme_part("### 5.3 Fairness vs efficiency: the fairness weight")
    default, lower = (float(f) for f in re.search(r"weight 1 a shorter worst wait \(morning: ([\d.]+), against ([\d.]+) at weight 0.25",
                                                   weights).groups())
    saves = float(re.search(r"a lower weight would save at most ([\d.]+) time steps on the average total", weights).group(1))
    heavy, usual = (float(f) for f in re.search(r"At weight 8, the morning average total time is ([\d.]+) time steps, against ([\d.]+) "
                                                 r"at weight 1", weights).groups())
    shown = slide("Over whole days, counting everyone equally is the fair middle")
    assert f"The average is at most about {round(saves)} step shorter." in shown
    assert f"the worst wait gets longer: {round(lower)} steps instead of {round(default)} in the morning" in shown
    assert f"Everyone is about {round(100 * (heavy / usual - 1))}% slower." in shown
    assert "about a third slower with 3 elevators" in readme_part("### 5.4 Express elevators and a sky lobby")
    assert "In my model it is about a third slower, with 3 elevators." in slide("What my model can't tell you: the sky lobby")


def test_the_rules_slide_counts_who_settled_the_rules_in_the_rules_file():
    who = [row.split("|")[3] for row in re.findall(r"^\| [A-Z]\d+ \|.*$", (ROOT / "docs" / "assumptions.md").read_text(
        encoding="utf-8"), re.M)]  # the "Settled by" cell of every rule
    mine = sum("Fred" in w for w in who)
    defaults = sum("Default" in w and "Fred" not in w for w in who)
    brief = len(who) - mine - defaults
    shown = slide("Every open question in the brief became a written rule")
    for words in (f"{len(who)} rules, each written down with who settled it and why", f"{mine} settled by me",
                  f"{defaults} defaults the assistant chose, open to change", f"{brief} from the brief"):
        assert words in shown, words
    segments = re.findall(r'<span style="flex: (\d+); background: [^"]+">([^<]*)</span>', html())
    assert [int(n) for n, _ in segments] == [mine, defaults, brief]
    assert [label for _, label in segments] == [f"{mine} settled by me", f"{defaults} defaults", ""]


def test_the_watch_it_slide_shows_the_room_version_of_the_morning_the_site_publishes():
    # Fred, 15 Dec (#182): "super super clear", "very tight": two buildings, the room version (E16), frozen at step 255
    # until a click.
    frames = re.findall(r'<iframe data-src="([^"]+)"', html())
    assert frames == ["../room/?room&amp;t=255"]
    pages = (ROOT / ".github" / "workflows" / "pages.yml").read_text()
    assert ("python -m elevator compare --pattern morning --schedulers lowest-added-time,nearest-car --out-dir build-site/room"
            in pages)
    assert "mkdir -p _site/room && cp build-site/room/compare.html _site/room/index.html" in pages
