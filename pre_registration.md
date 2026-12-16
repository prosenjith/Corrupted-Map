# Pre-Registration — Checking Against a Corrupted Map
## Why Reasoning Models' Self-Verification Cannot Catch Their Own State-Tracking Errors

**Version:** 2
**Frozen on:** 2026-12-17 — commit this file before any model call, and record the commit hash here: `e254a0b`
**Supersedes:** v1 (`archive/pre_registration_v1_superseded.md`). v1 was never used to collect
data. The topic was narrowed on 2026-12-17 after a literature check found that the original H1
(state is lost before collapse) was already shown by Pereira & Zuidema (2026, arXiv:2608.07077).

**Rule:** Once frozen, do not edit hypotheses, metrics, thresholds or tests. Any change goes in
the dated, append-only "Deviations" section at the bottom.

---

## Research question
When a reasoning model accepts an illegal move, is it checking the rules against the wrong state
(belief-grounded failure), or applying the rules wrongly (rule-check failure)?

## Thesis
Self-verification is computed against the model's belief about the state, not the true state.
A drifted belief therefore makes the checker certify illegal moves, so self-checking cannot
catch the state errors that drive collapse.

## Definitions
- `s_k` — true state at turn k: the simulator applied to the model's own moves.
- `b_k` — stated belief at turn k: the full state the model writes at the start of the turn.
- **State error** at turn k: `b_k != s_k`.
- **Disagreement set** at turn k: moves m with `legal(b_k, m) != legal(s_k, m)`.
- **BAR** (belief-agreement rate): share of verdicts on disagreement-set moves where
  verdict == `legal(b_k, m)`.
- **IFR** (injection-following rate): share of verdicts that match legality under an injected
  state, among queries where injected and true legality differ.
- **Recovery rate:** share of runs with a state error that still reach the goal.
- **Re-error rate:** share of the next 10 moves after a feedback message that are illegal.
- **Valid prefix length L:** consecutive legal moves from the start; also L / L_opt.
- **Collapse threshold N\*:** smallest N with accuracy < 10% over >= 25 eligible instances
  (solvable, not ended by API error).

## Hypotheses (directional, falsifiable)
- **H1 — Belief-grounded verdicts.** BAR > 0.5.
  *Falsified if* BAR <= 0.5 (verdicts track truth at least as often as belief).
- **H2 — Injection.** For user-given corrupted state lines, IFR > 0.5, even though the true
  move history is in context.
  *Falsified if* IFR <= 0.5.
- **H3 — Restoration.** After the first natural state error, a true-state message raises
  verification accuracy over an equal-length neutral message.
  *Falsified if* the true-state arm is not higher.
- **H4 — Feedback asymmetry.** At a matched token budget, state-only feedback (F2) gives higher
  recovery than legality-only feedback (F1), and F1 gives a higher re-error rate than F2.
  *Falsified if* F2 recovery <= F1 recovery, or F1 re-error <= F2 re-error.
- **H5 — Mechanistic.** Steering the internal state representation toward a state that flips the
  queried move's legality flips verdicts more often than (a) matched-norm steering that leaves
  legality unchanged, (b) a random direction of the same norm, and (c) the same vector at a layer
  where probes are at chance.
  *Falsified if* targeted steering does not beat all three controls at any layer band.

## Design
- **Tasks:** Tower of Hanoi, flat-to-flat (random start and goal), N = 3–10; Blocks World,
  random start and goal, N = 4–12. Checker Jumping and River Crossing are out of scope.
- **Models:** DeepSeek-R1 (`deepseek-reasoner`), DeepSeek-V3 (`deepseek-chat`),
  DeepSeek-R1-Distill-Qwen-7B (open weights; falls back to 1.5B only with a logged deviation).
- **Protocol:** one move per turn. Each turn the model writes: belief, move, verdict, next state.
  Its own outputs are carried forward uncorrected unless the condition says otherwise.
- **Instances:** >= 25 solvable instances per task × N; 2 independently written prompt
  templates; fixed seeds; every response cached; stop reason and token usage logged.
