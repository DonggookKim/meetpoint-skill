"""Stateless signed commercial handoff; no travel computation or server web fetch."""
import base64
import binascii
import hmac
import json
import time
from dataclasses import asdict

from probe import SOURCE, canonical
from contracts import ProviderError
from core import coord
from meeting_regions import TargetBufferProvider
from phase2_orchestrator import attach_commercial
from split_probe import GRAPH

TOKEN_VERSION = 1
TTL_SECONDS = 3600
MAX_TOKEN_CHARS = 32768
MAX_REQUEST_BYTES = 131072
MAX_SEARCHES = 100
MAX_OBSERVATIONS = 200
TARGETS = {t.target_id: t for t in GRAPH.catalog.targets}


def key_bytes(key):
    # Operator-provided random secret, never a public digest or default key.
    if isinstance(key, str) and len(key.encode("utf-8")) >= 32:
        return key.encode("utf-8")
    return None


def fail(code, reason):
    raise ProviderError(code, reason)


def b64(raw):
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def unb64(value):
    if not value or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for c in value):
        raise ValueError("invalid base64url")
    raw = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    if b64(raw) != value:
        raise ValueError("noncanonical base64url")
    return raw


def issue_context(envelope, key, *, now=None, targets=None):
    """Sign only identities, region policy and correlation; never include travel rows."""
    secret = key_bytes(key)
    if secret is None:
        return None
    targets = TARGETS if targets is None else targets
    out = envelope["result"]
    plan = out["commercial_search_plan"]
    selected = out["meeting_regions"]
    target_ids = [x["target"]["target_id"] for x in selected]
    radius = selected[0]["region"]["boundary"]["radius_m"] if selected else 500.0
    provider = TargetBufferProvider(radius)
    # Fail closed if the region contract changes; never approximate a future S2-S5.
    for item in selected:
        if asdict(provider.build(targets[item["target"]["target_id"]])) != item["region"]:
            fail("commercial_context_unsupported", "region cannot be represented by signed S1 context")
    by_id = {x["region"]["region_id"]: i for i, x in enumerate(selected)}
    search_indices = [by_id[x["region_id"]] for x in plan["regions"]]
    for index, row in zip(search_indices, plan["regions"]):
        region = selected[index]["region"]
        if row["target_id"] != region["target_id"] or row["boundary"] != region["boundary"]:
            fail("commercial_context_unsupported", "search plan differs from selected region")
    issued = int(time.time() if now is None else now)
    ctx = {
        "v": TOKEN_VERSION, "source_commit": envelope["source_commit"],
        "dataset_sha256": envelope["dataset"]["sha256"],
        "request_id": envelope["request_id"], "ranking_sha256": envelope["ranking_sha256"],
        "iat": issued, "exp": issued + TTL_SECONDS,
        "target_ids": target_ids, "search_indices": search_indices, "radius_m": radius,
        "purpose": plan["purpose"], "categories": plan["categories"],
        "region_budget": plan["region_budget"],
    }
    body = b64(canonical(ctx))
    sig = b64(hmac.digest(secret, body.encode("ascii"), "sha256"))
    token = body + "." + sig
    if len(token) > MAX_TOKEN_CHARS:
        fail("commercial_context_too_large", "signed commercial context exceeds transport limit")
    return {"token": token, "expires_at_unix": ctx["exp"], "version": TOKEN_VERSION}


def verify_context(token, key, dataset_sha256, *, now=None):
    secret = key_bytes(key)
    if secret is None:
        fail("commercial_unavailable", "commercial signing secret is not configured")
    if not isinstance(token, str) or not 1 <= len(token) <= MAX_TOKEN_CHARS:
        fail("commercial_context_invalid", "invalid context token length")
    try:
        body, sig = token.split(".")
        signature = unb64(sig)
        expected = hmac.digest(secret, body.encode("ascii"), "sha256")
        if len(signature) != 32 or not hmac.compare_digest(signature, expected):
            raise ValueError("signature mismatch")
        ctx = json.loads(unb64(body))
        if not isinstance(ctx, dict) or ctx.get("v") != TOKEN_VERSION:
            raise ValueError("unsupported context version")
    except (ValueError, UnicodeError, binascii.Error, TypeError):
        fail("commercial_context_invalid", "invalid or altered context token")
    allowed = (dataset_sha256,) if isinstance(dataset_sha256, str) else dataset_sha256
    digest = ctx.get("dataset_sha256")
    if ctx.get("source_commit") != SOURCE or not isinstance(digest, str) or digest not in allowed:
        fail("commercial_context_stale", "engine or dataset changed; run recommend again")
    current = int(time.time() if now is None else now)
    if not isinstance(ctx.get("iat"), int) or not isinstance(ctx.get("exp"), int) or ctx["exp"] - ctx["iat"] != TTL_SECONDS:
        fail("commercial_context_invalid", "invalid context lifetime")
    if current >= ctx["exp"]:
        fail("commercial_context_expired", "context expired; run recommend again")
    if ctx["iat"] > current + 60:
        fail("commercial_context_invalid", "context issued in the future")
    return ctx


def string(limit):
    return {"type": "string", "minLength": 1, "maxLength": limit}


def obj(properties, required):
    return {"type": "object", "properties": properties, "required": required,
            "additionalProperties": False}


