"""Pure nine-gear transitions; no host execution, store or adapter side effects."""
from dataclasses import asdict, dataclass, replace
from enum import Enum
from hashlib import sha256
import json
import re

class Tier(str, Enum):
    ACTIVE="ACTIVE"
    WARM="WARM"
    CHECKPOINTED="CHECKPOINTED"
    DORMANT="DORMANT"
    ARCHIVED="ARCHIVED"
    UNKNOWN="UNKNOWN"

class Activity(str, Enum):
    BUSY="BUSY"
    IDLE="IDLE"
    UNKNOWN="UNKNOWN"

class Gear(str, Enum):
    ENTER="ENTER"
    BIRTH="BIRTH"
    DEATH="DEATH"
    TRANSFER="TRANSFER"
    REBIRTH="REBIRTH"
    RESTORE="RESTORE"
    RENEW="RENEW"
    LIBERATION="LIBERATION"
    LOOP="LOOP"

class Preservation(str, Enum):
    P0="P0"
    P1="P1"
    P2="P2"
    P3="P3"
    P4="P4"

class Observation(str, Enum):
    SYNTHETIC="SYNTHETIC"
    REPLAYED="REPLAYED"
    OBSERVED="OBSERVED"
    UNKNOWN="UNKNOWN"

class Disposition(str, Enum):
    SIMULATED="SIMULATED"
    FAILED="FAILED"
    PARTIAL="PARTIAL"
    UNKNOWN="UNKNOWN"
    REFUSED="REFUSED"

def identifier(x):
    if not isinstance(x,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,95}",x):
        raise ValueError("invalid resource or request identity")
    return x

def digest(x):
    return sha256(json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()).hexdigest()

def uint(x,maximum=2**60):
    if type(x) is not int or not 0<=x<=maximum:
        raise ValueError("invalid integer")
    return x

@dataclass(frozen=True)
class Allocation:
    low_bytes:int
    high_bytes:int|None
    source:Observation
    def __post_init__(self):
        uint(self.low_bytes)
        if self.high_bytes is not None and uint(self.high_bytes)<self.low_bytes:
            raise ValueError("invalid allocation interval")
        if not isinstance(self.source,Observation):
            raise ValueError("unknown provenance")
        if self.source==Observation.UNKNOWN and (self.low_bytes!=0 or self.high_bytes is not None):
            raise ValueError("unknown intervals cannot invent measurement")

@dataclass(frozen=True)
class Resource:
    identity:str
    owner:str
    kind:str
    tier:Tier=Tier.UNKNOWN
    activity:Activity=Activity.UNKNOWN
    allocation:Allocation|None=None
    preservation:Preservation=Preservation.P0
    revision:int=0
    def __post_init__(self):
        for x in (self.identity,self.owner,self.kind):
            identifier(x)
        if not isinstance(self.tier,Tier) or not isinstance(self.activity,Activity) or not isinstance(self.preservation,Preservation):
            raise ValueError("invalid resource state")
        if self.allocation is not None and not isinstance(self.allocation,Allocation):
            raise ValueError("invalid allocation")
        uint(self.revision)

@dataclass(frozen=True)
class Proposal:
    request_id:str
    resource_id:str
    gear:Gear
    target:Tier
    expected_revision:int
    preservation:Preservation=Preservation.P0
    def __post_init__(self):
        identifier(self.request_id); identifier(self.resource_id)
        if not isinstance(self.gear,Gear) or not isinstance(self.target,Tier) or not isinstance(self.preservation,Preservation):
            raise ValueError("invalid proposal")
        uint(self.expected_revision)
    @property
    def fingerprint(self):
        return digest(asdict(self))

@dataclass(frozen=True)
class Authorization:
    proposal_sha256:str
    policy_version:str
    not_after_tick:int
    scope:str="synthetic_only"
    def __post_init__(self):
        identifier(self.policy_version)
        uint(self.not_after_tick)
        if not isinstance(self.proposal_sha256,str) or not re.fullmatch(r"[a-f0-9]{64}",self.proposal_sha256) or self.scope!="synthetic_only":
            raise ValueError("invalid synthetic authorization")

