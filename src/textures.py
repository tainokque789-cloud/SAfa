"""textures.py — Texturas procedurais (módulo v2).

- sidewalk_array(): pedra portuguesa paulistana "Mar Largo" (ondas) 1024² tileável:
  pedras ~32px com jitter tonal por pedra, faixas de onda basalto/calcário/cinza,
  rejunte escuro fino. Periódica nos dois eixos (repete sem emenda visível).
- facade_array(): concreto bege envelhecido 1024²: ruído fractal multi-octava,
  escorridos verticais de chuva sob as fileiras de janelas, bandas de andar sutis,
  speckles. (Janelas em si são 3D por cima; aqui só o fundo manchado.)
Retornam np.uint8 (H,W,3) RGB (linhas = v de cima p/ baixo).
"""
import numpy as np

def _hash2(ix, iy):
    """Hash determinístico -> [0,1) por célula inteira."""
    n = (ix * 374761393 + iy * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0

def _value_noise(rng, cells, shape):
    """Ruído de valor com wrap periódico (cells x cells) upsampling bilinear via índices."""
    H, W = shape
    grid = rng.random((cells, cells)).astype(np.float32)
    gy = (np.arange(H)[:, None] / H * cells) % cells
    gx = (np.arange(W)[None, :] / W * cells) % cells
    y0 = np.floor(gy).astype(int); x0 = np.floor(gx).astype(int)
    y1 = (y0 + 1) % cells; x1 = (x0 + 1) % cells
    fy = gy - y0; fx = gx - x0
    top = grid[y0, x0] * (1 - fx) + grid[y0, x1] * fx
    bot = grid[y1, x0] * (1 - fx) + grid[y1, x1] * fx
    return (top * (1 - fy) + bot * fy).astype(np.float32)

def sidewalk_array(size=1024, cell=16):
    """Pedra portuguesa paulistana: ondas senoidais periódicas com pedras ~size/64 por tile.
    O rejunte é TORCIDO pelo campo da onda (linhas onduladas, nunca grade reta de xadrez)."""
    H = W = size
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    phase = (3.0 * (yy / H)
             + 0.30 * np.sin(2 * np.pi * 2 * xx / W)
             + 0.16 * np.sin(2 * np.pi * (xx + 2 * yy) / W)
             + 0.10 * np.sin(2 * np.pi * (2 * xx - yy) / W))
    wave = np.sin(2 * np.pi * phase)                       # -1..1
    # torção orgânica: coordenadas das pedras seguem a onda (rejunte ondulado)
    wxp = xx + 13.0 * np.sin(2 * np.pi * phase + 0.6) + 4.0 * np.sin(2 * np.pi * 3 * yy / H)
    wyp = yy + 5.0 * np.sin(2 * np.pi * 2 * xx / W + 1.1)
    cx = np.floor(wxp / cell).astype(np.int64) % 1024
    cy = np.floor(wyp / cell).astype(np.int64) % 1024
    jit = _hash2(cx, cy).astype(np.float32)
    return _sidewalk_finish(wave, jit, wxp, wyp, cell, size)

def _sidewalk_finish(wave, jit, xx, yy, cell, size):
    H, W = wave.shape
    dark_m = wave > 0.25
    lite_m = wave < -0.25
    gray_m = ~(dark_m | lite_m)
    base = np.zeros((H, W, 3), dtype=np.float32)
    base[lite_m] = (202, 195, 181)      # calcário claro
    base[gray_m] = (136, 131, 121)      # cinza
    base[dark_m] = (74, 72, 78)         # basalto (contraste suave, sem xadrez preto/branco)
    warm = (jit > 0.80) & lite_m
    base[warm] = (212, 199, 176)        # pedras bege quente esparsas
    f1 = jit * 0.26 - 0.13
    base *= (1.0 + f1[:, :, None])
    rng = np.random.default_rng(3)
    base *= (0.94 + 0.12 * rng.random((H, W, 1)).astype(np.float32))
    # rejunte fino acompanhando a torção (xx/yy já torcidos)
    bx = np.mod(xx, cell); by = np.mod(yy, cell)
    grout = (bx < 1.6) | (by < 1.6) | (bx > cell - 1.6) | (by > cell - 1.6)
    base[grout] = (96, 92, 84)
    wear = _value_noise(rng, 12, (H, W))
    base *= (0.90 + 0.20 * wear[:, :, None])
    return np.clip(base, 0, 255).astype(np.uint8)

def facade_array(size=1024):
    rng = np.random.default_rng(23)
    H = W = size
    base_col = np.array([199, 179, 144], dtype=np.float32)
    img = np.ones((H, W, 3), dtype=np.float32) * base_col
    # ruído fractal
    for cells, amp in ((4, 0.16), (9, 0.11), (23, 0.07), (57, 0.045), (140, 0.025)):
        n = _value_noise(rng, cells, (H, W))
        img *= (1 - amp + 2 * amp * n[:, :, None])
    # bandas de andar sutis (12 andares em 36m -> textura cobre 36m de altura)
    rows = np.arange(H)
    band = 0.965 + 0.035 * np.sin(2 * np.pi * rows / (H / 12.0))
    img *= band[:, None, None]
    # escorridos de chuva sob fileiras de janelas: 12 fileiras x 10 baias (textura cobre 47m x 36m)
    f = img.copy()
    for r_i in range(12):
        wy = int((r_i + 0.72) * H / 12.0)  # logo abaixo da janela (v de cima)
        for b_i in range(20):
            wx = int((b_i + 0.5) * W / 20.0)
            length = int(50 + rng.random() * 130)
            width = int(8 + rng.random() * 12)
            x0 = max(0, wx - width // 2); x1 = min(W, wx + width // 2)
            y1 = min(H, wy + length)
            if y1 <= wy: continue
            grad = np.linspace(0.34, 0.0, y1 - wy, dtype=np.float32)[:, None, None]
            fall = (1 - np.abs(np.linspace(-1, 1, x1 - x0))[None, :, None] * 0.55)
            f[wy:y1, x0:x1] *= (1 - grad * fall * (0.55 + 0.45 * rng.random()))
    img = f
    # manchas escuras grandes de umidade no térreo
    for _ in range(26):
        cx, cy = int(rng.random() * W), int(H * (0.55 + rng.random() * 0.45))
        r = int(24 + rng.random() * 70)
        y0, y1 = max(0, cy - r), min(H, cy + r); x0, x1 = max(0, cx - r), min(W, cx + r)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        m = ((xx - cx) ** 2 + (yy - cy) ** 2) < r * r
        sub = img[y0:y1, x0:x1]
        sub[m] *= 0.86
        img[y0:y1, x0:x1] = sub
    # speckle fino
    img *= (0.96 + 0.08 * rng.random((H, W, 1)).astype(np.float32))
    return np.clip(img, 0, 255).astype(np.uint8)
