"""Unit tests for the Tower of Hanoi simulator.

The simulator is ground truth, so we test it harder than normal code:
construction, legality rules, the invariant that optimal solutions really solve
the puzzle, and that error detection reports the *first* illegal move correctly.
"""

import random

from simulators import hanoi
from tests.helpers import bfs_distance


def test_initial_and_goal_construction():
    assert hanoi.initial_state(3, 0) == ((3, 2, 1), (), ())
    assert hanoi.goal_state(3, 2) == ((), (), (3, 2, 1))
    assert hanoi.initial_state(1, 1) == ((), (1,), ())


def test_basic_legality():
    s = hanoi.initial_state(3, 0)
    assert hanoi.is_legal_move(s, (0, 2))       # move smallest disk
    assert hanoi.is_legal_move(s, (0, 1))
    assert not hanoi.is_legal_move(s, (1, 0))   # empty source
    assert not hanoi.is_legal_move(s, (0, 0))   # same peg
    assert not hanoi.is_legal_move(s, (0, 5))   # off-board peg


def test_cannot_stack_larger_on_smaller():
    s = hanoi.initial_state(3, 0)
    s = hanoi.apply_move(s, (0, 2))   # disk 1 -> peg 2
    s = hanoi.apply_move(s, (0, 1))   # disk 2 -> peg 1
    assert hanoi.is_legal_move(s, (2, 1))       # disk 1 onto disk 2 is fine (1 < 2)
    assert not hanoi.is_legal_move(s, (1, 2))   # disk 2 onto disk 1 is illegal


def test_apply_illegal_move_raises():
    s = hanoi.initial_state(3, 0)
    try:
        hanoi.apply_move(s, (1, 0))  # empty source
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_optimal_solution_length_and_correctness():
    for n in range(1, 9):
        moves = hanoi.optimal_solution(n, 0, 2)
        assert len(moves) == 2 ** n - 1
        res = hanoi.validate_sequence(hanoi.initial_state(n, 0), moves, hanoi.goal_state(n, 2))
        assert res["reached_goal"] is True
        assert res["first_invalid_index"] is None
        assert res["valid_prefix_length"] == 2 ** n - 1


def test_optimal_solution_on_random_pegs():
    for src in range(3):
        for dst in range(3):
            if src == dst:
                continue
            n = 4
            moves = hanoi.optimal_solution(n, src, dst)
            res = hanoi.validate_sequence(
                hanoi.initial_state(n, src), moves, hanoi.goal_state(n, dst)
            )
            assert res["reached_goal"] is True


def test_validate_detects_immediate_illegal_move():
    n = 3
    s0 = hanoi.initial_state(n, 0)
    res = hanoi.validate_sequence(s0, [(1, 0)], hanoi.goal_state(n, 2))  # illegal: empty source
    assert res["first_invalid_index"] == 0
    assert res["valid_prefix_length"] == 0
    assert res["reached_goal"] is False


def test_validate_reports_first_error_after_valid_prefix():
    n = 3
    s0 = hanoi.initial_state(n, 0)
    # (0,2) legal, (0,1) legal, (0,1) illegal (disk 3 onto disk 2)
    seq = [(0, 2), (0, 1), (0, 1)]
    res = hanoi.validate_sequence(s0, seq, hanoi.goal_state(n, 2))
    assert res["valid_prefix_length"] == 2
    assert res["first_invalid_index"] == 2
    assert res["reached_goal"] is False


def test_random_instances_are_solvable():
    rng = __import__("random").Random(0)
    for _ in range(50):
        n = rng.randint(3, 6)
        start, dst = hanoi.random_instance(n, rng)
        src = next(i for i, peg in enumerate(start) if len(peg) == n)
        moves = hanoi.optimal_solution(n, src, dst)
        res = hanoi.validate_sequence(start, moves, hanoi.goal_state(n, dst))
        assert res["reached_goal"] is True


def test_validate_sequence_reaches_a_random_noncanonical_goal():
    rng = random.Random(7)
    for _ in range(20):
        n = rng.randint(1, 6)
        start = hanoi.random_state(n, rng)
        goal = hanoi.random_state(n, rng)
        moves = hanoi.solve(start, goal)
        res = hanoi.validate_sequence(start, moves, goal)
        assert res["reached_goal"] is True
        assert res["first_invalid_index"] is None
        assert res["final_state"] == goal


def test_all_moves_is_the_six_src_dst_pairs():
    assert set(hanoi.all_moves()) == {
        (0, 1), (0, 2), (1, 0), (1, 2), (2, 0), (2, 1),
    }


def test_legal_moves_matches_is_legal_move_filtering():
    s = hanoi.initial_state(3, 0)
    assert hanoi.legal_moves(s) == [
        m for m in hanoi.all_moves() if hanoi.is_legal_move(s, m)
    ]
    assert hanoi.legal_moves(s) == [(0, 1), (0, 2)]


def test_is_goal_state_matches_existing_is_goal_for_canonical_goals():
    rng = random.Random(1)
    for _ in range(20):
        n = rng.randint(1, 6)
        dst = rng.randint(0, 2)
        state = hanoi.random_state(n, rng)
        assert hanoi.is_goal_state(state, hanoi.goal_state(n, dst)) == hanoi.is_goal(
            state, n, dst
        )


def test_random_state_is_always_a_valid_full_configuration():
    rng = random.Random(2)
    for _ in range(100):
        n = rng.randint(1, 6)
        state = hanoi.random_state(n, rng)
        disks = sorted(d for peg in state for d in peg)
        assert disks == list(range(1, n + 1))  # each disk appears exactly once
        for peg in state:
            assert list(peg) == sorted(peg, reverse=True)  # legally stacked


def test_random_state_can_produce_every_valid_configuration():
    # n = 2 has exactly 3**2 = 9 valid configurations; with enough samples we
    # should see all of them.
    rng = random.Random(3)
    seen = {hanoi.random_state(2, rng) for _ in range(500)}
    assert len(seen) == 9


def test_solve_reaches_goal_and_is_optimal_on_random_start_goal_pairs():
    rng = random.Random(4)
    for _ in range(20):
        n = rng.randint(1, 6)
        start = hanoi.random_state(n, rng)
        goal = hanoi.random_state(n, rng)
        moves = hanoi.solve(start, goal)

        # the returned moves actually reach the goal
        state = start
        for mv in moves:
            assert hanoi.is_legal_move(state, mv)
            state = hanoi.apply_move(state, mv)
        assert state == goal

        # and the length is optimal, per an independent brute-force BFS oracle
        expected = bfs_distance(start, goal, hanoi.legal_moves, hanoi.apply_move)
        assert len(moves) == expected


def test_solve_agrees_with_optimal_solution_on_canonical_hanoi():
    for n in range(1, 8):
        start = hanoi.initial_state(n, 0)
        goal = hanoi.goal_state(n, 2)
        assert hanoi.solve(start, goal) == hanoi.optimal_solution(n, 0, 2)
