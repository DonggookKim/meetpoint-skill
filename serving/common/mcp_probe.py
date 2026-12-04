"""Stateless Streamable HTTP MCP adapter; general execution is opt-in for preview."""
import json
from split_probe import split_run
from probe import SOURCE
from recommend import DATASET, SCHEMA_VERSION, TOOL as GENERAL_TOOL, execute as execute_general, dataset_catalogs
from commercial_mcp import TOOL as COMMERCIAL_TOOL, execute as execute_commercial, key_bytes
from contracts import ProviderError

VERSIONS = ("2025-03-26", "2025-06-18", "2025-11-25")
TOOL = {
    "name": "recommend_fixed",
    "description": "Use only for an explicitly requested fixed-input regression or execution verification test (고정 입력 회귀 테스트, 실행 검증) for Sadang, Yatap, Wangsimni and Gunja. Never use for ordinary meeting-place recommendations, even with these exact stations; use recommend instead. Executes the actual original engine and returns A-D costs, rankings and verification evidence, not live travel times or commercial evidence.",
    "inputSchema": {"type":"object","properties":{
        "weight":{"type":"string","enum":["adjusted","raw"],"default":"adjusted"},
        "test_nonce":{"type":"string","maxLength":64,"description":"Optional caller-provided test identifier echoed in actual response."}
    },"additionalProperties":False},
    "annotations":{"title":"Run fixed MeetPoint test","readOnlyHint":True,"destructiveHint":False,"idempotentHint":True,"openWorldHint":False}
}

def error(id, code, message):
    return {"jsonrpc":"2.0","id":id,"error":{"code":code,"message":message}}

def result(id, value):
    return {"jsonrpc":"2.0","id":id,"result":value}

def execute(weight, nonce):
    actual = split_run("split/prepared", weight)
    data = actual["data"]
    ranking = data["ranking"]
    # Compact transport projection only. No substitute ranking or fabricated status.
    methods = []
    for method in ranking["methods"]:
        regions = []
        for region in method["regions"]:
            row = region["representative"]
            regions.append({"target_id":region["target_id"],
                            "station":row["point"]["station"],
                            "costs":[c["value"] for c in row["costs"]],
                            "mean":row.get("mean"),"sd":row.get("sd"),"maximum":row.get("maximum")})
        methods.append({"method":method["method"],"status":method["status"],"regions":regions})
    return {"status":"ok","fixture":"seoul-four-stations-v1","test_nonce":nonce,
            "source_commit":actual["source_commit"],"ranking_sha256":data["ranking_sha256"],
            "weight":weight,"unit":ranking["unit"],"origins":["사당역","야탑역","왕십리역","군자역"],
            "catalog_count":ranking["catalog_count"],"route_computations":ranking["route_computations"],
            "mean_cap":ranking["reference"]["mean_cap"],"mean_slack":ranking["reference"]["mean_slack"],
            "reference_policy":ranking["reference"]["policy"],"methods":methods,
            "scope":"experimental static graph costs, not real trip durations; no commercial search or detailed route output"}

def dispatch(msg, *, enable_general=False, commercial_key=None):
    enable_commercial = enable_general and key_bytes(commercial_key) is not None
    if not isinstance(msg,dict) or msg.get("jsonrpc")!="2.0" or not isinstance(msg.get("method"),str):
        return 200,error(None,-32600,"Invalid Request")
    method=msg["method"]
    if "id" not in msg:
        # Stateless: acknowledge notifications without starting work.
        return 202,None
    id=msg["id"]
    params=msg.get("params",{})
    if not isinstance(params,dict):
        return 200,error(id,-32602,"Invalid params")
    if method=="initialize":
        version=params.get("protocolVersion")
        return 200,result(id,{"protocolVersion":version if version in VERSIONS else VERSIONS[-1],
                              "capabilities":{"tools":{}},"serverInfo":{"name":"meetpoint-cloudflare-poc","version":"0.3.0" if enable_commercial else ("0.2.0" if enable_general else "0.1.0")}})
    if method=="ping":
        return 200,result(id,{})
    if method=="tools/list":
        return 200,result(id,{"tools":[TOOL] + ([GENERAL_TOOL] if enable_general else []) + ([COMMERCIAL_TOOL] if enable_commercial else [])})
    if method=="tools/call":
        if enable_general and params.get("name")==GENERAL_TOOL["name"]:
            return dispatch_general(id, params.get("arguments", {}),
                                    lambda args: execute_general(args, commercial_key=commercial_key), "recommend")
        if enable_commercial and params.get("name")==COMMERCIAL_TOOL["name"]:
            return dispatch_general(id, params.get("arguments", {}),
                                    lambda args: execute_commercial(args, commercial_key, DATASET["sha256"], catalog_resolvers=dataset_catalogs()),
                                    "attach_commercial")
        if params.get("name")!=TOOL["name"]:
            return 200,error(id,-32602,"Unknown tool")
        args=params.get("arguments",{})
        if not isinstance(args,dict) or set(args)-{"weight","test_nonce"}:
            return 200,error(id,-32602,"Invalid arguments")
        weight=args.get("weight","adjusted")
        nonce=args.get("test_nonce","")
        if weight not in ("adjusted","raw") or not isinstance(nonce,str) or len(nonce)>64:
            return 200,error(id,-32602,"Invalid weight or test_nonce")
        try:
            data=execute(weight,nonce)
            print("meetpoint_mcp",SOURCE,weight,"ok")
            return 200,result(id,{"content":[{"type":"text","text":json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False)}]})
        except Exception as exc:
            print("meetpoint_mcp",SOURCE,weight,type(exc).__name__)
            return 200,result(id,{"isError":True,"content":[{"type":"text","text":"Engine execution failed: "+type(exc).__name__}]})
    return 200,error(id,-32601,"Method not found")

def dispatch_general(id, args, executor, tool_name):
    """No request contents in logs; preserve stable ProviderError codes."""
    try:
        data = executor(args)
        payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        print("meetpoint_mcp", SOURCE, tool_name, "ok")
        return 200, result(id, {"content": [{"type": "text", "text": payload}]})
    except ProviderError as exc:
        data = exc.as_dict()
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        data = {"status": "error", "code": "invalid_input", "reason": str(exc)}
    except Exception as exc:
        print("meetpoint_mcp", SOURCE, tool_name, type(exc).__name__)
        data = {"status": "error", "code": "engine_execution_failed",
                "reason": type(exc).__name__}
    data.update(schema_version=SCHEMA_VERSION, source_commit=SOURCE)
    print("meetpoint_mcp", SOURCE, tool_name, data["code"])
    return 200, result(id, {"isError": True, "content": [
        {"type": "text", "text": json.dumps(data, ensure_ascii=False, allow_nan=False)}]})
