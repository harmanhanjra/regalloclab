# RegAllocLab

A verified register allocator lab: **graph-coloring (Briggs/Chaitin) and linear-scan
backends** over a small three-address IR, shipped with a **seeded semantic-equivalence
verification harness** (`regalloclab-verify`) usable as a CI exit-code gate.

Educational allocators stop at "it printed some register names". RegAllocLab *proves*
its allocations:

- **P1 Semantic equivalence** — programs rewritten with spill loads/stores are executed on a
  K-register machine model and compared against the unbounded-register interpreter across
  seeded random programs. Any misallocation changes an observable output.
- **P2 Interference invariant** — no two simultaneously-live values ever share a physical
  register (checked post-allocation via CFG liveness).
- **P3 Optimality oracle** — for small interference graphs an exhaustive chromatic-number
  search decides whether K colors suffice; if they do, the allocator must succeed without
  spilling, and every produced coloring is verified proper and complete.
- **Mutation check** — a deliberately broken allocator (ignores interference) must fail the
  harness, proving the harness itself can detect bad allocations.

## What's inside

| Module | Purpose |
|---|---|
| `ir.py` | Three-address IR: blocks, conditional/unconditional branches, calls-free ops |
| `liveness.py` | Backward dataflow liveness to fixpoint over the CFG |
| `coloring.py` | Interference graph + Briggs simplify/select/spill + iterative spill rewrite |
| `linearscan.py` | Poletto–Sarwar linear scan over live intervals |
| `interp.py` | Unbounded-virtual-reg interpreter and K-register machine model |
| `gen.py` | Seeded random IR program generator (straight-line code + bounded loops) |
| `verify.py` | Properties P1–P3 + mutation check; returns violations |

## Usage

```bash
pip install -e .
regalloclab-verify --seeds 12 --programs 25 --k 4     # exit 0 = all properties hold
regalloclab-demo                                      # allocate one loop program end-to-end
```

```python
from regalloclab.ir import Function, Block, Instr
from regalloclab.coloring import allocate_coloring

fn = Function("f", {"entry": Block("entry", [
    Instr("const", "v0", (), 0),
    Instr("const", "v1", (), 1),
    Instr("add",   "v2", ("v0", "v1")),
    Instr("ret",   None, ("v2",)),
])})
result = allocate_coloring(fn, k=4)
print(result.assignment)   # {'v0': 'r0', 'v1': 'r1', 'v2': 'r2'}
```

## Verification results

See `docs/TESTING.md`. The harness caught real bugs during development (recorded in
`docs/RETROSPECTIVE.md`).

## License

MIT
