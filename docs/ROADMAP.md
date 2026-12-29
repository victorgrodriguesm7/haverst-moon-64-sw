# Roadmap

Each milestone is small enough to finish, has explicit scope, and ends at **gates**, not at a
feeling. Work for milestone N+1 does not start until milestone N's exit gates are green (the
current milestone is declared in [tools/gates.json](../tools/gates.json)).

```mermaid
flowchart LR
  M0["M0 Foundation and pinning"] --> M1["M1 Oracle on PC"]
  M1 --> M2["M2 Headless game on Switch"]
  M2 --> M3["M3 Renderer spike and decision"]
  M3 --> M4["M4 Graphics bring-up"]
  M2 --> M5["M5 Audio, input, saves"]
  M4 --> M6["M6 Frontend and UX"]
  M5 --> M6
  M6 --> M7["M7 Performance and stability"]
  M7 --> M8["M8 Public alpha"]
  M8 --> M9["M9 Enhancements and mods"]
```

The key idea: **prove the game logic runs bit-exact on the Switch (M2) before drawing a single
pixel.** Graphics are the highest-risk area, so they are isolated behind a decision milestone (M3).

---

## M0 — Foundation and pinning

**Goal:** a repository where drift is mechanically hard from the first commit.

Scope:
- Repo skeleton, AGENTS.md, ADRs 0001–0003, gates, ledger, PR/issue templates. ✅
- `external/HarvestMoon64Recomp` pinned; all 38 transitive pins recorded in `manifests/upstream-pins.json`. ✅
- `manifests/rom-manifest.json`: SHA-1/SHA-256/MD5/size of the supported NA ROM (`.z64`), cross-checked
  against upstream's `rom_hash` (`XXH3-64`) and No-Intro dat. ✅
- `tools/rom/verify_rom.py` (byte-order detection + hash check). ✅
- `tools/upstream/apply_patches.py` (verify pins, apply queue into `build/worktree`). ✅
- `tools/audit/check_licenses.py` + `manifests/licenses.json` for every component in the combined binary (`RecompFrontend` excluded as `desktop-only`). ✅
- `docker/devkita64.Dockerfile` pinned by digest (devkitA64, libnx, portlibs). ✅
- CI running G0, G0-licenses, G1 (pins), G2. ✅

Out of scope: any build of the game.

**Exit gates:** G0, G1 (pins), G2 green in CI.

---

## M1 — Oracle on PC

**Goal:** golden traces exist and are proven deterministic, using only upstream.

Scope:
- Build upstream unchanged on Linux x86-64 (Docker) from the pinned commit. Record build hashes. ✅
- DL-0001: oracle mode patch for ultramodern (route input, virtual time, per-VI trace dump). ✅
- `oracle/fields.json` with symbol-cited decoded fields (time, day, season, weather, money,
  map, player x/y/z, stamina, RNG state). ✅
- `tools/oracle/run_route.py`, `tools/oracle/emu/record.py`, `tools/oracle/addr2sym.py`; routes `boot_to_title`, `new_game_day1`. ✅
- O2: pinned libretro emulator harness (`tools/oracle/emu/`) emitting the same trace schema with
  semantic fields at checkpoints. ✅
- Also build upstream for **Linux AArch64** and compare against x86-64 (first early warning for
  FMA/compiler issues before any Switch work). ✅

**Exit gates:** G3a on both routes; G3b upstream x86-64 vs upstream AArch64 = 0 divergences (or
each divergence root-caused and ledgered); G4 upstream vs emulator checkpoints match.

**Status:** Complete for DL-0002. G3a, G3b, and G4 passed on both M1 routes.
[ADR-0004](adr/0004-original-main-loop-rng.md) records the host evidence.

---

## M2 — Headless game on Switch

**Goal:** the recompiled game logic runs on real Switch hardware, bit-exact with the PC oracle,
with **no renderer** (null `RendererContext`, DL/RDP tasks consumed and discarded).

Scope:
- CMake toolchain for devkitA64; `platform/switch/` layer: threads (priorities/cores/stacks),
  mutex/condvar, timers, filesystem (`sdmc:/switch/hm64recomp/`), logging, crash log with ELF. ✅
- Null renderer + null audio sink (audio tasks still run so their hashes appear in the trace). ✅
- Oracle build on device reads a route from SD, writes the trace to SD (`HM64SW_ORACLE=1` gated). ✅
- `check_generated_manifest.py`: generated function/section list identical to the PC build. ✅
- Reproducible NRO build (`tools/build/repro.py`, `G1-repro`). ✅
- Host build of the same platform layer configuration (Linux AArch64 "switch-sim") for CI (`G3a`/`G3b` `HOST-ONLY`). ✅

