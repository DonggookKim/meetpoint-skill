"""Cloudflare-only transport adapter for common debug probes."""
import json
import re
from debug_probe import allowed, STAGES, SPLIT, MAX_BODY, SOURCE, execute

async def handle(request, env, stage):
    from workers import Response, fetch
    if not allowed(env, request.headers.get("Authorization")):
        return Response("Not found", status=404)
    if request.method != "POST":
        return Response("POST only", status=405)
    debug_id = request.headers.get("X-MeetPoint-Debug-Id", "")
    if not isinstance(debug_id, str) or not re.fullmatch(r"[0-9a-f]{32}", debug_id):
        return Response("Invalid debug ID", status=400)
    if stage not in STAGES and not (stage.startswith("split/") and stage.removeprefix("split/") in SPLIT):
        return Response("Not found", status=404)
    # Log BEFORE expensive work, so CPU-limit failures can still be correlated.
    print("meetpoint_debug", debug_id, SOURCE, stage, "start")
    result = {"debug_id": debug_id, "source_commit": SOURCE, "environment": "preview", "stage": stage,
              "cpu": {"nominal_free_budget_ms": 10, "used_ms": None,
                      "measurement_source": "cloudflare_invocation_log"},
              "ray_id": request.headers.get("CF-Ray")}
    try:
        declared = request.headers.get("Content-Length")
        if declared is None or not 0 <= int(declared) <= MAX_BODY:
            raise ValueError("invalid body size")
        raw = await request.text()
        if len(raw.encode("utf-8")) > MAX_BODY:
            raise ValueError("body too large")
        result.update(await execute(stage, json.loads(raw), fetch,
                                    getattr(env, "MEETPOINT_COMMERCIAL_SIGNING_KEY", None)))
        status = 200 if result["status"] == "ok" else 502
    except (ValueError, TypeError, KeyError) as exc:
        result.update(status="error", error_type=type(exc).__name__)
        status = 400
    except Exception as exc:
        result.update(status="error", error_type=type(exc).__name__)
        status = 500
    print("meetpoint_debug", debug_id, SOURCE, stage, result["status"])
    return Response.json(result, status=status, headers={"Cache-Control":"no-store"})
