"""Self-tests for tools/oracle/compare_traces.py (tooling tests, not game parity tests)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "oracle"))
import compare_traces  # noqa: E402

SHA = "0" * 40


def write(lines):
    f = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
    for obj in lines:
        f.write(json.dumps(obj) + "\n")
    f.close()
    return f.name


def header(**extra):
    return {"type": "header", "route": "t", "oracle": "O1", "rom_sha1": SHA, "pins": {}, **extra}


class CompareTracesTest(unittest.TestCase):
    def run_cmp(self, exp, act, *flags):
        return compare_traces.main([write(exp), write(act), *flags])

    def test_equal(self):
        recs = [header(), {"frame": 0, "rdram_xxh3": "a" * 16}, {"frame": 1, "rdram_xxh3": "b" * 16}]
        self.assertEqual(self.run_cmp(recs, recs), 0)

    def test_first_divergence(self):
        exp = [header(), {"frame": 0, "rdram_xxh3": "a" * 16, "fields": {"day": 1}}]
        act = [header(), {"frame": 0, "rdram_xxh3": "a" * 16, "fields": {"day": 2}}]
        self.assertEqual(self.run_cmp(exp, act), 1)

    def test_missing_and_extra_frames(self):
        exp = [header(), {"frame": 0}, {"frame": 1}]
        self.assertEqual(self.run_cmp(exp, [header(), {"frame": 0}]), 1)
        self.assertEqual(self.run_cmp([header(), {"frame": 0}], exp), 1)

    def test_rom_mismatch_is_error(self):
        other = header(rom_sha1="1" * 40)
        self.assertEqual(self.run_cmp([header(), {"frame": 0}], [other, {"frame": 0}]), 2)

    def test_strict_refuses_tolerances(self):
        exp = [header(tolerances={"x": 1.0}), {"frame": 0}]
        self.assertEqual(self.run_cmp(exp, [header(), {"frame": 0}]), 2)

    def test_semantic_tolerance(self):
        exp = [header(oracle="O2", tolerances={"x": 0.5}),
               {"frame": 10, "checkpoint": "farm", "fields": {"x": 1.0, "day": 1}}]
        ok = [header(), {"frame": 12, "checkpoint": "farm", "fields": {"x": 1.4, "day": 1}}]
        bad = [header(), {"frame": 12, "checkpoint": "farm", "fields": {"x": 1.6, "day": 1}}]
        self.assertEqual(self.run_cmp(exp, ok, "--semantic"), 0)
        self.assertEqual(self.run_cmp(exp, bad, "--semantic"), 1)

    def test_non_monotonic_frames_rejected(self):
        self.assertEqual(self.run_cmp([header(), {"frame": 1}, {"frame": 1}], [header()]), 2)


if __name__ == "__main__":
    unittest.main()
