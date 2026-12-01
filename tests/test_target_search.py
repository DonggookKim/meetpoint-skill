import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/meetpoint/scripts"))
from core import GeometryProvider, EvidenceProvider, Origin, Point
from station_providers import (CustomTargetProvider, DirectOriginProvider, StaticTransitGraphProvider,
                               StationTargetProvider, GraphDistanceProvider)
from target_search import run_target_search


def summary(output):
    return {"reference": output["reference"], "benchmark": output.get("benchmark"),
            "route_computations": output["route_computations"],
            "methods": [{"method": m["method"], "status": m["status"],
                         "evaluated": m["evaluated"], "complete": m["complete"],
                         "top": [[x["target_name"], [c["value"] for c in x["representative"]["costs"]]]
                                 for x in m["regions"]]} for m in output["methods"]]}


class TargetSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = StaticTransitGraphProvider().load()
        cls.catalog = StationTargetProvider(cls.graph).discover()
        cls.direct = DirectOriginProvider(cls.catalog)

    def graph_run(self, names, weight):
        origins = []
        for i, name in enumerate(names):
            t = self.direct.station(name)
            origins.append(Origin(Point(str(i), *t.point.xy, name), "transit"))
        p = GraphDistanceProvider(self.graph, self.direct.resolve(origins), weight)
        out = run_target_search(origins, self.catalog, p, reference_policy="benchmark")
        self.assertEqual(out["catalog_count"], 659)
        self.assertEqual(out["route_computations"], 3)
        a,b,c,d = out["methods"]
        self.assertEqual(a["regions"], d["regions"])
        self.assertEqual(a["complete"], 659)
        self.assertEqual(d["graph_reachable_count"], 659)
        self.assertEqual(b["evaluated"], 256)
        self.assertEqual(a["mean_cap"], b["mean_cap"])
        self.assertEqual(a["mean_cap"], d["mean_cap"])
        self.assertTrue(out["benchmark"]["b_executed_before_a"])
        self.assertEqual(c["reachable_count"], len(c["reachable_target_ids"]))
        print("PHASE2_BENCHMARK " + json.dumps({"origins": names, "weight": weight,
                                              **summary(out)}, ensure_ascii=False), flush=True)
        return out

    def test_t2_raw_adjusted(self):
        for weight, costs in (("raw", [807,873,2000]), ("adjusted", [807,693,1820])):
            out = self.graph_run(("홍대입구","강남","정자"), weight)
            a = out["methods"][0]
            self.assertEqual([x["target_name"] for x in a["regions"]],
                             ["옥수","신사","선릉","논현","신논현"])
            self.assertEqual([c["value"] for c in a["regions"][0]["representative"]["costs"]], costs)

    def test_t3_adjusted(self):
        out = self.graph_run(("서울","잠실","수원"), "adjusted")
        a = out["methods"][0]
        self.assertEqual([x["target_name"] for x in a["regions"]],
                         ["과천","대공원","경마공원","선바위","남태령"])
        self.assertEqual([c["value"] for c in a["regions"][0]["representative"]["costs"]],
                         [1680,2192,2130])

    def test_independent_b_and_budget(self):
        class Spy(GeometryProvider):
            def __init__(self):
                self.ids = []
            def cost(self, origin, target):
                self.ids.append(target.id)
                return super().cost(origin, target)
        p = Spy()
        origins = [Origin(Point("a",37,127),"straight"), Origin(Point("b",37.1,127),"straight")]
        cat = CustomTargetProvider([{"target_id": str(i), "name": str(i), "type":"parking",
                                    "point":{"lat":37+i*.001,"lon":127}} for i in range(20)]).discover()
        out = run_target_search(origins, cat, p, reference_policy="benchmark", reference_size=3,
                                refinement_budget=5)
        a,b,c,d = out["methods"]
        self.assertEqual(b["evaluated"],5)
        self.assertEqual(b["status"],"partial")
        self.assertEqual(d["status"],"unsupported")
        self.assertEqual(len(p.ids),40) # cache shared, once per origin-target pair
        self.assertEqual(len(set(p.ids[:10])),5)
        self.assertTrue(set(x["target_id"] for x in b["regions"]).issubset(p.ids[:10]))
        self.assertEqual(a["evaluated"],20)

    def test_fixed_evidence_missing(self):
        origins = [Origin(Point(i,37,127),"transit") for i in ("a","b")]
        cat = CustomTargetProvider([{"target_id":"p", "name":"fixture", "type":"parking",
                                    "point":{"lat":37,"lon":127}}]).discover()
        p = EvidenceProvider(origins, [], "fixture")
        out = run_target_search(origins, cat, p)
        self.assertEqual([m["status"] for m in out["methods"]],
                         ["unsupported","unsupported","unsupported","unsupported"])

    def test_explicit_cap_and_c_threshold(self):
        origins = [Origin(Point(i,37,127),"straight") for i in ("a","b")]
        cat = CustomTargetProvider([{"target_id":"p", "name":"fixture", "type":"parking",
                                    "point":{"lat":37.01,"lon":127}}]).discover()
        out = run_target_search(origins, cat, GeometryProvider(), mean_cap=0, max_cost=0)
        self.assertEqual(out["reference"]["policy"],"explicit")
        self.assertEqual(out["methods"][0]["eligible"],0)
        self.assertEqual(out["methods"][2]["reachable_count"],0)
