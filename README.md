# Reasoning Collapse in LRMs — Experiment Code

Code for *Mechanistic Explanation of Reasoning Collapse in Large Reasoning Models*.

## Layout
```
reasoning-collapse/
  pre_registration.md    # frozen hypotheses, metrics, thresholds (do not edit after freezing)
  simulators/            # ground-truth oracles (Hanoi first)
  tests/                 # unit tests — simulators must stay green
  conftest.py            # makes `from simulators import ...` work under pytest
  requirements.txt
```

## Setup
```bash
cd reasoning-collapse
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run the tests
```bash
pytest -q
```
All tests must pass before building anything on top of the simulators.

## Roadmap
See `../Publication_Roadmap_TMLR.docx`. Current phase: **P1 — Simulators**.
```
