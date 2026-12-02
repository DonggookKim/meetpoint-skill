"""Bounded, station-only MCP adapter; the original Phase 2 orchestrator owns computation."""
import hashlib
import json

from probe import ROOT, SOURCE, canonical, ranking_projection
from split_probe import GRAPH
from contracts import ProviderError
from core import MAX_CANDIDATES, MAX_PARTICIPANTS, R, number, coord
from math import pi
from phase2_orchestrator import run
from commercial_areas import WebCommercialAreaProvider

VERSION = "1"
_MANIFEST_BYTES = (ROOT / "runtime-manifest.json").read_bytes()
_MANIFEST = json.loads(_MANIFEST_BYTES)
_PROVENANCE = {
    "runtime_manifest_sha256": hashlib.sha256(_MANIFEST_BYTES).hexdigest(),
    "assets": {name: value for name, value in _MANIFEST["files"].items()
               if name.startswith("assets/seoul-")},
    "dataset_id": GRAPH.metadata["dataset_id"],
    "upstream_commit": GRAPH.metadata["upstream_commit"],
}


def text_schema(limit):
    return {"type": "string", "minLength": 1, "maxLength": limit}


ORIGIN_PROPERTIES = {
    "id": text_schema(64), "station": text_schema(128),
    "station_target_id": text_schema(128),
    "mode": {"type": "string", "enum": ["transit", "driving", "walking", "straight"],
             "description": "Only transit is supported by this remote execution path."},
    "lat": {"type": "number", "minimum": -90, "maximum": 90},
    "lon": {"type": "number", "minimum": -180, "maximum": 180},
}
CONSTANTS = {"workflow": "target_catalog", "provider": "subway_etl_graph",
             "target_provider": "station"}
INT_LIMITS = {"reference_size": (1, MAX_CANDIDATES), "refinement_budget": (1, MAX_CANDIDATES),
              "top_k": (1, 50), "commercial_region_budget": (0, 50)}
