import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/meetpoint/scripts"))
from core import GeometryProvider, Origin, Point
from contracts import MeetingRegion
from station_providers import CustomTargetProvider
from meeting_regions import TargetBufferProvider, contains, distance_from_center, build_selected_regions
from target_search import run_target_search


class MeetingRegionTests(unittest.TestCase):
    def setUp(self):
        self.catalog = CustomTargetProvider([
            {"target_id": str(i), "name": "parking " + str(i), "type": "parking",
             "point": {"lat": 37 + i*.001, "lon": 127}} for i in range(3)]).discover()

    def test_radius_and_containment(self):
        target = self.catalog.targets[0]
        p = TargetBufferProvider()
        region = p.build(target)
        self.assertIsInstance(region, MeetingRegion)
        self.assertEqual(region.boundary["radius_m"], 500)
        self.assertTrue(contains(region, 37.004, 127))
        self.assertFalse(contains(region, 37.005, 127))
        self.assertAlmostEqual(distance_from_center(region,37,127),0)
        larger = TargetBufferProvider(1000).build(target)
        self.assertTrue(contains(larger,37.005,127))
        self.assertNotEqual(larger.region_id, region.region_id)
        for invalid in (0,-1,float("nan"),True):
            with self.assertRaises(ValueError):
                TargetBufferProvider(invalid)

    def test_dedup_and_membership(self):
        origins = [Origin(Point("a",37,127),"straight"),
                   Origin(Point("b",37.002,127),"straight")]
        out = run_target_search(origins, self.catalog, GeometryProvider(), top_k=3)
        found = build_selected_regions(self.catalog, out["methods"], TargetBufferProvider())
        self.assertEqual(len(found),len({x["target"]["target_id"] for x in found}))
        expected = {(m["method"], i, x["target_id"]) for m in out["methods"]
                    for i,x in enumerate(m["regions"],1)}
        actual = {(s["method"], s["rank"], x["target"]["target_id"])
                  for x in found for s in x["selections"]}
        self.assertEqual(expected,actual)
        self.assertTrue(any(len(x["selections"]) >= 2 for x in found))
        self.assertTrue(all(x["region"]["boundary"]["radius_m"] == 500 for x in found))
