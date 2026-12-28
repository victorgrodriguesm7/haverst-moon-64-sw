# ADR-0003: Upstream integration — pinned submodules + ordered patch queue

- Status: **Accepted**
- Date: 2026-12-28

## Context

Upstream (`HarvestMoon64Recomp`) is active and itself depends on forks of N64ModernRuntime,
RT64 and RecompFrontend. A long-lived hand-edited fork drifts silently: nobody can tell later
which changes were Switch-specific, which were bug fixes and which were accidental.

## Decision

1. `external/HarvestMoon64Recomp` is a git submodule pinned to an exact commit recorded in
   [manifests/upstream-pins.json](../../manifests/upstream-pins.json). Its own submodules are
   pinned transitively and recorded there too.
2. `external/` is **never edited in place**. Changes live in [patches/](../../patches/) as an
   ordered queue (`patches/<component>/NNNN-short-name.patch`, `git format-patch` format).
3. Every patch has a `Ledger-Id: DL-NNNN` trailer that must exist in
   [DIVERGENCE_LEDGER.md](../DIVERGENCE_LEDGER.md). `tools/audit/check_no_drift.py` enforces it.
4. `tools/upstream/apply_patches.py` (M0 deliverable) verifies every pinned SHA, then applies the
   queue with `git am --3way` into a disposable worktree under `build/`. It is idempotent and
   fails loudly on any conflict.
5. New Switch-only code that does not need to modify upstream lives in
   [platform/switch/](../../platform/switch/) and is linked in by our own CMake toolchain layer.
6. Upstream bumps are a dedicated PR: bump pins → rerun the full oracle on PC → re-record golden
   fixtures only if the *upstream* PC build changed behaviour → rebase the queue.

## Alternatives considered

- **Fork every repo with a `switch` branch** (DK64Recomp-NX style): simpler day 1, but
  divergence becomes invisible and rebases are manual. Rejected.
- **Vendor copies**: loses history and attribution. Rejected.

## Consequences

- The patch queue size is a tracked metric (smaller is better).
- Bug fixes that are not Switch-specific should be offered upstream — **only by a human author
  and only where the upstream contribution policy allows it** (N64ModernRuntime currently rejects
  AI-generated contributions).
