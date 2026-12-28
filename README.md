# Harvest Moon 64: Recompiled — Nintendo Switch port

An unofficial Nintendo Switch homebrew port (`.nro`) of
[Harvest Moon 64: Recompiled](https://github.com/HarvestMoon64Recomp/HarvestMoon64Recomp), the
[N64: Recompiled](https://github.com/N64Recomp/N64Recomp) static recompilation of Harvest Moon 64.

> [!IMPORTANT]
> **This repository does not and will never contain game assets, ROMs, generated game code or
> proprietary SDK material.** You need your own legally obtained copy of the North American
> Harvest Moon 64 ROM to build and to play.

## Status

Pre-alpha. The project is being bootstrapped. See [docs/ROADMAP.md](docs/ROADMAP.md) for the
milestones and their exit criteria. Nothing is playable yet.

## What this project is (and is not)

- **It is a platform port.** The game logic was already lifted mechanically from MIPS to C by
  N64Recomp upstream. We port the *runtime around it* (OS layer, threads, timing, renderer, audio,
  input, saves, UI) to Horizon OS / libnx.
- **It is not a rewrite.** Nobody (human or AI) rewrites game logic, physics, AI, scripts or data
  tables by hand. See [docs/ANTI_DRIFT.md](docs/ANTI_DRIFT.md).
- **Correctness is proven by an oracle, not by eye.** Every claim of "it works" is checked against
  the upstream PC build and a reference emulator running the same deterministic input routes.
  See [docs/ORACLE.md](docs/ORACLE.md) and [docs/QUALITY_GATES.md](docs/QUALITY_GATES.md).

## Repository layout

| Path | Purpose |
|---|---|
| [AGENTS.md](AGENTS.md) | Hard rules for AI coding agents (and humans) working in this repo |
| [docs/](docs/) | Roadmap, architecture, oracle, gates, anti-drift rules, ADRs, divergence ledger |
| [manifests/](manifests/) | Pinned ROM identity and pinned upstream/toolchain revisions |
| [oracle/](oracle/) | Deterministic input routes, trace schema and (hash-only) golden fixtures |
| [tools/](tools/) | Audit linters, ROM verification, trace comparison, the `check.py` gate runner |
| [platform/switch/](platform/switch/) | The Switch platform layer (libnx) |
| [patches/](patches/) | Ordered patch queue applied on top of pinned upstream submodules |
| [external/](external/) | Pinned upstream submodules (never edited in place) |

## Running the checks

```sh
python tools/check.py          # all gates available at the current milestone
python tools/check.py --list   # show every gate and whether it is active
```

## Licence

GPL-3.0, the same as upstream. See [LICENSE](LICENSE). Every third-party component keeps its own
licence; the combined-binary licence audit is part of gate G0 (see
[docs/QUALITY_GATES.md](docs/QUALITY_GATES.md)).

## Credits

All game recompilation work belongs to the
[HarvestMoon64Recomp](https://github.com/HarvestMoon64Recomp/HarvestMoon64Recomp) team,
[N64Recomp / N64ModernRuntime](https://github.com/N64Recomp) by Mr-Wiseguy and contributors,
[RT64](https://github.com/rt64/rt64) by Dario and contributors, and the
[hm64-decomp](https://github.com/harvestwhisperer/hm64-decomp) project. Prior Switch N64Recomp
ports ([DK64Recomp-NX](https://github.com/Trinalord777/DK64Recomp-NX),
[BM64Switch](https://github.com/paulodiasred/BM64Switch),
[MegaMan64Recomp-NX](https://github.com/adumah/MegaMan64Recomp-NX)) and the
[n64recomp-switch-guide](https://github.com/brendongl/n64recomp-switch-guide) are used as prior
art and evidence, never as unattributed donor code.

## AI transparency

This project is developed with AI-agent assistance under the rules in [AGENTS.md](AGENTS.md).
AI use is welcome; unverified claims are not. Do **not** route AI-generated code to upstream
projects whose contribution policies reject it (N64ModernRuntime currently does).
