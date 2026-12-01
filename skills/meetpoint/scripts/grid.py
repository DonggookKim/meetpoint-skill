from core import ranking, result
from spatial import regions

def grid_search(evaluator,lattice,mean_slack=0.2,limit=5):
    rows = {k:evaluator.evaluate(lattice.point(k)) for k in lattice.keys()}
    complete = sum("mean" in r for r in rows.values())
    eligible = ranking(rows.values(),mean_slack)
    found,count = regions(rows,eligible,lattice,limit=limit)
    status = "ok" if complete == len(rows) else ("partial" if complete else "unsupported")
    return result("A",status,found,reason=None if status=="ok" else "incomplete route evidence",
                  evaluated=len(rows),complete=complete,eligible=len(eligible),region_count=count,
                  domain="finite local lattice; no global optimum"),rows
