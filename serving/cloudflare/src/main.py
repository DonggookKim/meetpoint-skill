from urllib.parse import urlparse, parse_qs
from workers import WorkerEntrypoint, Response
from probe import PATHS, run_probe
from split_probe import SPLIT_PATHS, split_run
import traceback
from mcp_probe import dispatch, VERSIONS, error

class Default(WorkerEntrypoint):
    async def fetch(self, request):
        url = urlparse(request.url)
        stage = url.path.strip("/")
        if stage == "mcp":
            # Streamable HTTP stateless JSON response; no SSE or server sessions.
            origin = request.headers.get("Origin")
            if origin and origin != url.scheme + "://" + url.netloc:
                return Response("Forbidden origin", status=403)
            if request.method != "POST":
                return Response("MCP POST only", status=405, headers={"Allow":"POST"})
            version = request.headers.get("MCP-Protocol-Version")
            if version and version not in VERSIONS:
                return Response("Unsupported MCP protocol version", status=400)
            if not (request.headers.get("Content-Type") or "").lower().startswith("application/json"):
                return Response("JSON required", status=415)
            try:
                raw = await request.text()
                if len(raw.encode("utf-8")) > 8192:
                    return Response("Request too large", status=413)
                import json
                msg = json.loads(raw)
            except Exception:
                return Response.json(error(None,-32700,"Parse error"),status=400)
            # Keep the existing public fixed fixture unchanged by default.
            # Enable general input only in a deliberately configured, access-controlled preview.
            enable_general = getattr(self.env, "MEETPOINT_ENABLE_GENERAL", None) == "true"
            status, reply = dispatch(msg, enable_general=enable_general)
            if reply is None:
                return Response("",status=status)
            return Response.json(reply,status=status,headers={"Cache-Control":"no-store"})
        if request.method not in ("GET", "POST"):
            return Response("GET/POST only", status=405)
        if not stage:
            return Response.json({"demo": "MeetPoint Python runtime probe",
                                  "endpoints": ["/"+p for p in PATHS+SPLIT_PATHS]})
        if stage not in PATHS+SPLIT_PATHS:
            return Response("Not found", status=404)
        query = parse_qs(url.query)
        weight = query.get("weight", ["adjusted"])[0]
        if weight not in ("raw", "adjusted"):
            return Response("invalid weight", status=400)
        if stage in SPLIT_PATHS:
            post = stage in ("split/costs", "split/evaluate", "split/search")
            if request.method != ("POST" if post else "GET"):
                return Response("Wrong method", status=405)
            try:
                body = await request.json() if post else None
                if post and (body.get("source_commit") != __import__("probe").SOURCE or body.get("weight") != weight):
                    raise ValueError("source commit/weight mismatch")
                result = split_run(stage, weight, query.get("origin",["A"])[0],
                                   int(query.get("start",["0"])[0]), int(query.get("count",["32"])[0]), body)
                print("meetpoint_split", stage, "ok")
                return Response.json(result, headers={"Cache-Control":"no-store"})
            except Exception as exc:
                print("meetpoint_split", stage, traceback.format_exc())
                return Response.json({"stage":stage,"status":"error","error_type":type(exc).__name__,
                                      "error":str(exc)},status=400 if isinstance(exc, (ValueError,KeyError,TypeError)) else 500)
        if request.method != "GET":
            return Response("GET only", status=405)
        result = run_probe(stage, weight)
        print("meetpoint_probe", stage, result["status"], result["timings_ms"])
        return Response.json(result, status=200 if result["status"] == "ok" else 500,
                             headers={"Cache-Control": "no-store"})
