#!/usr/bin/env python3
"""Verify a user-supplied Harvest Moon 64 ROM against manifests/rom-manifest.json.

Detects byte order (.z64 big-endian, .v64 byte-swapped, .n64 little-endian), normalises to z64 in
memory, hashes it, and compares with the manifest. Optionally writes the normalised ROM to a path
that must be git-ignored (e.g. build/rom/hm64.z64).

  python tools/rom/verify_rom.py <rom>                 verify
  python tools/rom/verify_rom.py --print <rom>         print hashes (to pin the manifest in M0)
  python tools/rom/verify_rom.py <rom> --out build/rom/hm64.z64

Exit codes: 0 ok, 1 mismatch, 2 error, 3 manifest not pinned yet.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST = REPO_ROOT / "manifests" / "rom-manifest.json"

MAGIC_Z64 = b"\x80\x37\x12\x40"
MAGIC_V64 = b"\x37\x80\x40\x12"
MAGIC_N64 = b"\x40\x12\x37\x80"


def detect_order(data: bytes) -> str:
    head = data[:4]
    if head == MAGIC_Z64:
        return "z64"
    if head == MAGIC_V64:
        return "v64"
    if head == MAGIC_N64:
        return "n64"
    raise ValueError(f"not an N64 ROM (header {head.hex()})")


def to_z64(data: bytes) -> bytes:
    order = detect_order(data)
    if order == "z64":
        return data
    if len(data) % 4:
        raise ValueError("ROM size is not a multiple of 4")
    buf = bytearray(data)
    if order == "v64":
        buf[0::2], buf[1::2] = data[1::2], data[0::2]
    else:  # n64: reverse each 32-bit word
        for i in range(0, len(buf), 4):
            buf[i:i + 4] = data[i:i + 4][::-1]
    return bytes(buf)


def digests(data: bytes) -> dict:
    return {
        "size": len(data),
        "sha1": hashlib.sha1(data).hexdigest(),
        "sha256": hashlib.sha256(data).hexdigest(),
        "md5": hashlib.md5(data).hexdigest(),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rom", type=Path)
    ap.add_argument("--print", dest="print_only", action="store_true")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    try:
        raw = args.rom.read_bytes()
        order = detect_order(raw)
        z64 = to_z64(raw)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}")
        return 2
    d = digests(z64)
    print(json.dumps({"input_order": order, **d}, indent=2))
    if args.print_only:
        return 0
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("status") != "pinned":
        print("warning: manifests/rom-manifest.json is not pinned yet (M0 task)")
        return 3
    bad = [k for k in ("size", "sha1", "sha256", "md5") if manifest.get(k) != d[k]]
    if bad:
        print(f"MISMATCH on {bad}: this is not the supported {manifest['title']} ROM")
        return 1
    if args.out:
        out = args.out.resolve()
        if REPO_ROOT in out.parents and not str(out.relative_to(REPO_ROOT)).startswith(("build", "roms")):
            print("error: --out inside the repository must be under build/ or roms/ (git-ignored)")
            return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(z64)
        print(f"wrote {out}")
    print(f"OK: {manifest['title']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
