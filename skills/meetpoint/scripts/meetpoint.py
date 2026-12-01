"""Phase 1 entry point. Pass structured JSON using --input or stdin."""
import argparse
import json
import sys
from pathlib import Path
from core import parse_origins, GeometryProvider, EvidenceProvider, Evaluation, result
from contracts import ProviderError
from spatial import Lattice
from grid import grid_search
from hierarchical import hierarchical_search
from isochrone import isochrone_search
from graph import StaticTransitProvider, graph_search, graph_isochrone

def run(request):
    workflow = request.get("workflow")
    if workflow == "target_catalog" or request.get("provider") == "subway_etl_graph":
        from phase2_orchestrator import run as run_phase2
        return run_phase2(request)
    if workflow not in (None, "legacy"):
        raise ValueError("unknown workflow")
    origins = parse_origins(request["origins"])
    provider_name = request.get("provider","geometry")
    if provider_name == "geometry":
        provider = GeometryProvider()
    elif provider_name == "web_evidence":
        provider = EvidenceProvider(origins, request.get("evidence",[]),request["time_basis"])
    elif provider_name == "static_transit":
        provider = StaticTransitProvider(origins)
    else:
        raise ValueError("unknown provider")
    e = Evaluation(origins,provider)
    if provider_name == "static_transit":
        if request.get("prepare_only"):
            return {"provider":provider_name,"candidates":[p.__dict__ for p in provider.points.values()]}
        d,rows=graph_search(e,request.get("mean_slack",0.2))
        c=graph_isochrone(e,rows,request.get("max_cost"))
        methods=[result("A","unsupported",reason="station-only provider"),result("B","unsupported",reason="station-only provider"),c,d]
        return {"provider":provider_name,"origins":[o.point.id for o in origins],"unit":provider.unit,
                "methods":methods,"unique_evaluations":len(e.cache)}
    lattice = Lattice(origins,request.get("step_m",1000),request.get("margin_m",2000))
    if request.get("prepare_only"):
        return {"provider":provider_name,"candidates":[lattice.point(k).__dict__ for k in lattice.keys()]}
    a,rows = grid_search(e,lattice,request.get("mean_slack",0.2))
    b = hierarchical_search(e,lattice,rows,request.get("mean_slack",0.2),request.get("refinement_budget",256))
    c = isochrone_search(e,lattice,rows,request.get("max_cost"),request.get("mean_slack",0.2))
    return {"provider":provider_name,"origins":[o.point.id for o in origins],"unit":provider.unit,
            "methods":[a,b,c,result("D","unsupported",reason="no compatible transport graph")],
            "unique_evaluations":len(e.cache)}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input",type=Path)
    args=p.parse_args()
    try:
        req=json.loads(args.input.read_text(encoding="utf-8")) if args.input else json.load(sys.stdin)
        print(json.dumps(run(req),ensure_ascii=False,allow_nan=False))
    except ProviderError as exc:
        print(json.dumps(exc.as_dict(),ensure_ascii=False))
        return 2
    except (ValueError,KeyError,TypeError,OSError) as exc:
        print(json.dumps({"status":"error","reason":str(exc)},ensure_ascii=False))
        return 2
    return 0

if __name__=="__main__":
    sys.exit(main())
