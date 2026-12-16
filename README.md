# Reasoning Collapse in LRMs — Experiment Code

Code for *Checking Against a Corrupted Map: Why Reasoning Models' Self-Verification Cannot
Catch Their Own State-Tracking Errors*.

## Layout
```
code/
  pre_registration.md    # v2: frozen hypotheses, metrics, tests (do not edit after freezing)
  IMPLEMENTATION_PLAN.md # v2: phased build plan
  archive/               # superseded v1 plan + pre-registration (history only)
  simulators/            # ground-truth oracles (Hanoi first)
  tests/                 # unit tests — simulators must stay green
  conftest.py            # makes `from simulators import ...` work under pytest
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
See `IMPLEMENTATION_PLAN.md`. Current phase: **Phase 0 — freeze the pre-registration**, then
**Phase 1 — simulators** (extend Hanoi to random start/goal; add Blocks World).
```
