# Implementation Plan — Reproducing *The Illusion of Thinking*, then Extending It

**Goal:** faithfully reproduce the base paper's findings in code, building on this
`reasoning-collapse/` repo, so it becomes the clean foundation layer for the mechanistic
extension paper (H1–H5). Puzzle scope: **Tower of Hanoi, Checker Jumping, Blocks World**
(River Crossing excluded — its standard parameterizations include unsolvable instances).

This document is the map. It is written to be executed **one phase per Claude Code session**.
Do not try to build everything at once — each phase below has concrete deliverables and an
acceptance bar, and nothing moves forward until the previous phase's tests are green.

---

## 0. The working method (how to build this professionally with Claude Code)

These rules matter more than any single line of code. They are what separates a
reproducible study from a pile of scripts.

1. **One phase = one session = one focused commit.** Start each Claude Code session by
   pointing it at this file and the phase you're on. Finish when that phase's acceptance
   tests pass, commit, then stop. Small diffs are reviewable; big diffs hide bugs.
2. **Test-driven, simulator-first.** The simulators are *ground truth* (the oracle). Every
   metric is "model claim vs. simulator truth." So simulators get tested harder than
   anything else and must stay green forever. Write the test, then the code.
3. **The pre-registration is frozen.** `pre_registration.md` defines the hypotheses, metrics,
   and thresholds. Never edit it to fit results — append a dated *Deviation* note instead.
   This is what makes the extension confirmatory rather than fitted after the fact.
4. **Separate the four failure types** at every step: (a) reasoning failure, (b) parser/format
   failure, (c) token-budget exhaustion, (d) API/timeout error. Conflating these is the single
   most common way reproduction studies get the wrong answer. Every logged run records which
   one occurred.
5. **Determinism where possible, logged where not.** Fixed seeds for instance generation and
   sampling; log temperature, seed, token budget, and stop reason on every model call.
6. **Cache every model response to disk.** API calls cost money and reasoning traces are large.
   A content-addressed cache (hash of prompt+params → response JSON) means re-runs and analysis
   are free and offline. Never re-hit the API for data you already have.
7. **Raw first, derived later.** Persist the *raw* model output (full text + reasoning trace +
   usage) as JSONL. All metrics are computed *from* the raw store, never inline during the run,
   so you can re-score without re-spending.

**Session-start prompt template for Claude Code:**
> "Read `IMPLEMENTATION_PLAN.md` and `pre_registration.md`. We are on **Phase N**. Implement
> only Phase N's deliverables. Write tests first, keep all existing tests green, and stop after
> the acceptance criteria pass so I can review and commit."

---

## 1. Recommended model setup (you said "help me choose")

You do **not** need expensive infrastructure to reproduce this paper. Recommendation, in order:

**Primary pair — DeepSeek API (start here).**
- `deepseek-reasoner` (**DeepSeek-R1**) — the reasoning model. Crucially, its API returns the
  chain-of-thought separately in a `reasoning_content` field, so you get the *trace* needed for
  the position-in-thought and first-failure analyses (Figs. 7, 9). Most hosted reasoning models
  (o-series, Claude thinking) hide or summarize the trace — DeepSeek exposes it. This is why the
  base paper and your pre-registration both center on DeepSeek.
- `deepseek-chat` (**DeepSeek-V3**) — the *same-family non-reasoning baseline*. Having a matched
  thinking / non-thinking pair is what lets you reproduce the **three-regimes** result (Fig. 4).
- Cost is low (roughly single-digit dollars for a first full sweep at small sample counts).
  Set a hard spend cap in your runner and start with `k=3` samples before scaling to the paper's
  `k=25`.

**Optional — add one more reasoning model for the headline curves.** o3-mini (via OpenAI) or a
Claude thinking model reproduces the accuracy-collapse and token-drop shapes (Figs. 5–6) and
strengthens the "it's not one model" claim. Accept that their traces are weaker for Fig. 7/9.

