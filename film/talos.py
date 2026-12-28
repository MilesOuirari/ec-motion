"""The real TALOS: PAL Robotics' own published meshes and joints, rigged.

Posed through the same call as the generic figure in humanoid.py: where the
pelvis and feet are, how the torso leans and the arms hang. The leg joints are
solved from that. It faces -Y and stands about 6.8 units tall.
Meshes: assets/talos (Apache-2.0, see the README there).
"""
import json, math, os
import bpy, bmesh
from mathutils import Euler, Quaternion
from kit import *

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(HERE, "assets", "talos")
S = 3.9                       # units per metre
HIP_Y, HIP_Z = 0.085, -0.27105
THIGH, SHIN, SOLE = 0.38, 0.325, 0.107
LEGS = (THIGH + SHIN) * S / 3.75  # this robot's legs against the generic figure's
SIDES = (-1, 1)               # viewer's left / right; +1 is the robot's own left
_meshes = {}

# the 32 joints, by the names the scenes use, and how far along the line each sits
REACH = {"neck": ("arm", 0.8), "waist": ("leg", 1.1), "shoulder": ("arm", 1.05), "elbow": ("arm", 2.45),
         "wrist": ("arm", 3.7), "hand": ("arm", 4.1), "hip": ("leg", 1.7), "knee": ("leg", 3.4), "ankle": ("leg", 5.3)}


def _group(link):
    n = link.replace("_link", "")
    q = -1 if "right" in n else 1
    if n.startswith("head"):
        return "neck"
    if n.startswith("torso"):
        return "waist"
    if n.startswith("arm"):
        k = int(n[-1])
        return ("shoulder" if k < 4 else "elbow" if k == 4 else "wrist") + str(q)
    if n.startswith("leg"):
        k = int(n[-1])
        return ("hip" if k < 4 else "knee" if k == 4 else "ankle") + str(q)
    if n.endswith("motor_double"):
        return "hand" + str(q)
    return None


def _load(name, scale):
    key = (name, tuple(scale))
    if key not in _meshes:
        bpy.ops.wm.stl_import(filepath=os.path.join(DIR, name))
        ob = bpy.context.selected_objects[0]
        me = ob.data
        bpy.data.objects.remove(ob)
        me.transform(Matrix.Diagonal((*scale, 1)))
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=5e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=math.radians(32))
        me.name = "talos." + name[:-4] + (".r" if min(scale) < 0 else "")
        me.use_fake_user = True
        _meshes[key] = me
    return _meshes[key]


