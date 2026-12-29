#!/usr/bin/env python3
"""Stage a Switch SD card folder for M2 on-device oracle testing (G3c) and verify returned traces."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "oracle"))
import compare_traces  # noqa: E402
import run_route  # noqa: E402


def stage(args: argparse.Namespace) -> int:
    nro = args.nro.resolve()
    rom = args.rom.resolve()
    out_dir = args.out.resolve()

    if not nro.is_file():
        print(f"error: oracle .nro not found at {nro}", file=sys.stderr)
        return 2
    if not rom.is_file():
        print(f"error: ROM not found at {rom}", file=sys.stderr)
        return 2

    subprocess.run([sys.executable, str(ROOT / "tools" / "rom" / "verify_rom.py"), str(rom)], check=True)
    rom_bytes = rom.read_bytes()
    if rom_bytes[:4] != bytes.fromhex("80371240"):
        print("error: ROM must be in Z64 byte order", file=sys.stderr)
        return 2

    rom_sha1 = hashlib.sha1(rom_bytes).hexdigest()
    nro_sha256 = hashlib.sha256(nro.read_bytes()).hexdigest()
    patch_sha256 = hashlib.sha256(
        (ROOT / "patches" / "N64ModernRuntime" / "0001-oracle-mode.patch").read_bytes()
    ).hexdigest()
    pins = run_route.pinned_commits()
    fields = run_route.resolve_fields(pins)

    settings = {
        "header": {
            "oracle": "O3",
            "rom_sha1": rom_sha1,
            "pins": pins,
            "build": {
                "target": "aarch64-switch",
                "binary_sha256": nro_sha256,
                "oracle_patch_sha256": patch_sha256,
            },
        },
        "fields": fields,
    }

    sd_root = out_dir / "switch" / "hm64recomp"
    routes_dir = sd_root / "oracle" / "routes"
    traces_dir = sd_root / "oracle" / "traces"
    logs_dir = sd_root / "logs"
    for d in (sd_root, routes_dir, traces_dir, logs_dir):
        d.mkdir(parents=True, exist_ok=True)

    shutil.copy2(nro, sd_root / "hm64recomp_oracle.nro")
    shutil.copy2(rom, sd_root / "harvest_moon_64.z64")
    (sd_root / "oracle" / "settings.json").write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")

    routes = sorted((ROOT / "oracle" / "routes").glob("*.route.json"))
    for route in routes:
        shutil.copy2(route, routes_dir / route.name)
    (sd_root / "oracle" / "active_route.txt").write_text(f"{args.route}\n", encoding="utf-8")

    print(f"Staged Switch SD tree at {sd_root}")
    print(f"  NRO:    hm64recomp_oracle.nro (SHA-256 {nro_sha256})")
    print(f"  ROM:    harvest_moon_64.z64 (SHA-1 {rom_sha1})")
    print(f"  Active: {args.route} (edit oracle/active_route.txt to switch between routes)")
    print("Copy the 'switch/' folder to your Switch SD card root, launch via hbmenu (full RAM),")
    print("and verify traces with: python tools/oracle/stage_switch_sd.py --verify <route_id> <trace.jsonl>")
    return 0


def verify(args: argparse.Namespace) -> int:
    route_id, trace_path = args.verify
    fixture = ROOT / "oracle" / "fixtures" / "o1" / "rng-candidate" / f"{route_id}.trace.jsonl"
    if not fixture.is_file():
        fixture = fixture.with_suffix(".jsonl.gz")
    if not fixture.is_file():
        print(f"error: O1 fixture not found for route '{route_id}'", file=sys.stderr)
        return 2
    print(f"G3c {route_id} (Switch hardware vs O1 fixture)")
    cmp_args = [str(fixture), str(trace_path)]
    if not args.full_rdram:
        cmp_args.append("--headless")
    return compare_traces.main(cmp_args)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nro", type=Path, default=ROOT / "build" / "switch-oracle" / "hm64recomp_headless.nro")
    parser.add_argument("--rom", type=Path, default=ROOT / "roms" / "hm64.us.z64")
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "switch-sd-stage")
    parser.add_argument("--route", default="boot_to_title")
    parser.add_argument("--verify", nargs=2, metavar=("ROUTE_ID", "TRACE_JSONL"))
    parser.add_argument("--full-rdram", action="store_true", help="Require full 8 MiB RDRAM match (M4+ with renderer)")
    args = parser.parse_args(argv)

    if args.verify:
        return verify(args)
    return stage(args)


if __name__ == "__main__":
    sys.exit(main())
