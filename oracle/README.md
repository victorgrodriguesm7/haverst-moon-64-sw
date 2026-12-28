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
