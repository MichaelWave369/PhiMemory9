import assert from 'node:assert/strict';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE??'playwright');
const origin=process.env.RESIDENCY_ORIGIN??'http://127.0.0.1:18711';
if(!/^http:\/\/127\.0\.0\.1:\d+$/.test(origin))throw Error('local test only');
const b=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_EXECUTABLE,args:['--no-sandbox','--disable-background-networking','--disable-sync']});
try{
 for(const width of [1280,390]){
  const p=await b.newPage({viewport:{width,height:860}});
  const off=[],errors=[];
  p.on('request',r=>{if(new URL(r.url()).origin!==origin)off.push(r.url());});
  p.on('pageerror',e=>errors.push(String(e)));
  await p.goto(origin+'/PhiMemory9/');
  await p.getByRole('button',{name:'Open PhiResidency Observatory'}).click();
  await p.getByRole('heading',{name:'ΦResidency Observatory'}).waitFor();
  assert.equal(await p.getByRole('tab').count(),9);
  await p.getByRole('tab',{name:/System Field/}).focus();
  await p.keyboard.press('ArrowRight');
  assert.equal(await p.getByRole('tab',{name:/Browser Constellation/}).getAttribute('aria-selected'),'true');
  await p.getByRole('tab',{name:/Allocation Laboratory/}).click();
  await p.getByText('BUDGET_RANKED',{exact:true}).waitFor();
  await p.getByLabel('Protect reference tab in fixture').check();
  assert.equal(await p.getByText('BUDGET_RANKED',{exact:true}).count(),0);
  await p.getByRole('tab',{name:/Guardian Station/}).click();
  await p.getByRole('button',{name:'Emergency hold'}).click();
  await p.getByText('Held for this session',{exact:true}).waitFor();
  if(process.env.RESIDENCY_SCREENSHOTS)await p.screenshot({path:process.env.RESIDENCY_SCREENSHOTS+'/observatory-'+width+'.png',fullPage:false});
  await p.getByRole('button',{name:'Close PhiResidency'}).click();
  assert.equal(await p.getByRole('tab',{name:/Guardian Station/}).count(),0);
  assert.ok(await p.getByText('Memory isn\'t a shelf.',{exact:false}).count()>0);
  assert.deepEqual(off,[]);assert.deepEqual(errors,[]);
  assert.ok(await p.evaluate(()=>document.body.scrollWidth<=innerWidth+1));
  await p.close();
 }
 console.log('PASS actual Chrome desktop and narrow layout, keyboard station selection, fixture protection, emergency hold, original lab and zero off-origin requests.');
}finally{await b.close();}
