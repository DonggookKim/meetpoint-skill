import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/meetpoint/scripts"))
from core import *

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.origins = parse_origins([{"id":"a","lat":37,"lon":127,"mode":"straight"},
                                     {"id":"b","lat":37.1,"lon":127,"mode":"straight"}])

    def test_geometry_and_cache(self):
        e = Evaluation(self.origins, GeometryProvider())
        p = Point("mid", 37.05, 127)
        r = e.evaluate(p)
        self.assertAlmostEqual(r["sd"], 0, places=6)
        self.assertIs(r, e.evaluate(p))
        self.assertEqual(len(e.cache), 1)

    def test_mixed_unit_rejected(self):
        with self.assertRaises(ValueError):
            parse_origins([{"id":"a","lat":37,"lon":127,"mode":"straight"},
                           {"id":"b","lat":37.1,"lon":127,"mode":"transit"}])

    def test_evidence_missing_and_provenance(self):
        origins = [Origin(o.point, "transit") for o in self.origins]
        target = Point("x",37.05,127)
        row = {"origin_id":"a","destination":target.__dict__,"mode":"transit",
               "time_basis":"scheduled:demo","source":"https://example.org/route",
               "status":"ok","duration_seconds":123}
        e = Evaluation(origins, EvidenceProvider(origins,[row],"scheduled:demo"))
        r = e.evaluate(target)
        self.assertNotIn("mean",r)
        self.assertEqual(r["costs"][1]["status"],"missing")
        self.assertEqual(r["costs"][0]["value"],123)

    def test_efficiency_cap(self):
        def r(i, mean, sd): return {"point":{"id":i},"mean":mean,"sd":sd,"maximum":mean+sd}
        self.assertEqual([x["point"]["id"] for x in ranking([r("a",10,4),r("b",12,1),r("c",40,0)])],["b","a"])

    def test_invalid_coordinate(self):
        with self.assertRaises(ValueError):
            coord(float("nan"),127)
