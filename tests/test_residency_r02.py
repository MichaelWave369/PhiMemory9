import random
import unittest
from phiresidency.lifecycle import Allocation, Observation
from phiresidency.topology import Context, Topology

class TopologyTests(unittest.TestCase):
    def test_same_physical_allocation_is_counted_once(self):
        x=Topology([Context("system",budget_bytes=10),Context("tabs","system",("shared","else")),
                    Context("renderer","system",("shared",),budget_bytes=11)],
                    {"shared":Allocation(9,11,Observation.SYNTHETIC)},[("tabs","renderer"),("renderer","tabs")])
        z=x.totals("system")
        self.assertEqual((z.lower_bytes,z.upper_bytes,z.budget_status),(9,None,"UNCERTAIN"))
        self.assertEqual(z.unresolved_ids,("else",))
        self.assertEqual(x.route("renderer","tabs"),"LATERAL")
        self.assertEqual(x.route("system","tabs"),"INWARD")
        self.assertEqual(x.totals("renderer").budget_bytes,10)
        self.assertEqual(x.update_allocation("shared",Allocation(12,15,Observation.OBSERVED)),("renderer","system","tabs"))
        self.assertEqual(x.totals("system").budget_status,"OVER")
    def test_rejects_containment_cycle_and_missing_nodes(self):
        with self.assertRaises(ValueError): Topology([Context("a","b"),Context("b","a")],{})
        with self.assertRaises(ValueError): Topology([Context("a","missing")],{})
        with self.assertRaises(ValueError): Topology([Context("a")],{},[("a","d")])
    def test_independent_set_union_oracle(self):
        rng=random.Random(369)
        for _ in range(50):
            oracle=[set(rng.sample(list("abcdef"),3)) for _ in range(10)]
            contexts=[Context("root")]+[Context(f"tab{i}","root",tuple(sorted(s))) for i,s in enumerate(oracle)]
            weights={c:ord(c)-96 for c in "abcdef"}
            amounts={k:Allocation(i,i,Observation.SYNTHETIC) for k,i in weights.items()}
            total=Topology(contexts,amounts).totals("root")
            self.assertEqual(total.lower_bytes,sum(weights[k] for k in set.union(*oracle)))
