"""Renderiza um quadro completo: fundo em cache (baixa res), sombra, personagem,
esfera/trinca/faíscas e composição HDR."""
import numpy as np
from .core import Camera, upscale, box_blur, normalize
from .env import Env
from .char import Character
from .render import render_character, render_shadow, light_setup
from .fx import make_sphere, glass_shade, crack_ribbons, draw_crack, draw_radial_sprites, spark_pos
from .shots import state_at, pose_from_state, make_cam, SPHERE_R
from . import pronto as PR

USE_PRONTO = True   # personagem PRONTO (Soldier.glb) deformado em CPU pelo bpy
from .post import bloom_add, grade, draw_caption, aces

GRIDS = {}


def _grid(W, H):
    key = (W, H)
    if key not in GRIDS:
        xs = (np.arange(W, dtype=np.float32) + 0.5)[None, :].repeat(H, 0)
        ys = (np.arange(H, dtype=np.float32) + 0.5)[:, None].repeat(W, 1)
        GRIDS[key] = (xs, ys)
    return GRIDS[key]


class FrameRenderer:
    def __init__(self, W=1080, H=1920, env_scale=3, seed=5):
        self.W, self.H = W, H
        self.env_scale = env_scale
        self.ch = Character()
        self.env = Env()
        self.rng = np.random.default_rng(seed)
        self._prev_env = None

    # ------------------------------------------------------------------
    def env_layer(self, st, cam):
        W2, H2 = max(self.W // self.env_scale, 8), max(self.H // self.env_scale, 8)
        camL = make_cam(**st['cam'], W=W2, H=H2)
        e = self.env
        e.__dict__.update(st['env'])
        xs, ys = _grid(W2, H2)
        d = camL.ray(xs, ys).reshape(-1, 3)
        o = np.broadcast_to(camL.eye, (d.shape[0], 3)).astype(np.float64)
        col, dist = e.shade(o, d)
        col = col.reshape(H2, W2, 3).astype(np.float32)
        # redutor de ruído temporal (só na camada de fundo)
        if self._prev_env is not None and self._prev_env.shape == col.shape:
            col = col * 0.78 + self._prev_env * 0.22
        self._prev_env = col
        return col, dist.reshape(H2, W2)

    def reset_temporal(self):
        self._prev_env = None

    def render_hdr(self, st, cam=None, with_char=True, with_fx=True):
        W, H = self.W, self.H
        if cam is None:
            cam = make_cam(**st['cam'], W=W, H=H)
        bg, dist = self.env_layer(st, cam)
        bg = upscale(bg, W, H)
        pose = pose_from_state(st)
        if USE_PRONTO:
            f = st.get('f', 0)
            b = st['body']
            t = np.array(b['pos'], float)
            # cenas 1/4: câmera atrás -> de costas; cenas 2/3: câmera à frente -> de frente
            extra = 180.0   # gira o asset para a frente dele encarar a câmera em todas as cenas
            R = PR.rot_y(float(np.degrees(b['yaw'])) + extra)
            running = not (150 <= f < 450)
            clip = 'run' if running else 'idle'
            if running:
                idx = int(round(f * 1.45))          # taxa do ciclo usada no MP4 entregue
                if f >= 583:                        # trava do loop: converge ao ciclo do quadro 1
                    w = min(1.0, (f - 583) / 16.0)
                    w = w * w * (3 - 2 * w)
                    idx = int(round((1 - w) * f * 1.45 + w * 24.0))
            else:
                idx = int(round(f * 0.55))          # sway lento no parado
            if 300 <= f < 450:
                t = t + np.array([0.0, 0.50, 0.0])  # flutua 0,5 m (cena 3)
            p = dict(ch=PR.load(), idx=idx, R=R, t=t, clip=clip)
            st['pronto'] = p
            ch = p['ch']
            # CONTATO REAL: esfera na palma direita
            if st.get('sphere') is not None:
                Vd, _ = PR.deformed(ch, idx, R, t, clip=clip)
                m = (Vd[:, 1] > 0.72) & (Vd[:, 1] < 1.18) & (Vd[:, 0] > 0.12)
                if m.any():
                    hand = Vd[m][Vd[m][:, 0].argsort()[-40:]].mean(axis=0)
                    st['sphere'] = hand + np.array([0.0, 0.0, 0.05])
            # CONTATO REAL: borda do anel no dorso da mão esquerda
            if st['env'].get('ring', 0) > 0.05:
                Vd, _ = PR.deformed(ch, idx, R, t, clip=clip)
                ml = (Vd[:, 1] > 0.72) & (Vd[:, 1] < 1.25) & (Vd[:, 0] < -0.12)
                if ml.any():
                    hand = Vd[ml][Vd[ml][:, 0].argsort()[:40]].mean(axis=0)
                    r = float(st['env']['ring_r'])
                    cy = hand[1] - np.sqrt(max(r * r - hand[0] ** 2, 0.01))
                    st['env']['ring_cy'] = float(cy)
                    st['env']['ring_z'] = float(hand[2] + 0.06)
        # sombra projetada no chão (meia resolução + blur)
        if with_char:
            ld = normalize(np.array([-0.55, 0.78, -0.30]))
            hs, ws = H // 2, W // 2
            camS = make_cam(**st['cam'], W=ws, H=hs)
            if USE_PRONTO:
                p = st['pronto']
                sh = PR.render_shadow_pronto(p['ch'], p['idx'], p['R'], p['t'], camS, ws, hs, ld, clip=p['clip'])
            else:
                sh = render_shadow(self.ch, pose, camS, ws, hs, ld, spread=1.0)
            sh = box_blur(sh, 7, passes=2)
            sh = upscale(sh, W, H)
            bg = bg * (1.0 - np.clip(sh, 0, 1)[..., None] * 0.62)
            if USE_PRONTO:
                p = st['pronto']
                rgb, alpha, depth = PR.render(p['ch'], p['idx'], p['R'], p['t'], cam, W, H,
                                              self._lights(st), clip=p['clip'])
            else:
                rgb, alpha, depth = render_character(self.ch, pose, cam, W, H, self._lights(st))
            img = bg * (1 - alpha[..., None]) + rgb
        else:
            img = bg
            alpha, depth = None, None
        if with_fx:
            img = self.fx_layer(st, cam, img, depth)
        return img, alpha, depth

    def _lights(self, st):
        L = st['light']
        return light_setup(amber=L['amber'], top=L['top'], gold=L['gold'],
                           gold_pos=L['gold_pos'], flash=L['flash'],
                           fill=L['fill'], ambient=L['ambient'], ring=L.get('ring', 0.0))

    def fx_layer(self, st, cam, img, depth):
        W, H = self.W, self.H
        C = st.get('sphere')
        if C is not None:
            C = np.asarray(C, float)
            V, F, N = make_sphere(C, SPHERE_R, 26, 18)
            frost = 0.62
            glow = 0.10 + 2.4 * st.get('crack', 0.0)
            rgb, a, d = _mesh_over(cam, V, N, F, W, H, glass_shade(0.62, glow), depth)
            img = img * (1 - a[..., None] * 0.92) + rgb
            depth = np.minimum(depth, d) if depth is not None else d
            if st.get('crack', 0) > 0.01:
                rib = crack_ribbons(C, SPHERE_R, st['crack'])
                if rib:
                    img = draw_crack(img, cam, rib, C, SPHERE_R)
                # clarão interno
                img = draw_radial_sprites(img, cam, [C], [np.array([1.0, 0.55, 0.15]) * 1.8 * st['crack']],
                                          [SPHERE_R * 2.4])
        sp = st.get('sparks')
        if sp is not None and sp[0] > 0:
            age, C0 = sp
            rng = np.random.default_rng(77)
            n = 26
            dirs = normalize(rng.normal(0, 1, (n, 3)) + np.array([0, 0.25, 0.9]))
            v = dirs * rng.uniform(0.8, 3.0, (n, 1))
            t = max(age, 0.0)
            pts = np.asarray(C0, float) + v * t - np.array([0, 2.4 * t * t, 0])
            fade = np.clip(1.0 - t / 0.42, 0, 1)
            cols = [np.array([1.0, 0.72, 0.28]) * (5.0 * fade * (0.5 + 0.5 * i / n)) for i in range(n)]
            img = draw_radial_sprites(img, cam, pts, cols, [0.0075 + 0.006 * fade] * n)
            if st.get('flash', 0) > 0.01:
                img = img + np.array([0.30, 0.20, 0.09], np.float32) * st['flash'] * 1.4
        return np.clip(img, 0, 40)

    # ------------------------------------------------------------------
    def finalize(self, img, st, prev=None):
        W, H = self.W, self.H
        smear = st['post'].get('smear', 0.0)
        if prev is not None and smear > 0.01:
            img = img * (1 - smear * 0.5) + prev * (smear * 0.5)
        img = bloom_add(img, strength=st['post'].get('bloom', 0.32))
        out = grade(img, exposure=st['post'].get('exposure', 1.0), seed=0)
        text, a = st['cap']
        return draw_caption(out, text, a)

    def render(self, f, prev_hdr=None):
        st = state_at(f)
        img, _, _ = self.render_hdr(st)
        return self.finalize(img, st, prev_hdr), st, img


def _mesh_over(cam, V, N, F, W, H, shade, depth):
    from .fx import render_mesh
    return render_mesh(cam, V, N, F, W, H, shade, depth=depth)
