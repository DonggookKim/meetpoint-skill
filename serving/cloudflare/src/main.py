from urllib.parse import urlparse, parse_qs
from workers import WorkerEntrypoint, Response
from probe import PATHS, run_probe

class Default(WorkerEntrypoint):
    async def fetch(self, request):
        url = urlparse(request.url)
        stage = url.path.strip("/")
        if request.method != "GET":
            return Response("GET only", status=405)
        if not stage:
            return Response.json({"demo": "MeetPoint Python runtime probe",
                                  "endpoints": ["/"+p for p in PATHS]})
        if stage not in PATHS:
            return Response("Not found", status=404)
        weight = parse_qs(url.query).get("weight", ["adjusted"])[0]
        if weight not in ("raw", "adjusted"):
            return Response("invalid weight", status=400)
        result = run_probe(stage, weight)
        print("meetpoint_probe", stage, result["status"], result["timings_ms"])
        return Response.json(result, status=200 if result["status"] == "ok" else 500,
                             headers={"Cache-Control": "no-store"})
