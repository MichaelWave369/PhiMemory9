from dataclasses import replace
import unittest
from phiresidency.observers import Decision
from phiresidency.policy import Candidate, Policy, Strategy, pressure_active, recommend

class Ranking(unittest.TestCase):
    def test_does_not_rank_protected_or_unknown(self):
        p=Policy(120)
        c=Candidate("db","browser",100,1,1,None,0,0,0,0,0,Decision(True,()))
        b=replace(c,resource="video",estimated_recoverable_bytes=600,decision=Decision(False,("MEDIA",)))
        u=replace(c,resource="unknown",estimated_recoverable_bytes=None)
        for s in Strategy:
            a=recommend(s,p,[c,b,u],tick=200,pressure_ppm=900_000,current_bytes=225)
            self.assertEqual([x.resource for x in a if x.selected],["db"])
            self.assertIsNone(next(x for x in a if x.resource=="video").rank_score)
    def test_hysteresis_bounds_cooldown_and_determinism(self):
        p=Policy(100, max_picks=1)
        self.assertFalse(pressure_active(700000,False,p))
        self.assertTrue(pressure_active(700000,True,p))
        self.assertFalse(pressure_active(650000,True,p))
        x=Candidate("a","chrome",30,2,2,None,10000,0,0,0,0,Decision(True,()))
        cs=[replace(x,resource="b"),replace(x,resource="c",last_transition=188),x]
        kwargs=dict(tick=200,pressure_ppm=900000,current_bytes=200)
        a=recommend(Strategy.ADAPTIVE,p,cs,**kwargs)
        self.assertEqual(a,recommend(Strategy.ADAPTIVE,p,list(reversed(cs)),**kwargs))
        self.assertEqual([x.resource for x in a if x.selected],["a"])
        self.assertIn("COOLDOWN",next(x for x in a if x.resource=="c").reasons)
    def test_app_budget_scoped(self):
        p=Policy(1000,app_budgets=(("chrome",20),))
        x=Candidate("a","chrome",30,2,2,None,0,0,0,0,0,Decision(True,()))
        c=recommend(Strategy.ADAPTIVE,p,[x],tick=200,pressure_ppm=900000,current_bytes=90,current_app_bytes=(("chrome",40),))
        self.assertTrue(c[0].selected)