SEARCH = obj({
    "query_id": string(128), "region_id": string(256), "category": string(100),
    "query": string(512), "status": {"type": "string", "enum": ["ok", "no_results", "error"]},
    "reason": string(512), "retrieved_at": string(64),
}, ["query_id", "region_id", "category", "query", "status"])
OBSERVATION = obj({
    "observation_id": string(128), "query_id": string(128), "region_id": string(256),
    "category": string(100), "name": string(256), "source": string(2048),
    "evidence": string(1024), "address": string(512),
    "kind": {"type": "string", "enum": ["poi", "area"]},
    "lat": {"type": "number", "minimum": -90, "maximum": 90},
    "lon": {"type": "number", "minimum": -180, "maximum": 180},
    "coordinate_source": string(2048),
}, ["observation_id", "query_id", "region_id", "category", "name", "source", "evidence"])
EVIDENCE = obj({
    "evidence_kind": {"type": "string", "enum": ["web", "fixture"]},
    "searches": {"type": "array", "maxItems": MAX_SEARCHES, "items": SEARCH},
    "observations": {"type": "array", "maxItems": MAX_OBSERVATIONS, "items": OBSERVATION},
}, ["evidence_kind", "searches", "observations"])
TOOL = {
    "name": "attach_commercial",
    "description": (
        "Use after an actual recommend result when the user needs nearby restaurants, cafes or other requested amenities "
        "(식당, 카페, 주변 상권). REQUIRED: actually call native web search for the returned commercial_search_plan first. "
        "Do not call this tool for an unexecuted search. Never simulate search or invent search records, source URLs, citations, business facts or coordinates. "
        "Pass the exact commercial_context.token and real source-linked observations grounded in actual returned search evidence for that plan only; "
        "never invent coordinates. Missing verified coordinates alone is not a reason to skip attachment of genuine evidence. "
        "For actual failed/empty searches report error/no_results without fake observations. Use fixture only for explicit tests. "
        "Do not send travel costs, ranks or full result. "
        "Verify source_commit, dataset_sha256, request_id and ranking_sha256; join commercial_patch by region_id without rerouting or changing travel ranks. "
        "Explain ok as requested categories/locations confirmed by collected evidence, partial as incomplete category/location evidence, "
        "unknown as not researched or insufficient evidence, not absence of businesses. Cite sources; straight-line radius is not walking distance, "
        "observation counts are not total businesses. URLs/coordinates and evidence_kind are caller evidence, not independently verified by server. "
        "A successful attachment or coverage status does not prove actual web execution or source authenticity. Never claim search ran unless it actually ran. "
        "Keep commercial suitability separate from engine ranking; disclose failures and never expose the token."
    ),
    "inputSchema": obj({"context_token": string(MAX_TOKEN_CHARS), "commercial": EVIDENCE},
                       ["context_token", "commercial"]),
    "annotations": {"title": "Attach commercial evidence", "readOnlyHint": True,
                    "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
}


def validate(value, schema, label):
    """Strict bounded transport validation before original provider validates semantics."""
    kind = schema["type"]
    if kind == "object":
        if not isinstance(value, dict) or set(value) - set(schema["properties"]) or set(schema["required"]) - set(value):
            fail("invalid_input", "invalid fields: " + label)
        for field, item in value.items():
            validate(item, schema["properties"][field], label + "." + field)
    elif kind == "array":
        if not isinstance(value, list) or len(value) > schema["maxItems"]:
            fail("invalid_input", "invalid array: " + label)
        for item in value:
            validate(item, schema["items"], label + "[]")
    elif kind == "string":
        if not isinstance(value, str) or not value.strip() or len(value) > schema.get("maxLength", 128):
            fail("invalid_input", "invalid string: " + label)
        if "enum" in schema and value not in schema["enum"]:
            fail("invalid_input", "invalid enum: " + label)
    elif kind == "number":
        if type(value) not in (int, float) or not schema["minimum"] <= value <= schema["maximum"]:
            fail("invalid_input", "invalid number: " + label)
    else:
        raise AssertionError("unsupported transport schema")


def execute(args, key, dataset_sha256, *, now=None, catalog_resolvers=None):
    validate(args, TOOL["inputSchema"], "arguments")
    allowed = dataset_sha256 if catalog_resolvers is None else catalog_resolvers
    ctx = verify_context(args["context_token"], key, allowed, now=now)
    dataset_sha256 = ctx["dataset_sha256"]
    targets = TARGETS if catalog_resolvers is None else catalog_resolvers[dataset_sha256]()
    evidence = args["commercial"]
    for row in evidence["observations"]:
        if ("lat" in row) != ("lon" in row) or ("lat" in row) != ("coordinate_source" in row):
            fail("invalid_input", "coordinates and coordinate_source must be supplied together")
        if "lat" in row:
            coord(row["lat"], row["lon"])
    # Reconstruct only S1 regions from pinned catalog. No origin, route, travel
    # cost, Evaluation, or target search is needed or accepted from the client.
    provider = TargetBufferProvider(ctx["radius_m"])
    selected = [{"region": asdict(provider.build(targets[tid]))} for tid in ctx["target_ids"]]
    planned = [selected[i]["region"] for i in ctx["search_indices"]]
    plan = {"purpose": ctx["purpose"], "categories": ctx["categories"],
            "region_budget": ctx["region_budget"], "selected_region_count": len(selected),
            "regions": planned}
    allowed = {r["region_id"] for r in planned}
    if any(row["region_id"] not in allowed for row in evidence["searches"] + evidence["observations"]):
        fail("commercial_region_not_planned", "commercial evidence exceeds signed search plan")
    enriched = attach_commercial({"meeting_regions": selected, "commercial_search_plan": plan}, evidence)
    return {
        "schema_version": 1, "status": "ok", "source_commit": SOURCE,
        "dataset_sha256": dataset_sha256, "request_id": ctx["request_id"],
        "ranking_sha256": ctx["ranking_sha256"],
        "commercial_stage": enriched["commercial_stage"],
        "commercial_patch": [{"region_id": x["region"]["region_id"], "commercial": x["commercial"]}
                             for x in enriched["meeting_regions"]],
        "evidence_verification": "caller-supplied evidence; server checks structure and radius, not web facts",
    }
