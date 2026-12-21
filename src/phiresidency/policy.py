"""Deterministic ranking of candidates; no state changes and no approval."""
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from .lifecycle import identifier, uint
from .observers import Decision

MILLION=1_000_000
class Strategy(str,Enum):
    LRU="LRU"
    FIXED="FIXED"
    PRESSURE="PRESSURE"
    DEPENDENCY="DEPENDENCY"
    ADAPTIVE="ADAPTIVE"

@dataclass(frozen=True)
class Candidate:
    resource:str
    app:str
    estimated_recoverable_bytes:int|None
    last_use:int
    since_resident:int
    last_transition:int|None
    restore_cost_ppm:int
    reuse_probability_ppm:int
    dependency_cost_ppm:int
    uncertainty_cost_ppm:int
    priority_ppm:int
    decision:Decision
    def __post_init__(self):
        identifier(self.resource); identifier(self.app)
        if self.estimated_recoverable_bytes is not None: uint(self.estimated_recoverable_bytes)
        uint(self.last_use); uint(self.since_resident)
        if self.last_transition is not None: uint(self.last_transition)
        for x in (self.restore_cost_ppm,self.reuse_probability_ppm,self.dependency_cost_ppm,self.uncertainty_cost_ppm,self.priority_ppm):
            uint(x,MILLION)
        if not isinstance(self.decision,Decision): raise ValueError("decision required")

@dataclass(frozen=True)
class Policy:
    global_budget_bytes:int
    app_budgets:tuple[tuple[str,int],...]=()
    pressure_on_ppm:int=800_000
    pressure_off_ppm:int=650_000
    min_residency:int=30
    cooldown:int=60
    fixed_idle:int=90
    max_picks:int=8
    def __post_init__(self):
        uint(self.global_budget_bytes)
        if not 0<=uint(self.pressure_off_ppm,MILLION)<uint(self.pressure_on_ppm,MILLION) or not 1<=uint(self.max_picks,64):
            raise ValueError("bad hysteresis or decision limit")
        for x in (self.min_residency,self.cooldown,self.fixed_idle): uint(x,86400)
        if type(self.app_budgets) is not tuple or len(set(k for k,_ in self.app_budgets))!=len(self.app_budgets):
            raise ValueError("duplicate app budget")
        for k,v in self.app_budgets:
            identifier(k); uint(v)

@dataclass(frozen=True)
class Advice:
    resource:str
    rank_score:tuple[int,int]|None
    selected:bool
    reasons:tuple[str,...]
    authority:str="none"

def pressure_active(pressure,previously_active,policy):
    uint(pressure,MILLION)
    if type(previously_active) is not bool: raise ValueError("invalid pressure state")
    return pressure>(policy.pressure_off_ppm if previously_active else policy.pressure_on_ppm-1)

def recommend(strategy, policy, candidates, *, tick, pressure_ppm, current_bytes,
              current_app_bytes=(), previously_active=False):
    uint(tick); uint(current_bytes)
    if not isinstance(strategy,Strategy) or not isinstance(policy,Policy): raise ValueError("typed policy required")
    if len(candidates)>512 or len({c.resource for c in candidates})!=len(candidates):
        raise ValueError("ranking size or duplicate resource")
    demand=max(0,current_bytes-policy.global_budget_bytes)
    budgets=dict(policy.app_budgets)
    actual=dict(current_app_bytes)
    if len(actual)!=len(current_app_bytes): raise ValueError("duplicate measured app")
    for k,v in actual.items(): identifier(k); uint(v)
    unmet={k:max(0,actual[k]-budget) for k,budget in budgets.items() if k in actual}
    enabled=pressure_active(pressure_ppm,previously_active,policy)
    rejected=[]; ranked=[]
    for c in candidates:
        r=list(c.decision.reason_codes) if not c.decision.eligible_for_guardian_review else []
        if not c.decision.eligible_for_guardian_review: r.append("OBSERVER_GUARD")
        if any(x>tick for x in (c.last_use,c.since_resident,c.last_transition or 0)): r.append("FUTURE_WITNESS")
        if tick-c.since_resident<policy.min_residency: r.append("MIN_RESIDENCY")
        if c.last_transition is not None and tick-c.last_transition<policy.cooldown: r.append("COOLDOWN")
        if not c.estimated_recoverable_bytes: r.append("BYTES_NOT_ESTABLISHED")
        if c.app in budgets and c.app not in actual: r.append("APP_BUDGET_MEASUREMENT_UNKNOWN")
        if strategy in (Strategy.ADAPTIVE,Strategy.PRESSURE) and not enabled: r.append("BELOW_HYSTERESIS")
        if strategy==Strategy.FIXED and tick-c.last_use<policy.fixed_idle: r.append("RECENT_USE")
        if r:
            rejected.append(Advice(c.resource,None,False,tuple(sorted(set(r)))))
            continue
        b=c.estimated_recoverable_bytes
        if strategy in (Strategy.LRU,Strategy.FIXED): score=Fraction(tick-c.last_use)
        elif strategy==Strategy.PRESSURE: score=Fraction(b*pressure_ppm,MILLION)
        elif strategy==Strategy.DEPENDENCY: score=Fraction(b*MILLION,MILLION+c.dependency_cost_ppm+c.priority_ppm)
        else:
            score=Fraction(b*pressure_ppm,MILLION+c.restore_cost_ppm+c.reuse_probability_ppm+c.dependency_cost_ppm+c.uncertainty_cost_ppm+c.priority_ppm)
        ranked.append((score,c))
    picks=0; advice=[]
    for score,c in sorted(ranked,key=lambda p:(-p[0],p[1].resource)):
        selected=(demand>0 or unmet.get(c.app,0)>0) and picks<policy.max_picks
        if selected:
            picks+=1
            demand=max(0,demand-c.estimated_recoverable_bytes)
            if c.app in unmet: unmet[c.app]=max(0,unmet[c.app]-c.estimated_recoverable_bytes)
        advice.append(Advice(c.resource,(score.numerator,score.denominator),selected,("BUDGET_RANKED",) if selected else ("BUDGET_OR_BATCH_LIMIT",)))
    return tuple(advice+sorted(rejected,key=lambda a:a.resource))
