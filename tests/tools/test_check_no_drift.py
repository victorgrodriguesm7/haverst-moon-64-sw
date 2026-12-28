"""Self-tests for the anti-drift lint rules (pattern level)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "audit"))
import check_no_drift as nd  # noqa: E402
from _common import Report  # noqa: E402


def lint(path, text, is_patch=False):
    report = Report("t")
    nd.scan_lines(Path(path), path, text.splitlines(), report, is_patch)
    return [e.split("]")[0].lstrip("[") for e in report.errors]


class NoDriftTest(unittest.TestCase):
    def test_forbidden_flag_in_cmake(self):
        self.assertIn("forbidden-flag", lint("platform/switch/CMakeLists.txt", "add_compile_options(-f" "fast-math)"))
        self.assertIn("forbidden-flag", lint("x/CMakeLists.txt", "set(F -f" "fp-contract=fast)"))
        self.assertEqual(lint("x/CMakeLists.txt", "add_compile_options(-ffp-contract=off)"), [])

    def test_wall_clock_in_platform(self):
        self.assertIn("wall-clock", lint("platform/switch/time.cpp", "auto t = std::chrono::steady_clock::now();"))
        self.assertIn("wall-clock", lint("platform/switch/a.c", "u64 t = armGetSystemTick();"))

    def test_drift_allow_requires_reason(self):
        ok = "// drift-allow: wall-clock real-time pacing in release mode\nu64 t = armGetSystemTick();"
        self.assertEqual(lint("platform/switch/a.c", ok), [])
        no_reason = "// drift-allow: wall-clock\nu64 t = armGetSystemTick();"
        self.assertIn("wall-clock", lint("platform/switch/a.c", no_reason))

    def test_host_rng(self):
        self.assertIn("host-rng", lint("platform/switch/a.cpp", "int r = rand();"))
        self.assertEqual(lint("platform/switch/a.cpp", "int operand = 3;"), [])

    def test_patch_added_lines_only(self):
        patch = "--- a/x.cpp\n+++ b/x.cpp\n-auto t = std::chrono::steady_clock::now();\n+int y = 0;\n"
        self.assertEqual(lint("patches/rt/0001.patch", patch, is_patch=True), [])
        patch2 = "+++ b/x.cpp\n+auto t = std::chrono::system_clock::now();\n"
        self.assertIn("wall-clock", lint("patches/rt/0001.patch", patch2, is_patch=True))

    def test_patch_ledger_and_generated(self):
        report = Report("t")
        nd.check_patch("patches/a.patch", "+++ b/RecompiledFuncs/f.c\n", {"DL-0001"}, report)
        rules = {e.split("]")[0].lstrip("[") for e in report.errors}
        self.assertEqual(rules, {"patch-without-ledger", "patch-touches-generated"})
        report = Report("t")
        nd.check_patch("patches/a.patch", "Ledger-Id: DL-0001\n+++ b/src/x.cpp\n", {"DL-0001"}, report)
        self.assertEqual(report.errors, [])


if __name__ == "__main__":
    unittest.main()
