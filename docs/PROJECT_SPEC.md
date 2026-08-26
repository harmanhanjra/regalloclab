# PROJECT_SPEC — RegAllocLab

## Goal
A register allocator whose output is *verified*, not assumed: semantic equivalence,
interference invariants, and optimality-oracle checks exposed as a CI exit-code gate.

## IR
- Three-address code; blocks with layout-order fall-through.
- Terminators: `ret src` | `jmp label` | `brz src, label` (taken→label, else next block).
- Ops: `const dst imm`, `mov`, `add/sub/mul/div dst a b` (div truncating).
- Spill ops added by the rewriter: `load dst slot`, `store src slot`.
- Register names: virtual `vN`, physical `rN` (`^[vr]\d+$`).

## Allocation pipeline
1. CFG from block layout/terminators.
2. Backward dataflow liveness to fixpoint (reverse block order for fast convergence).
3. Conservative interference graph (def-vs-live plus pairwise simultaneity).
4. Briggs simplify/select coloring; spill victims chosen ONLY from original long-lived
   values (never reload temporaries) and, when temporaries cannot fit, the highest-degree
   pool neighbor is force-spilled instead.
5. Chaitin spill rewrite: per-slot memory residence, load-before-use / store-after-def
   into fresh short-lived temporaries; unique slot numbers via a running counter.
6. Iterate until fully colored; rename vregs → physical registers.

## Second backend
Poletto–Sarwar linear scan over live intervals (comparison metrics only).

## Verification harness (`regalloclab-verify`)
- P1 semantic equivalence: reference interpreter vs allocated program on a K-register
  machine model across seeded random programs.
- P2 interference invariant post-allocation.
- P3 exhaustive chromatic-number oracle for graphs ≤10 nodes (no spill if chi ≤ k;
  properness of final coloring).
- M mutation check: BrokenAllocator must be flagged.

## Constraints
k ≥ 2 physical registers (binary ops keep two operands simultaneously live).
Zero dependencies; Python ≥3.9 stdlib only; deterministic seeds; step budget 100k.
