#!/usr/bin/env python3
"""Run the pinned Libretro N64 core and record scalar observations in the O2 schema."""
from __future__ import annotations

import argparse
import ctypes as c
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run_route import ROOT, pinned_commits, resolve_fields


COMMIT = "8623e490a8773fcb6c10f424cebbdb0ac44e88ea"
CORE_OPTIONS = {
    b"mupen64plus-rdp-plugin": b"angrylion",
    b"mupen64plus-rsp-plugin": b"cxd4",
    b"mupen64plus-cpucore": b"cached_interpreter",
    b"mupen64plus-angrylion-multithread": b"1",
    b"mupen64plus-astick-deadzone": b"0",
    b"mupen64plus-astick-sensitivity": b"100",
}
# Libretro joypad ID -> N64 button mask (the core's libretro input mapping).
BUTTONS = {
    0: 0x8000, 1: 0x4000, 3: 0x1000, 4: 0x0800, 5: 0x0400, 6: 0x0200, 7: 0x0100,
    10: 0x0020, 11: 0x0010, 12: 0x2000,
}
C_BUTTONS = {0x0001: (0, -1), 0x0002: (0, 1), 0x0004: (1, 1), 0x0008: (1, -1)}
FIELD_TYPES = {"u8": ("B", 1), "u16": ("H", 2), "u32": ("I", 4), "s32": ("i", 4), "f32": ("f", 4)}


class Variable(c.Structure):
    _fields_ = [("key", c.c_char_p), ("value", c.c_char_p)]


class GameInfo(c.Structure):
    _fields_ = [("path", c.c_char_p), ("data", c.c_void_p),
                ("size", c.c_size_t), ("meta", c.c_char_p)]


class SystemInfo(c.Structure):
    _fields_ = [("name", c.c_char_p), ("version", c.c_char_p), ("extensions", c.c_char_p),
                ("need_fullpath", c.c_bool), ("block_extract", c.c_bool)]


class Core:
    def __init__(self, path, directory):
        self.library = c.CDLL(str(path))
        self.directory = os.fsencode(directory)
        self.options = dict(CORE_OPTIONS)
        self.pad = (0, 0, 0)
        self.callbacks = []
        # The core calls the logger unconditionally. Ignore variadic arguments.
        self.logger = c.CFUNCTYPE(None, c.c_int, c.c_char_p)(lambda *_: None)
        self.register("environment", self.environment, c.c_bool, c.c_uint, c.c_void_p)
        self.register("video_refresh", lambda *_: None, None, c.c_void_p, c.c_uint, c.c_uint, c.c_size_t)
        self.register("audio_sample", lambda *_: None, None, c.c_int16, c.c_int16)
        self.register("audio_sample_batch", lambda _, frames: frames, c.c_size_t, c.c_void_p, c.c_size_t)
        self.register("input_poll", lambda: None, None)
        self.register("input_state", self.input, c.c_int16, *([c.c_uint] * 4))
        self.library.retro_load_game.argtypes = [c.POINTER(GameInfo)]
        self.library.retro_load_game.restype = c.c_bool
        self.library.retro_get_system_info.argtypes = [c.POINTER(SystemInfo)]
        self.library.retro_get_memory_data.restype = c.c_void_p
        self.library.retro_get_memory_size.restype = c.c_size_t
        info = SystemInfo()
        self.library.retro_get_system_info(c.byref(info))
        if COMMIT[:12].encode() not in info.version:
            raise ValueError(f"Expected a core built from {COMMIT}, got {info.version!r}")
        self.library.retro_init()

    def register(self, name, function, result, *args):
        callback = c.CFUNCTYPE(result, *args)(function)
        self.callbacks.append(callback)
        getattr(self.library, f"retro_set_{name}")(callback)

    def environment(self, command, data):
        if command in (9, 31):  # system and save directories
            c.cast(data, c.POINTER(c.c_char_p))[0] = self.directory
            return True
        if command == 10:  # accept the core's software pixel format
            return True
        if command == 15:  # get core variable
            var = Variable.from_address(data)
            var.value = self.options.get(var.key)
            return var.value is not None
        if command == 16:  # register legacy variables and their defaults
            variables = c.cast(data, c.POINTER(Variable))
            index = 0
            while variables[index].key:
                var = variables[index]
                self.options.setdefault(var.key, var.value.split(b"; ", 1)[1].split(b"|", 1)[0])
                index += 1
            return True
        if command == 27:  # get log interface
            c.cast(data, c.POINTER(c.c_void_p))[0] = c.cast(self.logger, c.c_void_p).value
            return True
        return False

    def input(self, port, device, index, button):
        if port != 0:
            return 0
        buttons, stick_x, stick_y = self.pad
        if device == 1:
            return int(bool(buttons & BUTTONS.get(button, 0)))
        if device == 5 and button in (0, 1):
            if index == 0:
                return max(-32767, min(32767, round((stick_x, -stick_y)[button] * 32767 / 80)))
            if index == 1:
                return sum(direction * 32767 for mask, (axis, direction) in C_BUTTONS.items()
                           if axis == button and buttons & mask)
        return 0

    def read_fields(self, fields):
        memory = self.library.retro_get_memory_data(2)  # RETRO_MEMORY_SYSTEM_RAM
        size = self.library.retro_get_memory_size(2)
        if not memory or size < 8 * 1024 * 1024:
            raise ValueError("Libretro core did not expose RDRAM")
        rdram = (c.c_uint8 * size).from_address(memory)
        result = {}
        for name, definition in fields.items():
            code, length = FIELD_TYPES[definition["type"]]
            offset = definition["offset"]
            # The little-endian core stores words in host order (N64 byte lanes XOR 3).
            value = struct.unpack(">" + code, bytes(rdram[(offset + i) ^ 3] for i in range(length)))[0]
            if not math.isfinite(value):
                raise ValueError(f"Non-finite RDRAM field {name}")
            result[name] = value
        return result


