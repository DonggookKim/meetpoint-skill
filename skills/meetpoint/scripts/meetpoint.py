"""Phase 1 entry point. Pass structured JSON using --input or stdin."""
import argparse
import json
import sys
from pathlib import Path
from core import parse_origins, GeometryProvider, EvidenceProvider, Evaluation, result
from spatial import Lattice
from grid import grid_search
from hierarchical import hierarchical_search
from isochrone import isochrone_search

def run(request):
    origins = parse_origins(request["origins"])
    provider_name = request.get("provider","geometry")
    if provider_name == "geometry":
        provider = GeometryProvider()
    elif provider_name == "web_evidence":
        provider = EvidenceProvider(origins, request.get("evidence",[]),request["time_basis"])
    else:
        raise ValueError("unknown provider")
    e = Evaluation(origins,provider)
    lattice = Lattice(origins,request.get("step_m",1000),request.get("margin_m",2000))
    if request.get("prepare_only"):
        return {"provider":provider_name,"candidates":[lattice.point(k).__dict__ for k in lattice.keys()]}
    a,rows = grid_search(e,lattice,request.get("mean_slack",0.2))
    b = hierarchical_search(e,lattice,rows,request.get("mean_slack",0.2),request.get("refinement_budget",256))
    c = isochrone_search(e,lattice,rows,request.get("max_cost"),request.get("mean_slack",0.2))
    return {"provider":provider_name,"origins":[o.point.id for o in origins],"unit":provider.unit,
            "methods":[a,b,c,result("D","not_implemented")],
            "unique_evaluations":len(e.cache)}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input",type=Path)
    args=p.parse_args()
    try:
        req=json.loads(args.input.read_text(encoding="utf-8")) if args.input else json.load(sys.stdin)
        print(json.dumps(run(req),ensure_ascii=False,allow_nan=False))
    except (ValueError,KeyError,TypeError,OSError) as exc:
        print(json.dumps({"status":"error","reason":str(exc)},ensure_ascii=False))
        return 2
    return 0

if __name__=="__main__":
    sys.exit(main())
