"""Developer CI: produce actual full JSON for integration review; no live web fixtures."""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"skills/meetpoint/scripts"))
from meetpoint import run
from phase2_orchestrator import attach_commercial

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output-dir",type=Path,required=True)
    folder=p.parse_args().output_dir
    folder.mkdir(parents=True,exist_ok=True)
    scenarios={}
    for label,names,weight in (
        ("T2-raw",("홍대입구역","강남역","정자역"),"raw"),
        ("T2-adjusted",("홍대입구역","강남역","정자역"),"adjusted"),
        ("T3-adjusted",("서울역","잠실역","수원역"),"adjusted")):
        scenarios[label]={"provider":"subway_etl_graph","reference_policy":"benchmark",
                          "graph_weight":weight,"origins":[{"id":str(i),"station":n,"mode":"transit"}
                                                            for i,n in enumerate(names)]}
    scenarios["legacy-geometry"]=json.loads((ROOT/"examples/straight-line.json").read_text())
    scenarios["legacy-static"]=json.loads((ROOT/"examples/static-transit.json").read_text())
    scenarios["custom-parking-fixture"]={"workflow":"target_catalog","provider":"geometry",
        "origins":[{"id":"a","lat":37,"lon":127,"mode":"straight"},
                   {"id":"b","lat":37.02,"lon":127,"mode":"straight"}],
        "targets":[{"target_id":str(i),"type":"parking","name":"synthetic parking "+str(i),
                    "point":{"lat":37+i*.01,"lon":127},"source":{"kind":"fixture"}}
                   for i in range(3)]}
    for label,request in scenarios.items():
        out=run(request)
        if label=="custom-parking-fixture":
            region=out["commercial_search_plan"]["regions"][0]["region_id"]
            out=attach_commercial(out,{"evidence_kind":"fixture","searches":[
                {"query_id":"q","region_id":region,"category":"cafe","query":"synthetic fixture",
                 "status":"error","reason":"simulated failure only"}]})
        (folder/(label+".json")).write_text(json.dumps({"request":request,"result":out},
                  ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
