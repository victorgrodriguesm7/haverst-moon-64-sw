#!/usr/bin/env python3
"""Build the M2 headless Nintendo Switch .nro and .elf via the pinned devkitA64 Docker image."""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEVKITA64_DOCKERFILE = ROOT / "docker" / "devkita64.Dockerfile"


def pinned_devkita64_image() -> str:
    text = DEVKITA64_DOCKERFILE.read_text(encoding="utf-8")
    m = re.search(r"^FROM\s+(\S+@sha256:[0-9a-f]{64})\s*$", text, re.MULTILINE)
    if not m:
        raise RuntimeError(f"Could not find digest-pinned FROM image in {DEVKITA64_DOCKERFILE}")
    return m.group(1)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_no_oracle_symbols(image: str, build_dir: Path, elf_name: str) -> None:
    cmd = [
        "docker", "run", "--rm",
        "-v", f"{build_dir}:/out:ro",
        image,
        "bash", "-lc",
        f"/opt/devkitpro/devkitA64/bin/aarch64-none-elf-nm -C /out/{elf_name} | grep -iE 'ultramodern::oracle|oracle_device' || true",
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    if out:
        raise RuntimeError(f"Release build (HM64SW_ORACLE=0) leaked oracle symbols:\n{out}")


def build_switch(
    build_dir: Path,
    oracle: int,
    jobs: int = 6,
    source_date_epoch: str = "1700000000",
    container_build_path: str = "/build",
) -> tuple[Path, Path]:
    image = pinned_devkita64_image()
    build_dir = build_dir.resolve()
    build_dir.mkdir(parents=True, exist_ok=True)

    bash_script = f"""
set -euo pipefail
export SOURCE_DATE_EPOCH={source_date_epoch}
export TZ=UTC
export LC_ALL=C
export PATH="/opt/devkitpro/devkitA64/bin:/opt/devkitpro/tools/bin:$PATH"

cmake -S /repo/platform/switch -B {container_build_path} -G Ninja \
    -DCMAKE_TOOLCHAIN_FILE=/repo/platform/switch/cmake/devkitA64-toolchain.cmake \
    -DCMAKE_BUILD_TYPE=Release \
    -DHM64SW_WORKTREE=/repo/build/worktree \
    -DHM64SW_GENERATED_DIR=/repo/build/worktree \
    -DHM64SW_ORACLE={oracle}

cmake --build {container_build_path} --target hm64recomp_headless_nro -j{jobs}
"""

    subprocess.run(
        [
            "docker", "run", "--rm",
            "-v", f"{ROOT}:/repo",
            "-v", f"{build_dir}:{container_build_path}",
            image,
            "bash", "-lc", bash_script,
        ],
        check=True,
    )

    nro = build_dir / "hm64recomp_headless.nro"
    elf = build_dir / "hm64recomp_headless.elf"
    if not nro.is_file() or not elf.is_file():
        raise RuntimeError(f"Expected Switch build artifacts missing in {build_dir}")

    if oracle == 0:
        verify_no_oracle_symbols(image, build_dir, elf.name)

    return nro, elf


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oracle", type=int, choices=(0, 1), default=0)
    parser.add_argument("--build-dir", type=Path, default=None)
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args(argv)

    default_dir = ROOT / "build" / (f"switch-oracle" if args.oracle else "switch-release")
    build_dir = args.build_dir or default_dir

    try:
        nro, elf = build_switch(build_dir, oracle=args.oracle, jobs=args.jobs)
        print(f"Built Switch NRO (HM64SW_ORACLE={args.oracle}): {nro}")
        print(f"  NRO SHA-256: {sha256_file(nro)} ({nro.stat().st_size} bytes)")
        print(f"  ELF SHA-256: {sha256_file(elf)} ({elf.stat().st_size} bytes)")
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"Switch build failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
