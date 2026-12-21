import React,{useRef,useState} from 'react';
import fixture from './residency-fixture.json';
import './residency.css';

const stations=['System Field','Browser Constellation','Nested Blobble Mesh','Observer Network','Allocation Laboratory',
 'Preservation Vault','Predictive Horizon','Guardian Station','Comparative Observatory'];
const mb=x=>x==null?'unavailable':`${(x/1048576).toFixed(0)} MiB`;
const readouts=[['Physical RAM','physical_bytes'],['Commit','commit_bytes'],['Paging rate','paging_rate'],['Actual memory freed','actual_reclaimed_bytes']];
function ResourceTree({nodes,root=null,depth=0}){
 if(depth>6)return null;
 return <ul>{nodes.filter(n=>n.parent===root).map(n=><li key={n.key}>
   <details open={depth<1}><summary>{n.key} · {n.group}</summary>
    {n.allocation_ids.length>0&&<p>Allocation IDs: {n.allocation_ids.join(', ')}</p>}
    {nodes.some(x=>x.parent===n.key)&&<ResourceTree nodes={nodes} root={n.key} depth={depth+1}/>}
   </details>
 </li>)}</ul>;
}
function Advice({rows}){
 return <ul>{rows.map(r=><li key={r.resource}>
  <b>{r.resource}</b> · {r.selected?'Selected for synthetic review':'Withheld'}
  {r.rank_score&&<> · score {r.rank_score.join('/')}</>} <small>{r.reasons.join(', ')}</small>
 </li>)}</ul>;
}
export default function ResidencyPanel(){
 const [view,V]=useState(0),[protect,P]=useState(false),[stop,S]=useState(false),
 [pressure,T]=useState(900000),[strategy,A]=useState('ADAPTIVE');
 const tabs=useRef([]);
 const mode=protect||stop?'protected':'ordinary',o=fixture.observers[mode], a=fixture.advisories[`${mode}:${pressure}`];
 const content=[
  <><h3>Measured and modeled are separate</h3><dl>{readouts.map(([label,key])=><div key={key}><dt>{label}</dt><dd>{mb(fixture.measurements[key])}</dd></div>)}</dl>
     <p>Model lower bound: {mb(fixture.totals.lower_bytes)}. Upper bound: {mb(fixture.totals.upper_bytes)}. Unresolved: {fixture.totals.unresolved_ids.join(', ')}.</p></>,
  <><h3>Tab and renderer identity</h3><p>Reference and video tabs in window 1 share one modeled renderer allocation. Neither tab has a measured memory size.</p><ResourceTree nodes={fixture.topology}/></>,
  <><h3>Expandable resource tree</h3><ResourceTree nodes={fixture.topology}/><p>{fixture.totals.allocation_ids.length} unique allocations after deduplication.</p></>,
  <><h3>What is keeping each resource needed?</h3><ul>{Object.entries(o).map(([k,v])=><li key={k}>{k}: {v.eligible_for_guardian_review?'review eligible':v.reason_codes.join(', ')}</li>)}</ul></>,
  <><h3>Allocation advice, never execution</h3><label>Strategy <select value={strategy} onChange={e=>A(e.target.value)}>{Object.keys(a).map(k=><option key={k}>{k}</option>)}</select></label>
    <label>Modeled pressure <select value={pressure} onChange={e=>T(Number(e.target.value))}>{[55,75,90].map(n=><option key={n} value={n*10000}>{n}%</option>)}</select></label>
    {stop?<p>Emergency hold: no advice is emitted.</p>:<Advice rows={a[strategy]}/>}</>,
  <><h3>{fixture.preservation.class} · identity manifest only</h3><p>No equivalent session restoration, tab heap, form state or GPU context.</p></>,
  <><h3>Estimate, not prediction telemetry</h3><p>The fixture uses synthetic reuse costs, a 30-tick minimum stay and a 60-tick cooldown. Pressure shown: {pressure/10000}%. No live predictive activation.</p></>,
  <><h3>Guardian · authority none</h3><p>{fixture.guardian.boolean_cases} bounded guard scenarios and {fixture.guardian.replay_cases} replay checks. Browser adaptation remains held.</p>
    <button className="res-red" onClick={()=>S(true)}>Emergency hold</button> {stop&&<strong role="status">Held for this session</strong>}</>,
  <><h3>Five strategy previews</h3><ul>{Object.entries(a).map(([s,rows])=><li key={s}>{s}: {stop?'held':rows.filter(x=>x.selected).length+' synthetic review candidate(s)'}</li>)}</ul>
   <p>Actual saved bytes and user-facing restoration latency are unavailable.</p></>
 ];
 const hand=(e,index)=>{
  let n;const count=stations.length;
  if(e.key==='ArrowRight'||e.key==='ArrowDown')n=(index+1)%count;
  else if(e.key==='ArrowLeft'||e.key==='ArrowUp')n=(index+count-1)%count;
  else if(e.key==='Home')n=0;else if(e.key==='End')n=count-1;else return;
  e.preventDefault();V(n);tabs.current[n]?.focus();
 };
 return <section className="residency" aria-label="PhiResidency observatory">
   <div className="res-mast"><p>ΦMEMORY9 / LOCAL SYSTEMS RESEARCH</p><h2>ΦResidency Observatory</h2>
     <strong>SYNTHETIC FIXTURE · LIVE DISCONNECTED · NO REPLAY LOADED</strong></div>
   <p>Preserve continuity without permanent residency. This panel never contacts Chrome, Windows or a memory service.</p>
   <label><input type="checkbox" checked={protect} onChange={e=>P(e.target.checked)} disabled={stop}/> Protect reference tab in fixture</label>
   <div className="res-grid" role="tablist" aria-label="Residency stations">
    {stations.map((s,i)=><button type="button" key={s} id={`res-tab-${i}`} role="tab" tabIndex={i===view?0:-1}
      aria-selected={i===view} aria-controls="res-content" ref={el=>tabs.current[i]=el} onKeyDown={e=>hand(e,i)} onClick={()=>V(i)}>
      <span>Φ{String(i+1).padStart(2,'0')}</span>{s}
    </button>)}
   </div>
   <div className="res-content" id="res-content" role="tabpanel" tabIndex={0} aria-labelledby={`res-tab-${view}`}>{content[view]}</div>
  </section>;
}
