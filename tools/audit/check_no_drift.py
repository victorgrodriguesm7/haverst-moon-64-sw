#!/usr/bin/env python3
"""G2 — anti-drift lint (see docs/ANTI_DRIFT.md).

Rules:
  forbidden-flag              unsafe FP/optimisation flags in build files or patches
  required-flags              any *flags*.cmake must contain the mandatory flags
  wall-clock / host-rng       host time or RNG in platform/runtime code without a drift-allow
  patch-without-ledger        patch lacks a Ledger-Id trailer present in the divergence ledger
  patch-touches-generated     patch modifies generated code
  parity-test-without-fixture parity test that does not load an oracle fixture
  field-without-citation      oracle/fields.json entry without symbol/source/commit

Suppression: put `drift-allow: <rule> <reason>` on the same or the previous line. The reason is
mandatory and reviewed.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import REPO_ROOT, Report, candidate_files, enable_utf8_stdout, rel  # noqa: E402

# Patterns are assembled from pieces so this file does not flag itself.
_F = "-f"
FORBIDDEN_FLAGS = re.compile(
    "|".join([
        re.escape(_F + "fast-math"),
        re.escape("-O" + "fast"),
        re.escape(_F + "unsafe-math-optimizations"),
        re.escape(_F + "fp-contract=fast"),
        re.escape(_F + "associative-math"),
        re.escape(_F + "reciprocal-math"),
        re.escape("/fp:" + "fast"),
    ])
)
REQUIRED_FLAGS = [_F + "no-strict-aliasing", _F + "fp-contract=off"]

WALL_CLOCK = re.compile(
    r"\b(system_clock|steady_clock|high_resolution_clock|clock_gettime|gettimeofday|"
    r"armGetSystemTick|svcGetSystemTick|SDL_GetTicks(64)?|SDL_GetPerformanceCounter|"
    r"QueryPerformanceCounter|GetTickCount(64)?|timeGetTime)\b|\btime\s*\(\s*(NULL|nullptr|0)?\s*\)"
)
HOST_RNG = re.compile(r"\b(rand|srand|random_device|mt19937(_64)?|randomGet(64)?|arc4random)\b\s*[\(<{]?")

BUILD_FILE = re.compile(r"(CMakeLists\.txt|\.cmake|Makefile|\.mk|Dockerfile.*|\.ya?ml|\.sh|\.ps1|\.patch)$")
CODE_EXT = {".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".inl"}
SIM_SCOPES = ("platform/", "runtime/", "src/")
LEDGER = REPO_ROOT / "docs" / "DIVERGENCE_LEDGER.md"
GENERATED_PATH = re.compile(r"(^|/)(RecompiledFuncs|RecompiledPatches|generated)/")
SELF_EXCLUDE = {"tools/audit/check_no_drift.py", "tests/tools/test_check_no_drift.py"}


def allowed(lines: list[str], idx: int, rule: str) -> bool:
    pat = re.compile(rf"drift-allow:\s*{re.escape(rule)}\s+\S+")
    return any(pat.search(lines[i]) for i in (idx, idx - 1) if 0 <= i < len(lines))


def ledger_ids() -> set[str]:
    if not LEDGER.exists():
        return set()
    return set(re.findall(r"^\|\s*(DL-\d{4})\s*\|", LEDGER.read_text(encoding="utf-8"), re.M))


def scan_lines(path: Path, r: str, lines: list[str], report: Report, is_patch: bool) -> None:
    for i, line in enumerate(lines):
        if is_patch:
            if not line.startswith("+") or line.startswith("+++"):
                continue
            content = line[1:]
        else:
            content = line
        if (BUILD_FILE.search(r) or is_patch) and FORBIDDEN_FLAGS.search(content) and not allowed(lines, i, "forbidden-flag"):
            report.error("forbidden-flag", f"{r}:{i + 1}", content.strip())
        in_sim_code = is_patch or (path.suffix in CODE_EXT and r.startswith(SIM_SCOPES))
        if in_sim_code:
            if WALL_CLOCK.search(content) and not allowed(lines, i, "wall-clock"):
                report.error("wall-clock", f"{r}:{i + 1}", content.strip())
            if HOST_RNG.search(content) and not allowed(lines, i, "host-rng"):
                report.error("host-rng", f"{r}:{i + 1}", content.strip())


def check_patch(r: str, text: str, ids: set[str], report: Report) -> None:
    found = re.findall(r"^Ledger-Id:\s*(DL-\d{4})\s*$", text, re.M)
    if not found:
        report.error("patch-without-ledger", r, "missing 'Ledger-Id: DL-NNNN' trailer")
    for lid in found:
        if lid not in ids:
            report.error("patch-without-ledger", r, f"{lid} not in docs/DIVERGENCE_LEDGER.md")
    for target in re.findall(r"^\+\+\+ b/(\S+)", text, re.M):
        if GENERATED_PATH.search(target):
            report.error("patch-touches-generated", r, target)


def check_fields(path: Path, report: Report) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    for name, spec in data.get("fields", {}).items():
        missing = [k for k in ("symbol", "source", "commit") if not spec.get(k)]
        if missing:
            report.error("field-without-citation", f"{rel(path)}:{name}", f"missing {missing}")


def main() -> int:
    enable_utf8_stdout()
    report = Report("G2 anti-drift lint")
    ids = ledger_ids()
    for path in candidate_files():
        r = rel(path)
        if r in SELF_EXCLUDE or r.startswith("docs/") or path.suffix == ".md":
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        lines = text.splitlines()
        is_patch = path.suffix == ".patch"
        scan_lines(path, r, lines, report, is_patch)
        if is_patch and r.startswith("patches/"):
            check_patch(r, text, ids, report)
        if path.name.endswith(".cmake") and "flags" in path.name.lower():
            for flag in REQUIRED_FLAGS:
                if flag not in text:
                    report.error("required-flags", r, f"missing {flag}")
        if r.startswith("tests/") and ("parity" in path.name.lower() or "@parity" in text):
            if "oracle/fixtures/" not in text:
                report.error("parity-test-without-fixture", r, "parity tests must load oracle/fixtures/**")
        if r == "oracle/fields.json":
            check_fields(path, report)
    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
