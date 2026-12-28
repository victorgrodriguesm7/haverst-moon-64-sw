# Patch queue

Ordered patches applied on top of pinned upstream submodules (ADR-0003).

```
patches/
  HarvestMoon64Recomp/0001-....patch
  N64ModernRuntime/0001-oracle-mode.patch
  rt64/0001-....patch
```

Rules (enforced by `tools/audit/check_no_drift.py`):

- `git format-patch` format, numbered, one logical change each.
- Every patch contains a `Ledger-Id: DL-NNNN` trailer that exists in
  [docs/DIVERGENCE_LEDGER.md](../docs/DIVERGENCE_LEDGER.md).
- Patches never touch generated code (`RecompiledFuncs/`, `RecompiledPatches/`, `generated/`).
- Patches never add forbidden compiler flags.

Run `python tools/upstream/apply_patches.py` after recursively initialising submodules.
Use the submodule directory name for `<component>`. To disambiguate repeated names,
use its path relative to `external/HarvestMoon64Recomp` under `patches/`.
Patch numbers must be unique within a component and determine application order.

The tool prepares the disposable `build/worktree` tree from local pinned checkouts.
An unchanged queue reuses a clean result. A changed queue prepares a fresh tree before
replacing the old one. Keep local work outside this directory. Any patch conflict leaves
the previous tree in place and returns an error.
