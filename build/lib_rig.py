"""lib_rig.py — stickman 3D volumétrico com IK analítico, rosto expressivo e dedos articulados.
Convenções: Z para cima; personagem de frente para -Y quando yaw = 0.
Nada de constraints: cada objeto recebe matrix_world por quadro (determinístico).
"""
import bpy, bmesh, math
from mathutils import Vector, Matrix

V = Vector
ZUP = V((0, 0, 1))


def rz(d): return Matrix.Rotation(math.radians(d), 4, 'Z')
def rx(d): return Matrix.Rotation(math.radians(d), 4, 'X')
def ry(d): return Matrix.Rotation(math.radians(d), 4, 'Y')
def clamp(x, a, b): return max(a, min(b, x))


def look_rot(direction, up_ref=ZUP):
    y = V(direction)
    if y.length < 1e-6:
        y = V((0, 0, 1))
    y = y.normalized()
    x = y.cross(V(up_ref))
    if x.length < 1e-4:
        x = y.cross(V((0, 1, 0)))
    x.normalize()
    z = x.cross(y).normalized()
    return Matrix((x, y, z)).transposed().to_4x4()


def mat_mix(name, base, rough=0.55, metal=0.0, emit=None, emit_str=0.0,
            noise_scale=0.0, noise_col=None, sheen=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit is not None:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = emit_str
    if noise_scale > 0 and noise_col:
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = noise_scale
        tex.inputs["Detail"].default_value = 8.0
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.30
        ramp.color_ramp.elements[0].color = (*base, 1)
        ramp.color_ramp.elements[1].position = 0.80
        ramp.color_ramp.elements[1].color = (*noise_col, 1)
        nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return m


# ------------------------------------------------------------------ primitivas
def smooth(ob):
    me = ob.data
    if len(me.polygons):
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.update()


def new_obj(name, bm, mat, coll=None, smooth_shade=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    if mat:
        ob.data.materials.append(mat)
    (coll or bpy.context.scene.collection).objects.link(ob)
    if smooth_shade:
        smooth(ob)
    return ob


def bm_cone(bm, r1, r2, length, segments=14, axis='Y'):
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments,
                                radius1=r1, radius2=r2, depth=length)
    if axis == 'Z':
        M = Matrix.Translation(V((0, 0, length / 2)))
    else:
        M = Matrix.Translation(V((0, length / 2, 0))) @ rx(-90)
    bmesh.ops.transform(bm, matrix=M, verts=ret['verts'])
    return ret['verts']


def bm_sphere(bm, r, pos=(0, 0, 0), scale=(1, 1, 1), seg=14, ring=8):
    ret = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=ring, radius=r)
    M = Matrix.Translation(V(pos)) @ Matrix.Diagonal(V((*scale, 1.0))).to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=ret['verts'])
    return ret['verts']


def bm_box(bm, size, pos=(0, 0, 0), rot=None):
    ret = bmesh.ops.create_cube(bm, size=1.0)
    M = Matrix.Translation(V(pos)) @ (rot or Matrix.Identity(4)) @ Matrix.Diagonal(V((*size, 1.0))).to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=ret['verts'])
    return ret['verts']


