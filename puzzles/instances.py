"""Seeded, solved puzzle instances - the frozen input to the whole study.

Determinism
-----------
Each instance has a stable id, e.g. `hanoi-n07-i013`. Its seed is derived
from that id alone (no global salt), so regenerating the instance set from
the committed ids always reproduces the same start/goal/solution:

    seed = int.from_bytes(sha256(instance_id.encode("utf-8")).digest()[:8], "big")

i.e. the first 8 bytes, big-endian, of the SHA-256 digest of the UTF-8
instance id.

`start` and `goal` are drawn from one `random.Random(seed)` stream, in that
order, via the simulator's `random_state`. The only filter applied is
`start == goal`, which redraws `goal` (from the same stream) until it
differs - no other filter (no minimum length, no difficulty selection) is
ever applied; doing so would bias the instance set toward easy puzzles.

Solving happens in a subprocess (`multiprocessing.get_context("spawn")` -
`fork` is unsafe on macOS with newer Python and could turn an unrelated
child crash into a false "cap exceeded" exclusion) with a hard wall-clock
cap (`SOLVE_CAP_SECONDS`, default 10 minutes). An instance that hits the
cap is never resampled - it is excluded and counted
(`exclude_reason="solve_cap_exceeded"`).

Serialization
-------------
`solve_time_seconds` is measured wall-clock, not derived data, so it is
kept OUT of `{task}.jsonl` (via `instance_record`) to keep that file
byte-identical across regenerations. It lives in `solve_times.jsonl`
instead (via `timing_record`), alongside the summary.
"""

from __future__ import annotations

import hashlib
import json
import multiprocessing
import random
import statistics
import time
from dataclasses import dataclass
from pathlib import Path
from queue import Empty
from typing import Any

from simulators import blocks_world as bw
from simulators import hanoi

SOLVE_CAP_SECONDS = 600.0
INSTANCES_PER_CELL = 25
N_RANGES = {"hanoi": range(3, 11), "blocks": range(4, 13)}

_SIMULATORS = {"hanoi": hanoi, "blocks": bw}
_MP_CONTEXT = multiprocessing.get_context("spawn")


def make_instance_id(task: str, n: int, i: int) -> str:
    return f"{task}-n{n:02d}-i{i:03d}"


def derive_seed(instance_id: str) -> int:
    """First 8 bytes, big-endian, of SHA-256(utf-8 instance id). See module
    docstring; deterministic from the id alone."""
    digest = hashlib.sha256(instance_id.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], byteorder="big")


@dataclass(frozen=True)
class Instance:
    instance_id: str
    task: str
    n: int
    seed: int
    start: tuple
    goal: tuple
    l_opt: int | None
    moves: tuple | None
    solve_time_seconds: float | None
    excluded: bool
    exclude_reason: str | None


def _solve_worker(task: str, start: Any, goal: Any, result_queue: Any) -> None:
    simulator = _SIMULATORS[task]
    t0 = time.perf_counter()
    moves = simulator.solve(start, goal)
    elapsed = time.perf_counter() - t0
    result_queue.put((elapsed, moves))


def _solve_with_cap(
    task: str, start: Any, goal: Any, cap_seconds: float
) -> tuple[list[Any] | None, float, bool]:
    """Returns (moves_or_none, solve_time_seconds, timed_out)."""
    result_queue = _MP_CONTEXT.Queue()
    proc = _MP_CONTEXT.Process(target=_solve_worker, args=(task, start, goal, result_queue))
    t0 = time.perf_counter()
    proc.start()
    proc.join(timeout=cap_seconds)
    if proc.is_alive():
        proc.terminate()
        proc.join()
        return None, time.perf_counter() - t0, True
    try:
        elapsed, moves = result_queue.get_nowait()
    except Empty:
        # Child exited without a result (crash) - never silently treat this
        # as solved; count it the same way as a cap-exceeded exclusion.
        return None, time.perf_counter() - t0, True
    return moves, elapsed, False


def generate_instance(
    task: str, n: int, i: int, cap_seconds: float = SOLVE_CAP_SECONDS
) -> Instance:
    if task not in _SIMULATORS:
        raise ValueError(f"unknown task {task!r}")
    simulator = _SIMULATORS[task]
    instance_id = make_instance_id(task, n, i)
    seed = derive_seed(instance_id)
    rng = random.Random(seed)

    start = simulator.random_state(n, rng)
    goal = simulator.random_state(n, rng)
    while goal == start:
        goal = simulator.random_state(n, rng)

    moves, solve_time, timed_out = _solve_with_cap(task, start, goal, cap_seconds)
    if timed_out:
        return Instance(
            instance_id=instance_id,
            task=task,
            n=n,
            seed=seed,
            start=start,
            goal=goal,
            l_opt=None,
            moves=None,
            solve_time_seconds=solve_time,
            excluded=True,
            exclude_reason="solve_cap_exceeded",
        )
    return Instance(
        instance_id=instance_id,
        task=task,
        n=n,
        seed=seed,
        start=start,
        goal=goal,
        l_opt=len(moves),
        moves=tuple(moves),
        solve_time_seconds=solve_time,
        excluded=False,
        exclude_reason=None,
    )


def generate_cell(
    task: str, n: int, count: int = INSTANCES_PER_CELL, cap_seconds: float = SOLVE_CAP_SECONDS
) -> list[Instance]:
    return [generate_instance(task, n, i, cap_seconds=cap_seconds) for i in range(count)]


def generate_all(cap_seconds: float = SOLVE_CAP_SECONDS) -> dict[str, list[Instance]]:
    return {
        task: [
            inst
            for n in ns
            for inst in generate_cell(task, n, INSTANCES_PER_CELL, cap_seconds)
        ]
        for task, ns in N_RANGES.items()
    }


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------


