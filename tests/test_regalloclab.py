"""RegAllocLab test suite."""
from __future__ import annotations

import pytest

from regalloclab.coloring import allocate_coloring, build_graph
from regalloclab.gen import gen_programs
from regalloclab.interp import DivError, run
from regalloclab.ir import Block, Function, Instr, IRError, validate
from regalloclab.liveness import interference_edges, liveness
from regalloclab.linearscan import linear_scan
from regalloclab.verify import (
    chromatic_number,
    mutation_check,
    verify,
)


def mk_fn(*block_tuples):
    blocks = {name: Block(name, list(instrs)) for name, instrs in block_tuples}
    return Function("t", blocks)


def straight_line():
    return mk_fn(("entry", [
        Instr("const", "v1", (), 4),
        Instr("const", "v2", (), 6),
        Instr("add", "v3", ("v1", "v2")),
        Instr("ret", None, ("v3",)),
    ]))


def loop_fn():
    # v_sum accumulates across the loop; classic liveness-across-backedge shape
    return mk_fn(
        ("entry", [
            Instr("const", "v4", (), 3),
            Instr("const", "v5", (), 2),
            Instr("const", "v6", (), 0),
            Instr("const", "v7", (), 3),
            Instr("jmp", None, (), "body"),
        ]),
        ("body", [
            Instr("mul", "v6", ("v6", "v5")),
            Instr("add", "v6", ("v6", "v4")),
            Instr("sub", "v7", ("v7", "v5")),
            Instr("brz", None, ("v7",), "exit"),
        ]),
        ("exit", [
            Instr("ret", None, ("v6",)),
        ]),
    )


# ---------- liveness ----------

def test_liveness_straight_line():
    live_in, live_out = liveness(straight_line())
    assert "v1" not in live_in["entry"]
    assert live_out["entry"] == set()


def test_liveness_loop_backedge():
    fn = loop_fn()
    live_in, _ = liveness(fn)
    # v4 and v5 are used inside the body, so they are live into it
    assert {"v4", "v5"} <= live_in["body"]


def test_interference_detects_simultaneous_values():
    edges = interference_edges(loop_fn())
    assert ("v4", "v5") in edges or ("v5", "v4") in edges


def test_interference_no_false_positive_disjoint():
    fn = mk_fn(("entry", [
        Instr("const", "v1", (), 1),
        Instr("const", "v2", (), 2),
        Instr("add", "v3", ("v1", "v2")),  # v1 dies here; v2 still live for next
        Instr("ret", None, ("v3",)),
    ]))
    edges = interference_edges(fn)
    assert not any({a, b} == {"v1", "v3"} for a, b in edges)


# ---------- ir ----------

def test_validate_rejects_unterminated_block():
    fn = mk_fn(("entry", [Instr("const", "v1", (), 1)]))
    with pytest.raises(IRError):
        validate(fn)


def test_validate_rejects_bad_target():
    fn = mk_fn(("entry", [
        Instr("const", "v1", (), 1),
        Instr("jmp", None, (), "nowhere"),
    ]))
    with pytest.raises(IRError):
        validate(fn)


def test_interp_div_by_zero_raises():
    fn = mk_fn(("entry", [
        Instr("const", "v1", (), 5),
        Instr("const", "v2", (), 0),
        Instr("div", "v3", ("v1", "v2")),
        Instr("ret", None, ("v3",)),
    ]))
    with pytest.raises(DivError):
        run(fn)


# ---------- generation ----------

def test_generator_deterministic_per_seed():
    a = [(i, f) for i, f in gen_programs(11, 3)]
    b = [(i, f) for i, f in gen_programs(11, 3)]
    for (ia, fa), (ib, fb) in zip(a, b):
        assert ia == ib
        assert str(fa.blocks) == str(fb.blocks)


def test_generated_programs_execute_and_diverge():
    outs = set()
    for _i, fn in gen_programs(5, 8):
        v = run(fn)
        outs.add(v)
    assert len(outs) > 1  # fixtures actually diverge on output


# ---------- allocation ----------

def test_allocator_basic_assignment():
    result = allocate_coloring(straight_line(), k=4)
    assert set(result.assignment.values()) <= {"r0", "r1", "r2", "r3"}
    assert len(set(result.assignment.values())) == 2  # v3 reuses v2's register


def test_allocator_loop_needs_multiple_regs():
    result = allocate_coloring(loop_fn(), k=4)
    assert not result.spilled
    assert run(loop_fn()) == run(result.fn)


def test_spill_path_tiny_k_still_correct():
    for idx, fn in gen_programs(42, 10):
        r4 = allocate_coloring(fn, k=8)
        if r4.spilled:
            continue
        # k>=2 required: binary ops keep two operands simultaneously live
        r2 = allocate_coloring(fn, k=2)
        assert run(r2.fn) == run(r4.fn), f"program {idx} diverged at k=2"


def test_linear_scan_respects_k():
    for _idx, fn in gen_programs(9, 10):
        res = linear_scan(fn, 4)
        assert len(set(res.assignment.values())) <= 4


def test_build_graph_nodes_complete():
    nodes, adj = build_graph(loop_fn())
    assert {"v4", "v5", "v6", "v7"} <= nodes
    assert all(m in adj for m in nodes)


# ---------- verification harness ----------

def test_chromatic_number_clique():
    adj = {"a": {"b", "c", "d"}, "b": {"a", "c", "d"},
           "c": {"a", "b", "d"}, "d": {"a", "b", "c"}}
    assert chromatic_number(set(adj), adj, cap=3) is None
    assert chromatic_number(set(adj), adj, cap=4) == 4


def test_verify_passes_on_seeds():
    report = verify(3, 12, 4)
    assert report.ok, [v.detail for v in report.violations]
    assert report.checks == 12


def test_mutation_check_flags_broken_allocator():
    assert mutation_check(3, 5, 4) is None  # None means correctly flagged


def test_p1_catches_swapped_assignment():
    from regalloclab.verify import check_p2_interference
    fn = loop_fn()
    # deliberately wrong: everything in one register must violate P2
    bad = {n: "r0" for n in build_graph(fn)[0]}
    assert check_p2_interference(fn, bad) is not None


# ---------- CLI ----------

def test_cli_verify_exit_zero():
    from regalloclab.cli import main_verify
    assert main_verify(["--seeds", "2", "--programs", "8", "--k", "4"]) == 0


def test_cli_demo_exit_zero():
    from regalloclab.cli import main_demo
    assert main_demo(["--seed", "7", "--k", "3"]) == 0
