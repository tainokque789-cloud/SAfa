"""Solver de pose: junta parâmetros de animação -> matrizes rígidas por osso."""
import numpy as np
from .core import Rx, Ry, Rz, normalize, Ry3, Rx3, Rz3
from .char import REST, BONES, LEN, Pose, _two_bone_ik


def _dir(a, b):
    v = np.asarray(b, float) - np.asarray(a, float)
    return v / max(np.linalg.norm(v), 1e-9)


def align(rest_dir, new_dir, up=(0.0, 0.0, 1.0)):
    """Rotação que leva rest_dir em new_dir (twist coerente pelo 'up')."""
    def frame(d, up):
        d = normalize(np.asarray(d, float))
        up = np.asarray(up, float)
        if abs(np.dot(up, d)) > 0.985:
            up = np.array([1.0, 0.0, 0.0])
        x = normalize(np.cross(up, d))
        y = np.cross(d, x)
        return np.stack([x, y, d], axis=1)  # colunas
    Bn = frame(new_dir, up)
    Br = frame(rest_dir, up)
    return Bn @ Br.T


def hand_rot(side, hand_dir, palm_dir, rest_hand_dir, rest_palm):
    def frame(d, p):
        d = normalize(np.asarray(d, float))
        p = np.asarray(p, float)
        p = p - d * np.dot(p, d)
        if np.linalg.norm(p) < 1e-6:
            p = np.cross(d, np.array([0.0, 0.0, 1.0]))
        p = normalize(p)
        z = d
        x = p
        y = np.cross(z, x)
        return np.stack([x, y, z], axis=1)
    return frame(hand_dir, palm_dir) @ frame(rest_hand_dir, rest_palm).T


