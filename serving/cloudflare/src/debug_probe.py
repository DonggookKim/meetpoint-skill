"""Preview-only performance probes. CPU data is collected after execution."""
import asyncio
import hashlib
import hmac
import json
import re
from dataclasses import asdict
from time import perf_counter
from urllib.parse import urlparse

from probe import REQUEST, SOURCE, canonical, ranking_projection
from split_probe import GRAPH, CATALOG, SIZE, SPLIT_PATHS, split_run
from meeting_regions import TargetBufferProvider
from phase2_orchestrator import run, attach_commercial
from recommend import execute as recommend
from commercial_mcp import key_bytes

FIXTURE_PAGE = "{\"documents\":[{\"id\":\"fixture-0\",\"place_name\":\"Synthetic POI 0\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/0\",\"distance\":\"0\"},{\"id\":\"fixture-1\",\"place_name\":\"Synthetic POI 1\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/1\",\"distance\":\"10\"},{\"id\":\"fixture-2\",\"place_name\":\"Synthetic POI 2\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/2\",\"distance\":\"20\"},{\"id\":\"fixture-3\",\"place_name\":\"Synthetic POI 3\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/3\",\"distance\":\"30\"},{\"id\":\"fixture-4\",\"place_name\":\"Synthetic POI 4\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/4\",\"distance\":\"40\"},{\"id\":\"fixture-5\",\"place_name\":\"Synthetic POI 5\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/5\",\"distance\":\"50\"},{\"id\":\"fixture-6\",\"place_name\":\"Synthetic POI 6\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/6\",\"distance\":\"60\"},{\"id\":\"fixture-7\",\"place_name\":\"Synthetic POI 7\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/7\",\"distance\":\"70\"},{\"id\":\"fixture-8\",\"place_name\":\"Synthetic POI 8\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/8\",\"distance\":\"80\"},{\"id\":\"fixture-9\",\"place_name\":\"Synthetic POI 9\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/9\",\"distance\":\"90\"},{\"id\":\"fixture-10\",\"place_name\":\"Synthetic POI 10\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/10\",\"distance\":\"100\"},{\"id\":\"fixture-11\",\"place_name\":\"Synthetic POI 11\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/11\",\"distance\":\"110\"},{\"id\":\"fixture-12\",\"place_name\":\"Synthetic POI 12\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/12\",\"distance\":\"120\"},{\"id\":\"fixture-13\",\"place_name\":\"Synthetic POI 13\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/13\",\"distance\":\"130\"},{\"id\":\"fixture-14\",\"place_name\":\"Synthetic POI 14\",\"category_group_code\":\"FD6\",\"address_name\":\"Synthetic address\",\"road_address_name\":\"Synthetic road address\",\"x\":\"127.100000\",\"y\":\"37.510000\",\"place_url\":\"https://example.invalid/fixture/14\",\"distance\":\"140\"}]}\n"
FIXTURE_URL_PREFIX = "https://raw.githubusercontent.com/DonggookKim/meetpoint-skill/"
FIXTURE_PATH = "/serving/cloudflare/fixtures/poi-page.json"
MAX_BODY = 131072
MAX_PAGE_BYTES = 16384
MAX_CALLS = 8
STAGES = {"ping", "engine", "parse", "fetch", "commercial", "integrated", "integrated_http"}
SPLIT = {p.removeprefix("split/") for p in SPLIT_PATHS}

def allowed(env, header):
    secret = key_bytes(getattr(env, "MEETPOINT_DEBUG_TOKEN", None))
    return (getattr(env, "MEETPOINT_ENV", "") == "preview"
            and getattr(env, "MEETPOINT_DEBUG", "") == "true"
            and secret is not None and isinstance(header, str) and len(header) <= 512
            and hmac.compare_digest(header.encode("utf-8"), b"Bearer " + secret))

def validate_options(stage, body):
    if not isinstance(body, dict):
        raise ValueError("expected object")
    fields = {"weight"}
    if stage in ("parse", "fetch", "commercial", "integrated", "integrated_http"):
        fields |= {"calls", "parallel"}
    if stage.startswith("split/"):
        fields |= {"origin", "start", "count", "input"}
    if set(body) - fields:
        raise ValueError("unexpected option")
    weight = body.get("weight", "adjusted")
    calls = body.get("calls", 4)
    parallel = body.get("parallel", True)
    if weight not in ("raw", "adjusted") or type(calls) is not int or not 1 <= calls <= MAX_CALLS or type(parallel) is not bool:
        raise ValueError("invalid options")
    return weight, calls, parallel

