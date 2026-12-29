import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "audit"))
sys.path.insert(0, str(ROOT / "tools" / "build"))
sys.path.insert(0, str(ROOT / "tools" / "oracle"))

import check_generated_manifest  # noqa: E402
import compare_traces  # noqa: E402
import repro  # noqa: E402


def _make_fake_generated(base: Path, extra_func: bool = False) -> None:
    (base / "RecompiledFuncs").mkdir(parents=True, exist_ok=True)
    (base / "RecompiledPatches").mkdir(parents=True, exist_ok=True)
    (base / "rsp").mkdir(parents=True, exist_ok=True)

    funcs_h = (
        "void recomp_entrypoint(uint8_t* rdram, recomp_context* ctx);\n"
        "void idle_000010B4(uint8_t* rdram, recomp_context* ctx);\n"
    )
    if extra_func:
        funcs_h += "void extra_func(uint8_t* rdram, recomp_context* ctx);\n"

    (base / "RecompiledFuncs" / "funcs.h").write_text(funcs_h, encoding="utf-8")
    (base / "RecompiledFuncs" / "funcs_0.c").write_text("/* stub */\n", encoding="utf-8")
    (base / "RecompiledFuncs" / "recomp_overlays.inl").write_text(
        "static SectionTableEntry section_table[] = {\n"
        "    { .rom_addr = 0x00001000, .ram_addr = 0x80025C00, .size = 0x00000050 },\n"
        "};\n"
        "const size_t num_sections = 1;\n",
        encoding="utf-8",
    )

    (base / "RecompiledPatches" / "funcs.h").write_text(
        "void mainLoop(uint8_t* rdram, recomp_context* ctx);\n", encoding="utf-8"
    )
    (base / "RecompiledPatches" / "patches.c").write_text("/* patch */\n", encoding="utf-8")
    (base / "RecompiledPatches" / "recomp_overlays.inl").write_text(
        "static SectionTableEntry section_table[] = {\n"
        "    { .rom_addr = 0x00000000, .ram_addr = 0x80801000, .size = 0x00000100 },\n"
        "};\n"
        "const size_t num_sections = 1;\n",
        encoding="utf-8",
    )
    (base / "rsp" / "n_aspMain.cpp").write_text("// rsp\n", encoding="utf-8")


class GeneratedManifestTests(unittest.TestCase):
    def test_identical_dirs_pass(self) -> None:
        with TemporaryDirectory() as tmp:
            a = Path(tmp) / "a"
            b = Path(tmp) / "b"
            _make_fake_generated(a)
            _make_fake_generated(b)
            self.assertEqual(check_generated_manifest.main(["--compare", str(a), str(b)]), 0)

    def test_divergent_function_list_fails(self) -> None:
        with TemporaryDirectory() as tmp:
            a = Path(tmp) / "a"
            b = Path(tmp) / "b"
            _make_fake_generated(a, extra_func=False)
            _make_fake_generated(b, extra_func=True)
            self.assertEqual(check_generated_manifest.main(["--compare", str(a), str(b)]), 1)

    def test_write_and_verify_manifest(self) -> None:
        with TemporaryDirectory() as tmp:
            a = Path(tmp) / "a"
            manifest = Path(tmp) / "manifest.json"
            _make_fake_generated(a)
            self.assertEqual(check_generated_manifest.main(["--write", str(manifest), str(a)]), 0)
            data = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(data["summary"]["base_function_count"], 2)
            self.assertEqual(data["summary"]["patch_function_count"], 1)
            self.assertEqual(check_generated_manifest.main(["--verify", str(manifest), str(a)]), 0)


class ReproTests(unittest.TestCase):
    def test_compare_only_equal_and_different(self) -> None:
        with TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "a.nro"
            p2 = Path(tmp) / "b.nro"
            p3 = Path(tmp) / "c.nro"
            p1.write_bytes(b"NRO0-identical-payload")
            p2.write_bytes(b"NRO0-identical-payload")
            p3.write_bytes(b"NRO0-different-payload")
            self.assertEqual(repro.main(["--compare-only", str(p1), str(p2)]), 0)
            self.assertEqual(repro.main(["--compare-only", str(p1), str(p3)]), 1)


class HeadlessCompareTests(unittest.TestCase):
    def test_headless_exempts_only_fb_regions_and_catches_logic_drift(self) -> None:
        with TemporaryDirectory() as tmp:
            exp = Path(tmp) / "exp.jsonl"
            act_ok = Path(tmp) / "act_ok.jsonl"
            act_bad = Path(tmp) / "act_bad.jsonl"
            hdr = json.dumps({"type": "header", "rom_sha1": "0" * 40})
            rec_exp = {
                "frame": 1,
                "rdram_xxh3": "aaaa",
                "regions": {
                    "000000-03ffff": "fb0",
                    "040000-07ffff": "sim0",
                    "380000-3bffff": "fb1",
                    "3c0000-3fffff": "fb2",
                },
                "fields": {"day": 1},
                "audio": ["1111"],
            }
            rec_ok = {
                **rec_exp,
                "rdram_xxh3": "bbbb",
                "regions": {
                    "000000-03ffff": "null_fb0",
                    "040000-07ffff": "sim0",
                    "380000-3bffff": "null_fb1",
                    "3c0000-3fffff": "null_fb2",
                },
            }
            rec_bad = {
                **rec_ok,
                "regions": {**rec_ok["regions"], "040000-07ffff": "sim_drift"},
            }
            exp.write_text(f"{hdr}\n{json.dumps(rec_exp)}\n", encoding="utf-8")
            act_ok.write_text(f"{hdr}\n{json.dumps(rec_ok)}\n", encoding="utf-8")
            act_bad.write_text(f"{hdr}\n{json.dumps(rec_bad)}\n", encoding="utf-8")

            self.assertEqual(compare_traces.main([str(exp), str(act_ok)]), 1)
            self.assertEqual(compare_traces.main([str(exp), str(act_ok), "--headless"]), 0)
            self.assertEqual(compare_traces.main([str(exp), str(act_bad), "--headless"]), 1)


if __name__ == "__main__":
    unittest.main()
