#!/usr/bin/env python3
"""G0 — reject unknown or incompatible licences in the combined binary inventory."""
from __future__ import annotations

import json
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import REPO_ROOT, Report, enable_utf8_stdout  # noqa: E402
from check_pins import MANIFEST as PIN_MANIFEST, manifest_pins  # noqa: E402

MANIFEST = REPO_ROOT / "manifests" / "licenses.json"
COMPATIBLE = {
    "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "BSL-1.0", "curl", "FTL",
    "GPL-2.0-or-later", "GPL-3.0-only", "GPL-3.0-or-later",
    "GPL-3.0-or-later WITH GCC-exception-3.1", "ISC", "libpng-2.0",
    "MIT", "Unlicense", "Zlib", "bzip2-1.0.6", "LicenseRef-Newlib-Target-Notices",
}
BINARY_SCOPES = {"binary", "conditional-binary", "embedded-font"}
OTHER_SCOPES = {"build-only", "desktop-only", "external-asset", "reference-only"}


def audit(config: dict, pins: dict, report: Report) -> None:
    revisions = {(PurePosixPath(parent) / path).as_posix(): sha
                 for (parent, path), sha in manifest_pins(pins).items()}
    packages = {"libnx": pins["toolchain"]["libnx"], **pins["toolchain"]["packages_linux_amd64"]}
    seen, covered_pins, covered_packages = set(), set(), set()
    for component in config["components"]:
        name, scope, license_id = (component[key] for key in ("component", "scope", "license"))
        if not name or name in seen:
            report.error("duplicate-component", name, "component names must be unique and nonempty")
        seen.add(name)
        if scope not in BINARY_SCOPES | OTHER_SCOPES:
            report.error("invalid-scope", name, str(scope))
        sources = component["sources"]
        if not sources or not isinstance(sources, list):
            report.error("missing-source", name, "licence evidence is required")
        else:
            for source in sources:
                if source.startswith("https://"):
                    continue
                path = Path(source)
                if path.is_absolute() or ".." in path.parts or not (REPO_ROOT / path).is_file():
                    report.error("missing-source", name, source)
        if "pin" in component:
            path = component["pin"]
            if revisions.get(path) != component["revision"] or path not in revisions:
                report.error("stale-review", name, f"review did not cover the current pin for {path}")
            covered_pins.add(path)
        if "package" in component:
            package = component["package"]
            if packages.get(package) != component["revision"] or package not in packages:
                report.error("stale-review", name, f"review did not cover the current {package} package")
            covered_packages.add(package)
        # The OFL permits bundling and embedding the font under its own terms.
        if license_id in COMPATIBLE or (scope in {"embedded-font", "external-asset"} and license_id == "OFL-1.1"):
            continue
        rule = "gpl-2.0-only" if license_id == "GPL-2.0-only" else "unknown-license"
        message = f"{license_id or 'NOASSERTION'} ({scope})"
        if scope in BINARY_SCOPES:
            report.error(rule, name, message)
        else:
            print(f"  [{rule}] {name}: {message}; outside the combined binary")
    for path in sorted(revisions.keys() - covered_pins):
        report.error("unreviewed-pin", path, "missing component review")
    for package in sorted(packages.keys() - covered_packages):
        report.error("unreviewed-package", package, "missing toolchain package review")


def main() -> int:
    enable_utf8_stdout()
    report = Report("G0 combined binary licences")
    try:
        audit(json.loads(MANIFEST.read_text(encoding="utf-8")),
              json.loads(PIN_MANIFEST.read_text(encoding="utf-8")), report)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        report.error("license-audit", MANIFEST.name, str(exc))
    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
