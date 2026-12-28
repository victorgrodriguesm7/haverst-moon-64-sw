"""Self-tests for tools/audit/check_pins.py."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "audit"))
import check_pins as cp  # noqa: E402
from _common import Report  # noqa: E402

SHA = "0" * 40
DIGEST = "1" * 64


class CheckPinsTest(unittest.TestCase):
    def test_manifest_pins_validation(self):
        valid = {"pins": [{"path": "external/A", "sha": SHA}]}
        self.assertEqual(cp.manifest_pins(valid), {(".", "external/A"): SHA})
        for bad in (
            {"pins": [{"path": "../escape", "sha": SHA}]},
            {"pins": [{"path": "external\\win", "sha": SHA}]},
            {"pins": [{"path": "external/A", "sha": "not-a-sha"}]},
            {"pins": [{"path": "external/A", "sha": SHA}, {"path": "external/A", "sha": SHA}]},
        ):
            with self.assertRaises(ValueError):
                cp.manifest_pins(bad)

    def test_verify_toolchain_requires_matching_digest_pin(self):
        image = f"devkitpro/devkita64:20260219@sha256:{DIGEST}"
        with tempfile.TemporaryDirectory() as tmp:
            dockerfile = Path(tmp) / "devkita64.Dockerfile"
            dockerfile.write_text(f"FROM {image}\nWORKDIR /workspace\n", encoding="utf-8")
            with mock.patch.object(cp, "DOCKERFILE", dockerfile):
                ok = Report("ok")
                cp.verify_toolchain({"toolchain": {"devkitA64_image": image}}, ok)
                self.assertEqual(ok.errors, [])

                unpinned = Report("unpinned")
                dockerfile.write_text("FROM devkitpro/devkita64:latest\n", encoding="utf-8")
                cp.verify_toolchain({"toolchain": {"devkitA64_image": "devkitpro/devkita64:latest"}}, unpinned)
                self.assertTrue(any("image-pin" in e for e in unpinned.errors))


if __name__ == "__main__":
    unittest.main()
