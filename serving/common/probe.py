"""Fixed, read-only benchmark. No engine source modifications."""
import hashlib
import json
import platform
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
SOURCE = (ROOT / "source-commit.txt").read_text(encoding="utf-8").strip()
PATHS = ("ping", "environment", "assets", "graph", "routes", "recommend")
REQUEST = {
    "workflow": "target_catalog", "provider": "subway_etl_graph",
    "target_provider": "station", "mean_slack": 0.2, "top_k": 5,
    "reference_policy": "sample",
    "origins": [{"id": x, "station": s, "mode": "transit"}
                for x, s in zip("ABCD", ("사당역", "야탑역", "왕십리역", "군자역"))],
}
calls = 0

def canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode()

def ranking_projection(out):
    # Stable costs and rankings; not arbitrary tied route paths or timing fields.
    return {"unit": out["unit"], "provider": out["provider"],
            "catalog_count": out["catalog_count"], "reference": out["reference"],
            "route_computations": out["route_computations"],
            "methods": [{"method": m["method"], "status": m["status"],
                         "regions": [{"target_id": r["target_id"],
                                      "representative": r["representative"]}
                                     for r in m["regions"]]}
                        for m in out["methods"]]}

def run_probe(stage, weight="adjusted"):
    global calls
    calls += 1
    started = perf_counter()
    times = {}
    def timed(name, f):
        begin = perf_counter()
        try:
            return f()
        finally:
            times[name] = round((perf_counter()-begin)*1000, 3)
    base = {"stage": stage, "source_commit": SOURCE, "weight": weight,
            "isolate_calls": calls, "timings_ms": times}
    try:
        if stage not in PATHS or weight not in ("raw", "adjusted"):
            raise ValueError("invalid probe or weight")
        if stage == "ping":
            data = {"message": "Python executed"}
        elif stage == "environment":
            nx = timed("networkx_import", lambda: __import__("networkx"))
            data = {"python": sys.version, "platform": sys.platform,
                    "machine": platform.machine(), "networkx": nx.__version__}
        elif stage == "assets":
            def verify():
                manifest = json.loads((ROOT/"runtime-manifest.json").read_text())
                for path, expected in manifest["files"].items():
                    raw = (ROOT/path).read_bytes()
                    if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
                        raise ValueError("integrity mismatch: " + path)
                return {"verified_files": len(manifest["files"])}
            data = timed("verify_assets_and_scripts", verify)
        elif stage in ("graph", "routes"):
            from station_providers import StaticTransitGraphProvider, GraphDistanceProvider, StationTargetProvider
            from phase2_orchestrator import _resolve
            graph = timed("graph_load", lambda: StaticTransitGraphProvider().load())
            data = {"nodes": len(graph.graph), "edges": graph.graph.number_of_edges(),
                    "targets": len(graph.catalog.targets)}
            if stage == "routes":
                origins, resolved = timed("resolve", lambda: _resolve(REQUEST, graph))
                provider = timed("shortest_paths", lambda: GraphDistanceProvider(graph, resolved, weight))
                catalog = StationTargetProvider(graph).discover()
                data.update(route_computations=provider.route_computations,
                            shared_reachable=len(provider.reachable_target_ids()),
                            origin_target_ids=[r.station_target_id for r in resolved])
                def all_costs():
                    count = 0
                    for target in catalog.targets:
                        costs = [provider.cost(o, target.point) for o in origins]
                        if all(c.status == "ok" for c in costs): count += 1
                    return count
                data["complete_targets"] = timed("all_target_costs", all_costs)
        else:
            from meetpoint import run
            out = timed("engine_run", lambda: run(dict(REQUEST, graph_weight=weight)))
            projection = ranking_projection(out)
            data = {"ranking_sha256": hashlib.sha256(canonical(projection)).hexdigest(),
                    "ranking": projection, "result": out}
        base.update(status="ok", data=data)
    except Exception as exc:
        base.update(status="error", error_type=type(exc).__name__, error=str(exc))
    base["python_elapsed_ms"] = round((perf_counter()-started)*1000, 3)
    return base
