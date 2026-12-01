"""Local metric lattice and connected components, for bounded regional searches."""
import math
from core import Point, R, number, MAX_CANDIDATES

class Lattice:
    def __init__(self, origins, step=1000, margin=2000):
        self.lat = sum(o.point.lat for o in origins)/len(origins)
        self.lon = sum(o.point.lon for o in origins)/len(origins)
        self.scale = math.cos(math.radians(self.lat))
        self.step, margin = number(step), number(margin)
        if self.step <= 0 or margin < 0 or abs(self.lat) > 75:
            raise ValueError("invalid local grid parameters")
        xy = [self.project(o.point) for o in origins]
        if max(abs(v) for p in xy for v in p) + margin > 200000:
            raise ValueError("local grid supports regional domains within 200 km")
        self.bounds = (math.floor((min(x for x,y in xy)-margin)/self.step),
                       math.ceil((max(x for x,y in xy)+margin)/self.step),
                       math.floor((min(y for x,y in xy)-margin)/self.step),
                       math.ceil((max(y for x,y in xy)+margin)/self.step))
        if self.count > MAX_CANDIDATES:
            raise ValueError("grid too large; increase step or reduce margin")

    def project(self, p):
        return (math.radians(p.lon-self.lon)*R*self.scale,
                math.radians(p.lat-self.lat)*R)

    @property
    def count(self):
        a,b,c,d = self.bounds
        return (b-a+1)*(d-c+1)

    def keys(self):
        a,b,c,d = self.bounds
        return [(i,j) for i in range(a,b+1) for j in range(c,d+1)]

    def point(self, key, factor=1):
        i,j = key
        return Point(f"grid:{i}/{factor}:{j}/{factor}", self.lat+math.degrees(j*self.step/factor/R),
                     self.lon+math.degrees(i*self.step/factor/(R*self.scale)))

def components(keys):
    remaining = set(keys)
    groups = []
    while remaining:
        seed = min(remaining)
        remaining.remove(seed)
        group, queue = [seed], [seed]
        while queue:
            i,j = queue.pop()
            for k in [(i-1,j),(i+1,j),(i,j-1),(i,j+1)]:
                if k in remaining:
                    remaining.remove(k)
                    queue.append(k)
                    group.append(k)
        groups.append(sorted(group))
    return groups

def regions(rows_by_key, accepted, lattice, factor=1, limit=5):
    selected = {r["point"]["id"]:n for n,r in enumerate(accepted)}
    keys = [k for k,r in rows_by_key.items() if r["point"]["id"] in selected]
    output = []
    for group in components(keys):
        best = min((rows_by_key[k] for k in group),key=lambda r:selected[r["point"]["id"]])
        points = [lattice.point(k,factor) for k in group]
        output.append({"representative":best,"cell_count":len(group),
                       "resolution_m":lattice.step/factor,
                       "sample_points":[p.__dict__ for p in points[:32]],
                       "sample_points_truncated":len(points)>32,
                       "bounds":{"south":min(p.lat for p in points),"north":max(p.lat for p in points),
                                 "west":min(p.lon for p in points),"east":max(p.lon for p in points)},
                       "boundary_kind":"evaluated_cell_centers_extent_not_verified_polygon"})
    output.sort(key=lambda r:selected[r["representative"]["point"]["id"]])
    return output[:limit],len(output)