**Exit gates:** G1 (repro), G3b (switch-sim vs O1), **G3c on real hardware for `boot_to_title`
and `new_game_day1`**, evidence `REAL-PASS`.

**Status:** Complete (`REAL-PASS`). All M2 gates passed: `G0`, `G0-licenses`, `G1-pins`,
`G1-repro` (byte-identical release `.nro` SHA-256 `09a08f65f8adc9d4220cad06c021befb9d350a97da161cafec081c0bfe9cb291`),
`G2`, `G3a`/`G3b`/`G4` on AArch64 `switch-sim` (`HOST-ONLY`), and **`G3c` on physical Nintendo Switch hardware**
(`hm64recomp_oracle.nro` SHA-256 `6baf3f208ec571a02398772ce24b990ced4720b179e79b17763d96200e16356e`):
0 divergences on `boot_to_title` (555 VIs, trace SHA-256 `299df368c8092fc31d44bfab618eb04d3df51fa21f2a365572d6f096a50bcca4`)
and `new_game_day1` (6,180 VIs, trace SHA-256 `157efd771ebef5cb90bb94e17f45259a57622425d7249c73a034ab5ed7825a8d`),
bit-exact across all 8 MiB of RDRAM vs `switch-sim` and all 29/32 non-FB RDRAM regions, decoded fields,
and RSP audio hashes vs PC O1. Cleared to begin M3.

---

## M3 — Renderer spike and decision

**Goal:** choose the renderer with measurements (see [ADR-0002](adr/0002-renderer.md)).

Scope (time-boxed, prototypes may be thrown away):
- Option A: RT64 over Vulkan/NVK on libnx — does it initialise, compile pipelines, draw the title?
- Option B (if A fails/slow): estimate + minimal deko3d RHI backend for RT64 (clear + one pipeline).
- Option C (fallback): Fast3D/OpenGL prototype.
- Measure on hardware: frame rate (sim/distinct/presents), memory, shader compile stalls.

**Exit gates:** ADR-0002 accepted with numbers; G0 licence audit of the chosen stack.

---

## M4 — Graphics bring-up

**Goal:** the game renders correctly on Switch.

Scope: integrate the chosen renderer; handheld 720p / docked 1080p output; native aspect ratio
first; shader cache on SD; reference frames for R1 at route checkpoints; `render_diff.py`.

**Exit gates:** G5 on all checkpoints of `boot_to_title`, `new_game_day1`, `farm_tools`,
`town_walk`; G3b/G3c still 0 divergences with the renderer active (rendering must not perturb sim).

---

## M5 — Audio, input, saves

**Goal:** a complete play session is possible.

Scope:
- Audio out (audren/audout or SDL2), resampling, latency control; A1 hashes before resampling.
- Input: HID/SDL2 for Joy-Con (attached, detached pair), Pro Controller; default N64 mapping;
  rumble if the game uses it.
- Saves on SD with atomic write (temp + rename + fsync) in the upstream save format.
- Routes `save_load`, `season_skip`.

**Exit gates:** G6; G3b/G3c on the new routes; save round-trip PC ↔ Switch (`REAL-PASS`).

---

## M6 — Frontend and UX

**Goal:** a non-technical user can install and play.

Scope: ROM discovery on SD (`.z64/.n64/.v64`, verify + normalise), first-run flow, config menu
usable with controller only (upstream RecompFrontend if the renderer allows, otherwise a minimal
replacement), button prompts for Switch, error screens (ROM missing/wrong, memory mode), log files.

**Exit gates:** fresh-SD install test on two consoles (`REAL-PASS`); G0–G6 still green.

---

## M7 — Performance and stability

**Goal:** release-quality on hardware.

Scope: profiling, thread/core placement, shader cache warm-up, memory budget
(`__nx_nv_transfermem_size` and heap tuned by measurement), suspend/resume, `festival` and
`soak_2h` routes.

**Exit gates:** G7 checklist complete with evidence.

---

## M8 — Public alpha

Scope: release workflow (NRO + ELF + hashes + build record), install docs, known issues, issue
templates for crash reports, licence notices bundled, versioning.

**Exit gates:** G8.

---

## M9 — Enhancements and mods (post-alpha, each behind A/B flags)

Candidates (each needs its own ADR and must keep G3b identical with the flag **on** for sim state):
widescreen (upstream patches), high frame rate via interpolation (RT64 only), texture packs,
N64Recomp mods (requires a JIT/code-memory strategy on Horizon or pre-compiled mods),
touchscreen menus, Portuguese/other UI translations (frontend only).
