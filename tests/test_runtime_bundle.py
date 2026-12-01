import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/meetpoint"
sys.path.insert(0, str(ROOT / "tools"))
from build_runtime_bundle import build, write_bundle

MANIFEST = json.loads((SKILL/"references/runtime-manifest.json").read_text(encoding="utf-8"))
guide = (SKILL/"references/runtime-bundle-restore.md").read_text(encoding="utf-8")
ns = {}
exec(guide.split("```python\n", 1)[1].split("\n```", 1)[0], ns)


class BundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index, cls.chunks = build(SKILL)

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)

    def save_all(self):
        for i, chunk in enumerate(self.chunks):
            ns["save_chunk"](self.index, self.folder, i, chunk)

    def restore(self, profile):
        root = ns["restore_bundle"](MANIFEST, self.index, self.folder, profile)
        self.addCleanup(shutil.rmtree, root)
        for path in MANIFEST["profiles"][profile]:
            self.assertEqual((root/path).read_bytes(), (SKILL/path).read_bytes())
        return root

    def test_deterministic(self):
        self.assertEqual(build(SKILL), (self.index, self.chunks))

    def test_all_profiles(self):
        self.save_all()
        for profile in MANIFEST["profiles"]:
            self.restore(profile)

    def test_resume_and_tamper(self):
        ns["save_chunk"](self.index, self.folder, 0, self.chunks[0])
        self.assertEqual(ns["pending_chunks"](self.index,self.folder),
                         list(range(1,len(self.chunks))))
        with self.assertRaisesRegex(ValueError,"missing or corrupt"):
            self.restore("phase2")
        with self.assertRaisesRegex(ValueError,"chunk mismatch"):
            ns["save_chunk"](self.index,self.folder,1,self.chunks[1][:-1]+"!")
        self.save_all()
        (self.folder/"0000.txt").write_text("bad")
        self.assertEqual(ns["pending_chunks"](self.index,self.folder),[0])
        ns["save_chunk"](self.index,self.folder,0,self.chunks[0])
        self.restore("phase2")

    def test_index_manifest_mismatch(self):
        changed=dict(self.index, manifest_sha256="0"*64)
        with self.assertRaisesRegex(ValueError,"manifest mismatch"):
            ns["check_index"](changed,MANIFEST)

    def test_graph_real_execution(self):
        self.save_all()
        root=self.restore("phase2")
        code=("import json, networkx; from station_providers import StaticTransitGraphProvider; "
              "g=StaticTransitGraphProvider().load(); "
              "print(json.dumps([len(g.graph),g.graph.number_of_edges(),len(g.catalog.targets)]))")
        result=subprocess.run([sys.executable,"-c",code],cwd=root/"scripts",
                              capture_output=True,text=True,check=True,timeout=60)
        self.assertEqual(json.loads(result.stdout),[801,1900,659])
