# O Túnel — mini-filme vertical 9:16 (20 s, loop)

Entrega: `O_Tunel_1080x1920_30fps.mp4` (1080×1920, 30 fps, 600 quadros, H.264 + AAC 48 kHz estéreo).

**Leia antes de mexer:** [`SKILL.md`](SKILL.md) — regras verificáveis (deformação CPU × render,
bloqueio anti-atalho procedural, travas anti-regressão, folha de contatos obrigatória).
Lições e réguas: [`memory-bank/`](memory-bank/). Relatório técnico: [`RELATORIO.md`](RELATORIO.md).

Personagem: malha pronta **Soldier/Vanguard** (Mixamo, via three.js examples — CC-BY), 49 ossos,
7.325 vértices, deformada em CPU no `bpy` (`film/pronto_bake.py`) e desenhada pelo rasterizador
do repositório (`film/pronto.py`).
