"""Sampled common reachability, not continuous network isochrones."""
from core import ranking, result, number
from spatial import regions

def isochrone_search(evaluator,lattice,rows,max_cost=None,mean_slack=0.2,limit=5):
    complete=[r for r in rows.values() if "mean" in r]
    if not complete:
        return result("C","unsupported",reason="no complete sampled travel-cost field",
                      evaluated=len(rows),complete=0)
    # Default is an explicit prototype tolerance around the sampled minimax cost.
    threshold=min(r["maximum"] for r in complete)*1.2 if max_cost is None else number(max_cost)
    if threshold<0:
        raise ValueError("negative reachability threshold")
    reachable=[r for r in complete if r["maximum"]<=threshold+1e-9]
    # Keep the reachability mask intact; use fairness/efficiency only to rank representatives.
    accepted=sorted(reachable,key=lambda r:(r["sd"],r["mean"],r["maximum"],r["point"]["id"]))
    found,count=regions(rows,accepted,lattice,limit=limit)
    status="ok" if len(complete)==len(rows) else "partial"
    return result("C",status,found,reason=None if status=="ok" else "incomplete sampled field",
                  threshold=threshold,unit=evaluator.provider.unit,threshold_policy="explicit" if max_cost is not None else "1.2_times_sampled_minimax",
                  evaluated=len(rows),complete=len(complete),reachable_count=len(reachable),region_count=count,
                  domain="sampled cell centers only; no continuous isochrone or verified boundary")
