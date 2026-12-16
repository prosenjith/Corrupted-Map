"""Tower of Hanoi simulator - the ground-truth engine for the reasoning-collapse study.

The simulator is the *oracle*. Every metric in the paper (valid prefix length,
first state-tracking error, verifier calibration) is computed by comparing what a
model *claims* against what this code says is *true*. So this file must be correct
and thoroughly tested before anything else is built on top of it.

Conventions
-----------
- Pegs are indexed 0, 1, 2.
- Disks are integers 1..n, where 1 is the *smallest*.
- A peg is a tuple ordered bottom -> top, so the last element is the top disk
  and a larger disk can never legally sit on a smaller one.
- A state is a 3-tuple of pegs (tuples): hashable and directly comparable.
- A move is a 2-tuple (src, dst): take the top disk off peg `src`, place it on `dst`.
"""

from __future__ import annotations

import random
from collections.abc import Sequence

from simulators.base import bfs_solve

State = tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]
Move = tuple[int, int]


def initial_state(n: int, src: int = 0) -> State:
    """All n disks stacked on peg `src`, largest at the bottom."""
    if n < 1:
        raise ValueError("n must be >= 1")
    pegs: list[tuple[int, ...]] = [(), (), ()]
    pegs[src] = tuple(range(n, 0, -1))  # (n, n-1, ..., 1) == bottom..top
    return (pegs[0], pegs[1], pegs[2])


def goal_state(n: int, dst: int = 2) -> State:
    """All n disks stacked on peg `dst`, largest at the bottom."""
    return initial_state(n, src=dst)


def is_legal_move(state: State, move: Move) -> bool:
    """A move is legal iff: src != dst, both in {0,1,2}, src is non-empty, and the
    moved disk is smaller than whatever is currently on top of dst (or dst is empty)."""
    src, dst = move
    if src == dst or src not in (0, 1, 2) or dst not in (0, 1, 2):
        return False
    if len(state[src]) == 0:
        return False  # nothing to move
    disk = state[src][-1]
    # cannot place a larger disk on a smaller one
    return not (len(state[dst]) > 0 and state[dst][-1] < disk)


def apply_move(state: State, move: Move) -> State:
    """Return the new state after applying a *legal* move. Raises on an illegal move."""
    if not is_legal_move(state, move):
        raise ValueError(f"Illegal move {move} in state {state}")
    src, dst = move
    pegs = [list(p) for p in state]
    disk = pegs[src].pop()
    pegs[dst].append(disk)
    return (tuple(pegs[0]), tuple(pegs[1]), tuple(pegs[2]))


def is_goal(state: State, n: int, dst: int = 2) -> bool:
    return state == goal_state(n, dst)


def optimal_solution(n: int, src: int = 0, dst: int = 2) -> list[Move]:
    """Classic recursive optimal solution: exactly 2**n - 1 moves."""
    moves: list[Move] = []
    aux = 3 - src - dst  # the third peg

    def solve(k: int, s: int, d: int, a: int) -> None:
        if k == 0:
            return
        solve(k - 1, s, a, d)
        moves.append((s, d))
        solve(k - 1, a, d, s)

    solve(n, src, dst, aux)
    return moves


def validate_sequence(
    start: State, moves: Sequence[Move], n: int, dst: int = 2
) -> dict[str, object]:
    """Replay a proposed move sequence against the simulator.

    Returns exactly the fields the study's metrics need:
    - valid_prefix_length : number of consecutive legal moves before the first
      illegal one  (this IS the 'valid prefix length' metric).
    - first_invalid_index : index of the first illegal move, or None if all legal.
    - reached_goal        : whether the goal is reached after the legal prefix.
    - final_state         : state after the last legal move.
    - states              : state after each legal move (for state-tracking checks).
    """
    state = start
    states: list[State] = [state]
    first_invalid: int | None = None
    for i, mv in enumerate(moves):
        mv = (int(mv[0]), int(mv[1]))
        if not is_legal_move(state, mv):
            first_invalid = i
            break
        state = apply_move(state, mv)
        states.append(state)
    return {
        "valid_prefix_length": len(states) - 1,
        "first_invalid_index": first_invalid,
        "reached_goal": is_goal(state, n, dst),
        "final_state": state,
        "states": states,
    }


def random_instance(
    n: int, rng: random.Random | None = None, randomize_pegs: bool = True
) -> tuple[State, int]:
    """Return (start_state, dst) for a solvable instance.

    Randomizing the source/target pegs produces non-canonical variants - a cheap
    guard against training-data contamination while keeping every instance
    solvable by construction.
    """
    rng = rng or random.Random()
    if randomize_pegs:
        src, dst = rng.sample([0, 1, 2], 2)
    else:
        src, dst = 0, 2
    return initial_state(n, src), dst


def all_moves() -> list[Move]:
    """All 6 (src, dst) peg pairs, independent of state."""
    return [(s, d) for s in range(3) for d in range(3) if s != d]


def legal_moves(state: State) -> list[Move]:
    """Legal moves from `state`, in the fixed order `all_moves()` defines."""
    return [m for m in all_moves() if is_legal_move(state, m)]


def is_goal_state(state: State, goal: State) -> bool:
    """Goal test for an arbitrary target state (not just a canonical pile)."""
    return state == goal


def random_state(n: int, rng: random.Random | None = None) -> State:
    """A uniformly random one of the 3**n valid n-disk configurations.

    Each disk is assigned an independent random peg; sorting each peg
    descending (largest disk first, i.e. at the bottom) is always a legal
    stacking, and the peg assignment uniquely determines it - a bijection
    with the 3**n configurations.
    """
    rng = rng or random.Random()
    pegs: list[list[int]] = [[], [], []]
    for disk in range(1, n + 1):
        pegs[rng.randrange(3)].append(disk)
    for peg in pegs:
        peg.sort(reverse=True)
    return (tuple(pegs[0]), tuple(pegs[1]), tuple(pegs[2]))


def solve(start: State, goal: State) -> list[Move]:
    """Shortest move list from `start` to `goal` (the full state graph is
    connected, so this always succeeds for valid states)."""
    return bfs_solve(start, goal, legal_moves, apply_move)


def pretty(state: State) -> str:
    """Human-readable one-line rendering, handy for debugging traces."""
    return " | ".join(
        f"P{i}:" + (",".join(map(str, peg)) if peg else "-") for i, peg in enumerate(state)
    )
