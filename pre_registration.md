# Pre-Registration — Mechanistic Explanation of Reasoning Collapse in LRMs

**Frozen on:** _[fill in date when you commit this — e.g. 2026-07-13]_
**Rule:** Once frozen, do not edit hypotheses, metrics, or thresholds. If something
must change, add a dated "Deviation" note at the bottom instead. This is what makes
the study confirmatory rather than fitted after the fact — reviewers weight it heavily.

## Research question
When LRMs fail on compositional planning tasks, is collapse primarily caused by
failure to maintain and verify task state — rather than insufficient reasoning
length, lack of algorithm knowledge, or inadequate sampling?

## Hypotheses (directional, falsifiable)
- **H1** State-tracking degradation precedes final-answer collapse.
  *Falsified if* wrong final answers routinely occur with no intermediate state error,
  or state-error rate does not rise with complexity.
- **H2** Search fixation follows the first corrupted state (repeated prefixes /
  near-duplicate plans / low diversity after the first error).
  *Falsified if* failed traces stay diverse and explore distinct valid alternatives.
- **H3** Self-verification decouples from simulator truth near the threshold
  (rising false-accept / false-reject).
  *Falsified if* self-checks stay well-calibrated even when final plans fail.
- **H4** Algorithm access alone does not remove high-complexity collapse.
  *Falsified if* algorithm-given prompting eliminates collapse across tasks.
- **H5** Externalized state feedback selectively repairs collapse (more than longer
  CoT or generic self-reflection, under matched token budget).
  *Falsified if* external feedback gives no advantage over ordinary prompts.

## Metrics (all computed against the simulator)
- **State-tracking error** — first divergence between stated state and simulator
  state implied by the model's own moves (token pos, move index, normalized pos).
- **Verification failure** — false-accept / false-reject rates vs simulator truth.
- **Search fixation** — repeated-prefix rate, normalized edit distance between
  candidates, # unique valid partial plans after first error.
- **Valid prefix length** — max consecutive legal moves before first illegal move.
- **Collapse threshold** — smallest N with final accuracy < 10% over >= 25 instances,
  task still solvable, budget not exhausted.
- **Recovery rate** — fraction reaching a correct solution after the first error.

## Design
- **Tasks:** Tower of Hanoi, Checker Jumping, Blocks World. (River Crossing excluded —
  standard parameterizations include unsolvable instances.)
- **Models:** DeepSeek-R1 (LRM w/ trace) · DeepSeek-V3 (non-reasoning baseline) ·
  DeepSeek-R1-Distill-Qwen-1.5B (open-weight, mechanistic probing).
- **Conditions:** (1) direct solve, (2) extended/self-reflective, (3) algorithm-given,
  (4) explicit state-table, (5) stepwise simulator feedback, (6) tool/code execution.
- **Scope note (1-month compressed plan):** mechanistic work is on Hanoi + the 1.5B
  model only; Blocks World and Checker Jumping are behavioral-only.

## Evidence standard
Trace analysis is **behavioral**, never called "mechanistic." A mechanistic claim
requires causal intervention on an open-weight model: task state decodable pre-collapse,
degrading near the first error, and correcting it (patching / state injection) improves
recovery vs a matched control.

## Positioning
Claim only: *in controlled stateful planning tasks, LRMs exhibit a measurable collapse
mode where internal state maintenance and verification fail before or during
final-answer failure.* Do **not** claim "LRMs cannot reason."

## Controls (against the main confounders)
Validate every instance for solvability · separate parser/timeout/budget failures from
reasoning failures · multiple prompt templates · log token budgets and stop reasons ·
randomized puzzle variants · compare final-answer-only vs step-level scoring.

---
## Deviations (append-only, dated)
- _(none yet)_
