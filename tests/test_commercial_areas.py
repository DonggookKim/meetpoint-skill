import sys
import unittest
from pathlib import Path
from dataclasses import asdict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/meetpoint/scripts"))
from core import Point
from contracts import Target
from meeting_regions import TargetBufferProvider
from commercial_areas import WebCommercialAreaProvider


class CommercialTests(unittest.TestCase):
    def setUp(self):
        self.region = TargetBufferProvider().build(Target("p","parking","fixture",Point("p",37,127)))
        self.rid = self.region.region_id

    def query(self, category="cafe", status="ok"):
        return {"region_id":self.rid,"query_id":category,"category":category,
                "query":"synthetic " + category,"status":status}

    def observation(self, category="cafe", **kwargs):
        return {"region_id":self.rid,"query_id":category,"category":category,
                "observation_id":category,"name":"synthetic " + category,
                "source":"https://example.org/fixture","evidence":"synthetic fixture only", **kwargs}

    def test_unknown_without_search_and_failed_search(self):
        for searches in ([], [self.query(status="error")], [self.query(status="no_results")]):
            p = WebCommercialAreaProvider(evidence_kind="fixture", searches=searches)
            e = p.evaluate(self.region)
            self.assertEqual(e.status,"unknown")
            self.assertFalse(e.coverage["counts_are_inventory"])
            self.assertIs(p.evaluate(self.region),e)

    def test_partial_unverified_and_missing_category(self):
        p = WebCommercialAreaProvider(evidence_kind="fixture", searches=[self.query()],
                                      observations=[self.observation()])
        e = p.evaluate(self.region)
        self.assertEqual(e.status,"partial")
        self.assertEqual(e.observations[0]["location_status"],"coordinates_unverified")
        self.assertEqual(e.evidence_kind,"fixture")
        self.assertEqual(e.coverage["confirmed_categories"],[])

    def test_inside_outside_and_complete(self):
        coords = {"lat":37,"lon":127,"coordinate_source":"https://example.org/coords"}
        for lat, expected in ((37,"ok"),(37.1,"unknown")):
            p = WebCommercialAreaProvider(evidence_kind="fixture",categories=["cafe"],
                                          searches=[self.query()],
                                          observations=[self.observation(**dict(coords,lat=lat))])
            e = p.evaluate(self.region)
            self.assertEqual(e.status,expected)
            self.assertEqual(e.observations[0]["location_status"],
                             "inside_radius" if lat == 37 else "outside_radius")
            self.assertEqual(len(p.cache),1)

    def test_reject_unmatched_duplicate_and_unselected(self):
        o = self.observation()
        with self.assertRaises(ValueError):
            WebCommercialAreaProvider(evidence_kind="fixture",observations=[o])
        with self.assertRaises(ValueError):
            WebCommercialAreaProvider(evidence_kind="fixture",searches=[self.query()],observations=[o,o])
        with self.assertRaises(ValueError):
            WebCommercialAreaProvider(evidence_kind="fixture",searches=[self.query()],
                                      observations=[dict(o, lat=37)])
        p = WebCommercialAreaProvider(evidence_kind="fixture",searches=[self.query()],observations=[o])
        with self.assertRaises(ValueError):
            p.evaluate_selected([])
        selected = [{"region":asdict(self.region)}]
        self.assertEqual(p.evaluate_selected(selected)[self.rid]["status"],"partial")
