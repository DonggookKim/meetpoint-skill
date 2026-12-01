import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/meetpoint/scripts"))
from meetpoint import run

class HierarchicalTests(unittest.TestCase):
    def test_budget_and_determinism(self):
        req={"origins":[{"id":"a","lat":37,"lon":127,"mode":"straight"},
                        {"id":"b","lat":37.1,"lon":127,"mode":"straight"}],
             "refinement_budget":12}
        r=run(req)
        a,b=r["methods"][:2]
        self.assertEqual(b["status"],"partial")
        self.assertLessEqual(b["new_evaluations"],12)
        self.assertEqual(r["unique_evaluations"],a["evaluated"]+b["new_evaluations"])
        self.assertEqual(r,run(req))
        self.assertTrue(b["regions"])
    def test_web_evidence_is_not_adaptive(self):
        req={"provider":"web_evidence","time_basis":"demo","origins":[
            {"id":"a","lat":37,"lon":127,"mode":"transit"},{"id":"b","lat":37.01,"lon":127,"mode":"walking"}]}
        self.assertEqual(run(req)["methods"][1]["status"],"unsupported")
