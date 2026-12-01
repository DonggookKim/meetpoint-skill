"""Refine spatially distinct promising coarse seeds within a fixed evaluation budget."""
from core import ranking, result, number
from spatial import regions

def hierarchical_search(evaluator,lattice,coarse,mean_slack=0.2,budget=256,limit=5):
    if not evaluator.provider.arbitrary:
        return result("B","unsupported",reason="provider cannot evaluate adaptive coordinates")
    if isinstance(budget,bool) or not isinstance(budget,int) or not 1<=budget<=4096:
        raise ValueError("invalid refinement budget")
    eligible=ranking(coarse.values(),mean_slack)
    if not eligible:
        return result("B","unsupported",reason="no complete coarse observations")
    # Multiple spatially separated seeds, then refine each in round-robin order.
    by_id={r["point"]["id"]:k for k,r in coarse.items()}
    seeds=[]
    for row in eligible:
        k=by_id[row["point"]["id"]]
        if all(max(abs(k[0]-p[0]),abs(k[1]-p[1]))>=2 for p in seeds):
            seeds.append(k)
        if len(seeds)>=8:
            break
    # Reserve one additional exploration seed outside the best neighborhoods.
    for k in sorted(coarse,key=lambda k:(-min(max(abs(k[0]-p[0]),abs(k[1]-p[1])) for p in seeds),k)):
        if k not in seeds:
            seeds.append(k)
            break
    factor=4
    offsets=sorted(((i,j) for i in range(-2,3) for j in range(-2,3)),
                   key=lambda k:(abs(k[0])+abs(k[1]),k))
    a,b,c,d=lattice.bounds
    fine={}
    before=len(evaluator.cache)
    exhausted=False
    for dx,dy in offsets:
        for i,j in seeds:
            k=(i*factor+dx,j*factor+dy)
            if not (a*factor<=k[0]<=b*factor and c*factor<=k[1]<=d*factor) or k in fine:
                continue
            # Reuse coarse observation at coincident centers; IDs and coordinates are identical.
            if k[0]%factor==0 and k[1]%factor==0:
                row=coarse[(k[0]//factor,k[1]//factor)]
            else:
                if len(evaluator.cache)-before>=budget:
                    exhausted=True
                    continue
                row=evaluator.evaluate(lattice.point(k,factor))
            fine[k]=row
    accepted=ranking(fine.values(),mean_slack)
    found,count=regions(fine,accepted,lattice,factor=factor,limit=limit)
    return result("B","partial" if exhausted else "ok",found,
                  reason="refinement budget exhausted" if exhausted else None,
                  evaluated=len(fine),complete=sum("mean" in r for r in fine.values()),
                  new_evaluations=len(evaluator.cache)-before,region_count=count,
                  seed_count=len(seeds),resolution_m=lattice.step/factor,
                  domain="sampled neighborhoods; may miss disconnected or narrow optima")
