"""Agensi package parity with the real staged MCP adapter."""
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HERE = REPO / "serving/agensi"
RUNTIME = REPO / "serving/vercel/runtime"
NAMES = ("사당역", "야탑역", "왕십리역", "군자역")


def request(names=NAMES, weight="adjusted"):
    return {"origins": [{"id": str(i), "station": name, "mode": "transit"}
                        for i, name in enumerate(names)], "graph_weight": weight}


class AgensiPackageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        directory = Path(cls.temp.name)
        archive = directory / "meetpoint-agensi.zip"
        subprocess.run([sys.executable, str(HERE / "build_package.py"),
                        "--output", str(archive)], check=True, cwd=directory)
        with zipfile.ZipFile(archive) as z:
            cls.entries = set(z.namelist())
            cls.script = directory / "isolated.py"
            cls.script.write_bytes(z.read("scripts/meetpoint.py"))
        archive.unlink()
        # No sibling assets or package directory are present in the execution cwd.
        subprocess.run([sys.executable, str(REPO / "serving/vercel/prepare_runtime.py")],
                       check=True, cwd=REPO)

    def invoke(self, payload, *, no_site=False, stdin=False):
        cmd = [sys.executable, "-I"]
        if no_site:
            cmd.append("-S")
        cmd.append(str(self.script))
        raw = json.dumps(payload)
        if not stdin:
            cmd.append(raw)
        result = subprocess.run(cmd, input=raw if stdin else None, text=True,
                                capture_output=True, cwd=self.temp.name, timeout=60)
        return result.returncode, json.loads(result.stdout)

    def reference(self, payload):
        code = ("import sys,json; sys.path.insert(0,sys.argv[1]); "
                "from recommend import execute; "
                "print(json.dumps(execute(dict(json.loads(sys.argv[2]), "
                "commercial_region_budget=0, response_detail='compact'))))")
        run = subprocess.run([sys.executable, "-c", code, str(RUNTIME), json.dumps(payload)],
                             check=True, capture_output=True, text=True, cwd=self.temp.name, timeout=60)
        return json.loads(run.stdout)

    def assert_parity(self, payload, *, stdin=False):
        rc, actual = self.invoke(payload, stdin=stdin)
        self.assertEqual(rc, 0, actual)
        self.assertEqual(actual["status"], "ok")
        reference = self.reference(payload)
        expected = reference["result"]
        self.assertEqual(actual["ranking_sha256"], reference["ranking_sha256"])
        self.assertEqual(actual["source_commit"], reference["source_commit"])
        self.assertEqual(actual["dataset"]["sha256"], reference["dataset"]["sha256"])
        self.assertEqual(actual["catalog_count"], expected["catalog_count"])
        self.assertEqual(actual["route_computations"], expected["route_computations"])
        self.assertEqual(actual["commercial_status"], "not_supported")
        selected = {row["target_id"]: row for row in expected["meeting_regions"]}
        for method, other in zip(actual["methods"], expected["methods"]):
            self.assertEqual(method["method"], other["method"])
            self.assertEqual(method["status"], other["status"])
            self.assertEqual([r["target_id"] for r in method["regions"]],
                             other["ranked_target_ids"])
            for row in method["regions"]:
                for key in ("target_name", "costs", "mean", "sd", "maximum"):
                    self.assertEqual(row[key], selected[row["target_id"]][key])
        self.assertEqual(len(actual["methods"]), 4)
        return actual

    def test_layout(self):
        self.assertEqual(self.entries, {"SKILL.md", "scripts/meetpoint.py", "NOTICE.md"})

    def test_adjusted_raw_and_changed_origin(self):
        a = self.assert_parity(request(), stdin=True)
        self.assert_parity(request(weight="raw"))
        b = self.assert_parity(request(("홍대입구역", *NAMES[1:])))
        self.assertNotEqual(a["ranking_sha256"], b["ranking_sha256"])

    def test_errors_do_not_return_rankings(self):
        driving = request()
        driving["origins"][0]["mode"] = "driving"
        unknown = request(("존재하지않는역", *NAMES[1:]))
        for payload, code, no_site in (
            (driving, "graph_origin_unsupported", False),
            (unknown, "station_not_found", False),
            (request(), "dependency_unavailable", True),
            ({**request(), "commercial_region_budget": 2}, "invalid_input", False),
        ):
            with self.subTest(code=code):
                rc, output = self.invoke(payload, no_site=no_site)
                self.assertNotEqual(rc, 0)
                self.assertEqual(output["status"], "error")
                self.assertEqual(output["code"], code)
                self.assertNotIn("methods", output)
                self.assertNotIn("ranking_sha256", output)


if __name__ == "__main__":
    unittest.main()