**Defer — local open-weight GPU.** You do **not** need this for reproduction. It's required only
later, for the *mechanistic* claims of your extension (activation probing/patching on a small
open model such as DeepSeek-R1-Distill-Qwen-1.5B). Keep it out of scope until Phase 8's handoff.

**Config mechanics:** one `.env` for the API key (never committed), one `configs/models.yaml`
mapping logical names (`lrm`, `baseline`) to concrete endpoints, so experiments reference roles
not vendors. Build a `MockModel` first (returns canned/optimal or deliberately-corrupted move
lists) so the entire pipeline — runner, parser, metrics, figures — is testable end-to-end with
**zero API spend**.

---

## 2. Target repository architecture

Extends what you already have (`simulators/hanoi.py` ✓, `tests/` ✓, `pre_registration.md` ✓,
`conftest.py` ✓). Grow into this:

```
reasoning-collapse/
  pre_registration.md          # FROZEN — hypotheses, metrics, thresholds
  IMPLEMENTATION_PLAN.md        # this file
  configs/
    models.yaml                 # logical role -> endpoint/params
    experiments/*.yaml          # one config per reproduced figure
  simulators/                   # GROUND TRUTH oracles
    hanoi.py                    # ✓ done
    checker_jumping.py          # Phase 1
    blocks_world.py             # Phase 1
    base.py                     # shared Simulator protocol (Phase 1 refactor)
  puzzles/                      # problem layer built ON simulators
    instances.py                # generators + complexity axis (N) per puzzle
    prompts.py                  # prompt builders per condition + answer-format spec
    conditions.py               # the 6 pre-registered conditions
  models/
    base.py                     # Model interface: .complete() -> {text, trace, usage, stop}
    deepseek.py                 # R1 (reasoning_content) + V3 clients
    mock.py                     # deterministic model for tests / dry runs
    cache.py                    # content-addressed response cache
  parsing/
    extract.py                  # pull move sequence from <answer> and from trace
  metrics/
    accuracy.py                 # exact-solve + step-level accuracy
    tokens.py                   # thinking-token usage vs complexity
    traces.py                   # intermediate-solution position & correctness (Fig 7)
    failure.py                  # first-failure move, valid-prefix, failure-type tagging
  runner/
    run.py                      # config-driven experiment loop (sweeps, sampling, budget)
    record.py                   # JSONL schema for raw results
  analysis/
    figures.py                  # regenerate each paper figure from the raw store
  results/                      # raw JSONL (gitignored) + figures/ (committed)
  tests/                        # simulators tested hardest; parser & metrics tested too
```

---

## 3. Phased build plan

Each phase lists **deliverables** and an **acceptance bar**. Don't advance until the bar is met.

### Phase 1 — Simulators (finish the oracle layer)
- **Deliverables:** `checker_jumping.py` and `blocks_world.py` matching the style and rigor of
  `hanoi.py` — `initial_state`, `goal_state`, `is_legal_move`, `apply_move`, `is_goal`,
  `optimal_solution` (or a verified solver), `validate_sequence` (returns `valid_prefix_length`,
  `first_invalid_index`, `reached_goal`, `states`), `random_instance`, `pretty`. Extract a shared
  `Simulator` protocol into `base.py` so downstream code is puzzle-agnostic.
- **Complexity axis (from the paper):** Hanoi = `n` disks, optimal `2^n − 1` moves; Checker
  Jumping = `2n` checkers, minimum `(n+1)^2 − 1` moves; Blocks World = `n` blocks.
- **Acceptance:** for each puzzle, a test proves the reference solver actually reaches the goal
  across a range of N and across randomized start/target variants; illegal-move detection reports
  the *first* offending index; existing Hanoi tests stay green. `pytest -q` all passing.

