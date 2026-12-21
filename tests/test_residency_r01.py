import unittest
from phiresidency.lifecycle import (Activity, Allocation, Capability, Disposition, Gear,
                                    Observation, Proposal, Resource, Simulation, Tier)

class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.m=Simulation(Capability("local-fixture",frozenset(Gear)))
    def request(self,r,gear,tier,tick,**kwargs):
        return self.m.apply(Proposal(r,"tab",gear,tier,tick),tick,**kwargs)
    def test_operations_and_history(self):
        cases=[(Gear.ENTER,Tier.UNKNOWN),(Gear.BIRTH,Tier.ACTIVE),(Gear.TRANSFER,Tier.WARM),
               (Gear.DEATH,Tier.DORMANT),(Gear.RESTORE,Tier.ACTIVE),(Gear.RENEW,Tier.ACTIVE),
               (Gear.LIBERATION,Tier.ACTIVE),(Gear.LOOP,Tier.ACTIVE)]
        for i,(g,t) in enumerate(cases):
            e=self.request(str(i),g,t,max(0,i-1),seed=Resource("tab","operator","tab",activity=Activity.IDLE) if i==0 else None)
            self.assertEqual(e.outcome,Disposition.SIMULATED)
            self.assertEqual(e.authority,"none")
        self.assertEqual(self.m.events[-1].previous_sha256,self.m.events[-2].fingerprint)
    def test_failure_does_not_mutate_or_duplicate(self):
        p=Proposal("a","tab",Gear.ENTER,Tier.UNKNOWN,0)
        e=self.m.apply(p,0,seed=Resource("tab","operator","tab"),witness=Disposition.PARTIAL)
        self.assertIsNone(self.m.get("tab"))
        self.assertIs(self.m.apply(p,20,seed=Resource("tab","operator","tab")),e)
        self.assertEqual(len(self.m.events),1)
        with self.assertRaisesRegex(ValueError,"conflict"):
            self.request("a",Gear.BIRTH,Tier.ACTIVE,0)
    def test_unknown_is_not_idle_or_measured(self):
        with self.assertRaises(ValueError):
            Allocation(10,10,Observation.UNKNOWN)
        self.request("a",Gear.ENTER,Tier.UNKNOWN,0,seed=Resource("tab","operator","tab"))
        self.request("b",Gear.BIRTH,Tier.ACTIVE,0)
        self.request("c",Gear.TRANSFER,Tier.WARM,1)
        self.assertEqual(self.request("d",Gear.DEATH,Tier.DORMANT,2).reason,"ACTIVITY_NOT_KNOWN_IDLE")
        self.assertEqual(self.m.get("tab").tier,Tier.WARM)
