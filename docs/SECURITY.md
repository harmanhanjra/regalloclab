# SECURITY — RegAllocLab

Threat model: see THREAT_MODEL.md (written before implementation).

Posture implemented as specified:
- Zero runtime dependencies; Python stdlib only.
- No network, subprocess, eval/exec, environment reads, or file I/O at runtime;
  CLIs read argv only.
- All input IR validated (`validate()`): labels, terminators, branch targets,
  name syntax, arities. Malformed input raises IRError, never partial execution.
- Interpreter step budget (100k) bounds any program, including hostile ones.
- Determinism: RNG seeded from integers only; failures reproducible as (seed, index).

Bandit: clean at `-ll` (0 low/medium/high findings). Ruff: clean.
No secrets exist in this project; `.env.example` intentionally omitted (nothing to
configure). Secrets scan before push: none present.
