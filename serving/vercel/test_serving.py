"""HTTP-level transport, signed commercial and diagnostic parity."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest
from unittest.mock import patch
from app import app, EXPECTED
from probe import REQUEST,SOURCE,ROOT
from recommend import MANIFEST, DATASET, select_graph
from debug_probe import FIXTURE_PAGE

KEY="test-only-signing-key-not-for-deployment"
class ServingTest(unittest.TestCase):
    def setUp(self):
        self.c=app.test_client()
    def rpc(self,method,params=None):
        return self.c.post("/mcp",json={"jsonrpc":"2.0","id":1,"method":method,"params":params or {}})
    def call(self,name,args):
        r=self.rpc("tools/call",{"name":name,"arguments":args})
        self.assertEqual(r.status_code,200)
        self.assertFalse(r.json["result"].get("isError"),r.json["result"].get("content"))
        return json.loads(r.json["result"]["content"][0]["text"])
    def test_signed_commercial(self):
        with patch.dict(os.environ,{"MEETPOINT_POC_ALLOW_ANONYMOUS":"true","MEETPOINT_COMMERCIAL_SIGNING_KEY":KEY}):
            self.assertEqual(self.rpc("initialize").json["result"]["serverInfo"]["name"],"meetpoint-vercel")
            self.assertEqual({t["name"] for t in self.rpc("tools/list").json["result"]["tools"]},{"recommend","recommend_fixed","attach_commercial"})
            out=self.call("recommend",dict(REQUEST,commercial_region_budget=1,response_detail="compact"))
            self.assertEqual(out["dataset"]["id"], "kr-seoul-enriched-20261205")
            self.assertNotEqual(out["dataset"]["sha256"], DATASET["sha256"])
            self.assertEqual(out["ranking_sha256"], self.call("recommend",dict(REQUEST,region="kr-seoul"))["ranking_sha256"])
            self.assertEqual(self.call("recommend_fixed",{})["ranking_sha256"], EXPECTED)
            with patch("recommend.run",side_effect=AssertionError("rerouting")):
                attach=self.call("attach_commercial",{"context_token":out["commercial_context"]["token"],"commercial":{"evidence_kind":"fixture","searches":[],"observations":[]}})
            for name in ("source_commit","request_id","ranking_sha256"):
                self.assertEqual(attach[name],out[name])
            self.assertNotIn("result",attach)
            self.assertEqual(self.c.post("/mcp",data=json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{"pad":"x"*9000}}),content_type="application/json").status_code,413)
            self.assertEqual(self.c.post("/mcp",data=b"x"*131073,content_type="application/json").status_code,413)
    def test_regional_snapshots(self):
        # Copy the existing graph into a synthetic region; this is not real
        # additional geographic coverage. Exercise selection and provenance.
        region = "zz-test"
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "assets").mkdir()
            # Isolate the legacy fallback and synthetic regional fixture.
            files = {name: item for name,item in MANIFEST["files"].items()
                     if not name.startswith("assets/kr-seoul-")}
            meta = json.loads((ROOT / "assets/seoul-transit-metadata.json").read_text(encoding="utf-8"))
            meta.update(region=region, cost_profile="subway_etl_v1",
                        dataset_id="synthetic-test-only",
                        acquired_date=(datetime.now(timezone.utc).date() - timedelta(days=8)).isoformat())
            for suffix in ("-station_nodes.csv", "-station_edges.csv", "-transit-metadata.json"):
                raw = (json.dumps(meta).encode() if suffix.endswith(".json") else
                       (ROOT / ("assets/seoul" + suffix)).read_bytes())
                name = "assets/" + region + suffix
                (root / name).write_bytes(raw)
                files[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            env = {"MEETPOINT_POC_ALLOW_ANONYMOUS": "true", "MEETPOINT_COMMERCIAL_SIGNING_KEY": KEY}
            with patch.dict(os.environ, env), patch("recommend.ROOT", root), patch("recommend.MANIFEST", {"files": files}):
                baseline = self.call("recommend", dict(REQUEST, region="kr-seoul"))
                self.assertEqual(baseline["ranking_sha256"], EXPECTED)
                self.assertEqual(baseline["dataset"]["sha256"], DATASET["sha256"])
                result = self.call("recommend", dict(REQUEST, region=region, commercial_region_budget=1))
                self.assertEqual(result["dataset"]["region"], region)
                self.assertEqual(result["dataset"]["freshness"]["status"], "stale")
                self.assertNotEqual(result["dataset"]["sha256"], DATASET["sha256"])
                self.assertTrue(result["result"]["meeting_regions"])
                self.assertTrue(all(x["target_id"].startswith("station:" + region + ":")
                                    for x in result["result"]["meeting_regions"]))
                attach = self.call("attach_commercial", {
                    "context_token": result["commercial_context"]["token"],
                    "commercial": {"evidence_kind": "fixture", "searches": [], "observations": []}})
                for key in ("ranking_sha256", "request_id"):
                    self.assertEqual(attach[key], result[key])
                self.assertEqual(attach["dataset_sha256"], result["dataset"]["sha256"])
                def error_code(args):
                    response = self.rpc("tools/call", {"name": "recommend", "arguments": args})
                    self.assertTrue(response.json["result"]["isError"])
                    return json.loads(response.json["result"]["content"][0]["text"])["code"]
                self.assertEqual(error_code(dict(REQUEST, region="zz-missing")), "regional_snapshot_missing")
                self.assertEqual(error_code(dict(REQUEST, region="../bad")), "invalid_input")
                (root / ("assets/" + region + "-station_nodes.csv")).write_bytes(b"corrupt")
                self.assertEqual(error_code(dict(REQUEST, region=region)), "regional_snapshot_invalid")
    def test_enriched_seoul(self):
        from collections import Counter
        from split_probe import GRAPH as baseline
        graph,dataset=select_graph("kr-seoul")
        self.assertEqual(dataset["id"],"kr-seoul-enriched-20261205")
        self.assertEqual(set(graph.graph.nodes),set(baseline.graph.nodes))
        self.assertEqual(set(graph.graph.edges),set(baseline.graph.edges))
        self.assertEqual(graph.node_to_target,baseline.node_to_target)
        counts=Counter(e["source"] for _,_,e in graph.graph.edges(data=True))
        self.assertEqual(counts["OPERATOR_ESTIMATED"],144)
        self.assertEqual(counts["DISTANCE_ESTIMATED"],262)
        self.assertEqual(counts["WALK_ESTIMATED"],10)
        self.assertEqual(counts["ESTIMATED"],328)
        for a,b,e in graph.graph.edges(data=True):
            self.assertGreater(e["raw"],0)
            self.assertGreaterEqual(e["adjusted"],0)
            if e["source"]=="WALK_ESTIMATED":
                self.assertEqual(e["raw"]-e["adjusted"],180)
        env={"MEETPOINT_POC_ALLOW_ANONYMOUS":"true","MEETPOINT_COMMERCIAL_SIGNING_KEY":KEY}
        with patch.dict(os.environ,env):
            for weight in ("raw","adjusted"):
                out=self.call("recommend",dict(REQUEST,graph_weight=weight,commercial_region_budget=1))
                self.assertEqual(out["dataset"]["sha256"],dataset["sha256"])
                self.assertTrue(out["result"]["meeting_regions"])
                attach=self.call("attach_commercial",{"context_token":out["commercial_context"]["token"],
                     "commercial":{"evidence_kind":"fixture","searches":[],"observations":[]}})
                self.assertEqual(attach["dataset_sha256"],dataset["sha256"])
                self.assertEqual(attach["ranking_sha256"],out["ranking_sha256"])
    def test_debug(self):
        h={"Authorization":"Bearer "+KEY,"X-MeetPoint-Debug-Id":"a"*32}
        env={"VERCEL_ENV":"production","MEETPOINT_DEBUG":"true","MEETPOINT_DEBUG_TOKEN":KEY}
        with patch.dict(os.environ,env):
            self.assertEqual(self.c.post("/debug/ping",json={},headers=h).status_code,404)
            self.assertEqual(self.c.get("/graph",headers=h).status_code,404)
        with patch.dict(os.environ,dict(env,VERCEL_ENV="preview")):
            self.assertEqual(self.c.post("/debug/ping",json={}).status_code,404)
            self.assertEqual(self.c.post("/debug/ping",json={},headers=h).json["data"]["catalog_count"],659)
            self.assertEqual(self.c.get("/graph",headers=h).json["data"]["targets"],659)
            self.assertEqual(self.c.post("/debug/engine",json={},headers=h).json["data"]["ranking_sha256"],EXPECTED)
            self.assertEqual(self.c.post("/debug/split/prepared",json={},headers=h).json["status"],"ok")
            self.assertEqual(self.c.post("/debug/integrated",json={"calls":4},headers=h).json["data"]["ranking_sha256"],EXPECTED)
            class Fake:
                status=200
                headers={}
                async def text(self): return FIXTURE_PAGE
            async def transport(*args,**kwargs): return Fake()
            with patch("app.fixture_transport",transport):
                self.assertEqual(self.c.post("/debug/integrated_http",json={"calls":4},headers=h).json["status"],"ok")
            self.assertEqual(self.c.post("/debug/fetch",json={"calls":9},headers=h).status_code,400)
if __name__=="__main__":
    unittest.main()
