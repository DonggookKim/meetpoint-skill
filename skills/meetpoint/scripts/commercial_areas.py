"""Native-web commercial evidence ingestion. No HTTP or business search in Python."""
from collections import defaultdict
from dataclasses import asdict
from urllib.parse import urlparse

from contracts import CommercialEvidence, MeetingRegion
from core import coord
from meeting_regions import distance_from_center


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("nonempty " + label + " required")
    return value.strip()


def _url(value):
    value = _text(value, "source URL")
    parsed = urlparse(value)
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        raise ValueError("invalid source URL")
    return value


class WebCommercialAreaProvider:
    """Agent supplies evidence from actual native web searches or labeled fixtures."""
    name = "native_web_commercial_evidence"

    def __init__(self, *, purpose="general meeting", categories=("restaurant", "cafe"),
                 evidence_kind="web", searches=(), observations=()):
        self.purpose = _text(purpose, "purpose")
        if not isinstance(categories, (list, tuple)) or not categories:
            raise ValueError("nonempty requested categories required")
        self.categories = tuple(_text(c, "category") for c in categories)
        if len(set(self.categories)) != len(self.categories):
            raise ValueError("duplicate categories")
        if evidence_kind not in ("web", "fixture"):
            raise ValueError("explicit web or fixture evidence_kind required")
        self.evidence_kind = evidence_kind
        self.searches, self.observations, self.cache = defaultdict(list), defaultdict(list), {}
        queries = {}
        for item in searches:
            row = dict(item)
            qid = _text(row["query_id"], "query_id")
            rid = _text(row["region_id"], "region_id")
            category = _text(row["category"], "category")
            if qid in queries or category not in self.categories:
                raise ValueError("duplicate query or unrequested category")
            status = row["status"]
            if status not in ("ok", "no_results", "error"):
                raise ValueError("invalid search status")
            record = {"query_id": qid, "region_id": rid, "category": category,
                      "query": _text(row["query"], "query"), "status": status}
            if row.get("reason"):
                record["reason"] = _text(row["reason"], "reason")
            if row.get("retrieved_at"):
                record["retrieved_at"] = _text(row["retrieved_at"], "retrieved_at")
            queries[qid] = record
            self.searches[rid].append(record)

        seen = set()
        for item in observations:
            row = dict(item)
            qid = _text(row["query_id"], "query_id")
            rid = _text(row["region_id"], "region_id")
            oid = _text(row["observation_id"], "observation_id")
            category = _text(row["category"], "category")
            query = queries.get(qid)
            if not query or query["status"] != "ok" or query["region_id"] != rid or query["category"] != category:
                raise ValueError("observation lacks matching successful search")
            if (rid, oid) in seen:
                raise ValueError("duplicate observation_id in region")
            seen.add((rid, oid))
            kind = row.get("kind", "poi")
            if kind not in ("poi", "area"):
                raise ValueError("invalid observation kind")
            record = {"observation_id": oid, "query_id": qid, "region_id": rid,
                      "category": category, "kind": kind,
                      "name": _text(row["name"], "name"), "source": _url(row["source"]),
                      "evidence": _text(row["evidence"], "evidence")}
            if row.get("address"):
                record["address"] = _text(row["address"], "address")
            if ("lat" in row) != ("lon" in row):
                raise ValueError("both coordinates required")
            if "lat" in row:
                lat, lon = coord(row["lat"], row["lon"])
                record.update(lat=lat, lon=lon, coordinate_source=_url(row["coordinate_source"]))
            elif "coordinate_source" in row:
                raise ValueError("coordinate source without coordinates")
            self.observations[rid].append(record)

    def evaluate(self, region):
        rid = region.region_id
        if rid in self.cache:
            previous, evidence = self.cache[rid]
            if previous != region:
                raise ValueError("region identity reused with different boundary")
            return evidence
        searches = self.searches.get(rid, [])
        rows, confirmed = [], set()
        for raw in self.observations.get(rid, []):
            row = dict(raw)
            if "lat" in row:
                distance = distance_from_center(region, row["lat"], row["lon"])
                row["center_distance_m"] = distance
                row["location_status"] = ("inside_radius" if distance <= region.boundary["radius_m"] + 1e-9
                                          else "outside_radius")
            else:
                row["location_status"] = "coordinates_unverified"
            if row["kind"] == "poi" and row["location_status"] == "inside_radius":
                confirmed.add(row["category"])
            rows.append(row)

        missing = set(self.categories) - confirmed
        contextual = [r for r in rows if r["location_status"] != "outside_radius"]
        failures = sum(q["status"] == "error" for q in searches)
        if not contextual:
            status, assessment = "unknown", "no usable in-region or contextual evidence; absence not established"
        elif missing or failures:
            status, assessment = "partial", "some evidence; location or category coverage incomplete"
        else:
            status, assessment = "ok", "requested categories evidenced inside radius; not an inventory or suitability score"
        sources = sorted({r[k] for r in rows for k in ("source", "coordinate_source") if k in r})
        coverage = {
            "requested_categories": list(self.categories),
            "confirmed_categories": sorted(confirmed), "missing_categories": sorted(missing),
            "searches": list(searches), "failed_search_count": failures,
            "unsearched_categories": sorted(set(self.categories) - {q["category"] for q in searches}),
            "supplied_observation_count": len(rows),
            "inside_radius_observation_count": sum(r["location_status"] == "inside_radius" for r in rows),
            "unverified_location_observation_count": sum(r["location_status"] == "coordinates_unverified" for r in rows),
            "outside_radius_observation_count": sum(r["location_status"] == "outside_radius" for r in rows),
            "counts_are_inventory": False,
        }
        evidence = CommercialEvidence(rid, self.name, status, tuple(rows), tuple(sources),
                                      assessment, coverage, self.evidence_kind, self.purpose)
        self.cache[rid] = (region, evidence)
        return evidence

    def evaluate_selected(self, selected):
        """Only selected region IDs may receive observations; one assessment per region."""
        ids = {x["region"]["region_id"] for x in selected}
        if (set(self.searches) | set(self.observations)) - ids:
            raise ValueError("commercial evidence references unselected region")
        return {x["region"]["region_id"]: asdict(self.evaluate(MeetingRegion(**x["region"])))
                for x in selected}
