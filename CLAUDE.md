# Elevator simulation

Python discrete-time simulation of a destination-dispatch elevator system (job-interview take-home). The brief is `docs/brief.md`, kept on the owner's machine only (excluded from git).

## Running the tests

The system `python3` here is 3.9; the project needs 3.11: `python3.11 -m venv .venv && .venv/bin/pip install ".[test]" && .venv/bin/pytest -q`.

## Engine size

The engine's current size is the README's line "`elevator/` is the rules engine: N lines of Python in all" (`tests/test_readme.py` keeps it exact); the cap is 820 (`tests/test_size.py`). Read it there before saying how much room is left.

## Coding standards

`CODING_STANDARDS.md`: the rules reviewers enforce.

## Agent skills

### Issue tracker

Tickets and specs are GitHub Issues on freddubar/elevator-simulation (gh CLI). See `docs/agents/issue-tracker.md`.

### Triage labels

The five standard labels (needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` at the root, every rule in `docs/assumptions.md` (a choice weighed against alternatives says what was turned down in its Why cell; there are no separate decision notes), and how the animation pages and charts look in `docs/display-rules.md`. See `docs/agents/domain.md`.
