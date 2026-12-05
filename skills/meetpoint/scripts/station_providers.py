"""Experimental static transit providers. Routing delegated to NetworkX."""
import csv
import hashlib
import json
import re
from datetime import date, datetime, timezone
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from core import Cost, Origin, Point, haversine, number, MAX_CANDIDATES
from contracts import AccessPoint, ResolvedOrigin, Target, TargetCatalog, ProviderCapabilities, ProviderError

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def _nx():
    try:
        import networkx
    except ImportError as exc:
        raise ValueError("NetworkX unavailable in this runtime; graph routing unsupported") from exc
    return networkx


def _csv(path, blob):
    raw = path.read_bytes()
    actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if actual != blob:
        raise ValueError("transit source blob mismatch: " + path.name)
    return list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))


@dataclass(frozen=True)
class TransitGraph:
    graph: Any
    catalog: TargetCatalog
    node_to_target: Mapping[str, str]
    metadata: Mapping[str, Any]


class StaticTransitGraphProvider:
    """Immutable snapshot; no web queries, no routing algorithm implementation."""

    def __init__(self, assets=ASSETS, *, region="kr-seoul", asset_prefix="seoul"):
        if not re.fullmatch(r"[a-z]{2}-[a-z0-9]+(?:-[a-z0-9]+)*", region):
            raise ValueError("invalid region identity")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", asset_prefix):
            raise ValueError("invalid snapshot prefix")
        self.assets = Path(assets)
        self.region = region
        self.asset_prefix = asset_prefix

    def load(self):
        nx = _nx()
        metadata = json.loads((self.assets / (self.asset_prefix + "-transit-metadata.json")).read_text(encoding="utf-8"))
        nodes = _csv(self.assets / (self.asset_prefix + "-station_nodes.csv"), metadata["upstream_git_blob_sha1"])
        edges = _csv(self.assets / (self.asset_prefix + "-station_edges.csv"),
                     metadata["graph"].get("snapshot_git_blob_sha1", metadata["graph"]["upstream_git_blob_sha1"]))
        by_id = {r["id"]: r for r in nodes}
        if len(by_id) != len(nodes) or len(nodes) != metadata["rows"]:
            raise ValueError("invalid station node count or duplicate id")
        if len(edges) != metadata["graph"]["edges"]:
            raise ValueError("invalid edge count")
        keys = set()
        for row in nodes:
            if not all(row[k] for k in ("id", "station_name", "line_key", "station_code")):
                raise ValueError("missing station identity")
            key = (row["line_key"], row["station_code"])
            if key in keys:
                raise ValueError("duplicate source station code")
            keys.add(key)
            Point(row["id"], float(row["lat"]), float(row["lon"])).xy
        graph = nx.DiGraph()
        graph.add_nodes_from(by_id)
        same_station = nx.Graph()
        same_station.add_nodes_from(by_id)
        for row in edges:
            a, b = row["from_node_id"], row["to_node_id"]
            kind, source = row["edge_type"], row["source"]
            seconds = number(int(row["seconds"]))
            if (a not in by_id or b not in by_id or a == b or graph.has_edge(a, b)
                    or seconds <= 0 or kind not in ("RIDE", "TRANSFER") or not source):
                raise ValueError("invalid directed graph edge")
            # Ordinary transfers include a subjective 180 s penalty upstream;
            # same-platform SHARED transfers do not. Preserve raw weights.
            penalty = 180 if kind == "TRANSFER" and source != "SHARED" else 0
            if seconds < penalty:
                raise ValueError("invalid transfer weight")
            graph.add_edge(a, b, raw=seconds, adjusted=seconds-penalty, kind=kind, source=source)
            if kind == "TRANSFER" and by_id[a]["station_name"] == by_id[b]["station_name"]:
                same_station.add_edge(a, b)

        targets, mapping = [], {}
        source = {"dataset_id": metadata["dataset_id"],
                  "upstream_commit": metadata["upstream_commit"],
                  "url": metadata["upstream_repo"], "status": "experimental"}
        for component in nx.connected_components(same_station):
            group = sorted(component)
            entries = sorted((by_id[n] for n in group),
                             key=lambda r: (r["line_key"], r["station_code"]))
            # Source station codes, not unstable upstream surrogate row IDs.
            # Cross-snapshot identity continuity still requires review.
            anchor = entries[0]
            identity = "station:" + self.region + ":" + anchor["line_key"] + ":" + anchor["station_code"]
            lat = sum(float(r["lat"]) for r in entries)/len(entries)
            lon = sum(float(r["lon"]) for r in entries)/len(entries)
            target = Target(identity, "station", anchor["station_name"],
                            Point(identity, lat, lon, anchor["station_name"]), source,
                            {"lines": sorted({r["line_key"] for r in entries}),
                             "graph_node_ids": group,
                             "source_station_codes": [[r["line_key"], r["station_code"]] for r in entries],
                             "identity_status": "provisional_transfer_group",
                             "coordinate_kind": "mean_of_line_node_coordinates"})
            targets.append(target)
            for n in group:
                mapping[n] = identity
        if len(targets) > MAX_CANDIDATES:
            raise ValueError("too many station targets")
        catalog = TargetCatalog(tuple(sorted(targets, key=lambda t: t.target_id)), source,
                                {"region": self.region, "coverage": "pinned_snapshot",
                                 "physical_station_mapping": "provisional"})
        return TransitGraph(graph, catalog, mapping, metadata)


