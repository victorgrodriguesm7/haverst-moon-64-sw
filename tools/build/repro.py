#!/usr/bin/env python3
"""G1-repro — prove two clean Switch .nro builds produce identical hashes."""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_switch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def diff_elf_sections(image: str, dir_a: Path, dir_b: Path) -> str:
    script = """
set -euo pipefail
READELF=/opt/devkitpro/devkitA64/bin/aarch64-none-elf-readelf
OBJCOPY=/opt/devkitpro/devkitA64/bin/aarch64-none-elf-objcopy
SECTIONS=$($READELF -SW /a/hm64recomp_headless.elf | awk '/\\[[ 0-9]+\\]/{print $2}' | grep '^\\.' || true)
for sec in $SECTIONS; do
    $OBJCOPY -O binary --only-section="$sec" /a/hm64recomp_headless.elf /tmp/a.bin 2>/dev/null || continue
    $OBJCOPY -O binary --only-section="$sec" /b/hm64recomp_headless.elf /tmp/b.bin 2>/dev/null || continue
    ha=$(sha256sum /tmp/a.bin | awk '{print $1}')
    hb=$(sha256sum /tmp/b.bin | awk '{print $1}')
    if [ "$ha" != "$hb" ]; then
        echo "DIFF section $sec: A=$ha B=$hb"
    fi
done
"""
    return subprocess.check_output(
        [
            "docker", "run", "--rm",
            "-v", f"{dir_a}:/a:ro",
            "-v", f"{dir_b}:/b:ro",
            image,
            "bash", "-lc", script,
        ],
        text=True,
    ).strip()


def compare_artifacts(nro_a: Path, nro_b: Path) -> tuple[bool, str, str]:
    ha = sha256_file(nro_a)
    hb = sha256_file(nro_b)
    return ha == hb, ha, hb


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oracle", type=int, choices=(0, 1), default=0)
    parser.add_argument("--jobs", type=int, default=6)
    parser.add_argument(
        "--compare-only",
        nargs=2,
        metavar=("NRO_A", "NRO_B"),
        help="Compare two already-built .nro files without invoking Docker",
    )
    args = parser.parse_args(argv)

    if args.compare_only:
        nro_a, nro_b = Path(args.compare_only[0]), Path(args.compare_only[1])
        equal, ha, hb = compare_artifacts(nro_a, nro_b)
        if not equal:
            print(f"G1-repro FAILED: {nro_a}={ha} vs {nro_b}={hb}", file=sys.stderr)
            return 1
        print(f"G1-repro: OK (NRO SHA-256 {ha})")
        return 0

    worktree = ROOT / "build" / "worktree"
    if not (worktree / "RecompiledFuncs").is_dir():
        print(
            "G1-repro error: generated code missing in build/worktree/RecompiledFuncs/. "
            "Run `python tools/build/generate_code.py` first.",
            file=sys.stderr,
        )
        return 2

    image = build_switch.pinned_devkita64_image()
    repro_base = ROOT / "build" / "repro-check"
    repro_base.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="nro-repro-", dir=repro_base) as tmp:
        dir_a = Path(tmp) / "build_alpha"
        dir_b = Path(tmp) / "build_beta"
        nro_a, elf_a = build_switch.build_switch(
            dir_a, oracle=args.oracle, jobs=args.jobs, container_build_path="/build_alpha"
        )
        nro_b, elf_b = build_switch.build_switch(
            dir_b, oracle=args.oracle, jobs=args.jobs, container_build_path="/build_beta"
        )

        equal, ha, hb = compare_artifacts(nro_a, nro_b)
        if not equal:
            print(f"G1-repro FAILED: NRO hashes differ!", file=sys.stderr)
            print(f"  Build A: {ha}", file=sys.stderr)
            print(f"  Build B: {hb}", file=sys.stderr)
            sec_diff = diff_elf_sections(image, dir_a, dir_b)
            if sec_diff:
                print(sec_diff, file=sys.stderr)
            return 1

        print(f"G1-repro: OK (byte-identical .nro SHA-256 {ha}, ELF SHA-256 {sha256_file(elf_a)})")
        return 0


if __name__ == "__main__":
    sys.exit(main())
