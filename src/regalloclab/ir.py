"""Three-address IR for RegAllocLab.

A Function is a dict of named Blocks (dict order = layout order). Each block ends with
a terminator:
  ret src        | return value in src
  jmp label      | unconditional branch
  brz src, label | conditional branch: taken -> label, else falls through to the NEXT
                   block in layout order (must exist)

Non-terminator ops:
  const dst imm             | dst = imm
  mov dst src               | dst = src
  add/sub/mul/div dst a b   | dst = a OP b (div truncating; b == 0 raises DivError)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

VREG_RE = re.compile(r"^[vr]\d+$")  # vN virtual, rN physical post-allocation
LABEL_RE = re.compile(r"^[a-z_][a-z0-9_]*$")
ARITH_OPS = ("add", "sub", "mul", "div")


class IRError(ValueError):
    """Malformed IR."""


class DivError(ZeroDivisionError):
    """Runtime division by zero during interpretation."""


@dataclass
class Instr:
    op: str                       # const|mov|add|sub|mul|div|ret|jmp|brz
    dst: str | None               # vreg name or None for terminators
    srcs: tuple[str, ...] = ()    # source vregs
    aux: int | str | None = None  # immediate (const) or target label (brz/jmp)

    def uses(self) -> tuple[str, ...]:
        return self.srcs


@dataclass
class Block:
    name: str
    instrs: list[Instr] = field(default_factory=list)

    @property
    def terminator(self) -> Instr:
        if not self.instrs or self.instrs[-1].op not in ("ret", "jmp", "brz"):
            raise IRError(f"block {self.name!r} lacks a terminating instruction")
        return self.instrs[-1]


@dataclass
class Function:
    name: str
    blocks: dict[str, Block]


def validate(fn: Function) -> None:
    if not fn.blocks or "entry" not in fn.blocks:
        raise IRError("function needs an 'entry' block")
    names = list(fn.blocks)
    for name in names:
        blk = fn.blocks[name]
        if not LABEL_RE.match(name):
            raise IRError(f"bad block label {name!r}")
        _ = blk.terminator  # raises IRError if unterminated
        for ins in blk.instrs[:-1]:
            if ins.op in ("ret", "jmp", "brz"):
                raise IRError(f"terminator mid-block in {name!r}")
            if ins.dst is not None and not VREG_RE.match(ins.dst):
                raise IRError(f"bad dst {ins.dst!r} in {name!r}")
            if ins.op in ARITH_OPS and len(ins.srcs) != 2:
                raise IRError(f"{ins.op} needs exactly two sources")
            if ins.op in ("mov",) and len(ins.srcs) != 1:
                raise IRError("mov needs exactly one source")
        t = blk.instrs[-1]
        if t.op == "brz" and len(t.srcs) != 1:
            raise IRError("brz takes exactly one condition source")
        if t.op in ("jmp", "brz"):
            if str(t.aux) not in names:
                raise IRError(f"branch to unknown label {t.aux!r}")
            if t.op == "brz" and names.index(name) + 1 >= len(names):
                raise IRError(f"brz in last block {name!r} has no fall-through")


def successors(fn: Function) -> dict[str, list[str]]:
    """brz yields [taken, fall_through]; jmp [target]; ret []."""
    names = list(fn.blocks)
    out: dict[str, list[str]] = {}
    for i, name in enumerate(names):
        t = fn.blocks[name].terminator
        if t.op == "ret":
            out[name] = []
        elif t.op == "jmp":
            out[name] = [str(t.aux)]
        else:
            nxt = names[i + 1]
            out[name] = [str(t.aux), nxt]
    return out


def predecessors(fn: Function) -> dict[str, set[str]]:
    preds: dict[str, set[str]] = {b: set() for b in fn.blocks}
    for name, succs in successors(fn).items():
        for s in succs:
            preds[s].add(name)
    return preds


def referenced_vregs(fn: Function) -> set[str]:
    out: set[str] = set()
    for blk in fn.blocks.values():
        for ins in blk.instrs:
            if ins.dst:
                out.add(ins.dst)
            out.update(ins.srcs)
    return out
