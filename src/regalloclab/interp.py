"""Interpreters: unbounded virtual-register reference semantics and the same
semantics executed post-allocation (vregs renamed to physical registers, spilled
values materialized via load/store)."""
from __future__ import annotations

from .ir import ARITH_OPS, DivError, Function, validate

STEP_BUDGET = 100_000


def run(fn: Function, budget: int = STEP_BUDGET) -> int:
    """Execute fn, return the returned integer value."""
    validate(fn)
    env: dict[str, int] = {}
    slots: dict[int, int] = {}
    name = "entry"
    steps = 0
    while True:
        blk = fn.blocks[name]
        jumped = False
        for ins in blk.instrs[:-1]:
            steps += 1
            if steps > budget:
                raise RuntimeError("step budget exceeded (possible unbounded loop)")
            if ins.op == "const":
                env[ins.dst] = int(ins.aux)
            elif ins.op == "load":
                env[ins.dst] = slots.get(int(ins.aux), 0)
            elif ins.op == "store":
                slots[int(ins.aux)] = env[ins.srcs[0]]
            elif ins.op == "mov":
                env[ins.dst] = env[ins.srcs[0]]
            elif ins.op in ARITH_OPS:
                a, b = env[ins.srcs[0]], env[ins.srcs[1]]
                if ins.op == "add":
                    env[ins.dst] = a + b
                elif ins.op == "sub":
                    env[ins.dst] = a - b
                elif ins.op == "mul":
                    env[ins.dst] = a * b
                else:
                    if b == 0:
                        raise DivError("division by zero")
                    env[ins.dst] = int(a / b)
            else:
                raise ValueError(f"unexpected op {ins.op!r}")
        t = blk.instrs[-1]
        steps += 1
        if steps > budget:
            raise RuntimeError("step budget exceeded (possible unbounded loop)")
        if t.op == "ret":
            return env[t.srcs[0]]
        if t.op == "jmp":
            name = str(t.aux)
        else:  # brz: taken -> label, else fall through in layout order
            cond = env[t.srcs[0]]
            if cond == 0:
                name = str(t.aux)
                jumped = True
            else:
                names = list(fn.blocks)
                name = names[names.index(blk.name) + 1]
        assert not jumped or name in fn.blocks
