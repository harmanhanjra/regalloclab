# ARCHITECTURE — RegAllocLab

```
gen.py ──seeded programs──▶ verify.py ──▶ exit code
                               │
 ir.py (IR, validation)        ├─ P1: interp.run(original) vs run(allocated)
 liveness.py (fixpoint,        ├─ P2: interference_edges × assignment
             interference)     ├─ P3: chromatic_number oracle (≤10 nodes)
 coloring.py (Briggs color,    └─ M : BrokenAllocator must trip P1/P2
              spill rewrite)
 linearscan.py (interval scan)  interp.py (vreg interpreter = machine model)
```

## Data flow of one allocation
Function(validate) → liveness fixpoint → interference edges → Briggs stack → select
colors → spilled? → rewrite (loads/stores, fresh temps, new slots) → loop → assignment
{vreg → rX} → rename to physical → executable program.

## Design decisions
- **Conservative interference** (extra edges allowed): can cause extra spills, never
  incorrect sharing — keeps P2 check simple and sound.
- **Spill pool**: victims drawn only from values that existed before rewriting. Reload
  temporaries are single-use and re-spilling them causes infinite regress (caught by
  the harness during development).
- **Force-spill on temp pressure**: when temps cannot fit because long-lived values hog
  registers, spill the highest-degree pool neighbor. Guarantees progress: each round
  permanently removes one long-lived value from register pressure.
- **Interpreter as machine model**: the allocated program is just IR over rN names with
  load/store, executed by the same engine — no second semantics to keep in sync.
