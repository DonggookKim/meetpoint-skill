import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/meetpoint/scripts/smoke.py"
spec = importlib.util.spec_from_file_location("meetpoint_smoke", SCRIPT)
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


class SmokeTests(unittest.TestCase):
    def test_demo(self):
        result = smoke.run()
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["evaluated_count"], 6)
        best = result["candidates"][0]
        self.assertEqual(best["station"], "청계산입구역")
        self.assertEqual(best["duration_seconds"], [480, 540])
        self.assertEqual(best["sd_seconds"], 30)
        self.assertEqual(best["mean_seconds"], 510)
        self.assertEqual(best["max_seconds"], 540)
        self.assertEqual(len(result["asset_sha256"]), 64)

    def test_determinism_and_cwd(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = subprocess.check_output([sys.executable, str(SCRIPT)], cwd=tmp)
        self.assertEqual(json.loads(raw), smoke.run())

    def test_missing_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                smoke.run(Path(tmp) / "missing.json")

    def test_unreachable(self):
        self.assertEqual(smoke.shortest({"a": [], "b": []}, "a"), {"a": 0})

    def test_manifest(self):
        manifest = json.loads((ROOT / "plugin.json").read_text())
        self.assertEqual(manifest["name"], "meetpoint")
        self.assertFalse((ROOT / "mcp.json").exists())
        self.assertTrue((ROOT / "skills/meetpoint/SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main()
