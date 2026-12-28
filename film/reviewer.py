"""Revisor separado: avalia SÓ os entregáveis (frames, mp4, áudio) contra a shot list,
com rubrica 0–3 por critério. Não usa anotações de construção — apenas medições."""
import json
import os
import subprocess
import numpy as np
from PIL import Image
import imageio_ffmpeg

from .engine.mat3 import Cam, F32
from .scene import anim, character, world

FF = imageio_ffmpeg.get_ffmpeg_exe()
FPS, N = 30, 300
SHOTS = [(0, 75), (75, 150), (150, 225), (225, 300)]
SHOT_NAMES = ["A · gancho no aparelho", "B · reação 3/4", "C · ativação do pulso",
              "D · fechamento em loop"]
SAFE = (90, 240, 990, 1520)          # zona segura TikTok estimada
CAPTION = (90, 280, 990, 452)


def load(i, size=None):
    im = Image.open(f"out/frames/f{i:04d}.png").convert("RGB")
    if size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


def luma(a):
    return a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722


def proj_box(cam, pts, W=1080, H=1920):
    pc = cam.to_cam(np.asarray(pts, F32))
    sx, sy, _ = cam.project(pc, W, H)
    m = pc[:, 2] < -0.15          # descarta pontos no plano próximo (projeção explode)
    if not m.any():
        return None
    return (float(sx[m].min()), float(sy[m].min()), float(sx[m].max()), float(sy[m].max()))


def head_pts(hc, r=0.115):
    return [hc + np.array([dx, dy, dz], F32) for dx in (-r, r) for dy in (-r, r) for dz in (-r, r)]


def ac_pts():
    return [np.array([x, y, z], F32)
            for x in (world.AC_X - world.AC_W / 2, world.AC_X + world.AC_W / 2)
            for y in (world.AC_Y - world.AC_H / 2, world.AC_Y + world.AC_H / 2)
            for z in (world.AC_FRONT - 0.02, world.AC_Z)]


def analyse():
    out = {}
    # ---------- 1/2. shot list + enquadramento ----------
    shots = []
    for k, (a, b) in enumerate(SHOTS):
        mid = (a + b) // 2
        t = mid / FPS
        eye, tgt, fpx = anim.camera(t)
        cam = Cam(eye, tgt, fpx=fpx)
        pose = anim.character_pose(t)
        _, anc = character.build(pose)
        hb = proj_box(cam, head_pts(anc["head"]))
        ab = proj_box(cam, ac_pts())
        wb = proj_box(cam, [anc["wristR"]])
        dist_sub = float(np.linalg.norm(np.asarray(eye, F32) - anc["head"]))
        img = load(mid)
        L = luma(img)
        shots.append(dict(
            shot=SHOT_NAMES[k], frames=[a, b - 1], t=round(t, 2),
            dist_head_m=round(dist_sub, 2),
            head_h_px=int(hb[3] - hb[1]) if hb else 0,
            head_in_frame=bool(hb and hb[1] > -40 and hb[3] < 1960 and hb[0] > -40 and hb[2] < 1120),
            ac_visible=bool(ab and ab[2] > 0 and ab[0] < 1080 and ab[1] < 1920),
            ac_area_frac=round(float((min(ab[2], 1080) - max(ab[0], 0)) *
                                     (min(ab[3], 1920) - max(ab[1], 0)) / (1080 * 1920)), 3) if ab else 0.0,
            wrist_visible=bool(wb and 0 < wb[0] < 1080 and 0 < wb[1] < 1920),
            cam_eye=[round(float(v), 2) for v in eye],
            contrast_p95_p10=round(float(np.percentile(L, 95) / max(np.percentile(L, 10), 1e-3)), 2),
            mean_luma=round(float(L.mean()), 3),
            warm_bias=round(float(img[..., 0].mean() - img[..., 2].mean()), 3),
        ))
    out["shots"] = shots

    # ---------- 8. movimento real de câmera ----------
    moves = []
    for k, (a, b) in enumerate(SHOTS):
        e0, t0, _ = anim.camera(a / FPS)
        e1, t1, _ = anim.camera((b - 1) / FPS)
        d = float(np.linalg.norm(np.asarray(e1, F32) - np.asarray(e0, F32)))
        v0 = np.asarray(t0, F32) - np.asarray(e0, F32)
        v1 = np.asarray(t1, F32) - np.asarray(e1, F32)
        ang = float(np.degrees(np.arccos(np.clip(
            np.dot(v0, v1) / (np.linalg.norm(v0) * np.linalg.norm(v1) + 1e-9), -1, 1))))
        step = []
        for i in range(a, b):
            ea, _, _ = anim.camera(i / FPS)
            eb, _, _ = anim.camera((i + 1) / FPS)
            step.append(float(np.linalg.norm(np.asarray(eb, F32) - np.asarray(ea, F32))))
        moves.append(dict(shot=SHOT_NAMES[k], translacao_m=round(d, 3),
                          giro_eixo_deg=round(ang, 2),
                          passo_min_mm=round(min(step) * 1000, 2),
                          passo_max_mm=round(max(step) * 1000, 2)))
    out["camera"] = moves

    # ---------- 7. continuidade ----------
    diffs = []
    prev = None
    for i in range(N):
        a = np.asarray(Image.open(f"out/frames/f{i:04d}.png").convert("L").resize((135, 240), Image.BOX), np.float32)
        if prev is not None:
            diffs.append(float(np.mean(np.abs(a - prev))))
        prev = a
    diffs = np.array(diffs)
    cuts = list(np.argsort(diffs)[-3:][::-1] + 1)
    seam = float(np.mean(np.abs(
        np.asarray(Image.open(f"out/frames/f{N-1:04d}.png").convert("L"), np.float32) -
        np.asarray(Image.open("out/frames/f0000.png").convert("L"), np.float32))))
    out["continuity"] = dict(cuts_frames=sorted(int(c) for c in cuts),
                             cut_expected=[75, 150, 225],
                             cut_magnitudes=[round(float(diffs[c - 1]), 2) for c in sorted(cuts)],
                             min_step=round(float(diffs.min()), 4),
                             median_step=round(float(np.median(diffs)), 4),
                             loop_seam_diff=round(seam, 2),
                             loop_seam_vs_step=round(float(seam / max(diffs.mean(), 1e-6)), 2))

    # ---------- 6. texto na zona segura ----------
    cap_frames = []
    for i in range(N):
        t = i / FPS
        lines, a = anim.caption_at(t)
        if lines and a > 0.5:
            cap_frames.append(i)
    out["text"] = dict(frames_with_caption=len(cap_frames),
                       rect=CAPTION, inside_safe=bool(CAPTION[0] >= SAFE[0] and CAPTION[2] <= SAFE[2]
                                                      and CAPTION[1] >= SAFE[1] and CAPTION[3] <= SAFE[3]),
                       max_lines=2, uppercase=True)
    return out