def _state_to_json(state: Any) -> list[list[Any]]:
    return [list(part) for part in state]


def _state_from_json(data: list[list[Any]]) -> tuple:
    return tuple(tuple(part) for part in data)


def instance_record(inst: Instance) -> dict:
    """The {task}.jsonl record: everything about the instance except the
    measured solve time, so this file is byte-identical across
    regenerations."""
    return {
        "instance_id": inst.instance_id,
        "task": inst.task,
        "n": inst.n,
        "seed": inst.seed,
        "start": _state_to_json(inst.start),
        "goal": _state_to_json(inst.goal),
        "l_opt": inst.l_opt,
        "moves": None if inst.moves is None else [list(m) for m in inst.moves],
        "excluded": inst.excluded,
        "exclude_reason": inst.exclude_reason,
    }


def timing_record(inst: Instance) -> dict:
    """The solve_times.jsonl record: just the measured timing, no instance
    data (start/goal/moves)."""
    return {
        "instance_id": inst.instance_id,
        "task": inst.task,
        "n": inst.n,
        "solve_time_seconds": inst.solve_time_seconds,
        "excluded": inst.excluded,
        "exclude_reason": inst.exclude_reason,
    }


def _instance_from_record(record: dict) -> Instance:
    moves = record["moves"]
    return Instance(
        instance_id=record["instance_id"],
        task=record["task"],
        n=record["n"],
        seed=record["seed"],
        start=_state_from_json(record["start"]),
        goal=_state_from_json(record["goal"]),
        l_opt=record["l_opt"],
        moves=None if moves is None else tuple(tuple(m) for m in moves),
        solve_time_seconds=None,  # not stored in {task}.jsonl; see timing_record
        excluded=record["excluded"],
        exclude_reason=record["exclude_reason"],
    )


def write_jsonl(instances: list[Instance], path: str | Path) -> None:
    path = Path(path)
    with path.open("w") as f:
        for inst in instances:
            f.write(json.dumps(instance_record(inst)))
            f.write("\n")


def read_jsonl(path: str | Path, task: str) -> list[Instance]:
    path = Path(path)
    out = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            if record["task"] != task:
                raise ValueError(
                    f"record {record['instance_id']!r} has task {record['task']!r}, "
                    f"expected {task!r}"
                )
            out.append(_instance_from_record(record))
    return out


def write_timing_jsonl(instances: list[Instance], path: str | Path) -> None:
    path = Path(path)
    with path.open("w") as f:
        for inst in instances:
            f.write(json.dumps(timing_record(inst)))
            f.write("\n")


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------


def summary_rows(instances_by_task: dict[str, list[Instance]]) -> list[dict]:
    rows = []
    for task, instances in instances_by_task.items():
        by_n: dict[int, list[Instance]] = {}
        for inst in instances:
            by_n.setdefault(inst.n, []).append(inst)
        for n in sorted(by_n):
            cell = by_n[n]
            solved = [inst for inst in cell if not inst.excluded]
            l_opts = [inst.l_opt for inst in solved]
            solve_times = [inst.solve_time_seconds for inst in cell]
            rows.append(
                {
                    "task": task,
                    "n": n,
                    "count": len(cell),
                    "cap_hits": len(cell) - len(solved),
                    "l_opt_min": min(l_opts) if l_opts else None,
                    "l_opt_median": statistics.median(l_opts) if l_opts else None,
                    "l_opt_max": max(l_opts) if l_opts else None,
                    "solve_time_min": min(solve_times) if solve_times else None,
                    "solve_time_median": statistics.median(solve_times) if solve_times else None,
                    "solve_time_max": max(solve_times) if solve_times else None,
                }
            )
    return rows


def _fmt(value: float | int | None) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def summarize(instances_by_task: dict[str, list[Instance]]) -> str:
    rows = summary_rows(instances_by_task)
    header = (
        "| task | n | count | cap_hits | l_opt_min | l_opt_median | l_opt_max "
        "| solve_s_min | solve_s_median | solve_s_max |"
    )
    sep = "|---|---|---|---|---|---|---|---|---|---|"
    lines = [header, sep]
    for r in rows:
        lines.append(
            "| {task} | {n} | {count} | {cap_hits} | {l_opt_min} | {l_opt_median} | "
            "{l_opt_max} | {solve_time_min} | {solve_time_median} | {solve_time_max} |".format(
                task=r["task"],
                n=r["n"],
                count=r["count"],
                cap_hits=r["cap_hits"],
                l_opt_min=_fmt(r["l_opt_min"]),
                l_opt_median=_fmt(r["l_opt_median"]),
                l_opt_max=_fmt(r["l_opt_max"]),
                solve_time_min=_fmt(r["solve_time_min"]),
                solve_time_median=_fmt(r["solve_time_median"]),
                solve_time_max=_fmt(r["solve_time_max"]),
            )
        )
    return "\n".join(lines)


if __name__ == "__main__":
    out_dir = Path(__file__).resolve().parent.parent / "data" / "instances"
    out_dir.mkdir(parents=True, exist_ok=True)

    instances_by_task = generate_all()

    all_instances: list[Instance] = []
    for task, instances in instances_by_task.items():
        write_jsonl(instances, out_dir / f"{task}.jsonl")
        all_instances.extend(instances)
    write_timing_jsonl(all_instances, out_dir / "solve_times.jsonl")

    summary_text = summarize(instances_by_task)
    (out_dir / "summary.md").write_text(summary_text + "\n")
    print(summary_text)
