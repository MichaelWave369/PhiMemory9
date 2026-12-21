from dataclasses import replace
import unittest
from phiresidency.observers import Dependency, Lease, Observers, Witness

class ObserverTests(unittest.TestCase):
    def setUp(self):
        self.w=Witness("tab",10,1,True,False,False,False,True,True)
    def test_coverage_and_real_protection(self):
        for mutate in [{"busy":True},{"pinned":True},{"visible":True},{"coverage":False},{"busy":None},{"preservation_ready":False}]:
            self.assertFalse(Observers().assess(replace(self.w,**mutate),15).eligible_for_guardian_review)
        for relation in (Dependency.REQUIRED,Dependency.PROTECTED,Dependency.UNKNOWN):
            g=Observers((Lease("media","tab",relation,2,19),))
            self.assertFalse(g.assess(self.w,15).eligible_for_guardian_review)
            self.assertFalse(g.assess(self.w,20).eligible_for_guardian_review)
            self.assertTrue(g.assess(replace(self.w,tick=21),21).eligible_for_guardian_review)
    def test_visibility_cannot_override_background_or_stale(self):
        g=Observers((Lease("download","tab",Dependency.PROTECTED,2,110),))
        self.assertIn("PROTECTED_DEPENDENCY",g.assess(self.w,20).reason_codes)
        self.assertIn("STALE_OR_FUTURE",g.assess(self.w,80).reason_codes)
        self.assertEqual(Observers().assess(self.w,10).authority,"none")
    def test_update_is_scoped(self):
        g=Observers()
        h,affected=g.upsert(Lease("job","other",Dependency.REQUIRED,10,20))
        self.assertEqual(affected,("other",))
        self.assertEqual(h.assess(self.w,15),g.assess(self.w,15))
        with self.assertRaises(ValueError):
            h.upsert(Lease("job","other",Dependency.OPTIONAL,10,30))
