# ADR-0002: Renderer on Horizon OS

- Status: **Proposed — decided at the end of milestone M3** (see [ROADMAP.md](../ROADMAP.md#m3--renderer-spike-and-decision))
- Date: 2026-12-28

## Context

Upstream renders with [RT64](https://github.com/rt64/rt64) (pinned fork
`SrBananaMan/rt64@422bbb1`, branch `color-interp`) through its RHI layer, which targets
D3D12, Vulkan 1.2 and Metal. The upstream UI (`RecompFrontend` / RmlUi) also renders through
RT64. Horizon OS has no official Vulkan driver for homebrew. ultramodern exposes a
`RendererContext` abstraction (`ultramodern/include/ultramodern/renderer_context.hpp`), so the
renderer is swappable.

Prior art on Switch:

| Project | Renderer | Notes |
|---|---|---|
| DK64Recomp-NX | GLideN64 / OpenGL (Mesa on libnx) | GLideN64 is **GPL-2.0-only** → flagged incompatible with the GPL-3.0 combined binary |
| BM64Switch | libultraship Fast3D / OpenGL + ImGui | UI replaced with ImGui |
| gow-collection-nx (Vita recomp) | deko3d **and** Vulkan via NVK on libnx | Demonstrates NVK-on-Horizon is usable in homebrew |

## Options

| Option | Upstream diff | UI impact | Perf risk on TX1 | Licence risk | Fidelity |
|---|---|---|---|---|---|
| A. RT64 unchanged over NVK (Vulkan on libnx) | Minimal | None (RmlUi keeps working) | High (ubershaders, NVK maturity) | Low (MIT) | Best (same renderer as oracle) |
| B. RT64 with a new deko3d RHI backend | Medium (new backend, shader cross-compile SPIR-V→DKSH) | None | Medium | Low | Best |
| C. libultraship Fast3D / OpenGL | Large | UI must be replaced | Low | Check (libultraship licence) | Lower; no RT64 enhancements |
| D. GLideN64 / OpenGL | Large | UI must be replaced | Low | **Blocked** (GPL-2.0-only) | Medium |

## Decision criteria (measured in M3, not guessed)

1. Title screen + farm (day 1, sunny, outdoor) + an indoor scene render with render-parity score
   ≥ the G5 thresholds against the RT64 PC reference.
2. ≥ 30 distinct game frames/s sustained in handheld on stock clocks for HM64's native rate
   (report sim rate, distinct frames and presents separately — see QUALITY_GATES G7).
3. Memory: fits in title-override mode with ≥ 64 MiB headroom.
4. Licence: combined binary passes the G0 licence audit.
5. Maintenance: size of the patch queue against upstream.

Default ordering for evaluation: **A → B → C**. D is excluded on licence grounds.

## Decision

_Pending M3 measurements._
