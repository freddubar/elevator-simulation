# Elevator simulation

Python discrete-time simulation of a destination-dispatch elevator system (job-interview take-home). The brief is `docs/brief.md`, kept on the owner's machine only (excluded from git).

## Running the tests

The system `python3` here is 3.9; the project needs 3.11: `python3.11 -m venv .venv && .venv/bin/pip install -e ".[test]" && .venv/bin/pytest -q`. A script run by its path (not `python -m elevator`, not pytest) loads the installed copy: in a worktree, run it with `PYTHONPATH=<the worktree>`. Every test has a 10-second limit, 60 for those marked `slow` and 120 for `browser` (`tests/conftest.py`): with several sessions running on this Mac, the slowest ones can pass it and fail; rerun them alone, and GitHub's run decides.

## Engine size

The engine's current size is the README's line "`elevator/` is the rules engine: N lines of Python in all" (`tests/test_readme.py` keeps it exact); the cap is 850 (`tests/test_size.py`). Read it there before saying how much room is left.

## Reading the README

Each rule code in the README, and on the pages in `docs/` its blocks moved to (#196: `checks.md`, `statistics.md`, `commands.md`, `optimizer.md`), carries the whole rule as hover text. To read a section as a reader sees it, each rule as its code: `readme_part("## 5. How the results are checked")`, or `readme_part("## 5.1 The brief's rules: they must hold in every run", page="docs/checks.md")`, in `tests/test_readme.py`; a whole page: `readme_as_read("docs/checks.md")`.

A README change that rereads a result also rewords the rules that state the old reading: grep `docs/assumptions.md` and `docs/display-rules.md` for the section's subject (#209: rule F10).

Before putting a README line about the tests to Fred for approval, open each test it describes and run `tests/test_readme.py` with the draft in place.

Before putting a slide line to Fred, find the README sentence (`readme_part`) or the `docs/assumptions.md` row it rests on and quote it beside the line in the effort's checkpoint; a line about what was run quotes that section's *How it was run*.

## Coding standards

`CODING_STANDARDS.md`: the rules reviewers enforce.

## Agent skills

### Issue tracker

Tickets and specs are GitHub Issues on freddubar/elevator-simulation (gh CLI). See `docs/agents/issue-tracker.md`.

### Triage labels

The five standard labels (needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` at the root, every rule in `docs/assumptions.md` (a choice weighed against alternatives says what was turned down in its Why cell; there are no separate decision notes), and how the animation pages and charts look in `docs/display-rules.md`. See `docs/agents/domain.md`.
