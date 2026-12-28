# platform/switch

Switch (Horizon OS / libnx) platform layer. Populated from milestone M2.

Planned modules:

| Module | Responsibility |
|---|---|
| `threads` | Thread creation with explicit priority, core affinity and measured stack sizes |
| `time` | Real-time pacing (release) and virtual time hook (oracle mode) |
| `fs` | `sdmc:/switch/hm64recomp/` layout, atomic save writes |
| `log` | Rotating logs, crash log with module-relative PC for `addr2line` |
| `input` | HID / SDL2 controllers → N64 controller state |
| `audio` | Audio out sink and resampler |
| `applet` | Suspend/resume, focus, operation mode (handheld/docked) |
| `cmake/` | devkitA64 toolchain, `flags.cmake` (must contain the required flags, see ANTI_DRIFT.md) |

Any use of a wall clock or host RNG here must carry a `drift-allow: <rule> <reason>` comment;
`check_no_drift.py` rejects it otherwise.
