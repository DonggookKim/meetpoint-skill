import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/meetpoint/scripts"))
from meetpoint import run

class GraphTests(unittest.TestCase):
    def setUp(self):
        self.req={"provider":"static_transit","origins":[
            {"id":"a","lat":37.4979,"lon":127.0276,"station":"강남역","mode":"transit"},
            {"id":"b","lat":37.3674984,"lon":127.108454,"station":"정자역","mode":"transit"}]}
    def test_graph_and_shared_reachability(self):
        r=run(self.req)
        a,b,c,d=r["methods"]
        self.assertEqual([a["status"],b["status"],c["status"],d["status"]],["unsupported","unsupported","ok","ok"])
        self.assertEqual(r["unique_evaluations"],6)
        best=d["regions"][0]["representative"]
        self.assertEqual(best["point"]["station"],"청계산입구역")
        self.assertEqual([x["value"] for x in best["costs"]],[480,540])
        self.assertEqual(best["sd"],30)
        self.assertEqual(c["regions"][0]["region_id"],d["regions"][0]["region_id"])
    def test_invalid_station_or_access(self):
        self.req["origins"][0]["lat"]=38
        with self.assertRaises(ValueError):
            run(self.req)
    def test_mixed_static_mode_rejected(self):
        self.req["origins"][0]["mode"]="walking"
        with self.assertRaises(ValueError):
            run(self.req)
