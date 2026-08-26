# THREAT_MODEL.md — RegAllocLab (written BEFORE implementation)

## What this tool protects
RegAllocLab is an offline correctness gate: it verifies that a register allocator's
output preserves program semantics. The "asset" is the verdict (exit 0 = verified).

## Trust boundaries
1. **Input IR programs** — treated as untrusted data. The parser/validator must reject:
   - references to undefined virtual registers or unknown block labels,
   - blocks without a terminating instruction (ret/jmp/brz),
   - branches to nonexistent labels,
   - unbounded loops are the generator's responsibility; the interpreter carries a
     step budget so a hostile/malformed program cannot hang the harness.
2. **Allocator under test** — explicitly untrusted. The whole point of P1–P3 is that a
   broken allocator must produce violations, not crashes. Harness failures must be
   reported as structured findings, never swallowed.
3. **Mutation check** — guards against a vacuous harness that passes everything.

## Security posture
- Zero dependencies, stdlib only. No network, no subprocess, no eval/exec, no
  environment reads, no file I/O at runtime (CLI reads argv only).
- Deterministic: all randomness is seeded from integers given on the command line;
  same seed ⇒ same programs ⇒ reproducible failures as `(seed, program_index)` pairs.
- Interpreter step budget (default 100_000 steps) bounds runtime; exceeded budgets are
  reported as errors on the *program*, never silently retried.
- No injection surface: register/slot names are generated internally and validated
  against `^v\d+$` / `^r\d+$` / `^m\d+$` before use.

## Residual risks (accepted)
- Semantic equivalence is checked over sampled executions (seeded), not symbolic proof.
  Mitigation: P2 interference invariant + P3 exhaustive oracle cover structural
  properties exactly for small graphs.
- Linear-scan interval construction is conservative (may use more registers than
  optimal); this affects quality metrics only, never correctness claims.