class Talos:
    def __init__(self, st, B, loc=(0, 0, 0), yaw=0.0, parent=None, finish=None, line=True, rings=True, ghost=None):
        self.st, self.B = st, B
        L = st.L
        mats = finish or {"white": L.shell, "black": L.anodised, "orange": L.accent}
        cols = {"white": srgb("#DAD7D0"), "black": srgb("#23282B"), "orange": srgb("#E8641C")}
        self.root = st.put(None, loc, rot=(0, 0, yaw - math.pi / 2), scale=S, parent=parent)
        self.link, self.parts, self.rest, self.axis = {}, {}, {}, {}
        for d in json.load(open(os.path.join(DIR, "talos.json"))):
            n = d["name"]
            up = self.link[d["parent"]] if d["parent"] else self.root
            if d["quat"]:  # a fixed turn sits in its own pivot, so the joint keeps a clean axis
                up = st.put(None, d["pos"], parent=up)
                up.rotation_euler = Quaternion(d["quat"]).to_euler()
                d["pos"] = (0, 0, 0)
            e = self.link[n] = st.put(None, d["pos"] if d["parent"] else (0, 0, 0), parent=up, name=n)
            self.rest[n] = Vector(e.location)
            if d["axis"]:
                self.axis[n] = [abs(a) for a in d["axis"]].index(1)
            self.parts[n] = []
            for p in d["parts"]:
                ob = st.put(_load(p["mesh"], p["scale"]), p["pos"], ghost or cols[p["finish"]], 0.0 if ghost else 1.0,
                            parent=e, mat=st.mat if ghost else mats[p["finish"]], shadow=not ghost)
                if p["quat"]:
                    ob.rotation_euler = Quaternion(p["quat"]).to_euler()
                self.parts[n].append(ob)
        self.lamps, self.rings = [], {}
        if line and not ghost:
            self._line()
        if rings and not ghost:
            self._rings()

    # ---------------------------------------------------------- the cable
    def _front(self, link, z, y=0.0, side=None):
        """First point of a link's own shell met from the front (or from one side)."""
        best = None
        for ob in self.parts[link]:
            M_ = ob.matrix_basis
            inv = M_.inverted()
            a, d = (Vector((0.6, y, z)), Vector((-1, 0, 0))) if side is None else (Vector((0.0, side * 0.6, z)), Vector((0, -side, 0)))
            hit, p, n, _ = ob.data and self._bvh(ob.data).ray(inv @ a, inv.to_3x3() @ d)
            if hit:
                p = M_ @ p
                k = p.x if side is None else p.y * side
                if best is None or k > best[0]:
                    best = (k, p)
        return best and best[1]

    _trees = {}

    def _bvh(self, me):
        from mathutils.bvhtree import BVHTree
        if me.name not in self._trees:
            self._trees[me.name] = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
        tree = self._trees[me.name]

        class R:
            @staticmethod
            def ray(o, d):
                p, n, i, _ = tree.ray_cast(o, d.normalized())
                return p is not None, p, n, i
        return R

    def _line(self):
        """One cable, chest to fingertips and chest to feet, laid on the shells
        in short lit sections so a message can be seen travelling along it."""
        bead = _meshes.setdefault("bead", cyl("cable", 0.0058, 1.0, 0.0, v=10, base=False))
        wire = srgb("#3A1410")
        self.wire = wire

        def lay(link, pts, limb, s0, s1, ry=0.5):
            pts = [Vector(p) for p in pts if p is not None]
            if len(pts) < 2:
                return
            tot = sum((b - a).length for a, b in zip(pts, pts[1:]))
            run = 0
            for a, b in zip(pts, pts[1:]):
                l = (b - a).length
                if l < 1e-4:
                    continue
                ob = self.st.put(bead, (a + b) / 2, wire, 0.0, scale=(1, 1, l * 1.06), parent=self.link[link], shadow=False, mat=self.st.L.lamp)
                ob.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
                ob["full"] = tuple(ob.scale)
                self.lamps.append((ob, limb, s0 + (s1 - s0) * (run + l / 2) / tot))
                run += l

        def down(link, z0, z1, n, y=0.0):
            out_ = []
            for i in range(n + 1):
                p = self._front(link, lerp(z0, z1, i / n), y)
                out_.append(p and p + Vector((0.006, 0, 0)))
            return out_

        def across(link, z0, z1, y0, y1, n):
            out_ = []
            for i in range(n + 1):
                k = i / n
                p = self._front(link, lerp(z0, z1, k), lerp(y0, y1, k))
                out_.append(p and p + Vector((0.006, 0, 0)))
            return out_
        for q, w in ((1, "left"), (-1, "right")):
            lay("torso_2_link", across("torso_2_link", 0.16, 0.24, 0.02 * q, 0.13 * q, 6), "arm", 0.0, 1.0)
            lay(f"arm_{w}_3_link", down(f"arm_{w}_3_link", -0.05, -0.25, 7), "arm", 1.25, 2.3)
            lay(f"arm_{w}_5_link", down(f"arm_{w}_5_link", 0.20, 0.03, 7), "arm", 2.6, 3.6)
            lay("torso_2_link", across("torso_2_link", 0.12, -0.02, 0.02 * q, 0.03 * q, 6), "leg", 0.0, 0.9)
            lay("base_link", across("base_link", 0.05, -0.12, 0.03 * q, 0.075 * q, 6), "leg", 1.0, 1.6)
            lay(f"leg_{w}_3_link", down(f"leg_{w}_3_link", -0.07, -0.32, 9), "leg", 1.9, 3.2)
            lay(f"leg_{w}_4_link", down(f"leg_{w}_4_link", -0.06, -0.27, 8), "leg", 3.6, 5.1)

    # ------------------------------------------- a ring for each joint's axis
    def _rings(self):
        sizes = {"neck": 0.085, "waist": 0.19, "shoulder": 0.105, "elbow": 0.085, "wrist": 0.072, "hand": 0.05, "hip": 0.125, "knee": 0.105, "ankle": 0.090}
        count = {}
        for n, ax in self.axis.items():
            key = _group(n)
            if not key:
                continue
            i = count[key] = count.get(key, -1) + 1
            R = sizes[key.rstrip("-1")] * (1 + 0.10 * i)
            me = _meshes.setdefault(("ring", round(R, 4)), torus(f"axis {R:.3f}", R, 0.0042))
            rot = ((0, math.pi / 2, 0), (math.pi / 2, 0, 0), (0, 0, 0))[ax]
            ob = self.st.put(me, (0, 0, 0), RED, 0.0, rot, parent=self.link[n], shadow=False, mat=self.st.L.lamp)
            self.rings.setdefault(key, []).append(ob)

    @property
    def joints(self):
        return self.rings

    def reach(self, key):
        return REACH[key.rstrip("-1")]

    # ---------------------------------------------------------------- pose
    def turn(self, link, angle, f):
        if not hasattr(self, "_now"):
            self._now = {}
        r = [0.0, 0.0, 0.0]
        r[self.axis[link]] = angle
        self.B.key(self.link[link], "rotation_euler", tuple(r), f)

    def pose(self, f, pelvis=(0, 0, 3.96), torso=(0, 0, 0), head=(0, 0, 0), arms=None, feet=None, lift=0.0):
        """Same words as Humanoid.pose; sizes are the generic figure's and are
        scaled to these legs."""
        k = LEGS / S
        base = Vector((-pelvis[1] * k, pelvis[0] * k, (pelvis[2] - 0.40) * k + SOLE - HIP_Z))
        lean = Matrix.Rotation(-torso[1], 3, "X")
        self.B.key(self.link["base_link"], "location", (base.x, base.y, base.z + lift / S), f)
        self.B.key(self.link["base_link"], "rotation_euler", (-torso[1], 0, 0), f)
        self.turn("torso_1_link", torso[2], f)
        self.turn("torso_2_link", torso[0], f)
        self.turn("head_1_link", head[0], f)
        self.turn("head_2_link", head[2], f)
        for q in SIDES:
            w = "left" if q > 0 else "right"
            a0, a1, el = (arms or {}).get(q, (0.05, 0.10, -0.35))
            a1 = max(a1 + 0.10, 0.16)
            sg = lambda v: v  # noqa: E731
            d = Vector((-math.sin(a0), q * math.sin(a1) * math.cos(a0), -math.cos(a1) * math.cos(a0)))
            b = q * math.acos(clamp(-d.z, -1, 1))
            al = math.atan2(-d.x * q, d.y * q)
            R = Matrix.Rotation(al, 3, "Z") @ Matrix.Rotation(b, 3, "X")
            v = R.transposed() @ Vector((0, math.cos(a1), q * math.sin(a1)))
            self.turn(f"arm_{w}_1_link", al, f)
            self.turn(f"arm_{w}_2_link", b, f)
            self.turn(f"arm_{w}_3_link", math.atan2(-v.x, v.y), f)
            self.turn(f"arm_{w}_4_link", el, f)
            x, y, z, pitch = (feet or {}).get(q, (q * 0.56, 0, 0, 0))
            ank = Vector((-y * k, x * k * 0.92, z * k + SOLE))
            t = lean.transposed() @ (ank - base) - Vector((-0.02, q * HIP_Y, HIP_Z))
            roll = math.atan2(t.y, -t.z)
            D = math.hypot(t.y, t.z)
            dd = min(math.hypot(t.x, D), THIGH + SHIN - 1e-4)
            back = math.atan2(-t.x, D)
            up = math.acos(clamp((THIGH ** 2 + dd * dd - SHIN ** 2) / (2 * THIGH * dd), -1, 1))
            lo = math.acos(clamp((SHIN ** 2 + dd * dd - THIGH ** 2) / (2 * SHIN * dd), -1, 1))
            hip = back - up
            legR = lean @ Matrix.Rotation(roll, 3, "X") @ Matrix.Rotation(hip + up + lo, 3, "Y")
            e = (legR.transposed() @ Matrix.Rotation(pitch, 3, "Y")).to_euler("ZXY")
            self.turn(f"leg_{w}_2_link", roll, f)
            self.turn(f"leg_{w}_3_link", hip, f)
            self.turn(f"leg_{w}_4_link", up + lo, f)
            self.turn(f"leg_{w}_5_link", e.y, f)
            self.turn(f"leg_{w}_6_link", e.x, f)

    # ------------------------------------------------------------- lights
    def light(self, f, lamp_level, joint_level, hot=RED, joint_hot=None):
        """lamp_level(limb, s) and joint_level(key) return 0..1, or (colour, 0..1)."""
        for ob, limb, s in self.lamps:
            k = lamp_level(limb, s)
            self.B.key(ob, "scale", tuple(ob["full"]) if k is not None else (1e-4,) * 3, f)  # None: not laid yet
            self.B.key(ob, "color", (*mix(self.wire, hot, clamp(k or 0)), 0), f)
        for key, obs in self.rings.items():
            k = joint_level(key)
            col, k = (k if isinstance(k, tuple) else (joint_hot or hot, k))
            k = clamp(k)
            for i, ob in enumerate(obs):
                self.B.key(ob, "color", (*col, 0), f)
                self.B.key(ob, "scale", ((0.55 + 0.45 * k) if k > 0.01 else 1e-3,) * 2 + ((k if k > 0.01 else 1e-3),), f)

    # ------------------------------------------------------------- explode
    def motors(self):
        """A closed joint module at each main joint, hidden inside until the shells part."""
        from actuator import COPPER, ring
        self.cans = []
        fins = lambda a: 1.0 + 0.06 * clamp((0.5 - abs((a / 6.28319 * 32) % 1 - 0.5)) * 8 - 1.2, 0, 1)  # noqa: E731
        for n, ax in self.axis.items():
            o = OFF.get(n.replace("_left_", "_*_").replace("_right_", "_*_").replace("_link", ""))
            if o is None or "gripper" in n or n in ("arm_left_6_link", "arm_right_6_link", "head_2_link"):
                continue
            q = -1 if "right" in n else 1
            R = {"leg": 0.058, "tor": 0.070, "arm": 0.046, "hea": 0.036}[n[:3]]
            rot = ((0, math.pi / 2, 0), (math.pi / 2, 0, 0), (0, 0, 0))[ax]
            c = self.st.put(None, (-0.5 * o[0], -0.5 * o[1] * q, -0.5 * o[2]), rot=rot, scale=R, parent=self.link[n])
            self.st.put(ring("m.body", fins, 0.60, 0.80, n=384, c=0.02, smooth=25), (0, 0, 0), GREEN, parent=c)
            self.st.put(ring("m.coil", 0.86, 0.45, 1.06, c=0.06), (0, 0, 0), COPPER, parent=c, mat=self.st.L.anodised)
            self.st.put(ring("m.out", 0.70, 0.25, 1.36, c=0.04), (0, 0, 0), srgb("#D9DCDD"), parent=c, mat=self.st.L.anodised)
            self.cans.append((c, R))

    def spread(self, f, amount):
        """Pull the robot apart along its own limbs. amount(link) is 0..~1."""
        for c, R in getattr(self, "cans", ()):
            k = clamp(amount(c.parent.name.split(".")[0]) * 3 - 0.3)
            self.B.key(c, "scale", (max(R * k, 1e-4),) * 3, f)
        for n, e in self.link.items():
            if n == "base_link":
                continue
            o = OFF.get(n.replace("_left_", "_*_").replace("_right_", "_*_").replace("_link", ""))
            if o is None:
                continue
            q = -1 if "right" in n else 1
            self.B.key(e, "location", tuple(self.rest[n] + amount(n) * Vector((o[0], o[1] * q, o[2]))), f)


# how far, in metres in the parent's frame, each part travels in the exploded view
OFF = {"torso_1": (0, 0, 0.10), "torso_2": (0, 0, 0.16), "head_1": (0, 0, 0.13), "head_2": (0, 0, 0.13),
       "arm_*_1": (0, 0.16, 0.02), "arm_*_2": (0, 0.14, 0), "arm_*_3": (0, 0, -0.17), "arm_*_4": (0, 0, -0.13),
       "arm_*_5": (0, 0, -0.17), "arm_*_6": (0, 0, -0.11), "arm_*_7": (0, 0, -0.10), "gripper_*_motor_double": (0, 0.05, -0.05),
       "gripper_*_motor_single": (0, -0.05, -0.05), "gripper_*_inner_double": (0, 0.03, -0.10), "gripper_*_inner_single": (0, -0.03, -0.10),
       "leg_*_1": (0, 0.10, -0.10), "leg_*_2": (0, 0.02, -0.11), "leg_*_3": (0, 0.03, -0.12), "leg_*_4": (0, 0, -0.15),
       "leg_*_5": (0, 0, -0.12), "leg_*_6": (0, 0, -0.09)}
LIFT = 2.75  # units the pelvis rises so the feet clear the floor
