#!/usr/bin/env python3
"""Map N64 RDRAM offsets, KSEG0 addresses, or trace regions to pinned HM64 symbols.

Examples:
  python tools/oracle/addr2sym.py 100000-13ffff
  python tools/oracle/addr2sym.py 0x80025FF0
  python tools/oracle/addr2sym.py 0x189050 --source decomp
"""
from __future__ import annotations

import argparse
import bisect
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = ROOT / "external" / "HarvestMoon64Recomp"
DECOMP_REPO = UPSTREAM / "lib" / "hm64-decomp"
SYMS_REPO = UPSTREAM / "HarvestMoon64RecompSyms"
KSEG0_BASE = 0x80000000
RDRAM_SIZE = 0x00800000

DECOMP_SYM_RE = re.compile(r"^\s*([A-Za-z_][\w]*)\s*=\s*(0x[\da-fA-F]+)\s*;")
RECOMP_SYM_RE = re.compile(
    r'\bname\s*=\s*"([^"]+)"\s*,\s*vram\s*=\s*(0x[\da-fA-F]+)(?:\s*,\s*size\s*=\s*(0x[\da-fA-F]+))?'
)


@dataclass(frozen=True)
class Symbol:
    name: str
    vram: int
    size: int | None
    source: str

    @property
    def rdram_offset(self) -> int:
        return self.vram - KSEG0_BASE


def pinned_commits() -> dict[str, str]:
    manifest = json.loads((ROOT / "manifests" / "upstream-pins.json").read_text(encoding="utf-8"))
    return {
        (PurePosixPath(pin.get("parent", ".")) / pin["path"]).as_posix(): pin["sha"]
        for pin in manifest["pins"]
    }


def git_show(repo: Path, commit: str, rel_path: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(repo), "show", f"{commit}:{rel_path}"],
        text=True,
        encoding="utf-8",
    )


def parse_decomp_symbols(text: str) -> list[Symbol]:
    symbols = []
    for line in text.splitlines():
        match = DECOMP_SYM_RE.match(line)
        if match:
            symbols.append(Symbol(match.group(1), int(match.group(2), 16), None, "hm64-decomp"))
    symbols.sort(key=lambda s: (s.vram, s.name))
    return symbols


def parse_recomp_symbols(text: str) -> list[Symbol]:
    symbols = []
    for match in RECOMP_SYM_RE.finditer(text):
        size = int(match.group(3), 16) if match.group(3) else None
        symbols.append(Symbol(match.group(1), int(match.group(2), 16), size, "HarvestMoon64RecompSyms"))
    symbols.sort(key=lambda s: (s.vram, s.name))
    return symbols


def load_symbols(source: str = "all") -> list[Symbol]:
    pins = pinned_commits()
    symbols: list[Symbol] = []
    if source in ("all", "decomp"):
        decomp_key = DECOMP_REPO.relative_to(ROOT).as_posix()
        symbols.extend(parse_decomp_symbols(git_show(DECOMP_REPO, pins[decomp_key], "config/us/symbol_addrs.txt")))
    if source in ("all", "recomp"):
        syms_key = SYMS_REPO.relative_to(ROOT).as_posix()
        symbols.extend(parse_recomp_symbols(git_show(SYMS_REPO, pins[syms_key], "hm64.us.syms.toml")))
    symbols.sort(key=lambda s: (s.vram, s.source, s.name))
    return symbols


def normalise_vram(token: str) -> int:
    value = int(token.strip(), 16)
    if 0 <= value < RDRAM_SIZE:
        return KSEG0_BASE + value
    if KSEG0_BASE <= value < KSEG0_BASE + RDRAM_SIZE:
        return value
    raise ValueError(f"address out of 8 MiB RDRAM/KSEG0 range: {token}")


def parse_query(spec: str) -> tuple[int, int | None]:
    if "-" in spec:
        start_s, end_s = spec.split("-", 1)
        start, end = normalise_vram(start_s), normalise_vram(end_s)
        if end < start:
            raise ValueError(f"range end precedes start: {spec}")
        return start, end
    return normalise_vram(spec), None


def lookup_address(symbols: list[Symbol], vram: int) -> list[tuple[Symbol, int]]:
    results = []
    by_source: dict[str, list[Symbol]] = {}
    for sym in symbols:
        by_source.setdefault(sym.source, []).append(sym)
    for src_syms in by_source.values():
        addrs = [s.vram for s in src_syms]
        idx = bisect.bisect_right(addrs, vram) - 1
        if idx >= 0:
            sym = src_syms[idx]
            results.append((sym, vram - sym.vram))
    results.sort(key=lambda pair: (pair[1], pair[0].source, pair[0].name))
    return results


def lookup_range(symbols: list[Symbol], start: int, end: int) -> list[Symbol]:
    addrs = [s.vram for s in symbols]
    lo = bisect.bisect_left(addrs, start)
    hi = bisect.bisect_right(addrs, end)
    return symbols[lo:hi]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("query", help="RDRAM offset (100000), VRAM (0x80100000), or region (100000-13ffff)")
    parser.add_argument("--source", choices=("all", "decomp", "recomp"), default="all")
    parser.add_argument("--limit", type=int, default=50, help="Max symbols to print for a range (0 = unlimited)")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)
    try:
        start, end = parse_query(args.query)
        symbols = load_symbols(args.source)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f"addr2sym error: {exc}", file=sys.stderr)
        return 2

    if end is None:
        matches = lookup_address(symbols, start)
        if args.json:
            print(json.dumps([{"symbol": asdict(sym), "offset": off} for sym, off in matches], indent=2))
            return 0
        if not matches:
            print(f"No symbol found at or before 0x{start:08x}")
            return 1
        for sym, off in matches:
            suffix = f"+0x{off:x}" if off else ""
            print(f"0x{start:08x} (rdram 0x{start - KSEG0_BASE:06x}) -> {sym.name}{suffix} [{sym.source}]")
        return 0

    found = lookup_range(symbols, start, end)
    shown = found if args.limit <= 0 else found[:args.limit]
    if args.json:
        print(json.dumps([asdict(sym) for sym in shown], indent=2))
        return 0
    print(f"Region 0x{start:08x}-0x{end:08x} (rdram {start - KSEG0_BASE:06x}-{end - KSEG0_BASE:06x}): "
          f"{len(found)} symbol(s)")
    for sym in shown:
        size_s = f" size=0x{sym.size:x}" if sym.size is not None else ""
        print(f"  0x{sym.vram:08x} (0x{sym.rdram_offset:06x}) {sym.name}{size_s} [{sym.source}]")
    if args.limit > 0 and len(found) > args.limit:
        print(f"  ... {len(found) - args.limit} more (pass --limit 0 to show all)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
