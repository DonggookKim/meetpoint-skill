"""Vercel Preview performance client; no secrets in reports."""
import argparse
import json
import os
import re
import statistics
import time
import uuid
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def ray(value):
    return str(value or "").split("-")[0].lower()

def invoke(base, path, body, token, records, stage):
    debug_id = uuid.uuid4().hex
    headers = {"Content-Type": "application/json", "X-MeetPoint-Debug-Id": debug_id}
    bypass = os.getenv("VERCEL_AUTOMATION_BYPASS_SECRET")
    if bypass:
        headers["x-vercel-protection-bypass"] = bypass
    if path == "/mcp" and os.getenv("MEETPOINT_POC_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["MEETPOINT_POC_TOKEN"]
    if path.startswith("/debug/"):
        headers["Authorization"] = "Bearer " + token
    request = Request(base+path, data=json.dumps(body).encode(), headers=headers, method="POST")
    start = time.perf_counter()
    row = {"debug_id": debug_id, "stage": stage, "http_status": None, "vercel_id": None,
           "status": "error", "source_commit": None, "options": {k: v for k,v in body.items()
            if k in ("weight", "calls", "parallel", "origin", "start", "count")}}
    data = {}
    try:
        try:
            response = build_opener(NoRedirect()).open(request, timeout=40)
        except HTTPError as exc:
            response = exc
        with response:
            row.update(http_status=response.code, vercel_id=response.headers.get("x-vercel-id"), cpu_ms=response.headers.get("X-MeetPoint-CPU-Ms"), wall_ms=response.headers.get("X-MeetPoint-Wall-Ms"))
            raw = response.read(4*1024*1024+1)
        row["response_bytes"] = len(raw)
        if len(raw) > 4*1024*1024:
            raise ValueError("response limit")
        data = json.loads(raw)
        if path == "/mcp":
            result = data["result"]
            data = json.loads(result["content"][0]["text"])
            if result.get("isError"):
                raise ValueError("MCP error")
            if data.get("test_nonce") != body["params"]["arguments"]["test_nonce"]:
                raise ValueError("nonce mismatch")
        elif data.get("debug_id") != debug_id or data.get("environment") != "preview" or data.get("stage") != stage:
            raise ValueError("debug correlation mismatch")
        row.update(source_commit=data.get("source_commit"),
                   status="ok" if row["http_status"] == 200 and data.get("status") == "ok" else "error")
        if path.startswith("/debug/"):
            row.update(cpu_ms=data.get("cpu",{}).get("used_ms"),wall_ms=data.get("wall_ms"))
        detail = data.get("data", {})
        row["ranking_sha256"] = data.get("ranking_sha256") or detail.get("ranking_sha256")
        if "network" in detail:
            row["network"] = detail["network"]
    except (URLError, OSError, ValueError, KeyError, TypeError) as exc:
        row["error_type"] = type(exc).__name__
    finally:
        row["client_elapsed_ms"] = round((time.perf_counter()-start)*1000, 3)
        records.append(row)
    return data if row["status"] == "ok" else None

def collect(base, token, repeat, weight):
    records = []
    def debug(stage, **options):
        return invoke(base, "/debug/"+stage, dict(weight=weight, **options), token, records, stage)
    ping = debug("ping")
    if not ping:
        return records
    commit = ping["source_commit"]
    count = ping["data"]["catalog_count"]
    origins = [{"id": c, "mode": "transit", "station": s} for c,s in
               zip("ABCD", ("사당역","야탑역","왕십리역","군자역"))]
    for _ in range(repeat):
        nonce = uuid.uuid4().hex
        invoke(base, "/mcp", {"jsonrpc":"2.0","id":1,"method":"tools/call",
            "params":{"name":"recommend","arguments":{"origins":origins,"graph_weight":weight,
                "response_detail":"compact","commercial_region_budget":2,"test_nonce":nonce}}},
            token, records, "mcp/recommend")
        debug("engine")
        costs = []
        for origin in "ABCD":
            route = debug("split/dijkstra", origin=origin)
            if route and route["source_commit"] == commit:
                data = debug("split/costs", origin=origin, count=count, input={
                    "source_commit":commit, "weight":weight, "node_distances":route["data"]["node_distances"]})
                if data and data["source_commit"] == commit:
                    costs.append(data["data"]["costs"])
            debug("split/route", origin=origin, count=count)
        if len(costs) == 4:
            inputs = {"source_commit":commit,"weight":weight,"costs":costs}
            debug("split/evaluate", count=count, input=inputs)
            debug("split/search", input=inputs)
        debug("split/prepared")
        for calls in (1,2,4,8):
            debug("parse", calls=calls)
            debug("commercial", calls=calls)
            debug("fetch", calls=calls, parallel=False)
            if calls > 1:
                debug("fetch", calls=calls, parallel=True)
        debug("integrated", calls=4)
        debug("integrated_http", calls=4, parallel=True)
    return records

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--base",required=True)
    p.add_argument("--repeat",type=int,choices=range(1,11),default=1)
    p.add_argument("--weight",choices=("raw","adjusted"),default="adjusted")
    args=p.parse_args()
    base=args.base.rstrip("/")
    u=urlparse(base)
    # Only this project's exact Preview deployment/branch domains, not arbitrary Vercel tenants.
    if u.scheme!="https" or not re.fullmatch(r"meetpoint-skill-gytg-[a-z0-9-]+-dk-bd60\.vercel\.app",u.netloc) or any((u.path,u.params,u.query,u.fragment)):
        p.error("expected exact MeetPoint Vercel Preview deployment URL")
    token=os.getenv("MEETPOINT_DEBUG_TOKEN","")
    if len(token.encode())<32:
        p.error("set debug token securely")
    rows=collect(base,token,args.repeat,args.weight)
    print(json.dumps(rows,ensure_ascii=False,indent=2))
    return 0 if rows and all(r["status"]=="ok" for r in rows) else 1

if __name__=="__main__":
    raise SystemExit(main())