NUMERIC = ("mean_slack", "mean_cap", "max_cost", "meeting_radius_m")
PROPERTIES = {
    **{key: {"type": "string", "enum": [value]} for key, value in CONSTANTS.items()},
    "origins": {"type": "array", "minItems": 2, "maxItems": MAX_PARTICIPANTS,
                "items": {"type": "object", "required": ["id", "mode"],
                          "properties": ORIGIN_PROPERTIES, "additionalProperties": False,
                          "description": "Provide station or station_target_id; optional verified lat and lon together."}},
    "graph_weight": {"type": "string", "enum": ["adjusted", "raw"], "default": "adjusted"},
    "reference_policy": {"type": "string", "enum": ["sample", "benchmark", "explicit"],
                         "default": "sample"},
    **{key: {"type": "integer", "minimum": low, "maximum": high}
       for key, (low, high) in INT_LIMITS.items()},
    **{key: {"type": "number", "minimum": 0} for key in NUMERIC},
    "commercial_purpose": text_schema(200),
    "commercial_categories": {"type": "array", "minItems": 1, "maxItems": 10,
                              "uniqueItems": True, "items": text_schema(100)},
    "test_nonce": {"type": "string", "maxLength": 64},
}
PROPERTIES["meeting_radius_m"] = {"type": "number", "exclusiveMinimum": 0, "maximum": pi * R}
TOOL = {
    "name": "recommend",
    "description": (
        "Run original MeetPoint Phase 2 now for 2–30 explicit Seoul-area subway station origins, "
        "all transit. Preserve participant IDs and order. If ambiguous, ask for station_target_id "
        "or verified coordinates; never substitute a station. Returns full A–D, costs, regions, "
        "routes and commercial search plan. Static graph costs, not real journey durations. "
        "Collect commercial evidence separately using native web search; no computed commercial "
        "ranking or invented evidence."
    ),
    "inputSchema": {"type": "object", "required": ["origins"], "properties": PROPERTIES,
                    "additionalProperties": False},
    "annotations": {"title": "Run MeetPoint Phase 2", "readOnlyHint": True,
                    "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
}


def _text(value, key, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("invalid " + key)


def validate(args):
    """Transport validation only: do not normalize station identity or change search policy."""
    if not isinstance(args, dict) or set(args) - set(PROPERTIES):
        raise ValueError("unknown recommendation arguments")
    origins = args.get("origins")
    if not isinstance(origins, list) or not 2 <= len(origins) <= MAX_PARTICIPANTS:
        raise ValueError("expected 2–30 participants")
    ids = set()
    for row in origins:
        if not isinstance(row, dict) or set(row) - set(ORIGIN_PROPERTIES):
            raise ValueError("unknown origin fields")
        _text(row.get("id"), "origin id", 64)
        if row["id"] in ids:
            raise ValueError("duplicate participant id")
        ids.add(row["id"])
        if row.get("mode") != "transit":
            raise ProviderError("graph_origin_unsupported", "remote path requires transit mode",
                                origin_id=row["id"])
        for key in ("station", "station_target_id"):
            if key in row:
                _text(row[key], key, 128)
        if not ("station" in row or "station_target_id" in row):
            raise ProviderError("graph_origin_unsupported", "explicit station identity required",
                                origin_id=row["id"])
        if ("lat" in row) != ("lon" in row):
            raise ValueError("both origin coordinates required")
        if "lat" in row:
            coord(row["lat"], row["lon"])
    for key, value in CONSTANTS.items():
        if args.get(key, value) != value:
            raise ProviderError("provider_unsupported", "remote recommendation supports station subway graph only",
                                field=key)
    if args.get("graph_weight", "adjusted") not in ("raw", "adjusted"):
        raise ValueError("invalid graph_weight")
    policy = args.get("reference_policy", "sample")
    if policy not in ("sample", "benchmark", "explicit"):
        raise ValueError("invalid reference_policy")
    for key, (low, high) in INT_LIMITS.items():
        if key in args and (type(args[key]) is not int or not low <= args[key] <= high):
            raise ValueError("invalid " + key)
    for key in NUMERIC:
        if key in args and number(args[key]) < 0:
            raise ValueError("negative " + key)
    if "meeting_radius_m" in args and not 0 < args["meeting_radius_m"] <= pi * R:
        raise ValueError("invalid meeting_radius_m")
    if (policy == "explicit" and "mean_cap" not in args) or (policy == "benchmark" and "mean_cap" in args):
        raise ValueError("invalid explicit mean cap/reference policy combination")
    purpose = args.get("commercial_purpose", "general meeting")
    categories = args.get("commercial_categories", ["restaurant", "cafe"])
    _text(purpose, "commercial_purpose", 200)
    if not isinstance(categories, list) or not 1 <= len(categories) <= 10:
        raise ValueError("invalid commercial_categories")
    for category in categories:
        _text(category, "commercial category", 100)
    WebCommercialAreaProvider(purpose=purpose, categories=categories)
    nonce = args.get("test_nonce", "")
    if not isinstance(nonce, str) or len(nonce) > 64:
        raise ValueError("invalid test_nonce")
    request = {key: value for key, value in args.items() if key != "test_nonce"}
    request.update(CONSTANTS)
    return request, nonce


def execute(args):
    request, nonce = validate(args)
    output = run(request, transit_graph=GRAPH)
    return {
        "schema_version": VERSION, "status": "ok", "source_commit": SOURCE,
        "runtime": "cloudflare-mcp-phase2-v1", "dataset": _PROVENANCE,
        "request_id": hashlib.sha256(canonical({"request": request, "test_nonce": nonce})).hexdigest(),
        "test_nonce": nonce,
        "ranking_sha256": hashlib.sha256(canonical(ranking_projection(output))).hexdigest(),
        "result": output,
    }
