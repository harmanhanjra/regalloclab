"""CLI entry points: regalloclab-verify and regalloclab-demo."""
from __future__ import annotations

import argparse
import sys

from .coloring import allocate_coloring
from .gen import gen_programs
from .interp import run
from .linearscan import linear_scan
from .verify import verify


def main_verify(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="regalloclab-verify",
                                description="Verified register-allocation gate")
    p.add_argument("--seeds", type=int, default=4)
    p.add_argument("--programs", type=int, default=25)
    p.add_argument("--k", type=int, default=4, help="number of physical registers")
    args = p.parse_args(argv)

    total_checks = 0
    failed = False
    for seed in range(args.seeds):
        report = verify(seed, args.programs, args.k)
        total_checks += report.checks
        status = "PASS" if report.ok else "FAIL"
        print(f"seed={seed} programs={report.checks} spills={report.total_spills} "
              f"-> {status}")
        for v in report.violations:
            failed = True
            print(f"  [{v.property_name}] {v.detail}")
    mut = None
    from .verify import mutation_check
    mut = mutation_check(args.seeds - 1 if args.seeds > 1 else 0,
                         args.programs, args.k)
    if mut is not None:
        failed = True
        print(f"  [M] {mut.detail}")
    else:
        print("mutation check: BrokenAllocator correctly flagged")
    print(f"total programs checked: {total_checks}")
    return 1 if failed else 0


def main_demo(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="regalloclab-demo")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--k", type=int, default=3)
    args = p.parse_args(argv)

    _idx, fn = gen_programs(args.seed, 1)[0]
    original = run(fn)
    result = allocate_coloring(fn, args.k)
    scan = linear_scan(fn, args.k)
    allocated = run(result.fn)
    print(f"k={args.k} rounds={result.rounds} spilled={result.spilled or 'none'}")
    print(f"coloring assignment : {result.assignment}")
    print(f"linear-scan colors  : {len(set(scan.assignment.values()))} "
          f"(spilled {len(scan.spilled)})")
    print(f"original output={original} allocated output={allocated} "
          f"{'MATCH' if original == allocated else 'MISMATCH'}")
    return 0 if original == allocated else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main_verify())
