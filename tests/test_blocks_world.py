"""Unit tests for the Blocks World simulator - see tests/test_hanoi.py for the
testing philosophy (simulator is ground truth, tested harder than normal code).
"""

import random
import statistics
import time

import pytest

from simulators import blocks_world as bw
from tests.helpers import bfs_distance


def test_make_state_canonicalizes_stack_order():
    a = bw.make_state([[1, 2], [3]])
    b = bw.make_state([[3], [1, 2]])
    assert a == b


def test_all_moves_count_for_n_blocks():
    n = 4
    moves = bw.all_moves(n)
    # each block: (n - 1) other blocks + "table"
    assert len(moves) == n * n
    assert all(b != d for b, d in moves)


def test_is_legal_move_basic():
    s = bw.make_state([[1, 2, 3]])  # 1 bottom, 3 top
    assert bw.is_legal_move(s, (3, "table"))      # top block to table: legal
    assert not bw.is_legal_move(s, (2, "table"))  # 2 is covered by 3: illegal
    assert not bw.is_legal_move(s, (1, "table"))  # 1 is covered: illegal
    assert not bw.is_legal_move(s, (3, 2))        # 2 isn't clear (3 is on it)
    assert not bw.is_legal_move(s, (3, 1))        # 1 isn't clear
    assert not bw.is_legal_move(s, (3, 3))        # can't move onto itself


def test_apply_move_updates_state_and_illegal_move_raises():
    s = bw.make_state([[1, 2, 3]])
    s2 = bw.apply_move(s, (3, "table"))
    assert s2 == bw.make_state([[1, 2], [3]])
    try:
        bw.apply_move(s, (2, "table"))
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_legal_moves_matches_is_legal_move_filtering():
    s = bw.make_state([[1, 2, 3], [4]])
    n = 4
    assert bw.legal_moves(s) == [m for m in bw.all_moves(n) if bw.is_legal_move(s, m)]


def test_is_goal_state_is_order_independent():
    state = bw.make_state([[1, 2], [3]])
    goal_a = bw.make_state([[1, 2], [3]])
    goal_b = bw.make_state([[3], [1, 2]])
    assert bw.is_goal_state(state, goal_a)
    assert bw.is_goal_state(state, goal_b)
    assert not bw.is_goal_state(state, bw.make_state([[1], [2], [3]]))


def test_random_state_is_a_valid_configuration():
    rng = random.Random(5)
    for _ in range(50):
        n = rng.randint(1, 8)
        state = bw.random_state(n, rng)
        blocks = sorted(b for stack in state for b in stack)
        assert blocks == list(range(1, n + 1))  # each block appears exactly once


def test_validate_sequence_reports_first_invalid_index():
    start = bw.make_state([[1, 2, 3]])
    goal = bw.make_state([[1, 2, 3]])  # not reached by the valid prefix below
    # (3, table) legal; (2, table) legal; (1, 1) illegal: block == dest
    seq = [(3, "table"), (2, "table"), (1, 1)]
    res = bw.validate_sequence(start, seq, goal)
    assert res["valid_prefix_length"] == 2
    assert res["first_invalid_index"] == 2
    assert res["reached_goal"] is False


def test_solve_reaches_goal_and_is_optimal_on_random_start_goal_pairs():
    rng = random.Random(6)
    for _ in range(15):
        n = rng.randint(1, 5)
        start = bw.random_state(n, rng)
        goal = bw.random_state(n, rng)
        moves = bw.solve(start, goal)

        state = start
        for mv in moves:
            assert bw.is_legal_move(state, mv)
            state = bw.apply_move(state, mv)
        assert state == goal

        expected = bfs_distance(start, goal, bw.legal_moves, bw.apply_move)
        assert len(moves) == expected


def test_solve_matches_bfs_oracle_on_random_pairs_up_to_n_7():
    """A* (with the misplaced-blocks heuristic) must return the same optimal
    length as an independently-coded BFS oracle, for every N it's cheap to
    brute-force exhaustively like this."""
    rng = random.Random(42)
    for n in range(1, 8):
        for _ in range(8):
            start = bw.random_state(n, rng)
            goal = bw.random_state(n, rng)
            moves = bw.solve(start, goal)

            state = start
            for mv in moves:
                assert bw.is_legal_move(state, mv)
                state = bw.apply_move(state, mv)
            assert state == goal

            expected = bfs_distance(start, goal, bw.legal_moves, bw.apply_move)
            assert len(moves) == expected


@pytest.mark.slow
def test_solve_timing_at_n_10():
    """Fast secondary timing check - at N=10 the misplaced-blocks heuristic
    has no trouble staying well under the N=12 bar below, on every sampled
    pair."""
    rng = random.Random(2024)
    n = 10
    for _ in range(15):
        start = bw.random_state(n, rng)
        goal = bw.random_state(n, rng)
        t0 = time.perf_counter()
        moves = bw.solve(start, goal)
        elapsed = time.perf_counter() - t0
        assert elapsed < 10.0

        state = start
        for mv in moves:
            state = bw.apply_move(state, mv)
        assert state == goal


@pytest.mark.slow
def test_solve_timing_at_n_12():
    """N=12 is the pre-registered ladder's top end. The misplaced-blocks
    heuristic's worst case is heavy-tailed there, but instance solving runs
    offline at instance-generation time (see IMPLEMENTATION_PLAN.md Phase 1
    acceptance / Phase 2 deliverables), so a slow tail is acceptable as long
    as the typical case is fast and no single pair blows past a generous
    cap."""
    rng = random.Random(777)
    n = 12
    times = []
    for _ in range(10):
        start = bw.random_state(n, rng)
        goal = bw.random_state(n, rng)
        t0 = time.perf_counter()
        moves = bw.solve(start, goal)
        elapsed = time.perf_counter() - t0
        times.append(elapsed)
        assert elapsed < 120.0

        state = start
        for mv in moves:
            state = bw.apply_move(state, mv)
        assert state == goal
    assert statistics.median(times) < 10.0


def test_pretty_is_a_string_mentioning_every_block():
    s = bw.make_state([[1, 2], [3]])
    rendered = bw.pretty(s)
    assert isinstance(rendered, str)
    for b in (1, 2, 3):
        assert str(b) in rendered