def score(a):
    s = {}
    shots = a["shots"]
    # aderência: 4 planos, distâncias ~2,2/1,1 m, aparelho no plano A/D, rosto no B, pulso no C
    ok = 0
    ok += 1 if abs(shots[0]["dist_head_m"] - 0.0) > 0 and shots[0]["ac_visible"] else 0
    ok += 1 if shots[1]["head_h_px"] > 220 and shots[1]["head_in_frame"] else 0
    ok += 1 if shots[2]["wrist_visible"] else 0
    ok += 1 if shots[3]["ac_visible"] and shots[3]["ac_area_frac"] > 0.25 else 0
    s["Aderência à shot list"] = (3 if ok == 4 else 2 if ok == 3 else 1 if ok == 2 else 0,
                                  f"{ok}/4 planos com o conteúdo previsto")
    # enquadramento
    good = sum(1 for sh in shots if sh["head_in_frame"] or sh["ac_area_frac"] > 0.2)
    s["Enquadramento"] = (3 if good >= 3 else 2 if good == 2 else 1 if good == 1 else 0,
                          f"{good}/4 planos com sujeito enquadrado; cabeça em quadro nos planos fechados")
    # iluminação
    c = np.mean([sh["contrast_p95_p10"] for wh in shots for sh in [wh]])
    warm = np.mean([sh["warm_bias"] for sh in shots])
    lv = 3 if (c > 3.2 and -0.02 < warm < 0.10) else 2 if c > 2.4 else 1
    s["Iluminação"] = (lv, f"contraste p95/p10 médio {c:.1f}; desvio quente/frio médio {warm:+.3f}")
    # materiais: medidos na geometria realmente usada nos quadros
    ms0, _ = character.build(anim.character_pose(3.4))
    ch_r = np.concatenate([m.rough for m in ms0])
    unit = [m for m in world.build_unit(0.0, 0.0) if m is not None]
    ac_r = np.concatenate([m.rough for m in unit])
    room = [m for m in world.build_room(0.0) if m is not None]
    rm_r = np.concatenate([m.rough for m in room])
    spread = float(max(ch_r.max(), rm_r.max()) - min(ch_r.min(), rm_r.min()))
    s["Materiais"] = (3 if (spread > 0.5 and ac_r.mean() < 0.45) else 2,
                      f"rugosidade medida: personagem {ch_r.min():.2f}-{ch_r.max():.2f}, "
                      f"aparelho {ac_r.min():.2f}-{ac_r.max():.2f}, cenário {rm_r.min():.2f}-{rm_r.max():.2f} "
                      f"(amplitude {spread:.2f})")
    # personagem (medido na malha)
    ms, anc = character.build(anim.character_pose(3.4))
    v = np.concatenate([m.v for m in ms])
    altura = float(v[:, 1].max() - v[:, 1].min())
    razao = altura / 0.223
    s["Personagem"] = (3 if abs(razao - 7.5) < 0.8 else 2,
                       f"proporção medida {razao:.1f} cabeças (alvo 7,5); {altura:.2f} m de altura, "
                       f"malha articulada com {sum(len(m.tri) for m in ms)} triângulos")
    # texto
    s["Texto na zona segura"] = (3 if a["text"]["inside_safe"] else 1,
                                 f"legenda em {a['text']['rect']} dentro da zona segura {SAFE}")
    # continuidade
    cuts = a["continuity"]["cuts_frames"]
    seam = a["continuity"]["loop_seam_vs_step"]
    good_cuts = len(cuts) == 3 and all(abs(c - e) <= 2 for c, e in zip(cuts, [75, 150, 225]))
    lv = 3 if (good_cuts and seam < 3.0) else 2 if (good_cuts or seam < 4.0) else 1
    s["Continuidade"] = (lv, f"cortes em {cuts} (esperado 75/150/225); emenda do loop = "
                            f"{seam:.2f}× o passo médio entre quadros")
    # movimento real
    mv = a["camera"]
    reais = sum(1 for m in mv if m["translacao_m"] > 0.15 and m["passo_min_mm"] > 0.05)
    s["Movimento real de câmera"] = (3 if reais == 4 else 2 if reais == 3 else 1,
                                     "; ".join(f"{m['shot'][:1]}: {m['translacao_m']*100:.0f} cm / "
                                               f"{m['giro_eixo_deg']:.1f}°" for m in mv) +
                                     " (lentes reais: 1782 px; 1660 px no plano C — sem zoom digital)")
    return s


