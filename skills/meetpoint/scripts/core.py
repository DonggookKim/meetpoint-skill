"""Bounded, deterministic distance acquisition and common scoring."""
import math
import statistics
from dataclasses import dataclass
from typing import Optional

R = 6371008.8
MODES = {"straight", "transit", "driving", "walking"}
MAX_PARTICIPANTS = 30
MAX_CANDIDATES = 4096


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("finite number required")
    return float(value)


def coord(lat, lon):
    lat, lon = number(lat), number(lon)
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError("invalid coordinates")
    return lat, lon


def haversine(a, b):
    la, lo = map(math.radians, a)
    lb, lp = map(math.radians, b)
    h = math.sin((lb-la)/2)**2 + math.cos(la)*math.cos(lb)*math.sin((lp-lo)/2)**2
    return 2*R*math.asin(math.sqrt(min(1, max(0, h))))


@dataclass(frozen=True)
class Point:
    id: str
    lat: float
    lon: float
    station: Optional[str] = None

    @property
    def xy(self):
        return coord(self.lat, self.lon)


@dataclass(frozen=True)
class Origin:
    point: Point
    mode: str


def parse_point(obj):
    if not isinstance(obj["id"], str) or not obj["id"].strip():
        raise ValueError("nonempty point id required")
    lat, lon = coord(obj["lat"], obj["lon"])
    return Point(obj["id"], lat, lon, obj.get("station"))


def parse_origins(items):
    if not 2 <= len(items) <= MAX_PARTICIPANTS:
        raise ValueError("expected 2–30 participants")
    result = [Origin(parse_point(x), x["mode"]) for x in items]
    if len({x.point.id for x in result}) != len(result) or any(x.mode not in MODES for x in result):
        raise ValueError("invalid participant IDs or modes")
    if any(x.mode == "straight" for x in result) and not all(x.mode == "straight" for x in result):
        raise ValueError("do not mix meters and seconds")
    return result


@dataclass(frozen=True)
class ProviderCapabilities:
    discrete_targets: bool = True
    arbitrary_coordinates: bool = False
    adaptive_queries: bool = False
    batch_evaluation: bool = False
    transport_graph: bool = False
    continuous_isochrone: bool = False


@dataclass(frozen=True)
class Cost:
    value: Optional[float]
    unit: str
    status: str
    source: str
    time_basis: str
    estimated: Optional[bool] = None


class GeometryProvider:
    unit = "m"
    arbitrary = True
    name = "geometry"
    capabilities = ProviderCapabilities(arbitrary_coordinates=True, adaptive_queries=True)

    def cost(self, origin, target):
        if origin.mode != "straight":
            return Cost(None, self.unit, "unsupported", self.name, "none")
        return Cost(haversine(origin.point.xy, target.xy), self.unit, "ok", self.name, "none", estimated=False)


class EvidenceProvider:
    """Agent supplies native-web evidence; no network calls from Python."""
    unit = "s"
    arbitrary = False
    name = "native_web_evidence"
    capabilities = ProviderCapabilities()

    def __init__(self, origins, rows, time_basis):
        if not isinstance(time_basis, str) or not time_basis.strip():
            raise ValueError("explicit common time basis required")
        self.time_basis = time_basis
        self.rows = {}
        known = {o.point.id: o for o in origins}
        if len(rows) > MAX_PARTICIPANTS * MAX_CANDIDATES:
            raise ValueError("too many evidence records")
        for row in rows:
            origin = known[row["origin_id"]]
            target = parse_point(row["destination"])
            if row["mode"] != origin.mode or row["time_basis"] != time_basis:
                raise ValueError("incompatible mode or time basis")
            source = row["source"]
            if not isinstance(source, str) or not source.startswith(("https://", "http://")):
                raise ValueError("source URL required")
            status = row["status"]
            if status not in {"ok", "unreachable", "unsupported", "error"}:
                raise ValueError("invalid route status")
            value = number(row["duration_seconds"]) if status == "ok" else None
            if value is not None and value < 0:
                raise ValueError("negative duration")
            key = (origin.point.id, target.id)
            if key in self.rows:
                raise ValueError("duplicate evidence")
            estimated = row.get("estimated")
            if estimated is not None and not isinstance(estimated, bool):
                raise ValueError("estimated must be boolean or null")
            self.rows[key] = (target, Cost(value, self.unit, status, source, time_basis, estimated))

    def cost(self, origin, target):
        row = self.rows.get((origin.point.id, target.id))
        if row is None:
            return Cost(None, self.unit, "missing", self.name, self.time_basis)
        point, result = row
        if point.xy != target.xy:
            raise ValueError("evidence destination coordinate mismatch")
        return result


class Evaluation:
    def __init__(self, origins, provider):
        self.origins = origins
        self.provider = provider
        if (all(o.mode == "straight" for o in origins)) != (provider.unit == "m"):
            raise ValueError("provider cost unit incompatible with modes")
        self.cache = {}
        self.time_basis = None

    def evaluate(self, target):
        key = (target.id, target.xy, target.station)
        if key not in self.cache:
            costs = [self.provider.cost(o, target) for o in self.origins]
            if any(c.unit != self.provider.unit for c in costs):
                raise ValueError("mixed units")
            row = {"point": target.__dict__, "unit": self.provider.unit,
                   "costs": [c.__dict__ for c in costs]}
            if all(c.status == "ok" and c.value is not None for c in costs):
                bases = {c.time_basis for c in costs}
                if len(bases) != 1 or (self.time_basis is not None and self.time_basis not in bases):
                    raise ValueError("mixed time bases")
                self.time_basis = next(iter(bases))
                values = [c.value for c in costs]
                if any(number(v) < 0 for v in values):
                    raise ValueError("negative cost")
                row.update(mean=statistics.mean(values), sd=statistics.pstdev(values), maximum=max(values))
            self.cache[key] = row
        return self.cache[key]


def ranking(rows, mean_slack=0.2, *, mean_cap=None):
    """Fairness within configurable observed efficiency cap; retain all ties."""
    slack = number(mean_slack)
    if slack < 0:
        raise ValueError("negative mean slack")
    feasible = [row for row in rows if "mean" in row]
    if not feasible:
        return []
    cap = min(row["mean"] for row in feasible) * (1 + slack) if mean_cap is None else number(mean_cap)
    if cap < 0:
        raise ValueError("negative mean cap")
    return sorted((r for r in feasible if r["mean"] <= cap + 1e-9),
                  key=lambda r: (r["sd"], r["mean"], r["maximum"], r["point"]["id"]))


def result(method, status, rows=(), reason=None, **extra):
    return {"method": method, "status": status, "regions": list(rows),
            "reason": reason, **extra}
