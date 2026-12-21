import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {inspect,advisory,hostKey,testDiscard} from './policy.mjs';
const t={id:2,windowId:1,active:false,pinned:false,audible:false,discarded:false,autoDiscardable:true,lastAccessed:80,url:'https://local.example/path?secret=1',title:'sensitive page'};
const workload={download:false,realtime:false,unsaved:false,background:false,sharedDependency:false};
test('minimal permission and no mutation in production worker',()=>{
 const m=JSON.parse(fs.readFileSync(new URL('manifest.json',import.meta.url)));
 assert.deepEqual(m.permissions,['storage']);
 assert.equal(m.host_permissions,undefined);
 const worker=fs.readFileSync(new URL('worker.js',import.meta.url),'utf8');
 assert.ok(!/tabs\.(?:discard|remove|reload|update)\(/.test(worker));
});
test('private projection and unknown dependency refusal',()=>{
 const a=inspect([t],{now:100,domainAccess:true});
 assert.equal(a[0].reviewable,false);
 assert.ok(!JSON.stringify(a).includes('secret'));
 assert.ok(!JSON.stringify(a).includes('sensitive'));
 assert.equal(advisory(a,'OBSERVE')[0].execution,'NONE');
 assert.equal(advisory(a,'ADVISORY')[0].decision,'WITHHELD');
});
test('positive cooperative fixture never grants authority; name boundaries',()=>{
 const a=inspect([t],{now:100,workload,domainAccess:true});
 assert.equal(advisory(a,'ADVISORY')[0].decision,'REVIEW_REQUIRED');
 assert.equal(inspect([t],{now:100,workload,domainAccess:true,excluded:[hostKey('local.example')]})[0].reviewable,false);
 assert.equal(inspect([t],{now:100,workload,domainAccess:true,excluded:[hostKey('al.example')]})[0].reviewable,true);
 assert.throws(()=>hostKey('https://local.example/private'));
});
test('fixture admission one explicitly approved scope, no invented savings',async()=>{
 let count=0;const adapter=async()=>{count++;return true;};
 const q={scope:'synthetic_only',mode:'ADAPTIVE',id:3,protected:false,knownDependencies:false};
 assert.equal((await testDiscard(false,q,adapter)).result,'REFUSED');
 assert.equal((await testDiscard(true,{...q,protected:true},adapter)).result,'REFUSED');
 assert.equal((await testDiscard(true,q,adapter)).actualBytes,null);
 assert.equal(count,1);
});
