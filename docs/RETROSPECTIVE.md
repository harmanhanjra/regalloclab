# RETROSPECTIVE — RegAllocLab (Cycle 14, 2026-08-26)

## What shipped
Verified register allocator: CFG liveness → conservative interference graph → Briggs
coloring with iterative Chaitin spill rewrite → physical-register program, plus a
linear-scan comparison backend and a seeded verification harness (P1 semantic
equivalence on a K-register machine model, P2 interference invariant, P3 exhaustive
chromatic-number oracle, M mutation check). 20/20 tests, ruff clean, bandit clean at
-ll, live gates PASS (180 programs @ k=4, 45 @ k=2), pushed to GitHub.

## Difficulty: 13 (> Cycle 13's 12)
Full compiler-backend dataflow stack + two allocation algorithms + adversarial harness.

## Score: Research 8 · Problem 9 · Innovation 8 · Architecture 9 · Implementation 7 ·
Testing 10 · Security 8 · Docs 8 · Efficiency 7 · Learning 10 → **avg 8.4**

## Real bugs the harness caught (the cycle's headline)
1. **Cross-round spill slot collision** — `slot_base=len(all_spilled)` undercounts
   because each rewrite round consumes `len(spilled)` slot numbers starting from the
   running base; slots overlapped between rounds and silently corrupted values.
   Unit tests passed vacuously until the equivalence check ran on spilled programs.
2. **Reload-temp re-spill regress** — after one rewrite, fresh temporaries became
   "existing nodes"; the max-degree spill heuristic picked them as victims, creating
   new temps ad infinitum. Fixed with a stable spill pool (originals only) plus
   force-spilling the highest-degree pool neighbor when temps can't fit.
3. Python 3.14 `random.Random` rejects tuple seeds (worked on older versions).
4. My own test expectation was wrong once: the allocator found the TRUE optimum (2
   colors) where I asserted 3 — the oracle mindset matters in both directions.

## Lessons for next cycles
- Equivalence checks must run on the SPILL path, not just the happy path — that's
  where all real bugs lived this cycle.
- Resource counters (slots, ids) need explicit range accounting; deriving them from
  collection lengths invites off-by-N collisions.
- When an iterative rewriter doesn't converge, instrument per-round: print the program
  each round; the regress pattern is obvious within two iterations.
- Generator fixtures must guarantee dominance of defs and termination structurally
  (count-down loop), not by luck.

## Improvements for next time
GitHub Actions CI; move-coalescing with interference-priority; rematerialization of
consts; hypothesis-style shrinking of failing programs to minimal repros.