def parse_page(raw):
    if len(raw.encode("utf-8")) > MAX_PAGE_BYTES:
        raise ValueError("fixture page too large")
    data = json.loads(raw)
    rows = data["documents"]
    if not isinstance(rows, list) or len(rows) != 15:
        raise ValueError("unexpected fixture shape")
    if any(not isinstance(row, dict) or not str(row.get("id", "")).startswith("fixture-") for row in rows):
        raise ValueError("not a synthetic fixture")
    return rows

async def fetch_pages(calls, parallel, transport):
    """Only immutable public repo fixture; no client URL, credentials or redirect."""
    if not re.fullmatch(r"[0-9a-f]{40}", SOURCE):
        raise ValueError("source commit unavailable")
    url = FIXTURE_URL_PREFIX + SOURCE + FIXTURE_PATH
    async def one(index):
        start = perf_counter()
        record = {"index": index, "status": "error", "http_status": None,
                  "response_bytes": None}
        try:
            async def request_page():
                response = await transport(url, redirect="manual", headers={"Cache-Control": "no-cache"})
                record["http_status"] = response.status
                if response.status != 200:
                    raise ValueError("non-200 fixture response")
                declared = response.headers.get("content-length")
                if declared is not None and int(declared) > MAX_PAGE_BYTES:
                    raise ValueError("fixture page too large")
                raw = await response.text()
                record["response_bytes"] = len(raw.encode("utf-8"))
                if record["response_bytes"] > MAX_PAGE_BYTES or raw != FIXTURE_PAGE:
                    raise ValueError("fixture mismatch")
                return raw
            raw = await asyncio.wait_for(request_page(), timeout=3)
            record["status"] = "ok"
        except Exception as exc:
            raw = None
            record["error_type"] = type(exc).__name__
        record["elapsed_ms"] = round((perf_counter() - start)*1000, 3)
        return raw, record
    started = perf_counter()
    if parallel:
        pairs = await asyncio.gather(*(one(i) for i in range(calls)))
    else:
        pairs = [await one(i) for i in range(calls)]
    return [p[0] for p in pairs], {"attempted": calls, "parallel": parallel,
        "successful": sum(p[0] is not None for p in pairs),
        "elapsed_ms": round((perf_counter()-started)*1000, 3),
        "requests": [p[1] for p in pairs]}

def standalone_regions():
    provider = TargetBufferProvider(500)
    selected = [{"region": asdict(provider.build(t))} for t in CATALOG.targets[:4]]
    return {"meeting_regions": selected, "commercial_search_plan": {
        "purpose": "benchmark fixture", "categories": ["restaurant", "cafe"],
        "regions": [x["region"] for x in selected]}}

def evaluate_pages(output, pages):
    plan = output["commercial_search_plan"]
    slots = [(region, cat) for region in plan["regions"] for cat in plan["categories"]]
    searches, observations = [], []
    for i, raw in enumerate(pages):
        region, cat = slots[i]
        rid = region["region_id"]
        qid = "fixture-query-" + str(i)
        searches.append({"query_id": qid, "region_id": rid, "category": cat,
                         "query": "synthetic benchmark", "status": "ok" if raw is not None else "error"})
        if raw is None:
            continue
        center = region["boundary"]["center"]
        for j, row in enumerate(parse_page(raw)):
            observations.append({"observation_id": qid+"-"+str(j), "query_id": qid,
                "region_id": rid, "category": cat, "name": row["place_name"],
                "source": row["place_url"], "evidence": "synthetic benchmark only",
                "lat": center["lat"], "lon": center["lon"], "coordinate_source": row["place_url"]})
    enriched = attach_commercial(output, {"evidence_kind": "fixture",
        "searches": searches, "observations": observations})
    return {"evidence_kind": "fixture", "observation_count": len(observations),
        "coverage": [x["commercial"]["status"] for x in enriched["meeting_regions"]],
        "stage": enriched["commercial_stage"]}

