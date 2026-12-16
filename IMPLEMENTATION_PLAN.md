# Implementation Plan — Checking Against a Corrupted Map

**Paper:** *Checking Against a Corrupted Map: Why Reasoning Models' Self-Verification Cannot
Catch Their Own State-Tracking Errors.*
**Version:** 2 (2026-12-17). Supersedes `archive/IMPLEMENTATION_PLAN_v1_superseded.md`, which
planned a reproduction of *The Illusion of Thinking* across three tasks and six conditions.
**Source of truth for the science:** `pre_registration.md` (v2). If this plan and the
pre-registration ever disagree, the pre-registration wins.

The question the code must answer: when a model accepts an illegal move, does its verdict follow
its own (possibly wrong) belief about the state, or the true state? Everything below exists to
score each verdict against **two** references — the simulator's true state `s_k` and the model's
stated belief `b_k` — and to manipulate those two independently.

---

## 0. Working method (unchanged from v1)

1. **One phase = one Claude Code session = one focused commit.** Finish when the phase's
   acceptance bar passes, commit, stop.
2. **Test-driven, simulator-first.** Simulators are the oracle; they are tested hardest and stay
   green forever.
3. **The pre-registration is frozen.** Never edit it to fit results; append a dated Deviation.
4. **Separate failure types everywhere:** reasoning failure · unparseable output · API/timeout.
   (Budget truncation is designed out by the one-move-per-turn protocol, but stop reasons are
   still logged.)
5. **Determinism where possible, logged where not:** seeds, temperature, budget, stop reason on
   every call.
6. **Cache every model response** (content-addressed: hash of messages + params → response).
7. **Raw first, derived later:** persist raw turns as JSONL; all metrics are computed offline from
   the raw store.
8. **Mock before money:** every phase up to the pilot runs end-to-end on `MockModel` with zero
   API spend.

**Session-start prompt template:**
> "Read `CLAUDE.md`, `IMPLEMENTATION_PLAN.md` and `pre_registration.md`. We are on **Phase N**.
> Implement only Phase N's deliverables. Write tests first, keep all existing tests green, and
> stop when the acceptance bar passes so I can review and commit."

---

## 1. Target repository layout

```
code/
  pre_registration.md          # FROZEN v2
  IMPLEMENTATION_PLAN.md       # this file
  CLAUDE.md
  archive/                     # superseded v1 plan + pre-registration (history only)
  configs/
    models.yaml                # role -> endpoint/params (lrm, baseline, open_weight)
    experiments/exp1.yaml ...  # one config per experiment
  simulators/                  # GROUND TRUTH
    base.py                    # Simulator protocol
    hanoi.py                   # extended: arbitrary start/goal + BFS solver + legal_moves
    blocks_world.py
  puzzles/
    instances.py               # seeded, solvable, random start/goal; stores L_opt
    rules.py                   # ONE spec -> rule text shown to the model (2 templates)
    turn_format.py             # render + parse: belief / move / verdict / next state
    injection.py               # Exp 2 context builder (state line x authorship x distance)
  models/
    base.py                    # .chat(messages, **params) -> {text, trace, usage, stop}
    deepseek.py                # R1 (reasoning_content) + V3
    mock.py                    # scripted behaviours, incl. belief drift (see Phase 3)
    cache.py                   # content-addressed response cache
    budget.py                  # hard spend cap + token accounting
  runner/
    episode.py                 # one-move-per-turn loop, stop rules, feedback hooks
    feedback.py                # F0 none, F1 legality, F2 state, F3 both, R think-longer
    branch.py                  # branch queries on a COPY of the context
    record.py                  # versioned JSONL schema
    run.py                     # config-driven, resumable
  metrics/
    verdicts.py                # 2x2 cell classification, BAR, FAR/FRR
    injection.py               # IFR
    runs.py                    # L, L/L_opt, recovery, re-error, N*
  analysis/
    stats.py                   # mixed models, bootstrap, Holm
    figures.py                 # regenerate Figures 1-6 from the raw store
  tools/
    label_turns.py             # hand-labelling CLI for parser validation (kappa)
  mech/                        # Experiment 5 only (Phase 9)
    activations.py  probes.py  steering.py  patching.py
  results/                     # raw JSONL (gitignored) + figures/ (committed)
  tests/
```

---

## 2. Phases

Each phase lists deliverables and an acceptance bar. Do not advance until the bar is met.
Time estimates assume ~10 hours/week.

### Phase 0 — Freeze (today, 10 minutes)
- Commit `pre_registration.md` v2; write the commit hash into its "Frozen on" line; commit again.
- Optional: register it on OSF Registries with an embargo.
- **Acceptance:** the frozen hash is recorded in the file.

