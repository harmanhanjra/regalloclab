"""Backward dataflow liveness analysis to fixpoint + interference graph."""
from __future__ import annotations

from .ir import Function, successors


def block_use_def(blk_instrs):
    """(uses_before_any_def, defs) for one block's instruction list."""
    uses: set[str] = set()
    defs: set[str] = set()
    for ins in blk_instrs:
        for s in ins.srcs:
            if s not in defs:
                uses.add(s)
        if ins.dst:
            defs.add(ins.dst)
    return uses, defs


def liveness(fn: Function) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Returns (live_in, live_out) per block name."""
    succ = successors(fn)
    ud = {name: block_use_def(blk.instrs) for name, blk in fn.blocks.items()}
    live_in = {name: set() for name in fn.blocks}
    live_out = {name: set() for name in fn.blocks}
    changed = True
    while changed:
        changed = False
        for name in reversed(list(fn.blocks)):
            out: set[str] = set()
            for s in succ[name]:
                out |= live_in[s]
            new_in = ud[name][0] | (out - ud[name][1])
            if out != live_out[name] or new_in != live_in[name]:
                live_out[name] = out
                live_in[name] = new_in
                changed = True
    return live_in, live_out


def interference_edges(fn: Function) -> set[tuple[str, str]]:
    """Conservative undirected interference pairs (superset of true simultaneity).

    Two vregs interfere if one is defined while the other is live, or if they are
    ever simultaneously live after an instruction. Conservative extra edges are safe:
    they can only cause more spilling, never incorrect sharing.
    """
    _, live_out = liveness(fn)
    edges: set[tuple[str, str]] = set()
    for name, blk in fn.blocks.items():
        cur = set(live_out[name])
        for i in range(len(blk.instrs) - 1, -1, -1):
            ins = blk.instrs[i]
            live_now = cur - ({ins.dst} if ins.dst else set())
            group = sorted(live_now)
            for x_i, x in enumerate(group):
                for y in group[x_i + 1:]:
                    edges.add((x, y))
                if ins.dst and ins.dst != x:
                    edges.add((min(ins.dst, x), max(ins.dst, x)))
            if ins.dst:
                cur.discard(ins.dst)
            cur.update(ins.srcs)
    return edges