class RefreshedTransitGraphProvider(StaticTransitGraphProvider):
    """A periodically acquired, normalized snapshot; no request-time routing API.

    The operator publishes a complete immutable asset set. The existing loader
    validates its source blobs and graph; only compatible edge semantics apply.
    """
    def __init__(self, assets=ASSETS, *, region, max_age_days=7, today=None):
        super().__init__(assets, region=region, asset_prefix=region)
        if type(max_age_days) is not int or max_age_days < 1:
            raise ValueError("invalid snapshot refresh interval")
        self.max_age_days = max_age_days
        self.today = today

    def load(self):
        try:
            path = self.assets / (self.asset_prefix + "-transit-metadata.json")
            metadata = json.loads(path.read_text(encoding="utf-8"))
            if (metadata.get("region") != self.region or
                    metadata.get("cost_profile") != "subway_etl_v1" or
                    not metadata.get("license") or not metadata.get("dataset_id") or
                    not metadata.get("upstream_commit") or not metadata.get("upstream_repo")):
                raise ValueError("incompatible or untraceable refreshed snapshot")
            acquired = date.fromisoformat(metadata["acquired_date"])
            today = self.today or datetime.now(timezone.utc).date()
            age = (today - acquired).days
            if age < 0:
                raise ValueError("future snapshot acquisition date")
            result = super().load()
            if dict(result.metadata) != metadata:
                raise ValueError("snapshot metadata changed during load")
        except FileNotFoundError as exc:
            raise ProviderError("regional_snapshot_missing", "regional snapshot unavailable",
                                region=self.region) from exc
        except (ValueError, KeyError, TypeError, OSError) as exc:
            raise ProviderError("regional_snapshot_invalid", "regional snapshot failed validation",
                                region=self.region) from exc
        freshness = {"provider": "refreshed_snapshot", "region": self.region,
                     "acquired_date": acquired.isoformat(), "age_days": age,
                     "max_age_days": self.max_age_days,
                     "status": "stale" if age > self.max_age_days else "current"}
        return TransitGraph(result.graph, result.catalog, result.node_to_target,
                            {**metadata, "freshness": freshness})


class StationTargetProvider:
    def __init__(self, transit_graph):
        self.transit_graph = transit_graph

    def discover(self):
        return self.transit_graph.catalog


class CustomTargetProvider:
    """Provider-neutral injected targets; no production parking lookup implied."""
    def __init__(self, rows):
        targets = []
        for row in rows:
            p = row["point"]
            identity = row["target_id"]
            targets.append(Target(identity, row["type"], row["name"],
                                  Point(identity, p["lat"], p["lon"]),
                                  row.get("source", {}), row.get("attributes", {})))
        if len(targets) > MAX_CANDIDATES:
            raise ValueError("too many custom targets")
        self.catalog = TargetCatalog(tuple(targets), {"kind": "injected"},
                                     {"coverage": "supplied_targets_only"})

    def discover(self):
        return self.catalog


