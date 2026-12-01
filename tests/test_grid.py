import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/meetpoint/scripts"))
from meetpoint import run
from spatial import components

class GridTests(unittest.TestCase):
    def test_components(self):
        self.assertEqual(components([(0,0),(1,0),(4,4)]),[[(0,0),(1,0)],[(4,4)]])
    def test_grid_midpoint(self):
        r=run({"origins":[{"id":"a","lat":37,"lon":127,"mode":"straight"},
                          {"id":"b","lat":37.1,"lon":127,"mode":"straight"}]})
        a=r["methods"][0]
        self.assertEqual(a["status"],"ok")
        self.assertAlmostEqual(a["regions"][0]["representative"]["sd"],0,places=5)
        self.assertEqual(r["unit"],"m")
    def test_missing_evidence(self):
        r=run({"provider":"web_evidence","time_basis":"test","origins":[
            {"id":"a","lat":37,"lon":127,"mode":"transit"},{"id":"b","lat":37.01,"lon":127,"mode":"walking"}]})
        self.assertEqual(r["methods"][0]["status"],"unsupported")
        self.assertEqual(r["methods"][0]["regions"],[])
