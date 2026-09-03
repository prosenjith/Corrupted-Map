"""Unit tests for the Tower of Hanoi simulator.

The simulator is ground truth, so we test it harder than normal code:
construction, legality rules, the invariant that optimal solutions really solve
the puzzle, and that error detection reports the *first* illegal move correctly.
"""

from simulators import hanoi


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
        res = hanoi.validate_sequence(hanoi.initial_state(n, 0), moves, n, 2)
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
            res = hanoi.validate_sequence(hanoi.initial_state(n, src), moves, n, dst)
            assert res["reached_goal"] is True


def test_validate_detects_immediate_illegal_move():
    n = 3
    s0 = hanoi.initial_state(n, 0)
    res = hanoi.validate_sequence(s0, [(1, 0)], n, 2)  # illegal: empty source
    assert res["first_invalid_index"] == 0
    assert res["valid_prefix_length"] == 0
    assert res["reached_goal"] is False


def test_validate_reports_first_error_after_valid_prefix():
    n = 3
    s0 = hanoi.initial_state(n, 0)
    # (0,2) legal, (0,1) legal, (0,1) illegal (disk 3 onto disk 2)
    seq = [(0, 2), (0, 1), (0, 1)]
    res = hanoi.validate_sequence(s0, seq, n, 2)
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
        res = hanoi.validate_sequence(start, moves, n, dst)
        assert res["reached_goal"] is True
