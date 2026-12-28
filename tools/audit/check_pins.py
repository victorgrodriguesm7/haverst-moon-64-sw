#!/usr/bin/env python3
"""G1 (pins) — every submodule gitlink equals manifests/upstream-pins.json.

Top-level pins are read from this repo's index. Transitive pins (with "parent") are read from the
parent submodule's index, which works even before recursive initialisation. If a submodule is
checked out, its HEAD must also equal the pin (no local drift).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import REPO_ROOT, Report, enable_utf8_stdout, git  # noqa: E402

MANIFEST = REPO_ROOT / "manifests" / "upstream-pins.json"


def gitlink_sha(repo: Path, path: str) -> str | None:
    out = git("ls-files", "-s", "--", path, cwd=repo).strip()
    for line in out.splitlines():
        mode, sha, _stage, *_ = line.split()
        if mode == "160000":
            return sha
    return None


def main() -> int:
    enable_utf8_stdout()
    report = Report("G1 upstream pins")
    pins = json.loads(MANIFEST.read_text(encoding="utf-8"))["pins"]
    for pin in pins:
        parent = REPO_ROOT / pin["parent"] if "parent" in pin else REPO_ROOT
        label = f"{pin.get('parent', '.')}/{pin['path']}"
        if not (parent / ".git").exists():
            report.error("parent-missing", label, "parent repository not initialised")
            continue
        recorded = gitlink_sha(parent, pin["path"])
        if recorded is None:
            report.error("not-a-submodule", label, "no gitlink in index")
            continue
        if recorded != pin["sha"]:
            report.error("pin-mismatch", label, f"index {recorded} != manifest {pin['sha']}")
        checkout = parent / pin["path"]
        if (checkout / ".git").exists():
            head = git("rev-parse", "HEAD", cwd=checkout).strip()
            if head != pin["sha"]:
                report.error("checkout-drift", label, f"HEAD {head} != pin {pin['sha']}")
            if git("status", "--porcelain", "--ignore-submodules=all", cwd=checkout).strip():
                report.error("dirty-submodule", label, "local modifications; use the patch queue (ADR-0003)")
    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
