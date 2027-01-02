"""Linux: python tools/olc19.py [uzay|tetris|platform|zindan|liste]"""
import sys, resource, time, statistics, subprocess, hashlib
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
if len(sys.argv)==1:
    for game in ('uzay','tetris','platform','zindan','liste'):
        subprocess.run([sys.executable,__file__,game],check=True)
    sys.exit()
from can.pencere import PencereProgram
name=sys.argv[1]
times=[]
digest=hashlib.sha256()
if name=='liste':
    from can.engine import run_program
    code="""let a = liste_yap(0,0)
let i = 0
iken i < 9000
    a = liste_ekle(a,i)
    i = i + 1
son
yazdır(a[8999])"""
    for i in range(6):
        out=[]
        start=time.perf_counter()
        run_program(code,frozenset({'console.write'}),engine='vm',output=out.append,root=root)
        times.append((time.perf_counter()-start)*1000)
        assert str(out[0])=='8999'
    times.pop(0)
else:
    f=root/'examples'/('ornek_'+name+'.can')
    p=PencereProgram(f.read_text(),f.parent)
    p.arayuz('')
    for rep in range(3):
        state=''
        for i in range(15):
            if i%4==0:
                state=p.olay('tus',{'tus':['Right','space','Left','Up'][i//4]},state)
                p.arayuz(state)
            start=time.perf_counter()
            state=p.olay('tik',{},state)
            ui=p.arayuz(state)
            times.append((time.perf_counter()-start)*1000)
            digest.update(repr((state,ui)).encode())
print(name,*(round(f(times),2) for f in [statistics.mean,statistics.median,max]),resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,digest.hexdigest()[:12],flush=True)
