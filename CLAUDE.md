# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Code for *Mechanistic Explanation of Reasoning Collapse in Large Reasoning Models* — a
reproduction of "The Illusion of Thinking" (compositional planning puzzles: Tower of Hanoi,
Checker Jumping, Blocks World), extended with a mechanistic study of *why* LRMs collapse
(state-tracking failure, verification miscalibration, search fixation). River Crossing is
excluded from scope — its standard parameterizations include unsolvable instances.

Read `IMPLEMENTATION_PLAN.md` (the phased build plan and target architecture) and
`pre_registration.md` (frozen hypotheses/metrics/thresholds) before making non-trivial changes.
The plan is meant to be executed **one phase per session** — check which phase is current before
building ahead of it.

## Commands

```bash
# setup
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# run all tests (must be green before building anything on top of simulators)
pytest -q

# run a single test file / test
pytest -q tests/test_hanoi.py
pytest -q tests/test_hanoi.py::test_validate_reports_first_error_after_valid_prefix
```

`conftest.py` at the repo root puts the root on `sys.path` so `from simulators import hanoi`
resolves — always run pytest from the repo root.

`requirements.txt` is intentionally minimal right now (just `pytest`); heavier deps (openai,
numpy, pandas, matplotlib, scikit-learn, torch, transformer-lens) are commented in and added only
as later phases need them — don't add them speculatively.

## Architecture

**The simulators are ground truth.** Everything downstream (metrics, scoring, the mechanistic
claims) is "model claim vs. simulator truth," so simulator code is held to a much higher testing
bar than the rest of the codebase and must stay green forever — never weaken a simulator test to
make something else pass.

`simulators/hanoi.py` is the reference implementation for style and rigor; future puzzle
simulators (`checker_jumping.py`, `blocks_world.py`) should match its shape and will share an
extracted `Simulator` protocol (`simulators/base.py`, planned Phase 1):

- `initial_state` / `goal_state` — construct start/goal configurations
- `is_legal_move` / `apply_move` — single-move legality and transition (apply raises on illegal)
- `is_goal` — goal test
- `optimal_solution` — reference solver (or verified solver for puzzles without a closed form)
- `validate_sequence` — replays a proposed move list against the simulator and returns
  `valid_prefix_length`, `first_invalid_index` (the *first* offending index, not just
  pass/fail), `reached_goal`, `final_state`, `states` — this is the core primitive every
  downstream metric (state-tracking error, valid-prefix length, first-failure move) is built on
- `random_instance` — seeded, solvable-by-construction instance generation, with randomized
  src/dst pegs as a contamination guard against canonical textbook instances
- `pretty` — human-readable rendering for debugging traces

The eventual full pipeline (see `IMPLEMENTATION_PLAN.md` §2 for the target tree) layers on top
of the simulators in this order: `puzzles/` (instance generation + prompts + the six
pre-registered conditions) → `models/` (a `.complete() -> {text, trace, usage, stop}` client
interface, with a `MockModel` so the whole pipeline is testable with zero API spend) →
`parsing/` (extract a move sequence from an answer/trace, tagging unparseable output rather than
guessing) → `metrics/` (accuracy, tokens, trace position/correctness, failure typing) →
`runner/` (config-driven experiment loop, JSONL output) → `analysis/` (regenerate each figure
from the raw JSONL store).

## Working conventions specific to this repo

- **The pre-registration is frozen.** Never edit `pre_registration.md` to fit results — append a
  dated *Deviation* note at the bottom instead. This is what makes the extension confirmatory
  rather than fitted after the fact.
- **Test-driven, simulator-first.** Write the test before the implementation, especially for
  simulators and scoring/parsing code.
- **Separate the four failure types everywhere:** (a) reasoning failure, (b) parser/format
  failure, (c) token-budget exhaustion, (d) API/timeout error. Never let a parser failure get
  silently scored as a reasoning failure (score 0) — conflating these is called out in the plan
  as the most common way reproduction studies get the wrong answer.
- **Raw first, derived later.** Once the runner/raw-store layer exists, persist raw model output
  (full text + reasoning trace + usage) as JSONL; compute all metrics from that store, never
  inline during the run, so re-scoring never requires re-spending API budget.
- **Determinism where possible, logged where not.** Fixed seeds for instance generation and
  sampling; log temperature, seed, token budget, and stop reason on every model call once the
  model layer exists.
- One phase from `IMPLEMENTATION_PLAN.md` = one focused session/commit. Don't build ahead of the
  current phase's deliverables; stop once that phase's acceptance bar (stated per-phase in the
  plan) is met so it can be reviewed.