### Phase 1 — Simulators (≈1 week)
- **`simulators/hanoi.py` (extend, do not break):**
  - `is_goal_state(state, goal)` for arbitrary goals (keep the existing `is_goal`).
  - `legal_moves(state)` → list of legal moves; `all_moves()` → all 6 (src, dst) pairs.
  - `random_state(n, rng)` → any of the 3^n valid configurations.
  - `solve(start, goal)` → a shortest move list via BFS (3^10 = 59,049 states at N = 10 is fine);
    must agree with `optimal_solution` on canonical instances.
- **`simulators/blocks_world.py`:** same public shape; state = tuple of stacks (bottom→top),
  move = (block, destination) with "table" as a destination; `legal_moves`, `random_state`,
  `solve` (BFS or A* with an admissible heuristic; must return optimal length).
- **`simulators/base.py`:** a `Simulator` Protocol both modules satisfy
  (`is_legal_move`, `apply_move`, `legal_moves`, `all_moves`, `is_goal_state`, `solve`,
  `validate_sequence`, `random_state`, `pretty`).
- **Acceptance:** `solve` reaches the goal for random start/goal pairs across N and is never
  longer than a brute-force check on small N; illegal-move detection reports the first bad index;
  all existing Hanoi tests still green. Blocks World A* is optimal (matches BFS up to n = 7);
  solve times at n = 12 have a median under 10 s, and the tail is acceptable because solving is
  offline.

### Phase 2 — Instances, rules and the turn format (≈1 week)
- `puzzles/instances.py`: seeded generator of (start, goal, L_opt) per task × N; rejects
  start == goal; every instance solved at creation. The instance generator must never reject or
  resample an instance because it is slow to solve; doing so would bias the instance set toward
  easy puzzles. Use a per-instance solve cap of 10 minutes. Record solve time per instance, and
  report how many hit the cap, per task × N. Any instance that hits the cap is excluded and
  counted, and the count goes in the paper.
- `puzzles/rules.py`: rule text generated from the same spec the simulator uses; two
  independently worded templates.
- `puzzles/turn_format.py`: the four-field turn —
  `BELIEF: … / MOVE: … / VERDICT: legal|illegal / NEXT: …` — with `render()` and a strict
  `parse()` that returns either a typed `Turn` or an `Unparseable(reason)` (never a guess).
  The state notation must round-trip: `parse(render(state)) == state`.
- **Acceptance:** golden-file tests pin the exact prompt text per (task, N, template);
  round-trip tests for every state notation; malformed turns return `Unparseable`.

