# ADR-0001: Paradigm — Tier 2 static recompilation, platform-port phase

- Status: **Accepted**
- Date: 2026-12-28

## Context

Recompilation/port projects fall into four paradigms (classification from
["Como fazer recomp de jogos com REA?"](https://akitaonrails.com/2026/12/01/como-fazer-recomp-de-jogos-com-rea/)):

| Tier | How game code runs | 1:1 guarantee |
|---|---|---|
| 1. Native loader + hooks | Original code on the host CPU | Native from day 1 |
| 2. Static recompilation (AOT) | Mechanical lifter translates 100% of instructions to C | Near-automatic, validated by lockstep verification |
| 3. Hybrid core in an engine | Lifted C inside an engine plugin | Original feel from day 1 |
| 4. Pure rewrite | Logic rewritten from disassembly | 0% automatic, high LLM drift risk |

Rule: always pick the **lowest tier that meets the goal**.

Harvest Moon 64 is an N64 (MIPS R4300i) title. Upstream
[HarvestMoon64Recomp](https://github.com/HarvestMoon64Recomp/HarvestMoon64Recomp) already lifts
it with N64Recomp and runs it on Windows/Linux/macOS, including ARM64 hosts.

## Decision

- Tier 2. We consume the upstream lift unchanged and port the runtime to Horizon OS (libnx,
  AArch64 Cortex-A57, Tegra X1 GPU).
- Game logic, data and upstream gameplay patches are **frozen inputs**. Our code lives in the
  platform layer, renderer backend, build system and oracle tooling.
- Correctness is defined as **trace equivalence with the upstream PC build** on deterministic
  input routes (see [ORACLE.md](../ORACLE.md)).

## Consequences

- We never need to understand game logic to port it; we need to understand the runtime.
- Every divergence from upstream must be justified in the
  [divergence ledger](../DIVERGENCE_LEDGER.md).
- Tier 3/4 ideas (rewriting parts in another engine) are out of scope permanently.
