# WHY_THIS_PROJECT — RegAllocLab

Every "build your own compiler" course teaches register allocation as a coloring
exercise and stops at printing an assignment. Meanwhile Cranelift's write-up
"Correctness in Register Allocation" (101 pts on HN) exists precisely because real
allocators silently break programs: a value clobbered while still live, a spill slot
reused across two live ranges, a reload temp spilled again forever.

RegAllocLab closes that gap in the educational space: it is the first small allocator
that treats *the allocator itself as untrusted* and proves each allocation with
sampled semantic equivalence + exact structural properties + a mutation-checked
harness. The harness earned its keep immediately: during development it caught two
bugs that unit tests passed vacuously — cross-round spill slot collisions (wrong
results) and reload-temp re-spilling (non-termination).

Novelty check (2026-08-26, GitHub REST + HN Algolia): Python allocators are ≤280★
tutorials or ≤2★ classwork; zero repos combine register allocation with a verification
harness ("register allocation verification testing": 0 results).
