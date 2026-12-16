"""Tests for puzzles/instances.py.

Instances are the frozen, committed input to the whole study, so this module
is tested close to the simulator bar: deterministic regeneration, a solve
cap that excludes-and-counts rather than silently resampling, and every
stored "solution" actually replaying to the goal.

`solve_time_seconds` is deliberately excluded from the byte-identical
regeneration contract (it's measured wall-clock, not derived data) - see
instances.instance_record vs instances.timing_record.
"""

import hashlib
import json
import re
import statistics

import pytest

from puzzles import instances as inst_mod
from simulators import blocks_world as bw
from simulators import hanoi


# ---------------------------------------------------------------------------
# instance_id / seed
# ---------------------------------------------------------------------------


def test_make_instance_id_format():
    assert inst_mod.make_instance_id("hanoi", 7, 13) == "hanoi-n07-i013"
    assert inst_mod.make_instance_id("blocks", 12, 0) == "blocks-n12-i000"
    for task, n, i in [("hanoi", 3, 0), ("blocks", 12, 24)]:
        assert re.match(r"^[a-z]+-n\d{2}-i\d{3}$", inst_mod.make_instance_id(task, n, i))


def test_derive_seed_matches_the_documented_spec():
    # seed = first 8 bytes, big-endian, of SHA-256(utf-8 instance id)
    instance_id = "hanoi-n07-i013"
    expected = int.from_bytes(hashlib.sha256(instance_id.encode("utf-8")).digest()[:8], "big")
    assert inst_mod.derive_seed(instance_id) == expected


def test_derive_seed_is_deterministic_and_id_dependent():
    s1 = inst_mod.derive_seed("hanoi-n03-i000")
    s2 = inst_mod.derive_seed("hanoi-n03-i000")
    s3 = inst_mod.derive_seed("hanoi-n03-i001")
    assert s1 == s2
    assert s1 != s3


# ---------------------------------------------------------------------------
# generate_instance: determinism, start != goal, solve correctness
# ---------------------------------------------------------------------------


def test_generate_instance_is_deterministic_on_non_timing_fields():
    a = inst_mod.generate_instance("hanoi", 5, 3)
    b = inst_mod.generate_instance("hanoi", 5, 3)
    assert a.instance_id == b.instance_id
    assert a.seed == b.seed
    assert a.start == b.start
    assert a.goal == b.goal
    assert a.l_opt == b.l_opt
    assert a.moves == b.moves
    assert a.excluded == b.excluded
    assert a.exclude_reason == b.exclude_reason


@pytest.mark.parametrize(
    "task,n,i",
    [("hanoi", 3, 0), ("hanoi", 5, 4), ("blocks", 4, 0), ("blocks", 6, 2)],
)
def test_generate_instance_start_never_equals_goal(task, n, i):
    instance = inst_mod.generate_instance(task, n, i)
    assert instance.start != instance.goal


def test_generate_instance_hanoi_solution_is_optimal_and_reaches_goal():
    instance = inst_mod.generate_instance("hanoi", 4, 1)
    assert instance.excluded is False
    res = hanoi.validate_sequence(instance.start, instance.moves, instance.goal)
    assert res["reached_goal"] is True
    assert res["first_invalid_index"] is None
    assert len(instance.moves) == instance.l_opt


def test_generate_instance_blocks_solution_is_optimal_and_reaches_goal():
    instance = inst_mod.generate_instance("blocks", 5, 1)
    assert instance.excluded is False
    res = bw.validate_sequence(instance.start, instance.moves, instance.goal)
    assert res["reached_goal"] is True
    assert res["first_invalid_index"] is None
    assert len(instance.moves) == instance.l_opt


# ---------------------------------------------------------------------------
# Solve cap: exclude-and-count, never resample
# ---------------------------------------------------------------------------


def test_zero_cap_always_excludes():
    instance = inst_mod.generate_instance("hanoi", 4, 2, cap_seconds=0.0)
    assert instance.excluded is True
    assert instance.exclude_reason == "solve_cap_exceeded"
    assert instance.l_opt is None
    assert instance.moves is None
    assert instance.solve_time_seconds >= 0.0


def test_default_cap_does_not_exclude_small_instances():
    instance = inst_mod.generate_instance("blocks", 5, 3)
    assert instance.excluded is False
    assert instance.exclude_reason is None
    assert instance.l_opt is not None
    assert instance.moves is not None


# ---------------------------------------------------------------------------
# JSON / JSONL serialization
# ---------------------------------------------------------------------------


def test_instance_record_excludes_solve_time():
    instance = inst_mod.generate_instance("hanoi", 4, 0)
    record = inst_mod.instance_record(instance)
    assert "solve_time_seconds" not in record
    assert record["instance_id"] == instance.instance_id
    assert record["start"] == [list(peg) for peg in instance.start]
    assert record["moves"] == [list(m) for m in instance.moves]


def test_timing_record_has_solve_time_and_no_instance_data():
    instance = inst_mod.generate_instance("hanoi", 4, 0)
    record = inst_mod.timing_record(instance)
    assert record["solve_time_seconds"] == instance.solve_time_seconds
    assert "start" not in record
    assert "moves" not in record
    assert record["excluded"] == instance.excluded