# ------------------------------------------------------------------ personagem
class Stickman:
    SPINE_L = 0.26          # quadril -> peito
    NECK_L = 0.15           # peito -> base do pescoço
    HEAD_D = 0.150          # pescoço -> centro da cabeça
    HEAD_R = 0.156
    L_THIGH, L_SHIN = 0.440, 0.420
    L_UPARM, L_FORE = 0.280, 0.258
    HIP_W, SHO_W = 0.092, 0.196
    PELVIS_H = 0.950        # centro do quadril em repouso
    ANKLE_H = 0.10

    def __init__(self, name, root=(0, 0, 0), body=(0.048, 0.048, 0.056),
                 accent=(0.82, 0.10, 0.13), scale=1.0, coll=None,
                 shoulders=1.0, detailed_hands=True, band=True):
        self.name, self.scale, self.coll = name, scale, coll or bpy.context.scene.collection
        self.root = V((root[0], root[1], root[2] if len(root) > 2 else 0.0))
        self.objs = {}
        s = scale
        c = self.coll
        d = self.objs
        head_col = tuple(min(1.0, x * 1.55 + 0.05) for x in body)
        m_body = mat_mix(f"{name}.body", body, rough=0.44)
        m_head = mat_mix(f"{name}.head", head_col, rough=0.46)
        m_acc = mat_mix(f"{name}.acc", accent, rough=0.62)
        m_white = mat_mix(f"{name}.white", (0.95, 0.95, 0.93), rough=0.30)
        m_dark = mat_mix(f"{name}.dark", (0.010, 0.010, 0.013), rough=0.28)
        m_line = mat_mix(f"{name}.line", (0.16, 0.155, 0.15), rough=0.55)
        m_mouth = mat_mix(f"{name}.mouth", (0.10, 0.10, 0.11), rough=0.6)
        self.mats = dict(body=m_body, head=m_head, acc=m_acc, white=m_white, dark=m_dark, line=m_line)

        # ---- tronco
        bm = bmesh.new(); bm_cone(bm, 0.075 * s, 0.104 * s, self.SPINE_L * s, 16, axis='Z')
        d['pelvis'] = new_obj(f"{name}_pelvis", bm, m_body, c)
        bm = bmesh.new(); bm_cone(bm, 0.104 * s, 0.096 * s, 0.195 * s, 16, axis='Z')
        d['chest'] = new_obj(f"{name}_chest", bm, m_body, c)
        bm = bmesh.new(); bm_cone(bm, 0.038 * s, 0.032 * s, 0.235 * s, 12, axis='Z')
        d['neck'] = new_obj(f"{name}_neck", bm, m_body, c)
        bm = bmesh.new(); bm_sphere(bm, 0.094 * s, (0, 0, 0.012 * s), (1.06, 0.92, 0.28), seg=18, ring=8)
        d['belt'] = new_obj(f"{name}_belt", bm, m_acc, c)
        # ---- cabeça
        r = self.HEAD_R * s
        bm = bmesh.new(); bm_sphere(bm, r, (0, 0, 0), (1.0, 0.95, 1.04), seg=28, ring=18)
        d['head'] = new_obj(f"{name}_head", bm, m_head, c)
        def surf(zl, extra=0.0):
            """y na superfície frontal da esfera (local), para o traço não afundar."""
            zz = clamp(zl, -r * 0.95, r * 0.95)
            return -(math.sqrt(max(1e-6, r * r - zz * zz)) - extra)
        # olhos
        EX, EZ = 0.052 * s * (r / 0.156), r * 0.06
        EY = surf(EZ, 0.004)
        bm = bmesh.new()
        for sx in (-1, 1):
            bm_sphere(bm, 0.0295 * s, (sx * EX, EY, EZ), (1.08, 0.42, 0.74), seg=18, ring=10)
        d['eye_white'] = new_obj(f"{name}_eyes", bm, m_white, c)
        bm = bmesh.new()
        for sx in (-1, 1):
            bm_sphere(bm, 0.0135 * s, (sx * EX, EY - 0.0105, EZ), (1.0, 0.42, 1.0), seg=12, ring=8)
        d['pupil'] = new_obj(f"{name}_pupils", bm, m_dark, c)
        bm = bmesh.new()
        for sx in (-1, 1):
            bm_sphere(bm, 0.0046 * s, (sx * EX + 0.006, EY - 0.0155, EZ + 0.0055), (1, 1, 1), seg=8, ring=6)
        d['glint'] = new_obj(f"{name}_glint", bm, m_white, c)
        BZ = r * 0.30
        bm = bmesh.new()
        for sx in (-1, 1):
            bm_box(bm, (0.054 * s, 0.013 * s, 0.017 * s), (sx * EX, surf(BZ, 0.006), BZ), rz(-11 * sx))
        d['brow'] = new_obj(f"{name}_brows", bm, m_line, c, smooth_shade=False)
        MZ = -r * 0.44
        bm = bmesh.new()
        bm_sphere(bm, 0.021 * s, (0, surf(MZ, 0.004), MZ), (1.35, 0.32, 0.42), seg=16, ring=8)
        d['mouth'] = new_obj(f"{name}_mouth", bm, m_mouth, c, smooth_shade=False)
        if band:
            bm = bmesh.new(); bm_sphere(bm, r * 1.004, (0, 0, r * 0.56), (1, 1, 0.145), seg=24, ring=8)
            d['headband'] = new_obj(f"{name}_headband", bm, m_acc, c)
            bm = bmesh.new()
            bm_box(bm, (0.030 * s, 0.19 * s, 0.012 * s), (0.015 * s, r * 0.95, r * 0.36), rx(-20))
            bm_box(bm, (0.026 * s, 0.15 * s, 0.010 * s), (-0.028 * s, r * 0.98, r * 0.22), rx(-38))
            d['band_tail'] = new_obj(f"{name}_bandtail", bm, m_acc, c)
        # ---- membros
        for side in "LR":
            d['uparm_' + side] = new_obj(f"{name}_uparm_{side}",
                (lambda bm: (bm_cone(bm, 0.043 * s, 0.034 * s, self.L_UPARM * s, 12), bm)[1])(bmesh.new()), m_body, c)
            d['forearm_' + side] = new_obj(f"{name}_forearm_{side}",
                (lambda bm: (bm_cone(bm, 0.034 * s, 0.027 * s, self.L_FORE * s, 12), bm)[1])(bmesh.new()), m_body, c)
            d['thigh_' + side] = new_obj(f"{name}_thigh_{side}",
                (lambda bm: (bm_cone(bm, 0.052 * s, 0.041 * s, self.L_THIGH * s, 12), bm)[1])(bmesh.new()), m_body, c)
            d['shin_' + side] = new_obj(f"{name}_shin_{side}",
                (lambda bm: (bm_cone(bm, 0.041 * s, 0.030 * s, self.L_SHIN * s, 12), bm)[1])(bmesh.new()), m_body, c)
            bm = bmesh.new(); bm_sphere(bm, 0.040 * s, seg=10, ring=6)
            d['elbow_' + side] = new_obj(f"{name}_elbow_{side}", bm, m_body, c)
            bm = bmesh.new(); bm_sphere(bm, 0.045 * s, seg=10, ring=6)
            d['knee_' + side] = new_obj(f"{name}_knee_{side}", bm, m_body, c)
            bm = bmesh.new()
            bm_box(bm, (0.100 * s, 0.235 * s, 0.072 * s), (0, 0.068 * s, -0.064 * s))
            bm_sphere(bm, 0.048 * s, (0, 0.180 * s, -0.070 * s), (0.95, 1.45, 0.60), seg=12, ring=8)
            d['foot_' + side] = new_obj(f"{name}_foot_{side}", bm, m_body, c)
            bm = bmesh.new(); bm_cone(bm, 0.038 * s, 0.036 * s, 0.030 * s, 10)
            d['wristband_' + side] = new_obj(f"{name}_wristband_{side}", bm, m_acc, c)
        bm = bmesh.new()
        for sx in (-1, 1):
            bm_sphere(bm, 0.049 * s, (sx * self.HIP_W * s, 0, 0), seg=10, ring=6)
        d['joints_hip'] = new_obj(f"{name}_joints_hip", bm, m_body, c)
        bm = bmesh.new()
        for sx in (-1, 1):
            bm_sphere(bm, 0.047 * s, (sx * self.SHO_W * s * shoulders, 0, 0), seg=10, ring=6)
        d['joints_sho'] = new_obj(f"{name}_joints_sho", bm, m_body, c)
        # ---- mãos
        for side in "LR":
            bm = bmesh.new()
            bm_box(bm, (0.070 * s, 0.072 * s, 0.032 * s), (0, 0.036 * s, 0))
            d['palm_' + side] = new_obj(f"{name}_palm_{side}", bm, m_body, c)
            if detailed_hands:
                for i in range(4):
                    fx = (-1.5 + i) * 0.0185 * s
                    ln = (0.050 - abs(i - 1.2) * 0.007) * s
                    bm = bmesh.new()
                    bm_box(bm, (0.0128 * s, ln, 0.0142 * s), (0, ln / 2, 0))
                    d[f'finger_{side}{i}'] = new_obj(f"{name}_f_{side}{i}", bm, m_body, c)
                bm = bmesh.new()
                bm_box(bm, (0.018 * s, 0.042 * s, 0.017 * s), (0, 0.021 * s, 0))
                d['thumb_' + side] = new_obj(f"{name}_thumb_{side}", bm, m_body, c)
        self.pose(self.default_pose())

    # ------------------------------------------------------------- pose
    def default_pose(self):
        x, y = self.root[0], self.root[1]
        z = self.PELVIS_H
        return {
            'root': (x, y, 0.0), 'yaw': 0.0,
            'hips': (0, 0, z), 'hips_pitch': 0.0, 'hips_roll': 0.0, 'hips_yaw': 0.0,
            'spine_pitch': 0.0, 'chest_pitch': 0.0, 'chest_yaw': 0.0,
            'head_pitch': 0.0, 'head_yaw': 0.0, 'head_roll': 0.0,
            'foot_L': (-0.115, 0.02, self.ANKLE_H), 'foot_R': (0.115, 0.02, self.ANKLE_H),
            'foot_pitch_L': 0.0, 'foot_pitch_R': 0.0, 'foot_yaw_L': 0.0, 'foot_yaw_R': 0.0,
            'hand_L': (-0.30, 0.02, z - 0.02), 'hand_R': (0.30, 0.02, z - 0.02),
            'hand_roll_L': 0.0, 'hand_roll_R': 0.0, 'hand_pitch_L': 0.0, 'hand_pitch_R': 0.0,
            'curl_L': 0.15, 'curl_R': 0.15,
            'elbow_pole_L': (-0.50, 0.80, -0.30), 'elbow_pole_R': (0.50, 0.80, -0.30),
            'knee_pole_L': (0.0, -1.0, 0.10), 'knee_pole_R': (0.0, -1.0, 0.10),
            'brow': 0.0, 'mouth': 0.0, 'eye': 1.0, 'look_x': 0.0, 'look_z': 0.0,
            'tail': 0.0,
        }

    def _m(self, key, mat):
        ob = self.objs.get(key)
        if ob is not None:
            ob.matrix_world = mat

    def pose(self, p):
        s = self.scale
        root = V((p['root'][0], p['root'][1], 0.0))
        yaw = p.get('yaw', 0.0)
        Rz = rz(-yaw)  # convenção film.py: wz() usa Rz(-yaw); alinhar tronco aos membros

        P = V(p['hips']) * 1.0
        R_hips = Rz @ rz(p['hips_yaw']) @ rx(p['hips_pitch']) @ ry(p['hips_roll'])
        R_ch = R_hips @ rx(p['spine_pitch'] + p['chest_pitch']) @ rz(p['chest_yaw'])
        P_chest = P + (R_hips.to_3x3() @ V((0, 0, self.SPINE_L)))
        P_neck = P_chest + (R_ch.to_3x3() @ V((0, 0, self.NECK_L)))
        R_head = R_ch @ rz(p['head_yaw']) @ rx(p['head_pitch']) @ ry(p['head_roll'])
        P_head = P_neck + (R_head.to_3x3() @ V((0, 0, self.HEAD_D)))

        B = Matrix.Translation(root)
        # tronco (meshes em +Z: pé = base do cone)
        self._m('pelvis', B @ Matrix.Translation(P) @ R_hips @ rz(180) @ Matrix.Translation(V((0, 0, 0.02))))
        self._m('chest', B @ Matrix.Translation(P_chest) @ R_ch @ rz(180) @ Matrix.Translation(V((0, 0, 0.02))))
        self._m('belt', B @ Matrix.Translation(P) @ R_hips @ Matrix.Translation(V((0, 0, 0.015))))
        self._m('neck', B @ Matrix.Translation(P_chest) @ look_rot(P_head - P_chest) @ Matrix.Translation(V((0, -0.10, 0))))
        Mh = B @ Matrix.Translation(P_head) @ R_head
        for k in ('head', 'jaw', 'eye_white', 'pupil', 'glint', 'brow', 'mouth', 'headband'):
            self._m(k, Mh)
        # expressões
        self._m('eye_white', Mh @ Matrix.Translation(V((0, 0, p['look_z'] * 0.006)))
                @ Matrix.Diagonal(V((1, 1, max(0.06, p['eye']))).to_4d()).to_4x4())
        self._m('pupil', Mh @ Matrix.Translation(V((p['look_x'] * 0.014, 0, p['look_z'] * 0.008)))
                @ Matrix.Diagonal(V((1, 1, max(0.06, p['eye']))).to_4d()).to_4x4())
        self._m('brow', Mh @ Matrix.Translation(V((0, 0, p['brow'] * 0.016)))
                @ Matrix.Diagonal(V((1 + p['brow'] * 0.12, 1, 1)).to_4d()).to_4x4())
        self._m('mouth', Mh @ Matrix.Translation(V((0, 0, 0)))
                @ Matrix.Diagonal(V((1 + p['mouth'] * 0.35, 1, 1 + p['mouth'] * 3.0)).to_4d()).to_4x4())
        self._m('band_tail', Mh @ rx(p['tail']))

        for side, sx in (('L', -1), ('R', 1)):
            # ---------- pernas
            P_hip = P + (R_hips.to_3x3() @ V((sx * self.HIP_W, 0, 0)))
            ankle = V(p['foot_' + side]) - root  # film.py: alvos em coordenadas absolutas
            pole = Rz.to_3x3() @ V(p['knee_pole_' + side])
            knee = self._ik(P_hip, ankle, self.L_THIGH, self.L_SHIN, pole)
            self._m('thigh_' + side, B @ Matrix.Translation(P_hip) @ look_rot(knee - P_hip))
            self._m('knee_' + side, B @ Matrix.Translation(knee))
            self._m('shin_' + side, B @ Matrix.Translation(knee) @ look_rot(ankle - knee))
            self._m('foot_' + side, B @ Matrix.Translation(ankle) @ Rz @ rz(p['foot_yaw_' + side]) @ rx(p['foot_pitch_' + side]))
            # ---------- braços
            P_sho = P_chest + (R_ch.to_3x3() @ V((sx * self.SHO_W, 0, self.NECK_L * 0.45)))
            wrist = V(p['hand_' + side]) - root
            pole = Rz.to_3x3() @ V(p['elbow_pole_' + side])
            elbow = self._ik(P_sho, wrist, self.L_UPARM, self.L_FORE, pole)
            self._m('uparm_' + side, B @ Matrix.Translation(P_sho) @ look_rot(elbow - P_sho))
            self._m('elbow_' + side, B @ Matrix.Translation(elbow))
            self._m('forearm_' + side, B @ Matrix.Translation(elbow) @ look_rot(wrist - elbow))
            dirv = (wrist - elbow)
            Rhand = look_rot(dirv, up_ref=(R_ch.to_3x3() @ V((0, 0, 1)))) @ ry(p['hand_roll_' + side]) @ rx(p['hand_pitch_' + side])
            self._m('palm_' + side, B @ Matrix.Translation(wrist) @ Rhand)
            self._m('wristband_' + side, B @ Matrix.Translation(wrist) @ look_rot(dirv) @ Matrix.Translation(V((0, -0.055, 0))))
            if f'thumb_{side}' in self.objs:
                curl = clamp(p['curl_' + side], 0, 1)
                for i in range(4):
                    fx = (-1.5 + i) * 0.0172
                    ln = 0.048 - abs(i - 1.2) * 0.008
                    bend = -curl * (95 - i * 6)
                    knuckle = V((fx, 0.070, 0.004))
                    self._m(f'finger_{side}{i}',
                            B @ Matrix.Translation(wrist) @ Rhand
                            @ Matrix.Translation(knuckle) @ rx(bend))
                self._m('thumb_' + side, B @ Matrix.Translation(wrist) @ Rhand
                        @ Matrix.Translation(V((0.040 * sx, 0.030, -0.004)))
                        @ rz(-25 * sx) @ rx(-curl * 55))

        self.anchor_head = B @ Matrix.Translation(P_head) @ V((0, 0, 0))
        self.head_world = (B @ Matrix.Translation(P_head)).translation.copy()
        self.eye_world = (B @ Matrix.Translation(P_head) @ R_head @ Matrix.Translation(V((0, -(self.HEAD_R * 0.86), self.HEAD_R * 0.06)))).translation.copy()
        self.chest_world = (B @ Matrix.Translation(P_chest)).translation.copy()
        self.hand_world = {'L': V(p['hand_L']).copy(), 'R': V(p['hand_R']).copy()}
        self.hips_world = (B @ Matrix.Translation(P)).translation.copy()
        self._m('joints_hip', B @ Matrix.Translation(P) @ R_hips)
        self._m('joints_sho', B @ Matrix.Translation(P_chest) @ R_ch @ Matrix.Translation(V((0, 0, self.NECK_L * 0.62))))

    @staticmethod
    def _ik(a, b, l1, l2, pole):
        d = b - a
        dist = clamp(d.length, 1e-4, (l1 + l2) * 0.998)
        u = d.normalized() if d.length > 1e-6 else V((0, 0, -1))
        pv = V(pole)
        p = pv - u * pv.dot(u)
        if p.length < 1e-5:
            p = V((0, 0, 1)) - u * u.z
        p.normalize()
        cos_a = clamp((l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist), -1, 1)
        ang = math.acos(cos_a)
        return a + (u * math.cos(ang) + p * math.sin(ang)) * l1


def tween(pa, pb, t, ease='smooth'):
    if ease == 'linear': e = t
    elif ease == 'in': e = t * t * t
    elif ease == 'out': e = 1 - (1 - t) ** 3
    elif ease == 'in2': e = t * t
    elif ease == 'out2': e = 1 - (1 - t) ** 2
    else: e = t * t * (3 - 2 * t)
    out = {}
    for k, va in pa.items():
        vb = pb.get(k, va)
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            out[k] = va + (vb - va) * e
        elif isinstance(va, (tuple, list)) and isinstance(vb, (tuple, list)) and len(va) == len(vb):
            out[k] = tuple(x + (y - x) * e for x, y in zip(va, vb))
        else:
            out[k] = vb if t >= 0.5 else va
    return out
