"""Self-tests for tools/rom/verify_rom.py byte-order handling (synthetic data, no ROM needed)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "rom"))
import verify_rom  # noqa: E402

Z64 = bytes([0x80, 0x37, 0x12, 0x40, 0x01, 0x02, 0x03, 0x04])
V64 = bytes([0x37, 0x80, 0x40, 0x12, 0x02, 0x01, 0x04, 0x03])
N64 = bytes([0x40, 0x12, 0x37, 0x80, 0x04, 0x03, 0x02, 0x01])


class VerifyRomTest(unittest.TestCase):
    def test_detect(self):
        self.assertEqual(verify_rom.detect_order(Z64), "z64")
        self.assertEqual(verify_rom.detect_order(V64), "v64")
        self.assertEqual(verify_rom.detect_order(N64), "n64")

    def test_normalise(self):
        self.assertEqual(verify_rom.to_z64(V64), Z64)
        self.assertEqual(verify_rom.to_z64(N64), Z64)
        self.assertEqual(verify_rom.to_z64(Z64), Z64)

    def test_reject_non_rom(self):
        with self.assertRaises(ValueError):
            verify_rom.detect_order(b"PK\x03\x04")


if __name__ == "__main__":
    unittest.main()