def test_write_and_read_jsonl_round_trip(tmp_path):
    original = inst_mod.generate_cell("hanoi", 4, count=5)
    path = tmp_path / "hanoi.jsonl"
    inst_mod.write_jsonl(original, path)
    read_back = inst_mod.read_jsonl(path, "hanoi")

    assert len(read_back) == len(original)
    for a, b in zip(original, read_back):
        assert a.instance_id == b.instance_id
        assert a.task == b.task
        assert a.n == b.n
        assert a.seed == b.seed
        assert a.start == b.start
        assert a.goal == b.goal
        assert a.l_opt == b.l_opt
        assert a.moves == b.moves
        assert a.excluded == b.excluded
        assert a.exclude_reason == b.exclude_reason
        assert b.solve_time_seconds is None  # not stored in {task}.jsonl


def test_write_and_read_jsonl_round_trip_blocks(tmp_path):
    original = inst_mod.generate_cell("blocks", 5, count=5)
    path = tmp_path / "blocks.jsonl"
    inst_mod.write_jsonl(original, path)
    read_back = inst_mod.read_jsonl(path, "blocks")
    for a, b in zip(original, read_back):
        assert a.start == b.start
        assert a.goal == b.goal
        assert a.moves == b.moves


def test_regeneration_is_byte_identical(tmp_path):
    first = inst_mod.generate_cell("hanoi", 4, count=5)
    second = inst_mod.generate_cell("hanoi", 4, count=5)

    path_a = tmp_path / "a.jsonl"
    path_b = tmp_path / "b.jsonl"
    inst_mod.write_jsonl(first, path_a)
    inst_mod.write_jsonl(second, path_b)

    assert path_a.read_bytes() == path_b.read_bytes()


def test_write_timing_jsonl(tmp_path):
    cell = inst_mod.generate_cell("hanoi", 4, count=3)
    path = tmp_path / "solve_times.jsonl"
    inst_mod.write_timing_jsonl(cell, path)
    lines = path.read_text().splitlines()
    assert len(lines) == 3
    for line, instance in zip(lines, cell):
        record = json.loads(line)
        assert record["instance_id"] == instance.instance_id
        assert record["solve_time_seconds"] == instance.solve_time_seconds


# ---------------------------------------------------------------------------
# Stored solutions replay correctly, across a small generated cell
# ---------------------------------------------------------------------------


def test_all_stored_hanoi_solutions_replay_to_goal():
    cell = inst_mod.generate_cell("hanoi", 5, count=5)
    for instance in cell:
        assert instance.excluded is False
        res = hanoi.validate_sequence(instance.start, instance.moves, instance.goal)
        assert res["reached_goal"] is True
        assert res["first_invalid_index"] is None
        assert len(instance.moves) == instance.l_opt


def test_all_stored_blocks_solutions_replay_to_goal():
    cell = inst_mod.generate_cell("blocks", 6, count=5)
    for instance in cell:
        assert instance.excluded is False
        res = bw.validate_sequence(instance.start, instance.moves, instance.goal)
        assert res["reached_goal"] is True
        assert res["first_invalid_index"] is None
        assert len(instance.moves) == instance.l_opt


# ---------------------------------------------------------------------------
# Summary statistics
# ---------------------------------------------------------------------------


def _make_fixture_instance(task, n, i, l_opt, solve_time, excluded, reason=None):
    return inst_mod.Instance(
        instance_id=inst_mod.make_instance_id(task, n, i),
        task=task,
        n=n,
        seed=0,
        start=(),
        goal=(),
        l_opt=None if excluded else l_opt,
        moves=None if excluded else (),
        solve_time_seconds=solve_time,
        excluded=excluded,
        exclude_reason=reason,
    )


def test_summary_rows_computes_correct_statistics():
    cell = [
        _make_fixture_instance("hanoi", 3, 0, l_opt=5, solve_time=0.1, excluded=False),
        _make_fixture_instance("hanoi", 3, 1, l_opt=9, solve_time=0.3, excluded=False),
        _make_fixture_instance(
            "hanoi", 3, 2, l_opt=None, solve_time=600.0, excluded=True,
            reason="solve_cap_exceeded",
        ),
    ]
    rows = inst_mod.summary_rows({"hanoi": cell})
    assert len(rows) == 1
    row = rows[0]
    assert row["task"] == "hanoi"
    assert row["n"] == 3
    assert row["count"] == 3
    assert row["cap_hits"] == 1
    assert row["l_opt_min"] == 5
    assert row["l_opt_median"] == 7
    assert row["l_opt_max"] == 9
    assert row["solve_time_min"] == pytest.approx(0.1)
    assert row["solve_time_median"] == pytest.approx(0.3)
    assert row["solve_time_max"] == pytest.approx(600.0)


def test_summary_rows_handles_a_cell_with_no_solved_instances():
    cell = [
        _make_fixture_instance(
            "blocks", 4, 0, l_opt=None, solve_time=600.0, excluded=True,
            reason="solve_cap_exceeded",
        ),
    ]
    rows = inst_mod.summary_rows({"blocks": cell})
    row = rows[0]
    assert row["cap_hits"] == 1
    assert row["l_opt_min"] is None
    assert row["l_opt_median"] is None
    assert row["l_opt_max"] is None


def test_summarize_renders_a_nonempty_markdown_table():
    cell = [
        _make_fixture_instance("hanoi", 3, 0, l_opt=5, solve_time=0.1, excluded=False),
    ]
    text = inst_mod.summarize({"hanoi": cell})
    assert isinstance(text, str)
    assert "hanoi" in text
    assert "3" in text
