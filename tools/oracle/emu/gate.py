#!/usr/bin/env python3
"""G4 compares genuine O2 route checkpoints against the recorded O1 traces."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import compare_traces
from record import COMMIT
from run_route import ROOT


# Identification fields distinguish phases of the route. The corresponding
# values come from the independently captured O1 checkpoint, never literals.
STAGES = {
    "title": ("main_loop_callback", "title_mode"),
    "name_entry": ("main_loop_callback", "name_screen"),
    "mayor_intro": ("main_loop_callback", "map", "cutscene"),
    "first_day_farm": ("main_loop_callback", "map", "cutscene"),
    "sleep": ("main_loop_callback",),
    "next_morning": ("main_loop_callback", "map"),
}


def trace_path(directory, route):
    path = directory / f"{route}.trace.jsonl"
    return path if path.is_file() else path.with_suffix(".jsonl.gz")


def compare_route(route, o1, o2):
    o1_path = trace_path(o1, route)
    o2_path = trace_path(o2, route)
    reference, o1_records = compare_traces.load(o1_path)
    emulator, o2_records = compare_traces.load(o2_path)
    if (reference.get("route"), reference.get("oracle"), emulator.get("route"), emulator.get("oracle")) != (
        route, "O1", route, "O2"
    ) or reference.get("rom_sha1") != emulator.get("rom_sha1"):
        raise ValueError("mismatched trace provenance")
    if emulator.get("pins", {}).get("libretro/mupen64plus-libretro-nx") != COMMIT:
        raise ValueError("O2 trace was recorded with a different emulator commit")
    labeled = [row for row in o2_records if "checkpoint" in row]
    actual = {row["checkpoint"]: row for row in labeled}
    checkpoints = [row for row in o1_records if "checkpoint" in row]
    if not checkpoints:
        raise ValueError("O1 trace has no checkpoints")
    labels = {row["checkpoint"] for row in checkpoints}
    if len(actual) != len(labeled) or actual.keys() - labels:
        raise ValueError("O2 trace has duplicate or unexpected checkpoint labels")
    for checkpoint in checkpoints:
        label = checkpoint["checkpoint"]
        if label not in actual:
            print(f"BOTCHED-ROUTE: missing O2 checkpoint '{label}'")
            return 1
        expected_fields = checkpoint["fields"]
        observation = actual[label]
        observed_fields = observation["fields"]
        for name in STAGES[label]:
            if expected_fields[name] != observed_fields.get(name):
                print(f"BOTCHED-ROUTE: '{label}' at O2 step {observation['frame']}: "
                      f"{name}={observed_fields.get(name)!r}; O1 stage has {expected_fields[name]!r}")
                return 1
        if observed_fields.keys() != expected_fields.keys():
            raise ValueError(f"'{label}' has mismatched field coverage")
        result = compare_traces.compare_semantic(emulator, [observation], [checkpoint])
        if result:
            print(f"DIVERGENCE: O2 step {observation['frame']}, O1 VI {checkpoint['frame']}: {result}")
            missing = [row["checkpoint"] for row in checkpoints if row["checkpoint"] not in actual]
            if missing:
                print(f"BOTCHED-ROUTE: O2 did not record {', '.join(missing)}")
            return 1
    print(f"EQUAL: {len(checkpoints)} checkpoint(s) compared (semantic)")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--o1", type=Path, default=ROOT / "oracle/fixtures/o1")
    parser.add_argument("--o2", type=Path, default=ROOT / "oracle/fixtures/o2")
    args = parser.parse_args()
    status = 0
    for route in ("boot_to_title", "new_game_day1"):
        print(f"G4 {route}", flush=True)
        try:
            status = max(status, compare_route(route, args.o1, args.o2))
        except (OSError, ValueError, KeyError, compare_traces.TraceError) as error:
            print(f"MISSING-EVIDENCE: {error}")
            status = 2
    return status


if __name__ == "__main__":
    sys.exit(main())
