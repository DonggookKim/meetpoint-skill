import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/meetpoint/scripts"))
from meetpoint import run

class IsochroneTests(unittest.TestCase):
    def setUp(self):
        self.req={"origins":[{"id":"a","lat":37,"lon":127,"mode":"straight"},
                             {"id":"b","lat":37.1,"lon":127,"mode":"straight"}]}
    def test_empty_intersection(self):
        r=run(dict(self.req,max_cost=10))["methods"][2]
        self.assertEqual(r["status"],"ok")
        self.assertEqual(r["reachable_count"],0)
        self.assertEqual(r["regions"],[])
    def test_shared_reachability(self):
        r=run(dict(self.req,max_cost=8000))["methods"][2]
        self.assertGreater(r["reachable_count"],0)
        self.assertEqual(r["unit"],"m")
        for region in r["regions"]:
            self.assertLessEqual(region["representative"]["maximum"],8000)
    def test_default_threshold(self):
        self.assertEqual(run(self.req)["methods"][2]["threshold_policy"],"1.2_times_sampled_minimax")
