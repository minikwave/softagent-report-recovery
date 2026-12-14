// Synthetic provider + read-only recovery. No financial SDK or network capability.
import fs from 'node:fs';
import path from 'node:path';
import {createHash, randomUUID} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {decideCapture, verifyOutcome, createCaptureLedger} from './vendor/index.js';

export const digest = s => createHash('sha256').update(s).digest('hex');
const body = 'Issuer A | report 17 | reviewed\n';
export const order = Object.freeze({run:'task-17',operation:'report-17',transaction:'txn-017',
  tool:'acquire-report',merchant:'fixture-research',amountMinor:'1250',currency:'USD',
  expectedBody:digest(body),deadline:120000,approved:true});
const clock = 50000; // Deterministic fixture milliseconds, never wall-clock authorization.
const read = f => JSON.parse(fs.readFileSync(f,'utf8'));
function publish(f, value) {
  // Complete bytes before exposing a new file. Single order and one local POSIX/NTFS filesystem.
  const tmp=f+'.'+randomUUID();
  fs.writeFileSync(tmp,JSON.stringify(value)+'\n',{flag:'wx'});
  try { fs.linkSync(tmp,f); return true; }
  catch(e) { if(e.code==='EEXIST') return false; throw e; }
  finally { fs.unlinkSync(tmp); }
}
const provider = root => path.join(root,'provider.json');
const marker = root => path.join(root,'released.json');
function allowed(p,now){
  return Object.keys(order).every(k=>p?.[k]===order[k]) && Number.isSafeInteger(now) && now>=0 && now<=order.deadline;
}
export function writeOnce(root,p=order,now=clock){
  if(!allowed(p,now)) throw new Error('approval mismatch');
  fs.mkdirSync(root,{recursive:true});
  const receipt={transactionId:p.transaction,amountMinor:p.amountMinor,currency:p.currency,
    evidenceId:'rcpt-017',issuedAtMs:clock-1000};
  const wrote=publish(provider(root),{run:p.run,merchant:p.merchant,operation:p.operation,
    tool:p.tool,receipt,body});
  return {step:'capture',committed:wrote,writes:Number(fs.existsSync(provider(root))),response:'lost'};
}
function stop(reason) {return {status:'HOLD',failed:[reason],newWrites:0,release:false};}
export function evaluate(record,p=order,now=clock,ledger=createCaptureLedger()){
  if(!allowed(p,now)) return stop('approval');
  if(!record || !record.receipt) return stop('missing-proof');
  const r=record.receipt;
  const result=verifyOutcome({
    execution:{status:'succeeded',output:record},
    profile:{id:'recovered-report',version:'1',checks:[
      {id:'scope',validate:({output:o})=>['merchant','operation','run','tool'].every(k=>o[k]===p[k])},
      {id:'content',validate:({output:o})=>typeof o.body==='string' && digest(o.body)===p.expectedBody},
      {id:'receipt-format',validate:()=>r.evidenceId==='rcpt-017' &&
        Object.hasOwn(r,'amountMinor') && !Object.hasOwn(r,'capturedAmountMinor')}
    ]}
  });
  if(!result.mayContinue) return stop(result.checks.find(c=>c.status!=='PASS').id);
  const decision=decideCapture({expectedTransactionId:p.transaction,
    expectedAmountMinor:p.amountMinor,receipt:r},p.currency,'receipt-only',
    {operationId:p.operation,nowMs:now,maxAgeMs:10000,ledger});
  if(!decision.mayContinue) return stop(decision.failedChecks.join(','));
  return {status:'VERIFIED',failed:[],newWrites:0,proof:r.evidenceId,operation:p.operation,
    reportHash:p.expectedBody,trace:digest(JSON.stringify([p,record]))};
}
export function recover(root,p=order,now=clock){
  // Reads the simulated provider. A local marker authorizes ONE handoff, never another purchase.
  if(!allowed(p,now))return stop('approval');
  try {
    const f=provider(root);
    if(!fs.existsSync(f))return stop('missing-proof');
    const d=evaluate(read(f),p,now);
    if(d.status!=='VERIFIED')return d;
    const release=publish(marker(root),{trace:d.trace});
    if(!release && read(marker(root))?.trace!==d.trace)return stop('trace-conflict');
    return {...d,status:release?'RESUME':'ALREADY_RELEASED',release};
  }catch{return stop('unreadable-state');}
}
export function audit(root){
  const record=read(provider(root));
  const tests=[
    ['different transaction',{receipt:{...record.receipt,transactionId:'txn-099'}}],
    ['wrong amount',{receipt:{...record.receipt,amountMinor:'1251'}}],
    ['wrong currency',{receipt:{...record.receipt,currency:'EUR'}}],
    ['expired proof',{receipt:{...record.receipt,issuedAtMs:1}}],
    ['wrong merchant',{merchant:'other'}],['damaged report',{body:'incomplete'}],
    ['missing proof',{receipt:null}],['different run',{run:'task-99'}]
  ];
  return tests.map(([scenario,patch])=>({scenario,...evaluate({...record,...patch})}));
}
if(process.argv[1] && fileURLToPath(import.meta.url)===path.resolve(process.argv[1])){
  const [, , action, root]=process.argv;
  if(!root)throw new Error('Specify an isolated exercise directory.');
  if(action==='capture'){
    const e=writeOnce(root); console.log(JSON.stringify(e));
    process.exitCode=e.committed?75:76; // controlled worker interruption after commit
  }else if(action==='recover')console.log(JSON.stringify(recover(root)));
  else if(action==='audit')console.log(JSON.stringify(audit(root)));
  else throw new Error('Use capture, recover or audit');
}
