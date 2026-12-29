"""Self-tests for tools/oracle/addr2sym.py."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "oracle"))
import addr2sym  # noqa: E402


class Addr2SymTest(unittest.TestCase):
    def test_parse_decomp_and_recomp_symbols(self):
        decomp = addr2sym.parse_decomp_symbols("mainLoop = 0x80025FF0;\nsRandNext = 0x80123450;\n")
        self.assertEqual([(s.name, s.vram) for s in decomp], [
            ("mainLoop", 0x80025FF0),
            ("sRandNext", 0x80123450),
        ])
        recomp = addr2sym.parse_recomp_symbols(
            'functions = [\n    { name = "idle_000010B4", vram = 0x80025CB4, size = 0xD4 },\n]\n'
        )
        self.assertEqual(len(recomp), 1)
        self.assertEqual((recomp[0].name, recomp[0].vram, recomp[0].size), ("idle_000010B4", 0x80025CB4, 0xD4))

    def test_query_and_lookups(self):
        self.assertEqual(addr2sym.parse_query("100000-13ffff"), (0x80100000, 0x8013FFFF))
        self.assertEqual(addr2sym.parse_query("0x80025FF0"), (0x80025FF0, None))
        with self.assertRaises(ValueError):
            addr2sym.parse_query("0x90000000")

        syms = addr2sym.parse_decomp_symbols(
            "a = 0x80100000;\nb = 0x80110000;\nc = 0x80140000;\n"
        )
        matches = addr2sym.lookup_address(syms, 0x80100010)
        self.assertEqual([(s.name, off) for s, off in matches], [("a", 0x10)])
        in_range = addr2sym.lookup_range(syms, 0x80100000, 0x8013FFFF)
        self.assertEqual([s.name for s in in_range], ["a", "b"])


if __name__ == "__main__":
    unittest.main()
