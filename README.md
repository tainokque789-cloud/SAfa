# Mini-filme vertical 9:16 — v1 e v2

## v2 (entrega atual): `projeto_v2/entrega/final_10s_v2.mp4`

1080x1920, 24 fps, 240 quadros, 10,000 s, H.264 + AAC, loop contínuo
(MAE 239→0 = 1,96; piso de quadros adjacentes 1,80). Render 100% CPU por
rasterizador próprio em numpy: G-buffer + PBR GGX + IBL com mips + SSR alongado
+ volumetria integrada por raio + ACES. 15.416 triângulos, 5 planos
(0–2,0 / 2,0–4,0 / 4,0–6,2 / 6,2–8,2 / 8,2–10,0 s).

- Auditoria: `projeto_v2/audit_v2.txt` — 10/10 critérios medidos **OK**
- Folha de contato: `projeto_v2/contact_sheet_v2.jpg`
- Orçamento de render: `projeto_v2/render_metrics.json` (2.347 ms/quadro,
  563 s projetados, 553 s medidos em 480×854 interno)
- Plano de cena: `projeto_v2/scene_plan.md` · diário: `projeto_v2/progress.md`
- Código: `projeto_v2/scripts/{v2_geom,v2_scene,v2_render,v2_audio,v2_finish}.py`

### Site

`projeto_tiktok_3d/site/` (rodar `python site/server.py`, porta 8000) serve **as duas
versões** com alternador no topo do player: a v2 vem por padrão
(`/v2/entrega/final_10s_v2.mp4`, montado por `MOUNTS` em `server.py`) e a v1 fica em
`/entrega/final_10s.mp4`. HTTP Range 206 validado para seek/loop.

## v1 (entrega histórica): `projeto_tiktok_3d/entrega/final_10s.mp4`

— 1080x1920, 24 fps, 240 quadros, 10,000 s, H.264 + AAC 48 kHz, loop contínuo.

- Contrato: `projeto_tiktok_3d/spec.md`
- Auditoria (5 itens, APROVADO): `projeto_tiktok_3d/audit_report.txt`
- Contact sheet 3x4: `projeto_tiktok_3d/contact_sheet.jpg`
- Cadeia de instalação A→B→C→D: `projeto_tiktok_3d/fallback_log.txt`
- Site/player: `projeto_tiktok_3d/site/` (rodar `python site/server.py`, porta 8000)
- Diário e regras aprendidas: `projeto_tiktok_3d/progress.md`, `learned-rules.md`

Render 100% CPU (sem GPU, sem Blender) nos dois casos.
