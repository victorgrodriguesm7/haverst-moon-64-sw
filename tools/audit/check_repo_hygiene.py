#!/usr/bin/env python3
"""G0 — repository hygiene.

Fails if the working tree (tracked or untracked-not-ignored) contains anything derived from the
game or the SDK: ROM images (by extension or by N64 header magic), save files, keys, build
artifacts, generated recompiled code, oversized files, or fixtures carrying raw data blobs.
"""
from __future__ import annotations

import gzip
import json
import re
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
ROM_MANIFEST = REPO_ROOT / "manifests" / "rom-manifest.json"
UPSTREAM_MAIN = REPO_ROOT / "external" / "HarvestMoon64Recomp" / "src" / "main" / "main.cpp"


def check_rom_manifest(report: Report) -> None:
    try:
        rom = json.loads(ROM_MANIFEST.read_text(encoding="utf-8"))
        if rom["status"] != "pinned" or rom["format"] != "z64":
            raise ValueError("expected a pinned z64 ROM")
        if type(rom["size"]) is not int or rom["size"] < 4 or rom["size"] % 4:
            raise ValueError("invalid ROM size")
        for key, length in (("sha1", 40), ("sha256", 64), ("md5", 32)):
            if not re.fullmatch(rf"[a-f0-9]{{{length}}}", rom[key]):
                raise ValueError(f"invalid {key} digest")
        dat = rom["cross_checks"]["public_dat"]
        if any(rom[key] != dat[key] for key in ("size", "sha1", "md5")) or not dat["source"]:
            raise ValueError("ROM identity differs from the cited DAT record")
        upstream = rom["cross_checks"]["upstream_rom_hash"]
        source = UPSTREAM_MAIN.read_text(encoding="utf-8")
        expected = re.findall(r"\.rom_hash\s*=\s*(0x[a-fA-F0-9]+)ULL\b", source)
        if upstream["algorithm"] != "XXH3-64" or upstream["value"] not in expected:
            raise ValueError("ROM hash differs from the upstream game entry")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        report.error("rom-manifest", rel(ROM_MANIFEST), str(exc))


def check_fixture(path: Path, report: Report) -> None:
    opener = gzip.open if path.name.endswith(".jsonl.gz") else open
    try:
        with opener(path, "rt", encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, 1):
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
    except (OSError, EOFError, UnicodeDecodeError) as exc:
        report.error("fixture-json", rel(path), str(exc))


def main() -> int:
    enable_utf8_stdout()
    report = Report("G0 repo hygiene")
    check_rom_manifest(report)
    for path in candidate_files():
        r = rel(path)
        dir_parts = Path(r).parts[:-1]
        # tools/build/ holds build helper scripts (e.g. tools/build/repro.py), not build outputs.
        check_parts = dir_parts[2:] if dir_parts[:2] == ("tools", "build") else dir_parts
        parts = set(check_parts)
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
        if r.startswith("oracle/fixtures/") and (path.suffix == ".jsonl" or path.name.endswith(".jsonl.gz")):
            check_fixture(path, report)
    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
