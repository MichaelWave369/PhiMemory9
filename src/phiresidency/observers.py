"""Fresh observation is required independently of visibility and CPU use."""
from dataclasses import dataclass
from enum import Enum
from .lifecycle import identifier, uint

class Dependency(str,Enum):
    REQUIRED="REQUIRED"
    OPTIONAL="OPTIONAL"
    RECOVERABLE="RECOVERABLE"
    PROTECTED="PROTECTED"
    UNKNOWN="UNKNOWN"

@dataclass(frozen=True)
class Lease:
    observer:str
    resource:str
    relation:Dependency
    start:int
    expiry:int
    def __post_init__(self):
        identifier(self.observer); identifier(self.resource)
        if not isinstance(self.relation,Dependency) or uint(self.start)>=uint(self.expiry):
            raise ValueError("invalid observer lease")

@dataclass(frozen=True)
class Witness:
    resource:str
    tick:int
    revision:int
    coverage:bool
    busy:bool|None
    pinned:bool|None
    visible:bool|None
    preservation_ready:bool
    adapter_supported:bool
    def __post_init__(self):
        identifier(self.resource); uint(self.tick); uint(self.revision)
        for x in (self.coverage,self.preservation_ready,self.adapter_supported):
            if type(x) is not bool: raise ValueError("invalid coverage flag")
        if any(x is not None and type(x) is not bool for x in (self.busy,self.pinned,self.visible)):
            raise ValueError("invalid activity flags")

@dataclass(frozen=True)
class Decision:
    eligible_for_guardian_review:bool
    reason_codes:tuple[str,...]
    authority:str="none"

@dataclass(frozen=True)
class Observers:
    leases:tuple[Lease,...]=()
    def __post_init__(self):
        if type(self.leases) is not tuple or len(self.leases)>2048 or any(not isinstance(x,Lease) for x in self.leases):
            raise ValueError("observer budget")
        if len({(x.observer,x.resource) for x in self.leases})!=len(self.leases): raise ValueError("duplicate witness key")
    def upsert(self,lease):
        if not isinstance(lease,Lease): raise ValueError("typed lease required")
        previous=next((x for x in self.leases if (x.observer,x.resource)==(lease.observer,lease.resource)),None)
        if previous is not None and previous.start>=lease.start: raise ValueError("non-monotonic lease witness")
        return Observers(tuple(x for x in self.leases if x is not previous)+(lease,)),(lease.resource,)
    def assess(self,witness,now,freshness=30):
        uint(now)
        if not 1<=uint(freshness,3600): raise ValueError("invalid freshness")
        if not isinstance(witness,Witness): raise ValueError("typed witness required")
        r=set()
        if witness.tick>now or now-witness.tick>freshness: r.add("STALE_OR_FUTURE")
        if not witness.coverage: r.add("DEPENDENCIES_UNKNOWN")
        if witness.busy is not False: r.add("ACTIVITY_BUSY_OR_UNKNOWN")
        if witness.pinned is not False: r.add("PINNED_OR_UNKNOWN")
        if witness.visible is not False: r.add("VISIBLE_OR_UNKNOWN")
        if not witness.preservation_ready: r.add("PRESERVATION_UNMET")
        if not witness.adapter_supported: r.add("ADAPTER_UNSUPPORTED")
        for x in self.leases:
            if x.resource!=witness.resource or x.relation in (Dependency.OPTIONAL,Dependency.RECOVERABLE): continue
            if x.start<=now<x.expiry:
                r.add(x.relation.value+"_DEPENDENCY")
            # An older required edge does not become absent without a newer
            # view from the trusted observer provider with complete coverage.
            elif witness.tick<=x.expiry or not witness.coverage:
                r.add("EXPIRED_OR_FUTURE_DEPENDENCY")
        return Decision(not r,tuple(sorted(r)))
