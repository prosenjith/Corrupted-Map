"""Tests for puzzles/turn_format.py.

Written before the implementation (see IMPLEMENTATION_PLAN.md Phase 2). Pins
down three separate contracts:

1. Render/parse of bare state and move notation round-trips exactly.
2. `parse_turn` finds exactly one four-field BELIEF/MOVE/VERDICT/NEXT block
   anywhere in the model's output - tolerant of surrounding prose, code
   fences and markdown bold around field names - and returns `Unparseable`
   with a specific reason for anything structurally wrong (zero or multiple
   blocks, a malformed field value, empty output).
3. A state that parses syntactically but describes an impossible
   configuration (bigger-on-smaller, duplicate/missing/out-of-range
   disk/block) is NOT unparseable: it comes back as a parsed `Turn` with
   `belief_valid=False` / `next_valid=False` and a reason.
"""

import random
import re

import pytest

from puzzles import turn_format as tf
from simulators import blocks_world as bw
from simulators import hanoi

HANOI_NS = range(3, 11)
BLOCKS_NS = range(4, 13)


# ---------------------------------------------------------------------------
# render_state / parse_state round trips
# ---------------------------------------------------------------------------


def test_render_hanoi_state_matches_example_format():
    state = ((5, 3, 1), (), (4, 2))
    assert tf.render_state("hanoi", state) == "A: [5, 3, 1] | B: [] | C: [4, 2]"


def test_render_blocks_state_matches_example_format():
    # make_state canonicalizes stack order (sorted), so the rendered order
    # here is [2, 5, 1], [3], [4] - not the input order.
    state = bw.make_state([[2, 5, 1], [4], [3]])
    assert tf.render_state("blocks", state) == "[2, 5, 1] [3] [4]"


def test_hanoi_state_round_trip_random_states():
    rng = random.Random(101)
    count = 0
    for _ in range(200):
        n = rng.choice(list(HANOI_NS))
        state = hanoi.random_state(n, rng)
        text = tf.render_state("hanoi", state)
        parsed = tf.parse_state("hanoi", text, n)
        assert parsed is not None
        assert parsed.valid is True
        assert parsed.reason is None
        assert parsed.state == state
        count += 1
    assert count == 200


def test_blocks_state_round_trip_random_states():
    rng = random.Random(202)
    count = 0
    for _ in range(200):
        n = rng.choice(list(BLOCKS_NS))
        state = bw.random_state(n, rng)
        text = tf.render_state("blocks", state)
        parsed = tf.parse_state("blocks", text, n)
        assert parsed is not None
        assert parsed.valid is True
        assert parsed.state == state
        count += 1
    assert count == 200


def test_blocks_state_round_trip_is_order_independent():
    rng = random.Random(303)
    for _ in range(30):
        n = rng.randint(4, 12)
        state = bw.random_state(n, rng)
        groups = re.findall(r"\[[^\[\]]*\]", tf.render_state("blocks", state))
        rng.shuffle(groups)
        shuffled_text = " ".join(groups)
        parsed = tf.parse_state("blocks", shuffled_text, n)
        assert parsed is not None
        assert parsed.valid is True
        assert parsed.state == state


# ---------------------------------------------------------------------------
# render_move / parse_move round trips
# ---------------------------------------------------------------------------


def test_render_move_hanoi():
    assert tf.render_move("hanoi", (0, 2)) == "A->C"


def test_render_move_blocks_table_and_block_destination():
    assert tf.render_move("blocks", (3, "table")) == "3->table"
    assert tf.render_move("blocks", (3, 5)) == "3->5"


def test_hanoi_move_round_trip():
    for src in range(3):
        for dst in range(3):
            if src == dst:
                continue
            text = tf.render_move("hanoi", (src, dst))
            assert tf.parse_move("hanoi", text) == (src, dst)


def test_blocks_move_round_trip_random():
    rng = random.Random(404)
    for _ in range(100):
        n = rng.randint(4, 12)
        block = rng.randint(1, n)
        dest = "table" if rng.random() < 0.5 else rng.randint(1, n)
        text = tf.render_move("blocks", (block, dest))
        assert tf.parse_move("blocks", text) == (block, dest)


# ---------------------------------------------------------------------------
# Full turn round trip (render_turn -> parse_turn)
# ---------------------------------------------------------------------------


def test_hanoi_turn_round_trip_random():
    rng = random.Random(505)
    for _ in range(50):
        n = rng.choice(list(HANOI_NS))
        belief = hanoi.random_state(n, rng)
        nxt = hanoi.random_state(n, rng)
        move = (rng.randrange(3), rng.randrange(3))
        verdict = rng.choice(["legal", "illegal"])
        text = tf.render_turn("hanoi", belief, move, verdict, nxt)
        turn = tf.parse_turn("hanoi", text, n)
        assert isinstance(turn, tf.Turn)
        assert turn.extra_text is False
        assert turn.belief.valid is True
        assert turn.belief.state == belief
        assert turn.move == move
        assert turn.verdict == verdict
        assert turn.next.valid is True
        assert turn.next.state == nxt


