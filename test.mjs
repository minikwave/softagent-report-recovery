import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {order,recover,writeOnce,evaluate,audit} from './recovery.mjs';
import {createCaptureLedger} from './vendor/index.js';

function fixture(t, init=true){
  const root=fs.mkdtempSync(path.join(tmpdir(),'sa-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  if(init)writeOnce(root);
  return root;
}
const read=root=>JSON.parse(fs.readFileSync(path.join(root,'provider.json')));
const update=(root,x)=>fs.writeFileSync(path.join(root,'provider.json'),JSON.stringify(x));
for (const [key,val] of Object.entries({approved:false,operation:'op-02',transaction:'txn-002',amountMinor:'1251',currency:'EUR',tool:'wire',merchant:'m',expectedBody:'bogus',run:'task-18'})){
  test('no purchase outside approval '+key,t=>{
    const root=fixture(t,false);
    assert.throws(()=>writeOnce(root,{...order,[key]:val}));
    assert.equal(fs.readdirSync(root).length,0);
  });
}
test('expired authority',t=>assert.throws(()=>writeOnce(fixture(t,false),order,120001)));
test('second purchase suppressed',t=>assert.equal(writeOnce(fixture(t)).committed,false));
test('missing proof',t=>assert.equal(recover(fixture(t,false)).status,'HOLD'));
test('scope mismatch after approval',t=>assert.equal(recover(fixture(t),{...order,approved:false}).status,'HOLD'));
test('corrupt state',t=>{const r=fixture(t);fs.writeFileSync(path.join(r,'provider.json'),'{');assert.equal(recover(r).status,'HOLD');});
test('read-only recovery with one handoff',t=>{
  const r=fixture(t),orig=read(r);
  assert.equal(recover(r).release,true);assert.equal(recover(r).release,false);
  assert.deepEqual(read(r),orig);
});
test('changed envelope after release',t=>{
  const r=fixture(t);recover(r);update(r,{...read(r),more:1});assert.equal(recover(r).status,'HOLD');
});
test('contradictory amount alias',t=>{
  const r=fixture(t),o=read(r);o.receipt.capturedAmountMinor='10';update(r,o);assert.equal(recover(r).status,'HOLD');
});
test('provider error',t=>{const r=fixture(t);update(r,{...read(r),error:'declined'});assert.equal(recover(r).status,'HOLD');});
test('future receipt',t=>assert.deepEqual(recover(fixture(t),order,48000).failed,['futureEvidence']));
test('eight unsafe recovery variants',t=>{
  const a=audit(fixture(t));
  assert.deepEqual(a.map(r=>r.failed[0]),['transactionId','amount','currency','staleEvidence','scope','content','missing-proof','scope']);
});
test('another operation owns the proof',t=>{
  const r=fixture(t),l=createCaptureLedger();
  l.claim({operationId:'different',evidenceIds:['rcpt-017'],fingerprint:'different'});
  assert.deepEqual(evaluate(read(r),order,50000,l).failed,['duplicateEvidence']);
});
