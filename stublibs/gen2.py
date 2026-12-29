import os, re, subprocess, sys, glob
STUB="/home/user/SAfa/stublibs"
BPY="/home/user/SAfa/.venv/lib/python3.11/site-packages/bpy"
LIBS={"libGL.so.1":[],"libXrender.so.1":[],"libXfixes.so.3":[],"libXi.so.6":[],"libxkbcommon.so.0":[],"libSM.so.6":[],"libICE.so.6":[]}
def which(n):
    if n.startswith(("gl","glX","egl","EGL")): return "libGL.so.1"
    if n.startswith(("XRender","Xrender")): return "libXrender.so.1"
    if n.startswith("XFixes"): return "libXfixes.so.3"
    if n.startswith(("xkb","Xkb")): return "libxkbcommon.so.0"
    if n.startswith("Smc"): return "libSM.so.6"
    if n.startswith("Ice"): return "libICE.so.6"
    return "libXi.so.6"
# coleta símbolos indefinidos + versão, de todos os .so do bpy
syms={}  # name -> (lib, version)
files=[f"{BPY}/__init__.so"]+glob.glob(f"{BPY}/lib/*.so")
for f in files:
    r=subprocess.run(["objdump","-TW",f],capture_output=True,text=True).stdout
    for line in r.splitlines():
        if "*UND*" not in line: continue
        m=re.search(r"\(([\w.]+)\)\s+(\S+)$", line)
        if m:
            ver,name=m.group(1),m.group(2)
        else:
            name=line.split()[-1]; ver=None
        if not name or name.startswith("_"): 
            continue
        lib=which(name)
        if lib in LIBS:
            syms.setdefault(name,(lib,ver))
def build():
    for lib in LIBS:
        rows=[(n,v) for n,(l,v) in syms.items() if l==lib]
        if not rows: 
            open(f"/tmp/{lib}.c","w").write("/* sem simbolos */\n")
            open(f"/tmp/{lib}.map","w").write("")
        else:
            c="".join(f"void {n}(void){{}}\n" for n,v in rows if not v)
            vmap={}
            for n,v in rows:
                if v:
                    c+=f"void {n}_v(void){{}}\n__asm__(\".symver {n}_v,{n}@{v}\");\n"
                    vmap[v]=1
            open(f"/tmp/{lib}.c","w").write(c)
            open(f"/tmp/{lib}.map","w").write("".join(f"{v} {{ }};\n" for v in vmap))
        cmd=["gcc","-shared","-fPIC","-o",f"{STUB}/{lib}",f"/tmp/{lib}.c"]
        if open(f"/tmp/{lib}.map").read().strip():
            cmd.append(f"-Wl,--version-script=/tmp/{lib}.map")
        subprocess.run(cmd,check=True)
build()
env=dict(os.environ, LD_LIBRARY_PATH=STUB)
for it in range(60):
    r=subprocess.run([sys.executable,"-c","import bpy; print('BPY_OK', bpy.app.version_string)"],
                     capture_output=True,text=True,env=env)
    out=r.stdout+r.stderr
    if "BPY_OK" in out:
        print("SUCESSO após",it,"iterações"); print("simbolos por lib:",{k:sum(1 for n,(l,v) in syms.items() if l==k) for k in LIBS}); sys.exit(0)
    print("--- iter",it,"---"); print(out.strip()[-400:])
    m=re.search(r"undefined symbol: (\w+)", out)
    if not m: print("sem símbolo -> fim"); sys.exit(1)
    s=m.group(1); lib=which(s)
    if s in syms: print("loop em",s); sys.exit(1)
    ver=None
    mv=re.search(r"version [`'](\w+)['`] not found", out)
    syms[s]=(lib,ver); build()
    print(" +",s,"->",lib)
print("limite"); sys.exit(1)
