"""Resource containment is distinct from shared dependence and allocation accounting."""
from dataclasses import dataclass
from collections import defaultdict, deque
from .lifecycle import Allocation, Observation, identifier, uint

MAX_NODES=512
MAX_DEPTH=32
MAX_EDGES=2048

@dataclass(frozen=True)
class Context:
    key:str
    parent:str|None=None
    allocation_ids:tuple[str,...]=()
    budget_bytes:int|None=None
    group:str="unclassified"
    def __post_init__(self):
        identifier(self.key); identifier(self.group)
        if self.parent is not None:
            identifier(self.parent)
        if type(self.allocation_ids) is not tuple or len(self.allocation_ids)>MAX_NODES or len(set(self.allocation_ids))!=len(self.allocation_ids):
            raise ValueError("allocation references must be distinct and bounded")
        for x in self.allocation_ids: identifier(x)
        if self.budget_bytes is not None: uint(self.budget_bytes)

@dataclass(frozen=True)
class Totals:
    allocation_ids:tuple[str,...]
    lower_bytes:int
    upper_bytes:int|None
    sources:tuple[str,...]
    unresolved_ids:tuple[str,...]
    budget_bytes:int|None
    budget_status:str

class Topology:
    def __init__(self, contexts, allocations, dependencies=()):
        contexts=tuple(contexts)
        dependencies=tuple(dependencies)
        if not 1<=len(contexts)<=MAX_NODES or len(dependencies)>MAX_EDGES or len(allocations)>MAX_EDGES:
            raise ValueError("topology budget")
        self._nodes={n.key:n for n in contexts}
        if len(self._nodes)!=len(contexts):
            raise ValueError("duplicate context")
        self._alloc=dict(allocations)
        for k,v in self._alloc.items():
            identifier(k)
            if not isinstance(v,Allocation): raise ValueError("typed allocation required")
        self._children=defaultdict(set)
        self._dependencies=defaultdict(set)
        self._refs=defaultdict(set)
        self._chain={}
        for k,n in self._nodes.items():
            if n.parent is not None:
                if n.parent not in self._nodes: raise ValueError("missing parent")
                self._children[n.parent].add(k)
            chain=[]; cur=k
            while cur is not None:
                if cur in chain or len(chain)>=MAX_DEPTH: raise ValueError("containment cycle or depth bound")
                chain.append(cur)
                nxt=self._nodes.get(cur)
                if nxt is None: raise ValueError("missing parent")
                cur=nxt.parent
            self._chain[k]=tuple(chain)
            for a in n.allocation_ids:
                self._refs[a].add(k)
        if sum(len(s) for s in self._refs.values())>MAX_EDGES: raise ValueError("allocation edge budget")
        for left,right in dependencies:
            if left not in self._nodes or right not in self._nodes: raise ValueError("missing dependency endpoint")
            self._dependencies[left].add(right)

    def scope(self, root, include_dependencies=False):
        if root not in self._nodes: raise ValueError("unknown context")
        seen=set(); todo=deque([root])
        while todo:
            n=todo.popleft()
            if n in seen: continue
            seen.add(n)
            todo.extend(sorted(self._children[n]))
            if include_dependencies:
                todo.extend(sorted(self._dependencies[n]))
        return tuple(sorted(seen))

    def route(self, source, target):
        if source not in self._chain or target not in self._chain: raise ValueError("unknown route endpoint")
        if source==target: return "STAY"
        if source in self._chain[target]: return "INWARD"
        if target in self._chain[source]: return "OUTWARD"
        if set(self._chain[source])&set(self._chain[target]): return "LATERAL"
        return "CROSS_ROOT_PREVIEW_ONLY"

    def affected_scopes(self, allocation_id):
        identifier(allocation_id)
        # Includes shared dependents and their parents; cycles use a visited set.
        impacted=set(self._refs[allocation_id])
        touched={n for n in self._nodes if impacted.intersection(self.scope(n,True))}
        return tuple(sorted({a for n in touched for a in self._chain[n]}))

    def totals(self, root=None, include_dependencies=False, group=None):
        keys=tuple(self._nodes) if root is None else self.scope(root,include_dependencies)
        if group is not None:
            keys=tuple(k for k in keys if self._nodes[k].group==group)
        ids=tuple(sorted({a for k in keys for a in self._nodes[k].allocation_ids}))
        values=[self._alloc.get(a) for a in ids]
        known=[x for x in values if x is not None]
        unresolved=tuple(a for a,x in zip(ids,values) if x is None or x.high_bytes is None or x.source==Observation.UNKNOWN)
        lower=sum(x.low_bytes for x in known)
        upper=None if unresolved else sum(x.high_bytes for x in known)
        bounds=[] if root is None else [self._nodes[k].budget_bytes for k in self._chain[root] if self._nodes[k].budget_bytes is not None]
        budget=min(bounds,default=None)
        status="NO_BUDGET" if budget is None else "OVER" if lower>budget else "UNCERTAIN" if upper is None or upper>budget else "WITHIN"
        flavors=tuple(sorted({x.source.value for x in known}|({"UNKNOWN"} if unresolved else set())))
        return Totals(ids,lower,upper,flavors,unresolved,budget,status)

    def update_allocation(self, allocation_id, allocation):
        if allocation_id not in self._alloc and allocation_id not in self._refs:
            raise ValueError("unregistered allocation")
        if not isinstance(allocation,Allocation):
            raise ValueError("typed allocation required")
        if len(self._alloc)>=MAX_EDGES and allocation_id not in self._alloc: raise ValueError("allocation budget")
        affected=self.affected_scopes(allocation_id)
        self._alloc[allocation_id]=allocation
        return affected
