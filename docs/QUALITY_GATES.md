# Quality gates

A milestone is done only when its gates are green. `python tools/check.py` runs every gate that
is active for the current milestone (configured in [tools/gates.json](../tools/gates.json)). Gates
that require a local ROM/oracle binary declare `requires_env` and are skipped in public CI unless
the environment is configured or `--strict` / `--gate <ID>` is passed.

## Gate list

| Gate | Name | Pass condition | Automated by | Active from |
|---|---|---|---|---|
| **G0** | Repo hygiene & legal | No ROM/asset/dump/save/key/generated files tracked; no files > 5 MiB; every dependency licence recorded and GPL-3.0-compatible; ROM manifest pinned | `tools/audit/check_repo_hygiene.py`, `tools/audit/check_licenses.py` (M0) | M0 |
| **G1** | Pins & reproducible build | All submodule SHAs equal `manifests/upstream-pins.json`; toolchain container pinned by digest; two clean builds produce the same `.nro` hash (or every differing section is explained) | `tools/audit/check_pins.py`, `tools/build/repro.py` (M2) | M0 (pins), M2 (repro) |
| **G2** | Anti-drift lint | `tools/audit/check_no_drift.py` clean | CI | M0 |
| **G3a** | Determinism | Same build + same route twice → identical trace | `tools/oracle/run_route.py --twice` (M1) | M1 |
| **G3b** | Host lockstep (O1) | Our host build vs upstream PC fixture: **0 divergences** on every active route | `compare_traces.py` | M1 (upstream self), M2 (our build) |
| **G3c** | Hardware lockstep (O3) | Switch oracle build vs O1 fixture: **0 divergences** | Manual/lab, logs attached | M2 |
| **G4** | Semantic oracle (O2) | Upstream and port match emulator checkpoints within declared field tolerances | `python tools/check.py --gate G4` | M1 (upstream), M4 (port) |
| **G5** | Render parity (R1/R2) | Per reference frame: SSIM ≥ 0.97 at native res, no missing-geometry flags, no black/garbage regions > 1% | `tools/oracle/render_diff.py` (M4) | M4 |
| **G6** | Audio parity (A1) | RSP audio output buffer hashes bit-exact; no underruns in 10 min | Trace field + device counters | M5 |
| **G7** | Hardware quality | See checklist below | Manual with evidence | M7 |
| **G8** | Release | All active gates green on the release commit; changelog; save-compat; artifact hashes published | Release workflow | M8 |

## G7 hardware checklist

- Handheld and docked: target rate sustained; report **separately** sim updates/s, distinct
  rendered frames/s, presents/s, frame-time p50/p95/p99 and worst stall. 60 presents/s is not
  proof of 60 distinct frames.
- Cold and warm shader cache runs.
- `soak_2h` route: no crash, RSS/heap and GPU memory flat (± 5%) after warm-up.
- Suspend/resume (HOME, sleep), forced close, relaunch × 10.
- Controllers: Joy-Con pair/detached, Pro Controller, disconnect/reconnect, button labels.
- Saves: fresh, save/load, missing, corrupt, upgrade from previous release, PC ↔ Switch save
  interchange (if the format allows).
- Memory headroom ≥ 64 MiB in the supported launch mode; applet mode either works or refuses with
  a clear message.
- CPU/GPU clock changes (if any) are scoped and restored on exit.

## Evidence classification

Every hardware/test claim in a PR must be labelled with exactly one of:

| Label | Meaning |
|---|---|
| `REAL-PASS` | Ran on real hardware, route reached its checkpoints, gate condition met |
| `REGRESSION` | Proven worse than the previous release on the same device/route/config |
| `PRE-EXISTING` | Failure also present on the previous release / upstream |
| `MISSING-EVIDENCE` | Not run, or artifacts lost |
| `BOTCHED-ROUTE` | Route did not reach the checkpoint (not evidence either way) |
| `HOST-ONLY` | Passed on host simulation only; proves nothing about the device |

A capture gap is not a game failure; a route that never reached gameplay is not gameplay evidence.

## What does NOT count as a passing test

- Tests whose expected values were written by hand rather than loaded from an oracle fixture.
- "It looks right" without a route, a fixture and a comparator.
- Green CI where the relevant gate is not active yet.
