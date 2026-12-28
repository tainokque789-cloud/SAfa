# Mini-filme vertical "O capacete salvou" (TikTok 9:16)

Entrega principal: [`projeto_tiktok_3d/entrega/final_10s.mp4`](projeto_tiktok_3d/entrega/final_10s.mp4)
— 1080x1920, 24 fps, 240 quadros, 10,000 s, H.264 + AAC 48 kHz, loop contínuo.

- Contrato: `projeto_tiktok_3d/spec.md`
- Auditoria (5 itens, APROVADO): `projeto_tiktok_3d/audit_report.txt`
- Contact sheet 3x4: `projeto_tiktok_3d/contact_sheet.jpg`
- Cadeia de instalação A→B→C→D: `projeto_tiktok_3d/fallback_log.txt`
- Site/player: `projeto_tiktok_3d/site/` (rodar `python site/server.py`, porta 8000)
- Diário e regras aprendidas: `projeto_tiktok_3d/progress.md`, `learned-rules.md`

Render 100% CPU (sem GPU, sem Blender): renderizador procedural próprio em
numpy/Pillow — projeção perspectiva, malha sombreada, volumetria por integração
de raio e reflexo especular em asfalto molhado.
