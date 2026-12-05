"""Vercel primary MCP adapter; original engine and protocol are shared."""
import asyncio
import hmac
import json
import os
from pathlib import Path
import re
import sys
import time
from types import SimpleNamespace
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from flask import Flask, Response, request

sys.path.insert(0, str(Path(__file__).resolve().parent / "runtime"))
from probe import SOURCE, PATHS, run_probe
from mcp_probe import dispatch, VERSIONS, error
from commercial_mcp import MAX_REQUEST_BYTES, key_bytes
from split_probe import SPLIT_PATHS, split_run
import debug_probe as debug

from public_pages import public_pages

app = Flask(__name__)
app.register_blueprint(public_pages)
app.config["MAX_CONTENT_LENGTH"] = MAX_REQUEST_BYTES
EXPECTED = "aba6428da6fb0657c3db98fb8755cbb02a9c7d706ecbfc5d9faf93db809223a4"

def reply(data, status=200, headers=None):
    payload = "" if data is None else json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return Response(payload, status=status, content_type="application/json", headers={"Cache-Control":"no-store", **(headers or {})})

def authorized():
    if os.getenv("MEETPOINT_POC_ALLOW_ANONYMOUS") == "true":
        return True
    secret = key_bytes(os.getenv("MEETPOINT_POC_TOKEN"))
    supplied = request.headers.get("Authorization", "")
    return secret is not None and hmac.compare_digest(supplied.encode(), b"Bearer " + secret)

def signing_key():
    return os.getenv("MEETPOINT_COMMERCIAL_SIGNING_KEY")

def debug_allowed():
    env = SimpleNamespace(MEETPOINT_ENV=os.getenv("VERCEL_ENV",""), MEETPOINT_DEBUG=os.getenv("MEETPOINT_DEBUG",""), MEETPOINT_DEBUG_TOKEN=os.getenv("MEETPOINT_DEBUG_TOKEN"))
    return debug.allowed(env, request.headers.get("Authorization"))

def read_json(limit):
    if request.content_length is not None and request.content_length > limit:
        raise OverflowError()
    raw = request.stream.read(limit + 1)
    if len(raw) > limit:
        raise OverflowError()
    return json.loads(raw), len(raw)

def timing(start_cpu, start_wall):
    return round((time.thread_time_ns()-start_cpu)/1e6,3), round((time.perf_counter_ns()-start_wall)/1e6,3)

@app.get("/")
@app.get("/ping")
def ping():
    return reply({"status":"ok","source_commit":SOURCE,"runtime":"cpython-vercel-poc","python":sys.version.split()[0],"region":os.getenv("VERCEL_REGION","local")})

@app.route("/mcp", methods=["GET","POST","DELETE"])
def mcp():
    if not authorized():
        return reply({"error":"not found"}, 404)
    start_cpu, start_wall = time.thread_time_ns(), time.perf_counter_ns()
    method, tool, reason, engine_id, ranking, engine_status = None, None, None, None, None, None
    response = None
    def finish(data, status, why=None):
        nonlocal response, reason
        reason = why
        response = reply(data, status, {"Allow":"POST"} if status == 405 else None)
        return response
    try:
        origin = request.headers.get("Origin")
        scheme = "https" if request.headers.get("X-Forwarded-Proto") == "https" else request.scheme
        if origin and origin != scheme + "://" + request.host:
            return finish({"error":"Forbidden origin"},403,"origin")
        if request.method != "POST":
            return finish({"error":"MCP POST only"},405,"method")
        version = request.headers.get("MCP-Protocol-Version")
        if version and version not in VERSIONS:
            return finish({"error":"Unsupported MCP protocol version"},400,"protocol_version")
        if request.mimetype != "application/json":
            return finish({"error":"JSON required"},415,"content_type")
        key = signing_key()
        enabled = key_bytes(key) is not None
        try:
            msg, size = read_json(MAX_REQUEST_BYTES if enabled else 8192)
        except OverflowError:
            return finish({"error":"request too large"},413,"body_size")
        except (ValueError, UnicodeError):
            return finish(error(None,-32700,"Parse error"),400,"parse")
        params = msg.get("params") if isinstance(msg,dict) else None
        raw_method = msg.get("method") if isinstance(msg,dict) else None
        method = raw_method if raw_method in ("initialize","notifications/initialized","ping","tools/list","tools/call") else "other"
        raw_tool = params.get("name") if isinstance(params,dict) and method == "tools/call" else None
        tool = raw_tool if raw_tool in ("recommend","recommend_fixed","attach_commercial") else None
        if size > 8192 and not (enabled and method == "tools/call" and tool == "attach_commercial"):
            return finish({"error":"request too large"},413,"body_size")
        status, result = dispatch(msg, enable_general=True, commercial_key=key)
        # Parse only bounded server-owned correlation fields, never log request body, token or evidence.
        if method == "initialize" and isinstance(result,dict) and "result" in result:
            result["result"]["serverInfo"]["name"] = "meetpoint-vercel"
        if tool and isinstance(result,dict):
            try:
                data = json.loads(result["result"]["content"][0]["text"])
                engine_id = data.get("request_id")
                ranking = data.get("ranking_sha256")
                engine_status = data.get("status")
                reason = data.get("code") if engine_status == "error" else None
            except (KeyError, TypeError, ValueError, IndexError):
                pass
        if isinstance(result,dict) and "error" in result:
            reason = "jsonrpc_error"
        return finish(result,status,reason)
    finally:
        cpu, wall = timing(start_cpu,start_wall)
        if response is not None:
            response.headers["X-MeetPoint-CPU-Ms"] = str(cpu)
            response.headers["X-MeetPoint-Wall-Ms"] = str(wall)
        print(json.dumps({"event":"meetpoint_vercel_poc","source_commit":SOURCE,"cpu_ms":cpu,"wall_ms":wall,
            "status":response.status_code if response is not None else 500,"method":method,"tool":tool,
            "reason":reason,"engine_status":engine_status,"request_id":engine_id,"ranking_sha256":ranking}),flush=True)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

