"""Self-tests for tools/audit/check_licenses.py."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "audit"))
import check_licenses as cl  # noqa: E402
from _common import Report  # noqa: E402

SHA = "a" * 40


def make_pins():
    return {
        "pins": [{"path": "external/Foo", "sha": SHA}],
        "toolchain": {"libnx": "1.0.0-1", "packages_linux_amd64": {"switch-zlib": "1.3.1-1"}},
    }


def make_components(*extra):
    return {
        "components": [
            {
                "component": "Foo",
                "scope": "binary",
                "license": "MIT",
                "sources": ["https://example.invalid/LICENSE"],
                "pin": "external/Foo",
                "revision": SHA,
            },
            {
                "component": "libnx",
                "scope": "binary",
                "license": "ISC",
                "sources": ["https://example.invalid/libnx"],
                "package": "libnx",
                "revision": "1.0.0-1",
            },
            {
                "component": "zlib",
                "scope": "conditional-binary",
                "license": "Zlib",
                "sources": ["https://example.invalid/zlib"],
                "package": "switch-zlib",
                "revision": "1.3.1-1",
            },
            *extra,
        ]
    }


def rules(report: Report) -> set[str]:
    return {e.split("]")[0].lstrip("[") for e in report.errors}


class CheckLicensesTest(unittest.TestCase):
    def test_clean_inventory_passes(self):
        report = Report("t")
        cl.audit(make_components(), make_pins(), report)
        self.assertEqual(report.errors, [])

    def test_unknown_and_gpl2_in_binary_fail(self):
        report = Report("t")
        cfg = make_components(
            {"component": "Mystery", "scope": "binary", "license": "NOASSERTION", "sources": ["https://example.invalid/a"]},
            {"component": "OldLib", "scope": "conditional-binary", "license": "GPL-2.0-only", "sources": ["https://example.invalid/b"]},
        )
        cl.audit(cfg, make_pins(), report)
        self.assertEqual(rules(report), {"unknown-license", "gpl-2.0-only"})

    def test_unknown_and_gpl2_outside_binary_allowed(self):
        report = Report("t")
        cfg = make_components(
            {"component": "HostUI", "scope": "desktop-only", "license": "NOASSERTION", "sources": ["https://example.invalid/a"]},
            {"component": "RefEmu", "scope": "reference-only", "license": "GPL-2.0-only", "sources": ["https://example.invalid/b"]},
        )
        cl.audit(cfg, make_pins(), report)
        self.assertEqual(report.errors, [])

    def test_stale_and_missing_reviews_fail(self):
        report = Report("t")
        cfg = make_components()
        cfg["components"][0]["revision"] = "b" * 40
        cfg["components"].pop(2)
        cl.audit(cfg, make_pins(), report)
        self.assertEqual(rules(report), {"stale-review", "unreviewed-package"})


if __name__ == "__main__":
    unittest.main()
