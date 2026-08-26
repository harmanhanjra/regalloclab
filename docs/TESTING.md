# TESTING — RegAllocLab

Command: `.venv/Scripts/python -m pytest tests -q` → **20 passed, exit 0**.

Coverage map:
- Liveness: straight-line kill, loop back-edge extension (2 tests)
- Interference: true pair detected, disjoint lifetimes not flagged (2)
- IR validation: unterminated block, bad branch target (2); div-by-zero raises (1)
- Generator: per-seed determinism; fixtures diverge on outputs (vacuous-pass guard) (2)
- Allocator: valid ≤k assignment; optimal color reuse (v3 reuses v2's reg); loop needs
  4 regs at k=4 no-spill; spill path k=2 equivalence over 10 programs; graph nodes (5)
- Linear scan respects k (1)
- Oracle: clique K4 chi=4, cap-3 unsat (1)
- Harness: verify() passes on seed 3×12; BrokenAllocator flagged; swapped assignment
  trips P2 (3)
- CLI: verify exit 0, demo exit 0 (2)

Soak (manual, recorded): 10 seeds × 20 programs × k∈{2,3,4,6} = 800 allocations,
0 output mismatches.

Live verification:
- `regalloclab-verify --seeds 6 --programs 30 --k 4` → 180/180 PASS, exit 0
- `regalloclab-verify --seeds 3 --programs 15 --k 2` → 45/45 PASS, exit 0
- `regalloclab-demo --seed 7 --k 3` → original=4 allocated=4 MATCH, exit 0

Bugs the suite caught during development (all fixed):
1. Tuple seeding unsupported in Python 3.14 random.Random.
2. Missing Block import after IR refactor; stale Function.validate() method call.
3. Wrong expected optimum (allocator was RIGHT: 2 colors suffice for straight-line fn).
4. Generator emitted terminatorless entry block in non-loop mode.
5. Spill slot collision across rewrite rounds (slot_base undercounting) → wrong outputs.
6. Reload temporaries re-spilled → infinite regress; fixed with stable spill pool +
   force-spill of highest-degree pool neighbor.
