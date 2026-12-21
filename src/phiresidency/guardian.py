"""Bounded synthetic execution; all live Chrome/OS actions remain held."""
from dataclasses import asdict,dataclass
from secrets import token_hex
from threading import RLock
from .lifecycle import digest,identifier,uint
from .observers import Observers,Witness

POLICY="residency-policy-v1"
BOUND=1024

@dataclass(frozen=True)
class Intent:
    resource:str
    revision:int
    estimate_bytes:int
    operation:str="retire_fixture"
    def __post_init__(self):
        identifier(self.resource);uint(self.revision);uint(self.estimate_bytes)
        if self.operation!="retire_fixture" or not self.estimate_bytes: raise ValueError("unsupported intent")

@dataclass(frozen=True)
class Permit:
    session:str
    digest:str
    policy:str
    expires_tick:int
    permit_id:str

@dataclass(frozen=True)
class Audit:
    sequence:int
    request_digest:str|None
    outcome:str
    reasons:tuple[str,...]
    note:str="SYNTHETIC_ONLY"
    authority:str="none"

class Gate:
    def __init__(self,*,per_action_bytes=64*1024*1024,per_window=3,cooldown=60,window=60):
        if not 1<=uint(per_window,64) or not 1<=uint(cooldown,3600) or not 1<=uint(window,3600) or not uint(per_action_bytes):
            raise ValueError("invalid limits")
        self._limit=per_action_bytes;self._per_window=per_window;self._cool=cooldown;self._window=window
        self._session=token_hex(16);self._disabled=False;self._registered={}
        self._issued={};self._consumed=set();self._history=[];self._transitions=[];self._clock=0
        self._lock=RLock()

    @property
    def audit(self):
        with self._lock:return tuple(self._history)
    def disable(self):
        with self._lock:
            self._disabled=True;self._issued.clear()
    def register_fixture(self,resource,revision):
        identifier(resource);uint(revision)
        with self._lock:
            if resource in self._registered or len(self._registered)>=BOUND:raise ValueError("fixture already registered or store full")
            self._registered[resource]=[revision,True,None]
    def _tick(self,now):
        uint(now)
        if now<self._clock: raise ValueError("nonmonotonic clock")
        self._clock=now
    @staticmethod
    def _digest(intent,witness,observers):
        return digest({"policy":POLICY,"intent":asdict(intent),"witness":asdict(witness),"observers":asdict(observers),"scope":"SYNTHETIC_ONLY"})
    def _eligible(self,intent,witness,observers,now):
        if not isinstance(intent,Intent) or not isinstance(witness,Witness) or not isinstance(observers,Observers):
            raise ValueError("explicit typed fixture evidence required")
        r=list(observers.assess(witness,now).reason_codes)
        state=self._registered.get(intent.resource)
        if self._disabled:r.append("EMERGENCY_DISABLED")
        if witness.resource!=intent.resource or state is None or state[0]!=intent.revision or witness.revision!=intent.revision:
            r.append("RESOURCE_STALE_OR_UNRECOGNIZED")
        if state is not None and not state[1]:r.append("NOT_RESIDENT")
        if state is not None and state[2] is not None and now-state[2]<self._cool:r.append("COOLDOWN")
        if intent.estimate_bytes>self._limit:r.append("BUDGET_EXCEEDED")
        if sum(now-t<self._window for t in self._transitions)>=self._per_window:r.append("RATE_LIMIT")
        return tuple(sorted(set(r)))
    def issue(self,intent,witness,observers,now,*,operator_approved):
        with self._lock:
            self._tick(now)
            if operator_approved is not True or self._eligible(intent,witness,observers,now):
                raise ValueError("permit not authorized")
            if len(self._issued)>=BOUND:raise ValueError("permit ledger full")
            permit=Permit(self._session,self._digest(intent,witness,observers),POLICY,now+15,token_hex(16))
            self._issued[permit.permit_id]=permit
            return permit
    def execute(self,intent,witness,observers,permit,now,*,simulate_failure=False):
        with self._lock:
            self._tick(now)
            if len(self._history)>=BOUND:raise ValueError("bounded audit is full")
            why=list(self._eligible(intent,witness,observers,now))
            pin=self._digest(intent,witness,observers)
            if not isinstance(permit,Permit) or permit.session!=self._session or self._issued.get(permit.permit_id)!=permit:
                why.append("UNKNOWN_PERMIT")
            elif permit.permit_id in self._consumed or permit.digest!=pin or permit.policy!=POLICY or now>=permit.expires_tick:
                why.append("REPLAY_CHANGED_OR_EXPIRED")
            outcome="REFUSED"
            if not why:
                self._consumed.add(permit.permit_id)
                if simulate_failure is True:
                    outcome="FAILED_FIXTURE";why.append("SIMULATED_BACKEND_FAILURE")
                else:
                    state=self._registered[intent.resource]
                    state[0]+=1;state[1]=False;state[2]=now
                    outcome="SIMULATED_RETIREMENT"
                # Rate- and cooldown-account costly attempted transitions as well as successes.
                self._transitions.append(now)
                self._registered[intent.resource][2]=now
            out=Audit(len(self._history)+1,pin,outcome,tuple(sorted(set(why))))
            self._history.append(out)
            return out
