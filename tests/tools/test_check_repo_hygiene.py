"""Self-tests for tools/audit/check_repo_hygiene.py."""
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "audit"))
import check_repo_hygiene as crh  # noqa: E402
from _common import Report  # noqa: E402


class CheckRepoHygieneTest(unittest.TestCase):
    def test_check_fixture_handles_plain_and_gzip(self):
        good_lines = "\n".join([
            json.dumps({"type": "header", "note": "x" * 120}),
            json.dumps({"frame": 1, "rdram_xxh3": "0123456789abcdef", "fields": {"day": 3}}),
        ]) + "\n"
        bad_lines = "\n".join([
            json.dumps({"type": "header"}),
            json.dumps({"frame": 1, "blob": "A" * (crh.MAX_FIXTURE_STRING + 1)}),
        ]) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            plain_ok = Path(tmp) / "ok.trace.jsonl"
            plain_ok.write_text(good_lines, encoding="utf-8")
            gz_ok = Path(tmp) / "ok.trace.jsonl.gz"
            with gzip.open(gz_ok, "wt", encoding="utf-8") as fh:
                fh.write(good_lines)
            gz_bad = Path(tmp) / "bad.trace.jsonl.gz"
            with gzip.open(gz_bad, "wt", encoding="utf-8") as fh:
                fh.write(bad_lines)

            with mock.patch.object(crh, "rel", lambda p: p.name):
                r_ok = Report("ok")
                crh.check_fixture(plain_ok, r_ok)
                crh.check_fixture(gz_ok, r_ok)
                self.assertEqual(r_ok.errors, [])

                r_bad = Report("bad")
                crh.check_fixture(gz_bad, r_bad)
                self.assertTrue(any("fixture-blob" in e for e in r_bad.errors))


if __name__ == "__main__":
    unittest.main()
