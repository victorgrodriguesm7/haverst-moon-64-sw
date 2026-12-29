#!/usr/bin/env python3
"""G1 — audit the complete gitlink tree, its checkouts, and the toolchain image."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import REPO_ROOT, Report, enable_utf8_stdout, git  # noqa: E402

MANIFEST = REPO_ROOT / "manifests" / "upstream-pins.json"
DOCKERFILE = REPO_ROOT / "docker" / "devkita64.Dockerfile"
LINUX_ORACLE_DOCKERFILE = REPO_ROOT / "docker" / "linux-oracle.Dockerfile"


def index_gitlinks(repo: Path) -> dict[str, str]:
    links = {}
    for entry in git("ls-files", "--stage", "-z", cwd=repo).split("\0"):
        if entry:
            metadata, path = entry.split("\t", 1)
            mode, sha, stage = metadata.split()
            if mode == "160000":
                if stage != "0":
                    raise ValueError(f"unmerged gitlink in {repo}: {path}")
                links[path] = sha
    return links


def manifest_pins(config: dict) -> dict[tuple[str, str], str]:
    pins = {}
    for record in config["pins"]:
        parent = record.get("parent", ".")
        path = record["path"]
        for part in (parent, path):
            posix = PurePosixPath(part)
            if posix.is_absolute() or ".." in posix.parts or "\\" in part or posix.as_posix() != part:
                raise ValueError(f"invalid gitlink path: {part}")
        key = parent, path
        if path == "." or key in pins or not re.fullmatch(r"[a-f0-9]{40}", record["sha"]):
            raise ValueError(f"invalid or duplicate pin: {parent}/{path}")
        pins[key] = record["sha"]
    return pins


def verify_checkouts(config: dict, report: Report) -> None:
    remaining = manifest_pins(config)
    parents = [PurePosixPath(".")]
    while parents:
        parent = parents.pop()
        repo = REPO_ROOT / parent
        for path, recorded in index_gitlinks(repo).items():
            child = parent / path
            label = child.as_posix()
            expected = remaining.pop((parent.as_posix(), path), None)
            if expected is None:
                report.error("missing-pin", label, f"gitlink {recorded} has no manifest entry")
            elif recorded != expected:
                report.error("pin-mismatch", label, f"index {recorded} != manifest {expected}")
            checkout = REPO_ROOT / child
            if not (checkout / ".git").exists():
                report.error("checkout-missing", label, "run git submodule update --init --recursive --checkout")
                continue
            head = git("rev-parse", "HEAD", cwd=checkout).strip()
            if head != recorded:
                report.error("checkout-drift", label, f"HEAD {head} != gitlink {recorded}")
            if (git("status", "--porcelain", "--ignore-submodules=all", "--untracked-files=all",
                    cwd=checkout).strip()
                    or git("diff", "--cached", "--name-only", "--ignore-submodules=none",
                           cwd=checkout).strip()):
                report.error("dirty-submodule", label, "local modifications; use the patch queue (ADR-0003)")
            parents.append(child)
    for parent, path in sorted(remaining):
        report.error("unexpected-pin", f"{parent}/{path}", "gitlink could not be reached")


def verify_toolchain(config: dict, report: Report) -> None:
    toolchain = config["toolchain"]
    image = toolchain["devkitA64_image"]
    bases = re.findall(r"^\s*FROM\s+(\S+)(?:\s+.*)?$", DOCKERFILE.read_text(encoding="utf-8"), re.M | re.I)
    if (not re.fullmatch(r"devkitpro/devkita64(?:[:][\w.-]+)?@sha256:[a-f0-9]{64}", image)
            or bases != [image]):
        report.error("image-pin", DOCKERFILE.name, "FROM must match the digest-pinned devkitA64 manifest entry")
    if LINUX_ORACLE_DOCKERFILE.exists() or "linux_oracle_image" in toolchain:
        oracle_image = toolchain.get("linux_oracle_image", "")
        oracle_bases = (
            re.findall(r"^\s*FROM\s+(\S+)(?:\s+.*)?$", LINUX_ORACLE_DOCKERFILE.read_text(encoding="utf-8"), re.M | re.I)
            if LINUX_ORACLE_DOCKERFILE.exists() else []
        )
        if (not re.fullmatch(r"[\w./-]+(?:[:][\w.-]+)?@sha256:[a-f0-9]{64}", oracle_image)
                or oracle_bases != [oracle_image]):
            report.error(
                "image-pin",
                LINUX_ORACLE_DOCKERFILE.name,
                "FROM must match the digest-pinned linux_oracle_image manifest entry",
            )


def main() -> int:
    enable_utf8_stdout()
    report = Report("G1 upstream and toolchain pins")
    try:
        config = json.loads(MANIFEST.read_text(encoding="utf-8"))
        verify_checkouts(config, report)
        verify_toolchain(config, report)
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
        report.error("pin-audit", MANIFEST.name, str(exc))
    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