@dataclass(frozen=True)
class Capability:
    name:str
    gears:frozenset[Gear]
    max_preservation:Preservation=Preservation.P1
    def __post_init__(self):
        identifier(self.name)
        if not isinstance(self.gears,frozenset) or any(not isinstance(x,Gear) for x in self.gears) or not isinstance(self.max_preservation,Preservation):
            raise ValueError("invalid capability")

# Every pair is explicit. UNKNOWN cannot be conflated with DORMANT.
TRANSITIONS={
    Gear.BIRTH:{(Tier.UNKNOWN,Tier.ACTIVE)},
    Gear.DEATH:{(Tier.WARM,Tier.DORMANT),(Tier.CHECKPOINTED,Tier.DORMANT)},
    Gear.TRANSFER:{(Tier.ACTIVE,Tier.WARM),(Tier.WARM,Tier.ACTIVE),(Tier.WARM,Tier.CHECKPOINTED),(Tier.CHECKPOINTED,Tier.ARCHIVED)},
    Gear.REBIRTH:{(Tier.ARCHIVED,Tier.WARM)},
    Gear.RESTORE:{(Tier.DORMANT,Tier.ACTIVE),(Tier.CHECKPOINTED,Tier.ACTIVE)},
}
_METADATA={Gear.RENEW,Gear.LIBERATION,Gear.LOOP}

@dataclass(frozen=True)
class Receipt:
    sequence:int
    proposal_sha256:str
    previous_sha256:str|None
    outcome:Disposition
    reason:str
    before:Tier|None
    after:Tier|None
    authority:str="none"
    @property
    def fingerprint(self):
        return digest(asdict(self))

class Simulation:
    """Typed synthetic ledger; not a validator for runtime execution, consent or checkpoints."""
    def __init__(self, capability):
        if not isinstance(capability,Capability):
            raise ValueError("capability required")
        self.capability=capability
        self._resources={}
        self._receipts=[]
        self._requests={}
    @property
    def events(self):
        return tuple(self._receipts)
    def get(self,identity):
        return self._resources.get(identifier(identity))
    def apply(self,p,tick,*,seed=None,witness=Disposition.SIMULATED):
        uint(tick)
        if not isinstance(p,Proposal) or witness not in (Disposition.SIMULATED,Disposition.FAILED,Disposition.PARTIAL,Disposition.UNKNOWN):
            raise ValueError("simulation proposal and disposition required")
        old=self._requests.get(p.request_id)
        if old:
            if old.proposal_sha256!=p.fingerprint:
                raise ValueError("request identity conflict")
            return old
        if len(self._receipts)>=4096:
            raise ValueError("ledger bound")
        current=self._resources.get(p.resource_id)
        before=None if current is None else current.tier
        after=before
        outcome=Disposition.REFUSED
        reason="INVALID_TRANSITION"
        replacement=current
        if p.gear not in self.capability.gears or p.preservation>self.capability.max_preservation:
            reason="UNSUPPORTED_CAPABILITY"
        elif p.gear==Gear.ENTER:
            if current is None and isinstance(seed,Resource) and seed.identity==p.resource_id and seed.revision==p.expected_revision==0 and seed.tier==p.target==Tier.UNKNOWN and seed.preservation==Preservation.P0:
                replacement=seed
                outcome=witness
                reason="FIXTURE_ENTER"
        elif current is not None and current.revision!=p.expected_revision:
            reason="STALE_REVISION"
        elif current is not None and (p.gear in _METADATA and before==p.target or (before,p.target) in TRANSITIONS.get(p.gear,())):
            if p.gear==Gear.DEATH and current.activity!=Activity.IDLE:
                reason="ACTIVITY_NOT_KNOWN_IDLE"
            elif current.preservation<p.preservation:
                reason="PRESERVATION_NOT_ESTABLISHED"
            elif p.target==Tier.CHECKPOINTED and current.preservation<Preservation.P2:
                reason="NO_COOPERATIVE_CHECKPOINT"
            else:
                replacement=replace(current,tier=p.target,revision=current.revision+1)
                outcome=witness
                reason="FIXTURE_TRANSITION"
        if outcome==Disposition.SIMULATED:
            self._resources[p.resource_id]=replacement
            after=replacement.tier
        previous=self._receipts[-1].fingerprint if self._receipts else None
        e=Receipt(len(self._receipts)+1,p.fingerprint,previous,outcome,reason,before,after)
        self._receipts.append(e)
        self._requests[p.request_id]=e
        return e
