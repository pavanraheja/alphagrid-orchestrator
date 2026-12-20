#!/usr/bin/env python3
"""
Run every replay case and print a scorecard plus a trace for each failure.

    python -m sandbox.run                 # all cases
    python -m sandbox.run --case c12      # one case, full trace
    python -m sandbox.run --case c18 --decisions   # ...plus the decision log it produced
    python -m sandbox.run --report sandbox/report.md
    python -m sandbox.run --case c18 --without ownership_gate   # replay an incident with its fix switched off

Exit code is 1 if any case fails, except cases marked known_gap: those are
reported every run so the gap stays visible, but they don't fail CI.
"""

import argparse
import logging
import os
import sys

from sandbox.harness import REWARD, load_cases, run_case

HERE = os.path.dirname(os.path.abspath(__file__))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=os.path.join(HERE, "cases.yaml"))
    ap.add_argument("--case", help="run one case id and show its full trace")
    ap.add_argument("--report", help="write a markdown report to this path")
    ap.add_argument("--decisions", action="store_true",
                    help="with --case: print the decision log the case produced, in plain English")
    ap.add_argument("--without", metavar="GATE",
                    help="switch one gate off (ownership_gate, conflict_gate, duplicate_gate) to see what it prevents")
    args = ap.parse_args()

    logging.disable(logging.CRITICAL)
    cases = load_cases(args.cases)
    if args.case:
        cases = [c for c in cases if c["id"] == args.case]
    if args.without:
        for c in cases:
            c.setdefault("config", {}).setdefault("risk", {})[args.without] = False
        print(f"*** {args.without} switched OFF: this is the system without that fix ***\n")

    results = [run_case(c) for c in cases]
    lines = []
    for r in results:
        tag = "pass" if r.passed else ("KNOWN GAP" if r.known_gap else "FAIL")
        lines.append(f"{tag:<9} {r.id}  {r.title}  (reward {r.reward:+.1f})")
        if not r.passed or args.case:
            lines += [f"            {t}" for t in r.trace]
            lines += [f"            ! {kind}: {msg}" for kind, msg in r.failures]
            if args.case and args.decisions:
                lines += ["", "what the decision log recorded:"] + [f"  {t}" for t in r.decisions]
            if r.known_gap:
                lines.append(f"            gap: {r.known_gap}")

    passed = sum(r.passed for r in results)
    gaps = [r for r in results if not r.passed and r.known_gap]
    fails = [r for r in results if not r.passed and not r.known_gap]
    count = lambda k: sum(1 for r in results for kind, _ in r.failures if kind == k)
    total_reward = sum(r.reward for r in results)
    lines += ["",
              f"passed {passed}/{len(results)}   known gaps {len(gaps)}   new failures {len(fails)}",
              f"missed blocks (harmful action went through): {count('missed_block')}",
              f"over-blocks (valid action stopped):          {count('over_block')}",
              f"wrong reason / end-state errors:             {count('wrong_reason')} / {count('state')}",
              f"reward {total_reward:+.1f} of a possible {REWARD['pass'] * len(results):+.1f}"]
    print("\n".join(lines))

    if args.report:
        with open(args.report, "w") as f:
            f.write("# Replay sandbox report\n\n```\n" + "\n".join(lines) + "\n```\n")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
