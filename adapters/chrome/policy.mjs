const boundedInt=x=>Number.isSafeInteger(x)&&x>=0;
const flags=['active','pinned','audible','discarded','autoDiscardable'];
export const hostKey=value=>{
 if(typeof value!=='string'||value.length===0||value.length>253||!/^([a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/.test(value))throw Error('invalid domain');
 return value;
};
export function inspect(raw,{protect=[],excluded=[],now=0,domainAccess=false,workload={}}={}){
 if(!Array.isArray(raw)||raw.length>1000||!boundedInt(now))throw Error('snapshot bounds');
 const ids=new Set();
 return raw.map(tab=>{
  if(!boundedInt(tab.id)||!boundedInt(tab.windowId)||ids.has(tab.id))throw Error('tab identity');
  ids.add(tab.id);
  const reasons=[];
  let scope='UNKNOWN';
  if(domainAccess && typeof tab.url==='string'){
   try{const u=new URL(tab.url);if(['https:','http:'].includes(u.protocol))scope=excluded.some(h=>u.hostname===h||u.hostname.endsWith('.'+h))?'EXCLUDED':'WEB';else scope='NON_WEB';}catch{}
  }
  for(const name of flags)if(typeof tab[name]!=='boolean')reasons.push(name+'_unknown');
  if(tab.active)reasons.push('active');
  if(tab.pinned)reasons.push('pinned');
  if(tab.audible)reasons.push('audible');
  if(tab.discarded)reasons.push('already_discarded');
  if(tab.autoDiscardable!==true)reasons.push('browser_not_auto_discardable');
  if(protect.includes(tab.id))reasons.push('operator_protected');
  if(scope==='EXCLUDED')reasons.push('domain_excluded');
  if(scope!=='WEB')reasons.push('domain_scope_not_verified');
  for(const k of ['download','realtime','unsaved','background','sharedDependency']){
   if(workload[k]!==false)reasons.push(k+(workload[k]===true?'_protected':'_unknown'));
  }
  const epoch=boundedInt(tab.lastAccessed)&&tab.lastAccessed<=now?tab.lastAccessed:null;
  if(epoch===null)reasons.push('last_access_unknown');
  const out={id:tab.id,windowId:tab.windowId,lastAccessMs:epoch,scope,
      reasons,reviewable:reasons.length===0,estimatedBytes:null,actualBytes:null};
  for(const name of flags)out[name]=typeof tab[name]==='boolean'?tab[name]:null;
  return out;
 });
}
export function advisory(snapshot,mode){
 if(!['OBSERVE','ADVISORY','ADAPTIVE'].includes(mode))throw Error('mode');
 return snapshot.map(t=>({tabId:t.id,decision:mode==='OBSERVE'?'OBSERVED':t.reviewable?'REVIEW_REQUIRED':'WITHHELD',
     blockers:[...t.reasons],execution:'NONE',restoreGuarantee:'P1_IDENTITY_ONLY'}));
}
// Tests may supply a closed fixture adapter; the browser worker has no invocation path.
export async function testDiscard(qualified, request, adapter){
 if(qualified!==true||request?.scope!=='synthetic_only'||request?.mode!=='ADAPTIVE'||
    !boundedInt(request?.id)||request.protected!==false||request.knownDependencies!==false)return {result:'REFUSED'};
 const r=await adapter(request.id);
 return {result:r===true?'FIXTURE_DISCARDED':'FAILED',actualBytes:null};
}
