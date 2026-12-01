"""Station-only static transit provider and finite graph search."""
import json
from pathlib import Path
from core import Point, Cost, haversine, coord, ranking, result, number
from smoke import shortest

ASSETS = Path(__file__).resolve().parents[1]/"assets"

class StaticTransitProvider:
    name="static_transit_demo"
    unit="s"
    arbitrary=False
    time_basis="illustrative_station_running_time_only"

    def __init__(self, origins):
        data=json.loads((ASSETS/"sinbundang-demo.json").read_text(encoding="utf-8"))
        geo=json.loads((ASSETS/"sinbundang-demo-coordinates.json").read_text(encoding="utf-8"))
        if data["dataset_id"]!=geo["dataset_id"] or set(data["stations"])!=set(geo["coordinates"]):
            raise ValueError("static dataset mismatch")
        self.points={s:Point("station:"+s,*coord(*geo["coordinates"][s]),station=s) for s in data["stations"]}
        self.graph={s:[] for s in self.points}
        for a,b,w in data["edges"]:
            if number(w)<=0:
                raise ValueError("invalid graph edge")
            self.graph[a].append((b,w))
            self.graph[b].append((a,w))
        self.distances={}
        for o in origins:
            if o.mode!="transit" or o.point.station not in self.points:
                raise ValueError("static demo requires named stations and transit for every participant")
            if haversine(o.point.xy,self.points[o.point.station].xy)>100:
                raise ValueError("origin must match bundled station coordinates; no access walking modeled")
            if o.point.station not in self.distances:
                self.distances[o.point.station]=shortest(self.graph,o.point.station)
        self.source=data["dataset_id"]

    def cost(self,origin,target):
        if target.station not in self.points or target.xy!=self.points[target.station].xy:
            return Cost(None,self.unit,"unsupported",self.source,self.time_basis)
        value=self.distances.get(origin.point.station,{}).get(target.station)
        return Cost(value,self.unit,"ok" if value is not None else "unreachable",self.source,self.time_basis)

def station_regions(rows,limit=5):
    # A station is a discrete candidate, not a measured catchment polygon.
    return [{"region_id":r["point"]["id"],"representative":r,
             "boundary_kind":"station_point_only","station_count":1} for r in rows[:limit]]

def graph_search(evaluator,mean_slack=0.2,limit=5):
    provider=evaluator.provider
    if not isinstance(provider,StaticTransitProvider):
        return result("D","unsupported",reason="no compatible transport graph"),[]
    rows=[evaluator.evaluate(p) for p in provider.points.values()]
    eligible=ranking(rows,mean_slack)
    return result("D","ok",station_regions(eligible,limit),
                  evaluated=len(rows),complete=sum("mean" in r for r in rows),
                  region_count=len(eligible),domain="six illustrative stations; no waiting/access or continuous optimum"),rows

def graph_isochrone(evaluator,rows,max_cost=None,limit=5):
    complete=[r for r in rows if "mean" in r]
    if not complete:
        return result("C","unsupported",reason="no shared reachable stations")
    threshold=min(r["maximum"] for r in complete)*1.2 if max_cost is None else number(max_cost)
    if threshold<0:
        raise ValueError("negative reachability threshold")
    reachable=sorted((r for r in complete if r["maximum"]<=threshold+1e-9),
                     key=lambda r:(r["sd"],r["mean"],r["maximum"],r["point"]["id"]))
    return result("C","ok",station_regions(reachable,limit),threshold=threshold,unit="s",
                  threshold_policy="explicit" if max_cost is not None else "1.2_times_sampled_minimax",
                  evaluated=len(rows),complete=len(complete),reachable_count=len(reachable),
                  region_count=len(reachable),domain="discrete shared station reachability, not continuous area")
