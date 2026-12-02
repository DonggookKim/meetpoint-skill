"""Bounded station-only MCP adapter for the original full Phase 2 workflow."""
import hashlib
import json
import math
import sys
from uuid import uuid4

from probe import ROOT, SOURCE, canonical, ranking_projection
from split_probe import GRAPH
from contracts import ProviderError
from core import MAX_PARTICIPANTS, MAX_CANDIDATES, R, coord
from commercial_areas import WebCommercialAreaProvider
from phase2_orchestrator import run
from commercial_mcp import issue_context

SCHEMA_VERSION = 1
MANIFEST_BYTES = (ROOT / "runtime-manifest.json").read_bytes()
MANIFEST = json.loads(MANIFEST_BYTES)
DATASET_FILES = {p: v for p, v in MANIFEST["files"].items()
                 if p.startswith("assets/seoul-")}
DATASET = {"id": GRAPH.metadata["dataset_id"],
           "upstream_commit": GRAPH.metadata["upstream_commit"],
           "sha256": hashlib.sha256(canonical(DATASET_FILES)).hexdigest(),
           "files": DATASET_FILES}

def string_schema(limit):
    return {"type": "string", "minLength": 1, "maxLength": limit}

def integer_schema(low, high):
    return {"type": "integer", "minimum": low, "maximum": high}

PROPERTIES = {
    "workflow": {"type": "string", "enum": ["target_catalog"]},
    "provider": {"type": "string", "enum": ["subway_etl_graph"]},
    "target_provider": {"type": "string", "enum": ["station"]},
    "origins": {"type": "array", "minItems": 2, "maxItems": MAX_PARTICIPANTS,
                "items": {"type": "object", "required": ["id", "mode"],
                          "properties": {"id": string_schema(64),
                                         "station": string_schema(128),
                                         "station_target_id": string_schema(128),
                                         "mode": {"type": "string", "enum": ["transit"]},
                                         "lat": {"type": "number", "minimum": -90, "maximum": 90},
                                         "lon": {"type": "number", "minimum": -180, "maximum": 180}},
                          "additionalProperties": False,
                          "anyOf": [{"required": ["station"]}, {"required": ["station_target_id"]}],
                          "dependentRequired": {"lat": ["lon"], "lon": ["lat"]}}},
    "graph_weight": {"type": "string", "enum": ["raw", "adjusted"], "default": "adjusted"},
    "reference_policy": {"type": "string", "enum": ["sample", "explicit", "benchmark"], "default": "sample"},
    "mean_slack": {"type": "number", "minimum": 0, "maximum": 1000000},
    "mean_cap": {"type": "number", "minimum": 0, "maximum": 1000000000},
    "max_cost": {"type": "number", "minimum": 0, "maximum": 1000000000},
    "reference_size": integer_schema(1, MAX_CANDIDATES),
    "refinement_budget": integer_schema(1, MAX_CANDIDATES),
    "top_k": integer_schema(1, 50),
    "meeting_radius_m": {"type": "number", "exclusiveMinimum": 0, "maximum": math.pi * R},
    "commercial_region_budget": integer_schema(0, 50),
    "commercial_purpose": string_schema(256),
    "commercial_categories": {"type": "array", "minItems": 1, "maxItems": 10,
                              "uniqueItems": True, "items": string_schema(64)},
    "test_nonce": {"type": "string", "maxLength": 64},
}