def build_pose(p):
    """p: dicionário de parâmetros. Devolve Pose com pos/rot de cada osso."""
    P = Pose()
    yaw = p.get('yaw', 0.0)
    lean = p.get('lean', 0.0)          # inclinação frontal do tronco
    side = p.get('side', 0.0)          # inclinação lateral
    twist = p.get('twist', 0.0)        # rotação do tórax
    hyaw = p.get('head_yaw', 0.0)
    hpitch = p.get('head_pitch', 0.0)
    hroll = p.get('head_roll', 0.0)

    pp = np.asarray(p['pelvis'], float)
    Rpel = (Ry(yaw) @ Rx(lean * 0.35 + p.get('pelvis_pitch', 0.0)) @ Rz(side * 0.35))
    Rsp = (Ry(yaw + twist * 0.22) @ Rx(lean * 0.62) @ Rz(side * 0.62))
    Rch = (Ry(yaw + twist) @ Rx(lean) @ Rz(side))
    Rnk = (Ry(yaw + twist * 0.75 + hyaw * 0.30) @ Rx(lean * 0.9 + hpitch * 0.30) @ Rz(side * 0.9))
    Rhd = (Ry(yaw + twist * 0.6 + hyaw) @ Rx(lean * 0.75 + hpitch) @ Rz(side * 0.7 + hroll))

    def r3(m):
        return m[:3, :3]

    P.rot['pelvis'], P.pos['pelvis'] = r3(Rpel), pp
    spine = pp + r3(Rpel) @ np.array([0, 0.155, 0])
    P.rot['spine'], P.pos['spine'] = r3(Rsp), spine
    chest = spine + r3(Rsp) @ np.array([0, 0.18, 0])
    P.rot['chest'], P.pos['chest'] = r3(Rch), chest
    neck = chest + r3(Rch) @ np.array([0, 0.19, 0])
    P.rot['neck'], P.pos['neck'] = r3(Rnk), neck
    head = neck + r3(Rnk) @ np.array([0, 0.09, 0])
    P.rot['head'], P.pos['head'] = r3(Rhd), head

    # clavículas
    for s, side_n in ((-1, 'l'), (1, 'r')):
        sh = chest + r3(Rch) @ np.array([s * 0.19, 0.14, 0])
        P.pos[f'clav_{side_n}'] = chest + r3(Rch) @ np.array([s * 0.03, 0.145, 0])
        P.rot[f'clav_{side_n}'] = r3(Rch)
        P.pos[f'sh_{side_n}'] = sh

    # -------- pernas (IK com pés plantados)
    for s, side_n in ((-1, 'l'), (1, 'r')):
        hip = pp + r3(Rpel) @ np.array([s * 0.10, -0.015, 0.0])
        ankle = np.asarray(p[f'ankle_{side_n}'], float)
        pole = Ry3(yaw) @ np.array([s * 0.35, 0.0, 1.0])
        knee, ankle_c = _two_bone_ik(hip, ankle, LEN[f'thigh_{side_n}'], LEN[f'shin_{side_n}'], pole)
        P.pos[f'thigh_{side_n}'] = hip
        P.rot[f'thigh_{side_n}'] = align(_dir(REST[f'thigh_{side_n}'][0], REST[f'thigh_{side_n}'][1]),
                                        _dir(hip, knee), up=(0, 0, 1))
        P.pos[f'shin_{side_n}'] = knee
        P.rot[f'shin_{side_n}'] = align(_dir(REST[f'shin_{side_n}'][0], REST[f'shin_{side_n}'][1]),
                                        _dir(knee, ankle_c), up=(0, 0, 1))
        fp = p.get(f'foot_pitch_{side_n}', 0.0)
        fr = p.get(f'foot_roll_{side_n}', 0.0)
        Rf = Ry(yaw + p.get(f'foot_yaw_{side_n}', 0.0)) @ Rx(fp) @ Rz(fr)  # 4x4 ok
        P.pos[f'foot_{side_n}'] = ankle_c
        P.rot[f'foot_{side_n}'] = Rf[:3, :3]
        P.pos[f'ankle_{side_n}'] = ankle_c

    # -------- braços (IK até punho)
    for s, side_n in ((-1, 'l'), (1, 'r')):
        sh = P.pos[f'sh_{side_n}']
        wrist = np.asarray(p[f'wrist_{side_n}'], float)
        pole = np.asarray(p.get(f'elbow_pole_{side_n}', Ry3(yaw) @ np.array([s * 1.0, -0.35, -0.55])), float)
        elbow, wrist_c = _two_bone_ik(sh, wrist, LEN[f'uarm_{side_n}'], LEN[f'farm_{side_n}'], pole)
        P.pos[f'uarm_{side_n}'] = sh
        P.rot[f'uarm_{side_n}'] = align(_dir(REST[f'uarm_{side_n}'][0], REST[f'uarm_{side_n}'][1]),
                                        _dir(sh, elbow), up=(0, 0, 1))
        P.pos[f'farm_{side_n}'] = elbow
        P.rot[f'farm_{side_n}'] = align(_dir(REST[f'farm_{side_n}'][0], REST[f'farm_{side_n}'][1]),
                                        _dir(elbow, wrist_c), up=(0, 0, 1))
        hd = np.asarray(p[f'hand_dir_{side_n}'], float)
        pd = np.asarray(p[f'palm_{side_n}'], float)
        rest_hd = _dir(REST[f'hand_{side_n}'][0], REST[f'hand_{side_n}'][1])
        rest_palm = np.array([-s * 1.0, 0.0, 0.15])
        P.pos[f'hand_{side_n}'] = wrist_c
        P.rot[f'hand_{side_n}'] = hand_rot(side_n, hd, pd, rest_hd, rest_palm)
        P.pos[f'wrist_{side_n}'] = wrist_c
        P.pos[f'elbow_{side_n}'] = elbow

    return P


def hand_for_object(contact, r_off, direction, palm, side='r'):
    """Punho posicionado para a palma tocar um objeto (esfera/borda).

    contact: ponto de contato desejado (superfície), direction: do punho para o
    objeto, palm: normal da palma (aponta para o objeto).
    """
    d = normalize(np.asarray(direction, float))
    wrist = np.asarray(contact, float) - d * (0.045 + r_off)
    return wrist
