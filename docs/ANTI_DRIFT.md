# Anti-drift techniques

"Drift" = the port's behaviour silently departing from the original game or from upstream, usually
because someone (often an LLM) filled a gap with a plausible guess. These are the failure modes
observed in AI-assisted reverse-engineering projects and the mechanical counter-measure for each.

## Failure modes → counter-measures

| # | Failure mode | Counter-measure in this repo | Enforced by |
|---|---|---|---|
| 1 | **Rewriting logic** instead of preserving it | Tier 2 only; game logic is a frozen input | ADR-0001, AGENTS.md §1.1, review |
| 2 | **Prose compression**: summarising code into markdown, then coding from the summary | Docs cite locations (symbol / file:line / commit), not semantics; machine facts live in JSON with citations | AGENTS.md §1.6, `fields.json` citation check |
| 3 | **Provenance theatre**: `@addr` comments over invented code | No hand-written game logic exists to annotate; every field decoder cites a symbol source | `check_no_drift.py` (field citations) |
| 4 | **Tautological tests** | Parity tests must load an `oracle/fixtures/**` file | `check_no_drift.py` (`parity-test-without-fixture`) |
| 5 | **Truncated work** ("ported the first 50 lines") | Generated-code completeness: the function/section manifest from N64Recomp must match the PC build 1:1 | `tools/audit/check_generated_manifest.py` (M2) |
| 6 | **Hand-edited generated code** | Generated dirs are git-ignored and rebuilt; patching only via the queue | `check_repo_hygiene.py`, `check_no_drift.py` |
| 7 | **Silent fork drift** from upstream | Pinned submodules + patch queue + divergence ledger with IDs | `check_pins.py`, `check_no_drift.py` (`patch-without-ledger`) |
| 8 | **Host clock / host RNG / float-delta** in simulation | Virtual time in oracle mode; banned APIs in sim-path code | `check_no_drift.py` (`wall-clock`, `host-rng`) |
| 9 | **Compiler semantic changes** (FMA contraction, strict aliasing, fast-math) | Mandatory/forbidden flags | `check_no_drift.py` (`forbidden-flag`), G3 lockstep |
| 10 | **"Works on my Switch"** | Evidence classification + O3 hardware lockstep | QUALITY_GATES, PR template |
| 11 | **Scope creep** into later milestones while earlier gates are red | Milestone-gated work; `tools/gates.json` declares current milestone | AGENTS.md §2, review |
| 12 | **Enhancements that leak into gameplay** (e.g. high-FPS changing timers) | A/B flag; OFF must be trace-identical to upstream; ON must keep the sim trace identical too (render-only) | G3b run with flags ON and OFF |

## Compiler discipline

GCC on AArch64 defaults to `-ffp-contract=fast` outside strict ISO mode, fusing `a*b+c` into an
FMA with a single rounding. x86-64 upstream builds generally do not fuse. MIPS R4300i `mul.s`
followed by `add.s` rounds twice. Therefore, for all generated code, patches and the runtime:

- Required: `-ffp-contract=off -fno-strict-aliasing`
- Forbidden: `-ffast-math`, `-Ofast`, `-funsafe-math-optimizations`, `-ffp-contract=fast`,
  `-fassociative-math`, `-freciprocal-math`
- Any change to optimisation flags requires a G3b + G3c run.

## Divergence ledger

Every intentional difference from upstream (code or behaviour) gets an entry in
[DIVERGENCE_LEDGER.md](DIVERGENCE_LEDGER.md) **before** the patch is written: id, component,
reason, expected trace impact (normally "none"), the gate that proves it, and the upstream status.

## Agent session hygiene

- Start each agent session by reading `AGENTS.md`, the current milestone in `ROADMAP.md` and the
  ledger. Do not rely on chat memory for project facts.
- Short, milestone-scoped prompts (see [PROMPTS.md](PROMPTS.md)); one gate-proven change per PR.
- When an agent reports "done", the reviewer checks the gate output, not the narrative.
