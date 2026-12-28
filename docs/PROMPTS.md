# Agent prompts per milestone

Short, milestone-scoped prompts. Always prepend: *"Read AGENTS.md, docs/ROADMAP.md (current
milestone only) and docs/DIVERGENCE_LEDGER.md first."*

## M0 — Finish foundation

```text
Complete the remaining M0 items only. Do NOT build the game and do NOT write runtime code.
1. Initialise external/HarvestMoon64Recomp submodules recursively at the pinned commits and
   record every transitive SHA in manifests/upstream-pins.json; make tools/audit/check_pins.py
   verify them recursively.
2. Fill manifests/rom-manifest.json from my local ROM via tools/rom/verify_rom.py --print and
   cross-check against upstream rom_hash (src/main/main.cpp) and a public dat. Cite sources.
3. Write tools/upstream/apply_patches.py (verify pins, git am --3way the queue into
   build/worktree, idempotent, fail on conflict).
4. Write manifests/licenses.json + tools/audit/check_licenses.py for every component that will
   be in the combined binary; flag GPL-2.0-only and unknown licences.
5. Add docker/devkita64.Dockerfile pinned by digest.
Stop when python tools/check.py passes and show me its output.
```

## M1 — Oracle on PC

```text
Milestone M1. Never edit generated code; never hand-write expected values.
1. Build upstream unchanged on Linux x86-64 in Docker from build/worktree.
2. Implement DL-0001 as a patch in patches/N64ModernRuntime/ with a Ledger-Id trailer:
   compile-time HM64SW_ORACLE=1 enables route input (oracle/routes/*.route.json), virtual time
   driven by the VI counter, and one trace line per VI per oracle/schema/trace.schema.json.
3. Create oracle/fields.json mapping each decoded field to a symbol name + source file + commit
   from HarvestMoon64RecompSyms or hm64-decomp. No addresses without a symbol citation.
4. Record boot_to_title and new_game_day1. Prove G3a (two runs identical).
5. Build the same for Linux AArch64 and run compare_traces.py against x86-64. Report the first
   divergence, if any, with frame, field and RDRAM region.
Stop and show me the G3a and G3b outputs.
```

## M2 — Headless on Switch

```text
Milestone M2. No renderer work: implement a null RendererContext that consumes and discards
display lists. Focus strictly on platform/switch (threads, timers, fs, logging, crash log),
the devkitA64 CMake toolchain and the oracle build that reads a route from SD and writes a trace
to SD. Compile game/runtime code with -fno-strict-aliasing -ffp-contract=off.
Gate: compare_traces.py between the device trace and oracle/fixtures/o1 must report
0 divergences. Classify the evidence (REAL-PASS / HOST-ONLY ...). Do not claim success from a
host-only run.
```

## M3 — Renderer spike

```text
Milestone M3, time-boxed spike. Evaluate ADR-0002 option A (RT64 over Vulkan/NVK on libnx)
first. Record for each option: init success, pipelines compiled, title screen drawn, sim
updates/s, distinct frames/s, presents/s, frame-time p95/p99, peak memory, licence of every
added component. Write numbers into ADR-0002. Do not modify game code or upstream patches.
```

## Generic bug-fix prompt

```text
Trace divergence at route <R>, frame <F>, field <X>. Reproduce with compare_traces.py, narrow
with --region-hashes and addr2sym.py, then bisect the patch queue and compiler flags. Fix only
in the runtime/platform layer. If a divergence from upstream is required, add a ledger entry
first. Show the 0-divergence comparison afterwards.
```
