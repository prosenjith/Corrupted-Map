# Checking Against a Corrupted Map
 
**Why Reasoning Models' Self-Verification Cannot Catch Their Own State-Tracking Errors**
 
Prosenjith Roy Shuvo · Independent researcher, Dhaka, Bangladesh · royprosenjith@gmail.com
 
> **Status (December 2026): pre-registered, no results yet.** The hypotheses and analysis plan were frozen in commit [`e254a0b`](https://github.com/prosenjith/Corrupted-Map/commit/e254a0b701513c613b39a9837eb4269fd7976b82) before any model was run. The simulators, puzzle instances, prompts and parser are built and tested. The title states the thesis under test, not a finding.
 
## The question
 
Large reasoning models check their own work constantly ("wait, is that move legal?"), yet they still fail on long planning puzzles. Prior work reports that models build an internal representation of the puzzle state and then lose it as they reason (Pereira & Zuidema, 2026). That raises a further question: **why don't the model's own checks notice?**
 
When a model approves an illegal move, one of two things went wrong:
 
- **Belief-grounded failure:** it applied the rules correctly, but to the wrong state.
- **Rule-check failure:** it applied the rules incorrectly.
 
This project tests the first explanation. If it is right, a model whose picture of the puzzle has drifted will approve moves that fit the drifted picture, so more self-checking cannot expose the error.
 
**Why it matters:** if self-checks inherit the model's own state errors, long-running AI agents need an external source of *state*, not only an external judge of their *actions*. A reasoning trace that says "checked: legal" would show consistency with the model's belief, not correctness.
 
## The idea in one example
 
Tower of Hanoi, three disks (1 is the smallest). Pegs are listed bottom to top, and the model has lost track of disk 2:
 
| | State | Is `A->B` legal? |
|---|---|---|
| True state (simulator) | `A: [3] \| B: [2] \| C: [1]` | **No:** disk 3 would land on disk 2 |
| Model's stated belief | `A: [3, 2] \| B: [] \| C: [1]` | **Yes:** disk 2 moves to an empty peg |
 
The two references disagree, so the model's verdict is informative:
 
- "Legal" follows the **belief**.
- "Illegal" follows the **truth**.
 
The main measure, the **belief-agreement rate (BAR)**, is the share of verdicts that follow the belief across all such disagreements. The thesis predicts BAR > 0.5.
 
## Method
 
Models play **Tower of Hanoi** (3–10 disks) and **Blocks World** (4–12 blocks) from random start states to random goals, one move per turn. Each turn, the model writes four lines:
 
```text
BELIEF:  A: [3, 2] | B: [] | C: [1]
MOVE:    A->B
VERDICT: legal
NEXT:    A: [3] | B: [2] | C: [1]
```
 
Every verdict is scored twice: against the simulator's true state and against the model's stated belief. Playing one move per turn also keeps each answer short, which addresses the criticism that earlier "collapse" results partly reflected output-length limits.
 
**Planned models:** DeepSeek-R1 (reasoning), DeepSeek-V3 (non-reasoning baseline) and DeepSeek-R1-Distill-Qwen-7B (open weights, needed for Experiment 5).
 
### Hypotheses
 
| | Experiment | Prediction | Falsified if |
|---|---|---|---|
| **H1** | **Decomposition:** score verdicts where belief and truth disagree | Verdicts follow belief | BAR ≤ 0.5 |
| **H2** | **Injection:** insert a wrong state line into a correct move history | Verdicts follow the inserted state | They follow it no more than half the time |
| **H3** | **Restoration:** give the true state after the first natural error | Verification accuracy improves | No better than a neutral message of equal length |
| **H4** | **Feedback:** compare "here is the true state" with "that move was illegal", at a matched token budget | State feedback gives more recoveries and fewer repeat errors | Either advantage is absent |
| **H5** | **Steering:** shift the model's internal state representation | Verdicts shift with it | Targeted steering does not beat all three controls |
 
H1–H4 are behavioral. **Only H5 can support a mechanistic claim.** Its controls are a matched-size shift that leaves the move's legality unchanged, a random direction, and a layer that carries no decodable state. Probe accuracy alone will be reported as correlational.
 
If most errors turn out to be rule-check failures, that will be reported as the finding.
 
### Safeguards
 
- **Frozen plan.** Changes go in a dated, append-only log in [`pre_registration.md`](pre_registration.md). There are two so far, both logged before any model call.
- **No selection for easy puzzles.** Every instance is solved for its optimal length, and none is replaced for being hard to solve.
- **Failures kept separate.** Unparseable output and API errors are never counted as reasoning failures.
- **Validated parser.** It must reach Cohen's κ ≥ 0.9 against 200 hand-labelled turns before any metric is reported.
- **Statistics fixed in advance.** Mixed-effects models, bootstrap confidence intervals, and Holm correction across the five hypotheses.
 
## Scope
 
The claim is limited to deterministic, fully observable planning puzzles. This project does **not** claim that reasoning models cannot reason, or that they cannot verify in general. A stated belief is also only a behavioral proxy for what the model represents internally, which is why H5 tests the representation directly.
 
## Progress
 
| Stage | Status |
|---|---|
| Pre-registration | Frozen 17 December 2026 |
| Simulators with optimal solvers | Done |
| 425 solved puzzle instances, two prompt templates, turn parser | Done |
| Model interface, experiment runner, metrics | Next |
| Pilot: cost, parser validation, variance | Planned |
| Experiments 1–2, then 3–4 (behavioral) | Planned |
| Experiment 5 (mechanistic) | Planned |
 
## Run the code
 
You need a recent Python 3 (tests pass on 3.13). No GPU or API key is required at this stage.
 
```bash
git clone https://github.com/prosenjith/Corrupted-Map.git
cd Corrupted-Map
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q
```
 
The puzzle instances are already in `data/instances/`. To regenerate them, run `python -m puzzles.instances`, which can take ten minutes or more because a few Blocks World puzzles are slow to solve optimally.
 
## Where to look
 
| Path | Contents |
|---|---|
| [`pre_registration.md`](pre_registration.md) | **Start here:** definitions, hypotheses, design, analysis plan, deviations |
| [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md) | Build plan and acceptance criteria for each phase |
| [`simulators/`](simulators) | Ground-truth rules and optimal solvers for both puzzles |
| [`puzzles/`](puzzles) | Instance generator, prompt text, turn format and parser |
| [`data/instances/`](data/instances) | The 425 puzzles with optimal solutions, and a [difficulty summary](data/instances/summary.md) |
| [`tests/`](tests) | Test suite, including exact copies of the prompts in `tests/golden/` |
| [`archive/`](archive) | The superseded first version of the plan, kept for transparency |
 
## Closest prior work
 
- **Pereira & Zuidema (2026)**, [arXiv:2608.07077](https://arxiv.org/abs/2608.07077). Models lose their internal Tower of Hanoi state while reasoning. This is the project's starting premise. An earlier version of this study targeted the same result and was redirected before any data was collected.
- **Shojaee et al. (2025)**, *The Illusion of Thinking*, [arXiv:2506.06941](https://arxiv.org/abs/2506.06941). Accuracy collapses as puzzles grow. See also the output-limit critique by **Lawsen (2025)**, [arXiv:2506.09250](https://arxiv.org/abs/2506.09250).
- **Sinha et al. (2026)**, *The Illusion of Diminishing Returns*, [arXiv:2509.09677](https://arxiv.org/abs/2509.09677). Errors in context make further errors more likely.
- **Stechly et al. (2025)**, *On the Self-Verification Limitations of Large Language Models on Reasoning and Planning Tasks*, ICLR. Self-critique is unreliable in planning.
 
What this project adds is a measurement of whether wrong verdicts are consistent with the model's *own* state belief, and causal tests of that link.
 
## Cite
 
```bibtex
@misc{shuvo2026corruptedmap,
  author = {Shuvo, Prosenjith Roy},
  title  = {Checking Against a Corrupted Map: Why Reasoning Models'
            Self-Verification Cannot Catch Their Own State-Tracking Errors},
  year   = {2026},
  note   = {Pre-registered study, manuscript in preparation},
  url    = {https://github.com/prosenjith/Corrupted-Map}
}
```
 
Feedback on the design is especially useful now, before data collection. Please [open an issue](https://github.com/prosenjith/Corrupted-Map/issues) or email royprosenjith@gmail.com.

## License

[MIT](LICENSE)
 