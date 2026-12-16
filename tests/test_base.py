"""Tests for the shared Simulator protocol and bfs_solve helper
(simulators/base.py).
"""

from simulators import base, blocks_world, hanoi


def test_hanoi_satisfies_simulator_protocol():
    assert isinstance(hanoi, base.Simulator)


def test_blocks_world_satisfies_simulator_protocol():
    assert isinstance(blocks_world, base.Simulator)


def test_bfs_solve_on_a_trivial_graph():
    # states are ints 0..3 on a line graph 0-1-2-3; "moves" are +1/-1 steps
    def legal_moves(s):
        moves = []
        if s > 0:
            moves.append(-1)
        if s < 3:
            moves.append(1)
        return moves

    def apply_move(s, m):
        return s + m

    assert base.bfs_solve(0, 3, legal_moves, apply_move) == [1, 1, 1]
    assert base.bfs_solve(2, 2, legal_moves, apply_move) == []
