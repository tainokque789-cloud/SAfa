#!/usr/bin/env python3
"""Patch 6 (QA visual rodada 2):
- engine: estrela menor/fraca no chao (modo 1), maior no ceu (modo 4), cor dourada
  menos estourada; ascensao deriva para longe da camera (fica no quadro).
- script_main: cameras S4 (perfil, longe da estrela gigante) e S7 recalculadas.
- scenes_gen: camera alternativa = recuo 30% + deslocamento lateral (sem
  girar p/ dentro das casas nem colar no rosto)."""
import sys
E = "/home/user/SAfa/studio_3d/src_cpp/engine.cpp"
S = "/home/user/SAfa/studio_3d/src_py/script_main.py"
G = "/home/user/SAfa/studio_3d/src_py/scenes_gen.py"
e = open(E).read(); s = open(S).read(); g = open(G).read()

def rep(txt, old, new, nome):
    n = txt.count(old)
    if n != 1:
        print(f"FALHOU [{nome}]: ocorrencias={n}"); sys.exit(1)
    print(f"OK [{nome}]")
    return txt.replace(old, new)

# --- engine ---
e = rep(e, "        case 1: sp=charPos+fwd*0.95f; sp.y+=0.5f+0.09f*sinf(t*3.0f); bright=0.55f*pulse; show=true; break;",
           "        case 1: sp=charPos+fwd*0.95f; sp.y+=0.42f+0.07f*sinf(t*3.0f); bright=0.38f*pulse; show=true; break;", "star modo1 disco")
e = rep(e, "          float ang=t*2.2f, rr=0.9f+2.2f*ph;\n          sp={charPos.x+fwd.x*0.9f+cosf(ang)*rr, lerpf(0.7f,13.f,e), charPos.z+fwd.z*0.9f+sinf(ang)*rr};",
           "          float ang=t*2.2f, rr=0.7f+1.1f*ph;\n          sp={charPos.x+fwd.x*0.9f+cosf(ang)*rr + 3.0f*ph, lerpf(0.7f,13.f,e), charPos.z+fwd.z*0.9f+sinf(ang)*rr - 7.0f*ph};", "ascent drift")
e = rep(e, "        MATS[M_STAR].emissive=Vec3{1.0f,0.72f,0.28f}*bright*2.2f;\n        addStar(soup,sp,0.26f,t*2.6f);",
           "        MATS[M_STAR].emissive=Vec3{1.0f,0.70f,0.26f}*bright*1.35f;\n        float sscale=(sc->starMode==1)?0.17f:(sc->starMode==4?0.34f:0.26f);\n        addStar(soup,sp,sscale,t*2.6f);", "star escala/cor")

# --- script_main ---
s = rep(s, "camP0=(7.6, 2.4, -1.4), camT0=(4.7, 1.2, 2.9),\n        camP1=(9.2, 2.8, -0.1), camT1=(6.2, 1.2, 3.9),",
           "camP0=(8.6, 2.6, -2.2), camT0=(3.6, 1.1, 2.3),\n        camP1=(10.2, 3.0, -0.6), camT1=(5.9, 1.1, 3.8),", "S4 cam2")
s = rep(s, "camP0=(4.2, 2.0, 7.2), camT0=(6.0, 1.8, 3.8),\n        camP1=(3.4, 2.6, 8.6), camT1=(6.8, 6.5, 2.2),",
           "camP0=(3.6, 2.1, 8.4), camT0=(6.2, 1.7, 3.9),\n        camP1=(3.0, 2.5, 9.2), camT1=(7.0, 4.8, 2.6),", "S7 cam2")

# --- scenes_gen: nova camera alternativa ---
old_fn = """def alt_cam_pos(camP, char_xz, sign, dy):
    vx, vz = camP[0] - char_xz[0], camP[2] - char_xz[1]
    rx, rz = rotY_xz((vx, vz), sign * 0.62)
    px, pz = char_xz[0] + rx, char_xz[1] + rz
    py = max(1.35, camP[1] + dy)
    r = np.hypot(px, pz)
    if r > 11.0:
        px *= 11.0 / r; pz *= 11.0 / r
    return (round(float(px), 3), round(float(py), 3), round(float(pz), 3))"""
new_fn = """def alt_cam_pos(camP, camT, sign, dy):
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
    return (round(float(ax), 3), round(float(ay), 3), round(float(az), 3))"""
g = rep(g, old_fn, new_fn, "alt_cam_pos nova")
g = rep(g, "camP0=alt_cam_pos(cam_at(0.5), char_at(0.5), sign, dy), camT0=tgt_at(0.5),",
           "camP0=alt_cam_pos(cam_at(0.5), tgt_at(0.5), sign, dy), camT0=tgt_at(0.5),", "alt call0")
g = rep(g, "camP1=alt_cam_pos(cam_at(1.0), char_at(1.0), -sign, dy * 0.5), camT1=L[\"camT1\"],",
           "camP1=alt_cam_pos(cam_at(1.0), L[\"camT1\"], -sign, dy * 0.5), camT1=L[\"camT1\"],", "alt call1")
g = rep(g, "    dy = 0.65 if i % 2 == 0 else -0.45",
           "    dy = 0.5 if i % 2 == 0 else -0.35", "alt dy")

open(E, "w").write(e); open(S, "w").write(s); open(G, "w").write(g)
print("patch6 completo")
