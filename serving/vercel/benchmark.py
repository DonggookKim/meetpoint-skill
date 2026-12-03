"""Run the same fixed-origin request and verify commit, nonce and ranking."""
import argparse
import json
import os
import time
import uuid
from urllib.parse import urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler

EXPECTED = "aba6428da6fb0657c3db98fb8755cbb02a9c7d706ecbfc5d9faf93db809223a4"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", required=True)
    p.add_argument("--expected-commit", required=True)
    p.add_argument("--repeat", type=int, choices=range(1,21), default=10)
    p.add_argument("--anonymous", action="store_true", help="explicitly omit bearer authentication for the public PoC")
    args = p.parse_args()
    base = args.base.rstrip("/")
    u = urlparse(base)
    local = u.scheme == "http" and u.hostname == "127.0.0.1"
    remote = u.scheme == "https" and u.hostname and u.hostname.endswith(".vercel.app") and not u.port
    if not (local or remote) or u.username or u.password or u.path or u.query or u.fragment:
        p.error("expected exact Vercel deployment URL or local loopback")
    token = os.getenv("MEETPOINT_POC_TOKEN","")
    headers = {"Content-Type":"application/json","Accept":"application/json, text/event-stream"}
    if not args.anonymous:
        if len(token.encode()) < 32:
            p.error("set MEETPOINT_POC_TOKEN securely or explicitly use --anonymous")
        headers["Authorization"] = "Bearer "+token
    bypass = os.getenv("VERCEL_AUTOMATION_BYPASS_SECRET")
    if remote and bypass:
        headers["x-vercel-protection-bypass"] = bypass
    opener = build_opener(NoRedirect())
    def call(path, body=None):
        start = time.perf_counter()
        req = Request(base+path, data=None if body is None else json.dumps(body).encode(), headers=headers)
        with opener.open(req, timeout=60) as response:
            obj = json.loads(response.read())
            return obj, response.headers.get("X-MeetPoint-CPU-Ms"), response.headers.get("X-MeetPoint-Wall-Ms"), round((time.perf_counter()-start)*1000,3), response.headers.get("x-vercel-id")
    ping,*_ = call("/ping")
    assert ping["source_commit"] == args.expected_commit
    print(json.dumps(ping),flush=True)
    origins = [{"id":i,"station":s,"mode":"transit"} for i,s in zip("ABCD",("사당역","야탑역","왕십리역","군자역"))]
    for i in range(args.repeat):
        nonce = uuid.uuid4().hex
        obj,cpu,wall,client,vid = call("/mcp",{"jsonrpc":"2.0","id":i+1,"method":"tools/call","params":{"name":"recommend","arguments":{"origins":origins,"graph_weight":"adjusted","response_detail":"compact","commercial_region_budget":2,"test_nonce":nonce}}})
        out = json.loads(obj["result"]["content"][0]["text"])
        assert out["status"] == "ok" and out["source_commit"] == args.expected_commit and out["test_nonce"] == nonce
        assert out["ranking_sha256"] == EXPECTED
        assert out["result"]["catalog_count"] == 659 and out["result"]["route_computations"] == 4
        print(json.dumps({"stage":"recommend","iteration":i+1,"cpu_ms":float(cpu),"worker_wall_ms":float(wall),"client_ms":client,"vercel_id":vid,"ranking_sha256":out["ranking_sha256"],"request_id":out["request_id"]}),flush=True)

if __name__ == "__main__":
    main()
