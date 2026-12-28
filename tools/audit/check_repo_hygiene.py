#!/usr/bin/env python3
"""G0 — repository hygiene.

Fails if the working tree (tracked or untracked-not-ignored) contains anything derived from the
game or the SDK: ROM images (by extension or by N64 header magic), save files, keys, build
artifacts, generated recompiled code, oversized files, or fixtures carrying raw data blobs.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import REPO_ROOT, Report, candidate_files, enable_utf8_stdout, rel  # noqa: E402

MAX_BYTES = 5 * 1024 * 1024
FORBIDDEN_EXT = {
    ".z64", ".n64", ".v64", ".rom", ".bin", ".sav", ".eep", ".sra", ".fla", ".mpk", ".srm",
    ".keys", ".nro", ".nsp", ".nca", ".xci", ".nacp", ".elf", ".rdram", ".framebuffer", ".wav",
}
FORBIDDEN_DIRS = {"RecompiledFuncs", "RecompiledPatches", "generated", "build", "dist"}
# First 4 bytes of an N64 ROM in z64 / v64 / n64 byte orders.
N64_MAGICS = {b"\x80\x37\x12\x40", b"\x37\x80\x40\x12", b"\x40\x12\x37\x80"}
MAX_FIXTURE_STRING = 64  # hashes are 16 hex chars; anything long is a smuggled blob


def check_fixture(path: Path, report: Report) -> None:
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            report.error("fixture-json", f"{rel(path)}:{lineno}", str(exc))
            continue
        stack = [obj]
        while stack:
            cur = stack.pop()
            if isinstance(cur, dict):
                stack.extend(cur.values())
            elif isinstance(cur, list):
                stack.extend(cur)
            elif isinstance(cur, str) and len(cur) > MAX_FIXTURE_STRING and obj.get("type") != "header":
                report.error("fixture-blob", f"{rel(path)}:{lineno}",
                             f"string of {len(cur)} chars; fixtures may hold hashes/scalars only")


def main() -> int:
    enable_utf8_stdout()
    report = Report("G0 repo hygiene")
    for path in candidate_files():
        r = rel(path)
        parts = set(Path(r).parts[:-1])
        if parts & FORBIDDEN_DIRS:
            report.error("forbidden-dir", r, f"inside {sorted(parts & FORBIDDEN_DIRS)}")
        if path.suffix.lower() in FORBIDDEN_EXT:
            report.error("forbidden-ext", r, f"extension {path.suffix}")
        size = path.stat().st_size
        if size > MAX_BYTES:
            report.error("too-large", r, f"{size} bytes > {MAX_BYTES}")
        if size >= 4:
            with path.open("rb") as fh:
                if fh.read(4) in N64_MAGICS:
                    report.error("rom-magic", r, "starts with an N64 ROM header")
        if r.startswith("oracle/fixtures/") and path.suffix == ".jsonl":
            check_fixture(path, report)
    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
