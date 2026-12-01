"""S1 meeting region: configurable straight-line buffer of selected targets."""
import math
from dataclasses import asdict

from core import R, coord, haversine, number
from contracts import MeetingRegion


class TargetBufferProvider:
    name = "target_buffer"

    def __init__(self, radius_m=500):
        self.radius_m = number(radius_m)
        if not 0 < self.radius_m <= math.pi * R:
            raise ValueError("invalid straight-line buffer radius")

    def build(self, target):
        lat, lon = target.point.xy
        return MeetingRegion(
            "buffer:" + target.target_id + ":" + str(self.radius_m),
            target.target_id, self.name,
            {"kind": "geodesic_radius", "center": {"lat": lat, "lon": lon},
             "radius_m": self.radius_m, "metric": "haversine",
             "meaning": "straight_line_radius_not_walk_distance"})


def distance_from_center(region, lat, lon):
    boundary = region.boundary
    if boundary["kind"] != "geodesic_radius":
        raise ValueError("unsupported boundary kind")
    center = boundary["center"]
    return haversine(coord(center["lat"], center["lon"]), coord(lat, lon))


def contains(region, lat, lon):
    return distance_from_center(region, lat, lon) <= region.boundary["radius_m"] + 1e-9


def build_selected_regions(catalog, methods, provider):
    """Union of method shortlists by target ID, retaining method and rank."""
    by_id = {t.target_id: t for t in catalog.targets}
    selected = {}
    for method in methods:
        for rank, candidate in enumerate(method["regions"], 1):
            target_id = candidate["target_id"]
            if target_id not in by_id:
                raise ValueError("selected target missing from catalog")
            if target_id not in selected:
                target = by_id[target_id]
                selected[target_id] = {
                    "target": asdict(target), "region": asdict(provider.build(target)),
                    "selections": [], "travel_evaluation": candidate["representative"]}
            item = selected[target_id]
            if item["travel_evaluation"] != candidate["representative"]:
                raise ValueError("inconsistent evaluation for selected target")
            item["selections"].append({"method": method["method"], "rank": rank})
    return list(selected.values())
