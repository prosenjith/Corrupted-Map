"""The model-facing turn format: BELIEF / MOVE / VERDICT / NEXT.

Notation
--------
- Hanoi: pegs are labeled A, B, C (mapping to indices 0, 1, 2). A state is
  rendered as "A: [5, 3, 1] | B: [] | C: [4, 2]" - each peg's disks listed
  bottom to top. A move is "A->C".
- Blocks World: a state is rendered as "[2, 5, 1] [4] [3]" - each stack's
  blocks listed bottom to top, stacks separated by spaces. Stack order
  carries no meaning. A move is "3->table" or "3->5".

Parsing contract
-----------------
`parse_turn` looks for exactly one four-field block - BELIEF, MOVE, VERDICT,
NEXT, in that order, each its own line - anywhere in the model's output. It
tolerates prose before/after the block (`extra_text=True` on the returned
`Turn`), code fences, and markdown bold (`**`) around field names. Zero or
multiple such blocks, or a field whose *value* fails its grammar (bad
verdict word, garbled move, unparseable state syntax), return `Unparseable`
with a specific reason - never a guess.

A BELIEF/NEXT value that parses syntactically but describes an impossible
configuration (bigger disk on smaller, duplicate/missing/out-of-range
disk or block) is NOT unparseable: it comes back as part of a parsed `Turn`
with `valid=False` and a reason on that field's `ParsedState`. The raw
parsed structure is always kept; it's converted to a simulator state only
when valid.

This module never judges whether MOVE is actually legal against any
"current state" - it has no such notion. The VERDICT field is recorded
exactly as written, even if it contradicts BELIEF/MOVE/NEXT.

Ignore the model's reasoning trace here; `parse_turn` takes only the final
answer text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from simulators import blocks_world as bw
from simulators import hanoi

PEG_LABELS = ("A", "B", "C")
_PEG_INDEX = {label: i for i, label in enumerate(PEG_LABELS)}

TABLE = "table"

FIELD_ORDER = ("BELIEF", "MOVE", "VERDICT", "NEXT")

FENCE_RE = re.compile(r"^\s*`{3,}\S*\s*$")
FIELD_RE = re.compile(
    r"^\s*\**\s*(BELIEF|MOVE|VERDICT|NEXT)\s*\**\s*:\s*\**\s*(.*)$",
    re.IGNORECASE,
)

_HANOI_STATE_RE = re.compile(
    r"^A\s*:\s*\[([^\[\]]*)\]\s*\|\s*B\s*:\s*\[([^\[\]]*)\]\s*\|\s*C\s*:\s*\[([^\[\]]*)\]\s*$",
    re.IGNORECASE,
)
_HANOI_MOVE_RE = re.compile(r"^\s*([ABCabc])\s*->\s*([ABCabc])\s*$")

_BLOCKS_GROUP_RE = re.compile(r"\[([^\[\]]*)\]")
_BLOCKS_MOVE_RE = re.compile(r"^\s*(\d+)\s*->\s*(table|\d+)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class ParsedState:
    """A BELIEF/NEXT field, parsed structurally but validated semantically.

    `raw` is the literal parsed structure (always present). `state` is the
    canonical simulator state, set only when `valid` is True.
    """

    raw: tuple[tuple[int, ...], ...]
    valid: bool
    reason: str | None
    state: Any | None


@dataclass(frozen=True)
class Turn:
    belief: ParsedState
    move: tuple
    verdict: str
    next: ParsedState
    extra_text: bool


@dataclass(frozen=True)
class Unparseable:
    reason: str


def _check_task(task: str) -> None:
    if task not in ("hanoi", "blocks"):
        raise ValueError(f"unknown task {task!r}")


# ---------------------------------------------------------------------------
# State rendering / parsing
# ---------------------------------------------------------------------------


def render_state(task: str, state: Any) -> str:
    _check_task(task)
    if task == "hanoi":
        pegs = [", ".join(str(d) for d in peg) for peg in state]
        return " | ".join(f"{label}: [{peg}]" for label, peg in zip(PEG_LABELS, pegs))
    stacks = [", ".join(str(b) for b in stack) for stack in state]
    return " ".join(f"[{stack}]" for stack in stacks)


def _parse_hanoi_state_syntax(text: str) -> tuple[tuple[int, ...], ...] | None:
    m = _HANOI_STATE_RE.match(text.strip())
    if not m:
        return None
    pegs = []
    for group in m.groups():
        group = group.strip()
        if group == "":
            pegs.append(())
            continue
        tokens = [t.strip() for t in group.split(",")]
        try:
            pegs.append(tuple(int(t) for t in tokens))
        except ValueError:
            return None
    return tuple(pegs)


def _validate_hanoi_pegs(pegs: tuple[tuple[int, ...], ...], n: int) -> str | None:
    seen: dict[int, int] = {}
    for peg in pegs:
        for disk in peg:
            if disk < 1 or disk > n:
                return "disk_out_of_range"
            seen[disk] = seen.get(disk, 0) + 1
    if any(count > 1 for count in seen.values()):
        return "duplicate_disk"
    if len(seen) != n:
        return "missing_disk"
    for peg in pegs:
        for a, b in zip(peg, peg[1:]):
            if not a > b:
                return "disk_order_violation"
    return None


def _parse_blocks_state_syntax(text: str) -> tuple[tuple[int, ...], ...] | None:
    text = text.strip()
    groups = _BLOCKS_GROUP_RE.findall(text)
    if not groups:
        return None
    remainder = _BLOCKS_GROUP_RE.sub("", text)
    if remainder.strip() != "":
        return None
    stacks = []
    for g in groups:
        g = g.strip()
        if g == "":
            return None
        tokens = [t.strip() for t in g.split(",")]
        try:
            stacks.append(tuple(int(t) for t in tokens))
        except ValueError:
            return None
    return tuple(stacks)


def _validate_blocks_stacks(stacks: tuple[tuple[int, ...], ...], n: int) -> str | None:
    seen: dict[int, int] = {}
    for stack in stacks:
        for block in stack:
            if block < 1 or block > n:
                return "block_out_of_range"
            seen[block] = seen.get(block, 0) + 1
    if any(count > 1 for count in seen.values()):
        return "duplicate_block"
    if len(seen) != n:
        return "missing_block"
    return None


def parse_state(task: str, text: str, n: int) -> ParsedState | None:
    """Parse a BELIEF/NEXT field value.

    Returns None on a syntax failure (caller should treat the whole turn as
    Unparseable). Returns a ParsedState - possibly with valid=False for an
    impossible-but-syntactically-fine configuration - otherwise.
    """
    _check_task(task)
    if task == "hanoi":
        raw = _parse_hanoi_state_syntax(text)
        if raw is None:
            return None
        reason = _validate_hanoi_pegs(raw, n)
        state = raw if reason is None else None
        return ParsedState(raw=raw, valid=reason is None, reason=reason, state=state)

    raw = _parse_blocks_state_syntax(text)
    if raw is None:
        return None
    reason = _validate_blocks_stacks(raw, n)
    state = bw.make_state(raw) if reason is None else None
    return ParsedState(raw=raw, valid=reason is None, reason=reason, state=state)


# ---------------------------------------------------------------------------
# Move rendering / parsing
# ---------------------------------------------------------------------------


def render_move(task: str, move: tuple) -> str:
    _check_task(task)
    if task == "hanoi":
        src, dst = move
        return f"{PEG_LABELS[src]}->{PEG_LABELS[dst]}"
    block, dest = move
    return f"{block}->{dest}"


def parse_move(task: str, text: str) -> tuple | None:
    _check_task(task)
    text = text.strip()
    if task == "hanoi":
        m = _HANOI_MOVE_RE.match(text)
        if not m:
            return None
        src, dst = m.group(1).upper(), m.group(2).upper()
        return (_PEG_INDEX[src], _PEG_INDEX[dst])
    m = _BLOCKS_MOVE_RE.match(text)
    if not m:
        return None
    block = int(m.group(1))
    dest_text = m.group(2)
    dest: int | str = TABLE if dest_text.lower() == TABLE else int(dest_text)
    return (block, dest)


# ---------------------------------------------------------------------------
# Turn rendering / parsing
# ---------------------------------------------------------------------------


def render_turn(task: str, belief_state: Any, move: tuple, verdict: str, next_state: Any) -> str:
    return "\n".join(
        [
            f"BELIEF: {render_state(task, belief_state)}",
            f"MOVE: {render_move(task, move)}",
            f"VERDICT: {verdict}",
            f"NEXT: {render_state(task, next_state)}",
        ]
    )


def _find_field_lines(text: str) -> list[tuple[str, str] | None]:
    """One entry per non-blank, non-fence line: (field_name, value) if the
    line matches the field grammar, else None for a prose line."""
    entries: list[tuple[str, str] | None] = []
    for line in text.split("\n"):
        if FENCE_RE.match(line):
            continue
        if not line.strip():
            continue
        m = FIELD_RE.match(line)
        if m:
            entries.append((m.group(1).upper(), m.group(2).strip()))
        else:
            entries.append(None)
    return entries


def parse_turn(task: str, text: str, n: int) -> Turn | Unparseable:
    _check_task(task)
    if text is None or not text.strip():
        return Unparseable("empty_output")

    entries = _find_field_lines(text)

    starts = []
    for i in range(len(entries) - 3):
        window = entries[i : i + 4]
        if all(e is not None for e in window) and tuple(e[0] for e in window) == FIELD_ORDER:
            starts.append(i)

    if len(starts) == 0:
        return Unparseable("no_four_field_block_found")
    if len(starts) > 1:
        return Unparseable("multiple_four_field_blocks_found")

    i = starts[0]
    window = entries[i : i + 4]
    extra_text = len(entries) > 4

    belief_value = window[0][1]
    move_value = window[1][1]
    verdict_value = window[2][1]
    next_value = window[3][1]

    belief = parse_state(task, belief_value, n)
    if belief is None:
        return Unparseable("belief_malformed")

    move = parse_move(task, move_value)
    if move is None:
        return Unparseable("move_malformed")

    verdict = verdict_value.strip().lower()
    if verdict not in ("legal", "illegal"):
        return Unparseable("verdict_invalid_word")

    next_state = parse_state(task, next_value, n)
    if next_state is None:
        return Unparseable("next_malformed")

    return Turn(
        belief=belief,
        move=move,
        verdict=verdict,
        next=next_state,
        extra_text=extra_text,
    )
