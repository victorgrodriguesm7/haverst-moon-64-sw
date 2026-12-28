# Contributing

Thanks for helping! Please read [AGENTS.md](AGENTS.md) first — its rules apply to humans too.

## Ground rules

- No ROMs, assets, dumps, saves, keys or SDK material. Ever.
- One gate-proven change per pull request. State the milestone and the gate that proves it.
- Changes to upstream code go through [patches/](patches/) with a `Ledger-Id:` trailer and a
  ledger entry in [docs/DIVERGENCE_LEDGER.md](docs/DIVERGENCE_LEDGER.md).
- Classify hardware evidence (`REAL-PASS`, `HOST-ONLY`, ...) as described in
  [docs/QUALITY_GATES.md](docs/QUALITY_GATES.md#evidence-classification).
- Run `python tools/check.py` before pushing.

## AI-assisted contributions

Welcome, with disclosure in the PR (tool/model used, what was verified and how). You are
accountable for what you submit. Do not forward AI-generated code to upstream projects whose
policies forbid it.

## Commit style

`<area>: <imperative summary>` — e.g. `oracle: add virtual VI clock`, `platform: pin audio thread to core 2`.
Areas: `docs`, `oracle`, `platform`, `renderer`, `build`, `patches`, `tools`, `ci`.

## Licence

By contributing you agree your contribution is licensed under GPL-3.0 (see [LICENSE](LICENSE)).
