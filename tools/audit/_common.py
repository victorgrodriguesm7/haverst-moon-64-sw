"""Shared helpers for audit tools (stdlib only)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def git(*args: str, cwd: Path | None = None) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(cwd or REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def candidate_files() -> list[Path]:
    """Tracked + untracked-but-not-ignored files (so checks run before commit). Excludes gitlinks."""
    out = git("ls-files", "--cached", "--others", "--exclude-standard", "-z")
    files = []
    for rel in out.split("\0"):
        if not rel:
            continue
        path = REPO_ROOT / rel
        if path.is_file():
            files.append(path)
    return files


def rel(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


class Report:
    def __init__(self, name: str) -> None:
        self.name = name
        self.errors: list[str] = []

    def error(self, rule: str, where: str, msg: str) -> None:
        self.errors.append(f"[{rule}] {where}: {msg}")

    def finish(self) -> int:
        if self.errors:
            print(f"{self.name}: FAIL ({len(self.errors)} issue(s))")
            for e in self.errors:
                print(f"  {e}")
            return 1
        print(f"{self.name}: OK")
        return 0


def enable_utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
