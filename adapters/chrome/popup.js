const $=x=>document.getElementById(x), msg=m=>chrome.runtime.sendMessage(m);
function item(target,text){const a=document.createElement('li');a.textContent=text;target.append(a);return a;}
async function render(){
 try{
  const s=await msg({kind:'read'});
  if(s?.error)throw Error(s.error);
  $('mode').value=s.mode;
  $('status').textContent=`${s.disabled?'Emergency disable set. ':''}${s.items.length} tabs · ADAPTIVE HELD · ${s.excludedCount} local exclusions`;
  $('items').replaceChildren();$('events').replaceChildren();
  for(const t of s.items.toSorted((a,b)=>a.windowId-b.windowId||a.id-b.id)){
   const decision=s.suggestions.find(x=>x.tabId===t.id);
   const li=item($('items'),`Window ${t.windowId} · Tab ${t.id} · ${decision.decision} · ${t.reasons.join(', ')||'requires approved review'}`);
   const button=document.createElement('button');button.textContent=s.protectedIds.includes(t.id)?'Unprotect tab':'Protect tab';
   button.addEventListener('click',()=>act({kind:'protect',tabId:t.id}));li.append(button);
  }
  for(const e of s.history.slice(-10))item($('events'),`${e.kind}: state preservation not verified`);
 }catch{$('status').textContent='Local snapshot unavailable.';}
}
async function act(m){try{const r=await msg(m);if(r?.error)throw Error(r.error);await render();}catch{$('status').textContent='Request refused.';}}
$('refresh').addEventListener('click',render);
$('mode').addEventListener('change',e=>act({kind:'mode',mode:e.target.value}));
$('stop').addEventListener('click',()=>act({kind:'emergency'}));
$('exclude').addEventListener('click',()=>act({kind:'exclude',hostname:$('domain').value.trim().toLowerCase()}));
$('permission').addEventListener('click',async()=>{try{await chrome.permissions.request({permissions:['tabs']});await render();}catch{$('status').textContent='No metadata permission granted.';}});
render();
