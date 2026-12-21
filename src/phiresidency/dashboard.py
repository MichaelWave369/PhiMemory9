"""Generate local synthetic observatory snapshots. No IO except the caller's stdout."""
from dataclasses import asdict
import json
from .lifecycle import Allocation,Observation
from .observers import Dependency,Lease,Observers,Witness
from .policy import Candidate,Policy,Strategy,recommend
from .topology import Context,Topology
from .model_check import check

def data():
    mib=1024**2
    allocations={"shared-renderer":Allocation(125*mib,180*mib,Observation.SYNTHETIC),
                 "doc-private":Allocation(70*mib,90*mib,Observation.SYNTHETIC),
                 "video-private":Allocation(80*mib,100*mib,Observation.SYNTHETIC),
                 "model-cache":Allocation(512*mib,None,Observation.SYNTHETIC)}
    n=(Context("system",budget_bytes=850*mib),Context("chrome","system",group="browser"),
       Context("window-1","chrome"),Context("reference-tab","window-1",("shared-renderer","doc-private"),group="browser"),
       Context("video-tab","window-1",("shared-renderer","video-private"),group="media"),
       Context("inference","system",("model-cache",),group="model"))
    graph=Topology(n,allocations,[("video-tab","reference-tab")])
    predicates={}; comparisons={}
    for protected in (False,True):
        label="protected" if protected else "ordinary"
        obs=Observers((Lease("audio","video-tab",Dependency.PROTECTED,100,300),))
        assessments={}
        for key in ["reference-tab","video-tab","inference"]:
            w=Witness(key,150,0,key!="inference",key=="video-tab",protected and key=="reference-tab",False,key!="inference",key!="inference")
            assessments[key]=obs.assess(w,151)
        candidates=[Candidate(k,"browser" if k!="inference" else "model",v,50,50,None,
                    300_000,200_000,200_000,300_000,100_000,assessments[k]) for k,v in
                    [("reference-tab",70*mib),("video-tab",80*mib),("inference",None)]]
        predicates[label]={k:asdict(v) for k,v in assessments.items()}
        for pressure in (550000,750000,900000):
            comparisons[f"{label}:{pressure}"]={s.value:[asdict(x) for x in recommend(s,Policy(850*mib),candidates,
                    tick=151,pressure_ppm=pressure,current_bytes=1000*mib)] for s in Strategy}
    return {"schema":"phiresidency.observatory.v1","classification":"SYNTHETIC","authority":"none",
      "live":{"connected":False,"source":None},"replayed":{"loaded":False},
      "topology":[asdict(x) for x in n],"totals":asdict(graph.totals()),
      "measurements":{"physical_bytes":None,"commit_bytes":None,"paging_rate":None,"actual_reclaimed_bytes":None},
      "observers":predicates,"advisories":comparisons,"guardian":check(),
      "preservation":{"class":"P1","meaning":"identity manifest only","equivalent":False}}

if __name__=="__main__":print(json.dumps(data(),sort_keys=True,separators=(",",":"),allow_nan=False))