def record(args, fields):
    rom = args.rom.read_bytes()
    subprocess.run([sys.executable, str(ROOT / "tools/rom/verify_rom.py"), str(args.rom)],
                   check=True, stdout=subprocess.DEVNULL)
    route_bytes = args.route.read_bytes()
    route = json.loads(route_bytes)
    pins = pinned_commits()
    checkpoints = {entry["frame"]: entry["label"] for entry in route["checkpoints"]}
    header = {
        "type": "header", "oracle": "O2", "route": route["id"],
        "rom_sha1": hashlib.sha1(rom).hexdigest(),
        "pins": {"libretro/mupen64plus-libretro-nx": COMMIT, **pins},
        "build": {"binary_sha256": hashlib.sha256(args.core.read_bytes()).hexdigest(),
                  "route_sha256": hashlib.sha256(route_bytes).hexdigest(),
                  "options": {key.decode(): value.decode() for key, value in CORE_OPTIONS.items()}},
    }
    with TemporaryDirectory(prefix="hm64-o2-") as profile:
        cwd = Path.cwd()
        os.chdir(profile)
        try:
            core = Core(args.core, profile)
            info = GameInfo(os.fsencode(args.rom), c.cast(c.c_char_p(rom), c.c_void_p), len(rom), None)
            try:
                if not core.library.retro_load_game(c.byref(info)):
                    raise ValueError("Libretro core refused the ROM")
                try:
                    core.library.retro_set_controller_port_device(0, 1)
                    replay(core, route, fields, checkpoints, header, args)
                finally:
                    core.library.retro_unload_game()
            finally:
                core.library.retro_deinit()
        finally:
            os.chdir(cwd)


def replay(core, route, fields, checkpoints, header, args):
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as trace:
        print(json.dumps(header), file=trace, flush=True)
        frame = 0
        for run in route["runs"]:
            core.pad = (int(run["buttons"], 16), *run["stick"])
            for _ in range(run["frames"]):
                core.library.retro_run()
                frame += 1
                if args.all_frames or frame in checkpoints:
                    entry = {"frame": frame, "fields": core.read_fields(fields)}
                    if frame in checkpoints:
                        entry["checkpoint"] = checkpoints[frame]
                    print(json.dumps(entry, allow_nan=False), file=trace, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--route", type=Path, required=True)
    parser.add_argument("--rom", type=Path, default=ROOT / "roms/hm64.us.z64")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--container", help="Linux Docker container with mounted project and core")
    parser.add_argument("--resolved-stdin", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--all-frames", action="store_true", help="retain scalar records between checkpoints")
    args = parser.parse_args()
    try:
        if args.container:
            worker = ["docker", "exec", "-i", args.container, "python3",
                      "/repo/tools/oracle/emu/record.py", "--resolved-stdin",
                      "--core", args.core.as_posix(), "--route", args.route.as_posix(),
                      "--rom", args.rom.as_posix(), "--output", args.output.as_posix()]
            if args.all_frames:
                worker.append("--all-frames")
            subprocess.run(worker, input=json.dumps(resolve_fields(pinned_commits())), text=True, check=True)
        else:
            for option in ("core", "route", "rom", "output"):
                setattr(args, option, getattr(args, option).resolve())
            fields = json.load(sys.stdin) if args.resolved_stdin else resolve_fields(pinned_commits())
            record(args, fields)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(2, f"O2 recording failed: {error}\n")


if __name__ == "__main__":
    main()
