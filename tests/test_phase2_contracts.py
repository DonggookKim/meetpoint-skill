import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/meetpoint/scripts"))
from core import Cost, Evaluation, GeometryProvider, EvidenceProvider, Point, Origin, ranking
from contracts import ProviderCapabilities, ProviderError
from station_providers import DirectOriginProvider, StaticTransitGraphProvider


class Phase2ContractsTests(unittest.TestCase):
    def test_capability_and_fixed_cap(self):
        self.assertIsInstance(GeometryProvider.capabilities, ProviderCapabilities)
        self.assertFalse(EvidenceProvider.capabilities.adaptive_queries)
        rows = [{"point": {"id": "a"}, "mean": 10, "sd": 5, "maximum": 15},
                {"point": {"id": "b"}, "mean": 13, "sd": 0, "maximum": 13}]
        self.assertEqual([r["point"]["id"] for r in ranking(rows, mean_cap=13)], ["b", "a"])
        self.assertEqual(ranking(rows, mean_cap=9), [])

    def test_mixed_time_basis_rejected(self):
        class Mixed:
            unit = "s"
            def cost(self, origin, target):
                return Cost(10, "s", "ok", "fixture", origin.point.id)
        origins = [Origin(Point(i, 37, 127), "transit") for i in ("a", "b")]
        with self.assertRaisesRegex(ValueError, "mixed time bases"):
            Evaluation(origins, Mixed()).evaluate(Point("t", 37, 127))

    def test_structured_station_errors_and_access(self):
        direct = DirectOriginProvider(StaticTransitGraphProvider().load().catalog)
        for name, code in (("양평역", "station_ambiguous"), ("not a station", "station_not_found")):
            with self.assertRaises(ProviderError) as ctx:
                direct.station(name)
            self.assertEqual(ctx.exception.code, code)
        with self.assertRaises(ProviderError) as ctx:
            direct.station("강남", point=Point("p", 35, 129))
        self.assertEqual(ctx.exception.code, "station_coordinate_mismatch")
        t = direct.station("강남")
        o = Origin(Point("p", t.point.lat, t.point.lon, t.name), "transit")
        resolved = direct.resolve([o])[0]
        self.assertIs(resolved.origin, o)
        self.assertIsNone(resolved.access_points[0].cost)
        self.assertEqual(set(resolved.access_points[0].graph_node_ids), set(t.attributes["graph_node_ids"]))
