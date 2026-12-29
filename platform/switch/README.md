# platform/switch

Nintendo Switch (Horizon OS / libnx) platform layer and host Linux AArch64 `switch-sim` target.

## Implemented modules (M2 — Headless)

| Module | Responsibility |
|---|---|
| `cmake/devkitA64-toolchain.cmake` | CMake toolchain wrapper around `/opt/devkitpro/cmake/Switch.cmake` |
| `cmake/flags.cmake` | Mandatory `-fno-strict-aliasing -ffp-contract=off` and deterministic prefix-map flags |
| `src/threads.{hpp,cpp}` | Horizon OS thread priorities/policies and game thread naming |
| `src/time.{hpp,cpp}` | Non-simulation sleep and diagnostic uptime helpers (never used in simulation) |
| `src/fs.{hpp,cpp}` | `sdmc:/switch/hm64recomp/` layout (`APP_FOLDER_PATH` on `switch-sim`) and atomic writes |
| `src/log.{hpp,cpp}` | File + stderr logging and libnx `__libnx_exception_handler` crash dump with module-relative PC/LR for `aarch64-none-elf-addr2line` |
| `src/null_renderer.{hpp,cpp}` | Null `RendererContext` that consumes and discards DL/RDP tasks without any GPU stack |
| `src/null_audio.{hpp,cpp}` | Null audio sink callbacks (RSP audio tasks still run via `n_aspMain` so audio hashes appear in traces) |
| `src/headless_recomp_api.cpp` | Headless implementations of game `recomp_*` C exports without desktop `RecompFrontend` |
| `src/oracle_device.{hpp,cpp}` | Compiled **only** with `HM64SW_ORACLE=1`: configures on-device SD oracle routes/traces (`sdmc:/switch/hm64recomp/oracle/`) |
| `src/main.cpp` | Entry point for both Switch `.nro` and Linux AArch64 `switch-sim` |

## Build & verification commands

1. Generate recompiled game C/C++ and manifest from the pinned worktree + verified ROM:
   ```bash
   python tools/build/generate_code.py
   ```
2. Build Switch `.nro` + `.elf` (oracle or release):
   ```bash
   python tools/build/build_switch.py --oracle 1
   python tools/build/build_switch.py --oracle 0
   ```
3. Run reproducible `.nro` gate (`G1-repro`):
   ```bash
   python tools/build/repro.py --oracle 0
   ```
4. Build Linux AArch64 `switch-sim` and run `G3a` / `G3b`:
   ```bash
   python tools/build/build_switch_sim.py --oracle 1
   python tools/oracle/run_route.py --all --twice --headless --compare oracle/fixtures/o1/rng-candidate ...
   ```
5. Stage SD card tree for real Switch hardware (`G3c`) and verify returned traces:
   ```bash
   python tools/oracle/stage_switch_sd.py
   python tools/oracle/stage_switch_sd.py --verify boot_to_title <trace.jsonl>
   python tools/oracle/stage_switch_sd.py --verify new_game_day1 <trace.jsonl>
   ```

Any use of a wall clock or host RNG here must carry a `drift-allow: <rule> <reason>` comment;
`check_no_drift.py` rejects it otherwise.
