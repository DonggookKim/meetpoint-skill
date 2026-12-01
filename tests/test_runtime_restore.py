"""Simulate text-only transport in a clean local Python sandbox."""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "meetpoint"
MANIFEST = json.loads((SKILL / "references/runtime-manifest.json").read_text(encoding="utf-8"))

# Exercise the exact wrapper documented for ChatGPT, not a duplicate implementation.
guide = (SKILL / "references/runtime-restore.md").read_text(encoding="utf-8")
namespace = {}
exec(guide.split("```python\n", 1)[1].split("\n```", 1)[0], namespace)
restore_runtime = namespace["restore_runtime"]

class RuntimeRestoreTests(unittest.TestCase):
    def texts(self, profile):
        return {p: (SKILL / p).read_bytes().decode("utf-8")
                for p in MANIFEST["profiles"][profile]}

    def execute(self, profile, script, request=None):
        root = restore_runtime(MANIFEST, self.texts(profile), profile)
        self.addCleanup(shutil.rmtree, root)
        result = subprocess.run(
            [sys.executable, str(root / "scripts" / script)],
            input=json.dumps(request) if request is not None else None,
            capture_output=True, text=True, cwd=root, timeout=60, check=True)
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def test_manifest_fresh(self):
        subprocess.run([sys.executable, str(ROOT / "tools/build_runtime_manifest.py"), "--check"], check=True)

    def test_smoke_roundtrip(self):
        output = self.execute("smoke", "smoke.py")
        self.assertEqual(output["status"], "ok")
        self.assertEqual(output["asset_sha256"], MANIFEST["files"]["assets/sinbundang-demo.json"]["sha256"])
        self.assertEqual(output["candidates"][0]["duration_seconds"], [480, 540])

    def test_geometry_roundtrip(self):
        request = json.loads((ROOT / "examples/straight-line.json").read_text(encoding="utf-8"))
        output = self.execute("engine", "meetpoint.py", request)
        self.assertEqual([m["method"] for m in output["methods"]], list("ABCD"))
        self.assertEqual([m["status"] for m in output["methods"]], ["ok", "ok", "ok", "unsupported"])

    def test_static_roundtrip(self):
        request = json.loads((ROOT / "examples/static-transit.json").read_text(encoding="utf-8"))
        output = self.execute("static_transit", "meetpoint.py", request)
        self.assertEqual([m["status"] for m in output["methods"]], ["unsupported", "unsupported", "ok", "ok"])
        self.assertEqual(output["methods"][3]["regions"][0]["representative"]["point"]["station"], "청계산입구역")

    def test_reject_altered_text(self):
        texts = self.texts("smoke")
        texts["scripts/smoke.py"] += "\n"
        with self.assertRaisesRegex(ValueError, "integrity mismatch"):
            restore_runtime(MANIFEST, texts, "smoke")

    def test_reject_missing_file(self):
        texts = self.texts("smoke")
        del texts["assets/sinbundang-demo.json"]
        with self.assertRaisesRegex(ValueError, "missing"):
            restore_runtime(MANIFEST, texts, "smoke")
