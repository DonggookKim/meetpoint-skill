"""Preview performance client; no API token or Cloudflare secrets in reports."""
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
    if path.startswith("/debug/"):
        headers["Authorization"] = "Bearer " + token
    request = Request(base+path, data=json.dumps(body).encode(), headers=headers, method="POST")
    start = time.perf_counter()
    row = {"debug_id": debug_id, "stage": stage, "http_status": None, "ray_id": None,
           "status": "error", "source_commit": None, "options": {k: v for k,v in body.items()
            if k in ("weight", "calls", "parallel", "origin", "start", "count")}}
    data = {}
    try:
        try:
            response = build_opener(NoRedirect()).open(request, timeout=40)
        except HTTPError as exc:
            response = exc
        with response:
            row.update(http_status=response.code, ray_id=ray(response.headers.get("CF-Ray")))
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

def join(records, events):
    index = {}
    for event in events:
        w, meta = event.get("$workers",{}), event.get("$metadata",{})
        if "cpuTimeMs" in w and meta.get("rayId"):
            index.setdefault(ray(meta["rayId"]), []).append(event)
    for row in records:
        candidates = index.get(ray(row.get("ray_id")),[]) if row.get("ray_id") else []
        # Ray IDs are not assumed unique. Ambiguous and missing matches remain unknown.
        e = candidates[0] if len(candidates)==1 else None
        w = e["$workers"] if e else {}
        yield dict(row, cloudflare={"match":"matched" if e else ("ambiguous" if candidates else "missing"),
            "cpu_time_ms":w.get("cpuTimeMs"), "wall_time_ms":w.get("wallTimeMs"),
            "outcome":w.get("outcome"), "script_version":w.get("scriptVersion",{}).get("id")})

def summarize(records):
    groups = {}
    for row in records:
        key = (row["stage"], json.dumps(row.get("options",{}), sort_keys=True), row.get("source_commit"))
        groups.setdefault(key, []).append(row)
    output = []
    for (stage,options,commit), rows in groups.items():
        cpu = sorted(r["cloudflare"]["cpu_time_ms"] for r in rows if r["cloudflare"]["cpu_time_ms"] is not None)
        def pct(p):
            import math
            return cpu[max(0, math.ceil(len(cpu)*p)-1)] if cpu else None
        output.append({"stage":stage,"options":json.loads(options),"source_commit":commit,
            "requests":len(rows),"successes":sum(r["status"]=="ok" for r in rows),
            "cpu_samples":len(cpu),"cpu_p50_ms":statistics.median(cpu) if cpu else None,
            "cpu_p95_ms":pct(.95),"cpu_p99_ms":pct(.99),"cpu_max_ms":max(cpu) if cpu else None,
            "over_10ms":sum(v>10 for v in cpu),
            "client_p50_ms":statistics.median(r["client_elapsed_ms"] for r in rows)})
    return output

def is_preview_base(base):
    parsed = urlparse(base)
    # Single DNS label, exact account/Worker suffix, no credentials, ports,
    # redirects or production URL. Authenticated ping additionally checks env.
    return (parsed.scheme == "https"
            and re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,45}[a-z0-9])?-meetpoint-skill\.donggookkim7\.workers\.dev",
                             parsed.netloc) is not None
            and not (parsed.path or parsed.params or parsed.query or parsed.fragment))

def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--base", required=True)
    run.add_argument("--repeat", type=int, default=1, choices=range(1,11))
    run.add_argument("--weight", choices=("raw","adjusted"), default="adjusted")
    correlate = sub.add_parser("join")
    correlate.add_argument("records")
    correlate.add_argument("invocations")
    args = p.parse_args()
    if args.command == "run":
        base = args.base.rstrip("/")
        if not is_preview_base(base):
            p.error("expected https://<preview>-meetpoint-skill.donggookkim7.workers.dev")
        token = os.environ.get("MEETPOINT_DEBUG_TOKEN","")
        if len(token.encode()) < 32:
            p.error("set MEETPOINT_DEBUG_TOKEN in the environment")
        records = collect(base, token, args.repeat, args.weight)
        print(json.dumps(records, indent=2, ensure_ascii=False))
        return 0 if records and all(r["status"]=="ok" for r in records) else 1
    with open(args.records,encoding="utf-8") as f:
        records = json.load(f)
    with open(args.invocations,encoding="utf-8") as f:
        events = json.load(f)
    joined = list(join(records,events))
    print(json.dumps({"summary":summarize(joined),"requests":joined},indent=2,ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
