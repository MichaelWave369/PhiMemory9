import {inspect,advisory,hostKey} from './policy.mjs';
const NOW=()=>Date.now(), tabId=x=>Number.isSafeInteger(x)&&x>=0;
const allowed=new Set(['read','mode','protect','exclude','emergency']);
let queue=Promise.resolve();
async function settings(){
 const s=await chrome.storage.local.get(['mode','disabled','excluded']);
 const t=await chrome.storage.session.get(['protectedTabs','history','lastStates']);
 return {mode:s.mode==='ADVISORY'?'ADVISORY':'OBSERVE',disabled:s.disabled===true,
   excluded:Array.isArray(s.excluded)?s.excluded.filter(x=>typeof x==='string').slice(0,50):[],
   protect:Array.isArray(t.protectedTabs)?t.protectedTabs.filter(tabId).slice(0,1000):[],
   history:Array.isArray(t.history)?t.history.slice(-40):[],lastStates:t.lastStates&&typeof t.lastStates==='object'?t.lastStates:{}};
}
async function handle(m){
 if(!m||!allowed.has(m.kind)||Object.keys(m).some(k=>!['kind','mode','tabId','hostname'].includes(k)))throw Error('invalid message');
 const s=await settings();
 if(m.kind==='mode'){
   if(m.mode!=='OBSERVE'&&m.mode!=='ADVISORY')return {error:'ADAPTIVE_HELD'};
   await chrome.storage.local.set({mode:m.mode});return {ok:true};
 }
 if(m.kind==='emergency'){await chrome.storage.local.set({disabled:true,mode:'OBSERVE'});return {ok:true};}
 if(m.kind==='protect'){
   if(!tabId(m.tabId))throw Error('invalid tab');
   const tab=await chrome.tabs.get(m.tabId);if(tab.id!==m.tabId)throw Error('stale tab');
   const ids=s.protect.includes(m.tabId)?s.protect.filter(x=>x!==m.tabId):[...s.protect,m.tabId].slice(0,1000);
   await chrome.storage.session.set({protectedTabs:ids});return {ok:true};
 }
 const domainAccess=await chrome.permissions.contains({permissions:['tabs']});
 if(m.kind==='exclude'){
   if(!domainAccess)throw Error('domain permission absent');
   const host=hostKey(m.hostname);
   await chrome.storage.local.set({excluded:s.excluded.includes(host)?s.excluded.filter(x=>x!==host):[...s.excluded,host].slice(0,50)});return {ok:true};
 }
 const items=inspect(await chrome.tabs.query({}),{...s,now:NOW(),domainAccess,workload:{}});
 const suggestions=advisory(items,s.disabled?'OBSERVE':s.mode);
 return {items,suggestions,mode:s.mode,disabled:s.disabled,domainAccess,excludedCount:s.excluded.length,
   history:s.history,adaptive:'HELD',protectedIds:s.protect,classification:'OBSERVED_BROWSER_METADATA'};
}
chrome.runtime.onMessage.addListener((m,sender,respond)=>{
 if(sender.id!==chrome.runtime.id||sender.url!==chrome.runtime.getURL('popup.html')) return false;
 const job=queue.then(()=>handle(m));queue=job.catch(()=>{});
 job.then(respond,()=>respond({error:'REQUEST_REFUSED'}));return true;
});
chrome.tabs.onUpdated.addListener((id,change)=>{
 if(!tabId(id)||typeof change.discarded!=='boolean')return;
 queue=queue.then(async()=>{
  const s=await settings(), key=String(id), before=s.lastStates[key];
  const states={...s.lastStates,[key]:change.discarded};
  const trimmed=Object.fromEntries(Object.entries(states).slice(-1000));
  const label=change.discarded?'BROWSER_DISCARDED':before===true?'BROWSER_UNDISCARDED':'BROWSER_DISCARD_STATE_OBSERVED';
  const history=[...s.history,{kind:label,observedAtMs:NOW(),attribution:'BROWSER_EVENT_NOT_EXTENSION_ACTION',preservation:'P0_NOT_VERIFIED'}].slice(-40);
  await chrome.storage.session.set({history,lastStates:trimmed});
 }).catch(()=>{});
});
chrome.tabs.onRemoved.addListener(id=>{
 if(!tabId(id))return;
 queue=queue.then(async()=>{
  const s=await settings();delete s.lastStates[String(id)];
  await chrome.storage.session.set({lastStates:s.lastStates,protectedTabs:s.protect.filter(x=>x!==id)});
 }).catch(()=>{});
});
