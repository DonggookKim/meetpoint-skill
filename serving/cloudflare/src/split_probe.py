"""Experimental bounded HTTP computation units; fixed four-origin fixture only."""
import networkx as nx
from probe import REQUEST, SOURCE, canonical, ranking_projection
from core import Cost, Evaluation
from station_providers import StaticTransitGraphProvider, StationTargetProvider, GraphDistanceProvider
from phase2_orchestrator import _resolve
from target_search import run_target_search

# Module initialization, not request-local caching. No graph mutation.
GRAPH = StaticTransitGraphProvider().load()
CATALOG = StationTargetProvider(GRAPH).discover()
ORIGINS, RESOLVED = _resolve(REQUEST, GRAPH)
TARGETS = CATALOG.targets
NODES = tuple(sorted(GRAPH.graph))
NODE_INDEX = {n:i for i,n in enumerate(NODES)}
TARGET_NODES = tuple(tuple(NODE_INDEX[n] for n in t.attributes["graph_node_ids"]) for t in TARGETS)
TARGET_INDEX = {t.target_id:i for i,t in enumerate(TARGETS)}
ORIGIN_INDEX = {o.point.id:i for i,o in enumerate(ORIGINS)}
SIZE = len(TARGETS)
SPLIT_PATHS = ("split/ready", "split/dijkstra", "split/route", "split/costs", "split/evaluate", "split/search", "split/prepared")

def span(start, count):
    if type(start) is not int or type(count) is not int or not 0 <= start < SIZE or not 1 <= count <= SIZE:
        raise ValueError("invalid target range")
    return range(start, min(start+count, SIZE))

def single(origin, weight):
    if origin not in ORIGIN_INDEX:
        raise ValueError("invalid fixed origin")
    i = ORIGIN_INDEX[origin]
    return i, GraphDistanceProvider(GRAPH, (RESOLVED[i],), weight)

def valid_values(values, length):
    if not isinstance(values, list) or len(values) != length:
        raise ValueError("invalid vector length")
    for v in values:
        if v is not None and (type(v) not in (int, float) or not 0 <= v <= 10000000):
            raise ValueError("invalid cost value")
    return values

class SliceProvider:
    """Reconstruct Cost values from client-supplied graph-cost vectors for PoC."""
    name = GraphDistanceProvider.name
    unit = GraphDistanceProvider.unit
    capabilities = GraphDistanceProvider.capabilities
    def __init__(self, weight, start, rows):
        self.time_basis = "experimental_static_graph_" + weight + "_no_initial_wait_no_access_egress"
        self.start = start
        self.rows = rows
        self.route_computations = len(ORIGINS)
    def cost(self, origin, target):
        v = self.rows[ORIGIN_INDEX[origin.point.id]][TARGET_INDEX[target.id]-self.start]
        return Cost(v, self.unit, "ok" if v is not None else "unreachable",
                    self.name, self.time_basis, estimated=True)
    def reachable_target_ids(self):
        return {t.target_id for i,t in enumerate(TARGETS) if all(r[i] is not None for r in self.rows)}

def split_run(stage, weight="adjusted", origin="A", start=0, count=32, body=None):
    if weight not in ("raw", "adjusted"):
        raise ValueError("invalid weight")
    if stage == "split/ready":
        data = {"nodes":len(NODES), "edges":GRAPH.graph.number_of_edges(), "targets":SIZE,
                "networkx":nx.__version__, "origins":list(ORIGIN_INDEX)}
    elif stage in ("split/dijkstra", "split/route"):
        i, provider = single(origin,weight)
        if stage == "split/dijkstra":
            distances, _ = provider.routes[origin]
            data = {"origin":origin, "route_computations":provider.route_computations,
                    "node_distances":[distances.get(n) for n in NODES]}
        else:
            selected = span(start,count)
            data = {"origin":origin, "start":start, "route_computations":provider.route_computations,
                    "costs":[provider.cost(ORIGINS[i],TARGETS[k].point).value for k in selected]}
    elif stage == "split/costs":
        if origin not in ORIGIN_INDEX:
            raise ValueError("invalid fixed origin")
        # Equivalent to original provider's minimum over the target's graph nodes;
        # only costs, not tied path identity. Verified against original provider locally.
        distances = valid_values(body["node_distances"],len(NODES))
        def cost(k):
            return min((distances[j] for j in TARGET_NODES[k] if distances[j] is not None),default=None)
        data = {"origin":origin, "start":start, "costs":[cost(k) for k in span(start,count)]}
    elif stage in ("split/evaluate", "split/search"):
        selected = span(start,count) if stage == "split/evaluate" else range(SIZE)
        if stage == "split/search": start = 0
        rows = body["costs"]
        if not isinstance(rows,list) or len(rows)!=len(ORIGINS):
            raise ValueError("expected four origin rows in A,B,C,D order")
        rows = [valid_values(r,len(selected)) for r in rows]
        provider = SliceProvider(weight,start,rows)
        if stage == "split/evaluate":
            ev = Evaluation(ORIGINS,provider)
            result = []
            for k in selected:
                row = ev.evaluate(TARGETS[k].point)
                result.append({key:row[key] for key in ("mean","sd","maximum") if key in row})
            data = {"start":start, "evaluations":result}
        else:
            out = run_target_search(ORIGINS,CATALOG,provider,mean_slack=0.2,top_k=5,reference_policy="sample")
            projection = ranking_projection(out)
            import hashlib
            data = {"ranking":projection,"ranking_sha256":hashlib.sha256(canonical(projection)).hexdigest()}
    elif stage == "split/prepared":
        provider = GraphDistanceProvider(GRAPH,RESOLVED,weight)
        out = run_target_search(ORIGINS,CATALOG,provider,mean_slack=0.2,top_k=5,reference_policy="sample")
        projection = ranking_projection(out)
        import hashlib
        data = {"ranking":projection,"ranking_sha256":hashlib.sha256(canonical(projection)).hexdigest()}
    else:
        raise ValueError("unknown split probe")
    return {"stage":stage,"source_commit":SOURCE,"weight":weight,"status":"ok","data":data}
