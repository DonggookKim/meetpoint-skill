import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/meetpoint"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(ROOT / "tools"))
from meetpoint import run
from phase2_orchestrator import attach_commercial
from contracts import ProviderError
from build_runtime_bundle import build


def graph_request(names=("홍대입구역","강남역","정자역"), weight="adjusted"):
    return {"provider":"subway_etl_graph","reference_policy":"benchmark",
            "graph_weight":weight,"origins":[{"id":str(i),"station":s,"mode":"transit"}
                                              for i,s in enumerate(names)]}


def custom_request():
    return {"workflow":"target_catalog","provider":"geometry","target_provider":"custom",
            "origins":[{"id":"a","lat":37,"lon":127,"mode":"straight"},
                       {"id":"b","lat":37.02,"lon":127,"mode":"straight"}],
            "targets":[{"target_id":str(i),"type":"parking","name":"synthetic parking "+str(i),
                        "point":{"lat":37+i*.01,"lon":127},"source":{"kind":"fixture"}}
                       for i in range(3)],"commercial_region_budget":1}


class Phase2IntegrationTests(unittest.TestCase):
    def test_graph_t2_t3_and_origin_provenance(self):
        for names, weight, expected, costs in (
            (("홍대입구역","강남역","정자역"),"raw","옥수",[807,873,2000]),
            (("홍대입구역","강남역","정자역"),"adjusted","옥수",[807,693,1820]),
            (("서울역","잠실역","수원역"),"adjusted","과천",[1680,2192,2130])):
            out=run(graph_request(names,weight))
            a,b,c,d=out["methods"]
            self.assertEqual([m["status"] for m in (a,b,c,d)],["ok","partial","ok","ok"])
            self.assertEqual(a["regions"],d["regions"])
            self.assertEqual(a["regions"][0]["target_name"],expected)
            self.assertEqual([x["value"] for x in a["regions"][0]["representative"]["costs"]],costs)
            self.assertEqual(out["route_computations"],3)
            self.assertEqual(out["graph"]["nodes"],801)
            self.assertEqual(out["catalog_count"],659)
            self.assertEqual(out["origin_resolution"][0]["input"]["station"],names[0])
            self.assertTrue(out["origin_resolution"][0]["access_points"][0]["graph_node_ids"])
            self.assertEqual(len(out["commercial_search_plan"]["regions"]),
                             min(8,len(out["meeting_regions"])))
            for item in out["meeting_regions"]:
                self.assertEqual(item["region"]["boundary"]["radius_m"],500)
                self.assertEqual(item["commercial"]["status"],"unknown")
                self.assertEqual(len(item["route_details"]),3)

    def test_custom_geometry_commercial_fixture(self):
        out=run(custom_request())
        self.assertEqual(out["methods"][3]["status"],"unsupported")
        self.assertEqual(out["catalog_count"],3)
        region=out["commercial_search_plan"]["regions"][0]
        rid=region["region_id"]
        evidence={"evidence_kind":"fixture",
                  "searches":[{"query_id":"q1","region_id":rid,"query":"synthetic cafe",
                               "category":"cafe","status":"ok"}],
                  "observations":[{"query_id":"q1","region_id":rid,"category":"cafe",
                                   "observation_id":"o1","name":"synthetic cafe",
                                   "source":"https://example.org/fixture","evidence":"fixture only"}]}
        enriched=attach_commercial(out,evidence)
        self.assertEqual(out["methods"],enriched["methods"])
        self.assertEqual(out["meeting_regions"][0]["commercial"]["status"],"unknown")
        item=next(x for x in enriched["meeting_regions"] if x["region"]["region_id"]==rid)
        self.assertEqual(item["commercial"]["status"],"partial")
        self.assertEqual(item["commercial"]["evidence_kind"],"fixture")
        self.assertEqual(enriched["commercial_stage"]["searched_regions"],1)
        with self.assertRaises(ValueError):
            attach_commercial(out,{"searches":[dict(evidence["searches"][0],region_id="not selected")]})

    def test_custom_web_evidence_prepare_and_missing(self):
        req=custom_request()
        req["provider"]="web_evidence"
        req["origins"]=[dict(o,mode="transit") for o in req["origins"]]
        prepared=run(dict(req,prepare_only=True))
        self.assertEqual(prepared["stage"],"prepare")
        self.assertEqual(len(prepared["candidates"]),3)
        out=run(dict(req,time_basis="fixture",evidence=[]))
        self.assertEqual([m["status"] for m in out["methods"]],["unsupported"]*4)

    def test_structured_origin_error_and_cli(self):
        request=graph_request(("양평역","정자역"))
        with self.assertRaises(ProviderError) as ctx:
            run(request)
        self.assertEqual(ctx.exception.code,"station_ambiguous")
        process=subprocess.run([sys.executable,str(SKILL/"scripts/meetpoint.py")],
                               input=json.dumps(request),text=True,capture_output=True)
        self.assertEqual(process.returncode,2)
        self.assertEqual(json.loads(process.stdout)["code"],"station_ambiguous")

    def test_raw_and_bundle_restored_entrypoint(self):
        manifest=json.loads((SKILL/"references/runtime-manifest.json").read_text(encoding="utf-8"))
        def wrapper(name):
            ns={}
            guide=(SKILL/"references"/name).read_text(encoding="utf-8")
            exec(guide.split("```python\n",1)[1].split("\n```",1)[0],ns)
            return ns
        raw=wrapper("runtime-restore.md")
        bundle=wrapper("runtime-bundle-restore.md")
        roots=[]
        try:
            texts={p:(SKILL/p).read_bytes().decode("utf-8") for p in manifest["profiles"]["phase2"]}
            roots.append(raw["restore_runtime"](manifest,texts,"phase2"))
            with tempfile.TemporaryDirectory() as folder:
                index,chunks=build(SKILL)
                for i,chunk in enumerate(chunks):
                    bundle["save_chunk"](index,Path(folder),i,chunk)
                roots.append(bundle["restore_bundle"](manifest,index,Path(folder),"phase2"))
            for root in roots:
                result=subprocess.run([sys.executable,str(root/"scripts/meetpoint.py")],
                                      input=json.dumps(graph_request()),text=True,capture_output=True,
                                      cwd=root,timeout=60,check=True)
                out=json.loads(result.stdout)
                self.assertEqual(out["methods"][0]["regions"][0]["target_name"],"옥수")
                self.assertEqual(out["route_computations"],3)
        finally:
            for root in roots:
                shutil.rmtree(root)
