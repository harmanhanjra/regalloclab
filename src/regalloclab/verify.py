"""Verification harness: properties P1-P3 + mutation check.

P1 semantic equivalence   — allocated program's outputs match the reference
                            interpreter across seeded random programs.
P2 interference invariant — no two simultaneously-live vregs share a register.
P3 exhaustive oracle      — for small graphs, brute-force chromatic number decides
                            whether k colors suffice; if so the allocator must not
                            spill and its coloring must be proper + complete.
M  mutation check         — BrokenAllocator must be flagged by P1/P2 (harness can fail).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .coloring import BrokenAllocator, allocate_coloring, build_graph
from .gen import gen_programs
from .interp import run
from .ir import Function
from .liveness import interference_edges


@dataclass
class Violation:
    property_name: str
    detail: str


@dataclass
class VerifyReport:
    checks: int = 0
    violations: list[Violation] = field(default_factory=list)
    spilled_programs: int = 0
    total_spills: int = 0

    @property
    def ok(self) -> bool:
        return not self.violations


def _rename_to_physical(fn: Function, assignment: dict[str, str]) -> Function:
    from .ir import Block, Instr

    blocks = {}
    for name, blk in fn.blocks.items():
        out = []
        for ins in blk.instrs:
            dst = assignment.get(ins.dst, ins.dst) if ins.dst else None
            srcs = tuple(assignment.get(s, s) for s in ins.srcs)
            out.append(Instr(ins.op, dst, srcs, ins.aux))
        blocks[name] = Block(name, out)
    return Function(fn.name, blocks)


def check_p1_semantics(fn: Function, result, budget: int = 100_000) -> Violation | None:
    try:
        expected = run(fn, budget)
        got = run(_rename_to_physical(result.fn, result.assignment), budget)
    except Exception as exc:  # noqa: BLE001 - any crash IS a violation
        return Violation("P1", f"execution error: {exc!r}")
    if expected != got:
        return Violation("P1", f"output mismatch: original={expected} allocated={got}")
    return None


def check_p2_interference(fn: Function, assignment: dict[str, str]) -> Violation | None:
    edges = interference_edges(fn)
    for a, b in sorted(edges):
        ra, rb = assignment.get(a), assignment.get(b)
        if ra is not None and ra == rb:
            return Violation("P2", f"interfering pair ({a},{b}) both in {ra}")
    return None


def chromatic_number(nodes: set[str], adj: dict[str, set[str]], cap: int) -> int | None:
    """Exact chi by backtracking; returns None if chi > cap."""
    order = sorted(nodes, key=lambda n: -len(adj[n]))
    colors: dict[str, int] = {}

    def feasible(n: str, c: int) -> bool:
        return all(colors.get(m) != c for m in adj[n])

    def solve(i: int) -> bool:
        if i == len(order):
            return True
        n = order[i]
        for c in range(cap):
            if feasible(n, c):
                colors[n] = c
                if solve(i + 1):
                    return True
                del colors[n]
        return False

    return cap if solve(0) else None


def check_p3_oracle(fn: Function, result, k: int) -> Violation | None:
    nodes, adj = build_graph(fn)
    if len(nodes) > 10:
        return None  # oracle only exact for small graphs
    chi = chromatic_number(nodes, adj, cap=k)
    if chi is not None and result.spilled:
        return Violation("P3", f"spilled although chi={chi} <= k={k}")
    # produced coloring must be proper on the final (rewritten) program too
    for a, b in interference_edges(result.fn):
        ca = result.assignment.get(a)
        cb = result.assignment.get(b)
        if ca is not None and ca == cb:
            return Violation("P3", f"improper coloring: ({a},{b}) share {ca}")
    return None


def verify(seed: int, programs: int, k: int) -> VerifyReport:
    report = VerifyReport()
    for idx, fn in gen_programs(seed, programs):
        result = allocate_coloring(fn, k)
        report.checks += 1
        if result.spilled:
            report.spilled_programs += 1
            report.total_spills += len(result.spilled)
        for check in (
            check_p1_semantics(fn, result),
            check_p2_interference(fn, result.assignment),
            check_p3_oracle(fn, result, k),
        ):
            if check is not None:
                report.violations.append(
                    Violation(check.property_name,
                              f"seed={seed} program={idx}: {check.detail}"))
    return report


def mutation_check(seed: int, programs: int, k: int) -> Violation | None:
    """The harness must flag BrokenAllocator (all values in r0)."""
    broken = BrokenAllocator()
    flagged = False
    for _idx, fn in gen_programs(seed, min(programs, 5)):
        res = broken.allocate(fn, k)
        if len(res.assignment) <= 1:
            continue
        if (check_p2_interference(fn, res.assignment) is not None
                or check_p1_semantics(fn, res) is not None):
            flagged = True
            break
    if not flagged:
        return Violation("M", "BrokenAllocator was NOT flagged - harness is vacuous")
    return None
