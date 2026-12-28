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
