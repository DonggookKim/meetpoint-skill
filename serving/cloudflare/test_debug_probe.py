"""CPython tests after prepare_runtime.py; no actual HTTP or cloud credentials."""
import asyncio
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE/"src"))
import debug_probe as d
from remote_benchmark import join, summarize, is_preview_base

class Response:
    status = 200
    headers = {}
    async def text(self):
        return d.FIXTURE_PAGE

class DebugTests(unittest.TestCase):
    def test_preview_config_and_url(self):
        config = json.loads((HERE/"wrangler.jsonc").read_text())
        self.assertEqual(config["vars"]["MEETPOINT_ENV"], "production")
        self.assertEqual(config["vars"]["MEETPOINT_DEBUG"], "false")
        self.assertEqual(config["previews"]["vars"]["MEETPOINT_ENV"], "preview")
        self.assertEqual(config["previews"]["vars"]["MEETPOINT_DEBUG"], "true")
        self.assertEqual(config["previews"]["vars"]["MEETPOINT_ENABLE_GENERAL"], "true")
        self.assertNotIn("env", config)
        suffix = "-meetpoint-skill.donggookkim7.workers.dev"
        for prefix in ("perf-debug", "abc123", "fix-34-worker-previews"):
            self.assertTrue(is_preview_base("https://" + prefix + suffix))
        for url in ("https://meetpoint-skill.donggookkim7.workers.dev",
                    "https://meetpoint-skill-preview.donggookkim7.workers.dev",
                    "http://perf" + suffix, "https://perf" + suffix + ".evil.invalid",
                    "https://evil.invalid@perf" + suffix, "https://perf" + suffix + ":443",
                    "https://perf" + suffix + "/debug/ping",
                    "https://perf" + suffix + "?foo=bar",
                    "https://foo.bar" + suffix):
            self.assertFalse(is_preview_base(url), url)

    def test_gate(self):
        env = SimpleNamespace(MEETPOINT_ENV="preview", MEETPOINT_DEBUG="true", MEETPOINT_DEBUG_TOKEN="x"*32)
        self.assertTrue(d.allowed(env,"Bearer "+"x"*32))
        self.assertFalse(d.allowed(env,"Bearer "+"y"*32))
        self.assertFalse(d.allowed(env,None))
        env.MEETPOINT_ENV="production"
        self.assertFalse(d.allowed(env,"Bearer "+"x"*32))
        env.MEETPOINT_ENV="preview"
        env.MEETPOINT_DEBUG="false"
        self.assertFalse(d.allowed(env,"Bearer "+"x"*32))
        env.MEETPOINT_DEBUG="true"
        env.MEETPOINT_DEBUG_TOKEN=""
        self.assertFalse(d.allowed(env,"Bearer "))

    def test_fixture_and_limits(self):
        self.assertEqual((HERE/"fixtures/poi-page.json").read_text(), d.FIXTURE_PAGE)
        self.assertEqual(len(d.parse_page(d.FIXTURE_PAGE)),15)
        for body in ({"calls":9},{"calls":True},{"parallel":1},{"url":"https://example.com"}):
            with self.assertRaises(ValueError):
                d.validate_options("fetch",body)
        result=asyncio.run(d.execute("commercial",{"calls":4}))
        self.assertEqual(result["data"]["commercial"]["observation_count"],60)
        self.assertEqual(result["data"]["commercial"]["evidence_kind"],"fixture")

    def test_fetch(self):
        seen=[]
        async def transport(url,**kw):
            seen.append(url)
            self.assertEqual(kw["redirect"],"manual")
            self.assertEqual(url,d.FIXTURE_URL_PREFIX+d.SOURCE+d.FIXTURE_PATH)
            return Response()
        result=asyncio.run(d.execute("fetch",{"calls":4,"parallel":True},transport))
        self.assertEqual(len(seen),4)
        self.assertEqual(result["data"]["network"]["successful"],4)
        async def bad(url,**kw):
            return SimpleNamespace(status=302,headers={})
        result=asyncio.run(d.execute("fetch",{"calls":2},bad))
        self.assertEqual(result["status"],"error")
        self.assertEqual(result["data"]["network"]["successful"],0)

    def test_real_engine_hash(self):
        expected="aba6428da6fb0657c3db98fb8755cbb02a9c7d706ecbfc5d9faf93db809223a4"
        for stage in ("engine","integrated"):
            result=asyncio.run(d.execute(stage,{"weight":"adjusted"}))
            self.assertEqual(result["data"]["ranking_sha256"],expected)
            self.assertEqual(result["data"]["catalog_count"],659)
            self.assertEqual(result["data"]["route_computations"],4)
            self.assertNotIn("commercial_context",result["data"])

    def test_join(self):
        rows=[{"ray_id":"abc-NRT","stage":"ping","status":"ok","client_elapsed_ms":20}]
        e={"$metadata":{"rayId":"abc"},"$workers":{"cpuTimeMs":12,"wallTimeMs":15,"outcome":"ok"}}
        self.assertEqual(summarize(list(join(rows,[e])))[0]["cpu_p50_ms"],12)
        self.assertEqual(list(join(rows,[]))[0]["cloudflare"]["match"],"missing")
        self.assertEqual(list(join(rows,[e,e]))[0]["cloudflare"]["match"],"ambiguous")

if __name__=="__main__":
    unittest.main()
