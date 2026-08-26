"""Seeded random IR program generator.

Guarantees: every use is dominated by a def (single-entry chain CFG with a bounded
loop), divisors are never zero, and loops always terminate (the counter register is
decremented in place until it reaches zero, then brz exits).
"""
from __future__ import annotations

import random

from .ir import ARITH_OPS, Block, Function, Instr


def gen_program(rng: random.Random, vid_start: int = 0):
    """Returns (Function, next_vreg_id)."""
    vid = vid_start

    def nv() -> str:
        nonlocal vid
        vid += 1
        return f"v{vid}"

    has_loop = rng.random() < 0.6

    entry: list[Instr] = []
    pool: list[str] = []

    def arith(dst_pool_append: bool = True) -> None:
        op = rng.choice(ARITH_OPS)
        if op == "div":
            b = nv()
            entry.append(Instr("const", b, (), rng.randint(1, 5)))
        else:
            b = rng.choice(pool)
        d = nv()
        entry.append(Instr(op, d, (rng.choice(pool), b)))
        if dst_pool_append:
            pool.append(d)

    # two seeded constants so every later op has operands
    for imm in (rng.randint(1, 9), rng.randint(1, 9)):
        d = nv()
        entry.append(Instr("const", d, (), imm))
        pool.append(d)
    for _ in range(rng.randint(1, 5)):
        arith()

    blocks: dict[str, Block] = {}
    one = nv()
    entry.append(Instr("const", one, (), 1))

    if has_loop:
        counter = nv()
        entry.append(Instr("const", counter, (), rng.randint(1, 4)))
        entry.append(Instr("jmp", None, (), "body"))
        blocks["entry"] = Block("entry", entry)
        body: list[Instr] = []
        for _ in range(rng.randint(1, 4)):
            op = rng.choice(ARITH_OPS)
            if op == "div":
                b = nv()
                body.append(Instr("const", b, (), rng.randint(1, 5)))
                body.append(Instr(op, nv(), (rng.choice(pool), b)))
            else:
                body.append(Instr(op, nv(), (rng.choice(pool), rng.choice(pool))))
            pool.append(body[-1].dst)
        body.append(Instr("sub", counter, (counter, one)))
        body.append(Instr("brz", None, (counter,), "exit"))
        blocks["body"] = Block("body", body)
    else:
        entry.append(Instr("jmp", None, (), "exit"))
        blocks["entry"] = Block("entry", entry)

    exit_instrs: list[Instr] = []
    for _ in range(rng.randint(1, 4)):
        op = rng.choice(ARITH_OPS)
        if op == "div":
            b = nv()
            exit_instrs.append(Instr("const", b, (), rng.randint(1, 5)))
            exit_instrs.append(Instr(op, nv(), (rng.choice(pool), b)))
        else:
            exit_instrs.append(Instr(op, nv(), (rng.choice(pool), rng.choice(pool))))
        pool.append(exit_instrs[-1].dst)
    result = rng.choice(pool)
    exit_instrs.append(Instr("ret", None, (result,)))
    blocks["exit"] = Block("exit", exit_instrs)

    return Function("gen", blocks), vid


def gen_programs(seed: int, count: int):
    """Deterministic sequence of (program_index, function). One RNG per program."""
    out = []
    vid = 0
    for i in range(count):
        rng = random.Random(seed * 1_000_003 + i)
        fn, vid = gen_program(rng, vid)
        out.append((i, fn))
    return out
