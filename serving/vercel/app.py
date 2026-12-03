"""Opt-in anonymous or token-protected benchmark-only Flask adapter. Original MCP engine is unchanged."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import sys
import time
from flask import Flask, Response, request

sys.path.insert(0, str(Path(__file__).resolve().parent / "runtime"))
from probe import SOURCE
from mcp_probe import dispatch, VERSIONS, error

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8192
EXPECTED = "aba6428da6fb0657c3db98fb8755cbb02a9c7d706ecbfc5d9faf93db809223a4"

def reply(data, status=200):
    payload = "" if data is None else json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return Response(payload, status=status, content_type="application/json", headers={"Cache-Control":"no-store"})

def authorized():
    # Only explicit opt-in allows unauthenticated requests for the temporary PoC.
    if os.getenv("MEETPOINT_POC_ALLOW_ANONYMOUS") == "true":
        return True
    secret = os.getenv("MEETPOINT_POC_TOKEN", "")
    supplied = request.headers.get("Authorization", "")
    return len(secret.encode()) >= 32 and hmac.compare_digest(supplied.encode(), ("Bearer " + secret).encode())

@app.get("/")
@app.get("/ping")
def ping():
    return reply({"status":"ok","source_commit":SOURCE,"runtime":"cpython-vercel-poc","python":sys.version.split()[0],"region":os.getenv("VERCEL_REGION","local")})

@app.post("/mcp")
def mcp():
    if not authorized():
        return reply({"error":"not found"}, 404)
    start_cpu, start_wall = time.thread_time_ns(), time.perf_counter_ns()
    origin = request.headers.get("Origin")
    scheme = "https" if request.headers.get("X-Forwarded-Proto") == "https" else request.scheme
    if origin and origin != scheme + "://" + request.host:
        return reply({"error":"Forbidden origin"}, 403)
    version = request.headers.get("MCP-Protocol-Version")
    if version and version not in VERSIONS:
        return reply({"error":"Unsupported MCP protocol version"}, 400)
    if request.mimetype != "application/json":
        return reply({"error":"JSON required"}, 415)
    try:
        msg = json.loads(request.get_data())
    except (ValueError, UnicodeError):
        return reply(error(None,-32700,"Parse error"),400)
    status, result = dispatch(msg, enable_general=True, commercial_key=None)
    response = reply(result, status)
    cpu = round((time.thread_time_ns()-start_cpu)/1e6,3)
    wall = round((time.perf_counter_ns()-start_wall)/1e6,3)
    response.headers["X-MeetPoint-CPU-Ms"] = str(cpu)
    response.headers["X-MeetPoint-Wall-Ms"] = str(wall)
    print(json.dumps({"event":"meetpoint_vercel_poc","source_commit":SOURCE,"cpu_ms":cpu,"wall_ms":wall,"status":status}),flush=True)
    return response
