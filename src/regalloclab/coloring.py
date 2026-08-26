"""Interference graph construction + Briggs/Chaitin graph-coloring allocator with
iterative spill rewriting."""
from __future__ import annotations

from dataclasses import dataclass, field

from .ir import Block, Function, Instr
from .liveness import interference_edges


@dataclass
class AllocResult:
    fn: Function                       # final program (physical registers only)
    assignment: dict[str, str]         # final vreg -> physical register
    spilled: list[str] = field(default_factory=list)  # vregs that went through memory
    rounds: int = 1


def build_graph(fn: Function) -> tuple[set[str], dict[str, set[str]]]:
    nodes = set()
    for blk in fn.blocks.values():
        for ins in blk.instrs:
            if ins.dst:
                nodes.add(ins.dst)
            nodes.update(ins.srcs)
    adj: dict[str, set[str]] = {n: set() for n in nodes}
    for a, b in interference_edges(fn):
        adj[a].add(b)
        adj[b].add(a)
    return nodes, adj


def color_graph(nodes: set[str], adj: dict[str, set[str]], k: int,
                spill_pool: set[str] | None = None):
    """Briggs simplify/select. Returns (colors, spilled): vreg -> int or None.

    spill_pool restricts *actual* spill victims to pre-existing long-lived values;
    this prevents reload temporaries from being re-spilled (infinite regress).
    """
    degrees = {n: len(adj[n]) for n in nodes}
    neighbors = {n: set(adj[n]) for n in nodes}
    stack: list[str] = []
    remaining = set(nodes)
    while remaining:
        choice = None
        # simplify: any node with degree < k
        for n in sorted(remaining):
            if degrees[n] < k:
                choice = n
                break
        if choice is None:  # potential spill: highest degree within the pool
            pool = sorted(remaining & (spill_pool or remaining)) or sorted(remaining)
            choice = max(pool, key=lambda n: degrees[n])
        stack.append(choice)
        remaining.discard(choice)
        for m in neighbors[choice] & remaining:
            degrees[m] -= 1
    colors: dict[str, int | None] = {}
    while stack:
        n = stack.pop()
        used = {colors[m] for m in neighbors[n] if colors.get(m) is not None}
        free = [c for c in range(k) if c not in used]
        colors[n] = free[0] if free else None
    return colors, [n for n, c in colors.items() if c is None]


def rewrite_spills(fn: Function, spilled: list[str], vid_top: int,
                   slot_base: int = 0) -> tuple[Function, int]:
    """Chaitin spill rewrite: each spilled vreg lives in its own memory slot;
    defs store to it, uses load from it into fresh short-lived temporaries."""
    spill_set = set(spilled)
    slots = {v: slot_base + i for i, v in enumerate(sorted(spill_set))}
    tmp_n = vid_top
    new_blocks = {}
    for name, blk in fn.blocks.items():
        out: list[Instr] = []
        for ins in blk.instrs:
            # loads for spilled uses
            srcs = []
            for s in ins.srcs:
                if s in spill_set:
                    tmp_n += 1
                    t = f"v{tmp_n}"
                    out.append(Instr("load", t, (), slots[s]))
                    srcs.append(t)
                else:
                    srcs.append(s)
            dst = ins.dst
            extra: list[Instr] = []
            if dst in spill_set:
                tmp_n += 1
                t = f"v{tmp_n}"
                extra.append(Instr("store", None, (t,), slots[dst]))
                dst = t
            new_ins = Instr(ins.op, dst, tuple(srcs), ins.aux)
            out.append(new_ins)
            if extra:
                out.extend(extra)
        new_blocks[name] = Block(name, out)
    return Function(fn.name, new_blocks), tmp_n


def allocate_coloring(fn: Function, k: int, max_rounds: int = 64) -> AllocResult:
    """Iterative allocation: color, rewrite spills, repeat until fully colored."""
    work = fn
    vid_top = max((int(v[1:]) for v in _all_vregs(fn)), default=0)
    original_top = vid_top  # temps created by rewrites NEVER enter the spill pool
    all_spilled: list[str] = []
    assignment: dict[str, str] = {}
    rounds = 0
    next_slot = 0
    reg_names = [f"r{i}" for i in range(k)]
    while True:
        rounds += 1
        if rounds > max_rounds:
            raise RuntimeError("spill rewriting did not converge")
        nodes, adj = build_graph(work)
        pool = {n for n in nodes if int(n[1:]) <= original_top}
        colors, spilled = color_graph(nodes, adj, k, spill_pool=pool)
        # If reload temporaries cannot fit (long-lived values hog all registers),
        # force-spill the highest-degree pool neighbor instead of a temp.
        temp_victims = [s for s in spilled if s not in pool]
        if temp_victims:
            candidates = {m for t in temp_victims for m in adj[t]} & pool
            if candidates:
                victim = max(sorted(candidates), key=lambda n: len(adj[n]))
                spilled = [victim]
        if not spilled:
            assignment = {n: reg_names[c] for n, c in colors.items()}
            break
        all_spilled.extend(spilled)
        work, vid_top = rewrite_spills(work, spilled, vid_top,
                                       slot_base=next_slot)
        next_slot += len(spilled)
    return AllocResult(fn=work, assignment=assignment,
                       spilled=sorted(set(all_spilled)), rounds=rounds)


def _all_vregs(fn: Function) -> set[str]:
    out = set()
    for blk in fn.blocks.values():
        for ins in blk.instrs:
            if ins.dst:
                out.add(ins.dst)
            out.update(ins.srcs)
    return out


class BrokenAllocator:
    """Mutation target: ignores interference entirely (everything gets r0)."""

    def allocate(self, fn: Function, k: int) -> AllocResult:
        nodes, _adj = build_graph(fn)
        return AllocResult(
            fn=fn,
            assignment={n: "r0" for n in nodes},
            spilled=[],
            rounds=1,
        )
