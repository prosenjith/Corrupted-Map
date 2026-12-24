# Reasoning Collapse in LRMs — Experiment Code

Code for *Checking Against a Corrupted Map: Why Reasoning Models' Self-Verification Cannot
Catch Their Own State-Tracking Errors*.

## Layout
```
code/
  pre_registration.md    # v2: frozen hypotheses, metrics, tests (do not edit after freezing)
  IMPLEMENTATION_PLAN.md # v2: phased build plan
  archive/                # superseded v1 plan + pre-registration (history only)
  simulators/             # ground-truth oracles (Hanoi, Blocks World)
  puzzles/                # instances, rule text, the four-field turn format
  data/instances/         # generated puzzle instances
  tests/                  # unit tests — simulators must stay green
  conftest.py             # makes `from simulators import ...` work under pytest
  requirements.txt
```

## Setup
```bash
cd code
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run the tests
```bash
pytest -q
```
All tests must pass before building anything on top of the simulators.

## Roadmap
See `IMPLEMENTATION_PLAN.md`. Phases 0–2 are done (pre-registration frozen; Hanoi/Blocks World
simulators; instances, rule templates, and the turn format). Current phase: **Phase 3 — model
layer with a scripted mock** (`models/base.py`, `models/deepseek.py`, `models/cache.py`,
`models/budget.py`, `models/mock.py`).
