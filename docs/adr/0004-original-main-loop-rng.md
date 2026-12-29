# ADR-0004 — Original main-loop RNG call

## Context

The ROM's [main loop](../../external/HarvestMoon64Recomp/lib/hm64-decomp/src/mainLoop.c#L106)
calls the game RNG after updating the retrace state. The pinned
[upstream patch](../../external/HarvestMoon64Recomp/patches/main.c#L104) omits
the call.

## Experiment

Restore the original call site in the upstream MIPS patch source. Resolve the
callee through the pinned `rand` symbol in
`HarvestMoon64RecompSyms/hm64.us.syms.toml`. N64Recomp emits that function
as `rand_recomp` to avoid the C library symbol. Apply the same rename
when emitting C calls to reference symbols so the MIPS patch links to the
original game routine.

Replay both M1 routes against the existing O2 fixtures. Also test an aligned
replay by matching the first O1 opening screen state in O2 on
`main_loop_callback`, `cutscene`, and `map`. That state is at O1 VI 1 and O2
step 142. Prepend the resulting 141 neutral steps to the O1 input sequence
for O2, and shift its checkpoints by the same amount. Derive the offset
from the opening state before any route input.

A single startup offset matches title and name entry. The O2 replay then
stays in `MAP_LOAD` on the farm map for 100 additional steps. The captured
RNG state stays constant during that interval. The first `MAIN_GAME` state
of the mayor introduction is O1 VI 3911 and O2 step 4152. Insert 100 neutral
steps after O2 first reports the farm map in `MAP_LOAD` at step 3986.
Shift the remaining inputs and labels accordingly.

## Result

G4 passes with the DL-0002 x86-64 build and the phase-aligned O2 captures.
`boot_to_title` matches at one checkpoint and `new_game_day1` matches at six
checkpoints through the next morning. The comparator uses zero tolerance
for all decoded fields. The aligned O2 captures are in
`oracle/fixtures/o2/rng-candidate/`. The frozen upstream captures remain
available for comparison.

```sh
python tools/oracle/emu/gate.py \
    --o1 oracle/fixtures/o1/rng-candidate \
    --o2 oracle/fixtures/o2/rng-candidate
```

The candidate's x86-64 G3a replays are byte-identical on both routes.
They supply the 555-VI and 6,180-VI O1 fixtures for M1.

The AArch64 Linux build ran in QEMU user mode with the Cortex-A72 CPU
model. The builds used identical N64Recomp patch inputs and produced
identical generated patch source. G3b found zero differences in any
VI record or RDRAM region hash. Both runs are `HOST-ONLY` evidence.

| Route | G3a byte-identical VIs | G3b equal VIs | G4 equal checkpoints |
|---|---:|---:|---:|
| `boot_to_title` | 555 | 555 | 1 |
| `new_game_day1` | 6,180 | 6,180 | 6 |
