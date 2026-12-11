# Coding standards

Read at review (the Standards axis of `code-review`). Judgement calls only; anything a script can check belongs in `.github/workflows/tests.yml`.

## Every rule has a test that goes red without it

For each rule in `docs/assumptions.md` or `docs/display-rules.md` that the change adds or touches, name the test that fails when that rule's line of code is broken (removed, reversed, or a constant changed). A rule with no such test is a finding, even when the code is right: in five of seven tickets an independent review broke a rule's code and every test stayed green (boarding by first call, calls made again going first, nearest car's fallback, the five-slowest cap, the seed for each traffic pattern).

## The rules files say what the code does

Each rule line the change adds or touches states what the code does, checked by running one example: the order ties come out in, the exact output format, the defaults. On four tickets a line reached review saying otherwise ("ties in input order" for code that sorts by first call; ids "p001" for code that pads to the passenger count).

## README results match the commands

When a change alters traffic, a scheduler or a default, every figure in the README's Results section, and every Reading line that quotes or compares one, is re-derived from the command named above its table. On #40 two Reading lines overstated the numbers: "still well under the other two" for 229 against 279, and "less sharply" for a round-robin jump as large as the morning's.

## An example says everything its figures need

When a change adds or edits an example the README or the rules files quote (who calls, from which floor, when, and the figures that follow), re-run it from its own words alone, with nothing the sentence does not state, and check it gives every figure it quotes. On #99 the Known-limits line said Pia is left behind 14 times; the run behind it also sent 30 people up from floor 1 at time 0, which the line never named, and from its words alone she is left behind once.

## Prefer deleting to adding

Code that only displays results, or summarises them beyond the summary statistics the result carries (`simulation._summarize`, which the brief asks for), stays out of `elevator/`; the engine stays within 850 lines (`tests/test_size.py`). The owner: "If it goes wild as we refine the behavior it will be impossible to defend it." When a change needs room, look first for something to remove.
