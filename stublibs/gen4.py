import os, re, subprocess, sys, glob
STUB="/home/user/SAfa/stublibs"; BPY="/home/user/SAfa/.venv/lib/python3.11/site-packages/bpy"
LIBS=["libGL.so.1","libXrender.so.1","libXfixes.so.3","libXi.so.6","libxkbcommon.so.0","libSM.so.6","libICE.so.6"]
def which(n):
    if n.startswith(("gl","glX","egl","EGL")): return "libGL.so.1"
    if n.startswith(("XRender","Xrender")): return "libXrender.so.1"
    if n.startswith("XFixes"): return "libXfixes.so.3"
    if n.startswith(("xkb","Xkb")): return "libxkbcommon.so.0"
    if n.startswith("Smc"): return "libSM.so.6"
    if n.startswith("Ice"): return "libICE.so.6"
    return "libXi.so.6"
syms={}
for f in [f"{BPY}/__init__.so"]+glob.glob(f"{BPY}/lib/*.so"):
    for line in subprocess.run(["objdump","-TW",f],capture_output=True,text=True).stdout.splitlines():
        if "*UND*" not in line: continue
        m=re.search(r"\(([\w.]+)\)\s+(\S+)$", line)
        ver,name=(m.group(1),m.group(2)) if m else (None,line.split()[-1])
        if not name or name.startswith("__"): continue
        lib=which(name)
        if lib in LIBS: syms.setdefault(name,(lib,ver))
# TODOS retornam ponteiro não-nulo (1) -> evita NULL-deref no módulo GPU
for lib in LIBS:
    rows=[(n,v) for n,(l,v) in syms.items() if l==lib]
    def sig(n): return f"void* {n}(void){{return (void*)1;}}\n" if n.startswith("glX") else f"void {n}(void){{}}\n"
    c="".join(sig(n) for n,v in rows if not v)
    vers=set()
    for n,v in rows:
        if v:
            c+=f"void* {n}_v(void){{return (void*)1;}}\n__asm__(\".symver {n}_v,{n}@{v}\");\n"; vers.add(v)
    open(f"/tmp/{lib}.c","w").write(c or "/* vazio */\n")
    open(f"/tmp/{lib}.map","w").write("".join(f"{v} {{ }};\n" for v in vers))
    cmd=["gcc","-shared","-fPIC","-o",f"{STUB}/{lib}",f"/tmp/{lib}.c"]
    if vers: cmd.append(f"-Wl,--version-script=/tmp/{lib}.map")
    subprocess.run(cmd,check=True)
print("stubs regerados (retorno nao-nulo)")