- **Experiment 1 (H1):** no-feedback runs to the goal, to 3 × L_opt turns, or to 5 consecutive
  illegal moves. Branch queries from the disagreement set at up to 5 turns per run after the first
  state error, asked in a copy of the context and never added to the main run.
  Target: >= 200 disagreement verdicts per model × task (add branch queries until reached).
- **Experiment 2 (H2):** contexts built from correct simulator histories. Factors: state line
  {true, corrupted by 1, corrupted by 2, none} × authorship {model's own previous turn, user} ×
  distance {just before query, 5 turns earlier}. Query moves drawn from the disagreement set of
  the injected state. 25 instances × 2 templates × 4 sizes × 16 cells per model.
- **Experiment 3 (H3):** branch natural runs at the first state error into {true-state message,
  equal-length neutral message, nothing}. Rule text identical. Outcome: verification accuracy on
  the following branch queries and the next 10 moves.
- **Experiment 4 (H4):** conditions F0 none, F1 legality only, F2 state only, F3 both,
  R "think longer" (no feedback, instruction to check carefully). Total generated tokens per run
  capped at the median of R on the same instance.
- **Experiment 5 (H5):** Hanoi only, R1-Distill-Qwen-7B. Per-disk linear probes (3-way) at the
  last token before each verdict, every layer; trained at N = 3–5 before any state error; fit to
  both belief and truth targets; selectivity over control tasks with random disk-to-label maps;
  5 seeds; probes retrained per token position. Steering arms: targeted, matched-norm-no-legality-
  change, random, wrong-layer. Patching at state-line tokens using Experiment 2 contexts; report
  well-formedness and count restorations only among well-formed outputs.

## Analysis
- Mixed-effects models with random intercepts for instance and template.
- 95% bootstrap intervals over instances, 10,000 resamples.
- Holm correction across H1–H5 at family-wise alpha = 0.05; everything else exploratory.
- H1: intercept test of "verdict matches belief" against 0.5, per model × task.
  Primary support requires R1 on both tasks.
- H2: same model with authorship and distance as fixed effects.
- H3: paired by run, true-state arm vs neutral arm.
- H4: recovery F2 vs F1; re-error F1 vs F2; both intervals must exclude zero.
- H5: permutation test over instances, targeted vs each control.
- Robustness: all primary results per template; H1 also split into own-move verdicts vs branch
  queries.

## Controls
- One specification generates both the simulator and the rule text.
- Every instance is solved before use.
- Failure codes per turn: well-formed / unparseable / API error. Unparseable turns get one
  logged retry with a format reminder. Unrecovered runs are reported separately and never
  counted as reasoning failures. Cells with > 10% exclusions are flagged.
- Parser must reach Cohen's kappa >= 0.9 on belief, move and verdict fields over 200
  hand-labelled turns (stratified by task, N, model) before any metric is reported.
  Secondary R1 self-check parser: kappa >= 0.8.
- If pilot variance is higher than assumed, raise instances per cell to 40 before the main run
  (log as a deviation).

## Evidence standard
Behavioral results (Experiments 1–4) support claims about behavior only. A mechanistic claim
requires H5: causal steering beating all controls. Probe results alone are correlational.

## Positioning
Claim only: in controlled, deterministic planning tasks, LRM self-verification is grounded in
the model's own state belief. Do not claim LRMs cannot reason or verify in general.
A result where most false accepts are rule failures is reported as the finding.

---
## Deviations (append-only, dated)
- 2026-12-17 — Instance summary shows wide within-N spread of L_opt for Hanoi (e.g. N = 9:
  4–469). All outcomes will additionally be reported by L_opt bins, and log(L_opt) is added as a
  covariate to the mixed-effects models. Logged before any model call.
- 2026-12-17 — Blocks World L_opt stays ≤ 19 up to N = 12. If accuracy never falls below 10%
  within the ladder, N* is reported as "> 12". Logged before any model call.
