#!/usr/bin/env python3
"""Build the M2 host Linux AArch64 'switch-sim' headless binary via Docker."""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_IMAGE = "hm64-m1:arm64"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_image(image: str) -> None:
    inspect = subprocess.run(["docker", "image", "inspect", image], capture_output=True)
    if inspect.returncode == 0:
        return
    subprocess.run(
        [
            "docker", "build",
            "--platform", "linux/arm64",
            "-f", str(ROOT / "docker" / "linux-oracle.Dockerfile"),
            "-t", image,
            str(ROOT / "docker"),
        ],
        check=True,
    )


def verify_no_oracle_symbols(image: str, build_dir: Path, bin_name: str) -> None:
    cmd = [
        "docker", "run", "--rm",
        "--platform", "linux/arm64",
        "-v", f"{build_dir}:/out:ro",
        image,
        "bash", "-lc",
        f"nm -C /out/{bin_name} | grep -iE 'ultramodern::oracle|oracle_device' || true",
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    if out:
        raise RuntimeError(f"Release switch-sim (HM64SW_ORACLE=0) leaked oracle symbols:\n{out}")


def build_sim(build_dir: Path, oracle: int, image: str, jobs: int = 6) -> Path:
    ensure_image(image)
    build_dir = build_dir.resolve()
    build_dir.mkdir(parents=True, exist_ok=True)

    bash_script = f"""
set -euo pipefail
cmake -S /repo/platform/switch -B /build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_C_COMPILER=clang \
    -DCMAKE_CXX_COMPILER=clang++ \
    -DHM64SW_WORKTREE=/repo/build/worktree \
    -DHM64SW_GENERATED_DIR=/repo/build/worktree \
    -DHM64SW_SWITCH_SIM=ON \
    -DHM64SW_ORACLE={oracle}

cmake --build /build --target hm64recomp_headless -j{jobs}
"""
    subprocess.run(
        [
            "docker", "run", "--rm",
            "--platform", "linux/arm64",
            "-v", f"{ROOT}:/repo",
            "-v", f"{build_dir}:/build",
            image,
            "bash", "-lc", bash_script,
        ],
        check=True,
    )

    binary = build_dir / "hm64recomp_headless"
    if not binary.is_file():
        raise RuntimeError(f"Expected switch-sim binary missing in {build_dir}")
    if oracle == 0:
        verify_no_oracle_symbols(image, build_dir, binary.name)
    return binary


def build_sim_cross(build_dir: Path, oracle: int, container: str, sysroot: str, jobs: int = 6) -> Path:
    build_dir = build_dir.resolve()
    build_dir.mkdir(parents=True, exist_ok=True)
    container_build = f"/tmp/hm64sw-sim-{oracle}"

    bash_script = f"""
set -euo pipefail
cat >/tmp/hm64sw-arm64.cmake <<'EOF'
set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR aarch64)
set(CMAKE_SYSROOT {sysroot})
set(CMAKE_C_COMPILER clang)
set(CMAKE_CXX_COMPILER clang++)
set(CMAKE_C_COMPILER_TARGET aarch64-linux-gnu)
set(CMAKE_CXX_COMPILER_TARGET aarch64-linux-gnu)
set(CMAKE_C_COMPILER_EXTERNAL_TOOLCHAIN {sysroot}/usr)
set(CMAKE_CXX_COMPILER_EXTERNAL_TOOLCHAIN {sysroot}/usr)
set(CMAKE_EXE_LINKER_FLAGS_INIT "-fuse-ld=lld")
set(CMAKE_SHARED_LINKER_FLAGS_INIT "-fuse-ld=lld")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
EOF

cmake -S /repo/platform/switch -B {container_build} -G Ninja \
    -DCMAKE_TOOLCHAIN_FILE=/tmp/hm64sw-arm64.cmake \
    -DCMAKE_BUILD_TYPE=Release \
    -DHM64SW_WORKTREE=/repo/build/worktree \
    -DHM64SW_GENERATED_DIR=/repo/build/worktree \
    -DHM64SW_SWITCH_SIM=ON \
    -DHM64SW_ORACLE={oracle}

cmake --build {container_build} --target hm64recomp_headless -j{jobs}
"""
    subprocess.run(["docker", "exec", container, "bash", "-lc", bash_script], check=True)
    binary = build_dir / "hm64recomp_headless"
    subprocess.run(
        ["docker", "cp", f"{container}:{container_build}/hm64recomp_headless", str(binary)],
        check=True,
    )
    if not binary.is_file():
        raise RuntimeError(f"Expected switch-sim binary missing in {build_dir}")
    if oracle == 0:
        out = subprocess.check_output(
            [
                "docker", "exec", container, "bash", "-lc",
                f"nm -C {container_build}/hm64recomp_headless | grep -iE 'ultramodern::oracle|oracle_device' || true",
            ],
            text=True,
        ).strip()
        if out:
            raise RuntimeError(f"Release switch-sim (HM64SW_ORACLE=0) leaked oracle symbols:\n{out}")
    return binary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oracle", type=int, choices=(0, 1), default=1)
    parser.add_argument("--build-dir", type=Path, default=None)
    parser.add_argument("--image", default=os.environ.get("HM64SW_ARM64_IMAGE", DEFAULT_IMAGE))
    parser.add_argument("--cross-container", default=os.environ.get("HM64SW_CROSS_CONTAINER"))
    parser.add_argument("--sysroot", default=os.environ.get("HM64SW_QEMU_SYSROOT", "/m1/sysroot"))
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args(argv)

    default_dir = ROOT / "build" / ("switch-sim-oracle" if args.oracle else "switch-sim-release")
    build_dir = args.build_dir or default_dir

    try:
        if args.cross_container:
            binary = build_sim_cross(
                build_dir, oracle=args.oracle, container=args.cross_container, sysroot=args.sysroot, jobs=args.jobs
            )
        else:
            binary = build_sim(build_dir, oracle=args.oracle, image=args.image, jobs=args.jobs)
        print(f"Built Linux AArch64 switch-sim (HM64SW_ORACLE={args.oracle}): {binary}")
        print(f"  SHA-256: {sha256_file(binary)} ({binary.stat().st_size} bytes)")
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"switch-sim build failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
