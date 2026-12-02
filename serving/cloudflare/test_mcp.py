"""Local MCP protocol and real engine parity; run after prepare_runtime.py."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/"src"))
from mcp_probe import dispatch,TOOL

def call(method, params=None, id=1):
    msg={"jsonrpc":"2.0","method":method,"id":id}
    if params is not None: msg["params"]=params
    status,res=dispatch(msg)
    assert status==200
    return res

assert call("initialize",{"protocolVersion":"2025-11-25"})["result"]["protocolVersion"]=="2025-11-25"
assert dispatch({"jsonrpc":"2.0","method":"notifications/initialized"})==(202,None)
assert call("tools/list")["result"]["tools"]==[TOOL]
assert "error" in call("tools/call",{"name":"recommend_fixed","arguments":{"weight":"bad"}})
assert "error" in call("tools/call",{"name":"recommend_fixed","arguments":{"origins":["other"]}})
for w,h in [("adjusted","aba6428da6fb0657c3db98fb8755cbb02a9c7d706ecbfc5d9faf93db809223a4"),("raw","ebcdf3785826b3a84ca389b223ad1e308ee4998ba20f64f90a80588268eb7e95")]:
    output=call("tools/call",{"name":"recommend_fixed","arguments":{"weight":w,"test_nonce":"local-check"}})["result"]
    assert not output.get("isError"), output
    d=json.loads(output["content"][0]["text"])
    assert d["ranking_sha256"]==h and d["test_nonce"]=="local-check"
    assert d["catalog_count"]==659 and d["route_computations"]==4
    assert [m["status"] for m in d["methods"]]==["ok","partial","ok","ok"]
    print(w, "MCP result parity",h)
