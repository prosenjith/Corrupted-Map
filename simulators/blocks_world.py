"""Blocks World simulator - ground truth for the reasoning-collapse study.

Mirrors simulators/hanoi.py in rigor and shape (see simulators/base.py for the
shared Simulator protocol and the shared BFS solver).

Conventions
-----------
- Blocks are integers 1..n, each appearing exactly once across all stacks.
- A stack is a tuple of block ids ordered bottom -> top.
- A state is a tuple of non-empty stacks, canonicalized by sorting the stacks
  so that logically identical configurations compare and hash equal
  regardless of the order stacks were built in. The table has unlimited
  capacity, so empty stacks are never represented.
- A move is (block, destination): destination is another block id, or the
  string "table". Moving `block` requires it to be clear (nothing stacked on
  top of it); moving onto a block destination requires that block to be
  clear too.
"""

from __future__ import annotations

import random
from collections.abc import Sequence

from simulators.base import a_star_solve

Stack = tuple[int, ...]
State = tuple[Stack, ...]
Dest = int | str
Move = tuple[int, Dest]

TABLE = "table"


def make_state(stacks: Sequence[Sequence[int]]) -> State:
    """Canonicalize nested block lists into a State (stack order doesn't matter)."""
    return tuple(sorted(tuple(s) for s in stacks if len(s) > 0))


def _block_count(state: State) -> int:
    return sum(len(s) for s in state)


def _find(state: State, block: int) -> tuple[int, int] | None:
    """Return (stack_index, position) of `block`, or None if absent."""
    for si, stack in enumerate(state):
        for pos, b in enumerate(stack):
            if b == block:
                return si, pos
    return None


def _is_clear(state: State, block: int) -> bool:
    loc = _find(state, block)
    if loc is None:
        return False
    si, pos = loc
    return pos == len(state[si]) - 1


def all_moves(n: int) -> list[Move]:
    """All (block, dest) pairs for n blocks: each block onto every other block
    or the table."""
    blocks = range(1, n + 1)
    moves: list[Move] = []
    for b in blocks:
        for other in blocks:
            if other != b:
                moves.append((b, other))
        moves.append((b, TABLE))
    return moves


def is_legal_move(state: State, move: Move) -> bool:
    """A move is legal iff the block is clear, and the destination - if a
    block, not the table - is also clear."""
    block, dest = move
    if block == dest:
        return False
    if not _is_clear(state, block):
        return False
    if dest == TABLE:
        return True
    if not isinstance(dest, int):
        return False
    return _is_clear(state, dest)


def apply_move(state: State, move: Move) -> State:
    """Return the new state after applying a *legal* move. Raises on an illegal move."""
    if not is_legal_move(state, move):
        raise ValueError(f"Illegal move {move} in state {state}")
    block, dest = move
    stacks = [list(s) for s in state]
    si, _ = _find(state, block)
    stacks[si].pop()
    if dest == TABLE:
        stacks.append([block])
    else:
        dsi, _ = _find(state, dest)
        stacks[dsi].append(block)
    return make_state(stacks)


def legal_moves(state: State) -> list[Move]:
    n = _block_count(state)
    return [m for m in all_moves(n) if is_legal_move(state, m)]


def is_goal_state(state: State, goal: State) -> bool:
    return make_state(state) == make_state(goal)


def _support_map(state: State) -> dict[int, Dest]:
    """block -> whatever is directly beneath it (another block, or "table")."""
    support: dict[int, Dest] = {}
    for stack in state:
        below: Dest = TABLE
        for block in stack:
            support[block] = below
            below = block
    return support


def _misplaced_block_count(state: State, goal: State) -> int:
    """Number of blocks not "in final position": a block is in final position
    iff its support matches the goal's and its support (if any) is itself in
    final position - i.e. it and every block beneath it match the goal stack.

    Each misplaced block needs at least one move to ever reach its goal
    position, so this count never overestimates the true distance: an
    admissible heuristic for A*.
    """
    goal_support = _support_map(goal)
    well_placed = 0
    total = 0
    for stack in state:
        below: Dest = TABLE
        chain_ok = True
        for block in stack:
            total += 1
            if chain_ok and goal_support.get(block, TABLE) == below:
                well_placed += 1
            else:
                chain_ok = False
            below = block
    return total - well_placed


def solve(start: State, goal: State) -> list[Move]:
    """Shortest move list from `start` to `goal`, via A* with an admissible
    "misplaced blocks" heuristic (plain BFS is too slow once N grows past ~9)."""
    return a_star_solve(start, goal, legal_moves, apply_move, _misplaced_block_count)


def validate_sequence(
    start: State, moves: Sequence[Move], goal: State
) -> dict[str, object]:
    """Replay a proposed move sequence against the simulator.

    Returns the same fields as hanoi.validate_sequence: valid_prefix_length,
    first_invalid_index, reached_goal, final_state, states.
    """
    state = start
    states: list[State] = [state]
    first_invalid: int | None = None
    for i, mv in enumerate(moves):
        if not is_legal_move(state, mv):
            first_invalid = i
            break
        state = apply_move(state, mv)
        states.append(state)
    return {
        "valid_prefix_length": len(states) - 1,
        "first_invalid_index": first_invalid,
        "reached_goal": is_goal_state(state, goal),
        "final_state": state,
        "states": states,
    }


def random_state(n: int, rng: random.Random | None = None) -> State:
    """A random valid stacking of n blocks (any number of stacks, 1..n)."""
    rng = rng or random.Random()
    order = list(range(1, n + 1))
    rng.shuffle(order)
    stacks: list[list[int]] = []
    for block in order:
        choice = rng.randrange(len(stacks) + 1)  # len(stacks) == "start a new stack"
        if choice == len(stacks):
            stacks.append([block])
        else:
            stacks[choice].append(block)
    return make_state(stacks)


def pretty(state: State) -> str:
    """Human-readable one-line rendering, handy for debugging traces."""
    return " | ".join(
        f"S{i}:" + ",".join(map(str, stack)) for i, stack in enumerate(state)
    )
