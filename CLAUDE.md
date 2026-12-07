# Elevator simulation

Python discrete-time simulation of a destination-dispatch elevator system (job-interview take-home). The brief is `docs/brief.md`, kept on the owner's machine only (excluded from git).

## Running the tests

The system `python3` here is 3.9; the project needs 3.11: `python3.11 -m venv .venv && .venv/bin/pip install pytest && .venv/bin/pytest -q`. GitHub runs the same tests on every push and pull request (`.github/workflows/tests.yml`).

## Coding standards

`CODING_STANDARDS.md`: the rules reviewers enforce.

## Agent skills

### Issue tracker

Tickets and specs are GitHub Issues on freddubar/elevator-simulation (gh CLI). See `docs/agents/issue-tracker.md`.

### Triage labels

The five standard labels (needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` at the root, decision notes in `docs/decisions/`, every rule in `docs/assumptions.md`. See `docs/agents/domain.md`.
