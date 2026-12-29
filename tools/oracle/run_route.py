#!/usr/bin/env python3
"""Run O1 routes in fresh profiles and compare the captures with each other or fixtures."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

import compare_traces

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = ROOT / "external" / "HarvestMoon64Recomp"
SOURCE_REPOS = {
    "hm64-decomp": UPSTREAM / "lib" / "hm64-decomp",
    "HarvestMoon64RecompSyms": UPSTREAM / "HarvestMoon64RecompSyms",
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def command(*args, **kwargs):
    return subprocess.check_output(args, text=True, **kwargs).strip()


def qemu_command(sysroot, cpu):
    libraries = PurePosixPath(sysroot) / "usr/lib/aarch64-linux-gnu"
    return [
        "qemu-aarch64", "-cpu", cpu, "-L", sysroot,
        "-E", f"LD_LIBRARY_PATH={libraries}",
    ]


def pinned_commits():
    return {
        (PurePosixPath(pin.get("parent", ".")) / pin["path"]).as_posix(): pin["sha"]
        for pin in read_json(ROOT / "manifests/upstream-pins.json")["pins"]
    }


def resolve_fields(pins):
    resolved = {}
    sources = {}
    for name, spec in read_json(ROOT / "oracle/fields.json")["fields"].items():
        repository = SOURCE_REPOS[spec["repository"]]
        if spec["commit"] != pins[repository.relative_to(ROOT).as_posix()]:
            raise ValueError(f"{name}: symbol citation is outside the pinned commit")
        key = repository, spec["commit"], spec["source"]
        if key not in sources:
            sources[key] = command("git", "-C", str(repository), "show", f"{key[1]}:{key[2]}")
        symbol = re.escape(spec["symbol"])
        if spec["repository"] == "hm64-decomp":
            pattern = rf"^\s*{symbol}\s*=\s*(0x[\da-fA-F]+)\s*;"
        else:
            pattern = rf'\bname\s*=\s*"{symbol}"\s*,\s*vram\s*=\s*(0x[\da-fA-F]+)'
        addresses = re.findall(pattern, sources[key], re.MULTILINE)
        if len(addresses) != 1:
            raise ValueError(f"{name}: expected one address for {spec['symbol']} in {spec['source']}")
        offset = int(addresses[0], 16) - 0x80000000 + spec.get("offset", 0)
        resolved[name] = {"type": spec["type"], "offset": offset}
    return resolved


def capture(args, route, rom, settings, output):
    with TemporaryDirectory(prefix="hm64-oracle-") as temp:
        profile = Path(temp)
        settings_file = profile / "settings.json"
        settings_file.write_text(json.dumps(settings), encoding="utf-8")
        rom_name = "harvest_moon_64.z64"
        trace = profile / "trace.jsonl"
        if args.container:
            graphics_env = []
            display_args = []
            if args.emulator:
                icd = PurePosixPath(args.qemu_sysroot) / "usr/share/vulkan/icd.d/lvp_icd.json"
                graphics_env = [f"VK_DRIVER_FILES={icd}", "MESA_VK_WSI_PRESENT_MODE=immediate"]
                display_args = ["-s", "-screen 0 640x480x24"]
            remote = command("docker", "exec", args.container, "mktemp", "-d")
            try:
                for local, filename in ((route, "route.json"), (settings_file, "settings.json"), (rom, rom_name)):
                    subprocess.run(
                        ["docker", "cp", str(local), f"{args.container}:{remote}/{filename}"], check=True,
                    )
                replay = subprocess.run([
                    "docker", "exec", "-w", args.workdir, args.container, "env",
                    f"APP_FOLDER_PATH={remote}", "SDL_AUDIODRIVER=dummy", *graphics_env,
                    f"HM64SW_ORACLE_ROUTE={remote}/route.json",
                    f"HM64SW_ORACLE_SETTINGS={remote}/settings.json",
                    f"HM64SW_ORACLE_TRACE={remote}/trace.jsonl", "timeout", "--kill-after=10", str(args.timeout),
                    "xvfb-run", "-a", *display_args, *args.emulator, args.binary, "--game", "hm64",
                ])
                copy = subprocess.run(
                    ["docker", "cp", f"{args.container}:{remote}/trace.jsonl", str(trace)],
                    capture_output=bool(replay.returncode),
                )
                if replay.returncode and trace.is_file() and trace.stat().st_size:
                    partial = output.with_name(f"{output.stem}.partial{output.suffix}")
                    partial.parent.mkdir(parents=True, exist_ok=True)
                    partial.write_bytes(trace.read_bytes())
                    print(f"Partial trace saved to {partial}", file=sys.stderr)
                replay.check_returncode()
                copy.check_returncode()
            finally:
                subprocess.run(["docker", "exec", args.container, "rm", "-rf", "--", remote], check=True)
        else:
            (profile / rom_name).symlink_to(rom)
            env = os.environ | {
                "APP_FOLDER_PATH": temp, "SDL_AUDIODRIVER": "dummy",
                "HM64SW_ORACLE_ROUTE": str(route), "HM64SW_ORACLE_SETTINGS": str(settings_file),
                "HM64SW_ORACLE_TRACE": str(trace),
            }
            subprocess.run([args.binary, "--game", "hm64"], cwd=args.workdir, env=env,
                           check=True, timeout=args.timeout)

        header, frames = compare_traces.load(trace)
        route_data = read_json(route)
        count = sum(item["frames"] for item in route_data["runs"])
        if header != settings["header"] | {"route": route_data["id"], "type": "header"}:
            raise ValueError(f"{route}: missing or invalid trace header")
        if [record["frame"] for record in frames] != list(range(1, count + 1)):
            raise ValueError(f"{route}: expected {count} consecutive VIs")
        checkpoints = {record["frame"]: record["checkpoint"] for record in frames if "checkpoint" in record}
        if checkpoints != {entry["frame"]: entry["label"] for entry in route_data["checkpoints"]}:
            raise ValueError(f"{route}: trace checkpoint labels differ from route")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(trace.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true")
    group.add_argument("--route", type=Path)
    parser.add_argument("--container", default=os.environ.get("HM64SW_ORACLE_CONTAINER"))
    parser.add_argument("--binary", default=os.environ.get("HM64SW_ORACLE_BINARY"))
    parser.add_argument("--workdir", default=os.environ.get("HM64SW_ORACLE_WORKDIR"))
    parser.add_argument("--qemu-sysroot", default=os.environ.get("HM64SW_QEMU_SYSROOT"),
                        help="AArch64 Linux sysroot inside an x86-64 Docker container")
    parser.add_argument("--qemu-cpu", default=os.environ.get("HM64SW_QEMU_CPU", "cortex-a72"),
                        help="CPU model for explicit AArch64 QEMU replays (default: cortex-a72)")
    parser.add_argument("--rom", type=Path, default=ROOT / "roms/hm64.us.z64")
    parser.add_argument("--output", type=Path, default=ROOT / "build/oracle-cache")
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--twice", action="store_true")
    parser.add_argument("--compare", type=Path)
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Use M2 headless strict comparison (exempts RDP FB/Z-buffer RDRAM regions)",
    )
    args = parser.parse_args()
    if not args.binary or not args.workdir:
        parser.error("supply --binary and --workdir or set HM64SW_ORACLE_BINARY and HM64SW_ORACLE_WORKDIR")
    if args.qemu_sysroot and (not args.container or not PurePosixPath(args.qemu_sysroot).is_absolute()):
        parser.error("--qemu-sysroot requires a Docker container and an absolute container path")
    args.emulator = qemu_command(args.qemu_sysroot, args.qemu_cpu) if args.qemu_sysroot else []
    if not args.container:
        args.binary = str(Path(args.binary).resolve())
    routes = sorted((ROOT / "oracle/routes").glob("*.route.json")) if args.all else [args.route.resolve()]
    if not routes:
        parser.error("no oracle routes were found")
    try:
        rom = args.rom.resolve()
        rom_bytes = rom.read_bytes()
        rom_sha1 = hashlib.sha1(rom_bytes).hexdigest()
        subprocess.run([sys.executable, str(ROOT / "tools/rom/verify_rom.py"), str(rom)],
                       check=True, stdout=subprocess.DEVNULL)
        if rom_bytes[:4] != bytes.fromhex("80371240"):
            raise ValueError("oracle captures require the ROM in Z64 byte order")
        prefix = ["docker", "exec", args.container] if args.container else []
        if args.emulator:
            uname = PurePosixPath(args.qemu_sysroot) / "usr/bin/uname"
            target = command(*prefix, *args.emulator, str(uname), "-m")
        else:
            target = command(*prefix, "uname", "-m")
        binary_hash = command(*prefix, "sha256sum", args.binary).split()[0]
        patch = ROOT / "patches/N64ModernRuntime/0001-oracle-mode.patch"
        pins = pinned_commits()
        settings = {
            "header": {
                "oracle": "O1", "rom_sha1": rom_sha1, "pins": pins,
                "build": {
                    "target": f"{target}-linux",
                    "binary_sha256": binary_hash,
                    "oracle_patch_sha256": hashlib.sha256(patch.read_bytes()).hexdigest(),
                },
            },
            "fields": resolve_fields(pins),
        }
        if args.emulator:
            settings["header"]["build"].update(
                qemu=command(*prefix, "qemu-aarch64", "--version").splitlines()[0],
                qemu_cpu=args.qemu_cpu,
            )
        for route in routes:
            name = read_json(route)["id"]
            if not re.fullmatch(r"[a-z0-9_]+", name):
                raise ValueError(f"{route}: invalid route ID")
            actual = args.output / f"{name}.trace.jsonl"
            capture(args, route, rom, settings, actual)
            if args.twice:
                repeat = args.output / f"{name}.repeat.trace.jsonl"
                capture(args, route, rom, settings, repeat)
                print(f"G3a {name} ({target})", flush=True)
                status = compare_traces.main([str(actual), str(repeat)])
                if status:
                    return status
                if actual.read_bytes() != repeat.read_bytes():
                    raise ValueError(f"{name}: traces match semantically but differ byte-for-byte")
                print(f"BYTE-IDENTICAL SHA-256 {hashlib.sha256(actual.read_bytes()).hexdigest()}", flush=True)
            if args.compare:
                print(f"G3b {name} ({target})", flush=True)
                fixture = args.compare / actual.name
                if not fixture.is_file():
                    fixture = fixture.with_suffix(fixture.suffix + ".gz")
                cmp_args = [str(fixture), str(actual)]
                if args.headless:
                    cmp_args.append("--headless")
                status = compare_traces.main(cmp_args)
                if status:
                    return status
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, compare_traces.TraceError) as error:
        print(f"Oracle run failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
