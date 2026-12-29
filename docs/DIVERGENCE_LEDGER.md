# Divergence ledger

Every intentional divergence from upstream code or behaviour. An entry is created **before** the
corresponding patch. Patches reference entries with a `Ledger-Id: DL-NNNN` trailer.

Columns:
- **Trace impact**: expected effect on O1 traces. Anything other than `none` needs an ADR.
- **Proof**: the gate/route that demonstrates the claim.
- **Upstream**: `n/a` (Switch-only), `candidate`, `offered <link>`, `merged <link>`.

| Id | Component | Summary | Reason | Trace impact | Proof | Upstream |
|---|---|---|---|---|---|---|
| DL-0001 | N64ModernRuntime (ultramodern) | Oracle mode: route input injection, virtual time, per-VI trace dump, compiled only with `HM64SW_ORACLE=1` | Needed for O1/O3 | none (flag off); deterministic (flag on) | G3a | n/a |
| DL-0002 | HarvestMoon64Recomp, N64Recomp | Restore the original main-loop call to the recompiled RNG routine | Investigate G4 title divergence | changes `sRandNext`, see [ADR-0004](adr/0004-original-main-loop-rng.md) | G4 on both M1 routes | candidate |
| DL-0003 | N64ModernRuntime | Add Nintendo Switch (`__SWITCH__` / libnx) portability: `WindowHandle`, thread name/priority, 32 MiB RDRAM allocation, `_Exit`, and optional non-JIT/non-dlopen mod stub (`HM64SW_DISABLE_LIVE_RECOMP`) | Needed for M2 headless Switch `.nro` build on Horizon OS | none | G3b (switch-sim), G3c (Switch) | n/a |
