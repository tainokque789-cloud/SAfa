"""subtitles.py — Layout de legenda palavra por palavra (módulo v2).

Garante espaço real entre palavras: cada palavra é medida individualmente
(normal e com pop), linhas montadas por largura máxima com `gap` explícito
(largura do espaço + tracking), no máximo 2 linhas. Nenhuma concatenação
sem espaço é possível por construção (tokens separados por " ").
Cada palavra retornada carrega `gi` = índice global no segmento (p/ pop/tempo).
"""

def layout_caption(tokens, active_idx, width_of, max_w, gap, max_words=4):
    """tokens: lista[str]; active_idx: índice global da palavra ativa (ou None);
    width_of(token, pop) -> largura px; retorna lista de linhas,
    cada linha = {"words": [{token, x, w, active, gi}], "width": total}."""
    n = len(tokens)
    if n == 0:
        return []
    anchor = active_idx if active_idx is not None else n - 1
    for size in (max_words, 3, 2):
        start = max(0, min(anchor // size * size, max(0, n - size)))
        chunk = tokens[start:start + size]
        act_local = (anchor - start) if (anchor is not None and start <= anchor < start + size) else None
        lines = _wrap(chunk, act_local, width_of, max_w, gap)
        if len(lines) <= 2 and all(ln["width"] <= max_w + 1 for ln in lines):
            out = []
            for ln in lines:
                x = 0.0
                row = []
                for wd in ln["words"]:
                    row.append({"token": wd["token"], "x": x, "w": wd["w"],
                                "active": wd["active"], "gi": start + wd["idx"]})
                    x += wd["w"] + gap
                out.append({"words": row, "width": (x - gap) if row else 0.0})
            return out
    # fallback: uma palavra por linha (máx 2 últimas)
    anchor = max(0, min(anchor, n - 1))
    t = tokens[anchor]
    w = width_of(t, True)
    return [{"words": [{"token": t, "x": 0.0, "w": w, "active": True, "gi": anchor}], "width": w}]

def _wrap(chunk, act_local, width_of, max_w, gap):
    lines = []
    cur = {"words": [], "width": 0.0}
    for i, tok in enumerate(chunk):
        pop = (i == act_local)
        w = width_of(tok, pop)
        add = w if not cur["words"] else cur["width"] + gap + w
        if cur["words"] and add > max_w:
            lines.append(cur)
            cur = {"words": [{"token": tok, "w": w, "active": pop, "idx": i}], "width": w}
        else:
            cur["words"].append({"token": tok, "w": w, "active": pop, "idx": i})
            cur["width"] = add
    if cur["words"]:
        lines.append(cur)
    return lines