### Phase 3 — Model layer with a scripted mock (≈1 week)
- `models/base.py`, `models/deepseek.py` (capture R1's `reasoning_content`), `models/cache.py`,
  `models/budget.py` (hard spend cap; abort the run when exceeded).
- `models/mock.py` — the key test fixture. Scripted behaviours:
  - `perfect`: always the optimal move, correct belief, correct verdict.
  - `belief_drift(k, verdicts="belief")`: from turn k writes a wrong belief and gives verdicts
    that are correct *for that wrong belief* (ground truth: BAR = 1).
  - `belief_drift(k, verdicts="truth")`: same wrong belief, verdicts correct for the *true*
    state (ground truth: BAR = 0).
  - `rule_failure(rate)`: correct belief, randomly wrong verdicts.
  - `garbled(rate)`: unparseable turns.
- **Acceptance:** each mock behaviour produces exactly its specified output; a cached call makes
  zero network requests on the second invocation; the spend cap aborts cleanly.

### Phase 4 — Harness: episodes, feedback, branch queries (≈1–2 weeks)
- `runner/episode.py`: one move per turn; the model's own outputs are carried forward;
  stop at goal, at 3 × L_opt turns, at 5 consecutive illegal moves, or at a configured
  hard turn cap. Context policy is a config option: `full` (default) or `last_k` (rules + last K
  turns). Any use of `last_k` in a real run must be logged as a deviation.
- `runner/feedback.py`: F0, F1, F2, F3, R as message hooks after each move.
- `runner/branch.py`: deep-copies the context, asks "Is move m legal now?", records the answer,
  and **never** writes into the main run. Selects m from the disagreement set
  (`legal(b_k, m) != legal(s_k, m)`); records when the set is empty.
- `runner/record.py`: versioned JSONL schema — one record per turn and per branch query, with
  ids, task, N, instance seed, template, model, condition, raw text, trace, usage, stop reason,
  parsed fields, failure code, `s_k`, and the feedback shown.
- `runner/run.py`: config-driven and resumable (skips cached work).
- **Acceptance:** on the mock, a full episode reproduces the scripted trajectory; branch queries
  leave the main transcript byte-identical (test this explicitly); kill-and-resume makes no
  duplicate calls.

### Phase 5 — Metrics, tested against the mock's known answers (≈1 week)
- `metrics/verdicts.py`: classify each verdict into the cells of paper §5.1; BAR, FAR, FRR,
  split before/after the first state error.
- `metrics/injection.py`: IFR. `metrics/runs.py`: L, L/L_opt, recovery, re-error, N*.
- **Acceptance (the most important tests in the repo):**
  `belief_drift(verdicts="belief")` → BAR = 1.0; `belief_drift(verdicts="truth")` → BAR = 0.0;
  `rule_failure` → BAR ≈ 0.5 with large n; `perfect` → empty disagreement set. If the metrics
  can't recover the mock's known truth, nothing downstream can be trusted.

### Phase 6 — Pilot: the gate before spending money (≈1 week)
- Run Hanoi N = 3–6, R1 and V3, both templates, ~5 instances per cell, F0 only.
- Measure and write to `results/pilot_report.md`:
  1. **Cost per run vs N.** Context grows every turn, so input tokens grow ~quadratically with
     run length. Project the full-study cost. If over budget: choose a hard turn cap or
     `last_k` context, and log it as a deviation **before** Phase 7.
  2. **Disagreement-set yield** per run: will ≥ 200 disagreement verdicts per model × task be
     reachable? If not, plan more branch queries or larger N (deviation).
  3. **Parser validity:** label 200 stratified turns with `tools/label_turns.py`;
     require kappa ≥ 0.9 on belief, move and verdict.
  4. **Variance:** if higher than assumed, raise instances per cell to 40 (deviation).
- **Acceptance:** pilot report committed; every decision taken is logged as a dated deviation.

### Phase 7 — Experiments 1 and 2 (≈3 weeks) → arXiv v1
- `configs/experiments/exp1.yaml`: both tasks, full N ladders, R1 + V3 + R1-Distill-7B,
  25 instances × 2 templates, F0, branch queries after the first state error.
- `puzzles/injection.py` + `exp2.yaml`: contexts from correct simulator histories;
  state line {true, off-by-1, off-by-2, none} × authorship {self, user} × distance {0, 5};
  query moves from the injected state's disagreement set.
- `analysis/stats.py` for H1 and H2 exactly as pre-registered; Figures 1–3.
- **Acceptance:** H1/H2 tables filled from frozen scripts; arXiv v1 posted with results,
  whatever they are.

### Phase 8 — Experiments 3 and 4 (≈2–3 weeks)
- Exp 3: branch natural Exp 1 runs at the first state error into true-state / neutral / nothing.
- Exp 4: F0, F1, F2, F3, R with per-instance token caps at the median of R.
- **Acceptance:** H3/H4 tables and Figure 4 filled from frozen scripts.

### Phase 9 — Experiment 5, mechanistic (≈3–4 weeks; Kaggle 2×T4)
- Add `torch`, `transformers`, and `nnsight` or `transformer-lens` to requirements only now.
- `mech/activations.py`: residual stream at the last token before each verdict, every layer.
- `mech/probes.py`: per-disk 3-way linear probes; targets b and s; control tasks with random
  disk-to-label maps; 5 seeds; retrained per token position.
- `mech/steering.py`: four arms — targeted, matched-norm-no-legality-change, random,
  wrong-layer; outcome = verdict-flip rate.
- `mech/patching.py`: state-line tokens from Exp 2 true contexts into corrupted contexts, per
  layer; report well-formedness; count restorations only among well-formed outputs.
- Keep logic in modules; the Kaggle notebook only calls them.
- **Acceptance:** H5 table and Figures 5–6; a null result is reported as null.

### Phase 10 — Freeze data, figures, release (≈1 week)
- One command regenerates every number and figure from the raw store.
- Anonymized code + cached responses for review; appendix material exported (prompts, turn
  format, parser rules, exclusions per cell, compute and API cost).

---

## 3. Engineering standards

- JSONL schema is versioned; add fields freely, never rename.
- Seeds in configs and in every record.
- Spend cap on by default; `--dry-run` uses the mock.
- `pytest -q` green is the gate for every commit.
- No notebook-only state: notebooks call modules.
- Never edit the frozen pre-registration; append deviations.

---

## 4. Immediate next step

Do Phase 0 now. Then start Phase 1 with:

> "Read `CLAUDE.md`, `IMPLEMENTATION_PLAN.md` and `pre_registration.md`. We are on **Phase 1**.
> Extend `simulators/hanoi.py` with `is_goal_state`, `legal_moves`, `all_moves`,
> `random_state` and a BFS `solve(start, goal)` without changing existing behaviour. Then
> implement `simulators/blocks_world.py` with the same public shape and a shared `Simulator`
> protocol in `simulators/base.py`. Write the tests first: `solve` must reach the goal and be
> optimal on random start/goal pairs, must agree with `optimal_solution` on canonical Hanoi,
> and illegal-move detection must report the first bad index. Keep all existing tests green and
> stop when `pytest -q` passes."
