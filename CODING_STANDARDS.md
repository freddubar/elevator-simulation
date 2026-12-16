# Coding standards

Read at review (the Standards axis of `code-review`). Judgement calls only; anything a script can check belongs in `.github/workflows/tests.yml`.

## Every rule has a test that goes red without it

For each rule in `docs/assumptions.md` or `docs/display-rules.md` that the change adds or touches, name the test that fails when that rule's line of code is broken (removed, reversed, or a constant changed). A rule with no such test is a finding, even when the code is right: in five of seven tickets an independent review broke a rule's code and every test stayed green (boarding by first call, calls made again going first, Nearest Car's fallback, the five-slowest cap, the seed for each traffic pattern).

Logic the animation page works out itself (a sum, a merge, which of several items it shows) is a rule, not how the page is drawn: it gets a Chrome test that records what `draw()` writes, as `drawn_at` in `tests/test_animation_in_browser.py` does. On #193 the label shared by neighbouring crowds was summed in the page, and breaking the sum turned no test red.

## The rules files and the README say what the code does

Each rule line the change adds or touches, and each README line saying what the code or the tests do, states what they do, checked by running one example or reading the test: the order ties come out in, the exact output format, the defaults, which runs a test covers. On four tickets a rule line reached review saying otherwise ("ties in input order" for code that sorts by first call; ids "p001" for code that pads to the passenger count), and on #92 a README line simplified for the owner said every random building is run again with a sky lobby, where only those with 3 elevators and 4 floors or more are.

## The owner's reasons are his own words

A reason the rules files, the README or a slide give as Fred's (a Settled-by or Why cell, a "Fred chose …" line) quotes his words from the ticket, its comments or the effort's checkpoint. An option offered and not picked is written as "offered and not chosen", with no reason. On #195 the Why cell said 4 steps a second "was turned down as too brisk to point at each moment" when he had only clicked 2 steps a second; the spec review caught it as a hypothesis.

## README results match the commands

When a change alters traffic, a scheduler or a default, every figure in the README's Results section, and every line that quotes or compares one (a part's bold answer line, its bullets, the Main findings), is re-derived from the command its "How it was run" line names, for every traffic pattern the line covers. On #40 two Reading lines overstated the numbers: "still well under the other two" for 229 against 279, and "less sharply" for a round-robin jump as large as the morning's.

Figures set side by side to be compared (on a slide, in a table, in one sentence) come from the same traffics and settings; a footnote saying they differ is not enough. On #86 the call history slide's bars came from seeds 21 to 30 beside slide 5's table from seeds 1 to 10; the review added a grey footnote saying so, and the owner still read it as a mismatch.

## A colour per fact, on the few figures that show it

In each part of the README's Results, each main fact has a colour of its own, in order orange, blue (`dodgerblue`), green (`mediumseagreen`), and the same colour marks the few figures in its table that show that fact (where a chart shows them instead, as in 5.3, in the bullet that quotes the chart; where neither holds them, as in 5.5 since its graphs replaced its tables (#165), beside their words in the bold line): a handful per fact, never a whole column of context. A coloured figure no words of its colour use, coloured words whose figures are nowhere in that colour, or a table coloured throughout is a finding; nothing else is coloured but the key line under the set-up. A made-up example is not a result. GitHub colours text only through its maths, `$`\color{orange}\text{…}`$` (`%` written `\%`), and draws no underline there, so the words are coloured too (Fred, #157: "You color the fact test words in blue and the 2/3 numbers in blue. [...] Overall we dont want too many numbers colored").

## Scheduler names are capitalised

Lowest Added Time, Nearest Car and Round Robin are written with capitals wherever a name appears in words, in prose, code comments and test names' readings alike; the command-line values (`lowest-added-time`) stay as they are (Fred, #157). `tests/test_readme.py` checks every file.

## Section 3 checks; Results analyses

Section 3 holds checks that pass or fail, each with its test. How far to trust a result (such as more than one run, chance, or traffics kept back from tuning) is analysis of the results, and sits in Results beside the figures it qualifies. On #144 3.2's questions table moved to the end of 5.1 for this (Fred: "they look like analysis iof the statistical significance of the resutls").

## An example says everything its figures need

When a change adds or edits an example the README or the rules files quote (who calls, from which floor, when, and the figures that follow), re-run it from its own words alone, with nothing the sentence does not state, and check it gives every figure it quotes. On #99 the Known-limits line said Pia is left behind 14 times; the run behind it also sent 30 people up from floor 1 at time 0, which the line never named, and from its words alone she is left behind once.

## A test file's opening summary lists what it checks

A test file's docstring lists the kinds of check it makes; a change that adds a new kind adds it there. On #135 four new checks in `tests/test_readme.py` (the four steps and their picture, the shared table, the Test link text, 3.4's files) reached review with the summary unchanged.

## Prefer deleting to adding

Code that uses the engine without changing its rules (the command line, tables, pages, charts, or summaries beyond the summary statistics the result carries: `simulation._summarize`, which the brief asks for) goes in `elevator_tools/`, not `elevator/`; the engine stays within 850 lines (`tests/test_size.py`). The owner: "If it goes wild as we refine the behavior it will be impossible to defend it." When a change needs room, look first for something to remove.