async def execute(stage, body, transport=None, commercial_key=None):
    weight, calls, parallel = validate_options(stage, body)
    if stage == "ping":
        return {"status": "ok", "data": {"catalog_count": SIZE}}
    if stage.startswith("split/"):
        if stage.removeprefix("split/") not in SPLIT:
            raise ValueError("unknown split probe")
        origin, start, count = body.get("origin", "A"), body.get("start", 0), body.get("count", SIZE)
        if origin not in ("A", "B", "C", "D") or type(start) is not int or type(count) is not int or not 0 <= start < SIZE or not 1 <= count <= SIZE:
            raise ValueError("invalid split options")
        payload = body.get("input")
        if stage in ("split/costs", "split/evaluate", "split/search"):
            if not isinstance(payload, dict) or payload.get("source_commit") != SOURCE or payload.get("weight") != weight:
                raise ValueError("source commit/weight mismatch")
        elif payload is not None:
            raise ValueError("unexpected split input")
        data = split_run(stage, weight, origin, start, count, payload)
        return {"status": "ok", "data": data["data"], "scope": "split fixture; includes response serialization overhead"}
    if stage == "engine":
        envelope = recommend({"origins": REQUEST["origins"], "graph_weight": weight,
                              "response_detail": "compact", "commercial_region_budget": 2},
                             commercial_key=commercial_key)
        # Preserve actual recommendation work and encode its response, but never expose token.
        size = len(canonical(envelope))
        return {"status": "ok", "data": {"ranking_sha256": envelope["ranking_sha256"],
            "catalog_count": envelope["result"]["catalog_count"],
            "route_computations": envelope["result"]["route_computations"],
            "encoded_envelope_bytes": size, "signing_enabled": "commercial_context" in envelope},
            "scope": "debug engine envelope encoding; use /mcp for exact MCP baseline"}
    if stage == "parse":
        return {"status": "ok", "data": {"pages": calls,
            "observation_count": sum(len(parse_page(FIXTURE_PAGE)) for _ in range(calls)),
            "input_bytes": len(FIXTURE_PAGE.encode("utf-8"))*calls}}
    if stage not in ("fetch", "commercial", "integrated", "integrated_http"):
        raise ValueError("unknown probe")
    output = None
    if stage in ("integrated", "integrated_http"):
        # Original engine exactly once. Four regions are enough for eight slots.
        output = run(dict(REQUEST, graph_weight=weight, commercial_region_budget=4), transit_graph=GRAPH)
        digest = hashlib.sha256(canonical(ranking_projection(output))).hexdigest()
        if calls > len(output["commercial_search_plan"]["regions"])*2:
            raise ValueError("not enough planned slots")
    network = None
    if stage in ("fetch", "integrated_http"):
        if transport is None:
            raise ValueError("transport unavailable")
        pages, network = await fetch_pages(calls, parallel, transport)
    else:
        pages = [FIXTURE_PAGE]*calls
    data = {"evidence_kind": "fixture", "network": network}
    if stage != "fetch":
        data["commercial"] = evaluate_pages(output if output is not None else standalone_regions(), pages)
    if output is not None:
        data.update(ranking_sha256=digest, catalog_count=output["catalog_count"],
                    route_computations=output["route_computations"])
    return {"status": "ok" if network is None or network["successful"] == calls else "error", "data": data,
            "scope": "synthetic POI only; not a production recommendation or real POI search"}

async def handle(request, env, stage):
    from workers import Response, fetch
    if not allowed(env, request.headers.get("Authorization")):
        return Response("Not found", status=404)
    if request.method != "POST":
        return Response("POST only", status=405)
    debug_id = request.headers.get("X-MeetPoint-Debug-Id", "")
    if not isinstance(debug_id, str) or not re.fullmatch(r"[0-9a-f]{32}", debug_id):
        return Response("Invalid debug ID", status=400)
    if stage not in STAGES and not (stage.startswith("split/") and stage.removeprefix("split/") in SPLIT):
        return Response("Not found", status=404)
    # Log BEFORE expensive work, so CPU-limit failures can still be correlated.
    print("meetpoint_debug", debug_id, SOURCE, stage, "start")
    result = {"debug_id": debug_id, "source_commit": SOURCE, "environment": "preview", "stage": stage,
              "cpu": {"nominal_free_budget_ms": 10, "used_ms": None,
                      "measurement_source": "cloudflare_invocation_log"},
              "ray_id": request.headers.get("CF-Ray")}
    try:
        declared = request.headers.get("Content-Length")
        if declared is None or not 0 <= int(declared) <= MAX_BODY:
            raise ValueError("invalid body size")
        raw = await request.text()
        if len(raw.encode("utf-8")) > MAX_BODY:
            raise ValueError("body too large")
        result.update(await execute(stage, json.loads(raw), fetch,
                                    getattr(env, "MEETPOINT_COMMERCIAL_SIGNING_KEY", None)))
        status = 200 if result["status"] == "ok" else 502
    except (ValueError, TypeError, KeyError) as exc:
        result.update(status="error", error_type=type(exc).__name__)
        status = 400
    except Exception as exc:
        result.update(status="error", error_type=type(exc).__name__)
        status = 500
    print("meetpoint_debug", debug_id, SOURCE, stage, result["status"])
    return Response.json(result, status=status, headers={"Cache-Control":"no-store"})
