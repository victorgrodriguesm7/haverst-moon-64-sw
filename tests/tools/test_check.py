"""Self-tests for tools/check.py."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import check  # noqa: E402


class CheckRunnerTest(unittest.TestCase):
    def _write_gates(self, directory: Path) -> Path:
        gates = directory / "gates.json"
        gates.write_text(json.dumps({
            "current_milestone": "M1",
            "gates": [
                {
                    "id": "G0",
                    "name": "Always active",
                    "milestone": "M0",
                    "command": ["{python}", "-c", "print('ok')"],
                },
                {
                    "id": "G3a",
                    "name": "Env-gated oracle",
                    "milestone": "M1",
                    "requires_env": ["TEST_ORACLE_BIN"],
                    "command": ["{python}", "-c", "import os, sys; sys.exit(0 if os.environ.get('TEST_ORACLE_BIN') else 2)"],
                },
            ],
        }), encoding="utf-8")
        return gates

    def test_skips_env_gated_by_default_and_fails_with_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            gates = self._write_gates(Path(tmp))
            with mock.patch.object(check, "GATES", gates), \
                 mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("TEST_ORACLE_BIN", None)
                self.assertEqual(check.main([]), 0)
                self.assertEqual(check.main(["--strict"]), 1)
                self.assertEqual(check.main(["--gate", "G3a"]), 1)

    def test_runs_env_gated_when_env_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            gates = self._write_gates(Path(tmp))
            with mock.patch.object(check, "GATES", gates), \
                 mock.patch.dict(os.environ, {"TEST_ORACLE_BIN": "/bin/true"}, clear=False):
                self.assertEqual(check.main(["--strict"]), 0)


if __name__ == "__main__":
    unittest.main()
