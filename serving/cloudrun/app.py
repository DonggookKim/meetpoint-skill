"""Cloud Run PoC: CPython HTTP adapter for the existing stateless MCP engine."""
import json
import os
import time
from wsgiref.simple_server import make_server

from probe import SOURCE
from mcp_probe import dispatch, VERSIONS, error
from commercial_mcp import MAX_REQUEST_BYTES, key_bytes

def reply(start_response, code, data=None, extra=()):
    from http import HTTPStatus
    payload = b"" if data is None else json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    start_response(f"{code} {HTTPStatus(code).phrase}",
                   [("Content-Type", "application/json"), ("Content-Length", str(len(payload))),
                    ("Cache-Control", "no-store"), *extra])
    return [payload]

def handle(env, start):
    method, path = env["REQUEST_METHOD"], env["PATH_INFO"]
    if path in ("/", "/ping") and method == "GET":
        return reply(start, 200, {"status": "ok", "source_commit": SOURCE, "runtime": "cpython-cloudrun-poc"})
    if path != "/mcp":
        return reply(start, 404, {"error": "not found"})
    if method != "POST":
        return reply(start, 405, {"error": "MCP POST only"}, [("Allow", "POST")])
    # Cloud Run terminates TLS; accept same-origin only when Origin is present.
    origin = env.get("HTTP_ORIGIN")
    host = env.get("HTTP_HOST", "")
    scheme = "https" if env.get("HTTP_X_FORWARDED_PROTO") == "https" else env.get("wsgi.url_scheme", "http")
    if origin and origin != scheme + "://" + host:
        return reply(start, 403, {"error": "Forbidden origin"})
    version = env.get("HTTP_MCP_PROTOCOL_VERSION")
    if version and version not in VERSIONS:
        return reply(start, 400, {"error": "Unsupported MCP protocol version"})
    if not env.get("CONTENT_TYPE", "").lower().startswith("application/json"):
        return reply(start, 415, {"error": "JSON required"})
    signing = os.getenv("MEETPOINT_COMMERCIAL_SIGNING_KEY")
    enabled = key_bytes(signing) is not None
    try:
        length = int(env.get("CONTENT_LENGTH") or "0")
    except ValueError:
        return reply(start, 400, {"error": "invalid content length"})
    limit = MAX_REQUEST_BYTES if enabled else 8192
    if length < 0 or length > limit:
        return reply(start, 413, {"error": "request too large"})
    try:
        msg = json.loads(env["wsgi.input"].read(length))
    except (ValueError, UnicodeError):
        return reply(start, 400, error(None, -32700, "Parse error"))
    params = msg.get("params") if isinstance(msg, dict) else None
    is_attach = enabled and isinstance(params, dict) and msg.get("method") == "tools/call" and params.get("name") == "attach_commercial"
    if length > 8192 and not is_attach:
        return reply(start, 413, {"error": "request too large"})
    code, result = dispatch(msg, enable_general=True, commercial_key=signing)
    return reply(start, code, result)

def application(env, start_response):
    # Single Gunicorn synchronous worker; process CPU is directional per request,
    # not GCP billing time, and excludes startup/network transfer.
    cpu, wall = time.process_time_ns(), time.perf_counter_ns()
    status = None
    def start(s, headers):
        nonlocal status
        status = int(s.split()[0])
        headers = headers + [("X-MeetPoint-CPU-Ms", f"{(time.process_time_ns()-cpu)/1e6:.3f}")]
        return start_response(s, headers)
    try:
        return handle(env, start)
    finally:
        print(json.dumps({"event":"meetpoint_cloudrun_poc","source_commit":SOURCE,
            "status":status,"path":env["PATH_INFO"] if env["PATH_INFO"] in ("/","/ping","/mcp") else "other",
            "cpu_ms":round((time.process_time_ns()-cpu)/1e6,3),
            "wall_ms":round((time.perf_counter_ns()-wall)/1e6,3)}), flush=True)

if __name__ == "__main__":
    # Local smoke only; Cloud Run runs Gunicorn.
    with make_server("127.0.0.1", int(os.getenv("PORT", "8080")), application) as server:
        server.serve_forever()
