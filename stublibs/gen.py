import os, re, subprocess, sys
STUB="/home/user/SAfa/stublibs"
LIBS=["libGL.so.1","libXrender.so.1","libXfixes.so.3","libXi.so.6","libxkbcommon.so.0","libSM.so.6","libICE.so.6"]
syms={l:set() for l in LIBS}
def which(n):
    if n.startswith(("gl","glX","egl","EGL")): return "libGL.so.1"
    if n.startswith(("XRender","Xrender")): return "libXrender.so.1"
    if n.startswith("XFixes"): return "libXfixes.so.3"
    if n.startswith(("xkb","Xkb")): return "libxkbcommon.so.0"
    if n.startswith("Smc"): return "libSM.so.6"
    if n.startswith("Ice"): return "libICE.so.6"
    return "libXi.so.6"
def build():
    for l,ss in syms.items():
        c=f"/* stubs */\n"+"".join(f"void {s}(void){{}}\n" for s in sorted(ss))
        open(f"/tmp/{l}.c","w").write(c)
        subprocess.run(["gcc","-shared","-fPIC","-o",f"{STUB}/{l}",f"/tmp/{l}.c"],check=True)
env=dict(os.environ, LD_LIBRARY_PATH=STUB)
build()
for it in range(40):
    r=subprocess.run([sys.executable,"-c","import bpy; print('BPY_OK', bpy.app.version_string)"],
                     capture_output=True,text=True,env=env)
    out=r.stdout+r.stderr
    if "BPY_OK" in out:
        print("SUCESSO após", it, "iterações"); print([l for l in LIBS if syms[l]]); sys.exit(0)
    m=re.search(r"undefined symbol: (\w+)", out)
    if not m:
        print("PAROU sem símbolo:", out.strip()[-600:]); sys.exit(1)
    s=m.group(1); lib=which(s)
    if s in syms[lib]:
        print("loop em", s); sys.exit(1)
    syms[lib].add(s); build()
    print(" +", s, "->", lib)
print("limite de iterações"); sys.exit(1)
