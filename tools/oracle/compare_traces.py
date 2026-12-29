#!/usr/bin/env python3
"""Compare two oracle traces (JSON Lines, see oracle/schema/trace.schema.json).

Strict mode (default, used for O1/O3/A1): every record key must match exactly; reports the first
divergent frame and field. Semantic mode (--semantic, O2): only frames with a checkpoint label
are compared, only `fields`, using per-field tolerances from the expected trace's header.

Exit codes: 0 equal, 1 divergence, 2 usage/format error.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path


class TraceError(Exception):
    pass


def load(path: Path) -> tuple[dict, list[dict]]:
    header: dict = {}
    records: list[dict] = []
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as compressed:
            lines = compressed.read().splitlines()
    else:
        lines = path.read_text(encoding="utf-8").splitlines()
    for lineno, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise TraceError(f"{path}:{lineno}: {exc}") from exc
        if obj.get("type") == "header":
            if records or header:
                raise TraceError(f"{path}:{lineno}: header must be the first line")
            header = obj
            continue
        if "frame" not in obj:
            raise TraceError(f"{path}:{lineno}: record without 'frame'")
        if records and obj["frame"] <= records[-1]["frame"]:
            raise TraceError(f"{path}:{lineno}: frames must be strictly increasing")
        records.append(obj)
    return header, records


def flatten(obj, prefix: str = "") -> dict:
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else k))
    elif isinstance(obj, list):
        out[prefix] = json.dumps(obj)
        out[prefix + ".len"] = len(obj)
    else:
        out[prefix] = obj
    return out


# Headless M2 builds use NullRendererContext (no GPU/RDP rasterizer), whereas O1
# fixtures were captured with RT64, which copies rendered Z-buffer and color
# framebuffers back into RDRAM (rt64_state.cpp:1481-1484):
#   - 000000-03ffff: NU_GFX_ZBUFFER_ADDR 0x80000400 (hm64-decomp nusys.h:144)
#   - 380000-3bffff, 3c0000-3fffff: N64 color framebuffers (0x80380000..0x803fffff)
# In --headless mode, all other 29/32 RDRAM regions, all decoded fields, all
# RSP audio buffer hashes, and all checkpoints are still compared strictly bit-exact.
HEADLESS_FB_REGIONS = frozenset({"000000-03ffff", "380000-3bffff", "3c0000-3fffff"})


def compare_strict(exp: list[dict], act: list[dict], headless: bool = False) -> str | None:
    ignored_keys = (
        {"rdram_xxh3"} | {f"regions.{r}" for r in HEADLESS_FB_REGIONS}
        if headless
        else set()
    )
    act_by_frame = {r["frame"]: r for r in act}
    for e in exp:
        a = act_by_frame.get(e["frame"])
        if a is None:
            return f"frame {e['frame']}: missing in actual trace"
        fe, fa = flatten(e), flatten(a)
        for key in sorted((set(fe) | set(fa)) - ignored_keys):
            if fe.get(key) != fa.get(key):
                result = f"frame {e['frame']}: field '{key}' expected {fe.get(key)!r} got {fa.get(key)!r}"
                expected_regions = e.get("regions", {})
                actual_regions = a.get("regions", {})
                different_regions = [
                    name for name in sorted(expected_regions.keys() | actual_regions.keys())
                    if expected_regions.get(name) != actual_regions.get(name)
                    and (not headless or name not in HEADLESS_FB_REGIONS)
                ]
                if different_regions:
                    result += "; RDRAM regions: " + ", ".join(different_regions)
                return result
    extra = sorted(set(act_by_frame) - {e["frame"] for e in exp})
    if extra:
        return f"actual trace has {len(extra)} extra frame(s), first {extra[0]}"
    return None


def compare_semantic(exp_header: dict, exp: list[dict], act: list[dict]) -> str | None:
    tol = exp_header.get("tolerances", {})
    act_by_cp = {r["checkpoint"]: r for r in act if "checkpoint" in r}
    for e in (r for r in exp if "checkpoint" in r):
        cp = e["checkpoint"]
        a = act_by_cp.get(cp)
        if a is None:
            return f"checkpoint '{cp}': missing in actual trace"
        for name, ev in e.get("fields", {}).items():
            av = a.get("fields", {}).get(name)
            if av is None:
                return f"checkpoint '{cp}': field '{name}' missing"
            limit = tol.get(name, 0)
            if isinstance(ev, bool) or isinstance(av, bool) or limit == 0:
                if ev != av:
                    return f"checkpoint '{cp}': field '{name}' expected {ev!r} got {av!r}"
            elif abs(ev - av) > limit:
                return f"checkpoint '{cp}': field '{name}' expected {ev!r} got {av!r} (tolerance {limit})"
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("expected", type=Path, help="oracle fixture (reference)")
    ap.add_argument("actual", type=Path, help="trace from the build under test")
    ap.add_argument("--semantic", action="store_true", help="checkpoint/field comparison with tolerances (O2)")
    ap.add_argument(
        "--headless",
        action="store_true",
        help="M2 headless comparison: strict on all 29 non-FB RDRAM regions, fields, and audio; exempts RDP FB/Z-buffer regions",
    )
    args = ap.parse_args(argv)
    try:
        eh, er = load(args.expected)
        ah, ar = load(args.actual)
    except (TraceError, OSError) as exc:
        print(f"error: {exc}")
        return 2
    if eh and ah and eh.get("rom_sha1") != ah.get("rom_sha1"):
        print(f"error: ROM mismatch {eh.get('rom_sha1')} vs {ah.get('rom_sha1')}")
        return 2
    if args.semantic:
        result = compare_semantic(eh, er, ar)
        mode_label = "semantic"
    else:
        if eh.get("tolerances"):
            print("error: strict comparison refuses fixtures that declare tolerances")
            return 2
        result = compare_strict(er, ar, headless=args.headless)
        mode_label = "strict-headless" if args.headless else "strict"
    if result:
        print(f"DIVERGENCE: {result}")
        return 1
    print(f"EQUAL: {len(er)} record(s) compared ({mode_label})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
