# Learned Rules

## Ambientais
- LR-001: Sandbox sem ffmpeg/PIL/numpy no PATH → usar `.venv` + `imageio-ffmpeg`; ffprobe não existe: sondagem via `ffmpeg -i`.
- LR-002: `pip install --user` falha (PEP 668) → sempre `python3 -m venv .venv`.
- LR-005: **Nunca editar o mesmo arquivo em chamadas paralelas** — snapshots se sobrescrevem e patches somem silenciosamente (aconteceu na Rodada 1/2 do renderer; patches devem ser sequenciais/atômicos com assert).

## Código 3D (erros reais encontrados pelo Crítico)
- LR-006: Câmera em −Z olhando p/ +Z: `right = up × fwd` (não `fwd × up`, que espelha a cena inteira em X). Sintoma: personagens/jarro trocados de lado.
- LR-007: Em módulos por cena, **t local (0–6s) ≠ t global (0–24s)**: limiares de animação da cena 2 (queda da bola) e 3 (riso) estavam em tempo global e nunca disparavam. Sempre converter (global = cena×6 + local).
- LR-008: Ordem de pintura do painter's algorithm importa: fosso/lava DEPOIS do chão/tapete; sombras de contacto sempre na altura do apoio (jarro suspenso não ganha sombra flutuante).
- LR-009: Alinhar sprite 3D pela projeção do centro + altura em px; qualquer offset somado (ex.: `+h*0.30`) separa o sprite dos props calculados no mundo (dragões flutuando sobre a boca).

## FFmpeg
- LR-010: Concat demuxer com PNGs gera vídeo de 1s (duração default por imagem) — usar demuxer `image2`: `-framerate 30 -i work/frames/frame_%04d.png`. Caminhos no concat.txt são relativos ao arquivo da lista (usar absolutos se insistir nele).
- LR-011: Hold "respirando" de >1s com tudo parado é flagrado por `freezedetect=n=-55dB:d=1` — manter micro-movimento (push-in, prop rolando, braço relaxando) mesmo em beats parados.

## Herdadas (constitution)
- LR-003: Voz robótica/metálica ou procedural NUNCA é PASS de narração; declarar FALHA e carregar a informação nas legendas.
- LR-004: Patch que derrube nota ≥8 → reverter na hora e anotar aqui com cena/nota antes/depois. (Na rodada atual: nenhuma reversão necessária; 3 rodadas visuais + 1 anti-freeze, todas sem regressão ≥8.)
