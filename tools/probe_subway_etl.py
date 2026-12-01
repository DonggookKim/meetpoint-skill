"""Developer-only subway-etl PoC; does not change the installed Skill.

Run with NetworkX installed: python tools/probe_subway_etl.py
All scores are illustrative graph costs, not live or verified travel times.
"""
import argparse
import csv
import hashlib
import json
import statistics
import time
from collections import Counter
from pathlib import Path

import networkx as nx

BLOBS = {
    "station_nodes.csv": "5a9b95f13632b7351815df20ca7829c1603603d8",
    "station_edges.csv": "8946b9476077532e89f22cd00c31ccbe651cb2a1",
}
ORIGINS = ("\ud64d\ub300\uc785\uad6c", "\uac15\ub0a8", "\uc815\uc790")
SLACK = 0.2


def load(path):
    raw = path.read_bytes()
    sha = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if sha != BLOBS[path.name]:
        raise ValueError(f"Unexpected source blob: {path.name}: {sha}")
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def probe(data_dir):
    started = time.perf_counter()
    nodes = load(data_dir / "station_nodes.csv")
    edges = load(data_dir / "station_edges.csv")
    by_id = {r["id"]: r for r in nodes}
    if len(by_id) != len(nodes) or len(nodes) != 801 or len(edges) != 1900:
        raise ValueError("Unexpected snapshot shape")
    transfers = nx.Graph()
    transfers.add_nodes_from(by_id)
    g = nx.DiGraph()
    g.add_nodes_from(by_id)
    for row in edges:
        a, b = row["from_node_id"], row["to_node_id"]
        sec = int(row["seconds"])
        kind, source = row["edge_type"], row["source"]
        if a not in by_id or b not in by_id or sec <= 0 or g.has_edge(a, b):
            raise ValueError(f"Invalid edge: {row}")
        # The upstream snapshot adds 180 seconds to ordinary transfer edges,
        # but explicitly excludes the same-platform SHARED transfer edges.
        penalty = 180 if kind == "TRANSFER" and source != "SHARED" else 0
        if sec < penalty:
            raise ValueError(f"Invalid transfer penalty: {row}")
        g.add_edge(a, b, raw=sec, adjusted=sec-penalty, source=source, kind=kind)
        # Provisional physical-station mapping, never merge names alone.
        if kind == "TRANSFER" and by_id[a]["station_name"] == by_id[b]["station_name"]:
            transfers.add_edge(a, b)
    groups = sorted(tuple(sorted(c)) for c in nx.connected_components(transfers))
    origins = []
    for name in ORIGINS:
        matches = [c for c in groups if by_id[c[0]]["station_name"] == name]
        if len(matches) != 1:
            raise ValueError(f"Ambiguous origin {name}: {matches}")
        origins.append(matches[0])

    def scenario(weight):
        t0 = time.perf_counter()
        paths = [nx.multi_source_dijkstra(g, set(c), weight=weight) for c in origins]
        rows = []
        for group in groups:
            costs, provenance = [], []
            for distances, routes in paths:
                available = [n for n in group if n in distances]
                if not available:
                    break
                end = min(available, key=lambda n: (distances[n], n))
                costs.append(distances[end])
                route = routes[end]
                counts = Counter(g[a][b]["kind"] + ":" + g[a][b]["source"]
                                 for a, b in zip(route, route[1:]))
                provenance.append(dict(sorted(counts.items())))
            if len(costs) != len(origins):
                continue
            rows.append(dict(target=by_id[group[0]]["station_name"], nodes=list(group),
                             costs_s=costs, mean_s=statistics.mean(costs),
                             sd_s=statistics.pstdev(costs), max_s=max(costs),
                             route_sources=provenance))
        cap = min(r["mean_s"] for r in rows)*(1+SLACK)
        eligible = sorted((r for r in rows if r["mean_s"] <= cap+1e-9),
                          key=lambda r: (r["sd_s"], r["mean_s"], r["max_s"], r["nodes"]))
        return dict(weight=weight, complete=len(rows), mean_cap_s=cap,
                    eligible=len(eligible), top=eligible[:5],
                    elapsed_s=time.perf_counter()-t0)

    return dict(networkx=nx.__version__, source_blobs=BLOBS, nodes=len(nodes),
                edges=len(edges), lines=len({r["line_key"] for r in nodes}),
                edge_sources=dict(sorted(Counter(r["edge_type"]+":"+r["source"] for r in edges).items())),
                provisional_targets=len(groups), origins=[dict(name=n,nodes=list(c)) for n,c in zip(ORIGINS,origins)],
                scenarios=[scenario("raw"), scenario("adjusted")],
                elapsed_s=time.perf_counter()-started,
                limitations=["not authoritative route durations", "no initial boarding wait",
                             "estimated edges and transfer waits remain", "provisional target grouping",
                             "no express, live disruption, access or egress modeled"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path,
                        default=Path(__file__).resolve().parents[1]/"data/transit/kr-seoul")
    print(json.dumps(probe(parser.parse_args().data_dir), ensure_ascii=True, indent=2))