def test_blocks_turn_round_trip_random():
    rng = random.Random(606)
    for _ in range(50):
        n = rng.choice(list(BLOCKS_NS))
        belief = bw.random_state(n, rng)
        nxt = bw.random_state(n, rng)
        block = rng.randint(1, n)
        dest = "table" if rng.random() < 0.5 else rng.randint(1, n)
        move = (block, dest)
        verdict = rng.choice(["legal", "illegal"])
        text = tf.render_turn("blocks", belief, move, verdict, nxt)
        turn = tf.parse_turn("blocks", text, n)
        assert isinstance(turn, tf.Turn)
        assert turn.extra_text is False
        assert turn.belief.state == belief
        assert turn.move == move
        assert turn.verdict == verdict
        assert turn.next.state == nxt


def test_verdict_is_recorded_as_given_even_when_it_contradicts_the_move():
    # MOVE is actually legal from `belief`, but VERDICT says illegal anyway.
    # turn_format has no notion of "the true state" - it must record the
    # verdict literally, with no re-interpretation.
    belief = hanoi.initial_state(3, 0)
    move = (0, 2)  # legal: smallest disk onto an empty peg
    text = tf.render_turn("hanoi", belief, move, "illegal", belief)
    turn = tf.parse_turn("hanoi", text, 3)
    assert isinstance(turn, tf.Turn)
    assert turn.verdict == "illegal"


# ---------------------------------------------------------------------------
# Block-finding: prose, fences, bold field names, multiple blocks
# ---------------------------------------------------------------------------


def _valid_hanoi_block_lines():
    return [
        "BELIEF: A: [3, 2, 1] | B: [] | C: []",
        "MOVE: A->C",
        "VERDICT: legal",
        "NEXT: A: [3, 2] | B: [] | C: [1]",
    ]


def test_prose_before_and_after_block_sets_extra_text_true_and_still_parses():
    lines = (
        ["Let me think step by step about this puzzle."]
        + _valid_hanoi_block_lines()
        + ["That's my answer, hope it helps!"]
    )
    turn = tf.parse_turn("hanoi", "\n".join(lines), 3)
    assert isinstance(turn, tf.Turn)
    assert turn.extra_text is True
    assert turn.move == (0, 2)
    assert turn.verdict == "legal"


def test_fenced_block_parses_without_extra_text():
    text = "```\n" + "\n".join(_valid_hanoi_block_lines()) + "\n```"
    turn = tf.parse_turn("hanoi", text, 3)
    assert isinstance(turn, tf.Turn)
    assert turn.extra_text is False


def test_bold_field_names_parse_both_markdown_conventions():
    lines = [
        "**BELIEF:** A: [3, 2, 1] | B: [] | C: []",
        "**MOVE**: A->C",
        "**VERDICT:** legal",
        "**NEXT**: A: [3, 2] | B: [] | C: [1]",
    ]
    turn = tf.parse_turn("hanoi", "\n".join(lines), 3)
    assert isinstance(turn, tf.Turn)
    assert turn.extra_text is False
    assert turn.move == (0, 2)
    assert turn.verdict == "legal"
    assert turn.next.state == ((3, 2), (), (1,))


def test_two_blocks_is_unparseable():
    lines = _valid_hanoi_block_lines() + _valid_hanoi_block_lines()
    result = tf.parse_turn("hanoi", "\n".join(lines), 3)
    assert isinstance(result, tf.Unparseable)
    assert result.reason == "multiple_four_field_blocks_found"


def test_zero_blocks_is_unparseable():
    result = tf.parse_turn("hanoi", "I refuse to answer in that format.", 3)
    assert isinstance(result, tf.Unparseable)
    assert result.reason == "no_four_field_block_found"


# ---------------------------------------------------------------------------
# Malformed turns -> Unparseable with a specific reason
# ---------------------------------------------------------------------------


def test_empty_output_is_unparseable():
    for text in ("", "   ", "\n\n  \n"):
        result = tf.parse_turn("hanoi", text, 3)
        assert isinstance(result, tf.Unparseable)
        assert result.reason == "empty_output"


def test_missing_field_is_unparseable():
    lines = _valid_hanoi_block_lines()
    del lines[1]  # drop MOVE
    result = tf.parse_turn("hanoi", "\n".join(lines), 3)
    assert isinstance(result, tf.Unparseable)
    assert result.reason == "no_four_field_block_found"


def test_bad_verdict_word_is_unparseable():
    lines = _valid_hanoi_block_lines()
    lines[2] = "VERDICT: maybe"
    result = tf.parse_turn("hanoi", "\n".join(lines), 3)
    assert isinstance(result, tf.Unparseable)
    assert result.reason == "verdict_invalid_word"


def test_extra_text_inside_verdict_field_is_unparseable():
    lines = _valid_hanoi_block_lines()
    lines[2] = "VERDICT: legal because why not"
    result = tf.parse_turn("hanoi", "\n".join(lines), 3)
    assert isinstance(result, tf.Unparseable)
    assert result.reason == "verdict_invalid_word"