class DirectOriginProvider:
    """Explicit station/point only. No nearest-station substitution."""

    def __init__(self, catalog=None):
        self.catalog = catalog
        self.by_id = {t.target_id: t for t in catalog.targets} if catalog else {}

    def station(self, name=None, target_id=None, point=None):
        if target_id:
            if target_id not in self.by_id:
                raise ProviderError("station_not_found", "unknown origin station target_id", target_id=target_id)
            matches = [self.by_id[target_id]]
            if name and name not in (matches[0].name, matches[0].name+"\uc5ed"):
                raise ProviderError("station_identity_mismatch", "station name and target_id mismatch", target_id=target_id, name=name)
        else:
            matches = [t for t in self.by_id.values() if t.name == name]
            if not matches and name and name.endswith("\uc5ed"):
                matches = [t for t in self.by_id.values() if t.name == name[:-1]]
        if not matches:
            raise ProviderError("station_not_found", "station identity unresolved: " + str(name),
                                name=name)
        if point:
            matches = [t for t in matches if haversine(point.xy, t.point.xy) <= 1000]
            if not matches:
                raise ProviderError("station_coordinate_mismatch", "station coordinate mismatch",
                                    name=name, target_id=target_id, tolerance_m=1000)
        if len(matches) != 1:
            raise ProviderError("station_ambiguous", "station identity ambiguous; provide station target_id/verified coordinates",
                                name=name, candidates=[t.target_id for t in matches])
        return matches[0]

    def resolve(self, origins, selectors=None):
        selectors = selectors or {}
        if set(selectors) - {o.point.id for o in origins}:
            raise ProviderError("unknown_origin_selector", "selector refers to unknown participant")
        resolved = []
        for origin in origins:
            selector = selectors.get(origin.point.id)
            if self.catalog and (origin.point.station or selector):
                station = self.station(origin.point.station, selector, origin.point)
                access = AccessPoint(station.point, graph_node_ids=tuple(station.attributes.get("graph_node_ids", ())))
                resolved.append(ResolvedOrigin(origin, (access,), station.target_id))
            else:
                resolved.append(ResolvedOrigin(origin))
        return tuple(resolved)


class GraphDistanceProvider:
    name = "subway_etl_graph"
    unit = "s"
    arbitrary = False
    capabilities = ProviderCapabilities(discrete_targets=True, adaptive_queries=True, batch_evaluation=True,
                                       transport_graph=True)

    def __init__(self, transit_graph, resolved, weight="adjusted"):
        nx = _nx()
        if weight not in ("raw", "adjusted"):
            raise ValueError("unsupported graph weight basis")
        self.weight = weight
        self.transit_graph = transit_graph
        self.time_basis = ("experimental_static_graph_" + weight +
                           "_no_initial_wait_no_access_egress")
        self.by_id = {t.target_id: t for t in transit_graph.catalog.targets}
        self.routes = {}
        for item in resolved:
            origin = item.origin
            if origin.mode != "transit" or item.station_target_id not in self.by_id:
                raise ProviderError("graph_origin_unsupported", "static graph requires explicit transit station origins", origin_id=origin.point.id)
            nodes = self.by_id[item.station_target_id].attributes["graph_node_ids"]
            self.routes[origin.point.id] = nx.multi_source_dijkstra(
                transit_graph.graph, set(nodes), weight=weight)
        self.route_computations = len(self.routes)

    def _destination(self, origin, target):
        if target.id not in self.by_id:
            return None, None
        expected = self.by_id[target.id]
        if expected.point.xy != target.xy:
            raise ValueError("target coordinate mismatch")
        distances, routes = self.routes[origin.id]
        nodes = [n for n in expected.attributes["graph_node_ids"] if n in distances]
        if not nodes:
            return None, None
        node = min(nodes, key=lambda n: (distances[n], n))
        return distances[node], routes[node]

    def cost(self, origin, target):
        if target.id not in self.by_id:
            return Cost(None, self.unit, "unsupported", self.name, self.time_basis)
        value, _ = self._destination(origin.point, target)
        return Cost(value, self.unit, "ok" if value is not None else "unreachable",
                    self.name, self.time_basis, estimated=True)

    def route_detail(self, origin, target):
        _, route = self._destination(origin.point, target)
        if route is None:
            return None
        graph = self.transit_graph.graph
        sources = Counter(graph[a][b]["kind"] + ":" + graph[a][b]["source"]
                          for a, b in zip(route, route[1:]))
        return {"node_path": route, "edge_sources": dict(sorted(sources.items()))}

    def reachable_target_ids(self):
        reached = []
        for distances, _ in self.routes.values():
            reached.append({self.transit_graph.node_to_target[n] for n in distances})
        return set.intersection(*reached) if reached else set()