### Phase 2 — Puzzle & prompt layer
- **Deliverables:** `puzzles/instances.py` (seeded generators over N per puzzle, every instance
  validated solvable at creation); `puzzles/prompts.py` (prompt text + a strict, machine-parseable
  answer format — moves as an explicit list, matching the paper's `<answer>`/moves convention);
  `puzzles/conditions.py` enumerating the six pre-registered conditions (direct, extended/
  self-reflective, algorithm-given, explicit state-table, stepwise simulator feedback,
  tool/code execution). For reproduction you'll use conditions 1–3; 4–6 are the extension.
- **Acceptance:** golden-file tests pin the exact prompt text per (puzzle, N, condition) so
  prompt drift is caught; every generated instance passes its simulator's solvability check.

### Phase 3 — Parsing & scoring
- **Deliverables:** `parsing/extract.py` robustly pulls a move sequence from the final answer
  *and* (separately) from the reasoning trace, returning a clear "unparseable" signal rather than
  guessing. `metrics/accuracy.py` scores a parsed sequence against the simulator: exact-solve
  (reached goal) and step-level (valid-prefix fraction).
- **Acceptance:** unit tests over hand-written good/malformed/empty outputs; a malformed answer is
  tagged **parser failure**, never silently scored 0 as if it were a reasoning failure.

### Phase 4 — Model client layer
- **Deliverables:** `models/base.py` interface returning `{text, trace, usage(prompt/completion/
  reasoning tokens), stop_reason}`; `models/deepseek.py` for R1 (capture `reasoning_content`) and
  V3; `models/mock.py`; `models/cache.py` content-addressed on prompt+params. Retries with
  backoff; a hard per-run **spend cap**.
- **Acceptance:** the full pipeline runs end-to-end on `MockModel` with no network; a cached call
  is served from disk on the second invocation (assert zero second API hit).

### Phase 5 — Experiment runner
- **Deliverables:** `runner/run.py` driven by a `configs/experiments/*.yaml` (puzzle, N range,
  condition, model role, k samples, token budget, seed). Resumable (skips cached), writes raw
  JSONL via `runner/record.py`. Each record carries: ids, puzzle, N, condition, model, seed,
  full output, trace, token usage, stop reason, **failure-type tag**, and simulator scoring.
- **Acceptance:** a dry-run config over Mock produces a complete, schema-valid JSONL; killing and
  re-running resumes without duplicate API calls.

### Phase 6 — Core reproduction experiments + figures
Reproduce the paper's central results from the raw store (`analysis/figures.py`):
- **Accuracy collapse** (Fig. 5/6 top): accuracy vs N per puzzle — expect a sharp drop to ~0
  past a puzzle-specific threshold.
- **Non-monotonic thinking effort** (Fig. 6 bottom): reasoning-token count vs N — expect it to
  rise then *fall* near the collapse point, despite budget remaining (the counter-intuitive
  scaling limit). Confirm the budget was *not* exhausted where tokens drop.
- **Three regimes** (Fig. 4): thinking (R1) vs non-thinking (V3) under matched compute — non-
  thinking wins at low complexity, thinking wins at medium, both collapse at high.
- **Algorithm-given** (Fig. 8, condition 3): providing the solution algorithm does **not** move
  the collapse point much — the tell that the bottleneck is execution/verification, not planning.
- **Trace analysis** (Fig. 7): position (normalized) and correctness of intermediate solutions
  within the trace — "overthinking" at low N (correct-early then wanders), correct-late at medium
  N, no recovery at high N.
- **First-failure move** (Fig. 9): where in the sequence the first illegal move appears vs N.
- **Acceptance:** each figure regenerates deterministically from JSONL; the qualitative shape
  matches the paper. Start at `k=3`, small N, to validate shapes cheaply before scaling to `k=25`.

### Phase 7 — Stress-test the findings ("test it totally")
This is where you go beyond redrawing curves and actually *probe* whether the claims hold:
- **Failure-type decomposition:** re-plot accuracy after removing parser/timeout/budget failures.
  Does the collapse survive when only genuine reasoning failures count? (It should — proving it's
  real, not an artifact of answer-format brittleness. This directly addresses the main published
  critique of the base paper.)
- **Budget check:** at the collapse point, confirm models stopped *below* the token limit (the
  token-drop is a choice, not truncation).
- **Prompt-template sensitivity:** ≥2 phrasings per condition; collapse threshold should be stable.
- **Contamination guard:** randomized start/target pegs and instance variants; results shouldn't
  hinge on the canonical textbook instance.
- **Seed/sample variance:** report confidence bands, not single runs.
- **Acceptance:** a short `results/robustness.md` stating, per claim, whether it replicated and
  under what caveats.

### Phase 8 — Reproduction report + handoff to the extension
- **Deliverables:** `results/reproduction_report.md` — a table of *each base-paper claim →
  reproduced? → caveat*. Then the bridge: the same raw store already contains the traces and
  simulator scoring your extension needs (state-tracking error, verifier calibration, search-
  fixation, valid-prefix), so H1–H4 become metrics over existing data, and only H5 + the
  mechanistic probing (local open-weight model) require new runs.
- **Acceptance:** report committed; a one-page note maps each of H1–H5 to the metric/experiment
  that will test it, reusing this harness.

---

## 4. Findings-to-verify checklist

| # | Base-paper claim | Reproduce via | Metric | Counts as reproduced when |
|---|---|---|---|---|
| 1 | Accuracy collapses to ~0 past a complexity threshold | Phase 6, cond. 1 | exact-solve accuracy vs N | sharp drop to <10% at a stable N, ≥25 instances, still solvable |
| 2 | Reasoning effort *drops* near collapse despite budget left | Phase 6 | reasoning tokens vs N + stop reason | tokens rise then fall while stop≠length-limit |
| 3 | Three regimes (non-think < / think > / both collapse) | Phase 6, R1 vs V3 | accuracy vs N, matched compute | all three regions visible per puzzle |
| 4 | Algorithm in the prompt doesn't fix collapse | Phase 6, cond. 3 | collapse threshold shift | threshold barely moves vs cond. 1 |
| 5 | Overthinking early, correct-late mid, no-recovery high | Phase 6 | intermediate-solution position/correctness | pattern matches across N regimes |
| 6 | First-failure move varies non-monotonically with N | Phase 6 | first-invalid index vs N | reproduced per puzzle |
| 7 | Collapse is real, not a formatting artifact | Phase 7 | accuracy after failure-type filtering | collapse persists on reasoning-only failures |

---

## 5. Engineering standards (apply throughout)

- **JSONL record schema** is fixed early and versioned; adding fields is fine, renaming is not.
- **Seeds** for instance generation and sampling are in the config and logged per record.
- **Cost guardrails:** per-run spend cap; `--dry-run` on Mock; start small-N, small-k.
- **CI:** `pytest -q` green is the gate for every commit; simulators are the non-negotiable core.
- **Reproducibility:** any figure regenerates from the committed configs + raw store with one
  command; no manual steps, no notebook-only state.
- **Never edit the frozen pre-registration** to match results.

---

## 6. Your immediate next step

You already have the Hanoi simulator and its tests passing. **Start Phase 1** — add the Checker
Jumping and Blocks World simulators. Paste this into Claude Code:

> "Read `IMPLEMENTATION_PLAN.md` and `pre_registration.md`. We're on **Phase 1**. Using
> `simulators/hanoi.py` as the reference for style and rigor, implement `simulators/checker_jumping.py`
> and `simulators/blocks_world.py` with the same public functions, plus a shared `Simulator`
> protocol in `simulators/base.py`. Write `tests/test_checker_jumping.py` and
> `tests/test_blocks_world.py` first (test the reference solver reaches the goal across N and
> across variants, and that illegal-move detection reports the first bad index). Keep all existing
> tests green. Stop when `pytest -q` passes so I can review and commit."
