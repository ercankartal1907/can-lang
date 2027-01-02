"""Profiles a program running inside CAN OS (1.5.0, decision 0074).

usage: python tools/profile_os.py 'i = 0\nwhile i < 150000\ni = i + 1\nend\n'   (run from the tree root, v86 installed)

Builds the kernel, boots it in v86, types the program into `duzenle p`, runs `calistir p` and samples the
emulated instruction pointer every millisecond; the samples are mapped to kernel functions with the nasm listing and
printed as percentages. Sampling is statistical; run-to-run wall time varies by +-10%, so only compare big differences."""
import sys, os, re, json, subprocess, tempfile, bisect
sys.path.insert(0, '.')
from can.cli import _load_module
from can.native.bare import BarePlatform, build_image, KERNEL_BASE
from can.native.x86 import generate_assembly, _tool
from can.native import emulate
from pathlib import Path
G = frozenset({"console.write", "hardware.memory", "hardware.port", "hardware.cpu"})
mod = _load_module(Path("kernel/ana.can"), G)
asm = generate_assembly(mod, G, BarePlatform())
tmp = tempfile.mkdtemp()
open(tmp+"/k.asm","w").write(asm)
subprocess.check_call([_tool("nasm"),"-f","bin",tmp+"/k.asm","-o",tmp+"/k.bin","-l",tmp+"/k.lst"])
syms=[]
pending=None
fnames=[f.name for f in mod.functions]
for line in open(tmp+"/k.lst",encoding="utf-8",errors="replace"):
    m=re.match(r"\s*\d+\s+([0-9A-F]{8})\s",line)
    if m and pending is not None:
        syms.append((int(m.group(1),16),pending)); pending=None
        continue
    m=re.match(r"\s*\d+\s+([A-Za-z_][\w$@]*):\s*$",line)
    if m:
        n=m.group(1)
        fm=re.fullmatch(r"f_(\d+)",n)
        if fm: pending=fnames[int(fm.group(1))]
        elif n.startswith("__") or n=="kernel_start": pending=n
syms.sort()
print("symbols",len(syms), syms[:3], file=sys.stderr)
image = build_image(mod, G)
open(tmp+"/img","wb").write(image)
prog = sys.argv[1].encode().decode('unicode_escape') if '\\n' in sys.argv[1] else sys.argv[1]
keys=[[300,"duzenle p\n","can> "],[250,prog+".\n",""],[250,"calistir p\n",""]]
open(tmp+"/keys.json","w").write(json.dumps(keys))
RUN=emulate.RUNNER.replace("const timer = setInterval(() => {","const samples = {};\n  const sampler = setInterval(() => { try { const ip = emu.v86.cpu.instruction_pointer[0] >>> 0; samples[ip>>4] = (samples[ip>>4]||0)+1; } catch(e){} }, 1);\n  const timer = setInterval(() => {",1).replace("fs.writeSync(1, JSON.stringify({","fs.writeFileSync(process.argv[8], JSON.stringify(samples));\n    fs.writeSync(1, JSON.stringify({",1)
open(tmp+"/run.js","w").write(RUN.replace("const [,, dir, image, seconds, until, keysFile, diskFile] = process.argv;","const [,, dir, image, seconds, until, keysFile, diskFile] = process.argv; const diskFile0 = diskFile;"))
r=subprocess.run(["node",tmp+"/run.js",emulate.v86_dir(),tmp+"/img","90","[bitti]",tmp+"/keys.json","",tmp+"/samples.json"],capture_output=True,text=True)
print(r.stdout[-200:], r.stderr[-300:], file=sys.stderr)
samples=json.load(open(tmp+"/samples.json"))
addrs=[a for a,_ in syms]
tot=0; byf={}
for k,c in samples.items():
    ip=int(k)<<4
    off=ip-KERNEL_BASE
    i=bisect.bisect_right(addrs,off)-1
    name=syms[i][1] if i>=0 else "?"
    byf[name]=byf.get(name,0)+c; tot+=c
for n,c in sorted(byf.items(),key=lambda x:-x[1])[:25]:
    print(f"{c*100/tot:5.1f}%  {n}")
print("total",tot)
