#!/usr/bin/env python3
"""Generate RecompiledFuncs/, RecompiledPatches/, and rsp/n_aspMain.cpp cleanly via Docker.

Uses the pinned worktree (`build/worktree`) and verified ROM (`roms/hm64.us.z64`)
to run N64Recomp, RSPRecomp, and patches compilation inside the pinned Linux
toolchain image, placing generated outputs directly into `build/worktree/`
(all paths are gitignored in upstream) and writing a manifest JSON.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKTREE = ROOT / "build" / "worktree"
DEFAULT_ROM = ROOT / "roms" / "hm64.us.z64"
DEFAULT_IMAGE = "hm64-m1:amd64"


def ensure_image(image: str) -> None:
    inspect = subprocess.run(["docker", "image", "inspect", image], capture_output=True)
    if inspect.returncode == 0:
        return
    subprocess.run(
        [
            "docker", "build",
            "--platform", "linux/amd64",
            "-f", str(ROOT / "docker" / "linux-oracle.Dockerfile"),
            "-t", image,
            str(ROOT / "docker"),
        ],
        check=True,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, default=DEFAULT_ROM)
    parser.add_argument("--image", default=os.environ.get("HM64SW_LINUX_IMAGE", DEFAULT_IMAGE))
    parser.add_argument("--manifest-out", type=Path, default=ROOT / "build" / "m2-generated-manifest.json")
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args(argv)

    rom = args.rom.resolve()
    if not rom.is_file():
        print(f"error: ROM not found at {rom}", file=sys.stderr)
        return 2

    subprocess.run([sys.executable, str(ROOT / "tools" / "upstream" / "apply_patches.py")], check=True)
    subprocess.run([sys.executable, str(ROOT / "tools" / "rom" / "verify_rom.py"), str(rom)], check=True)
    ensure_image(args.image)

    # Copy ROM into build/worktree/hm64.us.z64 (gitignored) for N64Recomp, remove after.
    staged_rom = WORKTREE / "hm64.us.z64"
    staged_rom.write_bytes(rom.read_bytes())

    bash_script = f"""
set -euo pipefail
cd /worktree

# 1. Build host N64Recomp and RSPRecomp into /tmp/recomp-tools
cmake -S lib/N64ModernRuntime/N64Recomp -B /tmp/recomp-tools -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++
cmake --build /tmp/recomp-tools --target N64RecompCLI RSPRecomp -j{args.jobs}

cp /tmp/recomp-tools/N64Recomp ./N64Recomp
cp /tmp/recomp-tools/RSPRecomp ./RSPRecomp

# 2. Generate RecompiledFuncs/ and rsp/n_aspMain.cpp
rm -rf RecompiledFuncs RecompiledPatches
mkdir -p RecompiledFuncs RecompiledPatches
./N64Recomp hm64.us.toml
./RSPRecomp n_aspMain.toml

# 3. Compile upstream patches.elf with mandatory anti-drift flags
cat >/tmp/m2-patch-flags.mk <<'EOF'
CFLAGS := $(filter-out -ffast-math -Ofast -funsafe-math-optimizations -ffp-contract=fast,$(CFLAGS)) -fno-strict-aliasing -ffp-contract=off
EOF
make -C patches -f Makefile -f /tmp/m2-patch-flags.mk CC=clang LD=ld.lld -B -j{args.jobs}

# 4. Recompile patches.elf -> RecompiledPatches/patches.c + patches/patches.bin
./N64Recomp patches.toml

rm -f ./N64Recomp ./RSPRecomp
"""

    try:
        subprocess.run(
            [
                "docker", "run", "--rm",
                "--platform", "linux/amd64",
                "-v", f"{WORKTREE}:/worktree",
                args.image,
                "bash", "-lc", bash_script,
            ],
            check=True,
        )
    finally:
        if staged_rom.exists():
            staged_rom.unlink()

    # 5. Generate RecompiledPatches/patches_bin.c and patches_bin.h (same format as file_to_c)
    patches_bin = WORKTREE / "patches" / "patches.bin"
    data = patches_bin.read_bytes()
    out_c = WORKTREE / "RecompiledPatches" / "patches_bin.c"
    out_h = WORKTREE / "RecompiledPatches" / "patches_bin.h"
    out_h.write_text(
        "#include <stddef.h>\n\n"
        "extern const unsigned char game_patches_bin[];\n"
        "extern const size_t game_patches_bin_size;\n",
        encoding="utf-8",
    )
    lines = [
        '#include "patches_bin.h"',
        "",
        "const unsigned char game_patches_bin[] = {",
    ]
    for i in range(0, len(data), 16):
        chunk = data[i:i + 16]
        lines.append("    " + ", ".join(f"0x{b:02x}" for b in chunk) + ",")
    lines.append("};")
    lines.append(f"const size_t game_patches_bin_size = {len(data)};")
    lines.append("")
    out_c.write_text("\n".join(lines), encoding="utf-8")

    subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / "audit" / "check_generated_manifest.py"),
            "--write",
            str(args.manifest_out),
            str(WORKTREE),
        ],
        check=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
