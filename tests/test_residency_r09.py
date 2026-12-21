import json
from pathlib import Path
import unittest
from phiresidency.dashboard import data

class Dashboard(unittest.TestCase):
    def test_frozen_synthetic_fixture_matches_actual_pipeline(self):
        fixture=Path(__file__).resolve().parents[1]/"web/src/residency-fixture.json"
        expected=json.loads(fixture.read_text(encoding="utf-8"))
        actual=json.loads(json.dumps(data(),sort_keys=True))
        self.assertEqual(expected,actual)
        self.assertIsNone(expected["measurements"]["actual_reclaimed_bytes"])
        self.assertFalse(expected["live"]["connected"])
        self.assertTrue(any(r["selected"] for r in expected["advisories"]["ordinary:900000"]["ADAPTIVE"]))
        self.assertFalse(any(r["selected"] for r in expected["advisories"]["protected:900000"]["ADAPTIVE"]))
