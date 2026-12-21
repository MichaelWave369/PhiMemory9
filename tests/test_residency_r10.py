import unittest
from phiresidency.benchmark import run_synthetic,collect_readonly,WORKLOADS,SIZES,SEEDS
from phiresidency.lifecycle import digest

class Benchmark(unittest.TestCase):
    def test_deterministic_and_honest(self):
        a=run_synthetic();b=run_synthetic()
        self.assertEqual(a,b)
        pin=a.pop("sha256");self.assertEqual(pin,digest(a))
        self.assertEqual(len(a["rows"]),len(SIZES)*len(SEEDS)*len(WORKLOADS))
        self.assertTrue(all(d is None for d in a["physical_metrics"].values()))
        self.assertEqual(a["chrome_memory_saver"],"UNAVAILABLE_NOT_EXECUTED")
        self.assertTrue(all(x["protected_candidate_violations"]==0 for x in a["strategy_totals"].values()))
    def test_bounds_before_observing(self):
        with self.assertRaises(ValueError):collect_readonly(0,100)
        with self.assertRaises(ValueError):collect_readonly(30,2000)
