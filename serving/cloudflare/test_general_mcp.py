"""Real engine and MCP full-result parity; run after prepare_runtime.py."""
import json
import sys
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from mcp_probe import dispatch
from probe import REQUEST, SOURCE, canonical, ranking_projection
import hashlib
from meetpoint import run as standalone_run
from split_probe import GRAPH
from phase2_orchestrator import StaticTransitGraphProvider, attach_commercial

HASHES = {
    "adjusted": "aba6428da6fb0657c3db98fb8755cbb02a9c7d706ecbfc5d9faf93db809223a4",
    "raw": "ebcdf3785826b3a84ca389b223ad1e308ee4998ba20f64f90a80588268eb7e95",
}

def rpc(method, params=None, enabled=True):
    message = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        message["params"] = params
    status, response = dispatch(message, enable_general=enabled)
    assert status == 200
    return response

def invoke(args):
    reply = rpc("tools/call", {"name": "recommend", "arguments": args})["result"]
    return reply, json.loads(reply["content"][0]["text"])

def normalized(value):
    value = json.loads(json.dumps(value, allow_nan=False))
    for method in value["methods"]:
        method.pop("search_seconds", None)
    return value

def origins(*names):
    return [{"id": "p" + str(i), "station": name, "mode": "transit"}
            for i, name in enumerate(names)]

class GeneralMCPTests(unittest.TestCase):
    def parity(self, request):
        expected = standalone_run(dict(request, workflow="target_catalog",
                                       provider="subway_etl_graph", target_provider="station"))
        # Prove that the remote call cannot reload the graph.
        with patch.object(StaticTransitGraphProvider, "load", side_effect=AssertionError("graph reloaded")):
            reply, data = invoke(dict(request, test_nonce="parity"))
        self.assertFalse(reply.get("isError"), data)
        self.assertEqual(data["test_nonce"], "parity")
        self.assertEqual(data["schema_version"], 1)
        self.assertTrue(data["request_id"])
        self.assertEqual(data["source_commit"], SOURCE)
        self.assertEqual(data["dataset"]["id"], GRAPH.metadata["dataset_id"])
        self.assertEqual(data["dataset"]["upstream_commit"], GRAPH.metadata["upstream_commit"])
        self.assertEqual(data["ranking_sha256"], hashlib.sha256(canonical(ranking_projection(expected))).hexdigest())
        self.assertEqual(len(data["dataset"]["sha256"]), 64)
        self.assertEqual(normalized(data["result"]), normalized(expected))
        self.assertEqual(data["result"]["route_computations"], len(request["origins"]))
        self.assertEqual(data["result"]["origins"], [o["id"] for o in request["origins"]])
        self.assertTrue(all(x["commercial"]["status"] == "unknown"
                            for x in data["result"]["meeting_regions"]))
        selected = data["result"]["meeting_regions"]
        self.assertEqual(len({x["target"]["target_id"] for x in selected}), len(selected))
        self.assertTrue(all(len(x["route_details"]) == len(request["origins"]) for x in selected))
        self.assertEqual(normalized(attach_commercial(data["result"])), normalized(data["result"]))
        print("full MCP response", len(canonical(data)), "bytes", data["ranking_sha256"])
        return data

    def test_fixed_raw_adjusted(self):
        for weight, digest in HASHES.items():
            with self.subTest(weight=weight):
                data = self.parity(dict(REQUEST, graph_weight=weight))
                self.assertEqual(data["ranking_sha256"], digest)
                self.assertEqual(data["result"]["catalog_count"], 659)
                self.assertEqual([m["status"] for m in data["result"]["methods"]],
                                 ["ok", "partial", "ok", "ok"])

    def test_other_phase2_regressions(self):
        for names in (("홍대입구역", "강남역", "정자역"), ("서울역", "잠실역", "수원역")):
            for weight in HASHES:
                for policy in ("sample", "benchmark"):
                    with self.subTest(names=names, weight=weight, policy=policy):
                        self.parity({"origins": origins(*names), "graph_weight": weight,
                                     "reference_policy": policy})

    def test_custom_options_and_duplicate_station(self):
        self.parity({"origins": origins("군자역", "군자역", "건대입구역"),
                     "reference_policy": "explicit", "mean_cap": 1800,
                     "reference_size": 12, "refinement_budget": 40, "top_k": 3,
                     "max_cost": 2000, "meeting_radius_m": 350,
                     "commercial_region_budget": 2, "commercial_purpose": "dinner",
                     "commercial_categories": ["restaurant"]})

    def test_station_id_and_coordinate_resolution(self):
        a, b = GRAPH.catalog.targets[:2]
        self.parity({"origins": [{"id": "x", "mode": "transit", "station_target_id": a.target_id},
                                 {"id": "y", "mode": "transit", "station_target_id": b.target_id,
                                  "lat": b.point.lat, "lon": b.point.lon}]})

    def test_errors(self):
        good = origins("강남역", "정자역")
        scenarios = [
            ({"origins": origins("not-a-station", "정자역")}, "station_not_found"),
            ({"origins": [dict(good[0], mode="driving"), good[1]]}, "graph_origin_unsupported"),
            ({"origins": [good[0], dict(good[1], id=good[0]["id"])]}, "invalid_input"),
            ({"origins": good, "top_k": True}, "invalid_input"),
            ({"origins": good, "graph_weight": "bad"}, "invalid_input"),
            ({"origins": good, "reference_policy": "explicit"}, "invalid_input"),
            ({"origins": good, "costs": []}, "invalid_input"),
            ({"origins": good, "commercial": {}}, "invalid_input"),
            ({"origins": [dict(good[0], lat=37.5), good[1]]}, "invalid_input"),
        ]
        counts = Counter(t.name for t in GRAPH.catalog.targets)
        ambiguous = next((name for name, n in counts.items() if n > 1), None)
        self.assertIsNotNone(ambiguous)
        scenarios.append(({"origins": origins(ambiguous, "정자역")}, "station_ambiguous"))
        scenarios.extend([({"origins": good, "provider": "geometry"}, "provider_unsupported"),
                          ({"origins": good, "mean_cap": 5, "reference_policy": "benchmark"}, "invalid_input"),
                          ({"origins": good, "commercial_categories": ["cafe", "cafe"]}, "invalid_input"),
                          ({"origins": good, "mean_slack": -1}, "invalid_input"),
                          ({"origins": []}, "invalid_input")])
        _, ambiguity = invoke({"origins": origins(ambiguous, "정자역")})
        selector = ambiguity["details"]["candidates"][0]
        selected = self.parity({"origins": [{"id": "x", "mode": "transit", "station_target_id": selector}, good[1]]})
        self.assertEqual(selected["result"]["origin_resolution"][0]["station_target_id"], selector)
        for args, code in scenarios:
            with self.subTest(code=code):
                reply, data = invoke(args)
                self.assertTrue(reply.get("isError"), data)
                self.assertEqual(data["code"], code)
                self.assertNotIn("result", data)

    def test_protocol_gate(self):
        self.assertEqual([t["name"] for t in rpc("tools/list", enabled=False)["result"]["tools"]],
                         ["recommend_fixed"])
        self.assertEqual([t["name"] for t in rpc("tools/list")["result"]["tools"]],
                         ["recommend_fixed", "recommend"])
        self.assertIn("error", rpc("tools/call", {"name": "recommend", "arguments": {}}, enabled=False))
        self.assertEqual(rpc("initialize", {"protocolVersion": "2025-11-25"})["result"]["protocolVersion"],
                         "2025-11-25")

if __name__ == "__main__":
    unittest.main(verbosity=2)
