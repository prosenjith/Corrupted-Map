"""Unit tests for the Blocks World simulator - see tests/test_hanoi.py for the
testing philosophy (simulator is ground truth, tested harder than normal code).
"""

import random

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


def test_pretty_is_a_string_mentioning_every_block():
    s = bw.make_state([[1, 2], [3]])
    rendered = bw.pretty(s)
    assert isinstance(rendered, str)
    for b in (1, 2, 3):
        assert str(b) in rendered
