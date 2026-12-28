#!/usr/bin/env python3
"""Gate runner: runs every gate active for the current milestone (tools/gates.json).

  python tools/check.py            run active gates
  python tools/check.py --list     list all gates and their status
  python tools/check.py --gate G2  run one gate (even if not active yet)
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
GATES = REPO_ROOT / "tools" / "gates.json"


def mnum(m: str) -> int:
    return int(m.lstrip("M"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--gate")
    args = ap.parse_args(argv)
    cfg = json.loads(GATES.read_text(encoding="utf-8"))
    current = mnum(cfg["current_milestone"])
    gates = cfg["gates"]

    if args.list:
        print(f"current milestone: M{current}")
        for g in gates:
            state = "active" if mnum(g["milestone"]) <= current else f"from {g['milestone']}"
            print(f"  {g['id']:<10} {g['name']:<40} {state}")
        return 0

    selected = [g for g in gates if g["id"] == args.gate] if args.gate else \
        [g for g in gates if mnum(g["milestone"]) <= current]
    if args.gate and not selected:
        print(f"unknown gate {args.gate}")
        return 2

    failed = []
    for g in selected:
        cmd = [c.replace("{python}", sys.executable) for c in g["command"]]
        print(f"=== {g['id']}: {g['name']}", flush=True)
        rc = subprocess.run(cmd, cwd=str(REPO_ROOT)).returncode
        if rc != 0:
            failed.append(g["id"])
    print()
    if failed:
        print(f"FAILED gates: {', '.join(failed)}")
        return 1
    print(f"All {len(selected)} active gate(s) passed for M{current}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
