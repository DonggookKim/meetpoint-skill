"""Offline package probe; this is not a production routing engine."""
import hashlib
import heapq
import json
import math
import statistics
from pathlib import Path

ASSET = Path(__file__).resolve().parents[1] / "assets" / "sinbundang-demo.json"


def shortest(graph, origin):
    distances = {origin: 0}
    queue = [(0, origin)]
    while queue:
        cost, node = heapq.heappop(queue)
        if cost != distances[node]:
            continue
        for target, weight in graph[node]:
            total = cost + weight
            if total < distances.get(target, math.inf):
                distances[target] = total
                heapq.heappush(queue, (total, target))
    return distances


def run(asset=ASSET):
    raw = asset.read_bytes()
    data = json.loads(raw)
    graph = {station: [] for station in data["stations"]}
    for a, b, seconds in data["edges"]:
        if not isinstance(seconds, int) or seconds <= 0:
            raise ValueError("invalid edge duration")
        graph[a].append((b, seconds))
        graph[b].append((a, seconds))
    origins = data["origins"]
    if len(origins) < 2 or len(set(origins)) != len(origins):
        raise ValueError("expected at least two distinct origins")
    distances = [shortest(graph, origin) for origin in origins]
    candidates = []
    for station in graph:
        if any(station not in row for row in distances):
            continue
        costs = [row[station] for row in distances]
        candidates.append({"station": station, "duration_seconds": costs,
                           "mean_seconds": statistics.mean(costs),
                           "sd_seconds": statistics.pstdev(costs),
                           "max_seconds": max(costs)})
    candidates.sort(key=lambda c: (c["sd_seconds"], c["mean_seconds"], c["max_seconds"], c["station"]))
    if not candidates:
        raise ValueError("no shared reachable candidate")
    return {"status": "ok", "probe": "meetpoint-phase0-v1",
            "asset_sha256": hashlib.sha256(raw).hexdigest(),
            "dataset_id": data["dataset_id"], "origins": origins,
            "time_basis": "illustrative_station_running_time_only",
            "method_status": {"A": "not_implemented", "B": "not_implemented",
                              "C": "not_implemented", "D": "demo_only"},
            "candidates": candidates[:3], "evaluated_count": len(candidates),
            "limitations": ["Illustrative six-station graph, not live or door-to-door routing.",
                            "No production region boundaries or global optimum claim."]}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, allow_nan=False, sort_keys=True))
