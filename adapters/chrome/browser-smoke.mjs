import assert from 'node:assert/strict';
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {resolve} from 'node:path';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE??'playwright');
const path=resolve('adapters/chrome');
const profile=await mkdtemp(tmpdir()+'/res-ext-');
try {
 const c=await chromium.launchPersistentContext(profile,{headless:true,ignoreDefaultArgs:['--disable-extensions'],executablePath:process.env.CHROMIUM_EXECUTABLE,args:[
  '--no-sandbox','--disable-background-networking','--disable-sync','--disable-component-update',
  '--disable-default-apps','--disable-extensions-except='+path,'--load-extension='+path
 ]});
 try {
  const worker=c.serviceWorkers()[0]??await c.waitForEvent('serviceworker',{timeout:15000});
  const host=new URL(worker.url()).host;
  const p=c.pages()[0]??await c.newPage();
  await p.goto('chrome-extension://'+host+'/popup.html');
  await p.getByRole('status').filter({hasText:/tabs · ADAPTIVE HELD/}).waitFor();
  assert.equal(await p.getByLabel('Mode').inputValue(),'OBSERVE');
  assert.ok(await p.getByText(/OBSERVED/).count()>0);
  await p.getByLabel('Mode').selectOption('ADVISORY');
  await p.getByText(/WITHHELD/).first().waitFor();
  await p.getByRole('button',{name:'Protect tab',exact:true}).first().click();
  await p.getByRole('button',{name:'Unprotect tab',exact:true}).first().waitFor();
  await p.getByRole('button',{name:'Emergency disable'}).click();
  await p.getByRole('status').filter({hasText:/Emergency disable set/}).waitFor();
  const status=await worker.evaluate(async()=>({
   manifest:chrome.runtime.getManifest(), session:await chrome.storage.session.get(null),
   tabs:(await chrome.tabs.query({})).map(t=>({discarded:t.discarded,url:t.url??null}))
  }));
  assert.ok(status.tabs.every(t=>!t.discarded));
  assert.deepEqual(status.manifest.permissions,['storage']);
  assert.ok(status.tabs.every(t=>t.url===null||t.url.startsWith('chrome-extension:')));
  assert.ok(!JSON.stringify(status.session).includes('chrome-extension:'));
  console.log('PASS real isolated Chrome MV3; observation/advice, tab protection and emergency disable; no tab mutation or saved URLs.');
 }finally{await c.close();}
}finally{await rm(profile,{recursive:true,force:true});}