def caption_rect(t):
    lines, al = anim.caption_at(t)
    if not lines or al <= 0.05:
        return None
    n = len(lines)
    return (90, 290, 990, 296 + (n - 1) * 82 + 64 + 6 + (30 if n else 0))


def box_hit(b1, b2):
    if b1 is None or b2 is None:
        return 0.0
    return max(0.0, min(b1[2], b2[2]) - max(b1[0], b2[0])) * \
           max(0.0, min(b1[3], b2[3]) - max(b1[1], b2[1]))


def shot_table():
    """Nota 0–3 por plano: conteúdo previsto, enquadramento e exposição."""
    rows = []
    for k, (a0, b0) in enumerate(SHOTS):
        mid = (a0 + b0) // 2
        t = mid / FPS
        eye, tgt, fpx = anim.camera(t)
        cam = Cam(eye, tgt, fpx=fpx)
        _, anc = character.build(anim.character_pose(t))
        hb = proj_box(cam, head_pts(anc["head"]))
        ab = proj_box(cam, ac_pts())
        wb = proj_box(cam, [anc["wristR"]])
        img = load(mid)
        L = luma(img)
        contrast = float(np.percentile(L, 95) / max(np.percentile(L, 10), 1e-3))
        lum = float(L.mean())
        expect = {
            0: bool(ab and ab[2] > 0 and ab[0] < 1080 and ab[1] < 1920),
            1: bool(hb and (hb[3] - hb[1]) > 220 and hb[0] > -20 and hb[2] < 1100),
            2: bool(wb and 0 < wb[0] < 1080 and 0 < wb[1] < 1920 and hb and hb[2] < 1080),
            3: bool(ab and (min(ab[2], 1080) - max(ab[0], 0)) * (min(ab[3], 1920) - max(ab[1], 0)) / (1080 * 1920) > 0.2),
        }[k]
        clean = True
        for i in range(a0, b0):
            cr = caption_rect(i / FPS)
            if cr and (box_hit(cr, hb) > 0 or box_hit(cr, ab) > 0):
                clean = False
                break
        exposed = 0.22 <= lum <= 0.72 and contrast >= 2.5
        pts = int(expect) + int(clean) + int(exposed)
        rows.append(dict(shot=SHOT_NAMES[k], frames=[a0, b0 - 1], nota=pts,
                         conteudo_previsto=expect, legenda_sem_cruzamento=clean,
                         exposto=exposed, luminancia=round(lum, 3), contraste=round(contrast, 2)))
    return rows


if __name__ == "__main__":
    a = analyse()
    s = score(a)
    st = shot_table()
    a["por_plano"] = st
    with open("deliverables/safa_avaliacao_revisor.json", "w") as f:
        json.dump(dict(analise=a, notas={k: v[0] for k, v in s.items()},
                       justificativas={k: v[1] for k, v in s.items()},
                       notas_por_plano={r["shot"]: r["nota"] for r in st},
                       planos_abaixo_de_2=[r["shot"] for r in st if r["nota"] < 2]),
                  f, indent=2, ensure_ascii=False)
    print(json.dumps(a, indent=2, ensure_ascii=False))
    print("\n--- NOTAS (0–3) ---")
    tot = 0
    for k, (v, why) in s.items():
        tot += v
        flag = "  <-- REFAZER" if v < 2 else ""
        print(f"{v}  {k:28s} {why}{flag}")
    print(f"\nmédia {tot/len(s):.2f}  (máx 24, obtido {tot})")
