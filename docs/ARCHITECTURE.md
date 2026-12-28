# Architecture

```mermaid
flowchart TD
  ROM["User ROM (not in repo)"] --> N64R["N64Recomp / RSPRecomp (build time)"]
  N64R --> GEN["Generated C: RecompiledFuncs, RecompiledPatches, rsp (git-ignored)"]
  GEN --> LIBRECOMP["librecomp (overlays, PI, saves, mods)"]
  LIBRECOMP --> ULTRA["ultramodern (libultra reimplementation: threads, VI, timers, audio, input)"]
  ULTRA --> RCTX["RendererContext interface"]
  RCTX --> RENDER["Renderer backend (ADR-0002)"]
  ULTRA --> PLAT["platform/switch (libnx: threads, fs, time, HID, audio out, applet)"]
  ULTRA --> ORACLE["Oracle mode (HM64SW_ORACLE=1 only): route input, virtual time, trace dump"]
  FRONT["Frontend / UI"] --> RENDER
  PLAT --> HOS["Horizon OS"]
  RENDER --> GPU["Tegra X1 GPU"]
```

## Ownership

| Layer | Source | Who changes it | How |
|---|---|---|---|
| Game code (generated) | N64Recomp output from the user ROM | Nobody | Regenerated |
| Gameplay patches (`patches/*.c` upstream) | Upstream | Upstream only | Pin bump |
| librecomp / ultramodern | Upstream forks (pinned) | Us, minimally | Patch queue + ledger |
| Renderer | RT64 or alternative (ADR-0002) | Us | Patch queue or new backend dir |
| Platform layer | `platform/switch/` | Us | Normal code review |
| Oracle tooling | `tools/oracle/`, DL-0001 | Us | Normal code review |

## Switch constraints to design for

- 3 CPU cores available to applications (Cortex-A57 @ 1020 MHz stock); thread priorities and core
  affinity must be explicit.
- Memory: Homebrew Menu applet mode is too small for comparable ports; title-override (or a
  forwarder/NSP) is expected. Measure, don't assume.
- No official Vulkan on Horizon homebrew; options are deko3d, Mesa (OpenGL/NVK) on libnx.
- `__nx_nv_transfermem_size` defaults to 8 MiB; texture-heavy renderers have needed more
  (see n64recomp-switch-guide §4). Tune by measurement.
- No dynamic library loading; JIT requires libnx code-memory APIs (affects the mod system).
- SD card I/O is slow; saves must be atomic.

## Build pipeline (target)

1. `tools/rom/verify_rom.py <rom>` → normalised `.z64` in `build/rom/`.
2. `tools/upstream/apply_patches.py` → `build/worktree/` (pinned upstream + queue).
3. Host N64Recomp/RSPRecomp (from the pinned runtime) → generated C in `build/worktree/`.
4. Docker devkitA64 (pinned digest) → CMake with `platform/switch/` toolchain → `.elf` → `.nro`.
5. Build record JSON (pins, flags, hashes) next to the artifact.
