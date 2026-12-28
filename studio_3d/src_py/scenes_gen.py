# -*- coding: utf-8 -*-
"""Gera scenes.txt (config do motor C++) + work/captions.json a partir da
timeline real da narracao. Cada fala vira 2 subcenas com CORTE de camera no
meio (respeita o ritmo de corte 1,5-3,5 s); caminho do personagem e fase da
estrela sao fatiados para nao reiniciar na emenda."""
import os, sys, json
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from script_main import LINES

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "..", "work")

with open(os.path.join(WORK, "timeline.json"), encoding="utf-8") as f:
    TL = json.load(f)
starts = [x["start"] for x in TL["lines"]]
ends = [x["end"] for x in TL["lines"]]
total = TL["total_main"]

def lerp(a, b, u): return tuple(a[i] + (b[i] - a[i]) * u for i in range(len(a)))
def rotY_xz(v, a):
    x, z = v; c, s = np.cos(a), np.sin(a)
    return (c * x + s * z, -s * x + c * z)

def alt_cam_pos(camP, camT, sign, dy):
    # recua 30% ao longo do eixo de visao + desloca 1,6 u lateralmente + dy de altura
    vx, vz = camP[0] - camT[0], camP[2] - camT[2]
    L = np.hypot(vx, vz) or 1.0
    ux, uz = vx / L, vz / L
    px, pz = -uz * sign, ux * sign
    ax = camP[0] + ux * L * 0.30 + px * 1.6
    az = camP[2] + uz * L * 0.30 + pz * 1.6
    ay = max(1.35, camP[1] + dy)
    r = np.hypot(ax, az)
    if r > 11.0:
        ax *= 11.0 / r; az *= 11.0 / r
    return (round(float(ax), 3), round(float(ay), 3), round(float(az), 3))

rows = []
captions = []
scene_table = []
for i, L in enumerate(LINES):
    s = starts[i]
    e = ends[i] + TL["gap"] if i < len(LINES) - 1 else total
    mid = s + (e - s) * 0.52
    cut_frac = 0.52
    char_at = lambda u: lerp(L["charP0"], L["charP1"], u)
    cam_at = lambda u: lerp(L["camP0"], L["camP1"], u)
    tgt_at = lambda u: lerp(L["camT0"], L["camT1"], u)
    sign = 1 if i % 2 == 0 else -1
    dy = 0.5 if i % 2 == 0 else -0.35
    # subcena A: camera principal (0 -> 0.55)
    rows.append(dict(t0=s, t1=mid, sky=L["sky"],
                     camP0=L["camP0"], camT0=L["camT0"],
                     camP1=cam_at(0.55), camT1=tgt_at(0.55),
                     charMode=L["charMode"],
                     charP0=L["charP0"], charP1=char_at(cut_frac),
                     yaw0=L["yaw0"], yaw1=L["yaw0"] + (L["yaw1"] - L["yaw0"]) * cut_frac,
                     starMode=L["starMode"], starPh0=0.0, starPh1=cut_frac))
    # subcena B: camera alternativa derivada (corte), caminho fatiado (0.52 -> 1)
    rows.append(dict(t0=mid, t1=e, sky=L["sky"],
                     camP0=alt_cam_pos(cam_at(0.5), tgt_at(0.5), sign, dy), camT0=tgt_at(0.5),
                     camP1=alt_cam_pos(cam_at(1.0), L["camT1"], -sign, dy * 0.5), camT1=L["camT1"],
                     charMode=L["charMode"],
                     charP0=char_at(cut_frac), charP1=L["charP1"],
                     yaw0=L["yaw0"] + (L["yaw1"] - L["yaw0"]) * cut_frac, yaw1=L["yaw1"],
                     starMode=L["starMode"], starPh0=cut_frac, starPh1=1.0))
    captions.append(dict(index=i, text=L["text"], t_in=round(s + 0.02, 3),
                         t_out=round(e - 0.14, 3)))
    scene_table.append(dict(line=i, start=round(s, 2), end=round(e, 2),
                            sky=L["sky"], charMode=L["charMode"], starMode=L["starMode"],
                            text=L["text"]))

def fmt(v):
    return " ".join(f"{x:.3f}" for x in v)

out_path = os.path.join(WORK, "scenes.txt")
with open(out_path, "w", encoding="utf-8") as f:
    f.write("# cenas geradas por scenes_gen.py a partir da timeline real da narracao\n")
    f.write("# formato: scene t0 t1 sky camP0 camT0 camP1 camT1 charMode charP0(x,z,yaw) charP1(x,z,yaw) starMode starPh0 starPh1\n")
    for r in rows:
        f.write("scene {:.3f} {:.3f} {} {} {} {} {} {} {:.3f} {:.3f} {:.3f} {:.3f} {:.3f} {:.3f} {} {:.2f} {:.2f}\n".format(
            r["t0"], r["t1"], r["sky"],
            fmt(r["camP0"]), fmt(r["camT0"]), fmt(r["camP1"]), fmt(r["camT1"]),
            r["charMode"],
            r["charP0"][0], r["charP0"][1], r["yaw0"],
            r["charP1"][0], r["charP1"][1], r["yaw1"],
            r["starMode"], r["starPh0"], r["starPh1"]))

with open(os.path.join(WORK, "captions.json"), "w", encoding="utf-8") as f:
    json.dump(captions, f, ensure_ascii=False, indent=2)
with open(os.path.join(WORK, "scene_table.json"), "w", encoding="utf-8") as f:
    json.dump(scene_table, f, ensure_ascii=False, indent=2)

print(f"[scenes] {len(rows)} subcenas -> {out_path} (total {total:.2f}s)")
for r in scene_table:
    print(f"  fala {r['line']}: {r['start']:5.2f}s-{r['end']:5.2f}s ceu={r['sky']} char={r['charMode']} estrela={r['starMode']} :: {r['text'][:58]}")
cuts = np.diff([r["t0"] for r in rows] + [rows[-1]["t1"]])
print(f"[scenes] cortes a cada {cuts.min():.2f}-{cuts.max():.2f}s (alvo 1,5-3,5s)")
