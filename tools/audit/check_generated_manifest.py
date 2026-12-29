#!/usr/bin/env python3
"""Verify generated N64Recomp/RSPRecomp function & section manifests match 1:1.

Anti-drift counter-measure #5 (see docs/ANTI_DRIFT.md): proves that the Switch
build compiles the exact same set of recompiled functions, sections, patches,
and RSP microcode as the PC oracle build — no truncated or hand-edited output.

Modes:
  check_generated_manifest.py --write <manifest.json> <generated_dir>
  check_generated_manifest.py --compare <dir_a> <dir_b>
  check_generated_manifest.py --verify <manifest.json> <generated_dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import enable_utf8_stdout  # noqa: E402

FUNC_DECL_RE = re.compile(
    r"^\s*(?:RECOMP_FUNC\s+)?void\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(\s*uint8_t\s*\*\s*rdram\s*,\s*recomp_context\s*\*\s*ctx\s*\)\s*;",
    re.MULTILINE,
)
NUM_SECTIONS_RE = re.compile(r"\bnum_sections\s*=\s*(\d+)\s*;")
SECTION_ENTRY_RE = re.compile(
    r"\{\s*\.rom_addr\s*=\s*(0x[0-9a-fA-F]+|\d+)\s*,\s*\.ram_addr\s*=\s*(0x[0-9a-fA-F]+|\d+)\s*,"
    r"\s*\.size\s*=\s*(0x[0-9a-fA-F]+|\d+)"
)

TRACKED_GLOBS = (
    ("RecompiledFuncs", "*.c"),
    ("RecompiledFuncs", "*.cpp"),
    ("RecompiledFuncs", "*.h"),
    ("RecompiledFuncs", "*.inl"),
    ("RecompiledPatches", "*.c"),
    ("RecompiledPatches", "*.cpp"),
    ("RecompiledPatches", "*.h"),
    ("RecompiledPatches", "*.inl"),
    ("rsp", "n_aspMain.cpp"),
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_funcs(header: Path) -> list[str]:
    if not header.is_file():
        raise FileNotFoundError(f"Missing generated header: {header}")
    text = header.read_text(encoding="utf-8", errors="replace")
    return sorted(set(FUNC_DECL_RE.findall(text)))


def parse_sections(overlays_inl: Path) -> dict:
    if not overlays_inl.is_file():
        raise FileNotFoundError(f"Missing overlays table: {overlays_inl}")
    text = overlays_inl.read_text(encoding="utf-8", errors="replace")
    m_num = NUM_SECTIONS_RE.search(text)
    entries = [
        {"rom_addr": a, "ram_addr": b, "size": c}
        for a, b, c in SECTION_ENTRY_RE.findall(text)
    ]
    return {
        "num_sections": int(m_num.group(1)) if m_num else len(entries),
        "code_sections_count": len(entries),
        "table_sha256": sha256_file(overlays_inl),
    }


def build_manifest(gen_dir: Path) -> dict:
    files: dict[str, dict] = {}
    for subdir, pattern in TRACKED_GLOBS:
        base = gen_dir / subdir
        if not base.is_dir():
            continue
        for p in sorted(base.glob(pattern)):
            if p.is_file():
                rel_path = p.relative_to(gen_dir).as_posix()
                files[rel_path] = {
                    "size": p.stat().st_size,
                    "sha256": sha256_file(p),
                }

    if not any(k.startswith("RecompiledFuncs/") for k in files):
        raise ValueError(f"No RecompiledFuncs/* files found under {gen_dir}")
    if not any(k.startswith("RecompiledPatches/") for k in files):
        raise ValueError(f"No RecompiledPatches/* files found under {gen_dir}")
    if "rsp/n_aspMain.cpp" not in files:
        raise ValueError(f"Missing rsp/n_aspMain.cpp under {gen_dir}")

    base_funcs = parse_funcs(gen_dir / "RecompiledFuncs" / "funcs.h")
    patch_funcs = parse_funcs(gen_dir / "RecompiledPatches" / "funcs.h")
    base_sections = parse_sections(gen_dir / "RecompiledFuncs" / "recomp_overlays.inl")
    patch_sections = parse_sections(gen_dir / "RecompiledPatches" / "recomp_overlays.inl")

    return {
        "schema_version": 1,
        "summary": {
            "file_count": len(files),
            "base_function_count": len(base_funcs),
            "patch_function_count": len(patch_funcs),
            "base_sections": base_sections,
            "patch_sections": patch_sections,
        },
        "base_functions_sha256": hashlib.sha256("\n".join(base_funcs).encode("utf-8")).hexdigest(),
        "patch_functions_sha256": hashlib.sha256("\n".join(patch_funcs).encode("utf-8")).hexdigest(),
        "files": files,
    }


def compare_manifests(expected: dict, actual: dict, label_a: str, label_b: str) -> list[str]:
    diffs: list[str] = []

    for key in ("base_functions_sha256", "patch_functions_sha256"):
        if expected.get(key) != actual.get(key):
            diffs.append(f"{key}: {label_a}={expected.get(key)} vs {label_b}={actual.get(key)}")

    for sec_key in ("base_sections", "patch_sections"):
        ea = expected.get("summary", {}).get(sec_key)
        ab = actual.get("summary", {}).get(sec_key)
        if ea != ab:
            diffs.append(f"summary.{sec_key}: {label_a}={ea} vs {label_b}={ab}")

    efiles = expected.get("files", {})
    afiles = actual.get("files", {})
    all_paths = sorted(set(efiles) | set(afiles))
    for rel_path in all_paths:
        if rel_path not in afiles:
            diffs.append(f"missing in {label_b}: {rel_path}")
        elif rel_path not in efiles:
            diffs.append(f"extra in {label_b}: {rel_path}")
        elif efiles[rel_path] != afiles[rel_path]:
            diffs.append(
                f"mismatch {rel_path}: {label_a}={efiles[rel_path]['sha256']} "
                f"vs {label_b}={afiles[rel_path]['sha256']}"
            )
    return diffs


def main(argv: list[str] | None = None) -> int:
    enable_utf8_stdout()
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", nargs=2, metavar=("MANIFEST_JSON", "GEN_DIR"))
    mode.add_argument("--compare", nargs=2, metavar=("DIR_A", "DIR_B"))
    mode.add_argument("--verify", nargs=2, metavar=("MANIFEST_JSON", "GEN_DIR"))
    args = parser.parse_args(argv)

    try:
        if args.write:
            out_path, gen_dir = Path(args.write[0]), Path(args.write[1])
            manifest = build_manifest(gen_dir)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            s = manifest["summary"]
            print(
                f"Wrote manifest {out_path}: {s['file_count']} files, "
                f"{s['base_function_count']} base funcs, {s['patch_function_count']} patch funcs"
            )
            return 0

        if args.compare:
            dir_a, dir_b = Path(args.compare[0]), Path(args.compare[1])
            m_a = build_manifest(dir_a)
            m_b = build_manifest(dir_b)
            diffs = compare_manifests(m_a, m_b, str(dir_a), str(dir_b))
        else:
            manifest_path, gen_dir = Path(args.verify[0]), Path(args.verify[1])
            m_a = json.loads(manifest_path.read_text(encoding="utf-8"))
            m_b = build_manifest(gen_dir)
            diffs = compare_manifests(m_a, m_b, str(manifest_path), str(gen_dir))

        if diffs:
            print("G2 generated manifest: FAILED", file=sys.stderr)
            for d in diffs[:25]:
                print(f"  {d}", file=sys.stderr)
            if len(diffs) > 25:
                print(f"  ... and {len(diffs) - 25} more difference(s)", file=sys.stderr)
            return 1

        s = m_b["summary"]
        print(
            f"G2 generated manifest: OK ({s['file_count']} files, "
            f"{s['base_function_count']} base funcs, {s['patch_function_count']} patch funcs)"
        )
        return 0
    except (OSError, ValueError, KeyError) as exc:
        print(f"G2 generated manifest error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