class FixtureResponse:
    def __init__(self,status,headers,raw):
        self.status,self.headers,self.raw=status,headers,raw
    async def text(self):
        return self.raw.decode("utf-8")

async def fixture_transport(url, redirect, headers):
    # Common debug core supplies only a commit-pinned public fixture URL.
    expected = debug.FIXTURE_URL_PREFIX + SOURCE + debug.FIXTURE_PATH
    if url != expected or redirect != "manual":
        raise ValueError("unexpected fixture URL")
    def fetch():
        opener=build_opener(NoRedirect())
        try:
            response=opener.open(Request(url,headers=headers),timeout=2.5)
        except HTTPError as exc:
            response=exc
        with response:
            return FixtureResponse(response.code,response.headers,response.read(debug.MAX_PAGE_BYTES+1))
    return await asyncio.to_thread(fetch)

@app.route("/debug/<path:stage>", methods=["POST"])
def debug_route(stage):
    if not debug_allowed():
        return reply({"error":"not found"},404)
    did=request.headers.get("X-MeetPoint-Debug-Id","")
    if not re.fullmatch(r"[0-9a-f]{32}",did):
        return reply({"error":"Invalid debug ID"},400)
    if stage not in debug.STAGES and not (stage.startswith("split/") and stage.removeprefix("split/") in debug.SPLIT):
        return reply({"error":"not found"},404)
    start_cpu,start_wall=time.thread_time_ns(),time.perf_counter_ns()
    result={"debug_id":did,"source_commit":SOURCE,"environment":"preview","stage":stage}
    print("meetpoint_debug",did,SOURCE,stage,"start",flush=True)
    try:
        body,_=read_json(debug.MAX_BODY)
        result.update(asyncio.run(debug.execute(stage,body,fixture_transport,signing_key())))
        status=200 if result["status"]=="ok" else 502
    except (ValueError,TypeError,KeyError,OverflowError) as exc:
        result.update(status="error",error_type=type(exc).__name__)
        status=400
    except Exception as exc:
        result.update(status="error",error_type=type(exc).__name__)
        status=500
    cpu,wall=timing(start_cpu,start_wall)
    result["cpu"]={"used_ms":cpu,"measurement_source":"python_handler_thread_cpu","excludes_transport_threads":True}
    result["wall_ms"]=wall
    print(json.dumps({"event":"meetpoint_debug","debug_id":did,"source_commit":SOURCE,"stage":stage,"status":status,"cpu_ms":cpu,"wall_ms":wall}),flush=True)
    return reply(result,status)

@app.route("/<path:stage>",methods=["GET","POST"])
def legacy_probe(stage):
    # Same legacy probe functionality, but operator-only Preview rather than public CPU-intensive endpoints.
    if not debug_allowed() or stage not in PATHS+SPLIT_PATHS:
        return reply({"error":"not found"},404)
    weight=request.args.get("weight","adjusted")
    if weight not in ("raw","adjusted"):
        return reply({"error":"invalid weight"},400)
    if stage in SPLIT_PATHS:
        post=stage in ("split/costs","split/evaluate","split/search")
        if request.method != ("POST" if post else "GET"):
            return reply({"error":"wrong method"},405)
        try:
            body=read_json(debug.MAX_BODY)[0] if post else None
            if post and (not isinstance(body,dict) or body.get("source_commit")!=SOURCE or body.get("weight")!=weight):
                raise ValueError("source commit/weight mismatch")
            origin=request.args.get("origin","A")
            start,count=int(request.args.get("start",0)),int(request.args.get("count",32))
            if origin not in "ABCD" or len(origin)!=1 or not 0<=start<debug.SIZE or not 1<=count<=debug.SIZE:
                raise ValueError("invalid split options")
            return reply(split_run(stage,weight,origin,start,count,body))
        except (ValueError,TypeError,KeyError,OverflowError) as exc:
            return reply({"stage":stage,"status":"error","error_type":type(exc).__name__},400)
    if request.method!="GET":
        return reply({"error":"GET only"},405)
    result=run_probe(stage,weight)
    return reply(result,200 if result["status"]=="ok" else 500)
