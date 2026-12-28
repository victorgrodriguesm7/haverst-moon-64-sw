#!/usr/bin/env python3
"""Verify upstream pins and materialise the ordered patch queue in build/worktree."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "audit"))
from _common import REPO_ROOT, Report, git  # noqa: E402
from check_no_drift import GENERATED_PATH, check_patch, ledger_ids, scan_lines  # noqa: E402
from check_pins import MANIFEST, index_gitlinks  # noqa: E402

QUEUE = REPO_ROOT / "patches"
BUILD = REPO_ROOT / "build"
WORKTREE = BUILD / "worktree"
RECEIPT = Path(".git") / "hm64sw-patches.json"
UPSTREAM = PurePosixPath("external/HarvestMoon64Recomp")


def read_queue(pins: dict[str, str]) -> dict[str, list[tuple[Path, bytes]]]:
    queue = {}
    report = Report("G2 patch queue")
    ids = ledger_ids()
    for patch in sorted(QUEUE.rglob("*.patch")):
        component = patch.parent.relative_to(QUEUE).as_posix()
        qualified = (UPSTREAM / component).as_posix()
        matches = [path for path in pins if PurePosixPath(path).name == component]
        if qualified in pins and "/" in component:
            matches = [qualified]
        if len(matches) != 1 or not re.fullmatch(r"\d{4}-[^/]+\.patch", patch.name):
            raise ValueError(f"invalid patch target or filename: {patch.relative_to(QUEUE)}")
        content = patch.read_bytes()
        text = content.decode("utf-8")
        label = patch.relative_to(QUEUE).as_posix()
        check_patch(label, text, ids, report)
        scan_lines(patch, label, text.splitlines(), report, is_patch=True)
        queue.setdefault(matches[0], []).append((patch, content))
    if report.errors:
        raise ValueError("\n".join(report.errors))
    for component, patches in queue.items():
        if len({patch.name[:4] for patch, _ in patches}) != len(patches):
            raise ValueError(f"duplicate patch numbers for {component}")
        patches.sort(key=lambda entry: entry[0].name)
    return queue


def check_patch_paths(patch: Path, checkout: Path) -> None:
    # NUL-delimited numstat preserves both names of renames and paths with spaces.
    entries = iter(git("apply", "--numstat", "-z", "--", str(patch), cwd=checkout).split("\0"))
    for entry in entries:
        if not entry:
            continue
        _, _, name = entry.split("\t", 2)
        paths = [name] if name else [next(entries), next(entries)]
        for path in paths:
            if GENERATED_PATH.search(path) or re.fullmatch(r"rsp/.*\.cpp", path):
                raise ValueError(f"{patch.name} touches generated code: {path}")


def checkout_path(tree: Path, component: str) -> Path:
    return tree / PurePosixPath(component).relative_to(UPSTREAM)


def check_existing(tree: Path, receipt: dict) -> None:
    for component, expected in receipt["heads"].items():
        checkout = checkout_path(tree, component)
        if (not (checkout / ".git").is_dir()
                or git("rev-parse", "HEAD", cwd=checkout).strip() != expected
                or git("status", "--porcelain", "--ignore-submodules=all", "--untracked-files=all",
                       cwd=checkout).strip()
                or git("diff", "--cached", "--name-only", "--ignore-submodules=none", cwd=checkout).strip()
                or (checkout / ".git" / "rebase-apply").exists()):
            raise RuntimeError(f"existing worktree has local changes: {checkout}")


def materialise(tree: Path, pins: dict[str, str],
                queue: dict[str, list[tuple[Path, bytes]]], staging: Path) -> dict[str, str]:
    heads = {}
    for component, base in sorted(pins.items()):
        source = REPO_ROOT / component
        checkout = checkout_path(tree, component)
        git("clone", "--shared", "--no-checkout", "--config", "core.longpaths=true",
            "--", str(source), str(checkout))
        git("checkout", "--detach", base, cwd=checkout)
        links = index_gitlinks(checkout)
        for patch, content in queue.get(component, []):
            staged_patch = staging / patch.name
            staged_patch.write_bytes(content)
            check_patch_paths(staged_patch, checkout)
            hooks = staging / "no-hooks"
            try:
                git("-c", "user.name=HM64SW Patch Queue",
                    "-c", "user.email=patches@hm64sw.invalid",
                    "-c", f"core.hooksPath={hooks}", "-c", "commit.gpgSign=false",
                    "am", "--3way", "--committer-date-is-author-date", str(staged_patch), cwd=checkout)
            except RuntimeError as exc:
                raise RuntimeError(f"could not apply {patch.relative_to(QUEUE)} to {component}: {exc}") from exc
            if index_gitlinks(checkout) != links:
                raise RuntimeError(f"{patch.relative_to(QUEUE)} changes the pinned submodule graph")
        heads[component] = git("rev-parse", "HEAD", cwd=checkout).strip()
    return heads


def prepare(pins: dict[str, str], queue: dict[str, list[tuple[Path, bytes]]]) -> None:
    inputs = {
        "pins": pins,
        "patches": {
            component: [[patch.relative_to(QUEUE).as_posix(), hashlib.sha256(content).hexdigest()]
                        for patch, content in patches]
            for component, patches in queue.items()
        },
    }
    if WORKTREE.exists():
        receipt_path = WORKTREE / RECEIPT
        if WORKTREE.is_symlink() or not receipt_path.is_file():
            raise RuntimeError(f"existing worktree was not created by this tool: {WORKTREE}")
        previous = json.loads(receipt_path.read_text(encoding="utf-8"))
        if previous["heads"].keys() != previous["inputs"]["pins"].keys():
            raise ValueError("invalid existing worktree receipt")
        check_existing(WORKTREE, previous)
        if previous["inputs"] == inputs:
            print("build/worktree is up to date.")
            return

    with TemporaryDirectory(prefix="patch-queue-", dir=BUILD) as temp:
        staging = Path(temp)
        new_tree = staging / "worktree"
        heads = materialise(new_tree, pins, queue, staging)
        receipt = {"inputs": inputs, "heads": heads}
        check_existing(new_tree, receipt)
        (new_tree / RECEIPT).write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        backup = staging / "previous"
        if WORKTREE.exists():
            WORKTREE.rename(backup)
        try:
            new_tree.rename(WORKTREE)
        except OSError:
            if backup.exists():
                backup.rename(WORKTREE)
            raise
    print(f"Prepared build/worktree with {sum(map(len, queue.values()))} patch(es).")


def main() -> int:
    try:
        for audit in ("check_pins.py", "check_no_drift.py"):
            subprocess.run([sys.executable, str(REPO_ROOT / "tools" / "audit" / audit)], check=True)
        config = json.loads(MANIFEST.read_text(encoding="utf-8"))
        pins = {
            (PurePosixPath(record.get("parent", ".")) / record["path"]).as_posix(): record["sha"]
            for record in config["pins"]
        }
        queue = read_queue(pins)
        BUILD.mkdir(exist_ok=True)
        lock = BUILD / "apply-patches.lock"
        lock.mkdir()
        try:
            prepare(pins, queue)
        finally:
            lock.rmdir()
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"Patch queue failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