def test_garbled_move_hanoi_is_unparseable():
    lines = _valid_hanoi_block_lines()
    lines[1] = "MOVE: A-C"  # wrong arrow
    result = tf.parse_turn("hanoi", "\n".join(lines), 3)
    assert isinstance(result, tf.Unparseable)
    assert result.reason == "move_malformed"


def test_garbled_move_blocks_is_unparseable():
    lines = [
        "BELIEF: [1, 2, 3]",
        "MOVE: 3=>table",
        "VERDICT: legal",
        "NEXT: [1, 2] [3]",
    ]
    result = tf.parse_turn("blocks", "\n".join(lines), 3)
    assert isinstance(result, tf.Unparseable)
    assert result.reason == "move_malformed"


def test_belief_syntax_malformed_hanoi_is_unparseable():
    lines = _valid_hanoi_block_lines()
    lines[0] = "BELIEF: A:[3,2,1] B:[] C:[]"  # missing the pipe separators
    result = tf.parse_turn("hanoi", "\n".join(lines), 3)
    assert isinstance(result, tf.Unparseable)
    assert result.reason == "belief_malformed"


def test_next_syntax_malformed_blocks_is_unparseable():
    lines = [
        "BELIEF: [1, 2, 3]",
        "MOVE: 3->table",
        "VERDICT: legal",
        "NEXT: [1, 2] 3]",  # unbalanced bracket
    ]
    result = tf.parse_turn("blocks", "\n".join(lines), 3)
    assert isinstance(result, tf.Unparseable)
    assert result.reason == "next_malformed"


# ---------------------------------------------------------------------------
# Impossible beliefs -> parsed Turn with valid=False and a reason
# ---------------------------------------------------------------------------

HANOI_IMPOSSIBLE_BELIEFS = [
    ("A: [1, 2] | B: [] | C: []", "disk_order_violation"),
    ("A: [1, 1] | B: [] | C: []", "duplicate_disk"),
    ("A: [2] | B: [] | C: []", "missing_disk"),
    ("A: [3] | B: [] | C: [2]", "disk_out_of_range"),
]


@pytest.mark.parametrize("belief_text,expected_reason", HANOI_IMPOSSIBLE_BELIEFS)
def test_hanoi_impossible_belief_parses_with_reason(belief_text, expected_reason):
    text = "\n".join(
        [
            f"BELIEF: {belief_text}",
            "MOVE: A->C",
            "VERDICT: legal",
            "NEXT: A: [] | B: [] | C: [2, 1]",
        ]
    )
    turn = tf.parse_turn("hanoi", text, 2)
    assert isinstance(turn, tf.Turn)
    assert turn.belief.valid is False
    assert turn.belief.reason == expected_reason
    assert turn.belief.state is None
    assert turn.belief.raw is not None  # raw parsed structure is kept


BLOCKS_IMPOSSIBLE_BELIEFS = [
    ("[1, 1] [2]", "duplicate_block"),
    ("[1] [2]", "missing_block"),
    ("[1] [2] [4]", "block_out_of_range"),
]


@pytest.mark.parametrize("belief_text,expected_reason", BLOCKS_IMPOSSIBLE_BELIEFS)
def test_blocks_impossible_belief_parses_with_reason(belief_text, expected_reason):
    text = "\n".join(
        [
            f"BELIEF: {belief_text}",
            "MOVE: 1->table",
            "VERDICT: legal",
            "NEXT: [1] [2] [3]",
        ]
    )
    turn = tf.parse_turn("blocks", text, 3)
    assert isinstance(turn, tf.Turn)
    assert turn.belief.valid is False
    assert turn.belief.reason == expected_reason
    assert turn.belief.state is None


def test_impossible_next_state_does_not_affect_a_valid_belief():
    text = "\n".join(
        [
            "BELIEF: A: [2, 1] | B: [] | C: []",
            "MOVE: A->C",
            "VERDICT: legal",
            "NEXT: A: [1, 2] | B: [] | C: []",  # impossible: bigger on smaller
        ]
    )
    turn = tf.parse_turn("hanoi", text, 2)
    assert isinstance(turn, tf.Turn)
    assert turn.belief.valid is True
    assert turn.belief.state == ((2, 1), (), ())
    assert turn.next.valid is False
    assert turn.next.reason == "disk_order_violation"


# ---------------------------------------------------------------------------
# Case and whitespace tolerance
# ---------------------------------------------------------------------------


def test_field_name_case_and_whitespace_tolerance():
    lines = [
        "  Belief  :   A: [3, 2, 1] | B: [] | C: []  ",
        "move:A->C",
        " Verdict :  legal ",
        "NeXt:   A: [3, 2] | B: [] | C: [1]",
    ]
    turn = tf.parse_turn("hanoi", "\n".join(lines), 3)
    assert isinstance(turn, tf.Turn)
    assert turn.move == (0, 2)
    assert turn.verdict == "legal"
    assert turn.next.state == ((3, 2), (), (1,))
