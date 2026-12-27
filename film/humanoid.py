"""A jointed humanoid for the film: rounded enamel limbs, steel joints and one
line of small lamps running from the chest through every limb.

It faces -Y, stands about 6.8 units tall, and is posed by saying where the
pelvis and the feet are; the legs are solved from that. It is a generic
figure, not a likeness of any real robot.
"""
import math
from kit import *

HIP, THIGH, SHIN, ANKLE = 0.48, 1.90, 1.85, 0.30
SHOULDER, UPPER, FORE = 1.14, 1.45, 1.30
SIDES = (-1, 1)
_parts = {}


def _mesh(name, make):
    if name not in _parts:
        _parts[name] = make()
    return _parts[name]


def _limb(name, x, y, top, bottom, bevel=0.12):
    def make():
        me = box(name, x, y, top - bottom, bevel)
        me.transform(Matrix.Translation((0, 0, bottom)))
        return me
    return _mesh(name, make)


def _axle(name, r, w):
    def make():
        me = cyl(name, r, w, 0.05)
        me.transform(Matrix.Rotation(math.pi / 2, 4, "Y") @ Matrix.Translation((0, 0, -w / 2)))
        return me
    return _mesh(name, make)


class Humanoid:
    def __init__(self, st, B, loc=(0, 0, 0), yaw=0.0, skin=GREEN, dark=INK, steel=STEEL, wire=DEEP, ghost=None, parent=None, side=False):
        """side: run the limbs' line down their outer side instead of the front."""
        self.B, self.st = B, st
        self.joints, self.lamps = {}, []
        g = ghost is not None
        thin = 0.93 if g else 1.0

        def part(me, loc, col, par, lit=1.0, rot=(0, 0, 0), scale=1.0):
            s = scale if isinstance(scale, tuple) else (scale * thin, scale * thin, scale)
            return st.put(me, loc, ghost if g else col, 0.0 if g else lit, rot, s, shadow=not g, parent=par)

        def pivot(loc, par):
            return st.put(None, loc, shadow=not g, parent=par)

        def joint(key, me, par, loc=(0, 0, 0)):
            self.joints[key] = (part(me, loc, steel, par), steel)

        def lamp(par, x, y, z, limb, s, outer=None, across=False):
            if g:
                return
            rot = 0
            if side and outer:
                x, y, rot = outer, 0, math.pi / 2
            me = _mesh("lamp.h", lambda: box("lamp.h", 0.13, 0.08, 0.13, 0.02, base=False))
            size = (1.45, 1, 1) if across else (1, 1, 1.45)
            self.lamps.append((st.put(me, (x, y, z), wire, 0.0, (0, 0, rot), size, shadow=False, parent=par), limb, s))

        self.wire = wire
        self.root = st.put(None, loc, rot=(0, 0, yaw), shadow=not g, parent=parent)
        P = self.pelvis = pivot((0, 0, 4.0), self.root)
        part(_mesh("h.pelvis", lambda: box("h.pelvis", 1.2, 0.78, 0.62, 0.14, base=False)), (0, 0, 0.05), dark, P)
        T_ = self.torso = pivot((0, 0, 0.42), P)
        joint("waist", _mesh("h.waist", lambda: cyl("h.waist", 0.42, 0.5, 0.05)), T_)
        part(_limb("h.chest", 1.80, 1.0, 1.98, 0.46, 0.2), (0, 0, 0), skin, T_)
        part(_mesh("h.plate", lambda: box("h.plate", 1.0, 0.08, 0.62, 0.03)), (0, -0.50, 1.02), dark, T_)
        self.heart = part(_mesh("h.heart", lambda: box("h.heart", 0.34, 0.06, 0.34, 0.03)), (0, -0.55, 1.16), RED, T_, 0.0)
        joint("neck", _mesh("h.neck", lambda: cyl("h.neck", 0.2, 0.3, 0.03)), T_, (0, 0, 1.94))
        H = self.head = pivot((0, 0, 2.2), T_)
        part(_mesh("h.head", lambda: box("h.head", 0.84, 0.86, 0.86, 0.24)), (0, 0, 0), skin, H)
        part(_mesh("h.visor", lambda: box("h.visor", 0.62, 0.08, 0.26, 0.03)), (0, -0.41, 0.38), dark, H, 0.0)
        self.arms, self.legs = {}, {}
        for q in SIDES:
            for k in range(4):  # chest to shoulder
                lamp(T_, q * (0.30 + 0.20 * k), -0.535, 1.33 if k < 1 else 1.33 + 0.09 * k, "arm", 0.3 + 0.2 * k, across=True)
            S = pivot((q * SHOULDER, 0, 1.62), T_)
            joint(f"shoulder{q}", _mesh("h.ball", lambda: ball("h.ball", 0.38)), S)
            part(_limb("h.upper", 0.48, 0.52, -0.20, -1.30), (0, 0, 0), skin, S)
            for k in range(5):
                lamp(S, 0, -0.285, -0.40 - 0.19 * k, "arm", 1.25 + 0.2 * k, q * 0.265)
            E_ = pivot((0, 0, -UPPER), S)
            joint(f"elbow{q}", _axle("h.elbow", 0.27, 0.58), E_)
            part(_limb("h.fore", 0.40, 0.44, -0.16, -1.18), (0, 0, 0), skin, E_)
            for k in range(5):
                lamp(E_, 0, -0.245, -0.32 - 0.18 * k, "arm", 2.65 + 0.2 * k, q * 0.225)
            joint(f"wrist{q}", _axle("h.wrist", 0.17, 0.36), E_, (0, 0, -FORE))
            part(_limb("h.hand", 0.30, 0.38, -1.40, -1.82, 0.1), (0, 0, 0), dark, E_)
            self.arms[q] = (S, E_)
            for k in range(3):  # chest to hip
                lamp(T_, q * 0.12, -0.535 if k == 0 else -0.44, 0.86 - 0.32 * k, "leg", 0.4 + 0.3 * k)
            lamp(P, q * 0.30, -0.43, 0.08, "leg", 1.5)
            L_ = pivot((q * HIP, 0, -0.10), P)
            joint(f"hip{q}", _axle("h.hip", 0.36, 0.62), L_)
            part(_limb("h.thigh", 0.60, 0.68, -0.24, -1.68), (0, 0, 0), skin, L_)
            for k in range(6):
                lamp(L_, 0, -0.365, -0.44 - 0.21 * k, "leg", 1.9 + 0.21 * k, q * 0.325)
            K = pivot((0, 0, -THIGH), L_)
            joint(f"knee{q}", _axle("h.knee", 0.33, 0.70), K)
            part(_limb("h.shin", 0.50, 0.56, -0.22, -1.68), (0, 0, 0), skin, K)
            for k in range(6):
                lamp(K, 0, -0.305, -0.44 - 0.21 * k, "leg", 3.8 + 0.21 * k, q * 0.275)
            A = pivot((0, 0, -SHIN), K)
            joint(f"ankle{q}", _axle("h.ankle", 0.22, 0.54), A)
            part(_limb("h.foot", 0.64, 1.30, -0.05, -ANKLE, 0.07), (0, -0.22, 0), dark, A)
            self.legs[q] = (L_, K, A)

    # where along the line each joint sits, for timing the glow
    REACH = {"neck": ("arm", 0.8), "waist": ("leg", 1.1), "shoulder": ("arm", 1.05), "elbow": ("arm", 2.45),
             "wrist": ("arm", 3.7), "hip": ("leg", 1.7), "knee": ("leg", 3.4), "ankle": ("leg", 5.3)}

    def reach(self, key):
        return self.REACH[key.rstrip("-1")]

    def pose(self, f, pelvis=(0, 0, 4.0), torso=(0, 0, 0), head=(0, 0, 0), arms=None, feet=None):
        """feet: {side: (x, y, z, pitch)} of the ankle's ground point; arms: {side: (pitch, roll, elbow)}."""
        B = self.B
        B.key(self.pelvis, "location", pelvis, f)
        B.key(self.torso, "rotation_euler", torso, f)
        B.key(self.head, "rotation_euler", head, f)
        for q in SIDES:
            a = (arms or {}).get(q, (0.05, 0.10, -0.35))
            B.key(self.arms[q][0], "rotation_euler", (a[0], -q * a[1], 0), f)
            B.key(self.arms[q][1], "rotation_euler", (a[2], 0, 0), f)
            x, y, z, pitch = (feet or {}).get(q, (q * 0.56, 0, 0, 0))
            tx = x - pelvis[0] - q * HIP
            ty = y - pelvis[1]
            tz = z + ANKLE - (pelvis[2] - 0.10)
            roll, D = math.atan2(-tx, -tz), math.hypot(tx, tz)
            d = min(math.hypot(ty, D), THIGH + SHIN - 1e-3)
            lean = math.atan2(ty, D)
            up = math.acos(clamp((THIGH ** 2 + d * d - SHIN ** 2) / (2 * THIGH * d), -1, 1))
            lo = math.acos(clamp((SHIN ** 2 + d * d - THIGH ** 2) / (2 * SHIN * d), -1, 1))
            hip, knee, ankle = self.legs[q]
            B.key(hip, "rotation_euler", (lean - up, roll, 0), f)
            B.key(knee, "rotation_euler", (up + lo, 0, 0), f)
            B.key(ankle, "rotation_euler", (pitch - lean - lo, -roll, 0), f)

    def light(self, f, lamp_level, joint_level, hot=RED, joint_hot=None):
        """lamp_level(limb, s) and joint_level(key) return 0..1."""
        for ob, limb, s in self.lamps:
            self.B.key(ob, "color", (*mix(self.wire, hot, clamp(lamp_level(limb, s))), 0), f)
        for key, (ob, base) in self.joints.items():
            k = joint_level(key)
            col, k = (k if isinstance(k, tuple) else (joint_hot or hot, k))
            k = clamp(k)
            self.B.key(ob, "color", (*mix(base, col, k), 1 - k), f)
