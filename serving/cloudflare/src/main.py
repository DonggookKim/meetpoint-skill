from urllib.parse import urlparse, parse_qs
from workers import WorkerEntrypoint, Response
from probe import PATHS, run_probe
from split_probe import SPLIT_PATHS, split_run
import traceback

class Default(WorkerEntrypoint):
    async def fetch(self, request):
        url = urlparse(request.url)
        stage = url.path.strip("/")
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
