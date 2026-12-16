# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Code for *Checking Against a Corrupted Map: Why Reasoning Models' Self-Verification Cannot
Catch Their Own State-Tracking Errors*. The study asks: when a reasoning model accepts an illegal
move, does its verdict follow its own (possibly wrong) stated belief about the puzzle state, or
the true state? Tasks: Tower of Hanoi (random start and goal states) and Blocks World, run one
move per turn. Checker Jumping and River Crossing are out of scope.

Read `IMPLEMENTATION_PLAN.md` (v2: phased build plan and target layout) and
`pre_registration.md` (v2: frozen hypotheses H1–H5, metrics, tests) before making non-trivial
changes. The plan is executed **one phase per session** — check which phase is current before
building ahead of it. `archive/` holds the superseded v1 plan and pre-registration for history
only; never build from them.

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

`simulators/hanoi.py` is the reference implementation for style and rigor.
`blocks_world.py` matches its shape, and both satisfy a shared `Simulator` protocol
(`simulators/base.py`, Phase 1):

- `is_legal_move` / `apply_move` — single-move legality and transition (apply raises on illegal)
- `legal_moves` / `all_moves` — needed to compute the *disagreement set*: moves whose legality
  under the model's stated belief differs from their legality under the true state
- `is_goal_state(state, goal)` — goal test for arbitrary goals
- `solve(start, goal)` — shortest solution by BFS/A*, used for solvability and L_opt
- `validate_sequence` — replays moves; returns `valid_prefix_length`, `first_invalid_index`
  (the *first* offending index), `reached_goal`, `final_state`, `states`
- `random_state` — seeded random configurations (contamination guard)
- `pretty` — human-readable rendering

Every verdict the model gives is scored against **two** references: the true state `s_k`
(simulator applied to the model's own moves) and the model's stated belief `b_k`. The pipeline
(see `IMPLEMENTATION_PLAN.md` §1): `puzzles/` (instances, rule text, the four-field turn format,
Exp 2 injection contexts) → `models/` (client interface, cache, spend cap, and a scripted
`MockModel` whose belief-drift behaviours have known BAR values) → `runner/` (one-move-per-turn
episodes, feedback conditions F0–F3 and R, branch queries on a *copy* of the context) →
`metrics/` (verdict cells, BAR, FAR/FRR, IFR, run outcomes) → `analysis/` → `mech/`
(Experiment 5 only).

## Working conventions specific to this repo

- **The pre-registration is frozen.** Never edit `pre_registration.md` to fit results — append a
  dated *Deviation* note at the bottom instead. This is what makes the extension confirmatory
  rather than fitted after the fact.
- **Test-driven, simulator-first.** Write the test before the implementation, especially for
  simulators and scoring/parsing code.
- **Separate failure types everywhere:** (a) reasoning failure, (b) unparseable output,
  (c) API/timeout error (and log stop reasons, even though the one-move-per-turn protocol
  designs out budget truncation). Never let a parser failure get
  silently scored as a reasoning failure (score 0) — conflating these is called out in the plan
  as the most common way reproduction studies get the wrong answer.
- **Raw first, derived later.** Once the runner/raw-store layer exists, persist raw model output
  (full text + reasoning trace + usage + parsed turn fields) as JSONL; compute all metrics from that store, never
  inline during the run, so re-scoring never requires re-spending API budget.
- **Determinism where possible, logged where not.** Fixed seeds for instance generation and
  sampling; log temperature, seed, token budget, and stop reason on every model call once the
  model layer exists.
- **Branch queries must never touch the main transcript.** They run on a deep copy of the
  context; a test asserts the main run is byte-identical with and without them.
- **Metrics must recover the mock's known truth** (e.g. scripted belief drift with
  belief-consistent verdicts → BAR = 1.0) before any real run is trusted.
- One phase from `IMPLEMENTATION_PLAN.md` = one focused session/commit. Don't build ahead of the
  current phase's deliverables; stop once that phase's acceptance bar (stated per-phase in the
  plan) is met so it can be reviewed.
