# AGENTS.md — rules for AI agents and humans

This file is binding for every contributor, human or AI. If a task conflicts with a rule here,
stop and ask; do not "work around" it.

## 0. Paradigm (do not re-decide)

This is a **Tier 2 static recompilation project in its platform-port phase**
(see [docs/adr/0001-paradigm.md](docs/adr/0001-paradigm.md)). The MIPS → C lift is done
mechanically by N64Recomp. Our job is the *runtime around the generated code* on Horizon/libnx.

## 1. Hard prohibitions

1. **Never hand-write or hand-edit game logic.** No re-implementing physics, AI, schedules,
   events, RNG, data tables or text in C/C++/anything. Game behaviour comes only from
   N64Recomp output + upstream `patches/*.c`.
2. **Never edit generated code** (`RecompiledFuncs/`, `RecompiledPatches/`, `rsp/*.cpp`, anything
   under a `generated/` folder). Fix the generator input, the runtime, or a patch instead.
3. **Never edit `external/` in place.** All upstream changes go through the ordered patch queue in
   [patches/](patches/), each patch carrying a `Ledger-Id:` trailer that exists in
   [docs/DIVERGENCE_LEDGER.md](docs/DIVERGENCE_LEDGER.md).
4. **Never commit ROMs, decompressed ROMs, extracted assets, RAM dumps, framebuffers, audio
   captures, save files, keys or SDK material.** Golden fixtures store *hashes and decoded scalar
   fields only*. `tools/audit/check_repo_hygiene.py` enforces this.
5. **Never write tautological tests.** A parity test's expected values must come from an oracle
   fixture (`oracle/fixtures/**`) recorded from the upstream PC build or the reference emulator.
   A test that compares code to constants the same author invented is rejected.
6. **Never compress machine semantics into prose and then code from the prose.** Docs may
   describe *where* something is (symbol, address, file:line, commit); the source of truth is
   the binary, the decomp symbols and the generated code.
7. **No wall clock, host RNG or float-delta in the simulation path.** Game time advances only by
   emulated VI/count semantics provided by ultramodern. Enhancements (interpolation, widescreen)
   must be render-side and behind an A/B flag whose OFF state is trace-identical to upstream.
8. **No unsafe compiler flags.** Forbidden: `-ffast-math`, `-Ofast`, `-funsafe-math-optimizations`,
   `-ffp-contract=fast` (GCC's AArch64 default!). Required on game/runtime code:
   `-fno-strict-aliasing -ffp-contract=off`. See [docs/ANTI_DRIFT.md](docs/ANTI_DRIFT.md#compiler-discipline).
9. **No debug services in release builds.** Input injection, RAM readers, trace dumpers and
   remote control are compile-time gated (`HM64SW_ORACLE=1`) and absent from release artifacts.
10. **No unverified hardware claims.** "Works on Switch" requires evidence classified per
    [docs/QUALITY_GATES.md](docs/QUALITY_GATES.md#evidence-classification).

## 2. Required workflow for every task

1. Identify the milestone in [docs/ROADMAP.md](docs/ROADMAP.md). Do not start work belonging to a
   later milestone unless the current milestone's exit gates are green.
2. Before coding, state which gate(s) will prove the change and which oracle route exercises it.
3. If the change diverges from upstream behaviour or code, add a ledger entry first.
4. Run `python tools/check.py` locally. It must pass before you claim completion.
5. In the PR, fill the gate checklist and classify every piece of evidence.

## 3. Where AI is expected to be productive

- Platform layer: libnx services, threads, timing, filesystem, audio out, HID input, applet events.
- Renderer backend work (RHI / graphics API adaptation), shader pipeline tooling.
- Build system, Docker toolchain, reproducibility.
- Oracle tooling: replay injection, trace dumpers, comparators, CI.
- Idempotent, byte-verified patch tooling.

## 4. Stop conditions — stop and report instead of improvising

- A trace diverges and you cannot explain the first divergent frame/field.
- A fix would require touching generated code or game logic.
- A licence of a new dependency is unknown or GPL-3.0-incompatible.
- You are about to write an expected value that did not come from an oracle.
- Hardware evidence is missing for a hardware-dependent claim.

## 5. Language

English for code, comments, docs, commits and issues.
