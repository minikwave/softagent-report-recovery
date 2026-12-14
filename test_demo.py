"""No SDK or credentials needed. The stand-in uses a local directory and real subprocesses."""
import demo, unittest, tempfile, json, shutil, subprocess, io, contextlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
class Fake:
    def __init__(self,root,fail=''):
        self.root=root; self.fail=fail; self.files=self; self.calls=[]
    def create(self,**args):
        self.args=args;return self
    def upload_file(self,local,remote):
        target=self.root/remote.removeprefix(demo.REMOTE+'/')
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(local,target)
    def exec(self,command,**kwargs):
        if command.startswith('mkdir'):return SimpleNamespace(exit_code=0)
        op=command.split()[-2];self.calls.append(op)
        if op==self.fail:raise RuntimeError('mock interruption')
        p=subprocess.run(['node','recovery.mjs',op,'order'],cwd=self.root,capture_output=True,timeout=20)
        if p.returncode==1:raise ValueError(p.stderr[:720])
        return SimpleNamespace(exit_code=p.returncode,stdout=p.stdout)
    def stop(self):self.calls.append('stop');return self
    def start(self):
        self.calls.append('start')
        if self.fail=='start':raise RuntimeError('mock interruption')
        return self
    def delete(self): self.calls.append('delete')
class Contract(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(dir=demo.HERE);self.addCleanup(t.cleanup);self.root=Path(t.name)
    def test_handoff(self):
        f=Fake(self.root)
        with contextlib.redirect_stdout(io.StringIO()):result=demo.remote(f.create)
        self.assertEqual(result['handoffs'],1)
        self.assertEqual(f.calls,['capture','stop','start','recover','recover','audit','stop','delete'])
        self.assertEqual(f.args['max_ttl_seconds'],600)
    def test_failed_restart(self):
        f=Fake(self.root,'start')
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(RuntimeError):demo.remote(f.create)
        self.assertEqual(f.calls[-1],'delete')
    def test_failed_worker(self):
        f=Fake(self.root,'recover')
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(RuntimeError):demo.remote(f.create)
        self.assertEqual(f.calls[-2:],['stop','delete'])
    def test_race(self):
        run,_=demo.local_runner(self.root)
        def call(action):
            p=subprocess.run(['node',str(demo.HERE/'recovery.mjs'),action,str(self.root/'order')],capture_output=True,timeout=20)
            self.assertIn(p.returncode,(0,75,76));return json.loads(p.stdout)
        with ThreadPoolExecutor(max_workers=8) as pool:
            writes=list(pool.map(call,['capture']*8))
            releases=list(pool.map(call,['recover']*8))
        self.assertEqual(sum(x['committed'] for x in writes),1)
        self.assertEqual(sum(x['release'] for x in releases),1)
        self.assertEqual(len({x['trace'] for x in releases}),1)
    def test_local_cannot_stand_in_for_live(self):
        from validate_run import validate
        with self.assertRaises(ValueError):validate([dict(event='mode',value='LOCAL')],True)
    def test_event_stream_validation(self):
        from validate_run import validate
        f=Fake(self.root);out=io.StringIO()
        with contextlib.redirect_stdout(out):
            demo.emit('mode','ARCHIL')
            demo.emit('summary',demo.remote(f.create))
        rows=[json.loads(s) for s in out.getvalue().splitlines()]
        self.assertEqual(validate(rows,True),'ARCHIL')
        rows[-2]['value']='different'
        with self.assertRaises(ValueError):validate(rows,True)
if __name__=='__main__':unittest.main()
