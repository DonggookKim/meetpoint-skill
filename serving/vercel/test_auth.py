"""Local HTTP contract regression, using actual engine and staged runtime."""
import json
import os
import unittest
from unittest.mock import patch
from app import app, EXPECTED
from probe import SOURCE

class AuthTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
    def rpc(self, method, params=None, headers=None, id=1):
        return self.client.post("/mcp", json={"jsonrpc":"2.0","id":id,"method":method,"params":params or {}}, headers=headers or {})
    def test_default_closed(self):
        for flag in ("", "false", "TRUE", "1"):
            with patch.dict(os.environ, {"MEETPOINT_POC_ALLOW_ANONYMOUS":flag,"MEETPOINT_POC_TOKEN":"test"}):
                self.assertEqual(self.rpc("initialize").status_code, 404)
    def test_token(self):
        token = "x"*32
        with patch.dict(os.environ, {"MEETPOINT_POC_ALLOW_ANONYMOUS":"false","MEETPOINT_POC_TOKEN":token}):
            self.assertEqual(self.rpc("tools/list").status_code,404)
            self.assertEqual(self.rpc("tools/list",headers={"Authorization":"Bearer wrong"}).status_code,404)
            self.assertEqual(self.rpc("tools/list",headers={"Authorization":"Bearer "+token}).status_code,200)
    def test_anonymous(self):
        with patch.dict(os.environ, {"MEETPOINT_POC_ALLOW_ANONYMOUS":"true","MEETPOINT_POC_TOKEN":"","MEETPOINT_COMMERCIAL_SIGNING_KEY":""}):
            init = self.rpc("initialize",{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"test","version":"1"}})
            self.assertEqual(init.status_code,200)
            self.assertEqual(init.json["result"]["protocolVersion"],"2025-03-26")
            notification = self.client.post("/mcp", json={"jsonrpc":"2.0","method":"notifications/initialized"})
            self.assertEqual(notification.status_code,202)
            self.assertEqual(notification.data,b"")
            tools = self.rpc("tools/list")
            self.assertEqual(tools.status_code,200)
            self.assertEqual({t["name"] for t in tools.json["result"]["tools"]},{"recommend","recommend_fixed"})
            self.assertEqual(self.rpc("tools/list",headers={"Origin":"https://example.invalid"}).status_code,403)
            self.assertEqual(self.rpc("tools/list",headers={"MCP-Protocol-Version":"invalid"}).status_code,400)
            self.assertEqual(self.client.post("/mcp",data=b"x"*8193,content_type="application/json").status_code,413)
            self.assertEqual(self.client.get("/mcp").status_code,405)
            origins = [{"id":i,"station":s,"mode":"transit"} for i,s in zip("ABCD",("사당역","야탑역","왕십리역","군자역"))]
            r = self.rpc("tools/call",{"name":"recommend","arguments":{"origins":origins,"graph_weight":"adjusted","response_detail":"compact","commercial_region_budget":2,"test_nonce":"vercel-anon-regression"}})
            self.assertEqual(r.status_code,200)
            out = json.loads(r.json["result"]["content"][0]["text"])
            self.assertEqual(out["status"],"ok")
            self.assertEqual(out["source_commit"],SOURCE)
            self.assertEqual(out["ranking_sha256"],EXPECTED)
            self.assertEqual(out["test_nonce"],"vercel-anon-regression")
            self.assertNotIn("commercial_context",out)
            self.assertGreater(float(r.headers["X-MeetPoint-CPU-Ms"]),0)

if __name__ == "__main__":
    unittest.main()
