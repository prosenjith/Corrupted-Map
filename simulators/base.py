"""Shared shape for the simulators in this package.

`simulators/hanoi.py` and `simulators/blocks_world.py` each export the same set
of free functions (see `Simulator` below) but with different `State`/`Move`
types and, in a couple of cases, different arities (e.g. Hanoi's `all_moves()`
takes nothing; Blocks World's needs `n`). `Simulator` documents that shared
shape and lets a test assert both modules satisfy it. Runtime `isinstance()`
checks against a `Protocol` only check attribute presence, not call
signatures, which is all we need here (this repo has no mypy).

This module also holds `bfs_solve`, the one shortest-path algorithm both
simulators' `solve()` delegate to, so it is written and tested once.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Hashable, Sequence
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class Simulator(Protocol):
    def is_legal_move(self, state: Any, move: Any) -> bool: ...

    def apply_move(self, state: Any, move: Any) -> Any: ...

    def legal_moves(self, state: Any) -> list[Any]: ...

    def all_moves(self, *args: Any) -> list[Any]: ...

    def is_goal_state(self, state: Any, goal: Any) -> bool: ...

    def solve(self, start: Any, goal: Any) -> list[Any]: ...

    def validate_sequence(
        self, start: Any, moves: Sequence[Any], *args: Any
    ) -> dict[str, Any]: ...

    def random_state(self, n: int, rng: Any = None) -> Any: ...

    def pretty(self, state: Any) -> str: ...


def bfs_solve(
    start: Hashable,
    goal: Hashable,
    legal_moves: Callable[[Any], Sequence[Any]],
    apply_move: Callable[[Any, Any], Hashable],
) -> list[Any]:
    """Shortest move list from `start` to `goal` via breadth-first search.

    Raises ValueError if `goal` is unreachable from `start`.
    """
    if start == goal:
        return []
    visited = {start}
    parent: dict[Hashable, tuple[Hashable, Any]] = {}
    queue: deque[Hashable] = deque([start])
    while queue:
        cur = queue.popleft()
        for mv in legal_moves(cur):
            nxt = apply_move(cur, mv)
            if nxt in visited:
                continue
            visited.add(nxt)
            parent[nxt] = (cur, mv)
            if nxt == goal:
                moves = [mv]
                s = cur
                while s != start:
                    s, m = parent[s]
                    moves.append(m)
                moves.reverse()
                return moves
            queue.append(nxt)
    raise ValueError(f"No path found from {start!r} to {goal!r}")
