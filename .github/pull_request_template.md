## Summary

<!-- What changed and why. One gate-proven change per PR. -->

- Milestone: M?
- Ledger entries added/changed: DL-???? / none

## Proof

- Gate(s) that prove this change:
- Oracle route(s) exercised:
- `python tools/check.py` output:

```text
```

## Evidence classification (hardware/test claims)

| Claim | Label (REAL-PASS / REGRESSION / PRE-EXISTING / MISSING-EVIDENCE / BOTCHED-ROUTE / HOST-ONLY) | Device / config | Artifacts |
|---|---|---|---|

## Checklist

- [ ] No ROM, assets, dumps, saves, keys or generated code added
- [ ] No edits under `external/` (patch queue + `Ledger-Id` only)
- [ ] No hand-written expected values; parity tests load `oracle/fixtures/**`
- [ ] No wall clock / host RNG / float-delta in the simulation path
- [ ] No forbidden compiler flags
- [ ] AI assistance disclosed (tool/model, what was verified):
