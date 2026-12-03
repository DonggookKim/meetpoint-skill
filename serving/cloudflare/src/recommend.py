"""Bounded station-only MCP adapter; project the original result for clients."""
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
                          "description": "Supply station name and/or station_target_id. If using verified coordinates supply both lat and lon."}},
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
    "response_detail": {"type": "string", "enum": ["compact", "full"], "default": "compact",
                        "description": "Compact: all ranked targets, costs, diagnostics, and commercial plan; full: original detailed engine output for explicit debugging only."},
    "test_nonce": {"type": "string", "maxLength": 64},
}

TOOL = {
    "name": "recommend",
    "description": (
        "Use this when multiple people need a fair or efficient meeting place from different origins "
        "(약속 장소 추천, 중간 지점, 모임 장소, 이동시간 균형, 공평한 장소, 식사·카페 모임). "
        "Calculate using the actual MeetPoint engine, not guesses; even the fixed four stations use this tool for ordinary requests. "
        "Supports 2-30 explicit Seoul-area subway stations, all mode=transit. Supply unique IDs and station and/or station_target_id; "
        "preserve origin order and paired verified coordinates if supplied. Ask about ambiguous identities or missing required inputs; "
        "do not substitute stations or unsupported modes (including mixed driving). If unavailable or failed, explain the limitation, no fallback. "
        "For changed origins, modes or travel options in follow-ups, run recommend anew if supported; never reuse old rankings or context. "
        "Compact default: resolve A-D ranked_target_ids against result.meeting_regions by target_id; costs follow result.origins order, "
        "mean/sd/maximum use result.unit. Full only for explicit detailed debugging; no rerun just for omitted diagnostics. "
        "For meal/cafe or other requested amenities, set commercial purpose/categories. Before any commercial claim or evidence submission, "
        "actually call native web search for the returned plan and use only its returned evidence. Never simulate searches or invent URLs, citations, POIs, coordinates or search records. "
        "If no actual search was executed or web access is unavailable, skip attach_commercial and report verified travel only; commercial remains unknown. "
        "If search was attempted but failed or returned no results, report the actual error/no_results, never fake observations. "
        "After actual search, call attach_commercial with the exact token when available before finalizing commercial recommendations, even without verified coordinates. "
        "If attachment fails or is unavailable, say so; do not claim commercial validation. Verify correlation, join by region_id, never alter travel ranks. "
        "Default reply: compare distinct candidates in the user's language by fairness, average/max and each person's estimated minutes; "
        "qualify mean-cap and partial coverage; C is not necessarily minimum max. Static costs exclude initial wait, access and egress; not live times. "
        "Explain commercial evidence/limits separately. Hide technical IDs, A-D labels, SD and logs unless explicitly requested; never display token. "
        "Do not use for single-origin directions, unrelated tasks or explicit fixed regression tests."
    ),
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
    request = {k: v for k, v in args.items() if k not in ("test_nonce", "response_detail")}
    request.update(workflow="target_catalog", provider="subway_etl_graph", target_provider="station")
    return request

def compact_result(output):
    """Lossless top-k travel summary, without duplicate evaluations or debug paths.

    Every returned ranked target is present exactly once in meeting_regions.
    The original result is still the only source of rankings and signed context.
    """
    methods = []
    for method in output["methods"]:
        row = {k: v for k, v in method.items()
               if k not in ("regions", "reachable_target_ids", "search_seconds")}
        row["ranked_target_ids"] = [r["target_id"] for r in method["regions"]]
        methods.append(row)
    selected = []
    for item in output["meeting_regions"]:
        ev = item["travel_evaluation"]
        selected.append({
            "region_id": item["region"]["region_id"],
            "target_id": item["target"]["target_id"],
            "target_name": item["target"]["name"],
            "costs": [c["value"] for c in ev["costs"]],
            "mean": ev["mean"], "sd": ev["sd"], "maximum": ev["maximum"],
            "commercial_status": item["commercial"]["status"],
        })
    origins = []
    for item in output["origin_resolution"]:
        point = item["origin"]["point"]
        origins.append({
            "id": item["input"]["id"], "mode": item["input"]["mode"],
            "station": point["station"],
            "station_target_id": item["station_target_id"],
        })
    reference = {k: v for k, v in output["reference"].items() if k != "sample_ids"}
    reference["sample_count"] = len(output["reference"]["sample_ids"])
    result = {k: output[k] for k in (
        "unit", "provider", "time_basis", "origins", "catalog_count", "unique_evaluations",
        "route_computations", "workflow", "target_provider",
        "commercial_search_plan", "commercial_stage")}
    result.update(
        origin_resolution=origins, reference=reference, methods=methods,
        graph={k: output["graph"][k] for k in ("weight", "nodes", "edges", "cost_semantics")},
        meeting_regions=selected,
    )
    if "benchmark" in output:
        result["benchmark"] = output["benchmark"]
    return result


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
        "response_detail": args.get("response_detail", "compact"),
        "ranking_sha256": hashlib.sha256(canonical(ranking_projection(output))).hexdigest(),
        "result": output,
    }
    context = issue_context(envelope, commercial_key)
    if context is not None:
        envelope["commercial_context"] = context
    # Sign and hash the original full output before any transport projection.
    if envelope["response_detail"] == "compact":
        envelope["result"] = compact_result(output)
    return envelope
