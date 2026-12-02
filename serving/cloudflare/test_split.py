"""Run after prepare_runtime.py; compare every split cost and evaluation to original engine."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/"src"))
from split_probe import *
from probe import run_probe

for weight in ("adjusted","raw"):
    original = run_probe("recommend",weight)
    assert original["status"]=="ok", original
    matrix=[]
    for origin in ORIGIN_INDEX:
        direct=split_run("split/route",weight,origin,0,SIZE)["data"]["costs"]
        distances=split_run("split/dijkstra",weight,origin)["data"]["node_distances"]
        costs=[]
        for start in range(0,SIZE,64):
            costs.extend(split_run("split/costs",weight,origin,start,64,{"node_distances":distances})["data"]["costs"])
        assert costs==direct
        matrix.append(costs)
    full=GraphDistanceProvider(GRAPH,RESOLVED,weight)
    evaluator=Evaluation(ORIGINS,full)
    for start in range(0,SIZE,64):
        result=split_run("split/evaluate",weight,start=start,count=64,body={"costs":[r[start:start+64] for r in matrix]})["data"]["evaluations"]
        for k,row in enumerate(result,start):
            expected=evaluator.evaluate(TARGETS[k].point)
            assert row=={key:expected[key] for key in ("mean","sd","maximum") if key in expected}
    want=original["data"]["ranking_sha256"]
    assert split_run("split/prepared",weight)["data"]["ranking_sha256"]==want
    assert split_run("split/search",weight,body={"costs":matrix})["data"]["ranking_sha256"]==want
    print(weight,"659 targets, four vectors, all evaluations and A-D ranking match",want)
