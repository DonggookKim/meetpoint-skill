"""Local MCP protocol and real engine parity; run after prepare_runtime.py."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/"src"))
from mcp_probe import dispatch,TOOL

def call(method, params=None, id=1, *, allow_general=False):
    msg={"jsonrpc":"2.0","method":method,"id":id}
    if params is not None: msg["params"]=params
    status,res=dispatch(msg, allow_general=allow_general)
    assert status==200
    return res

assert call("initialize",{"protocolVersion":"2025-11-25"})["result"]["protocolVersion"]=="2025-11-25"
assert dispatch({"jsonrpc":"2.0","method":"notifications/initialized"})==(202,None)
assert call("tools/list")["result"]["tools"]==[TOOL]
assert "error" in call("tools/call",{"name":"recommend_fixed","arguments":{"weight":"bad"}})
assert "error" in call("tools/call",{"name":"recommend_fixed","arguments":{"origins":["other"]}})
for w,h in [("adjusted","aba6428da6fb0657c3db98fb8755cbb02a9c7d706ecbfc5d9faf93db809223a4"),("raw","ebcdf3785826b3a84ca389b223ad1e308ee4998ba20f64f90a80588268eb7e95")]:
    output=call("tools/call",{"name":"recommend_fixed","arguments":{"weight":w,"test_nonce":"local-check"}})["result"]
    assert not output.get("isError"), output
    d=json.loads(output["content"][0]["text"])
    assert d["ranking_sha256"]==h and d["test_nonce"]=="local-check"
    assert d["catalog_count"]==659 and d["route_computations"]==4
    assert [m["status"] for m in d["methods"]]==["ok","partial","ok","ok"]
    print(w, "MCP result parity",h)


# General recommendation is invisible and uncallable unless explicitly enabled.
from collections import Counter
from unittest.mock import patch
from mcp_recommend import TOOL as GENERAL_TOOL
from probe import REQUEST, SOURCE, canonical, ranking_projection
from split_probe import GRAPH
from phase2_orchestrator import run, attach_commercial
from station_providers import StaticTransitGraphProvider
import hashlib

assert "error" in call("tools/call", {"name": "recommend", "arguments": REQUEST})
assert call("tools/list", allow_general=True)["result"]["tools"] == [TOOL, GENERAL_TOOL]

def general(args, *, expected_error=None):
    response = call("tools/call", {"name": "recommend", "arguments": args},
                    allow_general=True)["result"]
    data = json.loads(response["content"][0]["text"])
    if expected_error:
        assert response.get("isError") and data["code"] == expected_error, data
    else:
        assert not response.get("isError"), data
        assert data["source_commit"] == SOURCE and data["schema_version"] == "1"
        assert data["dataset"]["dataset_id"] == GRAPH.metadata["dataset_id"]
        assert len(data["dataset"]["runtime_manifest_sha256"]) == 64
    return data

def normalized(output):
    # Only measured search durations are nondeterministic in this in-process comparison.
    output = json.loads(json.dumps(output, ensure_ascii=False, allow_nan=False))
    for method in output["methods"]:
        method.pop("search_seconds", None)
    return output

def station_request(names, **options):
    return {"origins": [{"id": "person-" + str(i), "station": name, "mode": "transit"}
                        for i, name in enumerate(names)], **options}

def parity(request, digest=None):
    full = dict(request, workflow="target_catalog", provider="subway_etl_graph", target_provider="station")
    original = run(full)
    with patch.object(StaticTransitGraphProvider, "load", side_effect=AssertionError("unexpected graph reload")):
        remote = general(dict(request, test_nonce="parity"))
    actual = remote["result"]
    assert normalized(original) == normalized(actual), "full Phase 2 result differs"
    assert remote["test_nonce"] == "parity"
    assert remote["ranking_sha256"] == hashlib.sha256(canonical(ranking_projection(original))).hexdigest()
    if digest:
        assert remote["ranking_sha256"] == digest
    assert actual["route_computations"] == len(request["origins"])
    assert actual["origins"] == [r["id"] for r in request["origins"]]
    assert len({x["target"]["target_id"] for x in actual["meeting_regions"]}) == len(actual["meeting_regions"])
    assert all(len(x["route_details"]) == len(request["origins"]) for x in actual["meeting_regions"])
    assert normalized(attach_commercial(actual)) == normalized(actual)
    print("full parity", remote["ranking_sha256"], len(canonical(remote)), "bytes")
    return actual

for weight, digest in [
    ("adjusted", "aba6428da6fb0657c3db98fb8755cbb02a9c7d706ecbfc5d9faf93db809223a4"),
    ("raw", "ebcdf3785826b3a84ca389b223ad1e308ee4998ba20f64f90a80588268eb7e95"),
]:
    parity(dict(REQUEST, graph_weight=weight), digest)
    for names in [("홍대입구역", "강남역", "정자역"), ("서울역", "잠실역", "수원역")]:
        for policy in ("sample", "benchmark"):
            parity(station_request(names, graph_weight=weight, reference_policy=policy))

# Additional combinations, repeat origin station (different IDs), selected region/options.
parity(station_request(("사당역", "사당역"), graph_weight="raw",
                       mean_cap=5000, reference_policy="explicit", top_k=2,
                       reference_size=8, refinement_budget=32, max_cost=3000,
                       meeting_radius_m=300, commercial_region_budget=1,
                       commercial_purpose="dinner", commercial_categories=["restaurant"]))
parity(station_request(("강남역", "정자역", "잠실역", "군자역", "야탑역"),
                       commercial_region_budget=0))

req = station_request(("사당역", "야탑역"))
general(station_request(("존재하지않는역", "야탑역")), expected_error="station_not_found")
general({"origins": [dict(req["origins"][0], mode="driving"), req["origins"][1]]},
        expected_error="graph_origin_unsupported")
general({"origins": [dict(req["origins"][0], id="same"), dict(req["origins"][1], id="same")]},
        expected_error="invalid_request")
for extra in ({"top_k": True}, {"top_k": 51}, {"graph_weight": "bad"},
              {"reference_policy": "explicit"}, {"mean_cap": 5, "reference_policy": "benchmark"},
              {"mean_slack": -1}, {"commercial_categories": ["cafe", "cafe"]},
              {"commercial": {}}, {"evidence": []}):
    general(dict(req, **extra), expected_error="invalid_request")
general(dict(req, provider="geometry"), expected_error="provider_unsupported")
general({"origins": []}, expected_error="invalid_request")
general({"origins": [dict(req["origins"][0], lat=37), req["origins"][1]]}, expected_error="invalid_request")

names = Counter(t.name for t in GRAPH.catalog.targets)
ambiguous = next(name for name, count in sorted(names.items()) if count > 1)
amb = general(station_request((ambiguous, "사당역")), expected_error="station_ambiguous")
assert len(amb["details"]["candidates"]) > 1
selector = amb["details"]["candidates"][0]
selected = parity({"origins": [{"id": "A", "station_target_id": selector, "mode": "transit"},
                               {"id": "B", "station": "사당역", "mode": "transit"}]})
assert selected["origin_resolution"][0]["station_target_id"] == selector
print("General MCP schema, errors, gate and original full-result comparisons passed")