TOOL = {
    "name": "recommend",
    "description": "Run the original MeetPoint Phase 2 engine for 2-30 explicit Seoul-area subway station origins, transit only. Preserve participant IDs/order. Returns the complete original result (A-D rankings, reasons, costs, selected regions, route details and commercial search plan). Static graph costs are not live journey times. Do not substitute stations or unsupported modes. Collect commercial web evidence separately; if commercial_context is returned, pass its token verbatim to attach_commercial. No commercial evidence is inferred. Use recommend_fixed only for the fixed regression fixture.",
    "inputSchema": {"type": "object", "required": ["origins"], "properties": PROPERTIES,
                    "additionalProperties": False},
    "annotations": {"title": "Recommend meeting regions", "readOnlyHint": True,
                    "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
}

def invalid(message):
    raise ProviderError("invalid_input", message)

def checked_text(value, limit, label, empty=False):
    if not isinstance(value, str) or len(value) > limit or (not empty and not value.strip()):
        invalid("invalid " + label)
    return value

def validate(args):
    """Validate transport limits; defer station resolution and engine semantics to the engine."""
    if not isinstance(args, dict) or set(args) - PROPERTIES.keys():
        invalid("unknown or invalid arguments")
    rows = args.get("origins")
    if not isinstance(rows, list) or not 2 <= len(rows) <= MAX_PARTICIPANTS:
        invalid("expected 2-30 participants")
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"id", "mode", "station", "station_target_id", "lat", "lon"}:
            invalid("invalid origin fields")
        pid = checked_text(row.get("id"), 64, "participant ID")
        if pid in ids:
            invalid("duplicate participant ID")
        ids.add(pid)
        if row.get("mode") != "transit":
            raise ProviderError("graph_origin_unsupported", "remote graph requires transit mode", origin_id=pid)
        for k in ("station", "station_target_id"):
            if k in row:
                checked_text(row[k], 128, k)
        if not (row.get("station") or row.get("station_target_id")):
            raise ProviderError("graph_origin_unsupported", "explicit station identity required", origin_id=pid)
        if ("lat" in row) != ("lon" in row):
            invalid("both origin coordinates required")
        if "lat" in row:
            coord(row["lat"], row["lon"])
    for k, schema in PROPERTIES.items():
        if k not in args or k in ("origins", "commercial_categories"):
            continue
        value = args[k]
        if "enum" in schema and value not in schema["enum"]:
            if k in ("workflow", "provider", "target_provider"):
                raise ProviderError("provider_unsupported", "remote recommendation supports station subway graph only", field=k)
            invalid("unsupported " + k)
        if schema["type"] == "string":
            checked_text(value, schema.get("maxLength", 128), k, empty=k == "test_nonce")
        elif schema["type"] == "integer":
            if type(value) is not int or not schema["minimum"] <= value <= schema["maximum"]:
                invalid("invalid " + k)
        elif schema["type"] == "number":
            if type(value) not in (int, float) or not math.isfinite(value):
                invalid("invalid " + k)
            if value > schema["maximum"] or value < schema.get("minimum", 0) or (
                    "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]):
                invalid("invalid " + k)
    if "commercial_categories" in args:
        categories = args["commercial_categories"]
        if not isinstance(categories, list) or not 1 <= len(categories) <= 10:
            invalid("invalid commercial_categories")
        for category in categories:
            checked_text(category, 64, "commercial category")
        if len(set(categories)) != len(categories):
            invalid("duplicate commercial categories")
    policy = args.get("reference_policy", "sample")
    if (policy == "explicit" and "mean_cap" not in args) or (policy == "benchmark" and "mean_cap" in args):
        invalid("invalid explicit mean cap/reference policy combination")
    WebCommercialAreaProvider(purpose=args.get("commercial_purpose", "general meeting"),
                              categories=args.get("commercial_categories", ["restaurant", "cafe"]))
    request = {k: v for k, v in args.items() if k != "test_nonce"}
    request.update(workflow="target_catalog", provider="subway_etl_graph", target_provider="station")
    return request

def execute(args, *, commercial_key=None):
    request = validate(args)
    output = run(request, transit_graph=GRAPH)
    envelope = {
        "schema_version": SCHEMA_VERSION,
        "status": "ok",
        "source_commit": SOURCE,
        "runtime": {"version": "cloudflare-mcp-phase2-v1", "python": sys.version.split()[0], "platform": sys.platform,
                    "manifest_sha256": hashlib.sha256(MANIFEST_BYTES).hexdigest()},
        "dataset": DATASET,
        "request_id": str(uuid4()),
        "test_nonce": args.get("test_nonce", ""),
        "ranking_sha256": hashlib.sha256(canonical(ranking_projection(output))).hexdigest(),
        "result": output,
    }
    context = issue_context(envelope, commercial_key)
    if context is not None:
        envelope["commercial_context"] = context
    return envelope
