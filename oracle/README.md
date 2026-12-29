# Oracle data

See [docs/ORACLE.md](../docs/ORACLE.md).

| Path | Contents | Committed? |
|---|---|---|
| `schema/` | Trace JSON schema | yes |
| `routes/` | Deterministic input routes (`*.route.json`) | yes (recorded in M1) |
| `fields.json` | Decoded field → symbol citation map | yes (M1) |
| `fixtures/o1/`, `fixtures/o2/` | Golden traces: **hashes and scalar fields only** | yes |
| `cache/` | Full-fidelity local artifacts (RAM, frames, audio) derived from your ROM | **never** (git-ignored) |

## Route format (`*.route.json`)

```json
{
  "id": "boot_to_title",
  "description": "Cold boot to title screen, no input",
  "start": { "save": "fresh", "config": "default" },
  "input_encoding": "n64-cont-pad: buttons u16, stick_x i8, stick_y i8 per VI",
  "runs": [ { "frames": 900, "buttons": "0x0000", "stick": [0, 0] } ],
  "checkpoints": [ { "frame": 900, "label": "title" } ]
}
```

`runs` is run-length encoded. Routes are recorded, not hand-tuned, and frozen once fixtures exist.

## O1 replay

Build with `-DHM64SW_ORACLE=1` from the prepared upstream tree. Keep
`-fno-strict-aliasing -ffp-contract=off` in both the C and C++ flags. The
[Linux Dockerfile](../docker/linux-oracle.Dockerfile) supplies the desktop build
dependencies and Xvfb for the replay.

```sh
python tools/oracle/run_route.py --all --twice --container hm64-x86 \
    --binary /opt/hm64/build/HarvestMoon64Recompiled --workdir /opt/hm64
python tools/oracle/run_route.py --all --compare oracle/fixtures/o1/rng-candidate --container hm64-arm64 \
    --binary /opt/hm64/build/HarvestMoon64Recompiled --workdir /opt/hm64
```

The runner uses a fresh temporary configuration and save directory for each
replay. It resolves decoded fields from the pinned Git sources and hashes the
executable into the header. Route frame 1 is the first guest VI, and each trace
record reflects the work completed before the following VI. Region names give
inclusive byte offsets in the 8 MiB RDRAM image. O1 fixtures can use
`.trace.jsonl.gz` for long routes.

The M1 gates use the DL-0002 fixtures under `fixtures/o1/rng-candidate/`
and `fixtures/o2/rng-candidate/`. The top-level O1 and O2 fixtures record
the earlier upstream comparison.

If a container run terminates early, any available records are saved to a
`.trace.partial.jsonl` file for diagnosis. The strict comparator reports the
first missing VI when the captured prefix matches.

### AArch64 replay on x86-64

For an x86-64 Docker host, the runner can invoke `qemu-aarch64` from the
`qemu-user` package explicitly. Mount the AArch64 Linux sysroot with its
Lavapipe driver inside the container and point the runner at the AArch64 ELF.

```sh
python tools/oracle/run_route.py --all --compare oracle/fixtures/o1/rng-candidate \
    --container hm64-cross --qemu-sysroot /opt/arm64-sysroot \
    --binary /opt/hm64/build/HarvestMoon64Recompiled --workdir /opt/hm64 \
    --timeout 9000
```

The explicit runner uses QEMU's `cortex-a72` CPU model and Lavapipe with
immediate presentation. The Docker Desktop emulator previously stalled in
Lavapipe while RT64 waited for its first raster pipeline. The trace header
records the explicit emulator version and CPU model. Native AArch64 replay
uses the standard command above.

## O2 replay and G4

O2 runs the verified original ROM in Mupen64Plus-Next via Libretro. The
[pinned source](https://github.com/libretro/mupen64plus-libretro-nx/tree/8623e490a8773fcb6c10f424cebbdb0ac44e88ea)
uses the cached interpreter, Angrylion and CXD4. In the Linux x86-64 oracle
container, install `nasm` and `libgl-dev` alongside the usual build
dependencies. Check out the pinned source and pass its path to
`bash tools/oracle/emu/build_core.sh`.

From the host, with the checkout mounted at `/repo` and the core built in the
container, record one route as follows. O2 traces store only checkpoint
scalars and provenance by default. `--all-frames` also records intermediate
scalar observations for diagnosis.

```sh
python tools/oracle/emu/record.py --container hm64-m1-x86 \
    --core /m1/o2-core/mupen64plus_next_libretro.so \
    --route /repo/oracle/routes/o2/boot_to_title.route.json \
    --rom /repo/roms/hm64.us.z64 --output /tmp/boot_to_title.trace.jsonl
docker cp hm64-m1-x86:/tmp/boot_to_title.trace.jsonl oracle/fixtures/o2/
python tools/check.py --gate G4
```

O2 uses Libretro step counts. G4 aligns observations by semantic checkpoint
and verifies the stage fields against the O1 capture before comparing all
decoded fields. The boot route extends the Start inputs through the
emulator's later title transition. The new-game replay resumes the O1 input
sequence after the emulator enters the mayor introduction and uses checkpoint
times observed in the emulator.
