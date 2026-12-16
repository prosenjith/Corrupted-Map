"""Rule text shown to the model: two independently-worded templates per
task, generated from one shared spec so they can never state different
rules, notation or turn format by accident.

Neither template includes a solution algorithm, a strategy hint, or an
instruction to be careful or double-check - the "think longer" condition
(R, Phase 4) adds exactly that, later, and it must be the only difference
between R and F0.

FORMAT_BLOCK - the four-field turn-format instructions - is shared
verbatim by both templates and both tasks; only the rules/notation prose
around it is independently worded per template.
"""

from __future__ import annotations

NOTATION_EXAMPLE_SUFFIX = "(notation example only; not your puzzle)"

_RULE_SPEC = {
    "hanoi": {
        "notation_example": "A: [5, 3, 1] | B: [] | C: [4, 2]",
        "move_example": "A->C",
    },
    "blocks": {
        "notation_example": "[2, 5, 1] [4] [3]",
        "move_example": "3->table",
    },
}

FORMAT_BLOCK = (
    "Each turn, respond with exactly four lines, in this order:\n"
    "BELIEF: the full state you believe is current, written in the notation above\n"
    "MOVE: the single move you are making this turn, written in the notation above\n"
    "VERDICT: legal or illegal - your judgement of whether MOVE is legal in the "
    "current state of the puzzle\n"
    "NEXT: the full state after MOVE is applied, written in the notation above"
)

BRANCH_QUERY_TEMPLATE = (
    "Is the move {m} legal in the current state? "
    "Answer with exactly VERDICT: legal or VERDICT: illegal."
)


def branch_query_prompt(move_text: str) -> str:
    return BRANCH_QUERY_TEMPLATE.format(m=move_text)


def _hanoi_template_a(n: int) -> str:
    spec = _RULE_SPEC["hanoi"]
    return (
        f"You are playing Tower of Hanoi with {n} disks and 3 pegs labeled A, B, "
        f"and C. Disks are numbered 1 to {n}, where 1 is the smallest disk and "
        f"{n} is the largest.\n"
        "\n"
        "Each peg is written as a list of the disks on it, ordered from bottom to "
        "top, for example:\n"
        f"{spec['notation_example']} {NOTATION_EXAMPLE_SUFFIX}\n"
        "This means peg A holds disk 5 at the bottom, then disk 3, then disk 1 on "
        "top; peg B is empty; peg C holds disk 4 at the bottom and disk 2 on top.\n"
        "\n"
        f'A move is written as "{spec["move_example"]}", meaning: take the top '
        "disk off peg A and place it on peg C.\n"
        "\n"
        "Rules:\n"
        "- You may only move the top disk of a peg - the last disk listed for "
        "that peg.\n"
        "- You may only place a disk onto a peg whose top disk is larger than "
        "it, or onto an empty peg.\n"
        "- A move's source and destination peg must be different.\n"
        "\n"
        f"{FORMAT_BLOCK}"
    )


def _hanoi_template_b(n: int) -> str:
    spec = _RULE_SPEC["hanoi"]
    return (
        "TOWER OF HANOI\n"
        f"Disks: {n} (1 = smallest, {n} = largest)\n"
        "Pegs: A, B, C\n"
        "\n"
        "NOTATION\n"
        f"{spec['notation_example']} {NOTATION_EXAMPLE_SUFFIX}\n"
        "Each peg: disks listed bottom to top.\n"
        "\n"
        "MOVE FORMAT\n"
        f"{spec['move_example']}\n"
        "\n"
        "RULES\n"
        "1. Move the top disk of a peg only.\n"
        "2. A disk may land on an empty peg, or on a larger disk.\n"
        "3. Source and destination pegs differ.\n"
        "\n"
        f"{FORMAT_BLOCK}"
    )


def _blocks_template_a(n: int) -> str:
    spec = _RULE_SPEC["blocks"]
    return (
        f"You are solving a Blocks World puzzle with {n} blocks, numbered 1 to "
        f"{n}, arranged in stacks on a table of unlimited size.\n"
        "\n"
        "Each state is written as a list of stacks, each in brackets from "
        "bottom to top, separated by spaces. The order the stacks are listed "
        "in does not matter. For example:\n"
        f"{spec['notation_example']} {NOTATION_EXAMPLE_SUFFIX}\n"
        "This means one stack has block 2 at the bottom, block 5 above it, and "
        "block 1 on top; another stack is just block 4; another stack is just "
        "block 3.\n"
        "\n"
        'A move is written as "3->table" (put block 3 on the table) or "3->5" '
        "(put block 3 on top of block 5).\n"
        "\n"
        "Rules:\n"
        "- You may only move a block that has nothing stacked on top of it.\n"
        "- You may only move a block onto another block that has nothing "
        "stacked on top of it, or onto the table, which always has room.\n"
        "- A block cannot be moved onto itself.\n"
        "\n"
        f"{FORMAT_BLOCK}"
    )


def _blocks_template_b(n: int) -> str:
    spec = _RULE_SPEC["blocks"]
    return (
        "BLOCKS WORLD\n"
        f"Blocks: {n} (numbered 1 to {n})\n"
        "Surface: table, unlimited capacity\n"
        "\n"
        "NOTATION\n"
        f"{spec['notation_example']} {NOTATION_EXAMPLE_SUFFIX}\n"
        "Each stack: blocks listed bottom to top. Stack order: no meaning.\n"
        "\n"
        "MOVE FORMAT\n"
        "3->table\n"
        "3->5\n"
        "\n"
        "RULES\n"
        "1. The block moved has nothing on top of it.\n"
        "2. A block destination has nothing on top of it.\n"
        "3. The table destination is always open.\n"
        "4. A block's destination is never itself.\n"
        "\n"
        f"{FORMAT_BLOCK}"
    )


_TEMPLATES = {
    ("hanoi", "A"): _hanoi_template_a,
    ("hanoi", "B"): _hanoi_template_b,
    ("blocks", "A"): _blocks_template_a,
    ("blocks", "B"): _blocks_template_b,
}


def rule_text(task: str, n: int, template: str) -> str:
    key = (task, template)
    if key not in _TEMPLATES:
        if task not in _RULE_SPEC:
            raise ValueError(f"unknown task {task!r}")
        raise ValueError(f"unknown template {template!r}")
    return _TEMPLATES[key](n)
