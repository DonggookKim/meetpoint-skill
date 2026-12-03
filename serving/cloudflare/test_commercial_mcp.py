"""Real engine commercial parity and stateless MCP trust boundary."""
import base64
from copy import deepcopy
import hashlib
import json
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from commercial_mcp import issue_context, execute, TTL_SECONDS, MAX_SEARCHES, MAX_OBSERVATIONS
from contracts import ProviderError
from mcp_probe import dispatch
from phase2_orchestrator import attach_commercial
from probe import REQUEST, SOURCE, canonical, ranking_projection
from recommend import DATASET

# Deterministic synthetic test-only key. Never configure this in a Worker.
KEY = "test-only-signing-key-not-for-deployment"
EMPTY = {"evidence_kind": "fixture", "searches": [], "observations": []}


def rpc(method, params=None, enabled=True, key=KEY):
    message = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        message["params"] = params
    status, response = dispatch(message, enable_general=enabled, commercial_key=key)
    assert status == 200
    return response


def call(name, args, key=KEY):
    reply = rpc("tools/call", {"name": name, "arguments": args}, key=key)["result"]
    return reply, json.loads(reply["content"][0]["text"])


def normalized(obj):
    return json.loads(json.dumps(obj, allow_nan=False))


class CommercialMCPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        reply, cls.original = call("recommend", dict(REQUEST, commercial_region_budget=1, response_detail="full"))
        assert not reply.get("isError"), cls.original
        cls.out = cls.original["result"]
        cls.token = cls.original["commercial_context"]["token"]
        cls.region = cls.out["commercial_search_plan"]["regions"][0]
        cls.rid = cls.region["region_id"]
        cls.center = cls.region["boundary"]["center"]

    def evidence(self):
        searches = [{"query_id": "q1", "region_id": self.rid, "category": "restaurant",
                     "query": "synthetic test restaurant", "status": "ok"},
                    {"query_id": "q2", "region_id": self.rid, "category": "cafe",
                     "query": "synthetic test cafe", "status": "ok"}]
        observations = [
            {"observation_id": "o1", "query_id": "q1", "region_id": self.rid,
             "category": "restaurant", "name": "fixture restaurant", "source": "https://example.org/fixture",
             "evidence": "synthetic test only", **self.center, "coordinate_source": "https://example.org/coordinates"},
            {"observation_id": "o2", "query_id": "q2", "region_id": self.rid,
             "category": "cafe", "name": "fixture cafe", "source": "https://example.org/fixture",
             "evidence": "synthetic test only"},
            {"observation_id": "o3", "query_id": "q2", "region_id": self.rid,
             "category": "cafe", "name": "fixture outside", "source": "https://example.org/fixture",
             "evidence": "synthetic test only", "lat": 0, "lon": 0,
             "coordinate_source": "https://example.org/coordinates"},
        ]
        return {"evidence_kind": "fixture", "searches": searches, "observations": observations}

    def assert_error(self, args, code, key=KEY):
        reply, data = call("attach_commercial", args, key)
        self.assertTrue(reply.get("isError"), data)
        self.assertEqual(data["code"], code)
        self.assertNotIn("commercial_patch", data)

    def args(self, commercial=None, token=None):
        return {"context_token": self.token if token is None else token,
                "commercial": deepcopy(EMPTY if commercial is None else commercial)}

    def test_discovery_and_presentation_metadata(self):
        # Check the actual advertised tool list, not model selection (client eval is separate).
        tools = {t["name"]: t for t in rpc("tools/list")["result"]["tools"]}
        general = tools["recommend"]["description"]
        fixed = tools["recommend_fixed"]["description"]
        commercial = tools["attach_commercial"]["description"]
        for phrase in ("Use this when", "약속 장소", "fair or efficient",
                       "even the fixed four stations", "run recommend anew",
                       "no fallback", "Compact default", "Full only",
                       "Default reply", "not live times", "never display token"):
            self.assertIn(phrase, general)
        for phrase in ("explicitly requested", "Never use for ordinary", "use recommend instead"):
            self.assertIn(phrase, fixed)
        for phrase in ("real source-linked", "never invent coordinates",
                       "partial", "unknown", "without rerouting", "never expose the token"):
            self.assertIn(phrase, commercial)
        # These assert advertised client guidance, not independently verified web provenance.
        for phrase in ("actually call native web search", "Never simulate searches",
                       "skip attach_commercial", "commercial remains unknown",
                       "never fake observations", "even without verified coordinates"):
            self.assertIn(phrase, general)
        for phrase in ("REQUIRED: actually call native web search",
                       "Do not call this tool for an unexecuted search",
                       "Never simulate search", "source URLs, citations",
                       "Missing verified coordinates alone", "without fake observations",
                       "does not prove actual web execution"):
            self.assertIn(phrase, commercial)
        props = tools["recommend"]["inputSchema"]["properties"]
        self.assertEqual(props["response_detail"]["default"], "compact")
        self.assertEqual(props["origins"]["items"]["properties"]["mode"]["enum"], ["transit"])
        self.assertEqual(set(tools["attach_commercial"]["inputSchema"]["required"]),
                         {"context_token", "commercial"})

    def test_protocol_gate_and_disabled_recommend(self):
        def names(enabled, key):
            return [t["name"] for t in rpc("tools/list", enabled=enabled, key=key)["result"]["tools"]]
        self.assertEqual(names(False, KEY), ["recommend_fixed"])
        self.assertEqual(names(True, None), ["recommend_fixed", "recommend"])
        self.assertEqual(names(True, "short"), ["recommend_fixed", "recommend"])
        self.assertEqual(names(True, KEY), ["recommend_fixed", "recommend", "attach_commercial"])
        self.assertIn("error", rpc("tools/call", {"name": "attach_commercial", "arguments": self.args()}, key=None))
        reply, result = call("recommend", REQUEST, key=None)
        self.assertFalse(reply.get("isError"), result)
        self.assertNotIn("commercial_context", result)
        self.assertEqual(result["ranking_sha256"], self.original["ranking_sha256"])

    def test_full_patch_matches_original_no_travel(self):
        evidence = self.evidence()
        expected = normalized(attach_commercial(self.out, evidence))
        # Patching all travel entry points proves the second stage does not call them.
        with patch("recommend.run", side_effect=AssertionError("travel run")), \
             patch("phase2_orchestrator.run_target_search", side_effect=AssertionError("target search")), \
             patch("phase2_orchestrator.GraphDistanceProvider", side_effect=AssertionError("routing")), \
             patch("phase2_orchestrator.StaticTransitGraphProvider.load", side_effect=AssertionError("graph load")):
            reply, data = call("attach_commercial", self.args(evidence))
        self.assertFalse(reply.get("isError"), data)
        self.assertEqual(data["source_commit"], SOURCE)
        self.assertEqual(data["dataset_sha256"], DATASET["sha256"])
        self.assertEqual(data["request_id"], self.original["request_id"])
        self.assertEqual(data["ranking_sha256"], self.original["ranking_sha256"])
        self.assertNotIn("result", data)
        patched = deepcopy(self.out)
        by_region = {x["region_id"]: x["commercial"] for x in data["commercial_patch"]}
        for row in patched["meeting_regions"]:
            row["commercial"] = by_region[row["region"]["region_id"]]
        patched["commercial_stage"] = data["commercial_stage"]
        self.assertEqual(patched, expected)
        self.assertEqual(hashlib.sha256(canonical(ranking_projection(patched))).hexdigest(), data["ranking_sha256"])
        target = by_region[self.rid]
        self.assertEqual(target["status"], "partial")
        self.assertEqual(target["evidence_kind"], "fixture")
        self.assertEqual([o["location_status"] for o in target["observations"]],
                         ["inside_radius", "coordinates_unverified", "outside_radius"])
        self.assertTrue(all(x["status"] == "unknown" for rid, x in by_region.items() if rid != self.rid))
        self.assertTrue(all(row["commercial"]["status"] == "unknown" for row in self.out["meeting_regions"]))
        print("commercial token bytes", len(self.token), "request bytes", len(canonical(self.args(evidence))),
              "patch envelope bytes", len(canonical(data)))

    def test_compact_signed_handoff(self):
        reply, compact = call("recommend", dict(REQUEST, commercial_region_budget=1))
        self.assertFalse(reply.get("isError"), compact)
        self.assertEqual(compact["response_detail"], "compact")
        self.assertEqual(compact["ranking_sha256"], self.original["ranking_sha256"])
        self.assertEqual(compact["result"]["commercial_search_plan"], self.out["commercial_search_plan"])
        args = self.args(self.evidence(), token=compact["commercial_context"]["token"])
        with patch("recommend.run", side_effect=AssertionError("travel run")), \
             patch("phase2_orchestrator.run_target_search", side_effect=AssertionError("target search")), \
             patch("phase2_orchestrator.GraphDistanceProvider", side_effect=AssertionError("routing")):
            reply, data = call("attach_commercial", args)
        self.assertFalse(reply.get("isError"), data)
        self.assertEqual(data["request_id"], compact["request_id"])
        self.assertEqual(data["ranking_sha256"], compact["ranking_sha256"])
        self.assertEqual(data["dataset_sha256"], compact["dataset"]["sha256"])
        self.assertEqual({row["region_id"] for row in compact["result"]["meeting_regions"]},
                         {row["region_id"] for row in data["commercial_patch"]})
        expected = normalized(attach_commercial(self.out, self.evidence()))
        self.assertEqual({x["region_id"]: x["commercial"] for x in data["commercial_patch"]},
                         {x["region"]["region_id"]: x["commercial"] for x in expected["meeting_regions"]})
        print("signed compact response", len(canonical(compact)), "bytes")

    def test_signed_compact_two_region_size(self):
        request = dict(REQUEST, commercial_region_budget=2, graph_weight="adjusted")
        reply, compact = call("recommend", request)
        self.assertFalse(reply.get("isError"), compact)
        reply, full = call("recommend", dict(request, response_detail="full"))
        self.assertFalse(reply.get("isError"), full)
        self.assertEqual(compact["ranking_sha256"], full["ranking_sha256"])
        self.assertEqual(compact["result"]["commercial_search_plan"], full["result"]["commercial_search_plan"])
        self.assertEqual(len(compact["result"]["commercial_search_plan"]["regions"]), 2)
        self.assertTrue(compact["commercial_context"]["token"])
        compact_size, full_size = len(canonical(compact)), len(canonical(full))
        self.assertLess(compact_size, 10000)
        self.assertLess(compact_size, full_size * 0.25)
        print("signed budget=2 compact", compact_size, "bytes vs full", full_size, "bytes")

    def test_complete_and_repeat_replacement(self):
        evidence = self.evidence()
        evidence["observations"][1].update(**self.center, coordinate_source="https://example.org/coordinates")
        reply, data = call("attach_commercial", self.args(evidence))
        self.assertFalse(reply.get("isError"), data)
        row = next(x["commercial"] for x in data["commercial_patch"] if x["region_id"] == self.rid)
        self.assertEqual(row["status"], "ok")
        self.assertFalse(data["commercial_stage"]["ranking_combined"])
        reply, cleared = call("attach_commercial", self.args())
        self.assertFalse(reply.get("isError"), cleared)
        self.assertTrue(all(x["commercial"]["status"] == "unknown" for x in cleared["commercial_patch"]))
        self.assertEqual(cleared["request_id"], data["request_id"])

    def test_token_integrity_expiry_revision_and_key(self):
        body, sig = self.token.split(".")
        ctx = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        self.assertNotIn("origins", ctx)
        self.assertNotIn("methods", ctx)
        self.assertNotIn("costs", ctx)
        ctx["search_indices"] = []
        changed = base64.urlsafe_b64encode(canonical(ctx)).decode().rstrip("=")
        self.assert_error(self.args(token=changed + "." + sig), "commercial_context_invalid")
        self.assert_error(self.args(token=self.token + "x"), "commercial_context_invalid")
        self.assert_error(self.args(), "commercial_context_invalid", key="different-test-key-not-for-deployment")
        expired = issue_context(self.original, KEY, now=int(time.time()) - TTL_SECONDS - 1)["token"]
        self.assert_error(self.args(token=expired), "commercial_context_expired")
        stale = dict(self.original, source_commit="old-source")
        self.assert_error(self.args(token=issue_context(stale, KEY)["token"]), "commercial_context_stale")
        with self.assertRaises(ProviderError) as cm:
            execute(self.args(), KEY, "different-dataset")
        self.assertEqual(cm.exception.code, "commercial_context_stale")

    def test_unplanned_region_and_transport(self):
        other = next(x["region"]["region_id"] for x in self.out["meeting_regions"] if x["region"]["region_id"] != self.rid)
        evidence = self.evidence()
        evidence["searches"][0]["region_id"] = other
        self.assert_error(self.args(evidence), "commercial_region_not_planned")
        self.assert_error(dict(self.args(), costs=[]), "invalid_input")
        self.assert_error(dict(self.args(), result=self.out), "invalid_input")
        self.assert_error(self.args(dict(EMPTY, searches=[{}] * (MAX_SEARCHES + 1))), "invalid_input")
        self.assert_error(self.args(dict(EMPTY, observations=[{}] * (MAX_OBSERVATIONS + 1))), "invalid_input")
        for modification in ("unknown_category", "bad_url", "bad_coordinate", "extra_field", "missing_query"):
            evidence = self.evidence()
            row = evidence["observations"][0]
            if modification == "unknown_category":
                row["category"] = "not-requested"
            elif modification == "bad_url":
                row["source"] = "file:///secret"
            elif modification == "bad_coordinate":
                row["lat"] = True
            elif modification == "extra_field":
                row["costs"] = []
            else:
                row["query_id"] = "missing"
            self.assert_error(self.args(evidence), "invalid_input")

    def test_no_web_evidence_stays_unknown(self):
        # Empty web evidence is not evidence of a search. Ordinary no-search clients
        # should skip attach entirely; this verifies existing empty-ingestion semantics.
        self.assertTrue(all(row["commercial"]["status"] == "unknown"
                            for row in self.out["meeting_regions"]))
        reply, data = call("attach_commercial", self.args(dict(EMPTY, evidence_kind="web")))
        self.assertFalse(reply.get("isError"), data)
        self.assertEqual(data["commercial_stage"]["searched_regions"], 0)
        self.assertEqual(data["ranking_sha256"], self.original["ranking_sha256"])
        self.assertTrue(all(x["commercial"]["status"] == "unknown"
                            for x in data["commercial_patch"]))

    def test_zero_budget(self):
        reply, data = call("recommend", dict(REQUEST, commercial_region_budget=0))
        self.assertFalse(reply.get("isError"), data)
        self.assertEqual(data["result"]["commercial_search_plan"]["regions"], [])
        token = data["commercial_context"]["token"]
        reply, patch_data = call("attach_commercial", self.args(token=token))
        self.assertFalse(reply.get("isError"), patch_data)
        self.assertEqual(patch_data["commercial_stage"]["searched_regions"], 0)
        self.assertTrue(all(x["commercial"]["status"] == "unknown" for x in patch_data["commercial_patch"]))
        self.assert_error(self.args(self.evidence(), token=token), "commercial_region_not_planned")


if __name__ == "__main__":
    unittest.main(verbosity=2)
