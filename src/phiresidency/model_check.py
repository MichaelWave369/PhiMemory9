"""Exhaustive finite checks of the implementation on a documented input grid."""
from dataclasses import replace
from itertools import product
import json
from .guardian import Gate, Intent
from .observers import Dependency, Lease, Observers, Witness

def check():
    count=0; outcomes={}
    for pinned,busy,covered,stale,emergency,changed,fail in product((False,True),repeat=7):
        gate=Gate()
        gate.register_fixture("tab",1)
        p=Intent("tab",1,1024)
        safe=Witness("tab",10,1,True,False,False,False,True,True)
        clean=Observers()
        permit=gate.issue(p,safe,clean,10,operator_approved=True)
        if emergency:gate.disable()
        observed=replace(safe,tick=10 if not changed else 11,pinned=pinned,busy=busy,coverage=covered)
        r=gate.execute(p,observed,clean,permit,41 if stale else 11,simulate_failure=fail)
        expected="REFUSED" if (pinned or busy or not covered or stale or emergency or changed) else "FAILED_FIXTURE" if fail else "SIMULATED_RETIREMENT"
        if r.outcome!=expected:raise AssertionError((pinned,busy,covered,stale,emergency,changed,fail,r,expected))
        outcomes[r.outcome]=outcomes.get(r.outcome,0)+1
        replay=gate.execute(p,observed,clean,permit,42 if stale else 12)
        if replay.outcome!="REFUSED":raise AssertionError("replay")
        count+=1
    for relation in Dependency:
        safe=Witness("tab",1,1,True,False,False,False,True,True)
        obs=Observers((Lease("watch","tab",relation,1,5),))
        actual=obs.assess(safe,1).eligible_for_guardian_review
        if actual!=(relation in (Dependency.OPTIONAL,Dependency.RECOVERABLE)):raise AssertionError(relation)
    return {"classification":"BOUNDED_IMPLEMENTATION_CHECK","boolean_cases":count,
            "replay_cases":count,"dependency_cases":len(Dependency),"outcomes":outcomes,
            "formal_theorem_claim":False,"live_adaptive_enabled":False}
if __name__=="__main__":print(json.dumps(check(),sort_keys=True))
