"""Poletto-Sarwar linear scan over live intervals (comparison backend)."""
from __future__ import annotations

from dataclasses import dataclass

from .ir import Function
from .liveness import liveness


@dataclass
class ScanResult:
    assignment: dict[str, str]
    spilled: list[str]


def live_intervals(fn: Function) -> tuple[dict[str, list[int]], int]:
    """vreg -> [first_index, last_index] over layout-ordered instruction indices."""
    index = 0
    first: dict[str, int] = {}
    last: dict[str, int] = {}
    _, live_out = liveness(fn)
    for name, blk in fn.blocks.items():
        cur = set(live_out[name])
        for i in range(len(blk.instrs) - 1, -1, -1):
            pos = index + i
            ins = blk.instrs[i]
            for v in cur | set(ins.srcs) | ({ins.dst} if ins.dst else set()):
                first.setdefault(v, pos)
                last[v] = max(last.get(v, pos), pos)
            if ins.dst:
                cur.discard(ins.dst)
            cur.update(ins.srcs)
        index += len(blk.instrs)
    return {v: [first[v], last[v]] for v in first}, index


def linear_scan(fn: Function, k: int) -> ScanResult:
    intervals, _total = live_intervals(fn)
    order = sorted(intervals, key=lambda v: intervals[v][0])
    free: list[int] = list(range(k))
    active: list[tuple[int, str]] = []  # (end_pos, vreg)
    assignment: dict[str, str] = {}
    spilled: list[str] = []
    for v in order:
        start, end = intervals[v]
        # expire
        still = []
        for e, u in active:
            if e < start:
                freed = assignment.pop(u)
                free.append(int(freed[1:]))
            else:
                still.append((e, u))
        active = still
        if free:
            r = free.pop()
            assignment[v] = f"r{r}"
            active.append((end, v))
            active.sort()
        else:
            spilled.append(v)
    return ScanResult(assignment=assignment, spilled=spilled)
