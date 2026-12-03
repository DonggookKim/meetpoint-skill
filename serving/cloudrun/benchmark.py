"""Smoke and compare the same four-station adjusted-weight MCP request."""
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
    p.add_argument("--repeat", type=int, default=5, choices=range(1,21))
    p.add_argument("--expected-commit", required=True)
    args = p.parse_args()
    base = args.base.rstrip("/")
    u = urlparse(base)
    local = u.scheme == "http" and u.hostname == "127.0.0.1"
    remote = u.scheme == "https" and u.hostname and u.hostname.endswith(".run.app") and not u.port
    if not (local or remote) or u.username or u.password or u.path or u.query or u.fragment or u.params:
        p.error("expected local loopback or HTTPS Cloud Run URL")
    headers = {"Content-Type":"application/json","Accept":"application/json"}
    token = os.getenv("CLOUD_RUN_ID_TOKEN")
    if remote and not token:
        p.error("set CLOUD_RUN_ID_TOKEN from gcloud; private PoC")
    if remote:
        headers["Authorization"] = "Bearer " + token
    opener = build_opener(NoRedirect())
    def call(path, payload=None):
        start = time.perf_counter()
        req = Request(base+path, data=None if payload is None else json.dumps(payload).encode(), headers=headers)
        with opener.open(req, timeout=90) as r:
            obj = json.loads(r.read())
            return obj, r.headers.get("X-MeetPoint-CPU-Ms"), round((time.perf_counter()-start)*1000,3)
    ping, cpu, elapsed = call("/ping")
    assert ping["source_commit"] == args.expected_commit
    print(json.dumps({"stage":"ping","cpu_ms":cpu,"client_ms":elapsed}), flush=True)
    origins = [{"id":i,"station":s,"mode":"transit"} for i,s in zip("ABCD",("사당역","야탑역","왕십리역","군자역"))]
    for i in range(args.repeat):
        nonce = uuid.uuid4().hex
        obj, cpu, elapsed = call("/mcp", {"jsonrpc":"2.0","id":i+1,"method":"tools/call","params":{"name":"recommend","arguments":{"origins":origins,"graph_weight":"adjusted","response_detail":"compact","commercial_region_budget":2,"test_nonce":nonce}}})
        out = json.loads(obj["result"]["content"][0]["text"])
        assert out["status"] == "ok" and out["source_commit"] == args.expected_commit and out["test_nonce"] == nonce
        assert out["ranking_sha256"] == EXPECTED
        assert out["result"]["catalog_count"] == 659 and out["result"]["route_computations"] == 4
        print(json.dumps({"stage":"recommend","iteration":i+1,"cpu_ms":cpu,"client_ms":elapsed,
            "ranking_sha256":out["ranking_sha256"],"source_commit":out["source_commit"],
            "request_id":out["request_id"],"signing_enabled":"commercial_context" in out}), flush=True)

if __name__ == "__main__":
    main()
