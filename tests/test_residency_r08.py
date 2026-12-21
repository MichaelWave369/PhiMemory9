from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import unittest
from phiresidency.guardian import Gate,Intent
from phiresidency.observers import Observers,Witness
from phiresidency.model_check import check

class GuardianTests(unittest.TestCase):
    def setUp(self):
        self.g=Gate(per_window=1)
        self.g.register_fixture("tab",7)
        self.p=Intent("tab",7,1)
        self.w=Witness("tab",10,7,True,False,False,False,True,True)
        self.o=Observers()
    def test_concurrent_one_use_and_restart(self):
        a=self.g.issue(self.p,self.w,self.o,10,operator_approved=True)
        with ThreadPoolExecutor(max_workers=4) as e:
            outcomes=list(e.map(lambda _ : self.g.execute(self.p,self.w,self.o,a,11).outcome,range(12)))
        self.assertEqual(outcomes.count("SIMULATED_RETIREMENT"),1)
        fresh=Gate();fresh.register_fixture("tab",7)
        self.assertEqual(fresh.execute(self.p,self.w,self.o,a,11).outcome,"REFUSED")
    def test_failure_consumes_permit_but_cannot_claim_success(self):
        a=self.g.issue(self.p,self.w,self.o,10,operator_approved=True)
        self.assertEqual(self.g.execute(self.p,self.w,self.o,a,11,simulate_failure=True).outcome,"FAILED_FIXTURE")
        self.assertEqual(self.g.execute(self.p,self.w,self.o,a,12).outcome,"REFUSED")
        with self.assertRaises(ValueError):
            self.g.issue(self.p,self.w,self.o,12,operator_approved=True)
    def test_forged_resource_and_preexecution_observer_changes(self):
        a=self.g.issue(self.p,self.w,self.o,10,operator_approved=True)
        self.assertEqual(self.g.execute(self.p,replace(self.w,resource="someone-else"),self.o,a,11).outcome,"REFUSED")
        self.g.disable()
        self.assertEqual(self.g.execute(self.p,self.w,self.o,a,12).outcome,"REFUSED")
    def test_finite_model(self):
        self.assertEqual(check()["boolean_cases"],128)
