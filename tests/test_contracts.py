import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/meetpoint/scripts"))
from core import Point, Origin
from contracts import Target, TargetCatalog, ResolvedOrigin, ProviderCapabilities


class ContractTests(unittest.TestCase):
    def test_origin_preserved(self):
        original = Origin(Point("p1", 37.5, 127.0), "transit")
        self.assertEqual(ResolvedOrigin(original).origin, original)

    def test_target_identity_and_catalog_uniqueness(self):
        t = Target("t1", "parking", "test", Point("t1", 37.5, 127.0))
        self.assertEqual(TargetCatalog((t,)).targets[0], t)
        with self.assertRaises(ValueError):
            TargetCatalog((t, t))
        with self.assertRaises(ValueError):
            Target("wrong", "station", "test", t.point)

    def test_capability_defaults(self):
        self.assertTrue(ProviderCapabilities().discrete_targets)
        self.assertFalse(ProviderCapabilities().transport_graph)
