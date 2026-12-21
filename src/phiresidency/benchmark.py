"""Reproducible bounded synthetic policy comparison and read-only OS sampling."""
from dataclasses import asdict
import argparse
import json
import platform
from random import Random
from statistics import median
from time import perf_counter_ns, process_time_ns, sleep
import tracemalloc
from .lifecycle import digest
from .native import system_sample
from .observers import Decision
from .policy import Candidate, Policy, Strategy, recommend

SIZES=(10,25,50,100)
SEEDS=(369,370,371)
MIB=1024**2
WORKLOADS=("shared-renderers","mixed","media","active-downloads","frequent-reuse",
           "large-apps","concurrent-inference","rising-pressure","rapid-change")
UNAVAILABLE=("chrome_tree_private_bytes","chrome_working_set_bytes","system_commit_bytes",
             "available_physical_bytes","page_faults","paging_activity","chrome_cpu","extension_overhead",
             "native_companion_overhead","restoration_latency","actual_reclamation_frequency","state_loss_incidents",
             "protected_workload_violations","failed_transitions","user_responsiveness")

def cases(n,seed,workload):
    rng=Random(seed*1000+n*10+WORKLOADS.index(workload))
    items=[]; allocations={}
    pressure=920000 if workload in ("rising-pressure","rapid-change","concurrent-inference") else 850000
    for i in range(n):
        size=rng.randrange(20,160)*MIB
        private=(size//4 if workload=="shared-renderers" else size)
        if workload=="large-apps" and i%4==0: private*=3
        group=f"renderer-{i//4}"
        allocations[group]=max(allocations.get(group,0),size//2)
        allocations[f"private-{i}"]=private
        blocked=[]
        if i==0:blocked.append("FOREGROUND")
        if i%7==0:blocked.append("UNKNOWN_DEPENDENCY")
        if workload=="media" and i%3==0:blocked.append("AUDIBLE")
        if workload=="active-downloads" and i%4==0:blocked.append("DOWNLOAD")
        age=rng.randint(1,200)
        if workload=="frequent-reuse" and i%2==0:age=5
        if workload=="rapid-change" and i%3==0:age=2
        items.append(Candidate(f"tab-{i:03}","chrome",private,240-age,0,220 if workload=="rapid-change" and i%3==0 else None,
                               rng.randrange(250000),rng.randrange(400000),rng.randrange(680000),
                               rng.randrange(300000),rng.randrange(300000),Decision(not blocked,tuple(blocked))))
    if workload=="concurrent-inference":allocations["separate-protected-model"]=2048*MIB
    return items,sum(allocations.values()),pressure

def run_synthetic():
    aggregate={s.value:{"recommended_candidates":0,"estimated_bytes_in_recommendations":0,
                        "protected_candidate_violations":0,"mode":"SYNTHETIC_RECOMMENDATION_ONLY"} for s in Strategy}
    rows=[]
    for n in SIZES:
        for work in WORKLOADS:
            for seed in SEEDS:
                items,total,pressure=cases(n,seed,work)
                protected={c.resource for c in items if not c.decision.eligible_for_guardian_review}
                weights={c.resource:c.estimated_recoverable_bytes for c in items}
                p=Policy(max(total-600*MIB,0))
                scores={}
                for s in Strategy:
                    a=recommend(s,p,items,tick=240,pressure_ppm=pressure,current_bytes=total)
                    ids=[x.resource for x in a if x.selected]
                    nprotected=len(set(ids)&protected)
                    if nprotected:raise AssertionError("protected recommendation")
                    q={"recommended_candidates":len(ids),
                       "estimated_bytes_in_recommendations":sum(weights[i] for i in ids),
                       "protected_candidate_violations":nprotected}
                    for k,v in q.items():aggregate[s.value][k]+=v
                    scores[s.value]=q
                rows.append({"tabs":n,"seed":seed,"workload":work,"results":scores})
    body={"schema":"phiresidency.benchmark.v1","classification":"SYNTHETIC","authority":"none",
          "rows":rows,"strategy_totals":aggregate,"runs_per_workload_and_size":len(SEEDS),
          "chrome_default":"UNAVAILABLE_NOT_EXECUTED","chrome_memory_saver":"UNAVAILABLE_NOT_EXECUTED",
          "adaptive_execution":"HELD","physical_metrics":dict.fromkeys(UNAVAILABLE),
          "method":"same deterministic fixture inputs; only disjoint private allocation estimates are eligible for freeing"}
    return {**body,"sha256":digest(body)}

def runtime_probe():
    """Timing of offline benchmark code, not dashboard/browser/host resource claims."""
    wall=[];cpu=[];peaks=[]
    for _ in range(3):
        tracemalloc.start()
        a=perf_counter_ns();b=process_time_ns()
        run_synthetic()
        cpu.append(process_time_ns()-b);wall.append(perf_counter_ns()-a)
        _,peak=tracemalloc.get_traced_memory();tracemalloc.stop();peaks.append(peak)
    return {"schema":"phiresidency.runtime-probe.v1","classification":"OBSERVED_PYTHON_SYNTHETIC_BENCHMARK_OVERHEAD",
            "host":platform.system(),"python":platform.python_version(),"runs":3,
            "wall_ns":wall,"cpu_ns":cpu,"peak_python_traced_bytes":peaks,"median_wall_ns":median(wall),
            "excludes":"browser/extension memory, full process RSS, GPU, physical WaveLab"}

def collect_readonly(count, interval_ms):
    if type(count) is not int or not 2<=count<=20 or type(interval_ms) is not int or not 200<=interval_ms<=2000:
        raise ValueError("read-only sampling range")
    start=perf_counter_ns()
    rows=[]
    for i in range(count):
        p=perf_counter_ns();sample=system_sample()
        sample["probe_elapsed_ns"]=perf_counter_ns()-p
        rows.append(sample)
        if i+1<count:sleep(interval_ms/1000)
    return {"schema":"phiresidency.os-sampler.v1","classification":"READ_ONLY_LOCAL_SAMPLER",
            "samples":rows,"elapsed_ns":perf_counter_ns()-start,"actual_chrome_tab_attribution":False}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("synthetic","runtime-probe","observe-os"),nargs="?",default="synthetic")
    parser.add_argument("--samples",type=int,default=5)
    parser.add_argument("--interval-ms",type=int,default=500)
    parser.add_argument("--approve-local-readonly",action="store_true")
    a=parser.parse_args()
    if a.mode=="observe-os":
        if not a.approve_local_readonly:parser.error("explicit local read-only consent required")
        result=collect_readonly(a.samples,a.interval_ms)
    elif a.mode=="runtime-probe":result=runtime_probe()
    else:result=run_synthetic()
    print(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
