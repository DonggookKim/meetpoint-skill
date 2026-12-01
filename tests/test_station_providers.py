import sys
import unittest
from pathlib import Path
from importlib.util import find_spec

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/meetpoint/scripts"))
from core import Origin, Point
from station_providers import (StaticTransitGraphProvider, StationTargetProvider,
                               DirectOriginProvider, GraphDistanceProvider,
                               CustomTargetProvider)


class CustomTargetTests(unittest.TestCase):
    def test_parking_injection(self):
        catalog = CustomTargetProvider([{"target_id": "p1", "name": "parking",
            "type": "parking", "point": {"lat": 37.5, "lon": 127.0}}]).discover()
        self.assertEqual(catalog.targets[0].type, "parking")

    def test_runtime_copies(self):
        for n in ("station_nodes.csv", "station_edges.csv"):
            self.assertEqual((ROOT / "data/transit/kr-seoul" / n).read_bytes(),
                             (ROOT / "skills/meetpoint/assets" / ("seoul-" + n)).read_bytes())


@unittest.skipUnless(find_spec("networkx"), "NetworkX required for graph tests")
class StationProviderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = StaticTransitGraphProvider().load()
        cls.catalog = StationTargetProvider(cls.graph).discover()
        cls.direct = DirectOriginProvider(cls.catalog)
        cls.origins = []
        for i, name in enumerate(("\ud64d\ub300\uc785\uad6c", "\uac15\ub0a8", "\uc815\uc790")):
            t = cls.direct.station(name)
            cls.origins.append(Origin(Point(str(i), t.point.lat, t.point.lon, name), "transit"))
        cls.resolved = cls.direct.resolve(cls.origins)

    def test_dataset(self):
        self.assertEqual(len(self.graph.graph), 801)
        self.assertEqual(self.graph.graph.number_of_edges(), 1900)
        self.assertEqual(len(self.catalog.targets), 659)
        self.assertEqual(len(self.graph.node_to_target), 801)

    def test_ambiguous_name_not_merged(self):
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.direct.station("\uc591\ud3c9")

    def test_station_origin_identity(self):
        self.assertEqual(self.resolved[0].origin, self.origins[0])
        with self.assertRaises(ValueError):
            self.direct.station("\uac15\ub0a8", point=Point("x", 35.0, 129.0))

    def test_routing_matches_poc(self):
        target = self.direct.station("\uc625\uc218")
        for weight, expected in (("raw", [807,873,2000]), ("adjusted", [807,693,1820])):
            p = GraphDistanceProvider(self.graph, self.resolved, weight)
            self.assertEqual([p.cost(o, target.point).value for o in self.origins], expected)
            self.assertEqual(len(p.reachable_target_ids()), 659)
            self.assertEqual(p.route_computations, 3)
            self.assertTrue(p.route_detail(self.origins[0], target.point)["edge_sources"])

    def test_nonstation_origin_rejected(self):
        origin = Origin(Point("unknown",37.5,127.0), "transit")
        with self.assertRaisesRegex(ValueError, "explicit transit station"):
            GraphDistanceProvider(self.graph, self.direct.resolve([origin]))
