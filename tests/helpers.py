"""Test-only helpers.

`bfs_distance` is an independently-coded BFS oracle used to check that
production `solve()` implementations return shortest paths. Not imported by
any non-test code.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Hashable
from typing import Any


def bfs_distance(
    start: Hashable,
    goal: Hashable,
    legal_moves_fn: Callable[[Any], list[Any]],
    apply_move_fn: Callable[[Any, Any], Any],
) -> int | None:
    """Shortest number of moves from start to goal, or None if unreachable."""
    if start == goal:
        return 0
    visited = {start}
    queue: deque[tuple[Hashable, int]] = deque([(start, 0)])
    while queue:
        state, dist = queue.popleft()
        for mv in legal_moves_fn(state):
            nxt = apply_move_fn(state, mv)
            if nxt == goal:
                return dist + 1
            if nxt not in visited:
                visited.add(nxt)
                queue.append((nxt, dist + 1))
    return None
