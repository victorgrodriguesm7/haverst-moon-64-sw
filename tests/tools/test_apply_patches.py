"""Self-tests for tools/upstream/apply_patches.py queue validation."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "upstream"))
import apply_patches as ap  # noqa: E402

PINS = {
    "external/HarvestMoon64Recomp": "a" * 40,
    "external/HarvestMoon64Recomp/lib/N64ModernRuntime": "b" * 40,
}

VALID_PATCH = (
    "From 0000000000000000000000000000000000000000 Mon Sep 17 00:00:00 2001\n"
    "Subject: [PATCH] example\n\n"
    "Ledger-Id: DL-0001\n"
    "---\n"
    "+++ b/src/main.cpp\n"
    "+int ok = 1;\n"
)


class ApplyPatchesQueueTest(unittest.TestCase):
    def run_queue(self, files: dict[str, str]):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel_path, content in files.items():
                target = root / rel_path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            with mock.patch.object(ap, "QUEUE", root), mock.patch.object(ap, "ledger_ids", return_value={"DL-0001"}):
                return ap.read_queue(PINS)

    def test_valid_queue_ordered(self):
        q = self.run_queue({
            "N64ModernRuntime/0002-second.patch": VALID_PATCH,
            "N64ModernRuntime/0001-first.patch": VALID_PATCH,
        })
        names = [p.name for p, _ in q["external/HarvestMoon64Recomp/lib/N64ModernRuntime"]]
        self.assertEqual(names, ["0001-first.patch", "0002-second.patch"])

    def test_rejects_bad_filename_and_duplicate_numbers(self):
        with self.assertRaises(ValueError):
            self.run_queue({"N64ModernRuntime/bad-name.patch": VALID_PATCH})
        with self.assertRaises(ValueError):
            self.run_queue({
                "N64ModernRuntime/0001-a.patch": VALID_PATCH,
                "N64ModernRuntime/0001-b.patch": VALID_PATCH,
            })

    def test_rejects_missing_ledger_and_unknown_component(self):
        with self.assertRaises(ValueError):
            self.run_queue({"UnknownComp/0001-x.patch": VALID_PATCH})
        with self.assertRaises(ValueError):
            self.run_queue({"N64ModernRuntime/0001-x.patch": "+++ b/src/a.cpp\n+int x = 0;\n"})


if __name__ == "__main__":
    unittest.main()
