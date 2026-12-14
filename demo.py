"""Exercise a single synthetic purchase across two workers. Local unless explicitly opted in."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse, json, subprocess, uuid, shutil, sys, os, hashlib
HERE = Path(__file__).resolve().parent
FILES = ['recovery.mjs','vendor/index.js','vendor/package.json','vendor/capture-use.js','vendor/adjustments.js','vendor/LICENSE']
REMOTE = '/opt/receipt-lab'
def emit(label,value):
    print(json.dumps({'event':label,'value':value},separators=(',',':')),flush=True)
def require(ok, reason):
    if not ok: raise RuntimeError(reason)
def local_runner(root):
    def run(verb):
        p=subprocess.run(['node',str(HERE/'recovery.mjs'),verb,str(root/'order')],capture_output=True,
                         text=True,timeout=18)
        if p.returncode not in (0,75): raise RuntimeError(p.stderr[:300] or 'worker failed')
        return p.returncode,p.stdout
    def restart():
        # All Node processes already exited. Keep the disk directory only.
        emit('boundary','LOCAL: separate processes, same directory')
    return run,restart
def exercise(run,restart):
    def step(name,expected=0):
        code,data=run(name)
        require(code==expected,'worker exit code '+str(code))
        return json.loads(data)
    first=step('capture',75)
    require(first.get('committed') is True and first['writes']==1,'expected one new commit')
    emit('capture',first)
    restart()
    second=step('recover')
    require(second['status']=='RESUME' and second['release'] and second['newWrites']==0,'missing recovery')
    emit('recovery',second)
    third=step('recover')
    require(third['status']=='ALREADY_RELEASED' and not third['release'] and third['newWrites']==0 and
            third['trace']==second['trace'],'unsafe replay')
    emit('replay',third)
    held=step('audit')
    require(len(held)==8 and len(set(s['scenario'] for s in held))==8 and
            all(s.get('status')=='HOLD' and not s['release'] for s in held),'invalid evidence was accepted')
    emit('exceptions',held)
    return {'commits':first['writes'],'additionalPurchases':second['newWrites']+third['newWrites'],
            'handoffs':int(second['release'])+int(third['release']),'exceptionsHeld':len(held),'trace':second['trace']}
def remote(create):
    name='receipt-'+uuid.uuid4().hex[:12]
    emit('sandbox',name)
    box=create(name=name,base_image='node:24-bookworm',vcpu_count=1,mem_size_mib=1024,max_ttl_seconds=600)
    stopped=False
    try:
        result=box.exec('mkdir -p '+REMOTE+'/vendor',timeout_seconds=30)
        require(result.exit_code==0,'cannot create demo directory')
        for f in FILES:
            box.files.upload_file(str(HERE/f),REMOTE+'/'+f)
        def run(verb):
            require(verb in ('capture','recover','audit'),'unexpected worker')
            res=box.exec('cd '+REMOTE+' && node recovery.mjs '+verb+' order',timeout_seconds=30)
            return res.exit_code,res.stdout
        def restart():
            nonlocal stopped,box
            box=box.stop()
            stopped=True
            emit('stopped',name)
            box=box.start()
            stopped=False
            emit('restarted',name)
        return exercise(run,restart)
    finally:
        try:
            if not stopped:box=box.stop()
            box.delete()
            emit('removed',name)
        except Exception:
            print('Check the named temporary sandbox and disk immediately: '+name,file=sys.stderr)
            raise
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--archil-one-new-sandbox',action='store_true',help='Paid API possible. Creates then deletes a disposable VM.')
    opt=p.parse_args()
    if opt.archil_one_new_sandbox:
        if not os.environ.get('ARCHIL_API_KEY'):p.error('Set an authorized environment credential. Never paste it into output.')
        import archil
        emit('mode','ARCHIL')
        data=remote(archil.create_sandbox)
    else:
        emit('mode','LOCAL')
        with TemporaryDirectory() as t:data=exercise(*local_runner(Path(t)))
    emit('summary',data)
if __name__=='__main__':main()
